"""Local packaging/worker tests use explicit tool and isolation doubles only."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
DEMO = ROOT / 'services/scanner/demo'
# Load without shadowing other services' conventional module names.
spec = importlib.util.spec_from_file_location('d05_prepare_tests', DEMO / 'prepare.py')
prepare = importlib.util.module_from_spec(spec); spec.loader.exec_module(prepare)
from supply_helpers import SastDouble


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.packets, cls.expected = prepare.fixed_packets()

    def test_fixed_cases_from_reviewed_manifest(self):
        manifest = json.loads((ROOT / 'tests/fixtures/luojia_safe/expected-manifest.json').read_bytes())
        expected = {c['id'].lower() for c in manifest['cases'] if c['category'] in ('sast', 'sca', 'path_probe')}
        self.assertEqual(set(self.packets), expected)
        self.assertEqual(len(expected), 28)
        for key, packet in self.packets.items():
            self.assertEqual(packet['value']['candidate']['tree_oid'], self.expected[key]['tree_oid'])
            self.assertEqual(packet['test_clock'], prepare.FIXED_CLOCK)
            self.assertTrue(all(s['data_class'] == 'SYNTHETIC_TEST_DOUBLE' for s in packet['snapshots'].values()))

    def test_prepare_never_calls_parser_installer_or_tool(self):
        with patch('luojia_scanner.supply.dependencies.inventory', side_effect=AssertionError('no parse')):
            self.assertEqual(len(prepare.fixed_packets()[0]), 28)

    def test_fixed_byte_manifest_and_worker_double_no_hook_execution(self):
        with tempfile.TemporaryDirectory() as folder:
            context = Path(folder) / 'context'; wheels = Path(folder) / 'wheels'; wheels.mkdir()
            (wheels / 'INERT_TEST.whl').write_bytes(b'NOT_EXECUTABLE_TEST_DOUBLE')
            manifest = prepare.prepare(context, '1' * 40, require_committed=False, wheels=wheels)
            sys.path.insert(0, str(context))
            try:
                spec = importlib.util.spec_from_file_location('d05_worker_test', context / 'worker.py')
                worker = importlib.util.module_from_spec(spec); spec.loader.exec_module(worker)
                value = worker.execute('lj-py-sql-positive', root=context, inputs=context / 'packets', engine=SastDouble(['LJ-PY-SQL']), observe=False)
                self.assertEqual(value['report']['checks']['sast']['verdict'], 'block')
                self.assertTrue(value['report']['checks']['sast']['test_double'])
                self.assertTrue(value['hook_marker_absent'])
                self.assertFalse(value['profile_approved'])
                with self.assertRaises(ValueError): worker.execute('../escape', root=context, observe=False)
                with self.assertRaises(ValueError): worker.execute('unreviewed', root=context, observe=False)
                path = context / 'packets/lj-py-sql-positive.json'; path.write_text('{}')
                with self.assertRaisesRegex(ValueError, 'INPUT_HASH'):
                    worker.execute('lj-py-sql-positive', root=context, inputs=context / 'packets', engine=SastDouble(), observe=False)
            finally: sys.path.remove(str(context))

    def test_test_clock_not_usable_for_official_snapshots(self):
        from luojia_scanner.supply.service import scan
        from luojia_scanner.objects import Rejected
        from supply_helpers import NOW
        value = self.packets['lj-py-sql-negative']
        snapshots = json.loads(json.dumps(value['snapshots']))
        snapshots['vulnerability']['data_class'] = 'OFFICIAL_EXACT_PROJECTION'
        with self.assertRaisesRegex(Rejected, 'TEST_CLOCK_FORBIDDEN'):
            scan(value['value'], snapshots, pins=value['pins'], engine=SastDouble(), test_mode=True, intelligence_now=NOW)

    def test_native_c04_profile_changes_only_its_new_fixture_files(self):
        spec = importlib.util.spec_from_file_location('d05_c04_profile_test', ROOT / 'tests/integration/supply_scanning/verify_c04.py')
        harness = importlib.util.module_from_spec(spec); spec.loader.exec_module(harness)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def original(path, project, port):
                (path / 'app.ini').write_text('DISABLE_HTTP_GIT = true\nDISABLE_GIT_HOOKS = true\n')
                (path / 'Caddyfile').write_text('@api path /api/v1/* /swagger.v1.json\n')
                return {'sentinel': 'unchanged model'}
            result = harness.fixed_git_profile(original, root, 'luojia-c02-' + 'a' * 12, 8443)
            self.assertEqual(result, {'sentinel': 'unchanged model'})
            self.assertIn('DISABLE_GIT_HOOKS = true', (root / 'app.ini').read_text())
            self.assertIn('/c03-owner/c03-private.git/*', (root / 'Caddyfile').read_text())
            with self.assertRaises(RuntimeError): harness.fixed_git_profile(original, root, 'maintenance-platform', 8443)

    def test_assigned_packet_official_clock_and_profile_binding(self):
        from datetime import datetime, timedelta, timezone
        from supply_helpers import packet, snapshots, pypi
        from luojia_scanner.supply.common import digest

        value = packet(head=pypi())
        official = snapshots(value, official=True)
        now = datetime.now(timezone.utc) - timedelta(seconds=5)
        for snapshot in official.values():
            for field in ('source_modified_at', 'source_checked_at', 'fetched_at'):
                snapshot[field] = now.isoformat()
            snapshot['expires_at'] = (now + timedelta(hours=2)).isoformat()
        fixed = {'value': value, 'snapshots': official,
                 'pins': {kind: digest(snapshot) for kind, snapshot in official.items()}}
        current, _ = prepare.profile()
        lock = {**current, 'state': 'FIXED_DEMO_NO_GATE_PERMIT'}
        pin = digest(lock)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            assignment = root / 'assignment.json'
            assignment.write_text(json.dumps(fixed))
            assignment.chmod(0o600)
            unapproved_context = root / 'unapproved'
            with patch.object(prepare, 'profile', return_value=(lock, pin)):
                _, unapproved = prepare.assigned_packet(assignment)
                self.assertFalse(unapproved['profile_approved'])
                prepare.prepare(unapproved_context, '1' * 40, require_committed=False, assignment=assignment)
            approved = ({**lock, 'state': 'APPROVED'}, pin)
            context = root / 'context'
            with patch.object(prepare, 'profile', return_value=approved):
                manifest = prepare.prepare(context, '1' * 40, require_committed=False, assignment=assignment)
            expected = manifest['cases']['c08-assigned']['report_expectation']
            self.assertEqual(expected['binding_digest'], digest(value['binding']))
            self.assertEqual(set(expected['inventory']), {'base', 'head', 'candidate'})

            sys.path.insert(0, str(context))
            try:
                spec = importlib.util.spec_from_file_location('d05_assigned_worker_test', context / 'worker.py')
                worker = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(worker)

                class EngineFixture(SastDouble):
                    test_double = False

                with patch.object(worker, 'profile', return_value=approved), patch(
                    'luojia_scanner.supply.sast.profile', return_value=approved
                ):
                    result = worker.execute('c08-assigned', root=context, inputs=context / 'packets',
                                            engine=EngineFixture(), observe=False)
                self.assertEqual(result['report']['d05_verdict'], 'pass')
                with patch.object(worker, 'profile', return_value=(lock, pin)):
                    with self.assertRaisesRegex(ValueError, 'PROFILE_NOT_APPROVED'):
                        worker.execute('c08-assigned', root=context, inputs=context / 'packets',
                                       engine=EngineFixture(), observe=False)
                self.assertEqual(result['intelligence_class'], 'OFFICIAL_EXACT_PROJECTION')
                from luojia_scanner.supply.report import validate_native
                with patch.object(worker, 'profile', return_value=(lock, pin)), patch(
                    'luojia_scanner.supply.sast.profile', return_value=(lock, pin)
                ):
                    proof_only = worker.execute('c08-assigned', root=unapproved_context,
                                                inputs=unapproved_context / 'packets',
                                                engine=EngineFixture(), observe=False)
                self.assertEqual(proof_only['report']['d05_verdict'], 'unknown')
                self.assertFalse(proof_only['profile_approved'])
                self.assertEqual(validate_native(proof_only['report'],
                                                  expected=unapproved['report_expectation'],
                                                  producer_verified=True, metadata_only=True,
                                                  official_projection=True), 'unknown')
                with patch('luojia_scanner.supply.report.profile', return_value=approved):
                    self.assertEqual(validate_native(result['report'], expected=expected,
                                                      producer_verified=True, metadata_only=True,
                                                      approved_profile_digest=pin), 'unknown')
            finally:
                sys.path.remove(str(context))
