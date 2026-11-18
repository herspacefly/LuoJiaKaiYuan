#!/usr/bin/env python3
"""Upgrade a disposable B06 fixture restore, then restore the SAME old checkpoint.

Reuses the accepted B06 collector/restore and fixed B08/D08 checks. The current
image lock, source project and existing platform are never upgraded. No caller
image, command, Compose override or repository workload is accepted.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import traceback

import verify_tb06_recovery as b06
import tb07_server_rehearsal as operations

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "infra/platform/b07-upgrade-lock.json"


def candidate() -> dict:
    value = json.loads(LOCK.read_text())
    # This reviewed experiment has one exact target. Editing the JSON alone
    # cannot turn it into a generic operator-supplied image execution channel.
    b06.require(value.get("repository") == "docker.gitea.com/gitea"
                and value.get("from_version") == "28.3.0"
                and value.get("to_version") == "28.4.0"
                and value.get("platform_digest") == "sha256:0a28ed70ce0509217a48ce8da8d1ed1c8fcabdb54918b5d55540cfc6352a2d12"
                and value.get("config_digest") == "sha256:6a73d8380b7ad08d781b671c3a1c4e489d37a45268f794c6e1c88de904219bc4"
                and value.get("scope") == "disposable-restored-fixed-fixture-only"
                and value.get("live_platform_change") is False, "UNREVIEWED_UPGRADE_TARGET")
    return value


class UpgradeRehearsal(b06.Rehearsal):
    def __init__(self, report: Path, d08_root: Path):
        self.lock = candidate()
        self.image = self.lock["platform_digest"]
        self.mode = "source"
        self.upgrade_context = None
        super().__init__(report, d08_root)
        self.outer_workspace = self.workspace
        self.report.update(version="tb07-upgrade-rehearsal-v1", candidate=self.lock,
                           rollback="NOT_RUN", production_adoption=False)
        paths = [Path(__file__), LOCK, ROOT / "infra/platform/b08_hooks.py",
                 ROOT / "infra/platform/verify_b08_receive.py", ROOT / "infra/platform/b08_admission.py"]
        self.report["source_files_sha256"].update({str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                                   for p in paths})

    def add(self, name, **details):
        super().add(self.mode + ":" + name, **details)

    def source(self):
        _, values, _, _ = operations.checked_platform_root(Path("/opt/luojia/b04-platform"))
        protected = {values['COMPOSE_PROJECT_NAME'] + '-' + service + '-1'
                     for service in ('postgres', 'gitea', 'caddy')}
        self.initial = sorted(protected.intersection(b06.docker('ps', '--format', '{{.Names}}').stdout.decode().splitlines()))
        b06.require(set(self.initial) == protected, 'EXISTING_PLATFORM_INCOMPLETE')
        b06.require(operations.source_preflight()["result"] == "PASS", "SOURCE_PREFLIGHT")
        # Engine29's content store addresses images by the manifest digest.
        # A verified offline OCI transfer is acceptable when the server cannot
        # reach the registry; never fall back to a tag or a different mirror.
        probe = b06.docker("image", "inspect", self.image, check=False)
        if probe.returncode:
            probe = b06.docker("image", "inspect", self.lock["config_digest"], check=False)
            if probe.returncode:
                b06.run(["docker", "pull", self.lock["repository"] + "@" + self.image], timeout=180)
                probe = b06.docker("image", "inspect", self.lock["repository"] + "@" + self.image)
            self.image = json.loads(probe.stdout)[0]["Id"]
        info = json.loads(b06.docker("image", "inspect", self.image).stdout)[0]
        b06.require(info["Id"] in {self.lock["platform_digest"], self.lock["config_digest"]}
                    and info["Os"] == "linux" and info["Architecture"] == "amd64"
                    and str(info["Config"]["User"]) in {"1000", "1000:1000"}, "UPGRADE_IMAGE_RUNTIME")
        self.report["candidate_image_id"] = info["Id"]
        try:
            super().source()
        finally:
            # Other agents may create/remove their own disposable projects.
            # Assert preservation of the actual platform, without treating
            # unrelated task cleanup as an upgrade/rollback failure.
            self.initial = sorted(protected.intersection(self.initial))
            self.report['preexisting_running_containers'] = self.initial
        self.original_repos = copy.deepcopy(self.demo.repos)
        self.original_registry = self.demo.registry.read_bytes()
        self.report["checkpoint_id"] = self.checks[-1]["checkpoint_id"]

    def compose(self, context, args, check=True):
        prefix, env = context
        if self.mode == "upgrade" and any("restore-target/instance/compose.yaml" in arg for arg in prefix):
            instance = next(Path(arg).parent for arg in prefix if arg.endswith("restore-target/instance/compose.yaml"))
            profile = instance / "b07-upgrade.override.json"
            if not profile.exists():
                b06.recovery.write_private(profile, json.dumps({"services": {"gitea": {"image": self.image}}}).encode())
            context = (prefix + ["-f", str(profile)], env)
            self.upgrade_context = context
        return super().compose(context, args, check=check)

    def verify_data(self, context, label):
        container = self.cid(context, "gitea")
        api = b06.LocalApi(container)
        _, version = api.request("GET", "/api/v1/version")
        expected = self.lock["to_version"] if self.mode == "upgrade" else self.lock["from_version"]
        b06.require(version["version"] == expected, "ACTUAL_VERSION_MISMATCH")
        if label == "restored":
            # Upstream-generated hooks may change during upgrade. Regenerate
            # before verifying the exact accepted delegate/native chain.
            b06.docker("exec", container, "/usr/local/bin/gitea", "--config", "/etc/gitea/app.ini",
                       "admin", "regenerate", "hooks")
        super().verify_data(context, label)
        self.add("actual-version-" + label, version=expected)

    def restored(self):
        self.mode = "upgrade"
        super().restored()
        self.report["upgrade"] = "PASS"
        # Quiesce the upgraded clone, preserving its migrated DB only for
        # cleanup. Never attach the old binary to this database.
        if self.demo.controller is not None:
            self.demo.controller.terminate()
            self.demo.controller.wait(timeout=10)
            self.demo.controller = None
        b06.docker("rm", "-f", self.demo.name + "-gateway")
        self.demo.gateway_created = False
        self.mode = "quiesce"
        super().compose(self.upgrade_context, ["stop", "--timeout", "30"])
        shutil.rmtree(self.demo.socket_dir)
        self.demo.repos = copy.deepcopy(self.original_repos)
        self.demo.registry.write_bytes(self.original_registry)
        self.workspace = self.outer_workspace / "rollback"
        self.workspace.mkdir(mode=0o700)
        self.mode = "rollback"
        try:
            super().restored()
        finally:
            self.workspace = self.outer_workspace
        self.report["rollback"] = "PASS_SAME_PRE_UPGRADE_CHECKPOINT_NEW_PROJECT"
        self.report["result"] = "PASS"


def execute(args) -> int:
    candidate()
    operations.runtime_identity()
    # Fail before Docker mutation if the evidence destination is unusable.
    operations.write_new_json(args.report, {"result": "RUNNING", "version": "tb07-upgrade-rehearsal-v1"})
    os.environ["DOCKER_HOST"] = "unix:///var/run/docker.sock"
    for key in list(os.environ):
        if key.startswith(("COMPOSE_", "DOCKER_CONTEXT", "DOCKER_TLS", "DOCKER_CERT", "DOCKER_API")):
            os.environ.pop(key)
    rehearsal = UpgradeRehearsal(args.report, args.d08_root)
    # B06 requires a new path during source preflight, while B07 reserves the
    # public report first. Its main() writer is not used here.
    rehearsal.report_path = rehearsal.workspace / "unused-report.json"
    try:
        rehearsal.source()
        rehearsal.restored()
    except Exception as exc:
        rehearsal.report["result"] = "FAIL"
        rehearsal.report["error"] = str(exc) if isinstance(exc, (b06.recovery.Refused, b06.b08.Refused, b06.b08.b08_admission.Refused, b06.fixture.Refused, operations.Refused)) else type(exc).__name__
        rehearsal.report["error_locations"] = [{"file": Path(frame.filename).name, "line": frame.lineno}
                                                for frame in traceback.extract_tb(exc.__traceback__)]
    finally:
        rehearsal.workspace = rehearsal.outer_workspace
        try:
            rehearsal.cleanup()
        except Exception:
            rehearsal.report["result"] = "FAIL"
            rehearsal.report["cleanup"] = {"result": "FAIL", "retained_workspace": str(rehearsal.outer_workspace)}
        operations.update_report(args.report, rehearsal.report)
    print(json.dumps({"result": rehearsal.report["result"], "checks": len(rehearsal.checks),
                      "cleanup": rehearsal.report["cleanup"]["result"]}))
    return 0 if rehearsal.report["result"] == "PASS" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--d08-root", required=True, type=Path)
    args = parser.parse_args()
    try:
        with operations.maintenance_lock():
            def interrupted(signum, frame):
                raise operations.Refused("operator-interrupted")
            previous = {sig: signal.signal(sig, interrupted) for sig in (signal.SIGINT, signal.SIGTERM)}
            try:
                return execute(args)
            finally:
                for sig, handler in previous.items():
                    signal.signal(sig, handler)
    except (operations.Refused, b06.recovery.Refused, OSError, ValueError) as exc:
        print("BLOCKED: " + (str(exc) if isinstance(exc, (operations.Refused, b06.recovery.Refused)) else type(exc).__name__), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
