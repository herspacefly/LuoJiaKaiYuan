"""Bearer-authenticated extension; native Gitea cookies never grant this API access."""

import json
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import time
from werkzeug.exceptions import HTTPException
from urllib.parse import urlsplit
from flask import Flask, jsonify, request, send_from_directory
from services.integration.luojia_gitea.client import Client, GiteaError, validate_base
from .git_sync import SyncError, branch, upstream_url
from .queue import Queue

MESSAGES = {
    "OK": "同步完成。",
    "MERGE_CONFLICT": "发生冲突，需手动解决；合并已中止，未推送。",
    "MERGE_ABORT_FAILED": "合并中止失败，任务已终止并清理隔离工作目录，未推送。",
    "TARGET_CHANGED": "目标分支已被其他操作更新，请刷新后重试。",
    "NETWORK_ERROR": "网络或 TLS 连接失败。",
    "TIMEOUT": "同步超时。",
    "AUTH_FAILED": "凭据失效或上游需要读取授权。",
    "PERMISSION_DENIED": "凭据缺少仓库读写权限。",
    "NOT_FOUND_OR_NO_ACCESS": "上游不存在或读取授权不足。",
    "REPO_BUSY": "该仓库已有同步任务，请稍后再试。",
    "POLICY_CHANGED": "仓库或上游配置已改变，请重新提交。",
    "FORBIDDEN": "当前账号无仓库写入权限。",
    "NOT_FOUND": "仓库或任务不存在，或当前账号无权访问。",
    "UNAUTHENTICATED": "请配置有效的平台读写授权。",
    "WORKER_LOST": "Worker 中断且执行租约已过期；目标可能已更新，请检查后再提交。",
    "QUEUE_EXPIRED": "排队时间超过授权保留期，请重新提交。",
    "MERGE_FAILED": "无法自动合并上游，请查看诊断并人工确认历史。",
    "UPSTREAM_BRANCH_UNKNOWN": "无法确定上游默认分支，请配置 main、master 或明确分支。",
    "UPSTREAM_AUTH_REQUIRED": "上游需要读取授权，请填写该来源的只读 Token。",
    "CLEANUP_FAILED": "隔离工作目录清理失败，请联系维护者；不计为成功。",
    "WORKER_ERROR": "Worker 处理失败，请检查任务诊断。",
    "CANCELLED": "Worker 已停止；目标可能已更新，请检查后再提交。",
    "GITEA_UNAVAILABLE": "平台身份或权限接口暂不可用，已停止同步。",
    "UPSTREAM_NOT_CONFIGURED": "此仓库没有可用的外源地址，请登记上游后再同步。",
    "CREDENTIAL_HOST_MISMATCH": "上游凭据域名与实际来源不一致，已停止以免发送到错误平台。",
    "QUEUE_FULL": "任务队列已满，请稍后再试。",
    "RATE_LIMITED": "同步请求过于频繁，请稍后再试。",
    "BAD_REQUEST": "请求格式或上游 Token 格式不正确，请检查后重试。",
}


class Gitea:
    def __init__(self, origin, ca_file=None):
        self.origin = validate_base(origin.rstrip("/") + "/api/v1").removesuffix(
            "/api/v1"
        )
        self.ca = ca_file

    def identity(self, token):
        client = Client(
            self.origin + "/api/v1",
            lambda: token,
            ca_file=self.ca,
            retries=0,
            timeout=5,
        )
        try:
            user = client.get("/user")
        except GiteaError as e:
            raise SyncError(
                "UNAUTHENTICATED" if e.status in (401, 403) else "GITEA_UNAVAILABLE"
            ) from None
        # A successful HTTP response can still be malformed (e.g. a bad proxy).
        # Treat that as service failure, never as a usable identity or raw 500.
        if (
            not isinstance(user, dict)
            or type(user.get("id")) is not int
            or user["id"] <= 0
            or not isinstance(user.get("login"), str)
            or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}", user["login"])
        ):
            raise SyncError("GITEA_UNAVAILABLE")
        return user

    def authorized(self, token, repo_id, user=None):
        user = user or self.identity(token)
        client = Client(
            self.origin + "/api/v1",
            lambda: token,
            ca_file=self.ca,
            retries=0,
            timeout=5,
        )
        try:
            repo = client.get("/repositories/" + str(repo_id))
        except GiteaError as e:
            raise SyncError(
                "UNAUTHENTICATED"
                if e.status == 401
                else "NOT_FOUND" if e.status in (403, 404) else "GITEA_UNAVAILABLE"
            ) from None
        if (
            not isinstance(repo, dict)
            or type(repo.get("id")) is not int
            or not isinstance(repo.get("permissions"), dict)
            or type(repo["permissions"].get("push")) is not bool
        ):
            raise SyncError("GITEA_UNAVAILABLE")
        if (
            type(user.get("id")) is not int
            or repo["id"] != repo_id
            or not repo["permissions"]["push"]
        ):
            raise SyncError("NOT_FOUND")
        if repo.get("archived") or repo.get("mirror"):
            raise SyncError("READ_ONLY_REPOSITORY")
        full_name = repo.get("full_name", "")
        if (
            not isinstance(full_name, str)
            or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", full_name)
            or ".." in full_name
        ):
            raise SyncError("GITEA_UNAVAILABLE")
        return user, repo

    def origin_url(self, repo):
        return self.origin + "/" + repo["full_name"] + ".git"


def policy_for(repo, config, registry):
    value = registry.get(str(repo["id"]))
    if value is None:
        original = repo.get("original_url")
        if not original:
            raise SyncError("UPSTREAM_NOT_CONFIGURED")
        value = {"url": original, "branch": None}
    return {
        "url": upstream_url(
            value["url"],
            config.get("upstream_hosts", ["github.com", "gitlab.com", "codeberg.org"]),
        ),
        "branch": branch(value["branch"]) if value.get("branch") else None,
        "username": value.get("username", "x-access-token"),
    }


def create_app(config):
    config = dict(config)
    for name, default, maximum in [
        ("command_timeout", 300, 600),
        ("total_timeout", 1800, 1800),
    ]:
        value = config.setdefault(name, default)
        if type(value) is not int or not 1 <= value <= maximum:
            raise ValueError("Invalid task time budget")
    hosts = config.setdefault(
        "upstream_hosts", ["github.com", "gitlab.com", "codeberg.org"]
    )
    if (
        not isinstance(hosts, list)
        or not hosts
        or any(
            not isinstance(host, str) or not re.fullmatch(r"[a-z0-9.-]+", host)
            for host in hosts
        )
    ):
        raise ValueError("Invalid upstream hosts")
    folder = Path(config["work_root"])
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    if (
        folder.is_symlink()
        or folder.stat().st_uid != os.getuid()
        or folder.stat().st_mode & 0o077
    ):
        raise ValueError("Work directory must be private and owned by service UID")
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 8192
    public = config["public_origin"]
    parsed = urlsplit(public)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.path
        or parsed.query
        or parsed.fragment
        or parsed.username
    ):
        raise ValueError("HTTPS public_origin required")
    app.config["TRUSTED_HOSTS"] = [parsed.hostname]
    queue = Queue(config["state_dir"], config["encryption_key"])
    gitea = config.get("gitea") or Gitea(config["gitea_origin"], config.get("ca_file"))
    registry = {str(k): dict(v) for k, v in config["upstreams"].items()}
    for name, value in registry.items():
        if (
            not name.isdecimal()
            or int(name) <= 0
            or set(value) - {"url", "branch", "username"}
        ):
            raise ValueError("Invalid upstream registry")
        upstream_url(
            value["url"],
            config.get("upstream_hosts", ["github.com", "gitlab.com", "codeberg.org"]),
        )
        if value.get("branch"):
            branch(value["branch"])
        if not re.fullmatch(
            r"[A-Za-z0-9_.-]{1,100}", value.get("username", "x-access-token")
        ):
            raise ValueError("Invalid upstream username")
    app.extensions["sync"] = {
        "queue": queue,
        "gitea": gitea,
        "registry": registry,
        "config": config,
    }

    @app.before_request
    def boundary():
        # No cookie authentication, no cross-origin CORS, no secrets in URLs.
        if request.headers.get("Origin") not in (None, public):
            raise SyncError("BAD_ORIGIN")
        if request.headers.get("Sec-Fetch-Site") == "cross-site":
            raise SyncError("BAD_ORIGIN")
        if request.query_string:
            raise SyncError("BAD_REQUEST")

    @app.after_request
    def private(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.errorhandler(sqlite3.Error)
    def unavailable(error):
        return (
            jsonify(code="STATE_UNAVAILABLE", message="任务存储暂不可用，请稍后再试。"),
            503,
        )

    @app.errorhandler(HTTPException)
    def http_error(error):
        return (
            jsonify(code="HTTP_" + str(error.code), message="请求格式或路径不正确。"),
            error.code,
        )

    @app.errorhandler(SyncError)
    def failed(error):
        status = {
            "UNAUTHENTICATED": 401,
            "NOT_FOUND": 404,
            "BAD_ORIGIN": 403,
            "REPO_BUSY": 409,
            "IDEMPOTENCY_CONFLICT": 409,
            "POLICY_CHANGED": 409,
            "RATE_LIMITED": 429,
            "QUEUE_FULL": 503,
            "GITEA_UNAVAILABLE": 503,
        }.get(error.code, 400)
        return (
            jsonify(
                code=error.code, message=MESSAGES.get(error.code, "无法执行该请求。")
            ),
            status,
        )

    def token():
        value = request.headers.get("Authorization", "")
        if not value.startswith("Bearer "):
            raise SyncError("UNAUTHENTICATED")
        value = value[7:]
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,4096}", value):
            raise SyncError("UNAUTHENTICATED")
        return value

    def sync_manifest(repo, policy):
        return {
            "origin": gitea.origin_url(repo),
            "branch": branch(repo["default_branch"]),
            "upstream": policy,
        }

    def manifest_fingerprint(manifest):
        encoded = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    @app.get("/api/repos/<int:repo_id>/sync")
    def preview(repo_id):
        _, repo = gitea.authorized(token(), repo_id)
        policy = policy_for(repo, config, registry)
        manifest = sync_manifest(repo, policy)
        return jsonify(
            repository_id=repo_id,
            upstream_url=policy["url"],
            upstream_branch=policy["branch"],
            target_branch=manifest["branch"],
            expected_config=manifest_fingerprint(manifest),
        )

    @app.post("/api/repos/<int:repo_id>/sync")
    def enqueue(repo_id):
        access = token()
        actor, repo = gitea.authorized(access, repo_id)
        policy = policy_for(repo, config, registry)
        if not request.is_json:
            raise SyncError("BAD_REQUEST")
        try:
            body = request.get_json(silent=True)
        except RecursionError:
            raise SyncError("BAD_REQUEST") from None
        if not isinstance(body, dict) or set(body) - {
            "upstream_token",
            "upstream_host",
            "expected_config",
            "grant_expires",
        }:
            raise SyncError("BAD_REQUEST")
        source_token = body.get("upstream_token", "")
        if (
            not isinstance(source_token, str)
            # PATs for the supported providers are printable ASCII. Reject
            # controls/lone surrogates before encryption or OS environment use.
            or not re.fullmatch(r"[\x21-\x7e]{0,4096}", source_token)
        ):
            raise SyncError("BAD_REQUEST")
        if (
            source_token
            and body.get("upstream_host") != urlsplit(policy["url"]).hostname
        ):
            raise SyncError("CREDENTIAL_HOST_MISMATCH")
        key = request.headers.get("Idempotency-Key", "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{16,100}", key):
            raise SyncError("IDEMPOTENCY_REQUIRED")
        manifest = sync_manifest(repo, policy)
        if "expected_config" in body:
            expected = body["expected_config"]
            if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
                raise SyncError("BAD_REQUEST")
            if expected != manifest_fingerprint(manifest):
                raise SyncError("POLICY_CHANGED")
        credentials = {"platform_token": access, "upstream_token": source_token}
        if "grant_expires" in body:
            expires = body["grant_expires"]
            now = int(time.time())
            if type(expires) is not int or not now < expires <= now + 1800:
                raise SyncError("BAD_REQUEST")
            credentials["grant_expires"] = expires
        identifier = queue.enqueue(
            actor["id"],
            repo_id,
            hashlib.sha256(key.encode()).hexdigest(),
            manifest,
            credentials,
        )
        return jsonify(task_id=identifier, status="Queued"), 202

    @app.get("/api/tasks/<task_id>/status")
    def status(task_id):
        access = token()
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,100}", task_id):
            raise SyncError("NOT_FOUND")
        actor = gitea.identity(access)
        row = queue.get(task_id)
        if not row or actor["id"] != row["actor"]:
            raise SyncError("NOT_FOUND")
        gitea.authorized(access, row["repo"], user=actor)
        return jsonify(
            task_id=row["id"],
            status=row["state"],
            phase=row["phase"],
            code=row["code"],
            message=MESSAGES.get(
                row["code"],
                (
                    "同步中…"
                    if row["state"] in ("Queued", "Running")
                    else "同步失败，请查看任务诊断。"
                ),
            ),
            error_log=row["detail"] if row["state"] == "Failed" else "",
            target_may_have_changed=bool(row["changed"]),
        )

    @app.get("/sync-fork.js")
    def script():
        return send_from_directory(Path(__file__).parent / "static", "sync-fork.js")

    return app


def load_config():
    path = Path(os.environ["SYNC_CONFIG"])
    if path.is_symlink() or path.stat().st_mode & 0o077:
        raise ValueError("SYNC_CONFIG must be private 0600")
    config = json.loads(path.read_text())
    key = Path(config.pop("key_file"))
    if key.is_symlink() or key.stat().st_mode & 0o077:
        raise ValueError("encryption key must be private 0600")
    config["encryption_key"] = key.read_bytes().strip()
    return config


def application():
    return create_app(load_config())
