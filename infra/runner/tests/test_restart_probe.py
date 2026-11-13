"""Systemctl/process doubles only; no service or host is stopped by these tests."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


RUNNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUNNER))
try:
    SPEC = importlib.util.spec_from_file_location("b04_restart_probe", RUNNER / "restart_probe.py")
    restart_probe = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(restart_probe)
finally:
    sys.path.pop(0)


class Clock:
    def __init__(self):
        self.now = 0
    def __call__(self):
        return self.now
    def sleep(self, delay):
        self.now += delay


class AutomaticRecoveryTests(unittest.TestCase):
    def test_activating_then_active_waits_for_the_automatic_unit(self):
        clock = Clock()
        run = mock.Mock(side_effect=[
            'ActiveState=activating\nSubState=start\nResult=success\n',
            'Result=success\nActiveState=active\nSubState=exited\n',
        ])
        result = restart_probe.wait_for_automatic_recovery(run=run, clock=clock, sleeper=clock.sleep)
        self.assertEqual(result['ActiveState'], 'active')
        self.assertEqual(result['SubState'], 'exited')
        self.assertEqual(result['Result'], 'success')
        self.assertGreater(clock.now, 0)
        self.assertEqual(run.call_count, 2)
        for call in run.call_args_list:
            self.assertEqual(call.args[0][:3], ['systemctl', 'show', 'luojia-b04-recover.service'])
            self.assertNotIn('start', call.args[0])
            self.assertNotIn('is-active', call.args[0])
            self.assertLessEqual(call.kwargs['timeout'], 2)

    def test_failed_unit_is_a_failed_automatic_recovery(self):
        clock = Clock()
        run = mock.Mock(return_value='ActiveState=failed\nSubState=failed\nResult=exit-code\n')
        with self.assertRaises(restart_probe.AutomaticRecoveryFailed):
            restart_probe.wait_for_automatic_recovery(run=run, clock=clock, sleeper=clock.sleep)
        self.assertEqual(run.call_count, 1)
        self.assertEqual(clock.now, 0)

    def test_still_activating_times_out_within_twenty_seconds(self):
        clock = Clock()
        run = mock.Mock(return_value='ActiveState=activating\nSubState=start\nResult=success\n')
        with self.assertRaises(restart_probe.AutomaticRecoveryTimedOut):
            restart_probe.wait_for_automatic_recovery(run=run, clock=clock, sleeper=clock.sleep)
        self.assertEqual(clock.now, 20)
        self.assertGreater(run.call_count, 1)
        self.assertTrue(all(call.args[0][1] == 'show' for call in run.call_args_list))

    def test_active_unit_with_failure_result_is_not_a_pass(self):
        clock = Clock()
        run = mock.Mock(return_value='ActiveState=active\nSubState=exited\nResult=exit-code\n')
        with self.assertRaises(restart_probe.AutomaticRecoveryFailed):
            restart_probe.wait_for_automatic_recovery(run=run, clock=clock, sleeper=clock.sleep)

    def exercise_double(self, waiter):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        state = Path(temporary.name)
        (state / 'journal.json').write_text(json.dumps({'phase': 'running'}))
        controller = mock.Mock()
        controller._inventory.return_value = ['owned-container']
        child = mock.Mock()
        child.poll.return_value = -9
        contexts = [
            mock.patch.object(restart_probe.demo, 'STATE', state),
            mock.patch.object(restart_probe.demo, 'current_admission', return_value=({'admitted': True}, {'source_commit': 'a' * 40})),
            mock.patch.object(restart_probe.demo, 'platform_snapshot', return_value=('project', {'healthy': True})),
            mock.patch.object(restart_probe.lifecycle, 'Controller', return_value=controller),
            mock.patch.object(restart_probe.subprocess, 'Popen', return_value=child),
            mock.patch.object(restart_probe.demo, 'run', return_value=''),
            mock.patch.object(restart_probe, 'wait_for_automatic_recovery', side_effect=waiter),
        ]
        return state, controller, contexts

    def test_pending_automatic_unit_is_not_raced_by_finally_manual_cleanup(self):
        _, controller, contexts = self.exercise_double(restart_probe.AutomaticRecoveryTimedOut('pending'))
        from contextlib import ExitStack
        with ExitStack() as stack:
            for context in contexts:
                stack.enter_context(context)
            with self.assertRaises(restart_probe.AutomaticRecoveryTimedOut):
                restart_probe.exercise()
        # Exactly the initial recovery occurred; an activating automatic unit
        # retains the runtime lock and is never raced by a second recovery.
        self.assertEqual(controller.startup_recover.call_count, 1)

    def test_terminal_failed_unit_allows_manual_rescue_without_claiming_pass(self):
        _, controller, contexts = self.exercise_double(restart_probe.AutomaticRecoveryFailed('exit-code'))
        from contextlib import ExitStack
        with ExitStack() as stack:
            for context in contexts:
                stack.enter_context(context)
            with self.assertRaises(restart_probe.AutomaticRecoveryFailed):
                restart_probe.exercise()
        self.assertEqual(controller.startup_recover.call_count, 2)

    def test_success_preserves_automatic_journal_without_manual_recovery(self):
        state, controller, contexts = self.exercise_double(None)
        controller._inventory.side_effect = [['owned-container'], []]
        recovered = {'phase': 'idle', 'recovered': [{'cleanup': {'status': 'clean'}}]}
        def completed():
            (state / 'journal.json').write_text(json.dumps(recovered))
            return {'ActiveState': 'active', 'SubState': 'exited', 'Result': 'success'}
        contexts[-1] = mock.patch.object(restart_probe, 'wait_for_automatic_recovery', side_effect=completed)
        from contextlib import ExitStack
        with ExitStack() as stack:
            for context in contexts:
                stack.enter_context(context)
            result = restart_probe.exercise()
        self.assertTrue(result['ok'])
        self.assertEqual(result['automatic_recovery'], recovered)
        self.assertEqual(controller.startup_recover.call_count, 1)
        self.assertEqual(json.loads((state / 'journal.json').read_text()), recovered)


if __name__ == '__main__':
    unittest.main()
