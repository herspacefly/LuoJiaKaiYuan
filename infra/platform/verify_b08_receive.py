"""Real disposable T-B08 receive-protection exercise on the project server.

The harness creates one loopback-only Gitea container on the platform daemon,
uses the existing D08 controller on the B04 daemon, and removes every owned
container/workspace/socket at exit. Only reviewed fixed harmless objects are
used; repository content is never checked out or executed.
"""
from __future__ import annotations

import argparse
import base64
from http.cookies import SimpleCookie
from html.parser import HTMLParser
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import urllib.parse

HERE = Path(__file__).resolve().parent
REPOSITORY_ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import b08_admission
import b08_hooks


IMAGE = "sha256:d60f400a84b1b4d8483d494f4e77d17aba9765ef072e3ccfe42399a53e0ffb76"
CADDY_IMAGE = "sha256:5813f7eb9b94fac4970f9f576695fe1ed1d53d41586fd3eaa350caf7c4627d9c"
REPO_ROOT = "/var/lib/gitea/git/repositories/b08-admin/"
OWNER_LABEL = "org.luojia.b08.owner"
OWNER_VALUE = "t-b08-fixed-demo"


class Refused(Exception):
    pass


def require(condition, code):
    if not condition:
        raise Refused(code)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def validate_d08_root(root: Path, pins: dict) -> None:
    """Require the repository root and exact scanner bytes before creating fixtures."""
    scanner = root / 'infra/scanner'
    controller = b08_admission.secure_bytes(scanner / 'controller.py')
    activation = b08_admission.load_json_strict(b08_admission.secure_bytes(scanner / '.local/activation.json'))
    manifest = b08_admission.secure_bytes(scanner / '.local/context/manifest.json')
    require(sha(controller) == pins['controller_sha256'], 'D08_CONTROLLER_DRIFT')
    require(type(activation) is dict and all(activation.get(key) == pins[key]
            for key in ('source_commit', 'image_id', 'manifest_sha256')), 'D08_ACTIVATION_DRIFT')
    require(sha(manifest) == pins['manifest_sha256'], 'D08_MANIFEST_DRIFT')


def run(args, *, data=None, timeout=60, env=None, success=True):
    try:
        result = subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=timeout, env=env, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise Refused("COMMAND_UNAVAILABLE_OR_TIMEOUT") from None
    require(len(result.stdout) + len(result.stderr) <= 8 * 1024 * 1024, "COMMAND_OUTPUT_LIMIT")
    if success:
        require(result.returncode == 0, "COMMAND_FAILED:" + Path(args[0]).name)
    return result


def configuration():
    return f"""APP_NAME = 珞珈开源 T-B08 固定受限演示
RUN_USER = git
WORK_PATH = /var/lib/gitea
[database]
DB_TYPE = sqlite3
PATH = /var/lib/gitea/b08.db
[server]
HTTP_ADDR = 127.0.0.1
HTTP_PORT = 3000
ROOT_URL = http://127.0.0.1:3001/
DISABLE_SSH = false
START_SSH_SERVER = true
SSH_DOMAIN = 127.0.0.1
SSH_PORT = 2222
SSH_LISTEN_PORT = 2222
LFS_START_SERVER = false
[repository]
ROOT = /var/lib/gitea/git/repositories
DEFAULT_BRANCH = main
DISABLE_HTTP_GIT = false
DISABLE_MIGRATIONS = true
ENABLE_PUSH_CREATE_USER = false
ENABLE_PUSH_CREATE_ORG = false
DISABLED_REPO_UNITS = repo.wiki,repo.packages,repo.actions,repo.pulls
[repository.upload]
ENABLED = false
[security]
INSTALL_LOCK = true
SECRET_KEY = {secrets.token_hex(32)}
INTERNAL_TOKEN = {secrets.token_hex(32)}
DISABLE_GIT_HOOKS = true
DISABLE_WEBHOOKS = true
ONLY_ALLOW_PUSH_IF_GITEA_ENVIRONMENT_SET = true
[service]
DISABLE_REGISTRATION = true
REQUIRE_SIGNIN_VIEW = true
PASSWORD_COMPLEXITY = off
DEFAULT_ALLOW_CREATE_ORGANIZATION = false
[repository.signing]
INITIAL_COMMIT = never
CRUD_ACTIONS = never
WIKI = never
MERGES = never
[session]
PROVIDER = memory
[attachment]
ENABLED = false
[packages]
ENABLED = false
[actions]
ENABLED = false
[mirror]
ENABLED = false
[git]
MAX_GIT_DIFF_LINES = 1000
[git.config]
receive.fsckObjects = true
receive.maxInputSize = 536870912
transfer.fsckObjects = true
[log]
MODE = console
LEVEL = Warn
"""


class FormParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms = []
        self.current = None
        self.textarea = None

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "form":
            self.current = {"action": values.get("action", ""), "fields": {}}
            self.forms.append(self.current)
        elif self.current is not None and tag == "input" and values.get("name"):
            self.current["fields"][values["name"]] = values.get("value", "")
        elif self.current is not None and tag == "textarea" and values.get("name"):
            self.textarea = values["name"]
            self.current["fields"].setdefault(self.textarea, "")

    def handle_data(self, data):
        if self.current is not None and self.textarea:
            self.current["fields"][self.textarea] += data

    def handle_endtag(self, tag):
        if tag == "textarea":
            self.textarea = None
        elif tag == "form":
            self.current = None


def find_form(forms, required_fields, action_contains=None):
    """Select a same-origin HTML form by its semantic fields.

    Gitea versions differ on whether the login form repeats the current path in
    ``action`` or leaves it empty.  Field names are the stable contract; callers
    that submit to a parsed action can additionally require a root-relative path.
    """
    required = set(required_fields)
    for form in forms:
        action = form["action"]
        if not required.issubset(form["fields"]):
            continue
        if action_contains is None:
            return form
        if action.startswith("/") and action_contains in action:
            return form
    return None


class Demo:
    def __init__(self, policy: Path, fixture_pack: Path, fixture_manifest: Path,
                 d08_root: Path, python: Path, report: Path):
        self.policy = policy.resolve()
        self.fixture_pack = fixture_pack.resolve()
        self.fixture = json.loads(fixture_manifest.read_text())
        self.d08_root = d08_root.resolve()
        self.python = python.resolve()
        self.report_path = report
        self.name = "luojia-b08-" + secrets.token_hex(6)
        self.socket_dir = Path("/run") / self.name
        self.socket_path = self.socket_dir / "admission.sock"
        self.workspace = Path(tempfile.mkdtemp(prefix="luojia-b08-demo-"))
        os.chmod(self.workspace, 0o700)
        self.registry = self.workspace / "registry.json"
        self.controller_stdout = self.workspace / "controller.stdout"
        self.controller_stderr = self.workspace / "controller.stderr"
        self.controller = None
        self.created = False
        self.gateway_created = False
        self.checks = []
        self.passwords = {name: secrets.token_urlsafe(24) + "aA1!" for name in ("b08-admin", "b08-writer", "b08-reader")}
        self.users = {}
        self.repos = {}
        self.report = {
            "version": "tb08-real-receive-v1",
            "scope": "single-server-reviewed-fixed-harmless-demo",
            "result": "FAIL",
            "production_authorization": False,
            "container": self.name,
            "checks": self.checks,
        }

    def add(self, case, result="PASS", **actual):
        self.checks.append({"id": case, "result": result, **actual})

    def docker(self, args, **kwargs):
        return run(["docker", "--host", "unix:///var/run/docker.sock", *args],
                   env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root"}, **kwargs)

    def execute(self, args, **kwargs):
        return self.docker(["exec", "-i", self.name, *args], **kwargs)

    def write(self, path, raw: bytes, mode=0o600):
        require(path.startswith(("/tmp/", "/etc/gitea/", REPO_ROOT)), "WRITE_PATH")
        target = path.replace("'", "")
        require(target == path and "\n" not in path, "WRITE_PATH")
        command = f"umask 077; cat >'{path}'; chmod {mode:o} '{path}'"
        self.execute(["sh", "-c", command], data=raw)

    def preflight(self):
        require(os.geteuid() == 0, "ROOT_REQUIRED")
        policy_raw = b08_admission.secure_bytes(self.policy)
        policy = b08_admission.load_json_strict(policy_raw)
        require(policy["version"] == "tb08-receive-policy-v1", "POLICY_VERSION")
        validate_d08_root(self.d08_root, policy['d08'])
        require(self.fixture["version"] == "tb08-fixed-fixture-v1", "FIXTURE_VERSION")
        require(Path("/usr/bin/nsenter").is_file() and Path("/usr/bin/ssh").is_file(), "HOST_SSH_TOOLS_MISSING")
        pack = self.fixture_pack.read_bytes()
        require(len(pack) <= 8 * 1024 * 1024 and sha(pack) == self.fixture["pack_sha256"], "FIXTURE_PACK_DRIFT")
        image = json.loads(self.docker(["image", "inspect", IMAGE]).stdout)[0]
        require(image["Id"] == IMAGE and image["Architecture"] == "amd64", "GITEA_IMAGE_DRIFT")
        gateway = json.loads(self.docker(["image", "inspect", CADDY_IMAGE]).stdout)[0]
        require(gateway["Id"] == CADDY_IMAGE and gateway["Architecture"] == "amd64", "CADDY_IMAGE_DRIFT")
        self.report.update(policy_sha256=sha(policy_raw), fixture_pack_sha256=sha(pack), gitea_image=IMAGE)
        self.report["source_files_sha256"] = {name: sha((HERE / name).read_bytes()) for name in (
            "b08.Caddyfile", "b08_admission.py", "b08_hooks.py", "b08_hook.sh", "b08_sentinel.sh", "verify_b08_receive.py")}
        self.add("preflight", source="committed-policy-and-D08-fixed-pack")

    def start(self):
        self.socket_dir.mkdir(mode=0o710)
        os.chown(self.socket_dir, 0, 1000)
        args = [
            "create", "--name", self.name, "--label", f"{OWNER_LABEL}={OWNER_VALUE}",
            "--network", "none", "--read-only", "--user", "1000:1000", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges:true", "--memory", "768m", "--cpus", "1.0", "--pids-limit", "192",
            "--tmpfs", "/var/lib/gitea:rw,exec,nosuid,nodev,size=536870912,uid=1000,gid=1000,mode=755",
            "--tmpfs", "/etc/gitea:rw,nosuid,nodev,noexec,size=4194304,uid=1000,gid=1000,mode=755",
            "--tmpfs", "/tmp:rw,exec,nosuid,nodev,size=536870912,uid=1000,gid=1000,mode=1777",
            "--mount", f"type=bind,src={self.socket_dir},dst=/run/luojia-b08,readonly",
            "--entrypoint", "/bin/sh", IMAGE, "-c",
            "while [ ! -f /etc/gitea/app.ini ]; do sleep .1; done; while :; do /usr/local/bin/gitea --config /etc/gitea/app.ini web; sleep .2; done",
        ]
        self.docker(args)
        self.created = True
        self.docker(["start", self.name])
        self.write("/etc/gitea/app.ini", configuration().encode())
        self.wait_ready()
        inspect = json.loads(self.docker(["inspect", self.name]).stdout)[0]
        host = inspect["HostConfig"]
        require(host["NetworkMode"] == "none" and host["ReadonlyRootfs"] and not host["Privileged"], "GITEA_ISOLATION")
        mounts = inspect.get("Mounts", [])
        require(not host.get("Binds") and set((host.get("Tmpfs") or {})) == {"/var/lib/gitea", "/etc/gitea", "/tmp"},
                "GITEA_TMPFS_SCOPE")
        bind_mounts = [item for item in mounts if item.get("Type") == "bind"]
        require(all(item.get("Type") in {"bind", "tmpfs"} for item in mounts)
                and len(bind_mounts) == 1
                and bind_mounts[0].get("Source") == str(self.socket_dir)
                and bind_mounts[0].get("Destination") == "/run/luojia-b08"
                and bind_mounts[0].get("RW") is False, "GITEA_BIND_SCOPE")
        require(host["Memory"] == 768 * 1024 * 1024 and host["PidsLimit"] == 192, "GITEA_LIMITS")
        self.add("platform-isolation", bind="dedicated-admission-socket-directory-only", network="none")

    def start_gateway(self):
        config = self.workspace / "Caddyfile"
        raw = (HERE / "b08.Caddyfile").read_bytes()
        config.write_bytes(raw)
        config.chmod(0o444)
        self.docker(["create", "--name", self.name + "-gateway", "--label", f"{OWNER_LABEL}={OWNER_VALUE}",
                     "--network", "container:" + self.name, "--read-only", "--user", "1000:1000",
                     "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true", "--memory", "128m",
                     "--cpus", "0.5", "--pids-limit", "64", "--pull=never",
                     "--mount", f"type=bind,src={config},dst=/etc/caddy/Caddyfile,readonly",
                     "--tmpfs", "/data:rw,noexec,nosuid,nodev,size=4194304,uid=1000,gid=1000",
                     "--tmpfs", "/config:rw,noexec,nosuid,nodev,size=4194304,uid=1000,gid=1000",
                     "--entrypoint", "caddy", CADDY_IMAGE, "run", "--config", "/etc/caddy/Caddyfile", "--adapter", "caddyfile"])
        self.gateway_created = True
        self.docker(["start", self.name + "-gateway"])
        for _ in range(50):
            result = self.execute(["curl", "-fsS", "--max-time", "2", "http://127.0.0.1:3001/api/healthz"], success=False)
            if result.returncode == 0:
                self.add("entry-gateway", policy_sha256=sha(raw), image=CADDY_IMAGE,
                         bind="loopback-3001-only", backend="operator-only-loopback-3000", default="deny")
                return
            time.sleep(.1)
        raise Refused("GATEWAY_HEALTH_TIMEOUT")

    def wait_ready(self):
        for _ in range(160):
            result = self.execute(["curl", "-fsS", "--max-time", "2", "http://127.0.0.1:3000/api/healthz"], success=False)
            if result.returncode == 0:
                return
            time.sleep(0.25)
        raise Refused("GITEA_HEALTH_TIMEOUT")

    def api(self, method, path, payload=None, actor="b08-admin", expected=None, ingress=False):
        port = 3001 if ingress else 3000
        values = ["silent", "show-error", "noproxy = \"*\"", "max-time = \"20\"",
                  "url = " + json.dumps(f"http://127.0.0.1:{port}" + path),
                  "request = " + json.dumps(method),
                  "user = " + json.dumps(actor + ":" + self.passwords[actor]),
                  "write-out = \"\\n%{http_code}\""]
        if payload is not None:
            values.extend(["header = \"Content-Type: application/json\"",
                           "data = " + json.dumps(json.dumps(payload, separators=(",", ":")))])
        result = self.execute(["curl", "--config", "-"], data=("\n".join(values) + "\n").encode(), success=False)
        require(result.returncode == 0, "API_TRANSPORT")
        try:
            raw, status_raw = result.stdout.rsplit(b"\n", 1)
            status = int(status_raw)
            try:
                body = json.loads(raw) if raw else None
            except json.JSONDecodeError:
                body = raw.decode("utf-8", "replace")
        except (ValueError, json.JSONDecodeError):
            raise Refused("API_RESPONSE") from None
        if expected is not None:
            require(status in expected, "API_STATUS:" + path + ":" + str(status))
        return status, body

    def bootstrap(self):
        for name, password in self.passwords.items():
            command = "IFS= read -r password; exec /usr/local/bin/gitea --config /etc/gitea/app.ini admin user create " \
                      f"--username {name} --email {name}@example.invalid --password \"$password\" --must-change-password=false"
            if name == "b08-admin":
                command += " --admin"
            self.execute(["sh", "-c", command], data=(password + "\n").encode())
            status, user = self.api("GET", "/api/v1/users/" + name, expected=(200,))
            self.users[name] = user
        self.execute(["git", "init", "--bare", "/tmp/b08-source.git"])
        self.execute(["git", "--git-dir=/tmp/b08-source.git", "index-pack", "--stdin"], data=self.fixture_pack.read_bytes())
        self.host_source = self.workspace / "source.git"
        run(["git", "init", "--bare", str(self.host_source)])
        run(["git", "--git-dir=" + str(self.host_source), "index-pack", "--stdin"], data=self.fixture_pack.read_bytes())
        for oid in self.fixture["cases"]["clean-first-scan"]["expected"]["covered_objects"]:
            self.execute(["git", "--git-dir=/tmp/b08-source.git", "cat-file", "-e", oid + "^{object}"])
        self.add("identity-and-fixed-objects", users={name: row["id"] for name, row in self.users.items()}, object_count=self.fixture["object_count"])

    def create_repo(self, name, case, *, actor="b08-writer", seed=True):
        status, repo = self.api("POST", "/api/v1/user/repos", {"name": name, "private": True, "auto_init": False}, expected=(201,))
        self.api("PUT", f"/api/v1/repos/b08-admin/{name}/collaborators/{actor}", {"permission": "write"}, expected=(201, 204))
        packet = self.fixture["cases"][case]["packet"]
        starting = packet["snapshot"]["refs"] if packet["updates"] else {}
        if seed and starting:
            target = REPO_ROOT + name + ".git"
            self.execute(["git", "--git-dir=" + target, "index-pack", "--stdin"], data=self.fixture_pack.read_bytes())
            for ref, oid in sorted(starting.items()):
                self.execute(["git", "--git-dir=" + target, "update-ref", ref, oid, "0" * 40])
        row = {
            "repository_id": repo["id"], "owner": "b08-admin", "name": name,
            "pusher_id": self.users[actor]["id"], "pusher_name": actor,
            "scanner_case": case, "starting_refs": starting,
        }
        self.repos[name] = row
        return repo

    def create_scenarios(self):
        scenarios = {
            "b08-http-clean": "clean-first-scan",
            "b08-ssh-clean": "clean-first-scan",
            "b08-native-negative": "native-github-pat-negative",
            "b08-secret": "native-new-ref",
            "b08-ignore": "native-github-pat-ignore-attempt",
            "b08-history": "native-history-removed",
            "b08-renamed": "native-history-renamed",
            "b08-tag": "native-new-tag",
            "b08-cross-ref": "native-cross-ref",
            "b08-multi": "native-multi-ref",
            "b08-incremental": "native-incremental",
            "b08-delete": "clean-delete",
            "b08-fault-rules": "fault-missing-rules",
            "b08-fault-timeout": "fault-scan-timeout",
            "b08-fault-limit": "fault-object-limit",
            "b08-fault-tool": "fault-tool",
            "b08-size-equal": "clean-first-scan",
            "b08-size-over": "clean-first-scan",
            "b08-size-removed": "clean-first-scan",
            "b08-size-multi": "clean-first-scan",
            "b08-after-maintenance": "clean-first-scan",
        }
        for name, case in scenarios.items():
            self.create_repo(name, case)
        # These cases need Gitea's real receive/post-receive path to mark the
        # repository non-empty before API-level protection and merge checks.
        self.create_repo("b08-protected", "clean-first-scan", seed=False)
        self.create_repo("b08-merge", "clean-first-scan", seed=False)
        registry = {
            "version": "tb08-registry-v1",
            "policy_sha256": sha(self.policy.read_bytes()),
            "repositories": list(self.repos.values()),
        }
        self.registry.write_text(json.dumps(registry, sort_keys=True, separators=(",", ":")))
        os.chmod(self.registry, 0o600)
        self.add("registry", repositories=len(self.repos), unknown_repository="deny")

    def start_controller(self):
        stdout = self.controller_stdout.open("wb")
        stderr = self.controller_stderr.open("wb")
        self.controller = subprocess.Popen([
            str(self.python), str(HERE / "b08_admission.py"), "serve",
            "--policy", str(self.policy), "--registry", str(self.registry),
            "--d08-root", str(self.d08_root), "--python", str(self.python),
            "--socket", str(self.socket_path),
        ], stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
           env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"})
        stdout.close()
        stderr.close()
        for _ in range(100):
            if self.socket_path.is_socket():
                break
            if self.controller.poll() is not None:
                raise Refused("ADMISSION_START_FAILED")
            time.sleep(0.1)
        require(self.socket_path.is_socket(), "ADMISSION_SOCKET_TIMEOUT")
        info = self.socket_path.stat()
        require(info.st_uid == 0 and info.st_gid == 1000 and stat.S_IMODE(info.st_mode) == 0o660, "ADMISSION_SOCKET_MODE")
        self.add("admission-service", transport="root-owned-0660-unix-socket", public_listener=False)

    def install_hooks(self):
        hook, sentinel = b08_hooks.render(HERE / "b08_hook.sh", HERE / "b08_sentinel.sh")
        for name in self.repos:
            directory = REPO_ROOT + name + ".git/hooks/pre-receive.d/"
            self.write(directory + b08_hooks.HOOK_NAME, hook, 0o555)
            self.write(directory + b08_hooks.SENTINEL_NAME, sentinel, 0o555)
            target = REPO_ROOT + name + ".git"
            for key, value in b08_hooks.GIT_CONFIG.items():
                self.execute(["git", "--git-dir=" + target, "config", key, value])
            delegate = self.execute(["test", "-x", REPO_ROOT + name + ".git/hooks/pre-receive"], success=False)
            require(delegate.returncode == 0, "GITEA_DELEGATE_MISSING")
        self.hook = hook
        self.sentinel = sentinel
        self.verify_hooks()

    def verify_hooks(self):
        for name in self.repos:
            target = REPO_ROOT + name + ".git"
            for relative, expected in (("hooks/pre-receive", b08_hooks.DELEGATE),
                                       ("hooks/pre-receive.d/gitea", b08_hooks.NATIVE)):
                path = target + "/" + relative
                require(self.execute(["test", "-x", path], success=False).returncode == 0
                        and self.execute(["cat", path]).stdout == expected, "GITEA_HOOK_CHAIN_DRIFT")
            override = self.execute(["git", "--git-dir=" + target, "config", "--get", "core.hooksPath"], success=False)
            require(override.returncode == 1 and not override.stdout, "HOOKS_PATH_OVERRIDE")
            directory = REPO_ROOT + name + ".git/hooks/pre-receive.d/"
            for filename, raw in ((b08_hooks.HOOK_NAME, self.hook), (b08_hooks.SENTINEL_NAME, self.sentinel)):
                actual = self.execute(["sha256sum", directory + filename]).stdout.decode().split()[0]
                require(actual == sha(raw), "HOOK_DRIFT")
            target = REPO_ROOT + name + ".git"
            actual_config = {key: self.execute(["git", "--git-dir=" + target, "config", "--get", key]).stdout.decode().strip()
                             for key in b08_hooks.GIT_CONFIG}
            require(actual_config == b08_hooks.GIT_CONFIG, "GIT_CONFIG_DRIFT")
        self.add("global-hook-inventory", repository_count=len(self.repos), hook_sha256=sha(self.hook), sentinel_sha256=sha(self.sentinel))

    def push(self, repo, case, *, transport="http", atomic=True):
        packet = self.fixture["cases"][case]["packet"]
        updates = packet["updates"]
        if updates:
            refspecs = [(":" + row["ref"]) if row["new_oid"] == "0" * 40 else (row["new_oid"] + ":" + row["ref"]) for row in updates]
        else:
            refspecs = [oid + ":" + ref for ref, oid in sorted(packet["snapshot"]["refs"].items())]
        env = ["env", "HOME=/tmp/b08-client", "GIT_CONFIG_NOSYSTEM=1", "GIT_CONFIG_GLOBAL=/dev/null", "GIT_TERMINAL_PROMPT=0"]
        if transport == "http":
            remote = f"http://b08-writer:{urllib.parse.quote(self.passwords['b08-writer'], safe='')}@127.0.0.1:3001/b08-admin/{repo}.git"
        else:
            remote = f"ssh://git@127.0.0.1:2222/b08-admin/{repo}.git"
            inspect = json.loads(self.docker(["inspect", self.name]).stdout)[0]
            pid = inspect["State"]["Pid"]
            require(type(pid) is int and pid > 1, "GITEA_NAMESPACE_PID")
            command = f"/usr/bin/nsenter --target {pid} --net /usr/bin/ssh -F /dev/null -o BatchMode=yes " \
                      f"-o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile={self.host_known_hosts} " \
                      f"-i {self.host_writer_key} -p 2222"
            host_env = {"PATH": "/usr/bin:/bin", "HOME": str(self.workspace), "GIT_CONFIG_NOSYSTEM": "1",
                        "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_TERMINAL_PROMPT": "0", "GIT_SSH_COMMAND": command}
            return run(["git", "--git-dir=" + str(self.host_source), "-c", "core.hooksPath=/dev/null",
                        "-c", "credential.helper=", "push", "--atomic", "--porcelain", remote, *refspecs],
                       success=False, timeout=35, env=host_env)
        return self.execute([*env, "git", "--git-dir=/tmp/b08-source.git", "-c", "core.hooksPath=/dev/null",
                             "-c", "credential.helper=", "push", *(["--atomic"] if atomic else []), "--porcelain", remote, *refspecs],
                            success=False, timeout=35)

    def raw_push(self, repo, refspecs, *, force=False):
        remote = f"http://b08-writer:{urllib.parse.quote(self.passwords['b08-writer'], safe='')}@127.0.0.1:3001/b08-admin/{repo}.git"
        args = ["env", "HOME=/tmp/b08-client", "GIT_CONFIG_NOSYSTEM=1", "GIT_CONFIG_GLOBAL=/dev/null",
                "GIT_TERMINAL_PROMPT=0", "git", "--git-dir=/tmp/b08-source.git", "-c", "core.hooksPath=/dev/null",
                "-c", "credential.helper=", "push", "--atomic", "--porcelain"]
        if force:
            args.append("--force")
        return self.execute([*args, remote, *refspecs], success=False, timeout=50)

    def fixed_commit(self, tree, parent, message):
        command = ["env", "GIT_AUTHOR_NAME=T-B08", "GIT_AUTHOR_EMAIL=b08@example.invalid", "GIT_AUTHOR_DATE=@1 +0000",
                   "GIT_COMMITTER_NAME=T-B08", "GIT_COMMITTER_EMAIL=b08@example.invalid", "GIT_COMMITTER_DATE=@1 +0000",
                   "git", "--git-dir=/tmp/b08-source.git", "commit-tree", tree]
        if parent:
            command.extend(["-p", parent])
        command.extend(["-m", message])
        return self.execute(command).stdout.decode().strip()

    def size_commit(self, size, *, removed=False):
        script = (
            "set -eu; size=$1; blob=$(head -c \"$size\" /dev/zero | git --git-dir=/tmp/b08-source.git hash-object -w --stdin); "
            "printf '100644 blob %s\\tlarge.bin\\n' \"$blob\" | git --git-dir=/tmp/b08-source.git mktree"
        )
        tree = self.execute(["sh", "-c", script, "b08-size", str(size)], timeout=45).stdout.decode().strip()
        large = self.fixed_commit(tree, None, "fixed harmless size boundary")
        if not removed:
            return large
        empty = self.execute(["sh", "-c", "printf '' | git --git-dir=/tmp/b08-source.git mktree"]).stdout.decode().strip()
        return self.fixed_commit(empty, large, "remove fixed harmless size fixture")

    def refs(self, repo):
        result = self.execute(["git", "--git-dir=" + REPO_ROOT + repo + ".git", "for-each-ref", "--format=%(refname) %(objectname)"])
        return dict(line.split(" ", 1) for line in result.stdout.decode().splitlines())

    def prepare_ssh(self):
        self.execute(["mkdir", "-p", "/tmp/b08-client"])
        self.host_writer_key = self.workspace / "writer"
        self.host_known_hosts = self.workspace / "known_hosts"
        run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "b08-writer@example.invalid", "-f", str(self.host_writer_key)])
        self.add("ssh-client-key", kind="disposable-ed25519")
        public = self.host_writer_key.with_suffix(".pub").read_text().strip()
        self.api("POST", "/api/v1/user/keys", {"title": "b08-fixed-writer", "key": public}, actor="b08-writer", expected=(201,))
        self.add("ssh-account-key", actor="b08-writer", key_material_recorded=False)
        # APP_DATA_PATH defaults to WORK_PATH/data; Gitea creates its built-in
        # server keys below that path when none are supplied explicitly.
        host = self.execute(["cat", "/var/lib/gitea/data/ssh/gitea.ed25519.pub"]).stdout.decode().strip()
        self.host_known_hosts.write_text("[127.0.0.1]:2222 " + host + "\n")
        os.chmod(self.host_known_hosts, 0o600)
        self.add("ssh-known-host", host_key_sha256=sha(host.encode()))

    def receive_cases(self):
        self.prepare_ssh()
        positive = (("b08-http-clean", "clean-first-scan", "http"),
                    ("b08-ssh-clean", "clean-first-scan", "ssh"),
                    ("b08-native-negative", "native-github-pat-negative", "http"))
        for repo, case, transport in positive:
            before = self.refs(repo)
            result = self.push(repo, case, transport=transport)
            after = self.refs(repo)
            flags = {name: marker in result.stderr for name, marker in {
                "permission_denied": b"Permission denied",
                "host_key": b"Host key verification failed",
                "connection_refused": b"Connection refused",
                "repository_missing": b"does not exist",
                "gitea_auth": b"Authentication failed",
                "b08_rejected": b"LJ-B08",
                "hook_declined": b"pre-receive hook declined",
                "remote_rejected": b"remote rejected",
                "ssh_missing": b"ssh: not found",
            }.items()}
            self.add("receive-observation-" + transport + "-" + repo,
                     result="OBSERVATION_ONLY", exit_code=result.returncode,
                     stdout_sha256=sha(result.stdout), stderr_sha256=sha(result.stderr), safe_error_flags=flags)
            require(result.returncode == 0 and after and after != before, "POSITIVE_PUSH_FAILED:" + repo)
            self.add("receive-allow-" + transport + "-" + repo, before=before, after=after, scanner_case=case)
        negative = (
            ("b08-secret", "native-new-ref", "SC-04-new-ref"),
            ("b08-ignore", "native-github-pat-ignore-attempt", "SC-05-ignore"),
            ("b08-history", "native-history-removed", "SC-04-history-removed"),
            ("b08-renamed", "native-history-renamed", "SC-04-renamed"),
            ("b08-tag", "native-new-tag", "SC-04-tag"),
            ("b08-cross-ref", "native-cross-ref", "SC-04-cross-ref"),
            ("b08-multi", "native-multi-ref", "SC-08-multi-ref"),
            ("b08-incremental", "native-incremental", "SC-04-incremental"),
            ("b08-fault-rules", "fault-missing-rules", "SC-08-rules"),
            ("b08-fault-timeout", "fault-scan-timeout", "SC-08-timeout"),
            ("b08-fault-limit", "fault-object-limit", "SC-08-object-limit"),
            ("b08-fault-tool", "fault-tool", "SC-08-tool"),
        )
        for repo, case, check in negative:
            before = self.refs(repo)
            result = self.push(repo, case, atomic=case != "native-multi-ref")
            after = self.refs(repo)
            code = "D08_NOT_PASS"
            marker = ("ADMISSION_" + code).encode()
            require(result.returncode != 0 and after == before and marker in result.stderr, "NEGATIVE_PUSH_BYPASS:" + repo)
            self.add(check, before=before, after=after, scanner_case=case, batch_rejected=True,
                     admission_error=code, scanner_invocation_verified=True)
        before = self.refs("b08-delete")
        result = self.push("b08-delete", "clean-delete")
        after = self.refs("b08-delete")
        require(result.returncode != 0 and after == before, "DEFAULT_BRANCH_DELETE_BYPASS")
        self.add("SC-06-default-branch-delete", scanner_case="clean-delete",
                 refs_unchanged=True, final_decision="native-reference-protection-rejected")

    def watchdog(self):
        self.execute(["mkdir", "/tmp/b08-watchdog-bin"])
        # Shorten only this disposable probe's deadline. Installed policy stays 45s.
        self.write("/tmp/b08-watchdog-hook", self.hook.replace(b" 45 sh -c", b" 1 sh -c"), 0o555)
        self.write("/tmp/b08-watchdog-bin/git", b'''#!/bin/sh
case "$1" in
  check-ref-format|cat-file) exit 0 ;;
  fsck) echo $$ > /tmp/b08-watchdog-pid; exec sleep 60 ;;
esac
exit 2
''', 0o555)
        result = self.execute(["env", "PATH=/tmp/b08-watchdog-bin:/usr/local/bin:/usr/bin:/bin",
            "GITEA_REPO_ID=1", "GITEA_REPO_USER_NAME=b08-admin", "GITEA_REPO_NAME=b08-watchdog",
            "GITEA_PUSHER_ID=2", "GITEA_PUSHER_NAME=b08-writer", "sh", "/tmp/b08-watchdog-hook"],
            data=("0" * 40 + " " + "1" * 40 + " refs/heads/main\n").encode(), timeout=8, success=False)
        require(result.returncode != 0 and b"HOOK_TIMEOUT" in result.stderr, "WATCHDOG_NOT_ENFORCED")
        pid = self.execute(["cat", "/tmp/b08-watchdog-pid"]).stdout.decode().strip()
        require(pid.isdigit(), "WATCHDOG_PID")
        state = self.execute(["cat", "/proc/" + pid + "/stat"], success=False)
        require(state.returncode != 0 or state.stdout.decode().split()[2] == "Z", "WATCHDOG_GIT_CHILD_SURVIVED")
        self.add("SC-08-watchdog-process-group", target="actual-Gitea-image-BusyBox", probe_deadline_seconds=1,
                 installed_deadline_seconds=45, live_git_children=False, policy_ref_write=False)

    def size_and_integrity(self):
        equal = self.size_commit(104857600)
        over = self.size_commit(104857601)
        removed = self.size_commit(104857601, removed=True)
        cases = (
            ("b08-size-equal", [equal + ":refs/heads/main"], b"ADMISSION_SNAPSHOT_CASE_BINDING", "equal-boundary-passed-size-gate"),
            ("b08-size-over", [over + ":refs/heads/main"], b"BLOB_TOO_LARGE", "over-limit"),
            ("b08-size-removed", [removed + ":refs/heads/main"], b"BLOB_TOO_LARGE", "removed-in-tip-still-reachable"),
            ("b08-size-multi", [self.fixture["cases"]["clean-first-scan"]["expected"]["roots"][0] + ":refs/heads/clean",
                                over + ":refs/heads/large"], b"BLOB_TOO_LARGE", "multi-ref-batch"),
        )
        for repo, refspecs, marker, kind in cases:
            before = self.refs(repo)
            result = self.raw_push(repo, refspecs)
            require(result.returncode != 0 and self.refs(repo) == before and marker in result.stderr,
                    "SIZE_CASE_FAILED:" + repo)
            self.add("SC-03-" + kind, refs_unchanged=True, marker=marker.decode(), root_oids=[x.split(":", 1)[0] for x in refspecs])

        repo = "b08-size-over"
        directory = REPO_ROOT + repo + ".git"
        hook = directory + "/hooks/pre-receive.d/" + b08_hooks.HOOK_NAME
        missing = "9" * 40
        context = ["env", "GIT_DIR=" + directory,
                   "GITEA_REPO_ID=" + str(self.repos[repo]["repository_id"]), "GITEA_REPO_USER_NAME=b08-admin",
                   "GITEA_REPO_NAME=" + repo, "GITEA_PUSHER_ID=" + str(self.users["b08-writer"]["id"]),
                   "GITEA_PUSHER_NAME=b08-writer", hook]
        result = self.execute(context, data=("0" * 40 + " " + missing + " refs/heads/missing\n").encode(), success=False)
        require(result.returncode != 0 and b"OBJECT_MISSING" in result.stderr and self.refs(repo) == {}, "MISSING_OBJECT_HOOK")
        fsck = self.execute(["git", "--git-dir=" + directory, "config", "--get", "receive.fsckObjects"]).stdout.decode().strip()
        require(fsck == "true", "RECEIVE_FSCK_DISABLED")
        self.add("SC-02-object-and-ref-integrity", missing_object="rejected", receive_fsck_objects=True, refs_unchanged=True)

    def ref_protection(self):
        repo = "b08-protected"
        target = REPO_ROOT + repo + ".git"
        clean = self.fixture["cases"]["clean-first-scan"]["expected"]["roots"][0]
        initial = self.raw_push(repo, [clean + ":refs/heads/main"])
        require(initial.returncode == 0, "PROTECTED_REPO_INITIAL_PUSH")
        self.execute(["git", "--git-dir=" + target, "update-ref", "refs/tags/protected", clean, "0" * 40])
        tree = self.execute(["git", "--git-dir=/tmp/b08-source.git", "rev-parse", clean + "^{tree}"]).stdout.decode().strip()
        descendant = self.fixed_commit(tree, clean, "fixed harmless protected-ref candidate")
        self.api("POST", f"/api/v1/repos/b08-admin/{repo}/branch_protections", {
            "branch_name": "main", "enable_push": False, "enable_force_push": False,
            "enable_force_push_allowlist": False, "enable_push_whitelist": False,
            "enable_merge_whitelist": False, "enable_status_check": False, "status_check_contexts": [],
            "required_approvals": 0, "dismiss_stale_approvals": True, "ignore_stale_approvals": False,
            "block_on_rejected_reviews": True, "block_on_outdated_branch": True,
            "block_on_official_review_requests": True, "block_admin_merge_override": True,
            "require_signed_commits": False,
        }, expected=(201,))
        before = self.refs(repo)
        attempts = (
            ("direct", [descendant + ":refs/heads/main"], False),
            ("force", [self.fixture["cases"]["native-github-pat-negative"]["expected"]["roots"][0] + ":refs/heads/main"], True),
            ("delete-branch", [":refs/heads/main"], False),
            ("delete-tag", [":refs/tags/protected"], False),
        )
        for name, refs, force in attempts:
            result = self.raw_push(repo, refs, force=force)
            require(result.returncode != 0 and self.refs(repo) == before, "PROTECTED_REF_BYPASS:" + name)
        self.add("SC-06-protected-refs", attempts=[x[0] for x in attempts], refs_unchanged=True,
                 signature_and_author_evidence="T-B03 prerequisite evidence; not re-claimed by this check")

    def api_and_web(self):
        repo = "b08-http-clean"
        before = self.refs(repo)
        payload = {"branch": "main", "content": base64.b64encode(b"fixed REST edit\n").decode(), "message": "test: fixed REST edit"}
        status, body = self.api("POST", f"/api/v1/repos/b08-admin/{repo}/contents/rest.txt", payload,
                                actor="b08-writer", expected=tuple(range(400, 600)), ingress=True)
        raw_body = json.dumps(body, sort_keys=True).encode()
        self.add("rest-rejection-observation", result="OBSERVATION_ONLY", http_status=status,
                 b08_marker=b"LJ-B08" in raw_body,
                 admission_error_codes=[code for code in ("OLD_REF_BINDING", "SNAPSHOT_CASE_BINDING") if code.encode() in raw_body])
        require(self.refs(repo) == before and b"LJ-B08" in raw_body
                and b"ADMISSION_OLD_REF_BINDING" in raw_body, "REST_EDIT_REJECTION_UNPROVEN")
        self.add("SC-07-rest-edit", http_status=status, refs_unchanged=True,
                 admission_error="OLD_REF_BINDING", response_sha256=sha(raw_body))

        cookie = "/tmp/b08-client/web.cookies"
        login = self.execute(["curl", "-sS", "--max-time", "10", "-c", cookie, "http://127.0.0.1:3001/user/login"]).stdout.decode()
        parser = FormParser(); parser.feed(login)
        # Gitea 28.3 renders the login form without a CSRF field;
        # select it by its stable credential fields instead of inventing one.
        form = find_form(parser.forms, {"user_name", "password"})
        require(form, "WEB_LOGIN_FORM")
        fields = form["fields"] | {"user_name": "b08-writer", "password": self.passwords["b08-writer"]}
        encoded = urllib.parse.urlencode(fields).encode()
        self.execute(["curl", "-sS", "--max-time", "10", "-b", cookie, "-c", cookie,
                      "-H", "Origin: http://127.0.0.1:3001", "-H", "Content-Type: application/x-www-form-urlencoded", "--data-binary", "@-",
                      "http://127.0.0.1:3001/user/login"], data=encoded)
        page = self.execute(["curl", "-sS", "--max-time", "10", "-b", cookie,
                             f"http://127.0.0.1:3001/b08-admin/{repo}/_edit/main/readme.txt"]).stdout.decode()
        parser = FormParser(); parser.feed(page)
        # Its editor form follows the same contract: require stable content and
        # a same-origin edit action, not a hidden field the template omits.
        form = find_form(parser.forms, {"content"}, action_contains="/_edit/")
        require(form, "WEB_EDIT_FORM")
        fields = form["fields"]
        fields.update({"content": "fixed Web edit\n", "commit_summary": "test: fixed Web edit",
                       "commit_message": "", "commit_choice": "direct"})
        response = self.execute(["curl", "-sS", "--max-time", "20", "-b", cookie, "-c", cookie,
                                 "-H", "Origin: http://127.0.0.1:3001", "-H", "Content-Type: application/x-www-form-urlencoded", "--data-binary", "@-",
                                 "http://127.0.0.1:3001" + form["action"]],
                                data=urllib.parse.urlencode(fields).encode(), success=False)
        require(response.returncode == 0 and self.refs(repo) == before and b"LJ-B08" in response.stdout
                and b"ADMISSION_OLD_REF_BINDING" in response.stdout, "WEB_EDIT_REJECTION_UNPROVEN")
        self.add("SC-07-web-edit", refs_unchanged=True, admission_error="OLD_REF_BINDING",
                 response_sha256=sha(response.stdout), exit_code=response.returncode)

    def merge_path(self):
        repo = "b08-merge"
        target = REPO_ROOT + repo + ".git"
        clean = self.fixture["cases"]["clean-first-scan"]["expected"]["roots"][0]
        initial = self.raw_push(repo, [clean + ":refs/heads/main"])
        require(initial.returncode == 0, "MERGE_REPO_INITIAL_PUSH")
        tree = self.execute(["git", "--git-dir=/tmp/b08-source.git", "rev-parse", clean + "^{tree}"]).stdout.decode().strip()
        commit_env = ["env", "GIT_AUTHOR_NAME=T-B08", "GIT_AUTHOR_EMAIL=b08@example.invalid", "GIT_AUTHOR_DATE=@1 +0000",
                      "GIT_COMMITTER_NAME=T-B08", "GIT_COMMITTER_EMAIL=b08@example.invalid", "GIT_COMMITTER_DATE=@1 +0000"]
        feature = self.execute([*commit_env, "git", "--git-dir=" + target, "commit-tree", tree, "-p", clean, "-m", "fixed harmless merge candidate"]).stdout.decode().strip()
        self.execute(["git", "--git-dir=" + target, "update-ref", "refs/heads/feature", feature, "0" * 40])
        before = self.refs(repo)
        create_status, _ = self.api("POST", f"/api/v1/repos/b08-admin/{repo}/pulls", {
            "title": "T-B08 fixed merge path", "head": "feature", "base": "main"},
            actor="b08-admin", expected=(404,))
        merge_status, _ = self.api("POST", f"/api/v1/repos/b08-admin/{repo}/pulls/1/merge",
                                   {"do": "merge", "head_commit_id": feature}, actor="b08-admin",
                                   expected=(404,))
        require(self.refs(repo) == before, "MERGE_CHANGED_REF")
        self.add("SC-07-pull-request-merge", create_http_status=create_status, merge_http_status=merge_status,
                 refs_unchanged=True, candidate=feature, receive_hook_coverage=False,
                 entry_status="closed-by-disabled-repo-pulls-unit")

    def closed_entries(self):
        repo = "b08-http-clean"
        before = self.refs(repo)
        clean = before["refs/heads/main"]
        base = "/api/v1/repos/b08-admin/" + repo
        cases = (
            ("auto-init", "POST", "/api/v1/user/repos", {"name": "b08-unregistered-seed", "private": True, "auto_init": True}),
            ("fork", "POST", base + "/forks", {"name": "b08-unregistered-fork"}),
            ("template", "POST", base + "/generate", {"owner": "b08-writer", "name": "b08-unregistered-template", "git_content": True}),
            ("import", "POST", "/api/v1/repos/migrate", {"clone_addr": "http://127.0.0.1:3000/b08-admin/" + repo, "repo_name": "b08-unregistered-import"}),
            ("mirror-sync", "POST", base + "/mirror-sync", {}),
            ("tag-create", "POST", base + "/tags", {"tag_name": "unscanned-review-tag", "target": clean, "message": "fixed harmless tag"}),
            ("branch-create", "POST", base + "/branches", {"new_branch_name": "unchecked", "old_ref_name": "main"}),
            ("branch-delete", "DELETE", base + "/branches/main", None),
            ("release", "POST", base + "/releases", {"tag_name": "unchecked-release", "target_commitish": "main", "name": "fixed harmless release"}),
            ("diffpatch", "POST", base + "/diffpatch", {}),
            ("wiki", "POST", base + "/wiki/new", {}),
            ("web-upload", "POST", "/b08-admin/" + repo + "/_upload/main", {}),
            ("web-tag", "POST", "/b08-admin/" + repo + "/tags/new", {}),
            ("web-create", "POST", "/repo/create", {}),
            ("lfs", "POST", "/b08-admin/" + repo + ".git/info/lfs/objects/batch", {}),
            ("attachment", "POST", base + "/issues/1/assets", {}),
            ("packages", "PUT", "/api/packages/b08-writer/generic/b08/1/fixed.txt", {}),
            ("encoded-alias", "POST", "/api/v1/repos/b08-admin/" + repo + "/contents/rest.txt%2f..%2f..%2ftags", {}),
            ("query-alias", "POST", base + "/contents/rest.txt?redirect=/tags", {}),
        )
        for actor in ("b08-writer", "b08-admin"):
            for label, method, path, payload in cases:
                status, body = self.api(method, path, payload, actor=actor, ingress=True)
                require(status == 403 and body == "LJ-B08-ENTRY-CLOSED: unverified write entry", "UNCOVERED_ENTRY_OPEN:" + label)
                require(self.refs(repo) == before, "CLOSED_ENTRY_CHANGED_REF:" + label)
                self.add("SC-07-closed-" + label + "-" + actor, http_status=status, policy_marker=True, refs_unchanged=True)
            for name in ("b08-unregistered-seed", "b08-unregistered-fork", "b08-unregistered-template", "b08-unregistered-import"):
                self.api("GET", f"/api/v1/repos/{actor}/{name}", expected=(404,))
        self.add("SC-07-no-unregistered-repositories", checked_actors=["b08-writer", "b08-admin"], count=8)

    def maintenance(self):
        repo = "b08-secret"
        before = self.refs(repo)
        directory = REPO_ROOT + repo + ".git/hooks/pre-receive.d/"
        self.execute(["rm", directory + b08_hooks.HOOK_NAME])
        result = self.push(repo, "native-new-ref")
        require(result.returncode != 0 and self.refs(repo) == before and b"POLICY_HOOK_MISSING" in result.stderr, "MISSING_HOOK_BYPASS")
        self.write(directory + b08_hooks.HOOK_NAME, self.hook, 0o555)
        self.execute(["/usr/local/bin/gitea", "--config", "/etc/gitea/app.ini", "admin", "regenerate", "hooks"])
        self.verify_hooks()
        result = self.push(repo, "native-new-ref")
        require(result.returncode != 0 and self.refs(repo) == before
                and b"ADMISSION_D08_NOT_PASS" in result.stderr, "RESYNC_BYPASS")
        self.execute(["sh", "-c", "killall gitea"], success=False)
        self.wait_ready()
        result = self.push(repo, "native-new-ref")
        require(result.returncode != 0 and self.refs(repo) == before
                and b"ADMISSION_D08_NOT_PASS" in result.stderr, "RESTART_BYPASS")
        self.add("SC-09-maintenance", missing_hook="blocked-by-sentinel", resync="PASS", restart="PASS",
                 different_version_upgrade="NOT_RUN_KEEP_WRITES_CLOSED")

        # Repository-level cold restore only, not B06 database/platform recovery.
        repo = "b08-incremental"
        target = REPO_ROOT + repo + ".git"
        before = self.refs(repo)
        self.docker(["stop", self.name + "-gateway"])
        self.execute(["sed", "-i", "s/DISABLE_SSH = false/DISABLE_SSH = true/", "/etc/gitea/app.ini"])
        self.execute(["sh", "-c", "killall gitea"], success=False)
        self.wait_ready()
        ssh_closed = self.execute(["curl", "-sS", "--max-time", "1", "telnet://127.0.0.1:2222"], success=False)
        require(ssh_closed.returncode == 7, "RESTORE_SSH_NOT_CLOSED")
        unavailable = self.execute(["curl", "-fsS", "--max-time", "2", "http://127.0.0.1:3001/api/healthz"], success=False)
        require(unavailable.returncode != 0, "RESTORE_ENTRY_NOT_CLOSED")
        self.execute(["cp", "-a", target, "/tmp/b08-cold-backup.git"])
        self.execute(["rm", "-rf", target])
        self.execute(["cp", "-a", "/tmp/b08-cold-backup.git", target])
        directory = target + "/hooks/pre-receive.d/"
        self.execute(["rm", directory + b08_hooks.HOOK_NAME, directory + b08_hooks.SENTINEL_NAME])
        try:
            self.verify_hooks()
        except Refused as error:
            require(str(error).startswith("COMMAND_FAILED"), "RESTORE_UNEXPECTED_FAILURE")
        else:
            raise Refused("RESTORE_MISSING_HOOK_NOT_DETECTED")
        self.install_hooks()
        self.execute(["sed", "-i", "s/DISABLE_SSH = true/DISABLE_SSH = false/", "/etc/gitea/app.ini"])
        self.execute(["sh", "-c", "killall gitea"], success=False)
        self.wait_ready()
        self.docker(["start", self.name + "-gateway"])
        for _ in range(50):
            if self.execute(["curl", "-fsS", "--max-time", "2", "http://127.0.0.1:3001/api/healthz"], success=False).returncode == 0:
                break
            time.sleep(.1)
        result = self.push(repo, "native-incremental")
        require(result.returncode != 0 and self.refs(repo) == before and b"ADMISSION_D08_NOT_PASS" in result.stderr, "RESTORE_BYPASS")
        positive = self.push("b08-after-maintenance", "clean-first-scan", transport="ssh")
        require(positive.returncode == 0 and self.refs("b08-after-maintenance") == {
            "refs/heads/main": self.fixture["cases"]["clean-first-scan"]["expected"]["roots"][0]}, "RESTORE_CLEAN_POSITIVE_FAILED")
        self.add("SC-09-repository-cold-restore", missing_both_hooks="detected-while-ingress-stopped",
                 reinstall="PASS", secret="rejected-by-scanner", clean_first_write="PASS", refs_unchanged=True,
                 ssh="closed-during-restore-positive-after-reinstall",
                 scope="repository-files-only-not-full-platform-B06-recovery")

    def acl_negatives(self):
        repo = "b08-http-clean"
        before = self.refs(repo)
        root = self.fixture["cases"]["clean-first-scan"]["expected"]["roots"][0]
        for label, password in (("wrong-password", "definitely-wrong"), ("reader", self.passwords["b08-reader"])):
            remote = f"http://b08-reader:{urllib.parse.quote(password, safe='')}@127.0.0.1:3001/b08-admin/{repo}.git"
            result = self.execute(["env", "GIT_TERMINAL_PROMPT=0", "git", "--git-dir=/tmp/b08-source.git",
                                   "push", remote, root + ":refs/heads/acl-denied"], success=False)
            require(result.returncode != 0 and self.refs(repo) == before, "ACL_BYPASS:" + label)
        self.add("SC-01-auth-and-acl", wrong_password="rejected", non_collaborator="rejected", authorized_writes="covered-by-positive-cases")

    def cleanup(self):
        errors = []
        if self.controller is not None and self.controller.poll() is None:
            self.controller.terminate()
            try:
                self.controller.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.controller.kill(); self.controller.wait(timeout=5)
        if self.gateway_created:
            result = self.docker(["rm", "-f", self.name + "-gateway"], success=False)
            if result.returncode != 0:
                errors.append("gateway")
        if self.created:
            result = self.docker(["rm", "-f", self.name], success=False)
            if result.returncode != 0:
                errors.append("container")
        try:
            if self.socket_dir.exists():
                self.socket_path.unlink(missing_ok=True)
                self.socket_dir.rmdir()
        except OSError:
            errors.append("socket")
        try:
            shutil.rmtree(self.workspace)
        except OSError:
            errors.append("workspace")
        remaining = self.docker(["ps", "-aq", "--filter", f"label={OWNER_LABEL}={OWNER_VALUE}"], success=False).stdout.strip()
        if remaining:
            errors.append("owned-container-residue")
        return errors

    def run(self):
        failure = None
        try:
            self.preflight(); self.start(); self.bootstrap(); self.create_scenarios()
            self.start_controller(); self.install_hooks(); self.start_gateway(); self.watchdog(); self.receive_cases(); self.size_and_integrity()
            self.api_and_web(); self.merge_path(); self.closed_entries(); self.ref_protection(); self.acl_negatives(); self.maintenance()
            self.report["result"] = "PASS"
        except BaseException as error:
            failure = type(error).__name__ + ":" + str(error)
            self.report["failure"] = failure
        finally:
            errors = self.cleanup()
            self.report["cleanup"] = "PASS" if not errors else "FAIL:" + ",".join(errors)
            self.report["finished_at"] = datetime_now()
            self.report_path.write_text(json.dumps(self.report, sort_keys=True, indent=2) + "\n")
        if failure or errors:
            raise Refused(failure or "CLEANUP_FAILED")
        return self.report


def datetime_now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--fixture-pack", required=True, type=Path)
    parser.add_argument("--fixture-manifest", required=True, type=Path)
    parser.add_argument("--d08-root", required=True, type=Path, help='D08 repository root, containing infra/scanner')
    parser.add_argument("--python", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    if args.report.exists() or args.report.is_symlink():
        raise SystemExit("B08_REPORT_EXISTS")
    try:
        result = Demo(args.policy, args.fixture_pack, args.fixture_manifest, args.d08_root, args.python, args.report).run()
    except Refused as error:
        raise SystemExit("B08_REAL_DEMO_REFUSED:" + str(error)) from None
    print(json.dumps({"version": result["version"], "result": result["result"], "cleanup": result["cleanup"]}, sort_keys=True))


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    main()
