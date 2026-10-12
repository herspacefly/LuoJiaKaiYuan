import base64
import re
from urllib.parse import quote
import httpx
from fastapi import HTTPException
from .config import settings


class Gitea:
    def download_attachment(self, path):
        if not re.fullmatch(r"/(?:attachments/[a-zA-Z0-9-]+|[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+/releases/download/[^/]+/[^/]+)", path):
            raise HTTPException(502, "附件路径无效")
        try:
            response = httpx.get(settings.gitea_url.rstrip("/") + path, headers={"Authorization": "token " + settings.token},
                                timeout=120, trust_env=False, follow_redirects=False)
            if response.status_code != 200:
                raise HTTPException(502, "附件下载失败")
            return response.content
        except httpx.HTTPError as exc:
            raise HTTPException(503, "附件服务暂时无法连接") from exc

    def binary(self, method, path, *, actor=None, files=None, params=None):
        """Use fixed API paths for assets and archives, never follow arbitrary URLs."""
        if not settings.token:
            raise HTTPException(503, "Gitea 尚未初始化")
        headers = {"Authorization": "token " + settings.token}
        if actor:
            headers["Sudo"] = actor.username
        try:
            with httpx.Client(timeout=120, trust_env=False, follow_redirects=False) as client:
                response = client.request(method, settings.gitea_url.rstrip("/") + "/api/v1" + path,
                                          headers=headers, files=files, params=params)
            if response.status_code >= 400:
                raise HTTPException(502, "Git 附件或下载服务请求失败")
            if method == "POST":
                return response.json()
            return response.content
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(503, "Git 附件服务暂时无法连接") from exc

    def request(self, method, path, *, actor=None, json=None, params=None, basic=None, timeout=25):
        headers = {"Accept": "application/json"}
        if basic is None:
            if not settings.token:
                raise HTTPException(503, "Gitea 尚未初始化，请运行启动脚本")
            headers["Authorization"] = "token " + settings.token
            if actor:
                headers["Sudo"] = actor.username
        try:
            with httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False) as client:
                response = client.request(method, settings.gitea_url.rstrip("/") + "/api/v1" + path,
                                          headers=headers, auth=basic, json=json, params=params)
            if response.status_code >= 400:
                if response.status_code == 401 and basic:
                    raise HTTPException(401, "账号或密码不正确")
                message = response.json().get("message", "Git 服务请求失败") if "json" in response.headers.get("content-type", "") else "Git 服务请求失败"
                if settings.token:
                    message = str(message).replace(settings.token, "[hidden]")
                raise HTTPException(response.status_code if response.status_code in (400, 403, 404, 409, 422) else 502,
                                    "Gitea: " + str(message)[:300])
            return response.json() if response.content else None
        except (httpx.HTTPError, ValueError) as exc:
            raise HTTPException(503, "Git 服务暂时无法连接，请检查 Gitea 状态") from exc

    def authenticate(self, username, password):
        return self.request("GET", "/user", basic=(username, password))

    def repo_path(self, project):
        return f"/repos/{quote(project.gitea_owner, safe='')}/{quote(project.repo, safe='')}"

    def tree(self, project, ref="main", actor=None):
        data = self.request("GET", self.repo_path(project) + "/git/trees/" + quote(ref, safe=""), actor=actor,
                            params={"recursive": "true"})
        if data.get("truncated"):
            raise HTTPException(413, "仓库文件过多，暂不支持完整分析")
        return [x for x in data.get("tree", []) if x.get("type") == "blob"]

    def file(self, project, path, ref="main", actor=None):
        validate_path(path)
        result = self.request("GET", self.repo_path(project) + "/contents/" + quote(path, safe="/"), actor=actor,
                              params={"ref": ref})
        if isinstance(result, list):
            raise HTTPException(400, "请选择文件")
        if result.get("size", 0) > 500_000:
            raise HTTPException(413, "单个文本文件上限为 500KB")
        try:
            result["text"] = base64.b64decode(result.get("content", "")).decode("utf-8")
        except (UnicodeDecodeError, ValueError):
            raise HTTPException(415, "仅支持 UTF-8 文本文件")
        return result

    def sources(self, project, ref, actor=None):
        from .analysis import language_for, ignored
        files = {}
        total = 0
        for item in self.tree(project, ref, actor):
            path = item["path"]
            if not language_for(path) or ignored(path):
                continue
            content = self.file(project, path, ref, actor)["text"]
            total += len(content.encode())
            if total > 1_500_000 or len(files) >= 100:
                raise HTTPException(413, "分析范围上限为 100 个源文件、总计 1.5MB；请移除依赖和生成文件")
            files[path] = content
        return files

    def diff(self, project, base, ref):
        """从两个固定版本读取实际文件，不能把 compare 的提交元数据当代码差异。"""
        import difflib
        from .analysis import ignored
        before = {item["path"]: item["sha"] for item in self.tree(project, base)}
        after = {item["path"]: item["sha"] for item in self.tree(project, ref)}
        changed = sorted(path for path in before.keys() | after.keys() if before.get(path) != after.get(path) and not ignored(path))
        if len(changed) > 50:
            raise HTTPException(413, "差异超过 50 个文件，请缩小改动范围")
        patches, skipped, size = [], [], 0
        for path in changed:
            try:
                old = self.file(project, path, base)["text"] if path in before else ""
                new = self.file(project, path, ref)["text"] if path in after else ""
            except HTTPException as exc:
                if exc.status_code == 415:
                    skipped.append(path)
                    continue
                raise
            patch = "".join(difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True),
                                               fromfile="a/" + path, tofile="b/" + path))
            size += len(patch)
            if size > 90_000:
                raise HTTPException(413, "实际代码差异超过模型上下文范围，请缩小改动范围")
            patches.append({"path": path, "status": "added" if path not in before else "deleted" if path not in after else "modified", "patch": patch})
        return {"base": base, "ref": ref, "files": patches, "binary_files": skipped,
                "note": "依赖和生成目录不参与分析；二进制文件只记录路径。"}

    def ensure_hook(self, project):
        if not settings.webhook_secret:
            raise HTTPException(503, "Git 操作追踪密钥尚未初始化，请运行启动脚本")
        endpoint = self.repo_path(project) + "/hooks"
        url = "http://127.0.0.1:8000/api/v1/hooks/gitea"
        hooks = self.request("GET", endpoint)
        if not any(x.get("config", {}).get("url") == url for x in hooks):
            self.request("POST", endpoint, json={"type": "gitea", "active": True, "events": ["push", "pull_request", "issues"],
                "config": {"url": url, "content_type": "json", "secret": settings.webhook_secret}})


def validate_path(path):
    if not path or path.startswith(("/", "\\")) or "\\" in path or "\x00" in path or any(x in ("..", ".", "") for x in path.split("/")):
        raise HTTPException(400, "文件路径无效")
    if path.split("/")[0].lower() == ".git":
        raise HTTPException(400, "不能编辑 Git 内部文件")


def validate_repo(name):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}", name):
        raise HTTPException(400, "仓库标识需为 1–80 位英文、数字、点、下划线或连字符")


git = Gitea()

