"""Run the complete trusted orchestration with explicit service/process doubles.

No Docker, Gitea, Runner, socket listener or background thread is started.
"""
import base64
from contextlib import ExitStack
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import actions_samples
import actions_suite as suite


class SetupFailure(OSError):
    pass


class Response(io.BytesIO):
    def __init__(self, content, status=200):
        super().__init__(content)
        self.status = status


class CandidateSetupTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='runner-setup-synthetic-')
        self.addCleanup(self.temporary.cleanup)
        self.local = Path(self.temporary.name)
        self.calls, self.services, self.threads = [], {}, []
        self.failed = set()
        self.candidate = {'mode':'success', 'head':'1' * 40, 'workflow':b'{}', 'workflow_commit':'1' * 40}
        self.config = {'probe_sha256':suite.demo.sha(b'synthetic fixed sample')}
        self.registration = None
        self.report = {'task_id':9, 'run_id':'9', 'environment_id':'synthetic-environment',
            'sample_log':'synthetic fixed log', 'execution':{'status':'succeeded'},
            'cleanup':{'status':'clean','residue':False}, 'policy_status':'pass'}
        self.native = {'id':9,'head_sha':self.candidate['head'],'event':'push',
                       'status':'completed','conclusion':'success'}
        self.fixture = SimpleNamespace(url='http://127.0.0.1:1', base='/repos/b05-owner/reviewed-fixed',
            repo={'id':1}, actor={'id':1}, api=SimpleNamespace(call=self.api, token='synthetic-api-credential',
                opener=SimpleNamespace(open=lambda *args, **kwargs:Response(
                    (self.candidate['head'] + ' synthetic-environment').encode()))))

    def step(self, name):
        self.calls.append(name)
        if name in self.failed:
            raise SetupFailure('synthetic private failure sentinel')

    def api(self, method, path, *args, **kwargs):
        if '/contents/sample.py?' in path:
            return {'content':base64.b64encode(b'synthetic fixed sample').decode()}
        if path.endswith('/registration-token'):
            self.step('registration_token')
            return {'token':'synthetic-registration-credential'}
        if path.endswith('/actions/runners'):
            self.step('list_runners')
            return {'runners':[] if self.registration is None else [
                {'id':7,'name':self.registration.stem,'status':'offline'}]}
        if method == 'DELETE':
            self.step('revoke_runner')
            return None
        if path.endswith('/actions/runs'):
            return {'workflow_runs':[self.native]}
        if path.endswith('/jobs'):
            return {'jobs':[{**self.native,'run_id':9}]}
        raise AssertionError('unexpected synthetic API request')

    def controller(self, *args, **kwargs):
        self.step('controller_create')
        owner = self
        class Controller:
            def startup_recover(self): owner.step('controller_recover'); return []
            def cancel(self): owner.step('controller_cancel')
            def _inventory(self): owner.step('controller_inventory'); return []
        return Controller()

    def server(self, kind):
        def create(*args, **kwargs):
            self.step(kind + '_create')
            owner = self
            class Server:
                server_address = ('127.0.0.1', 1)
                url = 'http://127.0.0.1:2'
                nonce = 'synthetic-bridge-credential'
                reports = {9:owner.report} if kind == 'bridge' else {}
                paused = False
                started = False
                def serve_forever(self): raise AssertionError('threads must be substituted')
                def close_admission(self): owner.step(kind + '_admission')
                def wait_drained(self, timeout):
                    owner.assertTrue(self.started)
                    owner.assertEqual(timeout, 20)
                    owner.step(kind + '_drain')
                def shutdown(self):
                    owner.assertTrue(self.started, 'unstarted HTTPServer.shutdown would deadlock')
                    owner.step(kind + '_shutdown')
                def server_close(self): owner.step(kind + '_close')
            service = Server()
            service.kind = kind
            self.services[kind] = service
            return service
        return create

    def thread(self, *, target, daemon):
        service = target.__self__
        self.assertTrue(daemon)
        self.step(service.kind + '_thread_create')
        owner = self
        class Thread:
            def start(self):
                owner.step(service.kind + '_thread_start')
                service.started = True
        thread = Thread()
        self.threads.append(thread)
        return thread

    def command(self, argv, **kwargs):
        self.step('register_runner')
        self.assertEqual(argv[3], 'register')
        self.registration = Path(argv[2]).with_suffix('.json')
        # cfg is runner-<nonce>.config.json; registration drops .config.
        self.registration = self.registration.with_name(self.registration.name.replace('.config.json', '.json'))
        self.registration.write_text(json.dumps({'uuid':'synthetic-uuid',
            'token':'synthetic-runner-credential','ephemeral':True}))
        return ''

    def queued(self, fixture, candidate, event):
        candidate['queue_observation'] = {'synthetic':True}
        return {**self.native,'status':'queued','conclusion':None}

    def execute(self):
        original_mkdir = Path.mkdir
        original_config = suite.runner_config
        def mkdir(path, *args, **kwargs):
            if path.name.endswith('-work'):
                self.step('scratch_mkdir')
            return original_mkdir(path, *args, **kwargs)
        def configure(*args, **kwargs):
            self.step('runner_config')
            return original_config(*args, **kwargs)
        gate = SimpleNamespace(bindings={}, cancel_events={}, last_rejection=None)
        with ExitStack() as stack:
            for target, name, value in (
                (suite.demo, 'TaskGate', lambda *args:gate),
                (suite.actions_policy, 'lock_sha256', lambda lock:'a' * 64),
                (suite, 'ActionsSampleController', self.controller),
                (suite.demo, 'BridgeServer', self.server('bridge')),
                (suite, 'RpcProxy', self.server('proxy')),
                (suite.threading, 'Thread', self.thread),
                (Path, 'mkdir', mkdir),
                (suite, 'runner_config', configure),
                (suite.demo, 'command', self.command),
                (suite, 'wait_queued_run', self.queued),
                (suite.subprocess, 'Popen', lambda *args, **kwargs:SimpleNamespace(poll=lambda:0,returncode=0)),
                (actions_samples, 'validate_sample_log', lambda value, mode:self.assertEqual(value,'synthetic fixed log')),
                (suite.urllib.request, 'urlopen', lambda *args, **kwargs:Response(
                    b'{"code":"unauthenticated","message":"unregistered runner"}', 401)),
            ):
                stack.enter_context(mock.patch.object(target, name, value))
            return suite.run_candidate(self.fixture, self.candidate, 'push', self.config, {},
                                       self.local, Path('/synthetic/runner'))

    def assert_resources_closed(self):
        for kind, service in self.services.items():
            self.assertIn(kind + '_close', self.calls)
            if service.started:
                self.assertIn(kind + '_shutdown', self.calls)
            else:
                self.assertNotIn(kind + '_shutdown', self.calls)

    def test_all_setup_failures_close_only_acquired_resources_and_preserve_original_error(self):
        stages = ('controller_create','controller_recover','bridge_create','bridge_thread_create',
            'bridge_thread_start','proxy_create','proxy_thread_create','proxy_thread_start',
            'scratch_mkdir','runner_config')
        for stage in stages:
            with self.subTest(stage=stage):
                self.calls.clear(); self.services.clear(); self.failed = {stage}
                with self.assertRaises(SetupFailure):
                    self.execute()
                self.assert_resources_closed()
                self.assertNotIn('registration_token', self.calls)
                receipt = json.loads((self.local / 'session-cleanup.json').read_text())
                self.assertEqual(receipt['original_error_class'], 'SetupFailure')
                self.assertEqual(receipt['result'], 'PASS')
                self.assertEqual(receipt['errors'], [])
                self.assertNotIn('sentinel', json.dumps(receipt))

    def test_successful_full_candidate_retains_normal_report_and_closes_started_services(self):
        result = self.execute()
        self.assertIs(result, self.report)
        self.assert_resources_closed()
        self.assertEqual(result['execution'], {'status':'succeeded'})
        self.assertEqual(result['policy_status'], 'pass')
        self.assertEqual(result['session_cleanup']['result'], 'PASS')
        self.assertEqual(result['runner_credential_revocation']['result'], 'PASS_SERVER_REJECTED')
        self.assertIn('revoke_runner', self.calls)

    def test_setup_and_cleanup_failures_keep_original_error_and_attempt_independent_closes(self):
        self.failed = {'runner_config','proxy_shutdown'}
        with self.assertRaises(SetupFailure):
            self.execute()
        self.assert_resources_closed()
        receipt = json.loads((self.local / 'session-cleanup.json').read_text())
        self.assertEqual(receipt['result'], 'FAIL')
        self.assertEqual(receipt['original_error_class'], 'SetupFailure')
        self.assertEqual(receipt['errors'], [{'stage':'shutdown_proxy','error_class':'SetupFailure'}])
        self.assertNotIn('sentinel', json.dumps(receipt))

    def test_full_candidate_drain_failure_denies_and_never_recovers_containers(self):
        self.failed = {'bridge_drain'}
        with self.assertRaises(suite.demo.Refused):
            self.execute()
        self.assert_resources_closed()
        self.assertNotIn('controller_inventory', self.calls)
        self.assertEqual(self.calls.count('controller_recover'), 1)
        self.assertEqual(self.report['execution'], {'status':'succeeded'})
        self.assertEqual(self.report['cleanup'], {'status':'clean','residue':False})
        self.assertEqual(self.report['policy_status'], 'deny')
        self.assertEqual(self.report['session_cleanup']['result'], 'FAIL')


if __name__ == '__main__':
    unittest.main()
