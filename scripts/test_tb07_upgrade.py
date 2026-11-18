import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import tb07_upgrade_rehearsal as upgrade


class UpgradeBoundaryTests(unittest.TestCase):
    def test_foreign_image_or_live_adoption_cannot_be_selected_by_editing_lock(self):
        accepted = upgrade.candidate()
        for field, value in (("repository", "example.invalid/other"),
                             ("platform_digest", "sha256:" + "0" * 64),
                             ("live_platform_change", True)):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                lock = Path(directory) / "lock.json"
                lock.write_text(json.dumps(dict(accepted, **{field: value})))
                with mock.patch.object(upgrade, "LOCK", lock), self.assertRaises(upgrade.b06.recovery.Refused):
                    upgrade.candidate()

    def test_only_upgrade_restore_gets_candidate_image(self):
        operator = upgrade.UpgradeRehearsal.__new__(upgrade.UpgradeRehearsal)
        operator.image = "docker.gitea.com/gitea@sha256:" + "0" * 64
        with tempfile.TemporaryDirectory() as directory:
            instance = Path(directory) / "restore-target/instance"
            instance.mkdir(parents=True)
            restored = (["docker", "compose", "-f", str(instance / "compose.yaml")], {})
            live = (["docker", "compose", "-f", "/opt/luojia/b04-platform/compose.yaml"], {})
            source = (["docker", "compose", "-f", str(Path(directory) / "source/compose.yaml")], {})
            with mock.patch.object(upgrade.b06.Rehearsal, "compose", return_value=b"") as invoke:
                for mode, context in (("upgrade", live), ("upgrade", source), ("rollback", restored)):
                    operator.mode = mode
                    operator.compose(context, ["up"])
                    self.assertEqual(context, invoke.call_args.args[0])
                self.assertFalse((instance / "b07-upgrade.override.json").exists())
                operator.mode = "upgrade"
                operator.compose(restored, ["up"])
                applied = invoke.call_args.args[0]
                self.assertEqual(["-f", str(instance / "b07-upgrade.override.json")], applied[0][-2:])
                self.assertEqual(operator.image, json.loads((instance / "b07-upgrade.override.json").read_text())["services"]["gitea"]["image"])


if __name__ == "__main__":
    unittest.main()
