"""Guard evidence completeness before a staging atomic-control claim."""
from copy import deepcopy
import unittest

from staging_control import write_cases
from verify_platform_control import summarize, REQUIRED


class PlatformEvidenceTests(unittest.TestCase):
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
