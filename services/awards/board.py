"""Minimal audience-filtered projections for the 2D and 3D awards boards."""
from flask import abort, g, jsonify, redirect, render_template, request, url_for

from .app import PREFIX, EDITION, actor, all_rows, load, may_review, one
from .gitea import repo_path, upstream


def demo():
    editions = [
        {"id": 1, "event": "珞珈学生创新展", "title": "2026 · 演示届", "unit": "示例赛事", "layout": "rank"},
        {"id": 2, "event": "东湖创意挑战", "title": "2025 · 演示届", "unit": "示例赛事", "layout": "track"},
        {"id": 3, "event": "校园开源创作赛", "title": "2025 · 演示届", "unit": "示例赛事", "layout": "rank"},
    ]
    names = (
        ("珞珈校园地图", "长江水质观测", "方言听写工具", "低碳出行助手", "校园无障碍指南", "古籍检索"),
        ("东湖绿道导览", "植物观测日志", "互动校史图谱", "星空观测计划", "图书互借"),
        ("数据可视化组件", "协议学习沙箱", "开源字体预览", "校园创客周历"),
    )
    projects = {}
    for edition, titles in zip(editions, names):
        entries = []
        for index, name in enumerate(titles):
            level = min(3, 1 + (index + 1) // 2)
            track = ("创意设计" if index % 2 == 0 else "应用开发") if edition["layout"] == "track" else ""
            award = {"id": None, "title": ("一等奖", "二等奖", "三等奖")[level - 1], "priority": level,
                     "state": "verified" if index % 3 != 2 else "self", "track": track}
            entries.append({"id": index + 1, "name": name, "avatar": "", "track": track,
                            "rank": award, "awards": [award], "repository": None})
        projects[edition["id"]] = entries
    return editions, projects


def lineup(signed_in, verified):
    membership = "" if signed_in else "AND d.audience='public' AND c.public_consent=1"
    filtering = "AND c.state='verified'" if verified else ""
    return all_rows(EDITION + f"""
        WHERE EXISTS (
            SELECT 1 FROM projects p JOIN claims c ON c.project_id=p.id
            WHERE p.edition_id=d.id AND c.listed=1 AND c.state NOT IN ('withdrawn','removed')
            {membership} {filtering}
        ) ORDER BY d.starts DESC, d.id DESC
    """)


def projection(edition, user, verified):
    consent = "" if user else "AND c.public_consent=1"
    filtering = "AND c.state='verified'" if verified else ""
    rows = all_rows(f"""
        SELECT p.id, p.display_name, p.avatar, p.preferred_track, c.id AS claim_id, c.state,
               a.title, a.priority, a.track
        FROM projects p JOIN claims c ON c.project_id=p.id JOIN awards a ON a.id=c.award_id
        WHERE p.edition_id=? AND c.listed=1 AND c.state NOT IN ('withdrawn','removed')
        {consent} {filtering} ORDER BY a.priority,a.id,c.id
    """, edition["id"])
    review = user and may_review({"edition_id": edition["id"], "review_group": edition["review_group"]})
    projects = {}
    for row in rows:
        pid = row["id"]
        entry = projects.setdefault(pid, {"id": pid, "name": row["display_name"], "avatar": row["avatar"],
                                          "preferred": row["preferred_track"], "awards": [],
                                          "repository": url_for("open_repository", project_id=pid)})
        entry["awards"].append({"id": row["claim_id"], "title": row["title"], "priority": row["priority"],
                                "track": row["track"], "state": row["state"], "review": bool(review)})
    for project in projects.values():
        preferred = project.pop("preferred")
        ranked = project["awards"]
        if edition["layout"] == "track":
            top = next((award for award in ranked if preferred and award["track"] == preferred), ranked[0])
            project["track"] = top["track"] or "综合奖项"
        else:
            top = ranked[0]
            project["track"] = ""
        project["rank"] = top
    return sorted(projects.values(), key=lambda row: (row["rank"]["priority"], row["name"], row["id"]))


def summary(row):
    return {key: row[key] for key in ("id", "event", "title", "layout", "unit")}


def register_board(app):
    @app.get(PREFIX)
    def root():
        return redirect(PREFIX + "/")

    @app.get(PREFIX + "/")
    def board():
        user = actor(False)
        return render_template("board.html", user=user, demo=request.args.get("demo") == "1")

    @app.get(PREFIX + "/board.json")
    def board_data():
        verified = request.args.get("verified") == "1"
        selection = request.args.get("edition", type=int)
        user = actor(False)
        if request.args.get("demo") == "1":
            editions, samples = demo()
            edition = next((edition for edition in editions if edition["id"] == selection), editions[0])
            return jsonify(edition=edition, editions=editions, signed_in=bool(user), projects=[
                project for project in samples[edition["id"]] if not verified or project["rank"]["state"] == "verified"
            ])
        editions = lineup(bool(user), verified)
        if selection:
            edition = load(EDITION + " WHERE d.id=?", selection)
            if edition["audience"] == "signed" and not user:
                abort(401, "此届赛事仅向登录用户展示。")
            if edition["id"] not in {row["id"] for row in editions}:
                editions = [edition, *editions]
        else:
            featured = one("SELECT value FROM settings WHERE key='featured_edition'")
            edition = next((row for row in editions if featured and row["id"] == featured["value"]),
                           editions[0] if editions else None)
        return jsonify(edition=summary(edition) if edition else None, editions=[summary(row) for row in editions],
                       signed_in=bool(user), projects=projection(edition, user, verified) if edition else [])

    @app.get(PREFIX + "/open/<int:project_id>")
    def open_repository(project_id):
        project = load("""SELECT p.*,d.audience FROM projects p
                          JOIN editions d ON d.id=p.edition_id WHERE p.id=?""", project_id)
        user = actor(False)
        if not user and project["audience"] == "signed":
            abort(404)
        consent = "" if user else "AND public_consent=1"
        if not one(f"""
            SELECT 1 FROM claims WHERE project_id=? AND listed=1 AND state NOT IN ('withdrawn','removed') {consent}
        """, project_id):
            abort(404)
        repo = upstream(f"/api/v1/repositories/{project['repository_id']}", token=g.token if user else None,
                        anonymous_missing=True)
        if not repo or repo.get("id") != project["repository_id"] or (not user and repo.get("private") is not False):
            abort(404, "该仓库需要相应的访问权限。")
        return redirect(repo_path(repo))
