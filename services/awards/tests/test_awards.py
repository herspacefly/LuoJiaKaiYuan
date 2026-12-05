import io
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from cryptography.fernet import Fernet
from flask import abort

from services.awards.app import create_app, init_db


class AwardsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.origin = "https://code.example.edu"
        self.app = create_app({
            "TESTING": True, "ORIGIN": self.origin, "SECRET_KEY": "test-only",
            "DATABASE": str(Path(self.temp.name) / "awards.sqlite3"),
            "TOKEN_KEY": Fernet.generate_key(), "GITEA_ORIGIN": "https://gitea.invalid",
            "CLIENT_ID": "test", "CLIENT_SECRET": "test",
            "ASSISTANT_LINK_KEY": "a" * 64,
        })
        with self.app.app_context():
            init_db()
        self.users = {
            "owner": {"id": 1, "login": "owner"},
            "reviewer": {"id": 2, "login": "reviewer"},
            "admin": {"id": 3, "login": "admin", "is_admin": True},
            "other": {"id": 4, "login": "other"},
            "maintainer": {"id": 5, "login": "maintainer"},
        }
        self.repo = {
            "id": 100, "name": "project", "full_name": "org/project", "private": True,
            "owner": {"id": 99, "type": "Organization", "avatar_url": self.origin + "/avatars/ordinary-avatar"},
        }
        for module in ("app", "board", "manage", "workflow", "assistant"):
            p = patch("services.awards." + module + ".upstream", side_effect=self.gitea)
            p.start()
            self.addCleanup(p.stop)
        self.clients = {}
        for name in self.users:
            token = self.app.extensions["cipher"].encrypt(name.encode())
            self.sql("INSERT INTO sessions VALUES (?,?,9999999999)", name, token)
            client = self.app.test_client()
            with client.session_transaction(base_url=self.origin) as session:
                session.update(sid=name, csrf="test-csrf")
            self.clients[name] = client
        self.clients["anon"] = self.app.test_client()
        self.configure_catalog()

    def gitea(self, path, *, token=None, form=None, anonymous_missing=False):
        if path == "/api/v1/user":
            return self.users.get(token)
        if path == "/login/oauth/access_token":
            return {"access_token": "owner", "scope": "read:user read:repository", "expires_in": 3600}
        if path.startswith("/api/v1/users/"):
            return self.users[path.rsplit("/", 1)[-1]]
        if path == "/api/v1/repositories/100":
            if self.repo["private"] and token not in ("owner", "maintainer", "other"):
                return None
            return {**self.repo, "permissions": {"admin": token in ("owner", "maintainer"), "pull": True}}
        if path.startswith("/api/v1/user/repos?"):
            return [self.gitea("/api/v1/repositories/100", token=token)]
        abort(404)

    def sql(self, query, *args):
        with sqlite3.connect(self.app.config["DATABASE"]) as conn:
            return conn.execute(query, args).fetchall()

    def get(self, user, endpoint, expected=200):
        response = self.clients[user].get("/awards" + endpoint, base_url=self.origin)
        self.assertEqual(response.status_code, expected, response.get_data(as_text=True)[:1200])
        return response

    def post(self, user, endpoint, expected=303, **data):
        response = self.clients[user].post("/awards" + endpoint, base_url=self.origin,
                                           headers={"Origin": self.origin}, data={"csrf": "test-csrf", **data})
        self.assertEqual(response.status_code, expected, response.get_data(as_text=True)[:1200])
        return response

    def test_missing_or_invalid_numeric_fields_return_400_without_writing(self):
        before = self.sql("SELECT COUNT(*) FROM editions")
        for value in (None, "", "not-a-number", "1.5", "0", "-1", str(2**53)):
            with self.subTest(value=value):
                fields = {} if value is None else {"unit": value}
                self.post("admin", "/manage", expected=400, action="edition", **fields)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM editions"), before)

    def test_site_assistant_is_available_across_awards_pages(self):
        landing = self.get("anon", "/")
        self.assertIn('data-luojia-assistant', landing.get_data(as_text=True))
        self.assertIn('/assets/js/luojia-assistant.js', landing.get_data(as_text=True))
        self.assertIn("frame-src 'self'", landing.headers["Content-Security-Policy"])
        repository = self.get("owner", "/repository/100")
        self.assertIn('data-assistant-repository-id="100"', repository.get_data(as_text=True))
        health = self.get("anon", "/health.json")
        self.assertNotIn("frame-src", health.headers["Content-Security-Policy"])

    def test_form_documents_keep_same_origin_browser_posts_working(self):
        page = self.get("admin", "/manage")
        self.assertEqual(page.headers["Referrer-Policy"], "same-origin")
        self.assertEqual(self.get("anon", "/health.json").headers["Referrer-Policy"], "no-referrer")
        for origin in ("null", "https://other.example.edu"):
            response = self.clients["admin"].post(
                self.origin + "/awards/manage", headers={"Origin": origin},
                data={"csrf": "test-csrf", "action": "unit", "name": "Invalid origin"},
            )
            self.assertEqual(response.status_code, 403)
        self.assertEqual(self.sql("SELECT name FROM units WHERE name='Invalid origin'"), [])

    def test_workbench_claims_and_review_use_live_acl_and_bound_preview(self):
        calls = self.clients["anon"]
        path = self.origin + "/awards/assistant/repository/100/award/1.json"

        def headers(actor):
            return {"X-Awards-Link": "a" * 64, "Authorization": f"Bearer {actor}", "Origin": self.origin}

        self.assertEqual(calls.get(path).status_code, 404)
        self.assertEqual(calls.get(path, headers=headers("other")).status_code, 403)
        self.setup_edition()
        target = calls.get(path, headers=headers("owner")).json
        data = {"display_name": "珞珈项目", "listed": False, "public": False, "expected": target}
        self.assertEqual(calls.post(path, headers=headers("owner"), json=data).status_code, 201)
        self.assertEqual(calls.post(path, headers=headers("owner"), json=data).status_code, 409)
        self.post("owner", "/claim/1", action="proof", link="https://example.edu/results")
        review = self.origin + "/awards/assistant/case/1.json"
        self.assertEqual(calls.get(review, headers=headers("admin")).status_code, 403)
        state = calls.get(review, headers=headers("reviewer")).json
        result = calls.post(review, headers=headers("reviewer"), json={"action": "verified", "expected": state})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json["state"], "verified")
        self.assertEqual(calls.post(review, headers=headers("reviewer"), json={
            "action": "verified", "expected": state,
        }).status_code, 409)

    def configure_catalog(self):
        self.post("admin", "/manage", action="unit", name="赛事组")
        for account in ("admin", "reviewer", "maintainer"):
            self.post("admin", "/manage", action="member", unit="1", login=account,
                      publish="1" if account == "admin" else "", review="1")
        self.post("admin", "/manage", action="edition", unit="1", event="春季赛事",
                  title="2026 届", starts="2026-04-02")
        for title, rank, track in (("一等奖", 1, "开发"), ("二等奖", 2, "设计"), ("入围", 3, "开发")):
            self.post("admin", "/manage", action="award", edition="1", award=title, priority=rank, track=track)

    def setup_edition(self, audience="public", mode="direct", evidence="either", **extra):
        self.post("admin", "/manage", action="settings", edition=1, audience=audience,
                  layout="track", evidence=evidence, mode=mode, reviewers=["1:2"], **extra)

    def self_report(self, award=1, public=""):
        self.post("owner", "/repository/100", action="submit", award=award, display_name="珞珈项目",
                  listed="1", public=public)

    def test_native_repository_application_submits_multiple_events_to_review(self):
        endpoint = self.origin + "/awards/repository/100/application.json"
        self.setup_edition(evidence="both")
        self.post("admin", "/manage", action="edition", unit="1", event="秋季赛事",
                  title="2026 届", starts="2026-10-02", initial_reviewer=2)
        self.post("admin", "/manage", action="award", edition=2, award="金奖", priority=1, track="")
        owner = self.clients["owner"]
        headers = {"Origin": self.origin, "X-Luojia-Account": "1"}
        data = owner.get(endpoint, headers=headers).json
        self.assertEqual(data["repository"]["full_name"], "org/project")
        self.assertEqual({item["event"] for item in data["options"]}, {"春季赛事", "秋季赛事"})
        self.assertEqual(data["claims"], [])

        def submit(award, **extra):
            return owner.post(endpoint, headers=headers, data={
                "csrf": data["csrf"], "award": award, "display_name": "珞珈项目",
                "link": "https://example.edu/results", **extra,
            })

        self.assertEqual(submit(1).status_code, 400)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM projects"), [(0,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM claims"), [(0,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cases"), [(0,)])
        self.assertEqual(submit(1, file=(io.BytesIO(b"%PDF-1.4 fixture"), "award.pdf")).json["state"], "pending")
        self.assertEqual(submit(4).status_code, 201)
        self.assertEqual(submit(4).status_code, 409)
        self.assertEqual(self.sql("SELECT listed,public_consent FROM claims"), [(0, 0), (0, 0)])
        reported = owner.get(endpoint, headers=headers).json
        self.assertEqual({claim["event"] for claim in reported["claims"]}, {"春季赛事", "秋季赛事"})
        self.assertNotIn(1, [item["id"] for item in reported["options"]])
        self.assertNotIn(4, [item["id"] for item in reported["options"]])
        self.assertIn("春季赛事", self.get("reviewer", "/inbox").get_data(as_text=True))
        self.post("reviewer", "/case/1", action="verified")
        self.post("reviewer", "/case/2", action="supplement", reason="请补交证书")
        reported = owner.get(endpoint, headers=headers).json
        self.assertEqual(reported["claims"][0]["status"], "待补充材料")
        self.assertEqual(next(item for item in reported["options"] if item["id"] == 4)["proof_for"], 2)
        self.assertEqual(submit(1, proof_for=2).status_code, 404)
        self.assertEqual(submit(4, proof_for=2).status_code, 201)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM claims"), [(2,)])
        self.assertEqual(self.get("owner", "/repository/100/return", 302).location,
                         "/org/project?awards=application")

    def test_native_repository_application_checks_account_repository_acl_and_csrf(self):
        endpoint = self.origin + "/awards/repository/100/application.json"
        owner = self.clients["owner"]
        self.assertEqual(owner.get(endpoint, headers={"X-Luojia-Account": "2"}).status_code, 401)
        self.assertEqual(self.clients["other"].get(endpoint, headers={"X-Luojia-Account": "4"}).status_code, 403)
        self.assertEqual(self.clients["reviewer"].get(endpoint, headers={"X-Luojia-Account": "2"}).status_code, 404)
        self.assertEqual(self.clients["anon"].get(endpoint, headers={"X-Luojia-Account": "1"}).status_code, 401)
        for origin, csrf, account, status in (
            ("https://foreign.example", "test-csrf", "1", 403),
            (self.origin, "bad-csrf", "1", 403),
            (self.origin, "test-csrf", "2", 401),
        ):
            response = owner.post(endpoint, headers={"Origin": origin, "X-Luojia-Account": account},
                                  data={"csrf": csrf, "award": "1", "display_name": "报奖"})
            self.assertEqual(response.status_code, status, response.get_data(as_text=True))
            self.assertEqual(response.mimetype, "application/json")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM claims"), [(0,)])

    def test_self_report_and_verified_projection(self):
        self.get("other", "/repository/100", 403)
        self.get("maintainer", "/repositories")
        self.get("owner", "/repository/100")
        self.self_report()
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cases"), [(0,)])
        self.assertEqual(self.sql("SELECT COUNT(*) FROM notices"), [(0,)])
        public = self.get("anon", "/board.json").json
        self.assertEqual(public["projects"], [])
        self.assertEqual(public["stats"], {"events": 0, "repositories": 0, "high": 0})
        self.assertEqual(self.get("owner", "/board.json").json["projects"][0]["rank"]["state"], "self")
        self.setup_edition()
        self.assertEqual(self.get("anon", "/board.json").json["projects"], [])
        self.post("owner", "/claim/1", action="list", public="1")
        self.get("anon", "/open/1", 404)
        self.repo["private"] = False
        self.get("anon", "/open/1", 302)
        self.repo["private"] = True
        self.get("other", "/open/1", 302)
        self.get("owner", "/repository/100")
        self.self_report(2, public="1")
        self.post("owner", "/claim/2", action="proof", link="https://example.edu/results")
        self.assertEqual(self.sql("SELECT kind FROM notices WHERE recipient=3"), [("verify",)])
        self.get("admin", "/case/1", 403)
        self.get("reviewer", "/inbox")
        self.get("reviewer", "/case/1")
        self.post("reviewer", "/case/1", action="verified")
        board = self.get("anon", "/board.json").json
        self.assertEqual(board["stats"], {"events": 1, "repositories": 1, "high": 2})
        self.assertEqual(board["edition"]["year"], 2026)
        self.assertEqual(board["edition"]["verified_count"], 1)
        project = board["projects"][0]
        self.assertEqual(project["rank"]["priority"], 1)
        self.assertEqual(len(project["awards"]), 2)
        self.assertNotIn("repository_id", project)
        self.post("maintainer", "/repository/100", action="project", project=1, display_name="珞珈项目", track="开发")
        verified = self.get("anon", "/board.json?verified=1").json["projects"][0]
        self.assertEqual((verified["rank"]["priority"], verified["track"]), (2, "设计"))
        self.assertEqual([entry["state"] for entry in verified["awards"]], ["verified"])
        self.assertEqual([entry["state"] for entry in verified["all_awards"]], ["self", "verified"])
        self.post("owner", "/claim/2", action="correct", award=3, listed="1", public="1")
        self.assertEqual(self.sql("SELECT state FROM claims ORDER BY id"), [("self",), ("withdrawn",), ("self",)])
        self.assertEqual(self.sql("SELECT outcome FROM cases"), [("verified",)])
        self.get("owner", "/repository/100")

    def test_group_evidence_report_and_permission_changes(self):
        self.post("admin", "/manage", action="group", unit=1, name="共审")
        self.post("admin", "/manage", action="group_members", group=1, members=[2, 5])
        self.setup_edition(mode="group", evidence="both", group=1)
        self.self_report(public="1")
        self.post("owner", "/claim/1", expected=400, action="proof", link="https://example.edu/official")
        self.post("owner", "/claim/1", action="proof", link="https://example.edu/official",
                  file=(io.BytesIO(b"%PDF-1.4 fixture"), "award.pdf"))
        self.get("other", "/proof/1", 403)
        self.get("reviewer", "/proof/1")
        self.post("reviewer", "/case/1", expected=409, action="verified")
        self.post("reviewer", "/case/1", action="take")
        self.post("maintainer", "/case/1", expected=409, action="take")
        self.post("admin", "/manage", action="group_members", group=1, members=[5])
        self.get("reviewer", "/proof/1", 404)
        self.assertEqual(self.sql("SELECT claimant FROM cases"), [(None,)])
        self.post("maintainer", "/case/1", action="take")
        self.post("maintainer", "/case/1", action="supplement", reason="缺少作品名称")
        self.assertEqual(self.get("anon", "/board.json").json["projects"][0]["rank"]["state"], "supplement")
        self.post("other", "/report/1", reason="公示与申报信息不同")
        self.post("admin", "/report/1", reason="核对了官方公示")
        self.assertEqual(self.sql("SELECT COUNT(*) FROM cases WHERE kind='report'"), [(1,)])
        self.post("maintainer", "/case/2", action="take")
        self.post("maintainer", "/case/2", expected=400, action="removed")
        self.post("maintainer", "/case/2", action="removed", reason="公示团队信息与材料不符")
        self.assertEqual(self.get("anon", "/board.json").json["projects"], [])
        self.get("owner", "/inbox")
        self.get("owner", "/proof/1")
        self.post("owner", "/repository/100", expected=409, action="submit", award=1, display_name="珞珈项目",
                  listed="1", public="1")

    def test_auth_boundary_and_catalog(self):
        self.get("anon", "/repository/100", 401)
        self.get("anon", "/board.json?edition=1", 401)
        self.get("anon", "/board.json?demo=1")
        self.post("other", "/manage", expected=403, action="unit", name="invalid")
        self.post("other", "/suggest", name="其他比赛", details="收录建议")
        self.post("admin", "/manage", action="accept", edition=1, suggestion=1)
        self.get("admin", "/manage?edition=1")
        self.get("owner", "/suggest")
        self.repo["owner"] = {"id": 1, "type": "User"}
        self.get("maintainer", "/repository/100", 403)
        self.get("owner", "/repository/100")
        response = self.clients["owner"].post("/awards/suggest", base_url=self.origin, data={"csrf": "test-csrf"})
        self.assertEqual(response.status_code, 403)
        login = self.get("anon", "/auth/login?next=/awards/repositories", 302)
        query = parse_qs(urlsplit(login.location).query)
        self.assertEqual(query["code_challenge_method"], ["S256"])
        endpoint = "/auth/callback?code=fake&state=" + query["state"][0]
        self.assertEqual(self.get("anon", endpoint, 302).location, "/awards/repositories")
        self.get("anon", endpoint, 400)

    def test_signed_in_handoff_preserves_return_path_and_guest_modes(self):
        board = self.get("anon", "/").get_data(as_text=True)
        self.assertIn("data-awards-login=", board)
        self.assertIn("award-board", board)
        demo = self.get("anon", "/?demo=1").get_data(as_text=True)
        self.assertNotIn("data-awards-login=", demo)
        protected = self.get("anon", "/manage?edition=1", 401).get_data(as_text=True)
        self.assertIn("data-awards-login=", protected)
        self.assertIn("edition%3D1", protected)
        denied = self.get("anon", "/auth/callback?error=access_denied", 400)
        self.assertNotIn("data-awards-login=", denied.get_data(as_text=True))
        self.assertEqual(self.get("anon", "/board.json?edition=1", 401).mimetype, "application/json")

    def test_handoff_binds_current_account_and_logout_allows_native_session_resume(self):
        target = "/awards/repositories?mode=claimed"
        for account, code in (("2", 403), ("1", 302)):
            login = self.get("anon", f"/auth/login?account={account}&next={target}", 302)
            query = parse_qs(urlsplit(login.location).query)
            callback = self.get("anon", "/auth/callback?code=fake&state=" + query["state"][0], code)
            if code == 403:
                self.assertNotIn("data-awards-login=", callback.get_data(as_text=True))
                self.get("anon", "/repositories", 401)
            else:
                self.assertEqual(callback.location, target)
        self.get("anon", "/repositories")
        with self.clients["anon"].session_transaction(base_url=self.origin + "/awards/") as session:
            session["csrf"] = "test-csrf"
        self.post("anon", "/auth/logout", expected=302)
        self.assertIn("data-awards-login=", self.get("anon", "/").get_data(as_text=True))
        self.assertIn("data-awards-login=", self.get("anon", "/repositories", 401).get_data(as_text=True))
        response = self.clients["anon"].get(self.origin + "/awards/repository/100/application.json",
                                            headers={"X-Luojia-Account": "1"})
        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main()
