"""Narrow HTTP client for the configured Gitea instance."""
import json
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

from flask import abort, current_app


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def upstream(path, *, token=None, form=None, anonymous_missing=False):
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None
    if form is not None:
        body = urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = Request(current_app.config["GITEA_ORIGIN"] + path, data=body, headers=headers)
    try:
        with build_opener(NoRedirect()).open(req, timeout=6) as response:
            return json.loads(response.read(2_000_000))
    except HTTPError as exc:
        if exc.code == 401 and token and not anonymous_missing:
            abort(401, "登录已失效，请重新连接 Gitea。")
        if exc.code in (401, 403, 404) and anonymous_missing:
            return None
        if exc.code in (403, 404):
            abort(404)
        if form is not None and exc.code in (400, 401):
            abort(400, "Gitea 授权失败，请重新登录。")
        abort(503, "Gitea 暂时无法响应。")
    except (URLError, TimeoutError, ValueError):
        abort(503, "Gitea 暂时无法响应。")


def repo_path(repo):
    name = repo.get("full_name", "")
    parts = name.split("/")
    if len(parts) != 2 or any(part in ("", ".", "..") for part in parts):
        abort(503, "Gitea 返回了无效的仓库路径。")
    return "/" + "/".join(quote(part, safe="") for part in parts)
