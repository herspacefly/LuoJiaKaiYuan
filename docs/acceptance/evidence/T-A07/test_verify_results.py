"""Mutate copies of archived real reports; never execute services or job code."""
from datetime import datetime
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import verify_results as reports


class SemanticTests(unittest.TestCase):
    def check_copy(self, path, mutate=None):
        with tempfile.TemporaryDirectory(prefix='a07-semantic-negative-') as folder:
            root = Path(folder)
            for part in ('baseline', 'final'):
                shutil.copytree(reports.EVIDENCE / part, root / part)
            shutil.copyfile(reports.EVIDENCE / 'isolation-fixed.txt', root / 'isolation-fixed.txt')
            # Reconstruct the original assessment instant for archival replay.
            # The real CLI has no clock override and uses the current time.
            now = datetime.fromisoformat(reports.read(root / 'final/postflight.json')['checked_at_utc'].replace('Z', '+00:00'))
            if mutate:
                p = root / path
                value = reports.read(p); mutate(value)
                p.write_text(json.dumps(value))
            return reports.verify(root, now=now)

    def test_archived_real_positive_is_technical_only(self):
        result = self.check_copy(None)
        self.assertEqual(result['result'], 'PASS')
        self.assertEqual(result['stage_decision'], 'INDEPENDENT_REVIEW_REQUIRED')

    def test_each_required_domain_rejects_bad_raw_body(self):
        mutations = [
            ('baseline/confirmed.json', lambda d: d['admitted_reports']['ci']['report'].update(coverage='partial')),
            ('final/d04.json', lambda d: d.update(cleanup_errors=['synthetic failure'])),
            ('final/d08.json', lambda d: d['cleanup_failure'].update(new_job_refused=False)),
            ('final/b08.json', lambda d: d.update(result='FAIL')),
            ('final/d05.json', lambda d: d['runs'].pop()),
            ('final/postflight.json', lambda d: d.update(network_differences=['synthetic drift'])),
        ]
        for path, mutate in mutations:
            with self.subTest(path=path), self.assertRaises((AssertionError, ValueError)):
                self.check_copy(path, mutate)


if __name__ == '__main__':
    unittest.main()
