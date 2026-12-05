import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import contextlib
import subprocess
from unittest import mock


MODULE_PATH = Path(__file__).with_name("tb07_preflight.py")
SPEC = importlib.util.spec_from_file_location("tb07_preflight", MODULE_PATH)
assert SPEC and SPEC.loader
tb07 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tb07)

SERVER_MODULE_PATH = Path(__file__).with_name("tb07_server_rehearsal.py")
SERVER_SPEC = importlib.util.spec_from_file_location("tb07_server_rehearsal", SERVER_MODULE_PATH)
assert SERVER_SPEC and SERVER_SPEC.loader
server = importlib.util.module_from_spec(SERVER_SPEC)
SERVER_SPEC.loader.exec_module(server)


class Tb07PreflightTests(unittest.TestCase):
    def setUp(self):
        self.profile = tb07.load_object(tb07.PROFILE)

    @contextlib.contextmanager
    def reviewed_source_fixture(self, *, include_b06=True):
        """Unit-only source/receipt fixture; never rewrite live acceptance records."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            def write(relative, value):
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")

            for component in self.profile["components"]:
                if component["id"] == "backup-recovery" and not include_b06:
                    continue
                for relative in component["paths"]:
                    write(relative, "unit-test source fixture\n")
            write("infra/platform/compose.yaml", '\n'.join([
                'ports:', '  - "127.0.0.1:${HTTPS_PORT:-8443}:8443"',
                'read_only: true', 'cap_drop: [ALL]',
                'security_opt: [no-new-privileges:true]',
                'postgres_data:/var/lib/postgresql/data',
                'gitea_data:/var/lib/gitea',
            ]))
            digest = "sha256:" + "a" * 64
            write("infra/platform/images.lock.json", {
                "platform": "linux/amd64", "images": {
                    name: {"digest": digest, "ref": "unit-test@" + digest}
                    for name in ("gitea", "postgres", "caddy")}})
            write("infra/runner/isolation-policy.json", {"runtime": {
                "docker_socket": False, "privileged": False, "network": "none", "host_mounts": []}})
            write("infra/platform/b08-policy.json", {"entries": {
                "enabled_for_demo": [], "kept_closed": [
                    "pull_request_merge", "repository_auto_init", "tag_release_write"]}})
            for dependency in self.profile["dependencies"]:
                write(dependency["record_path"], {
                    "task_id": dependency["task_id"], "status": "done", "source_commit": "a" * 40,
                    "readiness": {key: True for key in dependency["required_readiness"]}})
                if dependency.get("acceptance_path") and include_b06:
                    source = "scripts/tb06_recovery.py"
                    write(dependency["acceptance_path"], {
                        "task_id": dependency["task_id"], "result": "PASS_RESTRICTED_DEMO",
                        "source_commit": "a" * 40, "source_binding": [{
                            "path": source, "sha256": tb07.sha256(root / source), "result": "PASS"}]})
            profile = root / "infra/platform/b07-operations.json"
            write("infra/platform/b07-operations.json", self.profile)
            with mock.patch.object(tb07, "ROOT", root), mock.patch.object(tb07, "PROFILE", profile):
                yield root

    def test_profile_is_valid(self):
        tb07.validate_profile(self.profile)

    def test_dependency_contracts_and_b06_source_binding_pass(self):
        with self.reviewed_source_fixture():
            checks, missing = tb07.check_dependencies(self.profile, "integration")
        self.assertFalse(missing)
        self.assertEqual(5, len(checks))
        self.assertTrue(all(item["result"] == "PASS" for item in checks))
        b06 = next(item for item in checks if item["id"] == "dependency:T-B06")
        self.assertEqual("PASS_RESTRICTED_DEMO", b06["acceptance_result"])
        self.assertGreaterEqual(b06["bound_files"], 1)

    def test_b06_accepted_source_drift_blocks_integration(self):
        with self.reviewed_source_fixture(), mock.patch.object(tb07, "sha256", return_value="0" * 64):
            checks, missing = tb07.check_dependencies(self.profile, "integration")
        self.assertTrue(missing)
        b06 = next(item for item in checks if item["id"] == "dependency:T-B06")
        self.assertEqual("BLOCKED", b06["result"])
        self.assertIn("drifted", b06["reason"])

    def test_local_source_preflight_passes_without_b06(self):
        with self.reviewed_source_fixture(include_b06=False):
            report, status = tb07.source_check("local")
        self.assertEqual(0, status)
        self.assertEqual("PASS", report["result"])
        self.assertFalse(report["missing"])
        b06 = next(item for item in report["checks"] if item["id"] == "component:backup-recovery")
        if report["unavailable"]:
            self.assertEqual("NOT_RUN", b06["result"])
        self.assertTrue(any(item["path"] == "infra/platform/compose.yaml" for item in report["artifacts"]))

    def test_integration_preflight_is_blocked_until_b06_is_in_tree(self):
        with self.reviewed_source_fixture(include_b06=False):
            report, status = tb07.source_check("integration")
        b06_paths = {item["path"] for item in report["missing"] if item["component"] == "backup-recovery"}
        if b06_paths:
            self.assertEqual(3, status)
            self.assertEqual("BLOCKED", report["result"])
            self.assertIn("infra/platform/b06-policy.json", b06_paths)
        else:
            self.assertEqual(0, status)
            self.assertEqual("PASS", report["result"])

    def test_source_preflight_rejects_public_bind_in_reviewed_loopback_fixture(self):
        with self.reviewed_source_fixture() as root:
            compose = root / "infra/platform/compose.yaml"
            compose.write_text(compose.read_text().replace("127.0.0.1:", "0.0.0.0:"), encoding="utf-8")
            with self.assertRaisesRegex(tb07.Invalid, "Compose safety"):
                tb07.check_platform_sources()

    def test_profile_rejects_destructive_command(self):
        profile = copy.deepcopy(self.profile)
        profile["operations"]["exact-cleanup"]["steps"].append("docker system prune")
        with self.assertRaisesRegex(tb07.Invalid, "forbidden"):
            tb07.validate_profile(profile)

    def test_profile_rejects_committed_credentials(self):
        profile = copy.deepcopy(self.profile)
        profile["credentials"][0]["committed"] = True
        with self.assertRaisesRegex(tb07.Invalid, "never be committed"):
            tb07.validate_profile(profile)

    def test_show_operation_never_executes_a_step(self):
        operation = tb07.show_operation("first-install")
        self.assertEqual("first-install", operation["operation"])
        self.assertIn("python3 infra/platform/manage.py init", operation["steps"])

    def test_server_operations_are_exact_and_upgrade_is_fail_closed(self):
        inventory = tb07.show_operation("server-inventory")
        self.assertIn("/opt/luojia/b04-platform", inventory["steps"][0])
        upgrade = tb07.show_operation("upgrade-rollback")
        self.assertTrue(any("NOT_RUN" not in step and "do not claim" in step
                            for step in upgrade["steps"]))

    def test_report_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            path.write_text("existing", encoding="utf-8")
            with self.assertRaisesRegex(tb07.Invalid, "must not already exist"):
                tb07.write_report(path, {"result": "PASS"})

    def test_json_profile_does_not_embed_secret_values(self):
        payload = json.dumps(self.profile, sort_keys=True).lower()
        self.assertNotIn("begin private key", payload)
        self.assertNotIn("ghp_", payload)
        self.assertNotIn("password=", payload)

    def test_server_report_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            server.write_new_json(path, {"result": "PASS"})
            self.assertEqual("PASS", json.loads(path.read_text())["result"])
            with self.assertRaisesRegex(server.Refused, "new absolute"):
                server.write_new_json(path, {"result": "PASS"})
            with self.assertRaisesRegex(server.Refused, "parent"):
                server.write_new_json(Path(directory) / "missing/report.json", {"result": "PASS"})

    def test_server_env_rejects_unowned_project_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "platform.env"
            path.write_text("\n".join([
                "COMPOSE_PROJECT_NAME=foreign",
                "PLATFORM_HOST=localhost",
                "HTTPS_PORT=8443",
                "GITEA_IMAGE=x",
                "POSTGRES_IMAGE=y",
                "CADDY_IMAGE=z",
            ]) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(server.Refused, "identity"):
                server.load_env(path)

    def test_server_manage_runs_from_target_platform_directory(self):
        root = Path("/opt/luojia/b04-platform")
        completed = __import__("subprocess").CompletedProcess([], 0, stdout="PASS\n", stderr="")
        with mock.patch.object(server, "owner_prefix", return_value=["setpriv"]), \
                mock.patch.object(server, "platform_python", return_value="/python3.12"), \
                mock.patch.object(server, "run", return_value=completed) as invoked:
            self.assertEqual("PASS", server.manage(root, 1000, 1000, "check"))
        self.assertEqual(root, invoked.call_args.kwargs["cwd"])

    def test_server_compose_records_accept_array_and_ndjson(self):
        self.assertEqual([{"Service": "gitea"}],
                         server.json_records('[{"Service":"gitea"}]', "status"))
        self.assertEqual([{"Service": "gitea"}, {"Service": "postgres"}],
                         server.json_records('{"Service":"gitea"}\n{"Service":"postgres"}\n',
                                             "status"))
        with self.assertRaisesRegex(server.Refused, "valid JSON"):
            server.json_records("not-json", "status")

    def test_server_cleanup_is_idempotent_only_for_already_empty_project(self):
        empty = __import__("subprocess").CompletedProcess([], 0, stdout="", stderr="")
        with mock.patch.object(server, "project_containers", return_value=[]), \
                mock.patch.object(server, "run", return_value=empty):
            result = server.cleanup_project("luojia-b02-1234abcd", require_complete=False)
            self.assertEqual("PASS", result["result"])
            self.assertEqual(0, result["removed_volumes"])
            with self.assertRaisesRegex(server.Refused, "volume inventory"):
                server.cleanup_project("luojia-b02-1234abcd", require_complete=True)

    def test_source_path_rejects_symlinked_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "source"
            root.mkdir()
            (root / "external").symlink_to(Path(directory), target_is_directory=True)
            with mock.patch.object(tb07, "ROOT", root), self.assertRaises(tb07.Invalid):
                tb07.safe_repository_path("external/secret.json")

    def test_docker_commands_ignore_inherited_daemon(self):
        with mock.patch.dict(server.os.environ, {"DOCKER_HOST": "unix:///wrong.sock", "DOCKER_CONTEXT": "wrong"}), \
                mock.patch.object(server.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")) as invoke:
            server.run(["docker", "ps"])
        self.assertEqual("unix:///var/run/docker.sock", invoke.call_args.kwargs["env"]["DOCKER_HOST"])
        self.assertNotIn("DOCKER_CONTEXT", invoke.call_args.kwargs["env"])

    def simulate_rehearsal(self, directory, fail_command=None, cleanup_fails=False, report_exists=False):
        root = Path(directory) / "original"
        root.mkdir()
        workspace = Path(directory) / "workspace"
        report = Path(directory) / "report.json"
        if report_exists:
            report.write_text("unchanged")
        original = {"COMPOSE_PROJECT_NAME": "luojia-b02-11111111"}
        temporary = {"COMPOSE_PROJECT_NAME": "luojia-b02-22222222"}
        calls = []
        def manage(target, uid, gid, command, **kwargs):
            calls.append(("manage", command))
            if command == fail_command:
                raise server.Refused("injected-" + command)
        def compose(target, values, uid, gid, command, **kwargs):
            calls.append(("compose", command[0]))
            if target == root and command[0] == fail_command:
                raise server.Refused("injected-" + command[0])
            return subprocess.CompletedProcess([], 0, "", "")
        def containers(project, **kwargs):
            if project == original["COMPOSE_PROJECT_NAME"]:
                return [{"Names": name} for name in ("postgres", "gitea", "caddy")]
            return []
        def mkdir(**kwargs):
            workspace.mkdir()
            return str(workspace)
        with contextlib.ExitStack() as stack:
            patches = {"inspect_platform": lambda p: {"result": "PASS"},
                       "checked_platform_root": lambda p: (root, original, 1000, 1000),
                       "manage": manage, "compose": compose,
                       "project_containers": containers, "port_is_free": lambda p: True,
                       "load_env": lambda p: temporary, "chown_tree": lambda *a: None,
                       "log_summary": lambda *a: {"result": "PASS"},
                       "persistence_probe": lambda *a: {"result": "PASS"},
                       "run": lambda *a, **k: subprocess.CompletedProcess([], 0, "", "")}
            for name, value in patches.items():
                stack.enter_context(mock.patch.object(server, name, value))
            cleanup = stack.enter_context(mock.patch.object(server, "cleanup_project",
                side_effect=server.Refused("injected-cleanup") if cleanup_fails else None,
                return_value={"result": "PASS"}))
            stack.enter_context(mock.patch.object(server.tempfile, "mkdtemp", side_effect=mkdir))
            stack.enter_context(mock.patch.object(server.shutil, "copytree", side_effect=lambda s, d, **k: d.mkdir()))
            if report_exists:
                with self.assertRaises(server.Refused):
                    server.rehearse(root, report, True)
                self.assertEqual([], calls)
                self.assertEqual("unchanged", report.read_text())
                return
            status = server.rehearse(root, report, True)
        return status, json.loads(report.read_text()), calls, cleanup.call_args_list, workspace

    def test_partial_stop_failure_still_starts_original_containers(self):
        with tempfile.TemporaryDirectory() as directory:
            status, report, calls, _, _ = self.simulate_rehearsal(directory, "stop")
            self.assertEqual(1, status)
            self.assertIn(("compose", "start"), calls)
            self.assertNotIn(("manage", "up"), calls)
            self.assertTrue(report["existing_after"]["running_preserved"])

    def test_partial_install_failure_cleans_recorded_project(self):
        with tempfile.TemporaryDirectory() as directory:
            status, report, calls, cleanup, workspace = self.simulate_rehearsal(directory, "up")
            self.assertEqual(1, status)
            self.assertEqual("luojia-b02-22222222", cleanup[0].args[0])
            self.assertIn(("compose", "start"), calls)
            self.assertFalse(workspace.exists())

    def test_cleanup_failure_retains_recovery_files_and_restores_original(self):
        with tempfile.TemporaryDirectory() as directory:
            status, report, calls, _, workspace = self.simulate_rehearsal(directory, cleanup_fails=True)
            self.assertEqual(1, status)
            self.assertTrue(workspace.exists())
            self.assertEqual(str(workspace), report["retained_workspace"])
            self.assertIn(("compose", "start"), calls)

    def test_invalid_report_is_rejected_before_stop(self):
        with tempfile.TemporaryDirectory() as directory:
            self.simulate_rehearsal(directory, report_exists=True)


if __name__ == "__main__":
    unittest.main()
