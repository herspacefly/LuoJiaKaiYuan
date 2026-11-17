"""Synthetic local receipt failures; no service, container or remote task."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from session_receipt import SessionReceipt, SessionReceiptError, bind_receipt
from test_cancel_guard import harness


def passing(error=None):
    return {'version': 'tb05-session-cleanup-v1', 'result': 'PASS', 'errors': [], 'original_error_class': error}


class SessionReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='d04-synthetic-receipt-')
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'session-cleanup.json'

    def write(self, summary):
        temporary = self.path.with_suffix('.new')
        temporary.write_text(json.dumps(summary))
        temporary.chmod(0o600)
        os.replace(temporary, self.path)

    def test_fresh_receipt_binds_task_and_preserves_original_exception_class(self):
        self.write(passing())
        with SessionReceipt(self.path) as guard:
            self.write(passing('Refused'))
            receipt = guard.collect()
        report = {'session_cleanup': passing('Refused'), 'execution': {'status': 'timed_out'}}
        self.assertIs(bind_receipt(report, receipt), report)
        self.assertNotEqual(receipt['identity'], receipt['previous_identity'])
        self.assertEqual(report['execution']['status'], 'timed_out')
        self.assertEqual(report['session_cleanup']['original_error_class'], 'Refused')

    def test_initial_missing_receipt_requires_a_new_file(self):
        with SessionReceipt(self.path) as guard:
            with self.assertRaises(SessionReceiptError):
                guard.collect()
            self.write(passing())
            self.assertIsNone(guard.collect()['previous_identity'])

    def test_previous_pass_or_inplace_rewrite_is_never_fresh(self):
        for rewrite in (False, True):
            with self.subTest(rewrite=rewrite):
                self.write(passing())
                with SessionReceipt(self.path) as guard:
                    if rewrite:
                        self.path.write_text(json.dumps(passing('Refused')))
                    with self.assertRaisesRegex(SessionReceiptError, 'not replaced'):
                        guard.collect()

    def test_failed_or_incomplete_summary_is_rejected_even_when_new(self):
        for change in ({'result': 'FAIL'}, {'errors': [{'step': 'shutdown_proxy', 'error_class': 'OSError'}]},
                       {'version': 'old'}, {'errors': None}):
            with self.subTest(change=change), SessionReceipt(self.path) as guard:
                self.write({**passing(), **change})
                with self.assertRaises(SessionReceiptError):
                    guard.collect()

    def test_new_independent_receipt_must_match_task_summary(self):
        with SessionReceipt(self.path) as guard:
            self.write(passing('Refused'))
            receipt = guard.collect()
        with self.assertRaisesRegex(SessionReceiptError, 'disagree'):
            bind_receipt({'session_cleanup': passing()}, receipt)
        with self.assertRaises(SessionReceiptError):
            bind_receipt({'session_cleanup': {**passing(), 'result': 'FAIL'}}, receipt)

    def test_link_public_file_and_duplicate_keys_refused(self):
        self.write(passing())
        self.path.chmod(0o644)
        with self.assertRaises(SessionReceiptError):
            with SessionReceipt(self.path):
                pass
        self.path.chmod(0o600)
        with SessionReceipt(self.path) as guard:
            self.write(passing())
            self.path.write_text('{"result":"FAIL","result":"PASS"}')
            with self.assertRaises(SessionReceiptError):
                guard.collect()
        self.path.unlink()
        self.path.symlink_to(Path(self.temp.name) / 'absent')
        with self.assertRaises(OSError):
            with SessionReceipt(self.path):
                pass

    def run_one(self, operation):
        with mock.patch.object(harness, 'wait_queued'), mock.patch.object(harness.b05, 'run_candidate', side_effect=operation):
            return harness.run_one(None, {}, 'push', {}, {}, self.path.parent, None)

    def test_expected_runner_exit_preserved_only_after_fresh_successful_cleanup(self):
        def operation(*args, **kwargs):
            self.write(passing('Refused'))
            raise harness.demo.Refused('synthetic expected Runner exit')
        with self.assertRaises(harness.demo.Refused):
            self.run_one(operation)
        report = {'session_cleanup': passing('Refused')}
        bind_receipt(report, harness.ACTIVE['session_cleanup_receipt'])

    def test_write_failure_after_old_pass_cannot_be_caught_as_expected_runner_exit(self):
        self.write(passing())
        harness.ACTIVE['session_cleanup_receipt'] = {'fresh_for_invocation': True}
        def operation(*args, **kwargs):
            raise harness.demo.Refused('synthetic expected Runner exit and receipt write failure')
        with self.assertRaises(SessionReceiptError):
            self.run_one(operation)
        self.assertNotIn('session_cleanup_receipt', harness.ACTIVE)

    def test_failed_cleanup_with_expected_runner_exit_remains_a_distinct_failure(self):
        def operation(*args, **kwargs):
            self.write({**passing('Refused'), 'result': 'FAIL', 'errors': [{'step': 'close_proxy'}]})
            raise harness.demo.Refused('synthetic expected Runner exit')
        with self.assertRaises(SessionReceiptError):
            self.run_one(operation)


if __name__ == '__main__':
    unittest.main()
