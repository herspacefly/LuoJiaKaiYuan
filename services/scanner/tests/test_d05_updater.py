"""Official transport doubles; no public network or package installation."""
import base64
import json
import unittest
from copy import deepcopy
from luojia_scanner.objects import Rejected, oid_for
from luojia_scanner.supply.updater import GITHUB, OSV, OpenSSF, OfficialHTTP, update
from luojia_scanner.supply.dependencies import Dependency, NPM
from luojia_scanner.supply.common import digest
from supply_helpers import NOW, VECTOR


class OfficialDouble:
    def __init__(self):
        self.calls = []
        self.mutate = lambda url, body, receipt: None
        self.raw = {'id': 'MAL-TEST-1', 'modified': NOW.isoformat(),
                    'affected': [{'package': {'ecosystem': 'npm', 'name': 'demo'}, 'versions': ['1.0.0']}]}

    def __call__(self, url, payload=None):
        self.calls.append((url, payload))
        receipt = {'url': url, 'status': 200}
        raw = json.dumps(self.raw).encode(); oid = oid_for('blob', raw)
        if url == GITHUB + 'commits/main':
            body = {'sha': '1' * 40}
        elif url == OSV:
            body = {'vulns': [{'id': 'GHSA-TEST', 'modified': NOW.isoformat(),
                     'affected': deepcopy(self.raw['affected']),
                     'severity': [{'type': 'CVSS_V3', 'score': VECTOR}]}]}
        elif '/contents/osv/malicious/npm/demo?' in url:
            body = [{'name': 'MAL-TEST-1.json', 'path': 'osv/malicious/npm/demo/MAL-TEST-1.json',
                     'type': 'file', 'sha': oid}]
        elif '/contents/' in url:
            body = None; receipt['status'] = 404
        elif '/git/blobs/' in url:
            body = {'encoding': 'base64', 'content': base64.b64encode(raw).decode()}
        else: raise AssertionError('unapproved request')
        self.mutate(url, body, receipt)
        return body, receipt


class UpdaterTests(unittest.TestCase):
    dep = Dependency('npm', 'demo', '1.0.0', NPM)

    def test_independent_sources_and_review_default_and_explicit_policy(self):
        transport = OfficialDouble()
        result = update([self.dep.as_dict()], transport, checked_at=NOW)
        self.assertEqual(result['snapshots']['malicious_package']['records'][0]['classification'], 'unclassified')
        self.assertEqual(result['snapshots']['vulnerability']['records'][0]['id'], 'GHSA-TEST')
        self.assertTrue(all('ref=' + '1' * 40 in u for u, _ in transport.calls if '/contents/' in u))
        result = update([self.dep.as_dict()], transport, checked_at=NOW, classifications={'MAL-TEST-1': 'malicious'})
        self.assertEqual(result['snapshots']['malicious_package']['records'][0]['classification'], 'malicious')
        self.assertEqual(result['pins']['malicious_package'], digest(result['snapshots']['malicious_package']))

    def test_directory_cap_wrong_path_and_blob_integrity_fail_closed(self):
        mutations = [lambda u,b,r: b.extend(deepcopy(b) * 999) if type(b) is list else None,
                     lambda u,b,r: b[0].update(path='other/package.json') if type(b) is list else None,
                     lambda u,b,r: b.update(content=base64.b64encode(b'{}').decode()) if '/git/blobs/' in u else None]
        for mutate in mutations:
            transport = OfficialDouble(); transport.mutate = mutate
            with self.subTest(mutate=mutate), self.assertRaises(Rejected):
                update([self.dep.as_dict()], transport, checked_at=NOW)

    def test_missing_package_needs_explicit_404_receipt(self):
        transport = OfficialDouble()
        transport.mutate = lambda u,b,r: r.update(status=403) if b is None else None
        with self.assertRaisesRegex(Rejected, 'INCOMPLETE_UPSTREAM_DIRECTORY'):
            update([self.dep.as_dict()], transport, checked_at=NOW)

    def test_origin_private_identity_and_redirects_not_accepted(self):
        http = OfficialHTTP()
        for url in ('https://attacker.invalid', OSV + '/redirect', GITHUB + 'contents/arbitrary?ref=main'):
            with self.assertRaisesRegex(Rejected, 'UNAPPROVED_ORIGIN'): http(url)
        transport = OfficialDouble()
        with self.assertRaises(Rejected):
            update([dict(self.dep.as_dict(), source='https://private.invalid')], transport)
        self.assertEqual(transport.calls, [])
