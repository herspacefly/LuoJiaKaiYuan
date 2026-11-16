from copy import deepcopy
from datetime import timedelta
import unittest
from luojia_scanner.objects import Rejected
from luojia_scanner.supply.common import digest
from luojia_scanner.supply.dependencies import inventory
from luojia_scanner.supply.input import tree
from luojia_scanner.supply.intelligence import match, snapshot, severity, needs_rescan
from supply_helpers import NOW, VECTOR, pypi, packet, snapshots, advisory


class IntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.input = packet(head=pypi())
        self.values = snapshots(self.input, {'vulnerability': [advisory()]})
        self.value = self.values['vulnerability']

    def snap(self, value=None, **kwargs):
        value = value or self.value
        return snapshot(value, 'vulnerability', trusted_pin=digest(value), now=NOW, test_mode=True, **kwargs)

    def test_exact_package_version_source_and_pypi_equivalence(self):
        result = self.snap()
        self.assertTrue(result.test_double)
        same = pypi('DeMo==1.0\n')
        self.assertEqual(len(match(inventory(tree(same), same['declarations']), result)), 1)
        other = pypi('demo==1.0.1\n')
        with self.assertRaisesRegex(Rejected, 'INTELLIGENCE_COVERAGE_GAP'):
            match(inventory(tree(other), other['declarations']), result)

    def test_missing_future_stale_refetched_cannot_refresh(self):
        for fields in ({'source_checked_at': (NOW + timedelta(seconds=1)).isoformat()},
                       {'expires_at': NOW.isoformat()},
                       {'source_checked_at': (NOW - timedelta(hours=48)).isoformat()},
                       {'fetched_at': (NOW + timedelta(seconds=1)).isoformat()},
                       {'origin': 'https://attacker.invalid'}, {'source_modified_at': None}):
            value = deepcopy(self.value); value.update(fields)
            with self.subTest(fields=fields), self.assertRaises(Rejected): self.snap(value)

    def test_origin_type_and_out_of_band_hash(self):
        with self.assertRaisesRegex(Rejected, 'INTELLIGENCE_INTEGRITY'):
            snapshot(self.value, 'vulnerability', trusted_pin='0' * 64, now=NOW, test_mode=True)
        with self.assertRaises(Rejected):
            snapshot(self.value, 'malicious_package', trusted_pin=digest(self.value), now=NOW, test_mode=True)
        with self.assertRaisesRegex(Rejected, 'UNTRUSTED_INTELLIGENCE'):
            snapshot(self.value, 'vulnerability', trusted_pin=digest(self.value), now=NOW)
        value = deepcopy(self.value); value['data_class'] = 'OFFICIAL_EXACT_PROJECTION'
        with self.assertRaisesRegex(Rejected, 'UNTRUSTED_INTELLIGENCE'): self.snap(value)

    def test_boundary_48h_and_no_synthetic_pass_in_official_mode(self):
        value = deepcopy(self.value)
        value['source_modified_at'] = (NOW - timedelta(hours=49)).isoformat()
        value['source_checked_at'] = (NOW - timedelta(hours=48)).isoformat()
        value['expires_at'] = NOW.isoformat()
        with self.assertRaisesRegex(Rejected, 'STALE_INTELLIGENCE'): self.snap(value)
        with self.assertRaisesRegex(Rejected, 'TEST_INTELLIGENCE'):
            snapshot(self.value, 'vulnerability', trusted_pin=digest(self.value), source_verified=True, now=NOW)

    def test_cvss_v3_and_v4_compute_not_cast_vector_or_semgrep_tag(self):
        vectors = [('CVSS_V3', VECTOR, 'critical'),
                   ('CVSS_V4', 'CVSS:4.0/AV:N/AC:L/AT:N/PR:N/UI:N/VC:H/VI:H/VA:H/SC:H/SI:H/SA:H', 'critical'),
                   ('CVSS_V3', 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N', 'none')]
        for kind, vector, expected in vectors:
            result = severity([{'type': kind, 'vector': vector, 'source': 'https://example.invalid/test'}])
            self.assertEqual(result['level'], expected)
        for rows in ([], [{'type': 'CVSS_V3', 'vector': '9.8', 'source': 'https://example.invalid'}],
                     [{'type': 'ERROR', 'vector': VECTOR, 'source': 'https://example.invalid'}]):
            with self.assertRaises(Rejected): severity(rows)

    def test_conflicting_severity_and_unknown(self):
        values = [{'type': 'CVSS_V3', 'vector': VECTOR, 'source': 'https://example.invalid/a'},
                  {'type': 'CVSS_V3', 'vector': 'CVSS:3.1/AV:N/AC:H/PR:H/UI:R/S:U/C:L/I:N/A:N', 'source': 'https://example.invalid/b'}]
        with self.assertRaisesRegex(Rejected, 'CONFLICTING_SEVERITY'): severity(values)
        value = deepcopy(self.value); value['records'][0]['severity'] = []
        with self.assertRaisesRegex(Rejected, 'UNKNOWN_SEVERITY'): self.snap(value)

    def test_withdrawn_records_do_not_match(self):
        value = deepcopy(self.value); value['records'][0]['withdrawn'] = True
        result = self.snap(value)
        self.assertEqual(match(inventory(tree(self.input['head']), self.input['head']['declarations']), result), [])

    def test_malicious_independent_research_review_and_existing_block(self):
        for classification, expected in [('malicious', 'block'), ('research', 'review'), ('unclassified', 'review')]:
            data = snapshots(self.input, {'malicious_package': [advisory('malicious_package', classification=classification)]})['malicious_package']
            result = snapshot(data, 'malicious_package', trusted_pin=digest(data), now=NOW, test_mode=True)
            matches = match(inventory(tree(self.input['head']), self.input['head']['declarations']), result)
            self.assertEqual(matches[0]['disposition'], expected)
            self.assertIsNone(matches[0]['severity_evidence'])

    def test_invented_coverage_duplicates_and_range_projection_rejected(self):
        for mutate in (lambda x: x.update(coverage=[]), lambda x: x['coverage'].append(x['coverage'][0]),
                       lambda x: x['records'][0].update(versions=['>=1.0']),
                       lambda x: x['records'][0].update(source='https://private.invalid')):
            value = deepcopy(self.value); mutate(value)
            with self.assertRaises(Rejected): self.snap(value)

    def test_rescan_on_every_binding_and_intelligence_change(self):
        expected = {'binding_digest': '1', 'input_digest': '2', 'profile_digest': '3', 'snapshots': {'v': '4', 'm': '5'}}
        self.assertFalse(needs_rescan(expected, deepcopy(expected)))
        for key in expected:
            old = deepcopy(expected); old[key] = None
            self.assertTrue(needs_rescan(old, expected))
        self.assertTrue(needs_rescan(None, expected))
