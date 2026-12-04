"""LuoJia Awards, backed by the platform's existing Gitea identity and repository ACL."""
import base64
from datetime import datetime, timezone
import hashlib
import hmac
import os
from pathlib import Path
import re
import secrets
import sqlite3
from time import time
from urllib.parse import urlencode, urlsplit
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet
from flask import (
    Flask, abort, current_app, g, jsonify, redirect,
    render_template, request, session,
)
from werkzeug.exceptions import HTTPException
from werkzeug.utils import secure_filename

from .gitea import repo_path, upstream


ROOT = Path(__file__).resolve().parent
PREFIX = "/awards"
SCOPE = "read:user read:repository"
PROOF_LIMIT = 5 * 1024 * 1024
STATES = {
    "self": "自报 · 未核验", "pending": "待核验", "verified": "已核验",
    "supplement": "自报 · 未核验", "removed": "已下架", "withdrawn": "已撤回",
}
NOTICE = {
    "verify": "有新的获奖核验申请", "report": "有新的获奖举报",
    "verified": "获奖记录已核验", "supplement": "请补充获奖材料",
    "removed": "获奖记录已下架", "dismissed": "举报已处理",
}


def db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"], timeout=8, isolation_level=None)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def init_db():
    with sqlite3.connect(current_app.config["DATABASE"]) as connection:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript((ROOT / "schema.sql").read_text())
        elif version != 1:
            raise RuntimeError("Unsupported awards database schema")


def all_rows(query, *params):
    return db().execute(query, params).fetchall()


def one(query, *params):
    return db().execute(query, params).fetchone()


def write(query, *params):
    if not db().in_transaction:
        db().execute("BEGIN IMMEDIATE")
    return db().execute(query, params).lastrowid


def record(claim, action, reason=""):
    write("INSERT INTO audit(claim_id,actor,action,reason) VALUES (?,?,?,?)",
          claim, g.actor["id"], action, reason)


def edit_lock():
    if not db().in_transaction:
        db().execute("BEGIN IMMEDIATE")


def notice(recipient, claim, kind, case=None):
    write("INSERT INTO notices(recipient,claim_id,case_id,kind) VALUES (?,?,?,?)",
          recipient, claim, case, kind)


def text_field(name, max_length=160, required=True):
    value = request.form.get(name, "").strip()
    if (not value and required) or len(value) > max_length:
        abort(400, "请检查必填信息与字数限制。")
    return value


def number(name):
    value = request.form.get(name, "", type=int)
    if value is None or not 0 < value < 2**53:
        abort(400, "请从列表选择一项。")
    return value


def choice(name, options):
    value = request.form.get(name)
    if value not in options:
        abort(400, "选择项无效。")
    return value


def external_link(name):
    value = text_field(name, 1500, required=False)
    if value:
        try:
            link = urlsplit(value)
            if link.scheme != "https" or not link.hostname or link.username or link.password:
                raise ValueError()
            if any(c.isspace() or ord(c) < 32 for c in value):
                raise ValueError()
        except ValueError:
            abort(400, "请填写有效的 HTTPS 官方公示链接。")
    return value


def upload_proof():
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return "", None
    data = uploaded.stream.read(PROOF_LIMIT + 1)
    if len(data) > PROOF_LIMIT:
        abort(413, "证书文件上限为 5 MB。")
    kinds = {
        ".pdf": b"%PDF-", ".png": b"\x89PNG\r\n\x1a\n", ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
    }
    suffix = Path(uploaded.filename).suffix.lower()
    if suffix not in kinds or not data.startswith(kinds[suffix]):
        abort(400, "证书文件支持 PDF、PNG 和 JPEG。")
    return (secure_filename(Path(uploaded.filename).stem)[:100] or "certificate") + suffix, data


def actor(required=True):
    if "actor" not in g:
        g.actor = None
        sid = session.get("sid")
        if sid:
            row = one("SELECT access FROM sessions WHERE id=? AND expires>?", sid, int(time()))
            if row:
                g.token = current_app.extensions["cipher"].decrypt(row["access"]).decode()
                g.actor = upstream("/api/v1/user", token=g.token, anonymous_missing=True)
                if g.actor and (type(g.actor.get("id")) is not int or g.actor.get("active") is False
                                or g.actor.get("prohibit_login") is True):
                    g.actor = None
    if required and not g.actor:
        abort(401, "请先连接 Gitea 账号。")
    return g.actor


def site_admin():
    return actor().get("is_admin") is True


def can_manage_repository(repo, user):
    permissions = repo.get("permissions") or {}
    owner = repo.get("owner") or {}
    return (owner.get("id") == user["id"]
            or (owner.get("type") == "Organization" and permissions.get("admin") is True))


def repository(repo_id):
    user = actor()
    repo = upstream(f"/api/v1/repositories/{repo_id}", token=g.token, anonymous_missing=True)
    if not repo or repo.get("id") != repo_id:
        abort(404, "仓库不存在或当前账号无访问权限。")
    if not can_manage_repository(repo, user):
        abort(403, "需要个人仓库所有者或组织仓库管理员权限。")
    return repo


def avatar_for(repo):
    raw_url = repo.get("owner", {}).get("avatar_url", "")
    path = urlsplit(raw_url).path
    if re.fullmatch(r"/(?:avatars|user/avatar)/[a-zA-Z0-9_./-]+", path) and ".." not in path.split("/"):
        return path
    return ""


def visible_claim(claim):
    user = actor(False)
    if claim["listed"] and claim["state"] not in ("removed", "withdrawn"):
        if user or (claim["audience"] == "public" and claim["public_consent"]):
            return
    abort(404, "这条获奖记录当前不可见。")


EDITION = """
SELECT d.*, e.name AS event, e.unit_id, u.name AS unit
FROM editions d JOIN events e ON e.id=d.event_id JOIN units u ON u.id=e.unit_id
"""
CLAIM = """
SELECT c.*, p.repository_id, p.edition_id, p.display_name, p.preferred_track,
       a.title AS award, a.track, a.priority, d.title AS edition, d.audience,
       d.evidence, d.requirements, d.publisher, d.review_group, e.unit_id, e.name AS event
FROM claims c JOIN projects p ON p.id=c.project_id JOIN awards a ON a.id=c.award_id
JOIN editions d ON d.id=p.edition_id JOIN events e ON e.id=d.event_id
"""


def load(query, key):
    row = one(query, key)
    if row is None:
        abort(404)
    return row


def edition_role(unit_id):
    role = one("SELECT publish,review FROM members WHERE unit_id=? AND user_id=?",
               unit_id, actor()["id"])
    return role


def manager(edition):
    if not site_admin():
        role = edition_role(edition["unit_id"])
        if edition["publisher"] != g.actor["id"] or not role or not role["publish"]:
            abort(403, "只有该届赛事发布者可以设置。")


def reviewer_ids(edition_id, group_id):
    if group_id:
        return {row["user_id"] for row in all_rows("""
            SELECT gm.user_id FROM group_members gm
            JOIN review_groups rg ON rg.id=gm.group_id
            JOIN members m ON m.unit_id=rg.unit_id AND m.user_id=gm.user_id AND m.review=1
            WHERE gm.group_id=?
        """, group_id)}
    return {row["user_id"] for row in all_rows("""
        SELECT r.user_id FROM reviewers r JOIN members m
        ON m.unit_id=r.unit_id AND m.user_id=r.user_id AND m.review=1 WHERE r.edition_id=?
    """, edition_id)}


def may_review(edition):
    return actor()["id"] in reviewer_ids(edition["edition_id"], edition["review_group"])


def require_reviewer(claim):
    if not may_review(claim):
        abort(403, "这条待办只能由该届赛事指定的审核人处理。")


def close_cases(claim_id, outcome):
    write("UPDATE cases SET closed=CURRENT_TIMESTAMP, outcome=? WHERE claim_id=? AND closed IS NULL",
          outcome, claim_id)


def new_claim(repo, award_id, name, listed, public):
    award = load("SELECT * FROM awards WHERE id=?", award_id)
    edition = load(EDITION + " WHERE d.id=?", award["edition_id"])
    if listed and edition["audience"] == "public" and not public:
        abort(400, "请确认该届面向所有访客的展示范围。")
    write("""INSERT INTO projects(edition_id,repository_id,display_name,avatar)
          VALUES (?,?,?,?) ON CONFLICT(edition_id,repository_id) DO NOTHING""",
          edition["id"], repo["id"], name, avatar_for(repo))
    project = one("SELECT * FROM projects WHERE edition_id=? AND repository_id=?", edition["id"], repo["id"])
    prior = one("SELECT state FROM claims WHERE project_id=? AND award_id=? AND state!='withdrawn'",
                project["id"], award_id)
    if prior:
        if prior["state"] == "removed":
            abort(409, "该奖项已被确认申报不实并下架。如需复核，请联系赛事负责方。")
        abort(409, "该项目已经申报过此奖项。")
    if project["display_name"] != name and one(
            "SELECT 1 FROM claims WHERE project_id=? AND state NOT IN ('withdrawn','removed')", project["id"]):
        abort(400, "同届赛事共用作品名，请使用已有的作品名，或先在作品设置中修改。")
    if project["display_name"] != name:
        write("UPDATE projects SET display_name=?,avatar=? WHERE id=?", name, avatar_for(repo), project["id"])
    claim = write("INSERT INTO claims(project_id,award_id,listed,public_consent) VALUES (?,?,?,?)",
                  project["id"], award_id, listed, bool(public and listed and edition["audience"] == "public"))
    record(claim, "申报奖项")
    return claim


def checked(name):
    return request.form.get(name) == "1"


def safe_return(value):
    if (value and not value.startswith(PREFIX + "/auth")
            and re.fullmatch(r"/awards(?:/[a-z0-9/_-]*)?(?:\?[a-z0-9=&_-]+)?", value)):
        return value
    return PREFIX + "/"


def create_app(config=None):
    app = Flask(__name__, static_url_path=PREFIX + "/static")
    app.config.update(
        SECRET_KEY=os.getenv("AWARDS_SECRET"), TOKEN_KEY=os.getenv("AWARDS_TOKEN_KEY"),
        DATABASE=os.getenv("AWARDS_DB", "/data/awards.sqlite3"),
        ORIGIN=os.getenv("AWARDS_ORIGIN"), GITEA_ORIGIN=os.getenv("AWARDS_GITEA_ORIGIN"),
        CLIENT_ID=os.getenv("AWARDS_CLIENT_ID"), CLIENT_SECRET=os.getenv("AWARDS_CLIENT_SECRET"),
        ASSISTANT_LINK_KEY=os.getenv("AWARDS_ASSISTANT_LINK_KEY"),
        SESSION_COOKIE_NAME="__Secure-luojia-awards", SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_PATH=PREFIX,
        MAX_CONTENT_LENGTH=PROOF_LIMIT + 64 * 1024, MAX_FORM_PARTS=100,
        MAX_FORM_MEMORY_SIZE=128 * 1024,
    )
    app.config.update(config or {})
    if any(not app.config[k] for k in ("SECRET_KEY", "TOKEN_KEY", "ORIGIN", "GITEA_ORIGIN",
                                       "CLIENT_ID", "CLIENT_SECRET")):
        raise RuntimeError("Awards configuration is incomplete")
    app.extensions["cipher"] = Fernet(app.config["TOKEN_KEY"])

    @app.before_request
    def boundary():
        if request.host != urlsplit(app.config["ORIGIN"]).netloc:
            abort(400)
        if request.blueprint == "awards_assistant":
            return
        if request.method == "POST":
            if request.headers.get("Origin") != app.config["ORIGIN"]:
                abort(403, "提交来源无效，请从获奖页重试。")
            expected = session.get("csrf", "")
            if not expected or not hmac.compare_digest(expected.encode(), request.form.get("csrf", "").encode()):
                abort(403, "表单已过期，请刷新后重试。")
            actor()
            edit_lock()

    @app.template_filter("local_time")
    def local_time(stamp):
        return datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc).astimezone(
            ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M")

    @app.context_processor
    def context():
        unread = 0
        can_manage_events = False
        if g.get("actor"):
            unread = one("SELECT COUNT(*) FROM notices WHERE recipient=? AND seen=0", g.actor["id"])[0]
            can_manage_events = (g.actor.get("is_admin") is True or one(
                "SELECT 1 FROM members WHERE user_id=? AND publish=1", g.actor["id"]) is not None)
        return {"states": STATES, "notice_titles": NOTICE, "unread": unread, "can_manage_events": can_manage_events,
                "csrf": lambda: session.setdefault("csrf", secrets.token_urlsafe(32))}

    @app.after_request
    def finish(response):
        if "db" in g and g.db.in_transaction:
            g.db.commit() if response.status_code < 400 else g.db.rollback()
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "private, no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        # A document's no-referrer policy makes native form POSTs send Origin: null.
        # Keep the exact Origin check and omit referrers on cross-origin navigation.
        response.headers["Referrer-Policy"] = "same-origin" if response.mimetype == "text/html" else "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; "
            "img-src 'self'; connect-src 'self'; font-src 'self'; "
            "form-action 'self'; base-uri 'none'; frame-ancestors 'none'"
            + ("; frame-src 'self'" if response.mimetype == "text/html" else "")
        )
        return response

    @app.teardown_appcontext
    def teardown(_error):
        connection = g.pop("db", None)
        if connection is not None:
            connection.close()

    @app.errorhandler(HTTPException)
    def http_error(exc):
        if request.path.endswith(".json"):
            return jsonify(error=exc.description), exc.code
        return render_template("error.html", description=exc.description, status=exc.code,
                               next_page=safe_return(request.full_path.rstrip("?")),
                               handoff=(request.method == "GET" and exc.code == 401)), exc.code

    @app.errorhandler(sqlite3.IntegrityError)
    def conflict(_exc):
        message = "记录已存在或状态已变化，请返回刷新。"
        if request.path.endswith(".json"):
            return jsonify(error=message), 409
        return render_template("error.html", description=message, status=409), 409

    @app.get(PREFIX + "/health.json")
    def health():
        if one("PRAGMA user_version")[0] != 1:
            abort(503)
        return jsonify(status="ready")

    @app.get(PREFIX + "/auth/login")
    def login():
        account = request.args.get("account")
        if account is not None and not re.fullmatch(r"[1-9][0-9]{0,15}", account):
            abort(400, "当前账号标识无效，请返回获奖页重试。")
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        now = int(time())
        write("DELETE FROM oauth_attempts WHERE expires<=?", now)
        write("DELETE FROM sessions WHERE expires<=?", now)
        if one("SELECT COUNT(*) FROM oauth_attempts")[0] >= 256:
            abort(429, "登录请求较多，请稍后重试。")
        if previous := session.get("state"):
            write("DELETE FROM oauth_attempts WHERE state=?", previous)
        write("INSERT INTO oauth_attempts VALUES (?,?)", state, now + 300)
        session.update(state=state, verifier=verifier, next=safe_return(request.args.get("next")),
                       expected_account=account)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        query = urlencode({"client_id": app.config["CLIENT_ID"], "redirect_uri": app.config["ORIGIN"] + PREFIX + "/auth/callback",
                           "response_type": "code", "scope": SCOPE, "state": state,
                           "code_challenge": challenge, "code_challenge_method": "S256"})
        return redirect(app.config["ORIGIN"] + "/login/oauth/authorize?" + query)

    @app.get(PREFIX + "/auth/callback")
    def callback():
        expected = session.pop("state", "")
        supplied = request.args.get("state", "")
        verifier = session.pop("verifier", "")
        target = session.pop("next", PREFIX + "/")
        account = session.pop("expected_account", None)
        if not (expected and verifier and hmac.compare_digest(expected.encode(), supplied.encode())):
            abort(400, "登录请求已过期，请重新连接 Gitea。")
        edit_lock()
        consumed = db().execute("DELETE FROM oauth_attempts WHERE state=? AND expires>?",
                                (expected, int(time()))).rowcount
        db().commit()
        if not consumed or not request.args.get("code"):
            abort(400, "未完成 Gitea 授权，请重新登录。")
        grant = upstream("/login/oauth/access_token", form={
            "grant_type": "authorization_code", "code": request.args["code"],
            "redirect_uri": app.config["ORIGIN"] + PREFIX + "/auth/callback",
            "client_id": app.config["CLIENT_ID"], "client_secret": app.config["CLIENT_SECRET"],
            "code_verifier": verifier,
        })
        token = grant.get("access_token")
        if not token or set(grant.get("scope", SCOPE).split()) != set(SCOPE.split()):
            abort(403, "Gitea 未授予所需的只读权限。")
        user = upstream("/api/v1/user", token=token)
        if (not isinstance(user, dict) or type(user.get("id")) is not int or user["id"] <= 0
                or user.get("active") is False or user.get("prohibit_login") is True):
            abort(403, "当前 Gitea 账号无法使用获奖模块。")
        if account is not None and str(user["id"]) != account:
            abort(403, "珞珈开源账号已切换，请返回获奖页重试。")
        old = session.get("sid")
        if old:
            write("DELETE FROM sessions WHERE id=?", old)
        session.clear()
        sid = secrets.token_urlsafe(32)
        session["sid"] = sid
        expires = min(1800, int(grant.get("expires_in", 1800)))
        write("INSERT INTO sessions VALUES (?,?,?)", sid, app.extensions["cipher"].encrypt(token.encode()),
              int(time()) + expires)
        return redirect(target)

    @app.post(PREFIX + "/auth/logout")
    def logout():
        write("DELETE FROM sessions WHERE id=?", session.get("sid", ""))
        session.clear()
        return redirect(PREFIX + "/")

    from .board import register_board
    from .manage import register_management
    from .workflow import register_workflow
    from .assistant import assistant

    register_board(app)
    register_management(app)
    register_workflow(app)
    app.register_blueprint(assistant)
    app.cli.command("init-db")(init_db)
    return app
