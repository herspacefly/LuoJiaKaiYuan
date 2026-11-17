from copy import deepcopy
import unittest
from luojia_scanner.objects import Rejected
from luojia_scanner.supply.collector import affected, collect_query, project
from luojia_scanner.supply.dependencies import Dependency, PYPI, NPM
from supply_helpers import NOW, VECTOR


class CollectorTests(unittest.TestCase):
    def test_package_severity_and_source_and_ambiguous_defaults(self):
        dep = Dependency('PyPI', 'demo', '1.0.0', PYPI)
        raw = self.raw(versions=['1.0.0'])
        del raw['severity']
        raw['affected'][0]['severity'] = [{'type': 'CVSS_V3', 'score': VECTOR,
                                         'source': 'https://example.invalid/package-rating'}]
        result = project('vulnerability', [dep], {dep.key: [raw]}, revision='test', checked_at=NOW)
        from luojia_scanner.supply.intelligence import severity
        self.assertEqual(severity(result['records'][0]['severity'])['level'], 'critical')
        self.assertEqual(result['records'][0]['severity'][0]['source'], 'https://example.invalid/package-rating')
        raw['severity'] = [{'type': 'CVSS_V3', 'score': 'CVSS:3.1/AV:N/AC:H/PR:H/UI:R/S:U/C:L/I:N/A:N'}]
        with self.assertRaisesRegex(Rejected, 'CONFLICTING_SEVERITY'):
            project('vulnerability', [dep], {dep.key: [raw]}, revision='test', checked_at=NOW)

    def test_multiple_osv_limits_union_does_not_drop_affected_version(self):
        raw = self.raw('npm', ranges=[{'type': 'SEMVER', 'events': [
            {'introduced': '0'}, {'limit': '1.0.0'}, {'limit': '3.0.0'}]}])
        self.assertTrue(affected(raw, Dependency('npm', 'demo', '2.0.0', NPM)))
        self.assertFalse(affected(raw, Dependency('npm', 'demo', '3.0.0', NPM)))

    def raw(self, ecosystem='PyPI', versions=None, ranges=None):
        return {'id': 'LJ-TEST-OSV', 'modified': NOW.isoformat(),
                'severity': [{'type': 'CVSS_V3', 'score': VECTOR}],
                'affected': [{'package': {'ecosystem': ecosystem, 'name': 'demo'},
                              'versions': versions or [], 'ranges': ranges or []}]}

    def test_exact_versions_not_fuzzy_or_other_ecosystem(self):
        dep = Dependency('PyPI', 'demo', '1.0.0', PYPI)
        self.assertTrue(affected(self.raw(versions=['1.0']), dep))
        self.assertFalse(affected(self.raw(versions=['1.0.1']), dep))
        self.assertFalse(affected(self.raw('npm', versions=['1.0.0']), dep))

    def test_range_boundaries_fixed_last_affected_limit_and_open(self):
        for ecosystem, source, range_type in [('PyPI', PYPI, 'ECOSYSTEM'), ('npm', NPM, 'SEMVER')]:
            for end, expected in [('fixed', False), ('last_affected', True), ('limit', False)]:
                raw = self.raw(ecosystem, ranges=[{'type': range_type, 'events': [{'introduced': '0'}, {end: '1.0.0'}]}])
                self.assertEqual(affected(raw, Dependency(ecosystem, 'demo', '1.0.0', source)), expected)
                self.assertTrue(affected(raw, Dependency(ecosystem, 'demo', '0.9.0', source)))
            raw = self.raw(ecosystem, ranges=[{'type': range_type, 'events': [{'introduced': '1.0.0'}]}])
            self.assertTrue(affected(raw, Dependency(ecosystem, 'demo', '2.0.0', source)))

    def test_bad_git_unordered_events_rejected(self):
        for intervals in ([{'type': 'GIT', 'events': [{'introduced': '0'}]}],
                          [{'type': 'ECOSYSTEM', 'events': [{'fixed': '1.0.0'}]}],
                          [{'type': 'ECOSYSTEM', 'events': [{'introduced': '2.0.0'}, {'fixed': '1.0.0'}]}]):
            with self.assertRaises(Rejected): affected(self.raw(ranges=intervals), Dependency('PyPI', 'demo', '1.0.0', PYPI))

    def test_pagination_complete_no_first_page_clean(self):
        dep = Dependency('PyPI', 'demo', '1.0.0', PYPI); requests = []
        def transport(request):
            requests.append(request)
            return ({'next_page_token': 'second'} if len(requests) == 1 else {'vulns': [self.raw(versions=['1.0.0'])]}), {'test_double': True}
        rows, receipts = collect_query(dep, transport)
        self.assertEqual(len(rows), 1); self.assertEqual(len(receipts), 2)
        self.assertEqual(requests[1]['page_token'], 'second')
        with self.assertRaisesRegex(Rejected, 'INCOMPLETE_OSV_PAGES'):
            collect_query(dep, lambda _: ({'next_page_token': 'loop'}, {}))

    def test_projection_not_malware_substitute_and_no_missing_package(self):
        dep = Dependency('PyPI', 'demo', '1.0.0', PYPI)
        with self.assertRaises(Rejected): project('vulnerability', [dep], {}, revision='test', checked_at=NOW)
        raw = self.raw(versions=['1.0.0']); raw['id'] = 'MAL-TEST'
        with self.assertRaises(Rejected): project('vulnerability', [dep], {dep.key: [raw]}, revision='test', checked_at=NOW)
        result = project('malicious_package', [dep], {dep.key: [raw]}, revision='test', checked_at=NOW)
        self.assertEqual(result['records'][0]['classification'], 'unclassified')
        self.assertEqual(result['records'][0]['severity'], [])

    def test_freshness_not_changed_by_copy_and_preserve_withdrawn(self):
        dep = Dependency('PyPI', 'demo', '1.0.0', PYPI)
        raw = self.raw(versions=['1.0.0']); raw['withdrawn'] = NOW.isoformat()
        result = project('vulnerability', [dep], {dep.key: [raw]}, revision='test', checked_at=NOW)
        self.assertTrue(result['records'][0]['withdrawn'])
        self.assertEqual(result['records'][0]['raw_digest'], __import__('luojia_scanner.supply.common', fromlist=['digest']).digest(raw))
