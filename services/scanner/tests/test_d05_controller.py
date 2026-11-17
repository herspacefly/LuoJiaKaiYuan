"""Controller boundaries with explicit trusted-proof simulations; no daemon/tool."""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from luojia_scanner.supply.common import digest
from supply_helpers import SastDouble

ROOT = Path(__file__).resolve().parents[3]
DEMO = ROOT / 'services/scanner/demo'
spec = importlib.util.spec_from_file_location('d05_controller_test', DEMO / 'controller.py')
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)


class TrustedProofSimulation(SastDouble):
    # Simulates the controller's authenticated image, not a real tool execution.
    test_double = False


class ControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(); cls.addClassCleanup(cls.temp.cleanup)
        cls.context = Path(cls.temp.name) / 'context'
        wheels = Path(cls.temp.name) / 'wheels'; wheels.mkdir()
        cls.manifest = mod.prepare.prepare(cls.context, '1' * 40, require_committed=False, wheels=wheels)
        spec = importlib.util.spec_from_file_location('d05_worker_control_test', cls.context / 'worker.py')
        sys.path.insert(0, str(cls.context))
        try:
            cls.worker = importlib.util.module_from_spec(spec); spec.loader.exec_module(cls.worker)
        finally: sys.path.remove(str(cls.context))

    def controller(self):
        c = object.__new__(mod.Controller)
        c.context = self.context; c.manifest = self.manifest
        return c

    def envelope(self):
        value = self.worker.execute('lj-py-sql-positive', root=self.context, inputs=self.context / 'packets',
                                    engine=TrustedProofSimulation(['LJ-PY-SQL']), observe=False)
        value['isolation'] = dict(uid=65532, gid=65532, input_readonly=True, root_readonly=True,
            fresh_workspace=True, marker_written=True, network_denied=sorted(mod.base.DENIAL_CLASSES),
            forbidden_paths_inaccessible=True, credential_env_absent=True)
        return value

    def test_bound_proof_simulation_accepted_as_block_only(self):
        value = self.envelope()
        result = self.controller()._validate_envelope(json.dumps(value), 'lj-py-sql-positive')
        self.assertEqual(result['report']['verdict'], 'block')
        self.assertFalse(result['profile_approved'])
        self.assertEqual(result['report']['checks']['secret']['error_code'], 'SEPARATE_D08_RESULT_REQUIRED')

    def test_tampered_rehashed_semantics_and_missing_proof_refused(self):
        mutations = [lambda e: e.update(packet_sha256='f' * 64),
                     lambda e: e['report'].update(input_digest='f' * 64),
                     lambda e: e['report'].update(verdict='pass'),
                     lambda e: e['report']['checks']['sast'].update(findings=[]),
                     lambda e: e.update(sast_proof=[]),
                     lambda e: e.update(intelligence_class='OFFICIAL_EXACT_PROJECTION'),
                     lambda e: e['isolation'].update(input_readonly=False)]
        for mutate in mutations:
            value = self.envelope(); mutate(value)
            value['report']['result_digest'] = digest({k: v for k, v in value['report'].items() if k != 'result_digest'})
            with self.subTest(mutate=mutate), self.assertRaises((mod.Refused, ValueError)):
                self.controller()._validate_envelope(json.dumps(value), 'lj-py-sql-positive')

    def test_actual_wall_clock_not_replaced_by_synthetic_clock(self):
        value = self.envelope()
        self.assertGreater(datetime.fromisoformat(value['report']['created_at']), datetime(2026, 11, 8, tzinfo=timezone.utc))
        self.assertEqual(value['report']['intelligence_evaluated_at'], '2026-11-08T00:00:00+00:00')
        value['report']['created_at'] = '2026-11-08T00:00:00+00:00'; value['report']['expires_at'] = '2026-11-09T00:00:00+00:00'
        value['report']['result_digest'] = digest({k: v for k, v in value['report'].items() if k != 'result_digest'})
        with self.assertRaises(mod.Refused): self.controller()._validate_envelope(json.dumps(value), 'lj-py-sql-positive')

    def test_no_admission_for_arbitrary_case_or_path(self):
        c = self.controller()
        with self.assertRaises(mod.Refused): c._admit_scan('../outside')
        with self.assertRaises(mod.Refused): c._admit_scan('https://unknown.invalid')

    def test_create_fixed_isolation_and_lifecycle_owner(self):
        c = self.controller(); c.config = {'owner': 'test-only'}
        c.activation = {'denial_targets': [], 'image_id': 'sha256:' + 'a' * 64}
        argv = c._create_scan_args({'name': 'fixed', 'environment_id': 'b' * 32, 'job_id': 'test-only'}, 'lj-py-sql-negative')
        for flag in ('--read-only', '--network=none', '--cap-drop=ALL', '--security-opt=no-new-privileges:true'):
            self.assertIn(flag, argv)
        self.assertIn('org.luojia.task=T-B04', argv)
        self.assertIn('org.luojia.scan-task=T-D05', argv)
        self.assertIn('268435456', argv)
        self.assertNotIn('--privileged', argv)
        self.assertNotIn('--volume', argv)

    def test_controller_never_reparses_input_or_runs_scanner(self):
        value = self.envelope()
        with patch('luojia_scanner.supply.dependencies.inventory', side_effect=AssertionError('input parser on control plane')), \
             patch('luojia_scanner.supply.sast.scan', side_effect=AssertionError('scanner on control plane')):
            self.assertEqual(self.controller()._validate_envelope(json.dumps(value), 'lj-py-sql-positive')['report']['verdict'], 'block')

    def test_all_fixed_case_reports_match_the_frozen_metadata(self):
        for case, expected in self.manifest['cases'].items():
            rules = [expected['rule_id']] if expected['category'] == 'sast' and expected['positive'] else []
            value = self.worker.execute(case, root=self.context, inputs=self.context / 'packets',
                                        engine=TrustedProofSimulation(rules), observe=False)
            value['isolation'] = self.envelope()['isolation']
            with self.subTest(case=case):
                self.assertEqual(self.controller()._validate_envelope(json.dumps(value), case), value)
