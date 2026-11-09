"""Supply material parsing/integrity tests; no registry queries or code execution."""
import hashlib
import json
import unittest
from unittest import mock
from pathlib import Path
import tempfile

import collect_supply_chain as supply


class SupplyMaterialTest(unittest.TestCase):
    def test_failed_collection_replaces_old_pass_evidence_and_redacts_exception(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'report.json'
            path.write_text('{"collection_result":"PASS"}')
            with mock.patch('sys.argv', ['collect', '--report', str(path)]), \
                    mock.patch.object(supply, 'collect', side_effect=ValueError('SYNTHETIC_SECRET_MUST_NOT_ESCAPE')), \
                    mock.patch('builtins.print'):
                self.assertEqual(supply.main(), 1)
            report = json.loads(path.read_text())
            self.assertEqual(report['collection_result'], 'FAIL')
            self.assertEqual(report['acceptance_result'], 'BLOCKED')
            self.assertNotIn('SYNTHETIC_SECRET', path.read_text())

    def test_attestations_are_looked_up_at_index_not_runtime_manifest(self):
        image = {'repository': 'docker.io/library/caddy', 'index_digest': 'sha256:' + 'a' * 64,
                 'platform_digest': 'sha256:' + 'b' * 64}
        self.assertTrue(supply.index_reference(image).endswith('a' * 64))
        image['index_digest'] = 'latest'
        with self.assertRaises(supply.manage.Refused):
            supply.index_reference(image)

    def test_package_inventory_keeps_versions_and_license_uncertainty(self):
        apk = 'P:git\nV:2.52.0-r0\nL:GPL-2.0-only\no:git\n\nP:helper\nV:1-r0\n'
        rows = supply.apk_packages(apk)
        self.assertEqual(rows[0]['license_declared'], 'GPL-2.0-only')
        self.assertEqual(rows[1]['license_declared'], 'NOASSERTION')
        deb = 'Package: libc6\nStatus: install ok installed\nVersion: 1.0\nDescription: test\n continuation: not a field\n\nPackage: removed\nStatus: deinstall ok config-files\nVersion: 2\n'
        self.assertEqual([p['name'] for p in supply.deb_packages(deb)], ['libc6'])

    def test_binary_module_download_must_match_recorded_h1_not_just_sumdb(self):
        dep = {'Path': 'example.org/module', 'Version': 'v1.2.3', 'Sum': 'h1:unit-only'}
        self.assertEqual(supply.module_identity(dep), ('example.org/module', 'v1.2.3'))
        supply.require_module_sum(dep, {'Sum': 'h1:unit-only'})
        for downloaded in ({'Sum': 'h1:other'}, {}, {'Error': 'download failed'}):
            with self.subTest(downloaded=downloaded), self.assertRaises(supply.manage.Refused):
                supply.require_module_sum(dep, downloaded)

    def test_local_paths_and_arbitrary_module_urls_are_refused(self):
        for path, version in (('../local', 'v1.0.0'), ('https://evil.invalid/code', 'v1.0.0'),
                              ('/host/source', 'v1.0.0'), ('example.org/code', '$(touch /tmp/unit-only)')):
            with self.subTest(path=path), self.assertRaises(supply.manage.Refused):
                supply.module_identity({'Path': path, 'Version': version})

    def test_attestation_digest_and_subject_must_both_match(self):
        digest = 'sha256:' + 'a' * 64
        statement = {'predicateType': 'https://spdx.dev/Document',
                     'subject': [{'digest': {'sha256': 'a' * 64}}], 'predicate': {'spdxVersion': 'SPDX-2.3'}}
        raw = json.dumps(statement).encode()
        payload = supply.verify_bytes(raw, 'sha256:' + hashlib.sha256(raw).hexdigest())
        self.assertEqual(supply.verify_subject(payload, digest)['spdxVersion'], 'SPDX-2.3')
        with self.assertRaises(supply.manage.Refused):
            supply.verify_bytes(raw + b' ', 'sha256:' + hashlib.sha256(raw).hexdigest())
        with self.assertRaises(supply.manage.Refused):
            supply.verify_subject(payload, 'sha256:' + 'b' * 64)
        payload['predicateType'] = 'https://slsa.dev/provenance/v0.2'
        with self.assertRaises(supply.manage.Refused):
            supply.verify_subject(payload, digest)

    def test_embedded_notice_sections_keep_exact_deployed_text(self):
        text = '-' * 80 + '\nexample.org/module\n' + '-' * 80 + '\nMIT License\n'
        self.assertEqual(supply.embedded_notices(text), {'example.org/module': 'MIT License\n'})


if __name__ == '__main__':
    unittest.main()
