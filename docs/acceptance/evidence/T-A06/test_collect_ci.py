"""Synthetic collector regressions; no Workbench or service calls."""
import json
import ast
import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch

import collect_ci as c
import ci_demo


class CollectorTests(unittest.TestCase):
    def setUp(self):
        # All process calls in this file are synthetic. Real review-gate rejection
        # is tested explicitly below and in test_ci_demo; no approved record is created.
        self.review = patch.object(ci_demo, 'check_revision_review')
        self.review.start()
        self.addCleanup(self.review.stop)

    def facts(self):
        manifest = ci_demo.read_json(ci_demo.MANIFEST)
        runtime = json.loads((c.ROOT / 'docs/acceptance/evidence/T-B04/shared-demo/runtime-receipt.json').read_text())
        platform = json.loads((c.ROOT / 'docs/acceptance/evidence/T-B04/shared-demo/platform-receipt.json').read_text())
        return {'source_files': ci_demo.expected_tool_lock(manifest, True)['files'],
                'collector_sha256': c.digest(c.ROOT / 'docs/acceptance/evidence/T-B05/collect_server.py'),
                'private_containers': [], 'private_volumes': [], 'fixture_containers': [], 'fixture_networks': [],
                'b04_paused': False, 'units': ['active'] * 3,
                'platform': {x['service']: {'id': x['id'], 'health': 'healthy'} for x in platform['containers']},
                'runtime_identity': {'ID': runtime['daemon_id'], 'DockerRootDir': runtime['data_root'],
                                     'Containerd': runtime['containerd'], 'SecurityOptions': ['name=seccomp']},
                'pool': {'MemoryLimit': '1073741824', 'TasksMax': '256', 'CPUQuotaPerSecUSec': '750ms'},
                'mount': [{'target': '/var/lib/luojia-b04', 'source': '/dev/loop0', 'fstype': 'ext4', 'options': 'rw,nodev,nosuid'}],
                'backing_file': '/var/lib/luojia-b04.ext4', 'disk_capacity_bytes': 2147483648,
                'disk_available_bytes': 1024**3, 'memory_available_bytes': 1024**3, 'private_run_directories': []}

    def test_remote_read_uses_reviewed_private_python_not_system_python36(self):
        with patch.object(c, 'remote', return_value=(0, '{}')) as remote:
            self.assertEqual(c.remote_json('print("{}")'), {})
        self.assertTrue(remote.call_args.args[0].startswith(c.PYTHON + ' -c '))

    def test_read_failure_cannot_be_success(self):
        with patch.object(c, 'remote', return_value=(1, '{"secret":"do not replay"}')):
            with self.assertRaisesRegex(RuntimeError, '^WORKBENCH_READ_FAILED$'):
                c.remote_json('irrelevant')

    def test_cli_timeout_is_unknown_and_never_a_remote_exit(self):
        with patch.object(c.subprocess, 'run', return_value=c.subprocess.CompletedProcess([], 124, '', 'private timeout')):
            with self.assertRaises(c.RemoteExecutionUnknown):
                c.remote('trusted fixed command')

    def test_missing_remote_completion_marker_refused(self):
        with patch.object(c.subprocess, 'run', return_value=c.subprocess.CompletedProcess([], 0, '{}', '')):
            with self.assertRaises(c.RemoteExecutionUnknown):
                c.remote('trusted fixed command')

    def test_missing_review_is_rejected_before_any_remote_operation(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'run'
            with patch.object(ci_demo, 'check_prerequisites', side_effect=ci_demo.Refused('synthetic missing review')), \
                 patch.object(c, 'remote') as remote, patch.object(c, 'observe') as observation:
                with self.assertRaises(ci_demo.Refused):
                    c.collect(output)
            remote.assert_not_called()
            observation.assert_not_called()
            self.assertEqual(json.loads((output / 'ci-collection.json').read_text())['post_observation'],
                             'NOT_RUN_LOCAL_PREREQUISITE_REFUSED')

    def test_non_json_transport_output_rejected(self):
        with patch.object(c, 'remote', return_value=(0, 'warning followed by {}')):
            with self.assertRaisesRegex(RuntimeError, '^WORKBENCH_INVALID_JSON$'):
                c.remote_json('irrelevant')

    def test_runtime_or_source_drift_rejected(self):
        facts = self.facts()
        c.validate_observation(facts)
        for key, value in [('private_containers', ['unknown-container']), ('fixture_networks', ['leftover-network']), ('b04_paused', True),
                           ('units', ['inactive']), ('source_files', {}), ('runtime_identity', {}),
                           ('platform', {'gitea': {'health': 'healthy'}}), ('pool', {}),
                           ('mount', []), ('disk_available_bytes', 0), ('memory_available_bytes', 0)]:
            with self.subTest(key=key):
                with self.assertRaises(RuntimeError):
                    c.validate_observation({**facts, key: value})

    def test_zero_exits_cannot_hide_failed_report(self):
        facts = self.facts()
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'run'
            with patch.object(c, 'observe', return_value=facts), \
                 patch.object(c, 'run_remote_suite', return_value=({'suite_exit_code': 0, 'after_exit_code': 0}, {'pid': 123})), \
                 patch.object(c, 'remote_json', return_value={'suite.json': {'result': 'FAIL'}, 'after.json': {'ok': False}}):
                with self.assertRaisesRegex(RuntimeError, 'CI_REPORT_NOT_PASS'):
                    c.collect(output)
            self.assertEqual(json.loads((output / 'ci-collection.json').read_text())['result'], 'FAIL')

    def test_timeout_retains_failure_receipt_and_does_not_reuse_active_session(self):
        facts = self.facts()
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'run'
            with patch.object(c, 'observe', return_value=facts) as observation, \
                 patch.object(c, 'run_remote_suite', side_effect=c.subprocess.TimeoutExpired('private', 900)):
                with self.assertRaises(c.subprocess.TimeoutExpired):
                    c.collect(output)
            result = json.loads((output / 'ci-collection.json').read_text())
            self.assertEqual(result['result'], 'FAIL')
            self.assertEqual(result['post_observation'], 'NOT_RUN_REMOTE_EXECUTION_MAY_STILL_RUN')
            self.assertTrue(result['remote_output_directory'].startswith('/opt/luojia/b05-demo/.local/ta06-'))
            self.assertEqual(observation.call_count, 1)

    def test_cli_transport_failure_also_stops_after_calls(self):
        facts = self.facts()
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'run'
            with patch.object(c, 'observe', return_value=facts) as observation, \
                 patch.object(c, 'run_remote_suite', side_effect=c.RemoteExecutionUnknown('REMOTE_EXECUTION_MAY_STILL_RUN')) as remote:
                with self.assertRaises(c.RemoteExecutionUnknown):
                    c.collect(output)
            self.assertEqual(remote.call_count, 1)
            self.assertEqual(observation.call_count, 1)
            self.assertEqual(json.loads((output / 'ci-collection.json').read_text())['post_observation'],
                             'NOT_RUN_REMOTE_EXECUTION_MAY_STILL_RUN')

    def test_background_execution_starts_once_then_only_reads_status(self):
        launch = {'version': 'ta06-background-ci-launch-v1', 'pid': 123}
        status = {'version': 'ta06-background-ci-status-v1', 'suite_exit_code': 0, 'after_exit_code': 0}
        with patch.object(c, 'remote_json', side_effect=[launch, {'running': True}, status]) as remote, \
             patch.object(c.time, 'sleep'):
            self.assertEqual(c.run_remote_suite(Path('/controlled/fixed')), (status, launch))
        self.assertEqual(remote.call_count, 3)
        self.assertIn('subprocess.Popen', remote.call_args_list[0].args[0])
        self.assertNotIn('subprocess.Popen', remote.call_args_list[1].args[0])
        self.assertNotIn('subprocess.Popen', remote.call_args_list[2].args[0])

    def test_lost_launch_transport_never_restarts(self):
        with patch.object(c, 'remote_json', side_effect=c.RemoteExecutionUnknown('REMOTE_EXECUTION_MAY_STILL_RUN')) as remote:
            with self.assertRaises(c.RemoteExecutionUnknown):
                c.run_remote_suite(Path('/controlled/fixed'))
        self.assertEqual(remote.call_count, 1)

    def test_incomplete_background_status_is_unknown(self):
        launch = {'version': 'ta06-background-ci-launch-v1', 'pid': 123}
        with patch.object(c, 'remote_json', side_effect=[launch, {'version': 'ta06-background-ci-status-v1',
                                                               'suite_exit_code': None, 'after_exit_code': 0}]):
            with self.assertRaisesRegex(c.RemoteExecutionUnknown, 'INCOMPLETE'):
                c.run_remote_suite(Path('/controlled/fixed'))

    def test_generated_detached_worker_is_valid_python_and_has_private_io(self):
        launch = {'version': 'ta06-background-ci-launch-v1', 'pid': 123}
        status = {'version': 'ta06-background-ci-status-v1', 'suite_exit_code': 0, 'after_exit_code': 0}
        with patch.object(c, 'remote_json', side_effect=[launch, status]) as remote:
            c.run_remote_suite(Path('/controlled/fixed'))
        parsed = ast.parse(remote.call_args_list[0].args[0])
        call = next(n for n in ast.walk(parsed) if isinstance(n, ast.Call) and
                    isinstance(n.func, ast.Attribute) and n.func.attr == 'Popen')
        worker_source = call.args[0].elts[2].value
        ast.parse(worker_source)
        self.assertIn('os.umask(0o077)', worker_source)
        self.assertIn("temp.replace(p/'status.json')", worker_source)
        self.assertEqual({k.arg for k in call.keywords}, {'start_new_session', 'stdin', 'stdout', 'stderr'})


if __name__ == '__main__':
    unittest.main()
