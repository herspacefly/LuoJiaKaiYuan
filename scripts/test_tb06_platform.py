import datetime as dt
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


recovery = load("tb06_recovery")
backup = load("tb06_platform_backup")
restore_tool = load("tb06_platform_restore")
fixture_tool = load("tb06_fixture")
POLICY = ROOT / "infra/platform/b06-policy.json"


class PlatformAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def local_fixture(self, root):
        local = root / ".local"
        secrets = local / "secrets"
        secrets.mkdir(parents=True, mode=0o700)
        env = {
            "COMPOSE_PROJECT_NAME": "luojia-b02-deadbeef",
            "PLATFORM_HOST": "localhost",
            "HTTPS_PORT": "8443",
            **{name.upper() + "_IMAGE": item['repository'] + '@' + item['platform_digest']
               for name, item in recovery.load_json(ROOT/'infra/platform/images.lock.json')['images'].items()},
        }
        (local / "platform.env").write_text("".join(f"{key}={value}\n" for key, value in env.items()))
        (local / "app.ini").write_text("[server]\nDOMAIN = localhost\nROOT_URL = https://localhost:8443/\n")
        names = {"postgres_admin_password", "gitea_db_password", "integration_db_password",
                 "gitea_secret_key", "gitea_internal_token", "oauth2_jwt_secret",
                 "lfs_jwt_secret"}
        for name in names:
            (secrets / name).write_text("fixture-value\n")
        for path in [local, secrets, local / "platform.env", local / "app.ini", *secrets.iterdir()]:
            os.chmod(path, 0o700 if path.is_dir() else 0o600)
        return local

    def test_copy_platform_local_excludes_tools_and_ca_export(self):
        local = self.local_fixture(self.root)
        (local / "tools").mkdir(mode=0o700)
        (local / "tools/large-cache").write_text("excluded")
        (local / "ca.crt").write_text("public export excluded")
        destination = self.root / "copy"
        backup.copy_platform_local(local, destination)
        self.assertFalse((destination / "tools").exists())
        self.assertFalse((destination / "ca.crt").exists())
        self.assertEqual({item.name for item in (destination / "secrets").iterdir()},
                         {"postgres_admin_password", "gitea_db_password", "integration_db_password",
                          "gitea_secret_key", "gitea_internal_token", "oauth2_jwt_secret",
                          "lfs_jwt_secret"})

    def test_read_env_rejects_foreign_project(self):
        local = self.local_fixture(self.root)
        env = local / "platform.env"
        env.write_text(env.read_text().replace("luojia-b02-deadbeef", "foreign"))
        with self.assertRaisesRegex(recovery.Refused, "unexpected source"):
            backup.read_env(env)

    def test_read_env_rejects_unpinned_image(self):
        local = self.local_fixture(self.root)
        env = local / 'platform.env'
        lines = env.read_text().splitlines()
        env.write_text('\n'.join('GITEA_IMAGE=unreviewed:latest' if line.startswith('GITEA_IMAGE=') else line
                                 for line in lines) + '\n')
        with self.assertRaisesRegex(recovery.Refused, 'reviewed lock'):
            backup.read_env(env)

    def test_lock_application_closes_previously_enabled_services(self):
        app = self.root / 'app.ini'
        app.write_text('APP_NAME = Fixture\n[server]\nHTTP_ADDR = 0.0.0.0\nDISABLE_SSH = false\n'
                       '[repository]\nDISABLE_HTTP_GIT = false\n[actions]\nENABLED = true\n'
                       '[oauth2]\nENABLED = true\n[security]\nDISABLE_WEBHOOKS = false\n')
        restore_tool.lock_application(app)
        parser = restore_tool.configparser.ConfigParser(interpolation=None)
        parser.read_string('[DEFAULT]\n' + app.read_text())
        self.assertEqual(parser.get('server', 'HTTP_ADDR'), '127.0.0.1')
        self.assertTrue(parser.getboolean('server', 'DISABLE_SSH'))
        self.assertTrue(parser.getboolean('repository', 'DISABLE_HTTP_GIT'))
        self.assertFalse(parser.getboolean('actions', 'ENABLED'))
        self.assertFalse(parser.getboolean('oauth2', 'ENABLED'))
        self.assertTrue(parser.getboolean('security', 'DISABLE_WEBHOOKS'))

    def test_materialize_rewrites_identity_and_keeps_stopped_lock(self):
        snapshot = self.root / "snapshot"
        public = snapshot / "public"
        secret = snapshot / "secrets"
        (public / "postgres").mkdir(parents=True, mode=0o700)
        (public / "gitea_data").mkdir(mode=0o700)
        secret.mkdir(parents=True, mode=0o700)
        (secret / "caddy_data").mkdir(mode=0o700)
        (secret / "caddy_config").mkdir(mode=0o700)
        for directory in (snapshot, public, secret):
            os.chmod(directory, 0o700)
        for database in ("gitea", "integration"):
            (public / f"postgres/{database}.dump").write_bytes(database.encode())
        config = public / "platform_config"
        config.mkdir(mode=0o700)
        policy = recovery.load_json(POLICY)
        for name in policy["public_config_files"]:
            (config / name).write_bytes((ROOT / f"infra/platform/{name}").read_bytes())
        local = self.local_fixture(self.root / "source")
        backup.copy_platform_local(local, secret / "platform_local")
        now = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
        receipt = {
            "version": "tb06-maintenance-v1",
            "checkpoint_id": "checkpoint-platform-0001",
            "issued_at": now,
            "source_project": "luojia-b02-deadbeef",
            "writers": {name: "closed" for name in policy["required_closed_or_paused_writers"]},
            "in_flight_transactions": 0,
            "residue": {name: 0 for name in policy["required_zero_residue"]},
            "evidence": [{"check": "adapter fixture", "result": "PASS"}],
        }
        (snapshot / "maintenance-receipt.json").write_text(json.dumps(receipt))
        bundle = self.root / "bundle"
        recovery.pack(snapshot, bundle, POLICY)
        target = self.root / "target"
        target.mkdir(mode=0o700)
        target_id = recovery.prepare_target(target)
        recovery.restore(bundle, POLICY, target, target_id)
        with mock.patch.object(restore_tool.os, "getuid", return_value=1000):
            instance, state = restore_tool.materialize(
                target, target_id, "luojia-b06-0123abcd", 19443)
        self.assertFalse(state["services_started"])
        self.assertFalse(state["writers_enabled"])
        env = (instance / ".local/platform.env").read_text()
        self.assertIn("COMPOSE_PROJECT_NAME=luojia-b06-0123abcd", env)
        self.assertIn("HTTPS_PORT=19443", env)
        app = (instance / ".local/app.ini").read_text()
        self.assertIn("ROOT_URL = https://localhost:19443/", app)
        self.assertIn("HTTP_ADDR = 127.0.0.1", app)
        self.assertIn("DISABLE_HTTP_GIT = true", app)
        self.assertEqual((instance / "Caddyfile").read_bytes(), restore_tool.LOCKED_CADDY)
        self.assertEqual((instance / ".local/secrets/gitea_secret_key").stat().st_mode & 0o777, 0o600)

    def test_materialize_rejects_default_port(self):
        with mock.patch.object(restore_tool.os, "getuid", return_value=1000):
            with self.assertRaisesRegex(recovery.Refused, "non-default"):
                restore_tool.materialize(self.root, "id", "luojia-b06-0123abcd", 8443)

    def test_apply_stops_postgres_when_wait_reports_failure(self):
        instance = self.root / "instance"
        instance.mkdir()
        state = {"project": "luojia-b06-0123abcd", "checkpoint_id": "checkpoint-test"}
        commands = []

        def fake_checked(_runner, command, _environment, **_kwargs):
            commands.append(command)
            if "up" in command:
                raise recovery.Refused("simulated wait failure after container start")
            return b""

        with (mock.patch.object(restore_tool, "materialize", return_value=(instance, state)),
              mock.patch.object(restore_tool, "compose_context", return_value=(["docker", "compose"], {})),
              mock.patch.object(restore_tool, "copy_into_container"),
              mock.patch.object(restore_tool.os, "getuid", return_value=1000),
              mock.patch.object(restore_tool, "checked", side_effect=fake_checked)):
            with self.assertRaisesRegex(recovery.Refused, "simulated wait failure"):
                restore_tool.apply(self.root, "target", state["project"], 19443, object())
        self.assertTrue(any(command[-2:] == ["stop", "postgres"] for command in commands))

    def test_apply_reports_unknown_when_postgres_cannot_be_stopped(self):
        instance = self.root / "instance"
        instance.mkdir()
        state = {"project": "luojia-b06-0123abcd", "checkpoint_id": "checkpoint-test"}

        def fake_checked(_runner, command, _environment, **_kwargs):
            if "up" in command:
                raise recovery.Refused("simulated wait failure")
            if command[-2:] == ["stop", "postgres"]:
                raise recovery.Refused("simulated stop failure")
            return b""

        with (mock.patch.object(restore_tool, "materialize", return_value=(instance, state)),
              mock.patch.object(restore_tool, "compose_context", return_value=(["docker", "compose"], {})),
              mock.patch.object(restore_tool, "copy_into_container"),
              mock.patch.object(restore_tool.os, "getuid", return_value=1000),
              mock.patch.object(restore_tool, "checked", side_effect=fake_checked)):
            with self.assertRaisesRegex(recovery.Refused, "service state is unknown"):
                restore_tool.apply(self.root, "target", state["project"], 19443, object())

    def test_apply_refuses_existing_project_before_consuming_target(self):
        def fake_checked(_runner, command, _environment, **_kwargs):
            if command[:3] == ["docker", "volume", "ls"]:
                return b"existing-volume\n"
            return b""

        with (mock.patch.object(restore_tool, "checked", side_effect=fake_checked),
              mock.patch.object(restore_tool.os, "getuid", return_value=1000),
              mock.patch.object(restore_tool, "materialize") as materialize):
            with self.assertRaisesRegex(recovery.Refused, "not blank"):
                restore_tool.apply(self.root, "target", "luojia-b06-0123abcd", 19443, object())
        materialize.assert_not_called()

    def test_collect_runs_consistent_order_and_excludes_sessions(self):
        platform = self.root / "source-platform"
        platform.mkdir(mode=0o700)
        local = self.local_fixture(platform)
        (platform / "compose.yaml").write_text("services: {}\n")
        policy = recovery.load_json(POLICY)
        receipt = {
            "version": "tb06-maintenance-v1",
            "checkpoint_id": "checkpoint-collector-test",
            "issued_at": dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z"),
            "source_project": "luojia-b02-deadbeef",
            "writers": {name: "closed" for name in policy["required_closed_or_paused_writers"]},
            "in_flight_transactions": 0,
            "residue": {name: 0 for name in policy["required_zero_residue"]},
            "evidence": [{"check": "protocol-double", "result": "PASS"}],
        }
        receipt_path = self.root / "maintenance-receipt.json"
        receipt_path.write_text(json.dumps(receipt))

        class FakeRunner:
            def __init__(self):
                self.commands = []
                self.postgres_stopped = False

            def run(fake, command, *, env, timeout=300, binary=False):
                fake.commands.append(command)
                output = b"" if binary else ""
                if command[:2] == ["docker", "cp"]:
                    source = command[2].split(":", 1)[1]
                    destination = Path(command[3])
                    if source.startswith("/var/lib/gitea"):
                        (destination / "git/repositories/demo.git").mkdir(parents=True)
                        (destination / "git/repositories/demo.git/HEAD").write_text("ref: refs/heads/main\n")
                        (destination / "data/sessions").mkdir(parents=True)
                        (destination / "data/sessions/old").write_text("must-not-survive")
                    elif source.startswith("/etc/gitea"):
                        (destination / "app.ini").write_bytes((local / "app.ini").read_bytes())
                    else:
                        (destination / "state").write_text("persistent")
                elif "--status" in command and "running" in command:
                    output = "" if fake.postgres_stopped else "postgres\n"
                elif command[-2:] == ["stop", "postgres"]:
                    fake.postgres_stopped = True
                elif "--quiet" in command and command[-1] == "gitea":
                    output = "a" * 64 + "\n"
                elif "--quiet" in command and command[-1] == "caddy":
                    output = "b" * 64 + "\n"
                elif "pg_dumpall" in command:
                    output = b"CREATE ROLE gitea;\n"
                elif "pg_dump" in command:
                    database = command[command.index("-d") + 1]
                    output = ("custom-dump-" + database).encode()
                elif "config" in command and "--format" in command:
                    output = json.dumps({"services": {name: {} for name in ("gitea", "postgres", "caddy")}})
                elif "psql" in command:
                    output = "0\n"
                return mock.Mock(returncode=0, stdout=output)

        runner = FakeRunner()
        output = self.root / "checkpoint"
        index = backup.collect(receipt_path, output, runner, platform=platform,
                               config_source=ROOT / "infra/platform",
                               compose_files=[platform / "compose.yaml"])
        self.assertEqual(index["checkpoint_id"], receipt["checkpoint_id"])
        recovery.verify_bundle(output, POLICY)
        data_paths = {item["path"] for item in index["archives"]["platform-data.tar.gz"]["entries"]}
        self.assertNotIn("gitea_data/data/sessions/old", data_paths)
        self.assertTrue(any(command[-2:] == ["stop", "postgres"] for command in runner.commands))

    def test_source_rejects_unbacked_effective_volume_before_stopping(self):
        baseline = {"services": {name: {} for name in ("gitea", "postgres", "caddy")}}
        actual = json.loads(json.dumps(baseline))
        actual["services"]["gitea"]["volumes"] = [{"source": "/unbacked", "target": "/data"}]
        with mock.patch.object(backup, "checked", side_effect=[json.dumps(actual), json.dumps(baseline)]):
            with self.assertRaisesRegex(recovery.Refused, "unsupported override"):
                backup.validate_source_model(["docker", "compose", "-f", "/source/compose.yaml"],
                                             {}, object(), Path("/source"), ROOT / "infra/platform")

    def test_apply_restores_both_databases_sanitizes_tokens_and_stops(self):
        instance = self.root / "instance"
        instance.mkdir()
        restored = self.root / "restored/public/postgres"
        restored.mkdir(parents=True)
        for database in ("gitea", "integration"):
            (restored / f"{database}.dump").write_bytes(database.encode())
        state = {"project": "luojia-b06-0123abcd", "checkpoint_id": "checkpoint-test",
                 "services_started": False, "writers_enabled": False}
        commands = []
        inputs = []

        def fake_checked(_runner, command, _environment, **_kwargs):
            commands.append(command)
            inputs.append(_kwargs.get("input_bytes"))
            if any("SELECT count(*)" in part for part in command):
                return b"0\n"
            return b""

        with (mock.patch.object(restore_tool, "materialize", return_value=(instance, state)),
              mock.patch.object(restore_tool, "compose_context", return_value=(["docker", "compose"], {})),
              mock.patch.object(restore_tool, "copy_into_container"),
              mock.patch.object(restore_tool.os, "getuid", return_value=1000),
              mock.patch.object(restore_tool, "checked", side_effect=fake_checked)):
            result = restore_tool.apply(self.root, "target", state["project"], 19443, object())
        self.assertEqual(result["database_restore"], "PASS")
        self.assertTrue((instance / "APPLIED_LOCKED.json").is_file())
        self.assertEqual(sum("pg_restore" in command for command in commands), 2)
        self.assertTrue(any(payload and b"TRUNCATE TABLE" in payload for payload in inputs))
        self.assertTrue(any(command[-2:] == ["stop", "postgres"] for command in commands))

    def test_fixture_rejects_output_before_mutating_platform(self):
        missing_parent = self.root / "missing" / "credentials.json"
        report_parent = self.root / "reports"
        report_parent.mkdir(mode=0o700)
        report = report_parent / "report.json"
        arguments = ["tb06_fixture.py", "--container", "fixture-gitea", "create",
                     "--credentials", str(missing_parent), "--report", str(report)]
        with (mock.patch.object(sys, "argv", arguments),
              mock.patch.object(fixture_tool, "create") as create,
              mock.patch("builtins.print")):
            self.assertEqual(fixture_tool.main(), 1)
        create.assert_not_called()


if __name__ == "__main__":
    unittest.main()
