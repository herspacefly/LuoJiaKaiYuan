"""The observer must suppress only the old test signal, not a real adapter."""
import importlib.util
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
            'links': [{'ifname': 'docker0', 'ifindex': 10, 'address': '02:01:02:03:04:05', 'mtu': 1500,
                       'flags': ['UP'], 'operstate': 'DOWN'}], 'addresses': [], 'routes': [], 'ipv6_routes': [],
            'routing_rules': [], 'ipv6_routing_rules': [], 'networks': [{'Name': 'bridge', 'Driver': 'bridge', 'Id': 'c' * 64,
                'Containers': {}, 'IPAM': {'Config': [{'Subnet': '172.17.0.0/16', 'Gateway': '172.17.0.1'}]}}], 'firewall': {}}
        control = {'result': 'PASS', 'interface': 'docker0', 'connected': True, 'container_removed': True,
                   'residue': False, 'canary_listener_closed': True}
        routes = [{'dev': 'docker0', 'dst': destination, 'protocol': 'kernel', 'prefsrc': '172.17.0.1', **fields}
                  for destination, fields in [('172.17.0.0/16', {'scope': 'link', 'flags': ['linkdown']}),
                    ('172.17.0.0', {'scope': 'link', 'type': 'broadcast', 'table': 'local', 'flags': ['linkdown']}),
                    ('172.17.0.1', {'scope': 'host', 'type': 'local', 'table': 'local', 'flags': []}),
                    ('172.17.255.255', {'scope': 'link', 'type': 'broadcast', 'table': 'local', 'flags': ['linkdown']})]]
        idle = {'result': 'PASS', 'timeout_seconds': 5, 'elapsed_seconds': .1, 'network_id': 'c' * 64,
            'expected_network': copy.deepcopy(snapshot['networks'][0]), 'expected_link': copy.deepcopy(snapshot['links'][0]),
            'observations': [{'elapsed_seconds': .1, 'network': copy.deepcopy(snapshot['networks']),
                'link': copy.deepcopy(snapshot['links']), 'ports': [], 'ipv4_routes': routes,
                'ipv6_routes': [], 'ipv4_routes_all': copy.deepcopy(routes), 'ipv6_routes_all': [], 'idle': True}]}
        control.update(idle_before=copy.deepcopy(idle), idle_after=copy.deepcopy(idle))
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
            'idle_missing': lambda r: r['host_network']['default_bridge_control']['after'].pop('idle_after'),
            'idle_false': lambda r: r['host_network']['default_bridge_control']['after']['idle_after']['observations'][-1].update(idle=False),
            'idle_timeout': lambda r: r['host_network']['default_bridge_control']['after']['idle_after'].update(elapsed_seconds=6),
            'idle_negative_observation': lambda r: r['host_network']['default_bridge_control']['after']['idle_after']['observations'][0].update(elapsed_seconds=-.5),
            'foreign_idle_port': lambda r: r['host_network']['default_bridge_control']['after']['idle_after']['observations'][-1]['ports'].append({'ifname': 'foreign'}),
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
                mock.patch.object(harness, 'HERE', Path('/opt/luojia/d04-review-20261115/tests/integration/ci_isolation')), \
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

    def test_failed_idle_keeps_raw_observations_and_never_starts_fixture(self):
        class SyntheticIdleFailed(RuntimeError):
            def __init__(self):
                super().__init__('synthetic idle timeout')
                self.evidence = {'result': 'FAIL', 'observations': [
                    {'idle': False, 'link': [{'flags': ['UP', 'LOWER_UP']}]}]}
        error = SyntheticIdleFailed()
        fixture = mock.Mock()
        guard = SimpleNamespace(DefaultBridgeIdleFailed=SyntheticIdleFailed,
            verify_default_bridge_control=mock.Mock(side_effect=error))
        with mock.patch.object(harness.os, 'geteuid', return_value=0), \
                mock.patch.object(harness, 'HERE', Path('/opt/luojia/d04-review-20261115/tests/integration/ci_isolation')), \
                mock.patch.object(Path, 'mkdir'), mock.patch.object(Path, 'read_bytes', return_value=b'trusted synthetic bytes'), \
                mock.patch.object(harness.b05, 'Fixture', return_value=fixture), \
                mock.patch.object(harness.b05, 'prepare_sample') as prepare, \
                mock.patch.object(harness, 'load_runtime_guard', return_value=guard), \
                mock.patch.object(harness, 'validate_runtime_evidence', return_value={'sha256': 'a' * 64}), \
                mock.patch.object(harness.demo, 'private_json') as output, \
                self.assertRaises(SyntheticIdleFailed):
            harness.suite(Path('/synthetic/report'), Path('/synthetic/runtime'))
        result = output.call_args.args[1]
        self.assertEqual(result['result'], 'FAIL')
        self.assertEqual(result['failed_control_observation'], error.evidence)
        prepare.assert_not_called()
        fixture.start.assert_not_called()
        fixture.close.assert_not_called()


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
