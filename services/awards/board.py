"""Minimal audience-filtered projections for the 2D and 3D awards boards."""
from flask import abort, g, jsonify, redirect, render_template, request, url_for

from .app import PREFIX, EDITION, actor, all_rows, load, may_review, one
from .gitea import repo_path, upstream


RANKED_AWARDS = """
    SELECT a.*, DENSE_RANK() OVER (
        PARTITION BY a.edition_id, CASE WHEN d.layout='track' THEN a.track ELSE '' END
        ORDER BY a.priority
    ) AS band
    FROM awards a JOIN editions d ON d.id=a.edition_id
"""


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
    descriptions = (
        "聚焦校园空间、科研数据和公益工具的学生开源作品展示。",
        "以城市生态、创意设计与应用开发为主题的跨赛道挑战。",
        "面向校园开发者，展示可复用组件、数字工具和协作项目。",
    )
    projects = {}
    for edition, titles, description in zip(editions, names, descriptions):
        year = int(edition["title"][:4])
        edition.update(event_id=edition["id"], year=year, starts=f"{year}-05-01",
                       description=description, count=len(titles))
        entries = []
        for index, name in enumerate(titles):
            level = min(3, 1 + (index + 1) // 2)
            track = ("创意设计" if index % 2 == 0 else "应用开发") if edition["layout"] == "track" else ""
            award = {"id": None, "title": ("一等奖", "二等奖", "三等奖")[level - 1], "priority": level,
                     "state": "verified" if index % 3 != 2 else "self", "track": track, "band": level}
            entries.append({"id": index + 1, "name": name, "avatar": "", "track": track,
                            "rank": award, "awards": [award], "repository": None})
        edition["verified_count"] = sum(project["rank"]["state"] == "verified" for project in entries)
        projects[edition["id"]] = entries
    return editions, projects


def catalog(signed_in):
    membership = "" if signed_in else "AND d.audience='public' AND c.public_consent=1"
    rows = all_rows(f"""
        WITH ranked_awards AS ({RANKED_AWARDS}), visible AS (
            SELECT p.edition_id,p.repository_id,c.state,a.band
            FROM projects p JOIN claims c ON c.project_id=p.id JOIN editions d ON d.id=p.edition_id
            JOIN ranked_awards a ON a.id=c.award_id
            WHERE c.listed=1 AND c.state NOT IN ('withdrawn','removed') {membership}
        )
        SELECT edition_id,COUNT(DISTINCT repository_id) AS count,
               COUNT(DISTINCT CASE WHEN state='verified' THEN repository_id END) AS verified_count,
               0 AS repositories, 0 AS high
        FROM visible GROUP BY edition_id
        UNION ALL
        SELECT NULL,0,0,COUNT(DISTINCT repository_id),COALESCE(SUM(band=1),0) FROM visible
    """)
    counts = {row["edition_id"]: row for row in rows}
    editions = [row for row in all_rows(EDITION + " ORDER BY d.starts DESC,d.id DESC") if row["id"] in counts]
    totals = counts[None]
    return editions, counts, {
        "events": len({row["event_id"] for row in editions}),
        "repositories": totals["repositories"], "high": totals["high"],
    }


def projection(edition, user, verified):
    consent = "" if user else "AND c.public_consent=1"
    rows = all_rows(f"""
        WITH ranked_awards AS ({RANKED_AWARDS})
        SELECT p.id, p.display_name, p.avatar, p.preferred_track, c.id AS claim_id, c.state,
               a.title, a.priority, a.track, a.band
        FROM projects p JOIN claims c ON c.project_id=p.id JOIN ranked_awards a ON a.id=c.award_id
        WHERE p.edition_id=? AND c.listed=1 AND c.state NOT IN ('withdrawn','removed')
        {consent} ORDER BY a.priority,a.id,c.id
    """, edition["id"])
    review = user and may_review({"edition_id": edition["id"], "review_group": edition["review_group"]})
    projects = {}
    for row in rows:
        pid = row["id"]
        entry = projects.setdefault(pid, {"id": pid, "name": row["display_name"], "avatar": row["avatar"],
                                          "preferred": row["preferred_track"], "awards": [],
                                          "repository": url_for("open_repository", project_id=pid)})
        entry["awards"].append({"id": row["claim_id"], "title": row["title"], "priority": row["priority"],
                                "track": row["track"], "band": row["band"], "state": row["state"], "review": bool(review)})
    visible = []
    for project in projects.values():
        preferred = project.pop("preferred")
        ranked = project["awards"]
        if verified:
            project["all_awards"] = ranked
            ranked = [award for award in ranked if award["state"] == "verified"]
            if not ranked:
                continue
            project["awards"] = ranked
        if edition["layout"] == "track":
            top = next((award for award in ranked if preferred and award["track"] == preferred), ranked[0])
            project["track"] = top["track"] or "综合奖项"
        else:
            top = ranked[0]
            project["track"] = ""
        project["rank"] = top
        visible.append(project)
    return sorted(visible, key=lambda row: (row["rank"]["priority"], row["name"], row["id"]))


def summary(row, counts):
    info = {key: row[key] for key in ("id", "event_id", "event", "title", "layout", "unit", "starts")}
    count = counts.get(row["id"])
    return {**info, "year": int(row["starts"][:4]), "count": count["count"] if count else 0,
            "verified_count": count["verified_count"] if count else 0}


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
            stats = {"events": len(editions), "repositories": sum(len(group) for group in samples.values()),
                     "high": sum(p["rank"]["band"] == 1 for group in samples.values() for p in group)}
            return jsonify(edition=edition, editions=editions, signed_in=bool(user), stats=stats, projects=[
                project for project in samples[edition["id"]] if not verified or project["rank"]["state"] == "verified"
            ])
        editions, counts, stats = catalog(bool(user))
        if selection:
            edition = load(EDITION + " WHERE d.id=?", selection)
            if edition["audience"] == "signed" and not user:
                abort(401, "此届赛事仅向登录用户展示。")
            if edition["id"] not in {row["id"] for row in editions}:
                editions = [edition, *editions]
        else:
            featured = one("SELECT value FROM settings WHERE key='featured_edition'")
            options = [row for row in editions if not verified or counts[row["id"]]["verified_count"]]
            edition = next((row for row in options if featured and row["id"] == featured["value"]),
                           options[0] if options else (editions[0] if editions else None))
        return jsonify(edition=summary(edition, counts) if edition else None, editions=[summary(row, counts) for row in editions],
                       signed_in=bool(user), stats=stats, projects=projection(edition, user, verified) if edition else [])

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
