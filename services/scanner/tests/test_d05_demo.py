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
