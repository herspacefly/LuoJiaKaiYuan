"""Systemctl/process doubles only; no service or host is stopped by these tests."""
import importlib.util
import copy
from contextlib import contextmanager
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
            mock.patch.object(restart_probe, 'verify_default_bridge_control', return_value={'result': 'PASS'}),
            mock.patch.object(restart_probe, 'collect_settled_network_snapshot', return_value={'links': [{'ifname': 'docker0'}]}),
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
            restart_probe.demo.run.assert_called_once_with(
                ['systemctl', 'restart', 'luojia-b04-docker.service'], timeout=45)
        self.assertTrue(result['ok'])
        self.assertEqual(result['automatic_recovery'], recovered)
        self.assertEqual(controller.startup_recover.call_count, 1)
        self.assertEqual(json.loads((state / 'journal.json').read_text()), recovered)

    def test_network_change_fails_with_diff_without_overwriting_automatic_recovery(self):
        state, controller, contexts = self.exercise_double(None)
        controller._inventory.side_effect = [['owned-container'], []]
        recovered = {'phase': 'idle', 'recovered': [{'cleanup': {'status': 'clean'}}]}
        def completed():
            (state / 'journal.json').write_text(json.dumps(recovered))
            return {'ActiveState': 'active', 'SubState': 'exited', 'Result': 'success'}
        contexts[-1] = mock.patch.object(restart_probe, 'wait_for_automatic_recovery', side_effect=completed)
        contexts[-2] = mock.patch.object(restart_probe, 'collect_settled_network_snapshot', side_effect=[
            {'links': [{'ifname': 'docker0'}]}, {'links': []}])
        from contextlib import ExitStack
        with ExitStack() as stack:
            for context in contexts:
                stack.enter_context(context)
            with self.assertRaises(restart_probe.HostNetworkChanged) as caught:
                restart_probe.exercise()
        self.assertEqual(caught.exception.evidence['differences'][0]['path'], '/links/0')
        self.assertEqual(caught.exception.evidence['differences'][0]['change'], 'removed')
        self.assertEqual(controller.startup_recover.call_count, 1)
        self.assertEqual(json.loads((state / 'journal.json').read_text()), recovered)


class SnapshotRun:
    """Exact known read-only command double; any unexpected command fails."""
    def __init__(self):
        self.calls = []
        self.links = [{'ifindex': 1, 'ifname': 'lo'}, {'ifindex': 3, 'ifname': 'docker0'}]
        self.addresses = [{'ifname': 'docker0', 'addr_info': [{'local': '172.17.0.1', 'prefixlen': 16,
            'scope': 'global', 'valid_life_time': 99, 'preferred_life_time': 99}]}]
        self.routes = [{'dst': '172.17.0.0/16', 'dev': 'docker0', 'protocol': 'kernel'}]
        self.routing_rules = [{'priority': 0, 'src': 'all', 'table': 'local'},
                              {'priority': 32766, 'src': 'all', 'table': 'main'}]
        self.networks = [{'Id': 'a' * 64, 'Name': 'bridge', 'Driver': 'bridge', 'Containers': {},
                          'Options': {'com.docker.network.bridge.name': 'docker0'}}]
        self.rules = '# Generated by iptables-save on time-one\n*filter\n:FORWARD DROP [1:2]\n-A FORWARD -i docker0 -j ACCEPT\nCOMMIT\n# Completed on time-one\n'
        self.nft = {'nftables': [{'rule': {'handle': 1, 'expr': [{'counter': {'packets': 10, 'bytes': 20}}, {'accept': None}]}}]}

    def __call__(self, argv, timeout):
        self.calls.append((argv, timeout))
        if argv[:4] == ['docker', '--host', 'unix:///var/run/docker.sock', 'network']:
            if argv[4:] == ['ls', '-q', '--no-trunc']:
                return 'a' * 64
            if argv[4:] == ['inspect', 'a' * 64]:
                return json.dumps(self.networks)
        options = {('ip', '-j', 'link', 'show'): self.links,
                   ('ip', '-j', 'address', 'show'): self.addresses,
                   ('ip', '-j', '-4', 'route', 'show', 'table', 'all'): self.routes,
                   ('ip', '-j', '-6', 'route', 'show', 'table', 'all'): [],
                   ('ip', '-j', '-4', 'rule', 'show'): self.routing_rules,
                   ('ip', '-j', '-6', 'rule', 'show'): []}
        if tuple(argv) in options:
            return json.dumps(options[tuple(argv)])
        if argv[0] in {'/usr/sbin/iptables-save', '/usr/sbin/ip6tables-save'} and len(argv) == 1:
            return self.rules
        if argv == ['/usr/sbin/nft', '-j', 'list', 'ruleset']:
            return json.dumps(self.nft)
        raise AssertionError('unexpected snapshot command: ' + repr(argv))


class NetworkSnapshotTests(unittest.TestCase):
    def snapshot(self, runner):
        return restart_probe.collect_network_snapshot(run=runner,
            which=lambda name, path: '/usr/sbin/' + name,
            platform_snapshot=lambda: ('reviewed-project', {'gitea': {'id': 'same', 'healthy': True}}))

    def test_ipv4_routes_and_rules_use_an_explicit_family(self):
        runner = SnapshotRun()
        self.snapshot(runner)
        calls = [argv for argv, _ in runner.calls]
        self.assertIn(['ip', '-j', '-4', 'route', 'show', 'table', 'all'], calls)
        self.assertIn(['ip', '-j', '-4', 'rule', 'show'], calls)

    def test_settling_waits_for_kernel_state_without_erasing_changes(self):
        clock = Clock()
        readings = iter([{'links': ['carrier']}, {'links': ['idle']}, {'links': ['idle']},
                         {'links': ['idle']}, {'links': ['idle']}, {'links': ['idle']}])
        result = restart_probe.collect_settled_network_snapshot(
            collect=lambda: next(readings), clock=clock, sleeper=clock.sleep,
            timeout=1, interval=.1, stable_for=.3)
        self.assertEqual(result, {'links': ['idle']})
        self.assertGreaterEqual(clock.now, .4)
        self.assertTrue(restart_probe.network_diff({'links': ['original']}, result))

    def test_unsettled_network_fails_within_the_budget(self):
        clock = Clock()
        with self.assertRaisesRegex(RuntimeError, 'settle'):
            restart_probe.collect_settled_network_snapshot(
                collect=lambda: {'changing': clock.now}, clock=clock, sleeper=clock.sleep,
                timeout=1, interval=.1, stable_for=.3)
        self.assertLessEqual(clock.now, 1)

    def test_traffic_counters_export_time_and_address_lifetimes_are_the_only_normalizations(self):
        runner = SnapshotRun()
        before = self.snapshot(runner)
        runner.rules = runner.rules.replace('time-one', 'time-two').replace('[1:2]', '[100:200]')
        runner.addresses[0]['addr_info'][0].update(valid_life_time=98, preferred_life_time=98)
        runner.nft['nftables'][0]['rule']['expr'][0]['counter'].update(packets=100, bytes=200)
        after = self.snapshot(runner)
        self.assertEqual(restart_probe.network_diff(before, after), [])
        self.assertTrue(all(timeout == 5 for _, timeout in runner.calls))
        self.assertFalse(any('restart' in argv for argv, _ in runner.calls))

    def test_interface_routes_networks_rules_and_rule_order_are_never_ignored(self):
        mutations = {
            'link_removed': lambda r: r.links.pop(),
            'address': lambda r: r.addresses[0]['addr_info'][0].update(local='172.17.0.2'),
            'lifetime_kind': lambda r: r.addresses[0]['addr_info'][0].update(valid_life_time=4294967295),
            'route': lambda r: r.routes[0].update(dev='other0'),
            'routing_rule': lambda r: r.routing_rules[1].update(table='other'),
            'network': lambda r: r.networks[0]['Options'].update(**{'com.docker.network.bridge.name': 'other0'}),
            'iptables': lambda r: setattr(r, 'rules', r.rules.replace('-j ACCEPT', '-j DROP')),
            'nft_order': lambda r: r.nft['nftables'][0]['rule']['expr'].reverse(),
        }
        for name, mutate in mutations.items():
            runner = SnapshotRun()
            before = self.snapshot(runner)
            mutate(runner)
            with self.subTest(change=name):
                differences = restart_probe.network_diff(before, self.snapshot(runner))
                self.assertTrue(differences)
                self.assertTrue(all(d['path'].startswith('/') for d in differences))

    def test_platform_health_and_exact_container_identity_participate_in_comparison(self):
        before = self.snapshot(SnapshotRun())
        for change in ({'id': 'new', 'healthy': True}, {'id': 'same', 'healthy': False}):
            after = copy.deepcopy(before)
            after['platform']['gitea'] = change
            self.assertTrue(restart_probe.network_diff(before, after))

    def test_unavailable_exporter_is_explicit_and_installed_failure_is_not_empty_rules(self):
        runner = SnapshotRun()
        value = restart_probe.collect_network_snapshot(run=runner, which=lambda name, path: None,
            platform_snapshot=lambda: ('project', {}))
        self.assertEqual(value['firewall'], {name: {'available': False} for name in ('iptables-save', 'ip6tables-save', 'nft')})
        def failed(argv, timeout):
            if argv[0] == '/usr/sbin/iptables-save':
                raise RuntimeError('trusted exporter failure')
            return runner(argv, timeout)
        with self.assertRaises(RuntimeError):
            self.snapshot(failed)


class BridgeControlRun:
    """Trusted synthetic platform Docker control; does not execute a container."""
    def __init__(self):
        self.calls, self.owner, self.name = [], None, None
        self.present, self.fail_after_create, self.foreign, self.missing_link = False, False, False, False

    def __call__(self, argv, timeout):
        self.calls.append(argv)
        if argv[:3] == ['ip', '-j', 'link']:
            return json.dumps([] if self.missing_link else [{'ifname': 'docker0'}])
        if argv[:3] != ['docker', '--host', 'unix:///var/run/docker.sock']:
            raise AssertionError('unexpected control command')
        command = argv[3:]
        if command == ['network', 'inspect', 'bridge']:
            return json.dumps([{'Name': 'bridge', 'Driver': 'bridge', 'Options': {}}])
        if command[:2] == ['image', 'inspect']:
            return 'sha256:' + 'a' * 64
        if command[0] == 'create':
            self.name = command[command.index('--name') + 1]
            self.owner = next(v.split('=', 1)[1] for v in command if v.startswith('org.luojia.network-control='))
            self.present = True
            if self.fail_after_create:
                raise RuntimeError('controlled partial create')
            return 'c' * 64
        if command[:2] == ['start', '--attach']:
            return json.dumps({'connected': True, 'uid': 65532, 'local_address': '172.17.0.2'})
        if command[0] == 'ps':
            return 'c' * 64 if self.present else ''
        if command[0] == 'inspect':
            return json.dumps([{'Id': 'c' * 64, 'Name': '/' + self.name, 'Config': {'Labels': {
                'org.luojia.task': 'FOREIGN' if self.foreign else 'T-B04', 'org.luojia.network-control': self.owner}}}])
        if command[:2] == ['rm', '-f']:
            self.present = False
            return 'c' * 64
        raise AssertionError('unexpected platform control: ' + repr(command))


class DefaultBridgeControlTests(unittest.TestCase):
    @contextmanager
    def canary(self):
        try:
            yield {'host': '192.0.2.1', 'port': 12345}
        finally:
            self.canary_closed = True

    def test_exact_limited_no_mount_control_is_cleaned_and_listener_closed(self):
        runner = BridgeControlRun()
        result = restart_probe.verify_default_bridge_control(run=runner, canary=self.canary)
        self.assertEqual(result['result'], 'PASS')
        self.assertFalse(runner.present)
        self.assertTrue(self.canary_closed)
        create = next(a for a in runner.calls if a[3:4] == ['create'])
        for option in ('--network=bridge', '--read-only', '--cap-drop=ALL', '--user=65532:65532', '--memory=64m', '--pids-limit=8'):
            self.assertIn(option, create)
        self.assertNotIn('--privileged', create)
        self.assertNotIn('-v', create)
        self.assertFalse(any('pull' in a or 'prune' in a for a in runner.calls))

    def test_partial_create_is_cleaned_but_foreign_ownership_is_never_removed(self):
        for foreign in (False, True):
            runner = BridgeControlRun()
            runner.fail_after_create, runner.foreign = True, foreign
            with self.subTest(foreign=foreign), self.assertRaises(RuntimeError):
                restart_probe.verify_default_bridge_control(run=runner, canary=self.canary)
            self.assertEqual(runner.present, foreign)
            self.assertEqual(any(a[3:5] == ['rm', '-f'] for a in runner.calls), not foreign)

    def test_missing_default_bridge_interface_blocks_before_create(self):
        runner = BridgeControlRun()
        runner.missing_link = True
        with self.assertRaisesRegex(RuntimeError, 'interface missing'):
            restart_probe.verify_default_bridge_control(run=runner, canary=self.canary)
        self.assertFalse(any(a[3:4] == ['create'] for a in runner.calls))


class RestartReportTests(unittest.TestCase):
    def test_network_change_writes_failed_evidence_with_original_diff(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'network-failure.json'
            before, after = {'links': [{'ifname': 'docker0'}]}, {'links': []}
            difference = restart_probe.network_diff(before, after)
            error = restart_probe.HostNetworkChanged(before, after, difference)
            with mock.patch.object(restart_probe, 'exercise', side_effect=error), \
                    mock.patch.object(sys, 'argv', ['restart_probe.py', '--report', str(report)]), \
                    mock.patch('builtins.print'):
                self.assertEqual(restart_probe.main(), 1)
            value = json.loads(report.read_text())
            self.assertIs(value['ok'], False)
            self.assertEqual(value['host_network']['before'], before)
            self.assertEqual(value['host_network']['after'], after)
            self.assertEqual(value['host_network']['differences'], difference)
            self.assertNotIn('remaining_owned_containers', value)  # Never invent cleanup evidence on a failure.


if __name__ == '__main__':
    unittest.main()
