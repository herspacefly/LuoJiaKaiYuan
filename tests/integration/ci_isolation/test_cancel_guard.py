"""The observer must suppress only the old test signal, not a real adapter."""
import importlib.util
from contextlib import ExitStack
import ast
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest import mock
import tempfile
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'infra/runner'))
spec=importlib.util.spec_from_file_location('d04_real_suite',Path(__file__).with_name('real_suite.py'))
harness=importlib.util.module_from_spec(spec)
spec.loader.exec_module(harness)


class CancellationGuardTests(unittest.TestCase):
    def test_source_identity_refuses_non_root_dirty_or_wrong_import_before_execution(self):
        from types import SimpleNamespace
        from unittest import mock
        source = '1' * 40
        class Root:
            parent = Path('/tmp')
            name = 'luojia-d04-reviewed-test'
            def stat(self): return SimpleNamespace(st_uid=0, st_mode=0o40700)
            def __truediv__(self, suffix): return Path('/tmp/luojia-d04-reviewed-test') / suffix
        root = Root()
        with mock.patch.object(harness.os, 'geteuid', return_value=0), \
                mock.patch.object(harness.subprocess, 'check_output', side_effect=[source, ' M source.py']):
            with self.assertRaisesRegex(harness.demo.Refused, 'clean committed'):
                harness.source_identity(root)
        with mock.patch.object(harness.os, 'geteuid', return_value=0), \
                mock.patch.object(harness.subprocess, 'check_output', side_effect=[source, '']):
            with self.assertRaisesRegex(harness.demo.Refused, 'different Runner'):
                harness.source_identity(root)
        with mock.patch.object(harness.os, 'geteuid', return_value=1), \
                mock.patch.object(harness.subprocess, 'check_output') as command:
            with self.assertRaisesRegex(harness.demo.Refused, 'private reviewed'):
                harness.source_identity(root)
            command.assert_not_called()
        with ExitStack() as patches:
            patches.enter_context(mock.patch.object(harness.os, 'geteuid', return_value=0))
            patches.enter_context(mock.patch.object(harness.subprocess, 'check_output', side_effect=[source, '']))
            for module in (harness.b05, harness.demo, harness.b04):
                patches.enter_context(mock.patch.object(module, '__file__', str(root / 'infra/runner/module.py')))
            self.assertEqual(harness.source_identity(root)['source_commit'], source)

    def test_old_suite_signal_is_observed_but_cannot_fake_native_linkage(self):
        event=harness.NoSyntheticCancel()
        harness.ACTIVE['synthetic_cancel_suppressed']=False
        def run_candidate():event.set()
        run_candidate()
        self.assertTrue(harness.ACTIVE['synthetic_cancel_suppressed'])
        self.assertFalse(event.is_set())

    def test_function_name_cannot_impersonate_the_real_native_adapter(self):
        event=harness.NoSyntheticCancel()
        harness.ACTIVE['synthetic_cancel_suppressed']=False
        def _refresh():event.set()
        _refresh()
        self.assertFalse(event.is_set())
        self.assertEqual(event.receipt()['trusted_cancel_signals'],0)
        self.assertEqual(event.receipt()['non_adapter_signals_blocked'],1)

    def test_trusted_native_adapter_can_cancel_without_being_suppressed(self):
        event=harness.NoSyntheticCancel()
        binding={'run_id':'8','head_sha':'1'*40,'event':'push'}
        run={'id':8,'head_sha':'1'*40,'event':'push','status':'in_progress','conclusion':None}
        adapter=harness.demo.NativeCancellation(binding,event,lambda binding:run)
        self.assertFalse(event.is_set())
        run.update(status='completed',conclusion='cancelled')
        adapter._refresh()
        self.assertTrue(event.is_set())
        self.assertEqual(event.receipt()['trusted_cancel_signals'],1)
        self.assertEqual(event.receipt()['failed_closed_signals'],0)

    def test_real_adapter_failure_stops_job_but_is_not_successful_native_cancel(self):
        event=harness.NoSyntheticCancel()
        binding={'run_id':'8','head_sha':'1'*40,'event':'push'}
        run={'id':8,'head_sha':'1'*40,'event':'push','status':'in_progress','conclusion':None}
        adapter=harness.demo.NativeCancellation(binding,event,lambda binding:run)
        run['head_sha']='2'*40
        adapter._refresh()
        self.assertTrue(event.is_set())
        self.assertEqual(event.receipt()['trusted_cancel_signals'],0)
        self.assertEqual(event.receipt()['failed_closed_signals'],1)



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


class RuntimePrerequisiteTests(unittest.TestCase):
    """Owned synthetic JSON and explicit guard doubles; no service is contacted."""
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / 'restart.json'
        self.now = datetime(2026, 11, 16, 6, tzinfo=timezone.utc)
        self.sources = {'restart_probe.py': 'a' * 64, 'runtime_network.py': 'a' * 64,
                        'runtime/daemon.json': 'a' * 64, 'runtime/luojia-b04-docker.service': 'a' * 64}
        self.guard = SimpleNamespace(deployed_source_sha256=lambda root: dict(self.sources),
                                     network_diff=lambda a, b: [] if a == b else [{'change': 'synthetic'}])
        snapshot = {'version': 'b04-host-network-snapshot-v1',
            'platform': {name: {'id': 'synthetic-' + name, 'healthy': True} for name in ('gitea', 'postgres', 'caddy')},
            'links': [{'ifname': 'docker0'}], 'addresses': [], 'routes': [], 'ipv6_routes': [],
            'routing_rules': [], 'ipv6_routing_rules': [], 'networks': [{'Name': 'bridge'}], 'firewall': {}}
        control = {'result': 'PASS', 'interface': 'docker0', 'connected': True, 'container_removed': True,
                   'residue': False, 'canary_listener_closed': True}
        self.receipt = {'ok': True, 'daemon_restarted': 'luojia-b04-docker.service', 'source_unchanged': True,
            'source_sha256': dict(self.sources), 'finished_at_utc': '2026-11-16T05:00:00Z',
            'platform_unchanged_and_healthy': True, 'remaining_owned_containers': 0,
            'host_network': {'before': snapshot, 'after': copy.deepcopy(snapshot), 'unchanged': True, 'differences': [],
                'default_bridge_control': {'before': control, 'after': copy.deepcopy(control)}}}

    def validate(self):
        self.path.write_text(json.dumps(self.receipt))
        self.path.chmod(0o600)
        return harness.validate_runtime_evidence(self.path, guard=self.guard, source_root=Path('/synthetic'), now=self.now)

    def test_complete_current_receipt_binds_exact_json_bytes_and_sources(self):
        result = self.validate()
        self.assertEqual(result['result'], 'PASS')
        self.assertEqual(result['sha256'], hashlib.sha256(self.path.read_bytes()).hexdigest())
        self.assertEqual(result['source_sha256'], self.sources)

    def test_failed_old_wrong_daemon_source_network_or_positive_control_cannot_unlock_jobs(self):
        mutations = {
            'failed': lambda r: r.update(ok=False),
            'wrong_daemon': lambda r: r.update(daemon_restarted='docker.service'),
            'old': lambda r: r.update(finished_at_utc='2026-11-14T05:00:00Z'),
            'changed_source': lambda r: r['source_sha256'].update(**{'runtime_network.py': 'b' * 64}),
            'hidden_interface_loss': lambda r: r['host_network']['after']['links'].clear(),
            'missing_bridge_control': lambda r: r['host_network']['default_bridge_control']['after'].update(result='NOT_RUN'),
            'bridge_residue': lambda r: r['host_network']['default_bridge_control']['after'].update(residue=True),
            'unhealthy_platform': lambda r: r['host_network']['after']['platform']['gitea'].update(healthy=False),
        }
        original = copy.deepcopy(self.receipt)
        for name, mutate in mutations.items():
            self.receipt = copy.deepcopy(original)
            mutate(self.receipt)
            with self.subTest(change=name), self.assertRaises(harness.demo.Refused):
                self.validate()

    def test_receipt_cannot_be_replaced_with_link_duplicate_or_writable_file(self):
        self.validate()
        link = self.path.with_name('linked.json')
        link.symlink_to(self.path)
        with self.assertRaises(OSError):
            harness.validate_runtime_evidence(link, guard=self.guard, now=self.now)
        self.path.chmod(0o620)
        with self.assertRaises(harness.demo.Refused):
            harness.validate_runtime_evidence(self.path, guard=self.guard, now=self.now)
        self.path.chmod(0o600)
        self.path.write_text('{"ok":false,"ok":true}')
        with self.assertRaises(harness.demo.Refused):
            harness.validate_runtime_evidence(self.path, guard=self.guard, now=self.now)

    def test_rejected_prerequisite_never_prepares_or_starts_fixture(self):
        fixture, guard = mock.Mock(), mock.Mock()
        with mock.patch.object(harness.os, 'geteuid', return_value=0), \
                mock.patch.object(harness, 'source_identity', return_value={'source_commit': '1' * 40}), \
                mock.patch.object(Path, 'mkdir'), mock.patch.object(Path, 'read_bytes', return_value=b'trusted synthetic bytes'), \
                mock.patch.object(harness.b05, 'Fixture', return_value=fixture), \
                mock.patch.object(harness.b05, 'prepare_sample') as prepare, \
                mock.patch.object(harness, 'load_runtime_guard', return_value=guard), \
                mock.patch.object(harness, 'validate_runtime_evidence', side_effect=harness.demo.Refused('proof refused')), \
                mock.patch.object(harness.demo, 'private_json') as output, \
                self.assertRaisesRegex(harness.demo.Refused, 'proof refused'):
            harness.suite(Path('/synthetic/report'), Path('/synthetic/runtime'))
        prepare.assert_not_called()
        fixture.start.assert_not_called()
        fixture.close.assert_not_called()
        guard.verify_default_bridge_control.assert_not_called()
        self.assertEqual(output.call_args.args[1]['result'], 'FAIL')

    def test_source_manifests_cover_same_runtime_files_and_mount(self):
        tree = ast.parse((ROOT/'infra/runner/restart_probe.py').read_text())
        assignment = next(n for n in tree.body if isinstance(n, ast.Assign)
                          and any(isinstance(t, ast.Name) and t.id == 'RUNTIME_SOURCE_FILES' for t in n.targets))
        manifest = ast.literal_eval(assignment.value)
        spec = importlib.util.spec_from_file_location('d04_manifest_audit', Path(__file__).with_name('check_delivery.py'))
        audit = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(audit)
        self.assertEqual(manifest, audit.B04_FILES)
        self.assertIn(r'runtime/var-lib-luojia\x2db04.mount', manifest)
        for name in manifest:
            self.assertTrue((ROOT/'infra/runner'/name).is_file(), name)


class NativePermissionObservationTests(unittest.TestCase):
    def valid(self):
        return {'location': 'trusted_control_plane_only', 'all_denied': False,
            'http_status': {'cross_repository_read': 404, 'settings': 403, 'write_status': 201, 'write_refs': 201}}

    def test_real_201_grants_remain_observed_and_explicit_denials_also_complete(self):
        probe = self.valid()
        self.assertTrue(harness.token_probe_complete(probe))
        self.assertFalse(probe['all_denied'])
        probe['http_status'].update(write_status=403, write_refs=401)
        probe['all_denied'] = True
        self.assertTrue(harness.token_probe_complete(probe))

    def test_failure_rate_limit_timeout_or_unknown_write_response_cannot_complete_probe(self):
        for route in ('write_status', 'write_refs'):
            for code in (500, 429, 200, 202, 0, None, 'timeout', True, 201.0):
                probe = self.valid()
                probe['http_status'][route] = code
                with self.subTest(route=route, code=code):
                    self.assertFalse(harness.token_probe_complete(probe))

if __name__=='__main__':unittest.main()
