"""Use a disposable Gitea identity and private repository against the deployed service."""
import argparse
import base64
import http.cookiejar
from html.parser import HTMLParser
import json
import re
import secrets
import socket
import ssl
import subprocess
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import (
    HTTPCookieProcessor, HTTPSHandler, ProxyHandler, Request, build_opener,
)


class Form(HTMLParser):
    def __init__(self, text, action):
        super().__init__()
        self.action = action
        self.active = False
        self.fields = {}
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "form":
            self.active = urlsplit(fields.get("action", "")).path == self.action
        if self.active and tag == "input" and fields.get("type") == "hidden" and fields.get("name"):
            self.fields[fields["name"]] = fields.get("value", "")

    def handle_endtag(self, tag):
        if tag == "form":
            self.active = False


def verify(args):
    origin_host = urlsplit(args.origin).hostname
    dial = socket.create_connection

    def loopback(address, *opts, **kwargs):
        if address[0] == origin_host:
            return dial(("127.0.0.1", address[1]), *opts, **kwargs)
        return dial(address, *opts, **kwargs)

    socket.create_connection = loopback
    username = "awards-qa-" + secrets.token_hex(5)
    password = secrets.token_urlsafe(36)
    cookie = http.cookiejar.CookieJar()
    client = build_opener(ProxyHandler({}), HTTPSHandler(context=ssl.create_default_context(cafile=args.ca)),
                          HTTPCookieProcessor(cookie))
    basic = "Basic " + base64.b64encode((username + ":" + password).encode()).decode()

    def cli(*options):
        result = subprocess.run(("docker", "exec", "-u", "git", args.gitea, "gitea", "admin", "user", *options),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode:
            raise RuntimeError("Gitea fixture command failed: " + options[0])

    def request(path, data=None, auth=None, as_json=False):
        headers = {"Origin": args.origin, "Referer": args.origin + "/user/login", "Sec-Fetch-Site": "same-origin"}
        if auth:
            headers["Authorization"] = auth
        if data is not None:
            headers["Content-Type"] = "application/json" if as_json else "application/x-www-form-urlencoded"
            data = (json.dumps(data) if as_json else urlencode(data)).encode()
        req = Request(args.origin + path, headers=headers, data=data)
        try:
            with client.open(req, timeout=15) as response:
                return response.status, urlsplit(response.url).path, response.read().decode()
        except HTTPError as exc:
            return exc.code, urlsplit(exc.url).path, exc.read().decode()

    def check(ok, step):
        if not ok:
            raise RuntimeError("Live check failed: " + step)
        print("PASS " + step, flush=True)

    cli("create", "--username", username, "--email", username + "@" + args.domain,
        "--password", password, "--must-change-password=false")
    try:
        code, _, body = request("/api/v1/user/repos", {
            "name": "awards-private-smoke", "private": True, "auto_init": True,
        }, basic, True)
        check(code == 201 and json.loads(body)["private"] is True, "disposable private repository creation")
        repo = json.loads(body)
        path = "/" + repo["full_name"]
        settings = "/awards/repository/" + str(repo["id"])
        code, _, _ = request(settings)
        check(code == 401, "anonymous repository settings rejected")
        code, _, html = request("/awards/auth/login?next=" + settings)
        check(code == 200 and 'name="user_name"' in html, "awards redirects to native Gitea login")
        form = Form(html, "/user/login").fields
        form.update(user_name=username, password=password)
        code, endpoint, html = request("/user/login", form)
        if endpoint != "/login/oauth/authorize":
            code, endpoint, html = request("/awards/auth/login?next=" + settings)
        check(code == 200 and endpoint == "/login/oauth/authorize", "Gitea consent page")
        grant = Form(html, "/login/oauth/grant").fields
        check(bool(grant.get("client_id") and grant.get("state")), "Gitea authorization form")
        grant["granted"] = "true"
        code, endpoint, html = request("/login/oauth/grant", grant)
        check(code == 200 and endpoint == settings and "仓库获奖" in html and repo["name"] in html,
              "OAuth PKCE callback and Gitea private-repo owner ACL")
        code, _, html = request("/awards/repositories")
        check(code == 200 and repo["full_name"] in html, "private repository in owner workspace")
        code, _, html = request(path)
        check(code == 200 and 'data-repository="{}"'.format(repo["id"]) in html, "native repository context")
        code, _, html = request(path + "/settings")
        check(code == 200 and 'id="visibility-repo-modal"' in html, "native repository visibility modal")
        code, _, _ = request("/awards/manage")
        check(code == 403, "ordinary user cannot manage competitions")
        code, _, html = request("/awards/inbox")
        check(code == 200 and "暂无提醒" in html, "ordinary user can access inbox")
        code, _, html = request(settings + "/visibility.json")
        check(code == 200 and json.loads(html) == {"listed": 0}, "visibility reminder lookup")
        # The nav renders a CSRF field on the signed-in HTML shell.
        _, _, html = request("/awards/inbox")
        form = dict(re.findall(r'<input name="(csrf)" value="([^"]+)" type="hidden">', html))
        code, _, _ = request("/awards/auth/logout", form)
        check(code == 200 and request(settings)[0] == 401, "awards logout invalidates the session")
    finally:
        cli("delete", "--username", username, "--purge")
        socket.create_connection = dial
        print("Disposable Gitea identity and repository removed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("origin", "ca", "gitea", "domain"):
        parser.add_argument("--" + name, required=True)
    verify(parser.parse_args())
