"""C04 shape/binding doubles; not a real C04 API/ACL test."""
from copy import deepcopy
from types import SimpleNamespace
import unittest
from luojia_scanner.objects import Rejected
from luojia_scanner.supply.common import digest
from luojia_scanner.supply.c04 import from_d05
from luojia_scanner.supply.report import validate_native
from luojia_scanner.supply.service import scan
from luojia_scanner.supply.sast import profile
from supply_helpers import NOW, pypi, packet, snapshots, SastDouble, advisory


class ProofDouble:
    def __init__(self, task, receipt):
        self.task = task; self.receipt = receipt
        self.observed = {'environment_id': 'test-env'}
        self.lease = {'task_id': task.id, 'attempt': 1, 'fence': 1, 'lease_id': 'test-only', 'worker_id': 'test-worker', 'expires_at': 0}
        self.ledger = self; self.completions = []
    def verify(self, task, receipt):
        if receipt != self.receipt or task is not self.task: raise Rejected('BINDING_MISMATCH')
        return {'status': 'clean', 'residue': False}
    def attach_completion(self, *args): self.completions.append(args)


class C04Tests(unittest.TestCase):
    def fixture(self):
        value = packet(head=pypi())
        intel = snapshots(value, {'vulnerability': [advisory()]}); pins = {k: digest(v) for k, v in intel.items()}
        class TrustedEngineSimulation(SastDouble): test_double = False
        native = scan(value, intel, pins=pins, engine=TrustedEngineSimulation(), now=NOW, test_mode=True)
        receipt = {'job_id': 'test-only'}
        task = SimpleNamespace(id='test-only-task', binding=dict(value['binding'], policy_digest='sha256:' + 'f' * 64), plan={
            'input_digest': 'b' * 64, 'rules_digest': profile()[1], 'd05_intelligence_pins': pins,
            'd05_binding_digest': digest(value['binding']), 'config_digest': 'c' * 64})
        proof = ProofDouble(task, receipt)
        proof.d05_result_digest = native['result_digest']
        task.plan['d05_report_expectation'] = {k:native[k] for k in ('binding_digest','input_digest','profile_digest','intelligence_evaluated_at','snapshots','inventory','dependency_review')}
        task.plan['d05_report_expectation'].update(files=[],sast_paths=[],advisory_ids=['LJ-TEST-VULN-0001'],dependency_keys=[n['key'] for n in native['inventory']['candidate']['nodes']],supply_findings={k:native['checks'][k]['findings_by_scope'] for k in ('sca','malicious_package')})
        outcome = {'environment_id': 'test-env', 'manifest_sha256': 'c' * 64, 'report': {'version': 'd05-worker-envelope-v1',
            'packet_sha256': 'b' * 64, 'report': native}}
        kw = dict(value=value, pins=pins, stamp=NOW)
        return task, receipt, outcome, proof, kw

    def test_c04_exact_shape_no_fabricated_full_gate(self):
        task, receipt, outcome, proof, kw = self.fixture()
        result = from_d05(task, receipt, outcome, proof, **kw)
        self.assertEqual(set(result), {'binding', 'runtime', 'execution', 'cleanup', 'coverage', 'intelligence', 'verdict', 'input_digest', 'findings'})
        self.assertEqual(result['coverage'], 'partial'); self.assertEqual(result['verdict'], 'block')
        self.assertEqual(result['input_digest'], task.plan['input_digest'])
        self.assertEqual(len(proof.completions), 1)
        self.assertEqual(result['intelligence'][0]['status'], 'unavailable')
        self.assertEqual(set(result['findings'][0]), {'rule_id', 'path_digest', 'fingerprint', 'severity'})

    def test_wrong_environment_packet_profile_snapshot_refused_before_completion(self):
        for mutate in (lambda t,r,o,k:o.update(environment_id='foreign'),
                       lambda t,r,o,k:o['report'].update(packet_sha256='f' * 64),
                       lambda t,r,o,k:t.plan.update(rules_digest='f' * 64),
                       lambda t,r,o,k:t.plan.update(d05_intelligence_pins={})):
            task, receipt, outcome, proof, kw = self.fixture(); mutate(task, receipt, outcome, kw)
            with self.assertRaises(Rejected): from_d05(task, receipt, outcome, proof, **kw)
            self.assertEqual(proof.completions, [])

    def test_cleanup_unknown_refused_and_no_claimed_binding_from_job(self):
        task, receipt, outcome, proof, kw = self.fixture()
        proof.verify = lambda *args: {'status': 'unknown', 'residue': None}
        with self.assertRaises(Rejected): from_d05(task, receipt, outcome, proof, **kw)
        self.assertEqual(proof.completions, [])
        task, receipt, outcome, proof, kw = self.fixture()
        task.binding = dict(task.binding, repository_id=999)
        with self.assertRaises(Rejected): from_d05(task, receipt, outcome, proof, **kw)
        self.assertEqual(proof.completions, [])

    def test_no_source_parser_on_c04_and_missing_control_seal_refused(self):
        from unittest.mock import patch
        task, receipt, outcome, proof, kw = self.fixture()
        with patch('luojia_scanner.supply.dependencies.inventory', side_effect=AssertionError('input parser on C04')):
            self.assertEqual(from_d05(task, receipt, outcome, proof, **kw)['verdict'], 'block')
        del proof.d05_result_digest
        with self.assertRaisesRegex(Rejected, 'CONTROL_PLANE_PROOF_REQUIRED'):
            from_d05(task, receipt, outcome, proof, **kw)

    def test_demo_lock_cannot_be_used_for_gate_validation(self):
        task, _, outcome, _, kw = self.fixture()
        from unittest.mock import patch
        lock, pin = profile()
        with patch('luojia_scanner.supply.report.profile',
                   return_value=({**lock, 'state': 'FIXED_DEMO_NO_GATE_PERMIT'}, pin)), \
                self.assertRaisesRegex(Rejected, 'PROFILE_NOT_APPROVED'):
            validate_native(outcome['report']['report'],
                            expected=task.plan['d05_report_expectation'],
                            producer_verified=True, cleanup_verified=True,
                            approved_profile_digest=profile()[1], now=kw['stamp'])

    def test_assigned_official_reports_can_supply_d05_coverage(self):
        from unittest.mock import patch

        task, receipt, outcome, proof, kw = self.fixture()
        lock, profile_digest = profile()
        value = kw['value']
        intel = snapshots(value, official=True)
        pins = {kind: digest(snapshot) for kind, snapshot in intel.items()}

        class TrustedEngineSimulation(SastDouble):
            test_double = False

        with patch('luojia_scanner.supply.sast.profile',
                   return_value=({**lock, 'state': 'APPROVED'}, profile_digest)):
            native = scan(value, intel, pins=pins, engine=TrustedEngineSimulation(),
                          now=NOW, sources_verified=True, profile_approved=True)
        outcome['report']['report'] = native
        proof.d05_result_digest = native['result_digest']
        proof.gate_candidate = lambda _: value['binding']
        task.kind = 'sca'
        task.plan.update(full_intelligence_verified=True, d05_intelligence_pins=pins)
        expected = task.plan['d05_report_expectation']
        for name in ('snapshots', 'inventory', 'dependency_review'):
            expected[name] = native[name]
        expected['supply_findings'] = {kind: native['checks'][kind]['findings_by_scope']
                                       for kind in ('sca', 'malicious_package')}
        kw['pins'] = pins

        with patch('luojia_scanner.supply.report.profile',
                   return_value=({**lock, 'state': 'APPROVED'}, profile_digest)):
            report = from_d05(task, receipt, outcome, proof, **kw)
        self.assertEqual((report['coverage'], report['verdict']), ('complete', 'pass'))
        self.assertTrue(all(item['status'] == 'fresh' for item in report['intelligence']))
