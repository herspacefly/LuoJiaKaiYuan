"""Repository claims, verification, report handling and reviewer inbox."""
import secrets

from flask import abort, flash, g, redirect, render_template, request, send_file, session, url_for
from io import BytesIO

from .app import (
    CLAIM, EDITION, PREFIX, STATES, actor, all_rows, avatar_for, can_manage_repository, checked, choice, close_cases,
    external_link, load, may_review, new_claim, notice, number, one, record, repository,
    require_reviewer, text_field, upload_proof, visible_claim, write,
)
from .gitea import repo_path, upstream


ACTIVE = ("self", "pending", "verified", "supplement")


def repo_home(repo_id):
    return redirect(url_for("repository_page", repo_id=repo_id), code=303)


def claim_context(claim_id):
    return load(CLAIM + " WHERE c.id=?", claim_id)


def submit_proof(claim):
    if claim["state"] not in ("self", "supplement"):
        abort(409, "当前记录不能重复申请核验。")
    count = one("SELECT COUNT(*) FROM proofs WHERE actor=? AND created>datetime('now','-1 day')",
                g.actor["id"])[0]
    if count >= 25:
        abort(429, "今天的证明提交次数已达上限。")
    link = external_link("link")
    filename, data = upload_proof()
    rule = claim["evidence"]
    if ((rule in ("link", "both") and not link) or (rule in ("file", "both") and not data)
            or not (link or data)):
        abort(400, "请按此届赛事的要求提交证明。")
    proof = write("INSERT INTO proofs(claim_id,actor,link,filename,payload,explanation) VALUES (?,?,?,?,?,?)",
                  claim["id"], g.actor["id"], link, filename, data,
                  text_field("explanation", 1600, required=False))
    case_id = write("INSERT INTO cases(claim_id,kind,proof_id) VALUES (?,'verify',?)", claim["id"], proof)
    write("UPDATE claims SET state='pending' WHERE id=?", claim["id"])
    notice(claim["publisher"], claim["id"], "verify", case_id)
    record(claim["id"], "提交核验证明")


def application_claim(claim):
    return {
        "id": claim["id"], "award_id": claim["award_id"], "edition_id": claim["edition_id"],
        "event": claim["event"], "edition": claim["edition"], "track": claim["track"],
        "award": claim["award"], "state": claim["state"],
        "status": "待补充材料" if claim["state"] == "supplement" else STATES[claim["state"]],
    }


def application_options(claims):
    existing = {row["award_id"]: row for row in claims if row["state"] != "withdrawn"}
    names = {row["edition_id"]: row["display_name"] for row in claims if row["state"] in ACTIVE}
    return [{
        "id": row["id"], "edition_id": row["edition_id"], "event": row["event"], "edition": row["edition"],
        "unit": row["unit"], "track": row["track"], "award": row["title"], "evidence": row["evidence"],
        "requirements": row["requirements"], "display_name": names.get(row["edition_id"]),
        "proof_for": existing[row["id"]]["id"] if row["id"] in existing else None,
    } for row in all_rows("""
        SELECT a.*, d.title AS edition, d.evidence, d.requirements, e.name AS event, u.name AS unit
        FROM awards a JOIN editions d ON d.id=a.edition_id
        JOIN events e ON e.id=d.event_id JOIN units u ON u.id=e.unit_id
        ORDER BY e.name, d.starts DESC, a.priority, a.id
    """) if row["id"] not in existing or existing[row["id"]]["state"] in ("self", "supplement")]


def owners(claim_id):
    return {row["actor"] for row in all_rows("""
        SELECT DISTINCT actor FROM audit WHERE claim_id=? AND action='申报奖项'
        UNION SELECT DISTINCT actor FROM proofs WHERE claim_id=?
    """, claim_id, claim_id)}


CASE_ACTIONS = ("take", "release", "verified", "supplement", "removed", "dismissed")


def decide_case(case, claim, action, reason):
    if case["closed"] or claim["state"] not in ACTIVE:
        abort(409, "该待办已经处理。")
    user_id = g.actor["id"]
    case_id = case["id"]
    if action == "take":
        if not claim["review_group"] or case["claimant"] not in (None, user_id):
            abort(409, "这条共享待办已被领取。")
        write("UPDATE cases SET claimant=? WHERE id=?", user_id, case_id)
    elif action == "release":
        if not claim["review_group"] or case["claimant"] != user_id:
            abort(409, "你没有领取该待办。")
        write("UPDATE cases SET claimant=NULL WHERE id=?", case_id)
    else:
        if claim["review_group"] and case["claimant"] != user_id:
            abort(409, "请先领取共享待办。")
        allowed = ("verified", "supplement", "removed") if case["kind"] == "verify" else ("dismissed", "removed")
        if action not in allowed:
            abort(400)
        if action in ("supplement", "removed") and not reason:
            abort(400, "请填写审核意见。")
        if action == "removed":
            write("UPDATE claims SET state='removed',listed=0,public_consent=0 WHERE id=?", claim["id"])
            close_cases(claim["id"], action)
        else:
            if case["kind"] == "verify":
                write("UPDATE claims SET state=? WHERE id=?", action, claim["id"])
            write("UPDATE cases SET closed=CURRENT_TIMESTAMP,outcome=? WHERE id=?", action, case_id)
        record(claim["id"], {"verified": "核验通过", "supplement": "要求补充材料",
                             "removed": "确认申报不实并下架", "dismissed": "举报结案"}[action], reason)
        if action != "dismissed":
            for recipient in owners(claim["id"]):
                notice(recipient, claim["id"], action, case_id)
        for report in all_rows("""
            SELECT DISTINCT r.actor FROM reports r JOIN cases ca ON ca.id=r.case_id
            WHERE ca.claim_id=? AND (ca.id=? OR (?='removed' AND ca.outcome='removed'))
        """, claim["id"], case_id, action):
            notice(report["actor"], claim["id"], "dismissed", case_id)


def register_workflow(app):
    @app.get(PREFIX + "/repositories")
    def repositories():
        actor()
        page = max(1, min(request.args.get("page", 1, type=int), 1000))
        repos = upstream(f"/api/v1/user/repos?page={page}&limit=50", token=g.token)
        eligible = [repo for repo in repos if can_manage_repository(repo, g.actor)]
        return render_template("repositories.html", repos=eligible, page=page, more=len(repos) == 50)

    @app.get(PREFIX + "/repository/<int:repo_id>")
    def repository_page(repo_id):
        repo = repository(repo_id)
        catalog = all_rows("""
            SELECT a.*, d.title AS edition, d.audience, e.name AS event, u.name AS unit
            FROM awards a JOIN editions d ON d.id=a.edition_id
            JOIN events e ON e.id=d.event_id JOIN units u ON u.id=e.unit_id
            ORDER BY e.name, d.starts DESC, a.priority, a.id
        """)
        claims = all_rows(CLAIM + " WHERE p.repository_id=? ORDER BY c.id DESC", repo_id)
        projects = all_rows("""
            SELECT p.*, d.title, d.layout, e.name AS event FROM projects p
            JOIN editions d ON d.id=p.edition_id JOIN events e ON e.id=d.event_id
            WHERE p.repository_id=? AND EXISTS (SELECT 1 FROM claims c WHERE c.project_id=p.id
                AND c.state NOT IN ('removed','withdrawn')) ORDER BY d.starts DESC
        """, repo_id)
        history = all_rows("""
            SELECT au.*, a.title AS award FROM audit au JOIN claims c ON c.id=au.claim_id
            JOIN projects p ON p.id=c.project_id JOIN awards a ON a.id=c.award_id
            WHERE p.repository_id=? ORDER BY au.id DESC LIMIT 60
        """, repo_id)
        proofs = all_rows("""
            SELECT pr.id,pr.claim_id,pr.filename,pr.link,pr.created FROM proofs pr
            JOIN claims c ON c.id=pr.claim_id JOIN projects p ON p.id=c.project_id
            WHERE p.repository_id=? ORDER BY pr.id DESC
        """, repo_id)
        return render_template("repository.html", repo=repo, repo_url=repo_path(repo), avatar=avatar_for(repo),
                               catalog=catalog, claims=claims, projects=projects, history=history, proofs=proofs)

    @app.get(PREFIX + "/repository/<int:repo_id>/visibility.json")
    def repository_visibility(repo_id):
        repository(repo_id)
        row = one("""SELECT COUNT(*) AS total FROM claims c JOIN projects p ON p.id=c.project_id
                     WHERE p.repository_id=? AND c.listed=1 AND c.state NOT IN ('removed','withdrawn')""", repo_id)
        return {"listed": row["total"]}

    @app.get(PREFIX + "/repository/<int:repo_id>/return")
    def repository_application_return(repo_id):
        return redirect(repo_path(repository(repo_id)) + "?awards=application")

    @app.route(PREFIX + "/repository/<int:repo_id>/application.json", methods=["GET", "POST"])
    def repository_application(repo_id):
        user = actor()
        if request.headers.get("X-Luojia-Account") != str(user["id"]):
            abort(401, "获奖会话和当前珞珈开源账号不一致。")
        repo = repository(repo_id)
        if request.method == "POST":
            award = number("award")
            if request.form.get("proof_for"):
                claim = claim_context(number("proof_for"))
                if claim["repository_id"] != repo_id or claim["award_id"] != award:
                    abort(404)
            else:
                claim = claim_context(new_claim(repo, award, text_field("display_name", 100), False, False))
            submit_proof(claim)
            return application_claim({**dict(claim), "state": "pending"}), 201
        claims = all_rows(CLAIM + " WHERE p.repository_id=? ORDER BY c.id DESC", repo_id)
        return {
            "repository": {"name": repo["name"], "full_name": repo["full_name"]},
            "csrf": session.setdefault("csrf", secrets.token_urlsafe(32)),
            "claims": [application_claim(row) for row in claims],
            "options": application_options(claims),
        }

    @app.post(PREFIX + "/repository/<int:repo_id>")
    def repository_action(repo_id):
        repo = repository(repo_id)
        action = choice("action", ("submit", "project", "unlist_all"))
        if action == "submit":
            new_claim(repo, number("award"), text_field("display_name", 100),
                      checked("listed"), checked("public"))
            flash("获奖记录已保存。你可以单独提交证明。")
        elif action == "project":
            project = load("SELECT * FROM projects WHERE id=?", number("project"))
            if project["repository_id"] != repo_id:
                abort(404)
            track = text_field("track", 80, required=False)
            if track and not one("""
                SELECT 1 FROM awards a JOIN claims c ON c.award_id=a.id
                WHERE c.project_id=? AND a.track=? AND c.state NOT IN ('removed','withdrawn')
            """, project["id"], track):
                abort(400, "请从该作品的获奖赛道中选择。")
            new_name = text_field("display_name", 100)
            avatar = avatar_for(repo)
            write("UPDATE projects SET display_name=?,preferred_track=?,avatar=? WHERE id=?",
                  new_name, track, avatar, project["id"])
            # Renaming or refreshing an avatar alters information that visitors can see.
            if new_name != project["display_name"] or avatar != project["avatar"]:
                write("""
                    UPDATE claims SET public_consent=0 WHERE project_id=? AND listed=1
                    AND state NOT IN ('withdrawn','removed')
                """, project["id"])
            for claim in all_rows("SELECT id FROM claims WHERE project_id=? AND state NOT IN ('removed','withdrawn')",
                                  project["id"]):
                record(claim["id"], "修改作品展示资料")
            flash("作品资料已保存。若公开字段有变化，请重新确认面向所有访客的展示。")
        else:
            for claim in all_rows(CLAIM + """ WHERE p.repository_id=? AND c.listed
                                  AND c.state NOT IN ('withdrawn','removed')""", repo_id):
                write("UPDATE claims SET listed=0,public_consent=0 WHERE id=?", claim["id"])
                record(claim["id"], "撤下仓库展示")
            flash("该仓库的所有获奖卡片已撤榜。")
        return repo_home(repo_id)

    @app.post(PREFIX + "/claim/<int:claim_id>")
    def claim_action(claim_id):
        claim = claim_context(claim_id)
        repo_id = claim["repository_id"]
        repo = repository(repo_id)
        if claim["state"] not in ACTIVE:
            abort(409, "该获奖记录已结束。")
        action = choice("action", ("list", "unlist", "withdraw", "correct", "proof"))
        if action == "proof":
            submit_proof(claim)
            flash("证明已提交，审核人员可以在获奖待办中处理。")
        elif action in ("withdraw", "correct"):
            if action == "correct":
                award = load("SELECT * FROM awards WHERE id=?", number("award"))
                if award["id"] == claim["award_id"] or award["edition_id"] != claim["edition_id"]:
                    abort(400, "请选择同届赛事的其他奖项。")
            write("UPDATE claims SET state='withdrawn',listed=0,public_consent=0 WHERE id=?", claim_id)
            close_cases(claim_id, "withdrawn")
            record(claim_id, "撤回奖项")
            if action == "correct":
                new_claim(repo, award["id"], claim["display_name"], checked("listed"), checked("public"))
            flash("获奖记录已更新，历史记录已保留。")
        else:
            listed = action == "list"
            public = listed and claim["audience"] == "public" and checked("public")
            if listed and claim["audience"] == "public" and not public:
                abort(400, "请确认该届面向所有访客的展示范围。")
            write("UPDATE claims SET listed=?,public_consent=? WHERE id=?", listed, public, claim_id)
            record(claim_id, "发布获奖展示" if listed else "撤下获奖展示")
            flash("展示设置已保存。")
        return repo_home(repo_id)

    @app.get(PREFIX + "/report/<int:claim_id>")
    def report_page(claim_id):
        actor()
        claim = claim_context(claim_id)
        visible_claim(claim)
        return render_template("report.html", claim=claim)

    @app.post(PREFIX + "/report/<int:claim_id>")
    def report_action(claim_id):
        claim = claim_context(claim_id)
        visible_claim(claim)
        count = one("""SELECT COUNT(*) FROM reports r JOIN cases c ON c.id=r.case_id
                    WHERE r.actor=? AND c.opened > datetime('now','-1 day')""", g.actor["id"])[0]
        if count >= 20:
            abort(429, "今天的举报次数已达上限。")
        case = one("SELECT id FROM cases WHERE claim_id=? AND kind='report' AND closed IS NULL", claim_id)
        if case:
            case_id = case["id"]
        else:
            case_id = write("INSERT INTO cases(claim_id,kind) VALUES (?,'report')", claim_id)
            notice(claim["publisher"], claim_id, "report", case_id)
        write("INSERT INTO reports VALUES (?,?,?,?)", case_id, g.actor["id"],
              text_field("reason", 1600), external_link("link"))
        flash("举报已提交，该记录会由赛事审核人员调查。")
        return redirect(url_for("board", edition=claim["edition_id"]), code=303)

    @app.get(PREFIX + "/inbox")
    def inbox():
        user = actor()
        open_cases = all_rows("""
            SELECT ca.*, a.title AS award, p.display_name, d.id AS edition_id, d.review_group,
                   d.title AS edition, e.name AS event
            FROM cases ca JOIN claims c ON c.id=ca.claim_id JOIN projects p ON p.id=c.project_id
            JOIN awards a ON a.id=c.award_id JOIN editions d ON d.id=p.edition_id
            JOIN events e ON e.id=d.event_id WHERE ca.closed IS NULL ORDER BY ca.id DESC
        """)
        eligible = [case for case in open_cases if may_review(case)]
        notices = all_rows("""
            SELECT n.*, p.display_name, p.repository_id, p.edition_id, a.title AS award, d.review_group
            FROM notices n JOIN claims c ON c.id=n.claim_id JOIN projects p ON p.id=c.project_id
            JOIN awards a ON a.id=c.award_id JOIN editions d ON d.id=p.edition_id
            WHERE recipient=? ORDER BY n.id DESC LIMIT 100
        """, user["id"])
        return render_template("inbox.html", cases=eligible, notices=notices, may_review=may_review)

    @app.get(PREFIX + "/inbox/status.json")
    def inbox_status():
        user = actor(False)
        unread = one("SELECT COUNT(*) FROM notices WHERE recipient=? AND seen=0", user["id"])[0] if user else 0
        return {"unread": unread}

    @app.post(PREFIX + "/inbox/seen")
    def mark_seen():
        write("UPDATE notices SET seen=1 WHERE recipient=?", actor()["id"])
        return redirect(url_for("inbox"), code=303)

    @app.get(PREFIX + "/case/<int:case_id>")
    def case_page(case_id):
        case = load("SELECT * FROM cases WHERE id=?", case_id)
        claim = claim_context(case["claim_id"])
        require_reviewer(claim)
        proof = one("SELECT id,filename,link,explanation,created FROM proofs WHERE id=?", case["proof_id"])
        reports = all_rows("SELECT * FROM reports WHERE case_id=?", case_id)
        return render_template("case.html", case=case, claim=claim, proof=proof, reports=reports)

    @app.post(PREFIX + "/case/<int:case_id>")
    def case_action(case_id):
        case = load("SELECT * FROM cases WHERE id=?", case_id)
        claim = claim_context(case["claim_id"])
        require_reviewer(claim)
        action = choice("action", CASE_ACTIONS)
        reason = text_field("reason", 1600, required=False)
        decide_case(case, claim, action, reason)
        if action not in ("take", "release"):
            flash("审核结果已保存。")
        return redirect(url_for("case_page", case_id=case_id), code=303)

    @app.get(PREFIX + "/moderate/<int:claim_id>")
    def moderate(claim_id):
        claim = claim_context(claim_id)
        require_reviewer(claim)
        return render_template("moderate.html", claim=claim)

    @app.post(PREFIX + "/claim/<int:claim_id>/remove")
    def reviewer_remove(claim_id):
        claim = claim_context(claim_id)
        require_reviewer(claim)
        if claim["state"] not in ACTIVE:
            abort(409)
        reason = text_field("reason", 1600)
        write("UPDATE claims SET state='removed',listed=0,public_consent=0 WHERE id=?", claim_id)
        close_cases(claim_id, "removed")
        record(claim_id, "主动巡查后下架", reason)
        for recipient in owners(claim_id):
            notice(recipient, claim_id, "removed")
        flash("记录已下架，申报方已收到通知。")
        return redirect(url_for("board", edition=claim["edition_id"]), code=303)

    @app.get(PREFIX + "/proof/<int:proof_id>")
    def proof_download(proof_id):
        actor()
        proof = load("SELECT id,claim_id,filename,actor FROM proofs WHERE id=?", proof_id)
        claim = claim_context(proof["claim_id"])
        if not may_review(claim):
            repository(claim["repository_id"])
        payload = one("SELECT payload FROM proofs WHERE id=?", proof_id)["payload"]
        if not payload:
            abort(404)
        return send_file(BytesIO(payload), mimetype="application/octet-stream", as_attachment=True,
                         download_name=proof["filename"], max_age=0)
