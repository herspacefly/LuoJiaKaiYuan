"""Execute the shipped finally block with explicit control-plane doubles."""
import ast
from pathlib import Path
import signal
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import actions_suite as suite


class CleanupFailures(unittest.TestCase):
    def execute(self, failed=(), original=False):
        calls = []
        def step(name, result=None):
            def call(*args, **kwargs):
                calls.append(name)
                if name in failed:
                    raise RuntimeError('private-sentinel')
                return result
            return call
        report = {'execution': {'status': 'succeeded'}, 'cleanup': {'status': 'clean', 'residue': False}, 'policy_status': 'pass'}
        bridge = SimpleNamespace(close_admission=step('admission'), wait_drained=step('drain'),
            shutdown=step('bridge_shutdown'), server_close=step('bridge_close'), reports={1: report})
        proxy = SimpleNamespace(shutdown=step('proxy_shutdown'), server_close=step('proxy_close'))
        fixture = SimpleNamespace(base='/repos/fixed/reviewed', api=SimpleNamespace(call=step('revoke', {'runners': []})))
        controller = SimpleNamespace(cancel=step('cancel'), _inventory=step('inventory', []), startup_recover=step('recover'))
        tree = ast.parse(Path(suite.__file__).read_text())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'run_candidate')
        code = compile(ast.Module(body=next(n.finalbody for n in fn.body if isinstance(n, ast.Try)), type_ignores=[]), '<real cleanup>', 'exec')
        with tempfile.TemporaryDirectory() as directory:
            context = dict(vars(suite), bridge=bridge, proxy=proxy, fixture=fixture, controller=controller,
                gate=SimpleNamespace(bindings={}, cancel_events={}), process=None,
                bridge_started=True, proxy_started=True,
                registration=SimpleNamespace(stem='fixed'), registration_data=None,
                negative_report=None, local=Path(directory))
            if original:
                try:
                    raise ValueError('original job error')
                except ValueError:
                    exec(code, context)
                    self.assertIs(sys.exc_info()[0], ValueError)
            else:
                with self.assertRaises(suite.demo.Refused):
                    exec(code, context)
            self.assertTrue((Path(directory) / 'session-cleanup.json').is_file())
        return calls, report

    def test_each_failure_still_attempts_other_cleanup_and_denies_pass(self):
        for failure in ('admission', 'cancel', 'drain', 'inventory', 'revoke', 'proxy_shutdown', 'proxy_close', 'bridge_shutdown'):
            with self.subTest(failure=failure):
                calls, report = self.execute({failure})
                for name in ('cancel', 'drain', 'inventory', 'revoke', 'proxy_shutdown', 'proxy_close', 'bridge_shutdown', 'bridge_close'):
                    if name == 'inventory' and failure == 'drain':
                        self.assertNotIn(name, calls)
                    else:
                        self.assertIn(name, calls)
                self.assertEqual(report['policy_status'], 'deny')
                self.assertEqual(report['cleanup']['status'], 'clean')
                self.assertNotIn('private-sentinel', str(report))

    def test_multiple_cleanup_failures_preserve_original_job_exception(self):
        self.execute({'drain', 'revoke', 'proxy_shutdown'}, original=True)

    def test_runner_exit_race_is_not_a_cleanup_failure(self):
        process = mock.Mock(pid=123, returncode=0)
        process.poll.return_value = None
        with mock.patch.object(suite.os, 'killpg', side_effect=ProcessLookupError):
            suite.terminate_runner(process)
        process.wait.assert_called_once_with(timeout=8)

    def test_kill_race_after_term_timeout_still_reaps_process(self):
        process = mock.Mock(pid=123)
        process.poll.return_value = None
        process.wait.side_effect = [suite.subprocess.TimeoutExpired('fixed', 8), 0]
        with mock.patch.object(suite.os, 'killpg', side_effect=[None, ProcessLookupError]) as kill:
            suite.terminate_runner(process)
        self.assertEqual([c.args for c in kill.call_args_list], [(123, signal.SIGTERM), (123, signal.SIGKILL)])
        self.assertEqual(process.wait.call_count, 2)
