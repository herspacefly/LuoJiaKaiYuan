"""Awards-scoped organization, catalog and per-edition assignments."""
from datetime import date
from urllib.parse import quote

from flask import abort, flash, g, redirect, render_template, request, url_for

from .app import (
    EDITION, PREFIX, actor, all_rows, checked, choice, edition_role, load, manager, number,
    one, reviewer_ids, site_admin, text_field, write,
)
from .gitea import upstream


def unit_id():
    return load("SELECT id FROM units WHERE id=?", number("unit"))["id"]


def account(login):
    user = upstream("/api/v1/users/" + quote(login, safe=""), token=g.token)
    if type(user.get("id")) is not int or not user.get("login"):
        abort(400, "请选择有效的 Gitea 用户。")
    return user


def ids(name):
    values = request.form.getlist(name, type=int)
    if len(values) > 40 or any(value <= 0 for value in values):
        abort(400, "审核账号上限为 40 个。")
    return set(values)


def eligible_members(unit):
    return {r["user_id"] for r in all_rows("SELECT user_id FROM members WHERE unit_id=? AND review=1", unit)}


def clear_claimants(edition, members, reset=False):
    for case in all_rows("""
        SELECT ca.id, ca.claimant FROM cases ca JOIN claims c ON ca.claim_id=c.id
        JOIN projects p ON p.id=c.project_id
        WHERE ca.closed IS NULL AND ca.claimant IS NOT NULL AND p.edition_id=?
    """, edition):
        if reset or case["claimant"] not in members:
            write("UPDATE cases SET claimant=NULL WHERE id=?", case["id"])


def setup(requested_edition, admin):
    edition = load(EDITION + " WHERE d.id=?", requested_edition)
    manager(edition)
    policy = choice("audience", ("signed", "public"))
    layout = choice("layout", ("rank", "track"))
    evidence = choice("evidence", ("either", "link", "file", "both"))
    mode = choice("mode", ("direct", "group"))
    unit = edition["unit_id"]
    publisher = edition["publisher"]
    if admin and request.form.get("publisher"):
        publisher = number("publisher")
        if not one("SELECT 1 FROM members WHERE unit_id=? AND user_id=? AND publish=1", unit, publisher):
            abort(400, "接任者必须有该单位的发布资格。")
    group_id = None
    if mode == "group":
        group = load("SELECT * FROM review_groups WHERE id=?", number("group"))
        if not admin and group["unit_id"] != unit:
            abort(403)
        group_id = group["id"]
        if not reviewer_ids(requested_edition, group_id):
            abort(400, "请选择至少有一名合资格组员的审核组。")
    else:
        by_user = {}
        for entry in request.form.getlist("reviewers"):
            try:
                assigned_unit, user = map(int, entry.split(":", 1))
            except ValueError:
                abort(400)
            if (not admin and assigned_unit != unit) or user not in eligible_members(assigned_unit):
                abort(403, "请选择有审核资格且在授权范围内的账号。")
            by_user[user] = assigned_unit
        if not 1 <= len(by_user) <= 40:
            abort(400, "请指定 1 至 40 名审核人。")
        write("DELETE FROM reviewers WHERE edition_id=?", edition["id"])
        for user, assigned_unit in by_user.items():
            write("INSERT INTO reviewers VALUES (?,?,?)", edition["id"], user, assigned_unit)
    if edition["audience"] == "public" and policy == "signed":
        write("""UPDATE claims SET public_consent=0
                 WHERE project_id IN (SELECT id FROM projects WHERE edition_id=?)""", edition["id"])
    write("UPDATE editions SET audience=?,layout=?,evidence=?,requirements=?,review_group=?,publisher=? WHERE id=?",
          policy, layout, evidence, text_field("requirements", 1600, False), group_id, publisher, edition["id"])
    clear_claimants(edition["id"], reviewer_ids(edition["id"], group_id), edition["review_group"] != group_id)


def register_management(app):
    @app.get(PREFIX + "/suggest")
    def suggest():
        actor()
        return render_template("suggest.html")

    @app.post(PREFIX + "/suggest")
    def suggest_create():
        if one("""SELECT COUNT(*) FROM suggestions WHERE actor=? AND created>datetime('now','-1 day')""",
               actor()["id"])[0] >= 10:
            abort(429, "今天的建议次数已达上限。")
        write("INSERT INTO suggestions(actor,name,details) VALUES (?,?,?)", actor()["id"],
              text_field("name"), text_field("details", 1600))
        flash("收录建议已提交，赛事管理人员可以受理。")
        return redirect(url_for("suggest"), code=303)

    @app.get(PREFIX + "/manage")
    def manage():
        user = actor()
        admin = site_admin()
        units = all_rows("SELECT * FROM units ORDER BY name") if admin else all_rows("""
            SELECT u.* FROM units u JOIN members m ON u.id=m.unit_id
            WHERE user_id=? AND publish=1 ORDER BY u.name
        """, user["id"])
        if not admin and not units:
            abort(403, "当前账号没有赛事发布资格。")
        members = all_rows("SELECT m.*,u.name AS unit FROM members m JOIN units u ON u.id=m.unit_id ORDER BY u.name,m.login")
        groups = all_rows("SELECT rg.*,u.name AS unit FROM review_groups rg JOIN units u ON u.id=rg.unit_id ORDER BY u.name,rg.name")
        editions = all_rows(EDITION + " ORDER BY d.starts DESC,d.id DESC")
        if not admin:
            allowed = {u["id"] for u in units}
            members = [m for m in members if m["unit_id"] in allowed]
            groups = [row for row in groups if row["unit_id"] in allowed]
            editions = [e for e in editions if e["unit_id"] in allowed and e["publisher"] == user["id"]]
        selected = next((e for e in editions if e["id"] == request.args.get("edition", type=int)), None)
        awards = all_rows("SELECT * FROM awards WHERE edition_id=? ORDER BY priority,id", selected["id"]) if selected else []
        assigned = all_rows("SELECT user_id,unit_id FROM reviewers WHERE edition_id=?", selected["id"]) if selected else []
        suggestions = all_rows("SELECT * FROM suggestions WHERE accepted_edition IS NULL ORDER BY id DESC LIMIT 100")
        recommendation = one("SELECT value FROM settings WHERE key='featured_edition'")
        memberships = {(r["group_id"], r["user_id"]) for r in all_rows("SELECT * FROM group_members")} if admin else set()
        return render_template("manage.html", admin=admin, units=units, members=members, groups=groups,
                               editions=editions, selected=selected, awards=awards, suggestions=suggestions,
                               assigned={(r["unit_id"], r["user_id"]) for r in assigned},
                               recommendation=recommendation["value"] if recommendation else None,
                               memberships=memberships)

    @app.post(PREFIX + "/manage")
    def manage_action():
        user = actor()
        admin = site_admin()
        action = choice("action", ("unit", "member", "group", "group_members", "edition",
                                   "settings", "award", "rank", "recommend", "accept"))
        selected = None
        if action in ("unit", "member", "group", "group_members", "recommend") and not admin:
            abort(403)
        if action == "unit":
            write("INSERT INTO units(name) VALUES (?)", text_field("name", 100))
        elif action == "member":
            unit = unit_id()
            member = account(text_field("login", 100))
            write("""INSERT INTO members VALUES (?,?,?,?,?) ON CONFLICT(unit_id,user_id)
                     DO UPDATE SET login=excluded.login,publish=excluded.publish,review=excluded.review""",
                  unit, member["id"], member["login"], checked("publish"), checked("review"))
            for edition in all_rows("SELECT id,review_group FROM editions"):
                clear_claimants(edition["id"], reviewer_ids(edition["id"], edition["review_group"]))
        elif action in ("group", "group_members"):
            if action == "group":
                unit = unit_id()
                group = write("INSERT INTO review_groups(unit_id,name) VALUES (?,?)", unit, text_field("name", 100))
            else:
                row = load("SELECT * FROM review_groups WHERE id=?", number("group"))
                group, unit = row["id"], row["unit_id"]
            requested = ids("members")
            if not requested.issubset(eligible_members(unit)):
                abort(400, "组员必须是该单位内有审核资格的账号。")
            if not requested and one("SELECT 1 FROM editions WHERE review_group=?", group):
                abort(400, "仍有赛事使用此审核组，请先调整赛事分派。")
            write("DELETE FROM group_members WHERE group_id=?", group)
            for reviewer in requested:
                write("INSERT INTO group_members VALUES (?,?)", group, reviewer)
            for edition in all_rows("SELECT id FROM editions WHERE review_group=?", group):
                clear_claimants(edition["id"], requested)
        elif action == "edition":
            unit = unit_id()
            role = edition_role(unit)
            if not admin and (not role or not role["publish"]):
                abort(403)
            initial = number("initial_reviewer") if request.form.get("initial_reviewer") else user["id"]
            if initial not in eligible_members(unit):
                abort(400, "请为该届赛事选择一名本单位审核人。")
            event = text_field("event", 100)
            starts = text_field("starts", 10)
            try:
                if date.fromisoformat(starts).isoformat() != starts:
                    raise ValueError()
            except ValueError:
                abort(400, "请填写有效的赛事开始日期。")
            write("INSERT INTO events(unit_id,name) VALUES (?,?) ON CONFLICT DO NOTHING", unit, event)
            event_id = one("SELECT id FROM events WHERE unit_id=? AND name=?", unit, event)["id"]
            selected = write("""INSERT INTO editions(event_id,title,starts,publisher,layout,audience,evidence)
                                VALUES (?,?,?,?,'rank','signed','either')""",
                             event_id, text_field("title", 100), starts, user["id"])
            write("INSERT INTO reviewers VALUES (?,?,?)", selected, initial, unit)
        else:
            selected = number("edition")
            edition = load(EDITION + " WHERE d.id=?", selected)
            manager(edition)
            if action == "settings":
                setup(selected, admin)
            elif action == "award":
                write("INSERT INTO awards(edition_id,track,title,priority) VALUES (?,?,?,?)", selected,
                      text_field("track", 80, False), text_field("award", 100), number("priority"))
            elif action == "rank":
                award = load("SELECT * FROM awards WHERE id=?", number("award_id"))
                if award["edition_id"] != selected:
                    abort(404)
                write("UPDATE awards SET priority=? WHERE id=?", number("priority"), award["id"])
            elif action == "accept":
                suggestion = load("SELECT * FROM suggestions WHERE id=?", number("suggestion"))
                if suggestion["accepted_edition"]:
                    abort(409, "该建议已受理。")
                if not one("SELECT id FROM awards WHERE edition_id=?", selected):
                    abort(400, "请先为该届赛事设置奖项。")
                write("UPDATE suggestions SET accepted_edition=? WHERE id=?", selected, suggestion["id"])
            else:
                value = None if checked("clear") else selected
                if value:
                    write("INSERT OR REPLACE INTO settings VALUES ('featured_edition',?)", value)
                else:
                    write("DELETE FROM settings WHERE key='featured_edition'")
        flash("设置已保存。")
        return redirect(url_for("manage", edition=selected), code=303)
