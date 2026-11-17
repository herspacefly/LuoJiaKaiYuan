#!/usr/bin/env python3
"""Create or inventory the fixed harmless T-B06 Gitea recovery fixture.

The tool talks only to a named local Gitea container.  It uses Gitea's official
CLI for operator identities and the container's private bridge address for API
requests.  Tokens/passwords are written only to an explicitly private ignored
path and are never printed or included in the backup bundle.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import urllib.parse


ORG = "b06-recovery"
ADMIN = "b06-recovery-admin"
READER = "b06-recovery-reader"
REPOSITORIES = ("public-fixture", "private-fixture")


class Refused(RuntimeError):
    pass


def run(command: list[str], *, input_bytes: bytes | None = None, timeout: int = 60) -> bytes:
    try:
        result = subprocess.run(command, input=input_bytes, capture_output=True,
                                timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Refused(f"command unavailable or timed out: {command[0]}") from exc
    if result.returncode:
        raise Refused(f"trusted local command failed: {command[-1]}")
    return result.stdout


def cli(container: str, arguments: list[str]) -> str:
    output = run(["docker", "exec", "--user", "1000:1000", container,
                  "/usr/local/bin/gitea", "-c", "/etc/gitea/app.ini",
                  "admin", "user", *arguments])
    return output.decode("utf-8", errors="strict")


def container_ip(container: str) -> str:
    raw = run(["docker", "inspect", container, "--format",
               "{{range .NetworkSettings.Networks}}{{println .IPAddress}}{{end}}"]).decode()
    addresses = [line.strip() for line in raw.splitlines() if line.strip()]
    if len(addresses) != 2 and len(addresses) != 3:
        # Gitea normally joins edge+data.  A B08 verification profile may add
        # one ingress network, but no host/public address is accepted here.
        raise Refused("unexpected Gitea network inventory")
    candidates = [address for address in addresses
                  if re.fullmatch(r"(?:10|172|192\.168)\.[0-9.]+", address)]
    if not candidates:
        raise Refused("no private Gitea bridge address")
    return candidates[0]


class Api:
    def __init__(self, host: str, token: str | None = None):
        self.host = host
        self.token = token

    def request(self, method: str, path: str, body=None, expected=(200,)):
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = "token " + self.token
        payload = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            payload = json.dumps(body, separators=(",", ":")).encode()
        connection = http.client.HTTPConnection(self.host, 3000, timeout=15)
        try:
            connection.request(method, path, body=payload, headers=headers)
            response = connection.getresponse()
            data = response.read(4 * 1024 * 1024)
        except OSError as exc:
            raise Refused("private Gitea API unavailable") from exc
        finally:
            connection.close()
        parsed = json.loads(data) if data else None
        if response.status not in expected:
            raise Refused(f"Gitea API {method} {path} returned {response.status}")
        return response.status, parsed


def validate_private_output(path: Path) -> None:
    if path.exists() or path.is_symlink():
        raise Refused("credential/report target already exists")
    if path.parent.is_symlink() or not path.parent.is_dir() or stat.S_IMODE(path.parent.stat().st_mode) & 0o077:
        raise Refused("output parent must be a real private directory")


def private_json(path: Path, value: dict) -> None:
    # Repeat the preflight at the final write to fail closed on path races.
    validate_private_output(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def parse_password(output: str) -> str:
    matches = re.findall(r"^generated random password is '(.*)'$", output, re.MULTILINE)
    if len(matches) != 1 or len(matches[0]) < 32:
        raise Refused("unexpected Gitea random-password response")
    return matches[0]


def create_user(container: str, username: str, *, admin: bool) -> tuple[str, str]:
    arguments = ["create", "--username", username, "--email", username + "@example.invalid",
                 "--random-password", "--random-password-length", "40", "--must-change-password=false"]
    arguments.append("--admin" if admin else "--restricted")
    password = parse_password(cli(container, arguments))
    scopes = "all" if admin else "read:repository,read:organization,read:issue,read:user"
    token = cli(container, ["generate-access-token", "--username", username,
                            "--token-name", "tb06-fixture-" + secrets.token_hex(4),
                            "--scopes", scopes, "--raw"]).strip()
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,128}", token):
        raise Refused("unexpected Gitea token response")
    return password, token


def create(container: str, credential_path: Path) -> dict:
    users = cli(container, ["list"])
    if any(name in users for name in (ADMIN, READER)):
        raise Refused("fixture identity already exists")
    admin_password, admin_token = create_user(container, ADMIN, admin=True)
    reader_password, reader_token = create_user(container, READER, admin=False)
    api = Api(container_ip(container), admin_token)
    api.request("POST", "/api/v1/orgs", {
        "username": ORG, "full_name": "T-B06 fixed harmless recovery fixture",
        "visibility": "public", "repo_admin_change_team_access": False}, expected=(201,))
    _, team = api.request("POST", f"/api/v1/orgs/{ORG}/teams", {
        "name": "Readers", "description": "T-B06 read-only recovery ACL",
        "permission": "read", "includes_all_repositories": False,
        "can_create_org_repo": False, "units": ["repo.code", "repo.issues", "repo.pulls"]}, expected=(201,))
    api.request("PUT", f"/api/v1/teams/{team['id']}/members/{READER}", expected=(204,))
    for name in REPOSITORIES:
        api.request("POST", f"/api/v1/orgs/{ORG}/repos", {
            "name": name, "description": "T-B06 fixed harmless persistent data",
            "private": name.startswith("private"), "auto_init": True,
            "default_branch": "main", "has_issues": True, "has_pull_requests": True}, expected=(201,))
        api.request("PUT", f"/api/v1/teams/{team['id']}/repos/{ORG}/{name}", expected=(204,))
        api.request("POST", f"/api/v1/repos/{ORG}/{name}/tags", {
            "tag_name": "v0.1.0", "target": "main", "message": "T-B06 recovery tag"}, expected=(201,))
    base = f"/api/v1/repos/{ORG}/private-fixture"
    api.request("POST", base + "/issues", {
        "title": "T-B06 persistent issue", "body": "Fixed harmless recovery evidence."}, expected=(201,))
    api.request("POST", base + "/branches", {
        "new_branch_name": "recovery-feature", "old_branch_name": "main"}, expected=(201,))
    _, main = api.request("GET", base + "/branches/main")
    api.request("POST", base + "/contents/recovery.txt", {
        "branch": "recovery-feature", "content": base64.b64encode(b"T-B06 fixed harmless content\n").decode(),
        "message": "docs: add T-B06 recovery fixture"}, expected=(201,))
    api.request("POST", base + "/pulls", {
        "title": "T-B06 persistent pull request", "body": "Fixed harmless recovery evidence.",
        "head": "recovery-feature", "base": "main"}, expected=(201,))
    credentials = {
        "version": "tb06-fixture-credentials-v1",
        "admin": {"username": ADMIN, "password": admin_password, "token": admin_token},
        "reader": {"username": READER, "password": reader_password, "token": reader_token},
        "pre_backup_main_sha": main["commit"]["id"],
    }
    private_json(credential_path, credentials)
    return inventory(container, admin_token, reader_token)


def git_value(container: str, repository: str, arguments: list[str]) -> str:
    path = f"/var/lib/gitea/git/repositories/{ORG}/{repository}.git"
    return run(["docker", "exec", "--user", "1000:1000", container,
                "git", "--git-dir", path, *arguments], timeout=120).decode().strip()


def inventory(container: str, admin_token: str, reader_token: str) -> dict:
    host = container_ip(container)
    admin = Api(host, admin_token)
    reader = Api(host, reader_token)
    objects = {}
    for name in REPOSITORIES:
        base = f"/api/v1/repos/{ORG}/{name}"
        _, repo = admin.request("GET", base)
        _, branch = admin.request("GET", base + "/branches/main")
        _, tags = admin.request("GET", base + "/tags")
        reader_status, reader_repo = reader.request("GET", base)
        head = git_value(container, name, ["rev-parse", "refs/heads/main"])
        git_value(container, name, ["fsck", "--full"])
        if branch["commit"]["id"] != head or len(tags) != 1 or tags[0]["name"] != "v0.1.0":
            raise Refused("repository SHA/tag inventory mismatch")
        objects[name] = {
            "private": repo["private"], "main_sha": head,
            "tag": {"name": tags[0]["name"], "commit_sha": tags[0]["commit"]["sha"]},
            "reader_permission": reader_repo.get("permissions"), "reader_status": reader_status,
        }
    base = f"/api/v1/repos/{ORG}/private-fixture"
    _, issues = admin.request("GET", base + "/issues?type=issues&state=all")
    _, pulls = admin.request("GET", base + "/pulls?state=all")
    _, teams = admin.request("GET", f"/api/v1/orgs/{ORG}/teams")
    return {
        "version": "tb06-fixture-inventory-v1",
        "organization": ORG,
        "repositories": objects,
        "issues": [{"number": item["number"], "title": item["title"], "state": item["state"]} for item in issues],
        "pulls": [{"number": item["number"], "title": item["title"], "state": item["state"],
                    "head": item["head"]["ref"], "base": item["base"]["ref"]} for item in pulls],
        "teams": [{"name": item["name"], "permission": item["permission"]} for item in teams],
        "attachments": "disabled-by-reviewed-config",
        "digest": "",
    }


def fresh_tokens(container: str) -> tuple[str, str]:
    tokens = []
    for username, scopes in ((ADMIN, "all"), (READER, "read:repository,read:organization,read:issue,read:user")):
        token = cli(container, ["generate-access-token", "--username", username,
                                "--token-name", "tb06-restored-" + secrets.token_hex(4),
                                "--scopes", scopes, "--raw"]).strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,128}", token):
            raise Refused("unexpected restored token response")
        tokens.append(token)
    return tokens[0], tokens[1]


def finalize(report: dict) -> dict:
    clean = dict(report)
    clean.pop("digest", None)
    report["digest"] = hashlib.sha256(json.dumps(clean, sort_keys=True,
                                                  separators=(",", ":")).encode()).hexdigest()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    create_parser = sub.add_parser("create")
    create_parser.add_argument("--credentials", type=Path, required=True)
    create_parser.add_argument("--report", type=Path, required=True)
    inventory_parser = sub.add_parser("inventory")
    inventory_parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        report_path = args.report.resolve()
        validate_private_output(report_path)
        if args.command == "create":
            credential_path = args.credentials.resolve()
            if credential_path == report_path:
                raise Refused("credential and report targets must differ")
            validate_private_output(credential_path)
            report = create(args.container, credential_path)
        else:
            admin_token, reader_token = fresh_tokens(args.container)
            report = inventory(args.container, admin_token, reader_token)
        private_json(report_path, finalize(report))
        print(json.dumps({"result": "PASS", "inventory_digest": report["digest"]}, sort_keys=True))
        return 0
    except (Refused, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"result": "FAIL", "reason": str(exc) if isinstance(exc, Refused) else type(exc).__name__}, sort_keys=True))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
