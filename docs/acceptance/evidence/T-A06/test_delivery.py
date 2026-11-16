"""Saved audit timestamps may differ from a fresh, strict raw-report audit."""
import copy
from datetime import datetime, timedelta, timezone
import unittest

import check_delivery


class SavedAuditTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 15, 15, 0, tzinfo=timezone.utc)
        self.actual = {
            'version': 'ta06-ci-audit-v1',
            'result': 'PASS',
            'current_ci_execution': 'PASS',
            'checked_at_utc': self.now.isoformat().replace('+00:00', 'Z'),
            'suite_finished_at_utc': '2026-11-15T14:30:59Z',
            'cases': [{'case': 'success', 'head_sha': 'a' * 40}],
            'suite_report_sha256': 'b' * 64,
            'after_report_sha256': 'c' * 64,
            'scanners': {'secret': 'NOT_RUN'},
        }
        self.saved = copy.deepcopy(self.actual)
        self.saved['checked_at_utc'] = '2026-11-15T14:40:00Z'
        self.after = {'recorded_at_utc': '2026-11-15T14:31:00Z'}
        self.collected_at_utc = '2026-11-15T14:35:00Z'

    def validate(self, saved=None, actual=None, after=None, now=None):
        check_delivery.validate_ci_audit(
            actual if actual is not None else self.actual,
            saved if saved is not None else self.saved,
            after if after is not None else self.after,
            self.collected_at_utc,
            now=now if now is not None else self.now)

    def test_fresh_reaudit_accepts_unchanged_evidence_with_different_check_time(self):
        self.validate()

    def test_audit_at_exact_execution_end_is_valid(self):
        self.collected_at_utc = self.after['recorded_at_utc']
        self.saved['checked_at_utc'] = self.after['recorded_at_utc']
        self.validate()

    def test_audit_at_exact_collection_time_is_valid(self):
        self.saved['checked_at_utc'] = self.collected_at_utc
        self.validate()

    def test_every_semantic_field_remains_bound(self):
        for key, value in (
            ('cases', [{'case': 'success', 'head_sha': 'd' * 40}]),
            ('suite_report_sha256', 'd' * 64),
            ('after_report_sha256', 'd' * 64),
            ('scanners', {'secret': 'PASS'}),
            ('unexpected', True),
        ):
            with self.subTest(key=key):
                changed = copy.deepcopy(self.saved)
                changed[key] = value
                with self.assertRaises(AssertionError):
                    self.validate(saved=changed)

    def test_missing_semantic_field_is_rejected(self):
        del self.saved['cases']
        with self.assertRaises(AssertionError):
            self.validate()

    def test_nonpass_or_not_run_is_rejected_even_when_both_match(self):
        for key, value in (('result', 'FAIL'), ('current_ci_execution', 'NOT_RUN')):
            with self.subTest(key=key):
                actual, saved = copy.deepcopy(self.actual), copy.deepcopy(self.saved)
                actual[key] = saved[key] = value
                with self.assertRaises(AssertionError):
                    self.validate(actual=actual, saved=saved)

    def test_missing_invalid_naive_or_non_utc_check_time_is_rejected(self):
        for value in (None, '', 'invalid', 0, '2026-11-15T14:40:00',
                      '2026-11-15T22:40:00+08:00'):
            with self.subTest(value=value):
                self.saved['checked_at_utc'] = value
                with self.assertRaises(AssertionError):
                    self.validate()
        del self.saved['checked_at_utc']
        with self.assertRaises(AssertionError):
            self.validate()

    def test_future_check_time_is_rejected(self):
        self.saved['checked_at_utc'] = (self.now + timedelta(microseconds=1)).isoformat()
        with self.assertRaises(AssertionError):
            self.validate()

    def test_more_than_24_hours_old_is_rejected(self):
        # Move both execution timestamps back too, isolating the freshness check.
        self.saved['checked_at_utc'] = '2026-11-14T14:59:59Z'
        self.actual['suite_finished_at_utc'] = self.saved['suite_finished_at_utc'] = '2026-11-14T14:30:59Z'
        self.after['recorded_at_utc'] = '2026-11-14T14:31:00Z'
        self.collected_at_utc = '2026-11-14T14:35:00Z'
        with self.assertRaises(AssertionError):
            self.validate()

    def test_check_time_before_after_collection_is_rejected(self):
        self.saved['checked_at_utc'] = '2026-11-15T14:30:59.999999Z'
        with self.assertRaises(AssertionError):
            self.validate()

    def test_check_time_before_suite_completion_is_rejected(self):
        self.actual['suite_finished_at_utc'] = self.saved['suite_finished_at_utc'] = '2026-11-15T14:45:00Z'
        with self.assertRaises(AssertionError):
            self.validate()

    def test_check_time_before_recovered_collection_is_rejected(self):
        self.saved['checked_at_utc'] = '2026-11-15T14:34:59.999999Z'
        with self.assertRaises(AssertionError):
            self.validate()


if __name__ == '__main__':
    unittest.main()
