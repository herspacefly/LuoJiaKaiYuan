"""The observer must suppress only the old test signal, not a real adapter."""
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'infra/runner'))
spec=importlib.util.spec_from_file_location('d04_real_suite',Path(__file__).with_name('real_suite.py'))
harness=importlib.util.module_from_spec(spec)
spec.loader.exec_module(harness)


class CancellationGuardTests(unittest.TestCase):
    def test_old_suite_signal_is_observed_but_cannot_fake_native_linkage(self):
        event=harness.NoSyntheticCancel()
        harness.ACTIVE['synthetic_cancel_suppressed']=False
        def run_candidate():event.set()
        run_candidate()
        self.assertTrue(harness.ACTIVE['synthetic_cancel_suppressed'])
        self.assertFalse(event.is_set())

    def test_trusted_native_adapter_can_cancel_without_being_suppressed(self):
        event=harness.NoSyntheticCancel()
        harness.ACTIVE['synthetic_cancel_suppressed']=False
        def _refresh():event.set()
        _refresh()
        self.assertTrue(event.is_set())
        self.assertFalse(harness.ACTIVE['synthetic_cancel_suppressed'])



class ExtraProcessReadinessTests(unittest.TestCase):
    def exercise(self, outputs):
        state={'time':0.0,'calls':0}
        def run(argv,timeout):
            self.assertIn('top',argv)
            self.assertLessEqual(timeout,.5)
            state['calls']+=1
            state['time']+=.01
            return outputs[min(state['calls']-1,len(outputs)-1)]
        def sleep(seconds):state['time']+=seconds
        return harness.wait_extra_process('fixed-reviewed-container',run=run,
            clock=lambda:state['time'],sleeper=sleep),state

    def test_detached_exec_runc_init_is_pending_until_sleep_ready(self):
        result,state=self.exercise(['PID COMMAND\n123 runc:[2:INIT]\n','PID COMMAND\n123 sleep\n'])
        self.assertEqual(result[1],123)
        self.assertEqual(state['calls'],2)
        self.assertLess(state['time'],.75)

    def test_missing_extra_process_reaches_bounded_failure(self):
        with self.assertRaises(harness.demo.Refused):self.exercise(['PID COMMAND\n123 runc:[2:INIT]\n'])

    def test_two_sleep_processes_are_refused_immediately(self):
        with self.assertRaises(harness.demo.Refused):self.exercise(['PID COMMAND\n123 sleep\n124 sleep\n'])

if __name__=='__main__':unittest.main()
