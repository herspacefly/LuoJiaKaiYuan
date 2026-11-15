"""Queue gate regressions with synthetic native API replies; no services."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import actions_suite as suite


HEAD = '1' * 40


class QueueGateTests(unittest.TestCase):
    def fixture(self, rows):
        snapshots = iter(rows)
        api = SimpleNamespace(call=lambda *args: {'workflow_runs': next(snapshots)})
        return SimpleNamespace(api=api, base='/repos/fixed/reviewed')

    def wait(self, callback, timeout=60):
        self.assertEqual(timeout, 60)
        for _ in range(4):
            value = callback()
            if value:
                return value
        raise suite.demo.Refused('bounded wait expired')

    def run_gate(self, rows, candidate=None):
        candidate = candidate if candidate is not None else {'head': HEAD}
        with patch.object(suite, 'wait_for', self.wait):
            return suite.wait_candidate_queued(self.fixture(rows), candidate, 'pull_request')

    def row(self, **changes):
        return {'id': 8, 'head_sha': HEAD, 'event': 'pull_request', 'status': 'queued', 'conclusion': None, **changes}

    def test_precise_candidate_can_become_visible_after_old_history(self):
        candidate = {'head': HEAD}
        rows = [[self.row(head_sha='2' * 40, status='completed', conclusion='success')], [], [self.row()]]
        self.assertEqual(self.run_gate(rows, candidate), [self.row()])
        self.assertEqual(candidate['queue_observation']['polls'], 3)

    def test_duplicate_candidates_are_not_selected_arbitrarily(self):
        with self.assertRaises(suite.QueueRefused) as raised:
            self.run_gate([[self.row(), self.row(id=9)]])
        self.assertEqual(raised.exception.queue_observation['matching_count'], 2)
        self.assertEqual([r['id'] for r in raised.exception.queue_observation['matching_runs']], [8, 9])

    def test_timeout_preserves_empty_precise_candidate_observation(self):
        with self.assertRaises(suite.QueueRefused) as raised:
            self.run_gate([[], [], [], []])
        self.assertEqual(raised.exception.queue_observation['polls'], 4)
        self.assertEqual(raised.exception.queue_observation['matching_count'], 0)

    def test_completed_and_running_candidates_never_start_a_runner(self):
        for status, conclusion in [('completed', 'success'), ('in_progress', None)]:
            with self.subTest(status=status):
                with self.assertRaises(suite.QueueRefused):
                    self.run_gate([[self.row(status=status, conclusion=conclusion)]])

    def test_failure_diagnostics_never_copy_arbitrary_native_fields(self):
        sentinel = 'synthetic-private-native-token'
        with self.assertRaises(suite.QueueRefused) as raised:
            self.run_gate([[self.row(status=sentinel, conclusion=sentinel, token=sentinel, description=sentinel)]])
        self.assertNotIn(sentinel, repr(raised.exception.queue_observation))
        self.assertEqual(raised.exception.queue_observation['matching_runs'][0]['status'], 'unrecognized')


if __name__ == '__main__':
    unittest.main()
