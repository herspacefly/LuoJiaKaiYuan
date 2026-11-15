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


if __name__=='__main__':unittest.main()
