"""Guard evidence completeness before a staging atomic-control claim."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from staging_control import write_cases
from verify_platform_control import summarize, REQUIRED


class PlatformEvidenceTests(unittest.TestCase):
    def cases(self):
        evidence = Path(__file__).resolve().parents[4] / 'docs/acceptance/evidence/T-C08'
        return [json.loads((evidence / name).read_bytes()) for name in
                ('platform-control-confirmed.json', 'platform-control-unknown.json')]

    def test_retained_actual_staging_evidence_has_an_explicit_limited_scope(self):
        result = summarize(*self.cases())
        self.assertTrue(result['platform_atomic_control_verified'])
        self.assertEqual(result['scope'], 'fixed-candidate-staging-only')
        self.assertFalse(result['production_platform_modified'])
        self.assertFalse(result['production_atomic_control_verified'])

    def test_missing_operation_cleanup_unknown_or_foreign_candidate_cannot_claim_verified(self):
        for corruption in ('operation', 'cleanup', 'candidate', 'unknown-case'):
            cases = self.cases()
            if corruption == 'operation':
                cases[0]['platform_checks'] = [row for row in cases[0]['platform_checks']
                                               if (row['operation'], row['actor']) != ('push', 'writer')]
            elif corruption == 'cleanup':
                cases[0]['platform_checks'][0]['cleanup'] = 'unknown'
            elif corruption == 'candidate':
                cases[0]['platform_checks'][0]['candidate']['head_sha'] = 'f' * 40
            else:
                cases[1]['platform_checks'] = [row for row in cases[1]['platform_checks'] if row['family'] != 'F09']
            with self.subTest(corruption=corruption), self.assertRaises(ValueError):
                summarize(*cases)

    def test_no_empty_or_cleanup_unknown_platform_claim(self):
        for value in ({}, {'result': 'PASS'}, {'result': 'PASS', 'platform_checks': []}):
            with self.assertRaises(ValueError):
                summarize(value, value)

    def test_marker_credentials_and_all_mutating_families_are_in_the_ingress_matrix(self):
        cases = write_cases('/api/v1/repos/b05-owner/reviewed-fixed', 'a' * 40, 'b' * 40)
        self.assertEqual(len(cases), len({row[1] for row in cases}))
        self.assertEqual({row[0] for row in cases}, {'W03', 'W04', 'W05', 'W06', 'W07', 'W08', 'W09', 'W10', 'W11'})
        labels = {row[1] for row in cases}
        self.assertTrue({'merge-manually-merged', 'merge-merge', 'merge-rebase', 'merge-squash',
                         'auto-merge', 'branch-delete', 'tag-delete', 'mirror-sync', 'transfer',
                         'contents-delete', 'encoded-alias', 'get-write-alias'} <= labels)
        self.assertEqual(len(REQUIRED), 22)
