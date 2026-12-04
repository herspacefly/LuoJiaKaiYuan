"""Typed workbench requests with current Gitea identity and native awards policy."""
from hmac import compare_digest
import re

from flask import Blueprint, abort, current_app, g, request

from .app import EDITION, PREFIX, all_rows, edit_lock, load, may_review, new_claim, repository, require_reviewer, upstream
from .workflow import CASE_ACTIONS, claim_context, decide_case

assistant = Blueprint("awards_assistant", __name__, url_prefix=PREFIX + "/assistant")
LINK_KEY = re.compile(r"[a-f0-9]{64}")
BEARER = re.compile(r"Bearer ([A-Za-z0-9_.-]{1,4096})")


@assistant.before_request
def authenticate():
    key = current_app.config["ASSISTANT_LINK_KEY"] or ""
    supplied = request.headers.get("X-Awards-Link", "")
    if not LINK_KEY.fullmatch(key) or not LINK_KEY.fullmatch(supplied) or not compare_digest(key, supplied):
        abort(404)
    token = BEARER.fullmatch(request.headers.get("Authorization", ""))
    if not token:
        abort(401)
    g.token = token[1]
    account = upstream("/api/v1/user", token=g.token, anonymous_missing=True)
    if (not isinstance(account, dict) or type(account.get("id")) is not int or account["id"] <= 0
            or account.get("active") is False or account.get("prohibit_login") is True):
        abort(401)
    g.actor = account
    if request.method == "POST":
        if request.headers.get("Origin") != current_app.config["ORIGIN"]:
            abort(403)
        edit_lock()


def payload(fields, optional=()):
    request.max_content_length = 16 * 1024
    value = request.get_json(silent=True)
    if not isinstance(value, dict) or not set(fields) <= set(value) <= set(fields) | set(optional):
        abort(400)
    return value


def safe_text(value, maximum, *, required=True):
    if not isinstance(value, str) or "\x00" in value or len(value) > maximum or (required and not value.strip()):
        abort(400)
    return value.strip()


@assistant.get("/catalog.json")
def catalog():
    page = request.args.get("page", 1, type=int)
    if not 1 <= page <= 1000:
        abort(400)
    rows = all_rows("""
        SELECT a.id,a.title,a.track,d.title AS edition,d.audience,e.name AS event
        FROM awards a JOIN editions d ON d.id=a.edition_id JOIN events e ON e.id=d.event_id
        ORDER BY d.starts DESC,e.name,a.priority,a.id LIMIT 26 OFFSET ?
    """, (page - 1) * 25)
    return {"awards": [dict(row) for row in rows[:25]], "more": len(rows) > 25}


@assistant.get("/repository/<int:repo_id>.json")
def repository_claims(repo_id):
    repository(repo_id)
    rows = all_rows("""
        SELECT c.id,c.state,c.listed,p.display_name,a.id AS award_id,a.title,d.title AS edition
        FROM claims c JOIN projects p ON p.id=c.project_id JOIN awards a ON a.id=c.award_id
        JOIN editions d ON d.id=p.edition_id WHERE p.repository_id=? ORDER BY c.id DESC LIMIT 25
    """, repo_id)
    return {"claims": [dict(row) for row in rows]}


def award_target(award_id):
    award = load("SELECT * FROM awards WHERE id=?", award_id)
    edition = load(EDITION + " WHERE d.id=?", award["edition_id"])
    return {"id": award["id"], "title": award["title"], "edition_id": edition["id"],
            "edition": edition["title"], "audience": edition["audience"]}


@assistant.get("/repository/<int:repo_id>/award/<int:award_id>.json")
def claim_preview(repo_id, award_id):
    repository(repo_id)
    return award_target(award_id)


@assistant.post("/repository/<int:repo_id>/award/<int:award_id>.json")
def submit(repo_id, award_id):
    target = repository(repo_id)
    data = payload(("display_name", "listed", "public", "expected"))
    if data["expected"] != award_target(award_id):
        abort(409)
    if any(type(data[field]) is not bool for field in ("listed", "public")):
        abort(400)
    name = safe_text(data["display_name"], 100)
    claim = new_claim(target, award_id, name, data["listed"], data["public"])
    return {"claim": claim, "state": "self"}, 201


def case_state(case, claim):
    return {"id": case["id"], "claim_id": claim["id"], "kind": case["kind"],
            "closed": case["closed"], "claimant": case["claimant"], "state": claim["state"],
            "outcome": case["outcome"], "title": claim["award"], "display_name": claim["display_name"]}


@assistant.get("/cases.json")
def cases():
    rows = all_rows("""
        SELECT ca.id,ca.claim_id,d.id AS edition_id,d.review_group
        FROM cases ca JOIN claims c ON c.id=ca.claim_id JOIN projects p ON p.id=c.project_id
        JOIN editions d ON d.id=p.edition_id WHERE ca.closed IS NULL ORDER BY ca.id DESC
    """)
    eligible = [row for row in rows if may_review(row)][:25]
    return {"cases": [case_state(load("SELECT * FROM cases WHERE id=?", row["id"]),
                                 claim_context(row["claim_id"])) for row in eligible]}


def case_with_access(case_id):
    case = load("SELECT * FROM cases WHERE id=?", case_id)
    claim = claim_context(case["claim_id"])
    require_reviewer(claim)
    return case, claim


@assistant.get("/case/<int:case_id>.json")
def read_case(case_id):
    case, claim = case_with_access(case_id)
    return case_state(case, claim)


@assistant.post("/case/<int:case_id>.json")
def update_case(case_id):
    data = payload(("action", "expected"), ("reason",))
    if data["action"] not in CASE_ACTIONS:
        abort(400)
    case, claim = case_with_access(case_id)
    if data["expected"] != case_state(case, claim):
        abort(409)
    reason = safe_text(data.get("reason", ""), 1600, required=False)
    decide_case(case, claim, data["action"], reason)
    return case_state(*case_with_access(case_id))
