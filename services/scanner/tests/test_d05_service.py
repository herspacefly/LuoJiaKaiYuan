from copy import deepcopy
from datetime import timedelta
import unittest
from luojia_scanner.objects import Rejected
from luojia_scanner.supply.common import digest
from luojia_scanner.supply.service import scan
from luojia_scanner.supply.report import validate, usable
from supply_helpers import NOW, make_tree, pypi, packet, snapshots, advisory, SastDouble


class ServiceTests(unittest.TestCase):
    def run_scan(self, value=None, intel=None, engine=None, **kwargs):
        value = value or packet(head=pypi())
        intel = intel if intel is not None else snapshots(value)
        return scan(value, intel, pins={k: digest(v) for k, v in intel.items()}, engine=engine or SastDouble(),
                    now=NOW, test_mode=True, **kwargs)

    def test_four_classes_and_synthetic_never_pass(self):
        result = self.run_scan(profile_approved=True)
        self.assertEqual(set(result['checks']), {'secret', 'sast', 'sca', 'malicious_package'})
        self.assertEqual(result['checks']['secret']['error_code'], 'SEPARATE_D08_RESULT_REQUIRED')
        self.assertEqual(result['checks']['sca']['verdict'], 'unknown')
        self.assertEqual(result['verdict'], 'unknown')
        self.assertEqual(result['coverage'], 'partial')
        self.assertEqual(result['authorization'], 'NOT_A_PERMIT')

    def test_added_high_existing_malicious_removed_and_candidate_divergence(self):
        for kind, check in (('vulnerability', 'sca'), ('malicious_package', 'malicious_package')):
            for base in (make_tree(), pypi()):
                value = packet(base=base, head=pypi())
                intel = snapshots(value, {kind: [advisory(kind)]})
                result = self.run_scan(value, intel)
                self.assertEqual(result['checks'][check]['verdict'], 'block')
                self.assertEqual(result['verdict'], 'block')
            value = packet(base=pypi(), head=pypi(), candidate=make_tree())
            intel = snapshots(value, {kind: [advisory(kind)]})
            result = self.run_scan(value, intel)
            self.assertEqual(result['checks'][check]['findings'], [])
            self.assertNotEqual(result['verdict'], 'block')
            self.assertEqual(len(result['dependency_review']['candidate']['removed']), 1)

    def test_high_sast_and_missing_malicious_keep_distinct(self):
        value = packet(head=make_tree({'source.py': 'inert\n'}))
        intel = snapshots(value); del intel['malicious_package']
        result = self.run_scan(value, intel, SastDouble(['LJ-PY-SQL']))
        self.assertEqual(result['checks']['sast']['verdict'], 'block')
        self.assertEqual(result['checks']['malicious_package']['error_code'], 'MISSING_INTELLIGENCE')
        self.assertEqual(result['verdict'], 'block')
        self.assertEqual(result['d05_coverage'], 'partial')

    def test_no_intel_no_pin_private_source_never_clean(self):
        result = self.run_scan(intel={})
        self.assertEqual(result['checks']['sca']['error_code'], 'MISSING_INTELLIGENCE')
        value = packet(head=pypi())
        value['candidate']['declarations']['requirements.txt']['source'] = 'https://private.invalid'
        result = self.run_scan(value, intel={})
        self.assertEqual(result['checks']['sca']['error_code'], 'UNSUPPORTED_SOURCE')
        self.assertEqual(result['verdict'], 'unknown')

    def test_new_intelligence_blocks_retained_dependency(self):
        value = packet(base=pypi(), head=pypi()); old = snapshots(value)
        new = snapshots(value, {'vulnerability': [advisory()]})
        value['reason'] = 'intelligence'
        self.assertEqual(self.run_scan(value, old)['checks']['sca']['findings'], [])
        result = self.run_scan(value, new)
        self.assertEqual(result['dependency_review']['candidate']['added'], [])
        self.assertEqual(result['checks']['sca']['verdict'], 'block')

    def test_rule_rescan_recomputes_full_candidate(self):
        value = packet(head=make_tree({'source.py': 'inert\n'})); value['reason'] = 'rules'
        engine = SastDouble(['LJ-PY-SQL']); result = self.run_scan(value, snapshots(value), engine)
        self.assertEqual(len(engine.calls), 1)
        self.assertEqual(result['checks']['sast']['verdict'], 'block')

    def test_tamper_rehash_still_rejected_and_trust_defaults_false(self):
        value = packet(head=pypi()); intel = snapshots(value)
        pins = {k: digest(v) for k, v in intel.items()}
        result = self.run_scan(value, intel)
        kwargs = dict(value=value, snapshots=intel, pins=pins, engine=SastDouble(), now=NOW)
        self.assertFalse(usable(result, **kwargs))
        verdict = validate(result, **kwargs, producer_verified=True, cleanup_verified=True)
        self.assertEqual(verdict, 'unknown')
        for mutate in (lambda x: x.update(verdict='pass'), lambda x: x.update(coverage='complete'),
                       lambda x: x.update(profile_digest='0' * 64), lambda x: x['checks']['sca'].update(verdict='pass'),
                       lambda x: x.update(findings=[]), lambda x: x.update(input_digest='0' * 64)):
            forged = deepcopy(result); mutate(forged)
            forged['result_digest'] = digest({k: v for k, v in forged.items() if k != 'result_digest'})
            with self.assertRaises(Rejected): validate(forged, **kwargs, producer_verified=True, cleanup_verified=True)

    def test_report_expiry_and_snapshot_expiry_on_receipt(self):
        value = packet(head=pypi()); intel = snapshots(value)
        result = self.run_scan(value, intel)
        kwargs = dict(value=value, snapshots=intel, pins={k: digest(v) for k, v in intel.items()},
                      engine=SastDouble(), producer_verified=True, cleanup_verified=True)
        for stamp in (NOW + timedelta(hours=24), NOW - timedelta(seconds=1)):
            self.assertFalse(usable(result, **kwargs, now=stamp))
        self.assertFalse(usable(result, **kwargs, now=NOW + timedelta(hours=48)))

    def test_test_engine_cannot_issue_success_with_official_mock(self):
        value = packet(head=make_tree({'source.py': 'pass\n'})); intel = snapshots(value, official=True)
        result = self.run_scan(value, intel, profile_approved=True, sources_verified=True)
        self.assertEqual(result['checks']['sast']['error_code'], 'TEST_ENGINE')
        self.assertNotEqual(result['d05_verdict'], 'pass')

    def test_failed_tool_unsupported_and_invalid_packet_do_not_throw(self):
        for value in (packet(head=make_tree({'source.rs': 'inert'})), {'wrong': 'shape'}):
            result = self.run_scan(value, {})
            self.assertEqual(result['verdict'], 'unknown')
            self.assertEqual(result['status'], 'failed')

    def test_unreadable_base_preserves_candidate_malicious_finding(self):
        value = packet(base=make_tree({'yarn.lock': 'unsupported comparison'}), head=pypi())
        intel = snapshots(packet(head=pypi()), {'malicious_package': [advisory('malicious_package')]})
        result = self.run_scan(value, intel)
        check = result['checks']['malicious_package']
        self.assertEqual(check['verdict'], 'block')
        self.assertEqual(len(check['findings']), 1)
        self.assertEqual(check['coverage'], 'partial')
        self.assertEqual(result['verdict'], 'block')
        self.assertEqual(result['d05_coverage'], 'partial')

    def test_unsupported_language_does_not_hide_supported_sast_risk(self):
        value = packet(head=make_tree({'a.py': 'inert\n', 'b.rs': 'unsupported'}))
        result = self.run_scan(value, snapshots(value), SastDouble(['LJ-PY-SQL']))
        self.assertEqual(result['checks']['sast']['verdict'], 'block')
        self.assertEqual(result['checks']['sast']['coverage'], 'unsupported')
        self.assertEqual(result['verdict'], 'block')

    def test_malformed_lock_emits_failure_without_losing_sast(self):
        import json
        value = packet(head=make_tree({'a.py': 'inert\n', 'package.json': '{}',
                                      'package-lock.json': json.dumps({'packages': []})}))
        result = self.run_scan(value, {}, SastDouble(['LJ-PY-SQL']))
        self.assertEqual(result['checks']['sast']['verdict'], 'block')
        self.assertEqual(result['checks']['sca']['status'], 'failed')
