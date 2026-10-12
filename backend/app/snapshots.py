"""Copy an immutable Git tree as a single root commit, without checking out code."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from fastapi import HTTPException
from .config import ROOT, settings
from .gitea import git


def copy_tree(source, sha, destination, actor, branch="main"):
    executable = shutil.which("git")
    if not executable and Path("E:/Software_after2026/Git/cmd/git.exe").is_file():
        executable = "E:/Software_after2026/Git/cmd/git.exe"
    if not executable:
        raise HTTPException(503, "Git 客户端未安装，无法复制版本快照")
    if not settings.token:
        raise HTTPException(503, "Git 集成凭据未配置")
    base = settings.gitea_url.rstrip("/")
    environment = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_COUNT": "3",
        "GIT_CONFIG_KEY_0": "http.extraHeader", "GIT_CONFIG_VALUE_0": "Authorization: token " + settings.token,
        "GIT_CONFIG_KEY_1": "http.proxy", "GIT_CONFIG_VALUE_1": "",
        "GIT_CONFIG_KEY_2": "credential.helper", "GIT_CONFIG_VALUE_2": "",
        "GIT_AUTHOR_NAME": actor.username, "GIT_AUTHOR_EMAIL": actor.username + "@luojia.local",
        "GIT_COMMITTER_NAME": actor.username, "GIT_COMMITTER_EMAIL": actor.username + "@luojia.local"}
    temporary = ROOT / ".data" / "snapshots"
    temporary.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=temporary) as directory:
        def run(*arguments, input=None):
            try:
                result = subprocess.run([executable, *arguments], cwd=directory, env=environment,
                    input=input, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise HTTPException(503, "Git 快照复制超时或客户端无法启动，可以重试") from exc
            if result.returncode:
                # Never return subprocess output: credential headers can appear in Git diagnostics.
                raise HTTPException(502, "Git 快照复制失败，请确认源提交仍存在、服务可连接并重试")
            return result.stdout.strip()
        run("init", "--bare", "--initial-branch=main", ".")
        run("fetch", "--no-tags", base + f"/{source.gitea_owner}/{source.repo}.git", sha)
        tree = run("rev-parse", "FETCH_HEAD^{tree}")
        commit = run("commit-tree", tree, input="从选定版本导入文件快照\n")
        # No parents, tags, branches, reviews, or original commit metadata are transferred.
        run("push", base + f"/{destination.gitea_owner}/{destination.repo}.git", commit + ":refs/heads/" + branch)
        return commit


def ensure_repository(project, actor, *, empty, marker=None):
    try:
        existing = git.request("GET", git.repo_path(project))
        if marker and existing.get("description") != marker:
            raise HTTPException(409, "Gitea 已有同名仓库，任务不会接管；请更换仓库标识")
    except HTTPException as exc:
        if exc.status_code != 404:
            raise
        git.request("POST", "/user/repos", actor=actor, json={"name": project.repo, "description": marker or project.summary,
            "private": True, "auto_init": not empty, "default_branch": "main"})
    git.ensure_hook(project)


def initialize_snapshot(source, sha, destination, actor):
    ensure_repository(destination, actor, empty=True)
    try:
        branch = git.request("GET", git.repo_path(destination) + "/branches/main")
    except HTTPException as exc:
        if exc.status_code not in (404, 409):
            raise
        return copy_tree(source, sha, destination, actor)
    # A retry after push must never replace a user-modified destination branch.
    copied = branch["commit"]["id"]
    if not same_tree(source, sha, destination, copied):
        raise HTTPException(409, "目标仓库已有不同内容，任务不会覆盖；请使用新的仓库标识")
    return copied


def same_tree(source, sha, destination, copied):
    from urllib.parse import quote
    original = git.request("GET", git.repo_path(source) + "/git/commits/" + quote(sha, safe=""))
    duplicate = git.request("GET", git.repo_path(destination) + "/git/commits/" + quote(copied, safe=""))
    # Root tree hashes include binary files, executable bits, symlinks and gitlinks.
    original_tree = original.get("tree") or original.get("commit", {}).get("tree", {})
    duplicate_tree = duplicate.get("tree") or duplicate.get("commit", {}).get("tree", {})
    if not original_tree.get("sha") or not duplicate_tree.get("sha"):
        raise HTTPException(502, "Git 服务未返回完整文件树版本，暂时无法验证快照")
    return original_tree["sha"] == duplicate_tree["sha"]
