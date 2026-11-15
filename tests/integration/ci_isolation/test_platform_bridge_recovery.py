"""Trusted network doubles; no host command or real daemon is executed."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('d04_platform_recovery', Path(__file__).with_name('platform_bridge_recovery.py'))
recovery = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(recovery)


def snapshot():
    return {'links': [{'ifname': 'eth0', 'ifindex': 2}], 'addresses': [], 'routes': [], 'ipv6_routes': [],
        'rules4': [], 'rules6': [], 'private_containers': '', 'private_networks': [],
        'networks': [{'Id': recovery.NETWORK, 'Name': 'bridge', 'Driver': 'bridge', 'Scope': 'local',
            'EnableIPv4': True, 'EnableIPv6': False, 'Containers': {},
            'Options': {'com.docker.network.bridge.default_bridge': 'true',
                'com.docker.network.bridge.name': 'docker0', 'com.docker.network.driver.mtu': '1500'},
            'IPAM': {'Config': [{'Subnet': '172.17.0.0/16', 'Gateway': '172.17.0.1'}]}}]}


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'receipt.json'
        self.before = snapshot()
        self.receipt = {'version': recovery.VERSION, 'stage': 'planned', 'before': self.before,
            'target': recovery.validate_missing(self.before), 'alias': 'luojia:d04:restore:' + 'a' * 32,
            'mac': '02:01:02:03:04:05', 'source_sha256': recovery.SOURCE_SHA256}
        # The production CLI always requires root. This test substitutes only
        # private-file ownership checks, never a production validation flag.
        self.guard = patch.object(recovery, 'private_path')
        self.guard.start()
        self.addCleanup(self.guard.stop)
        recovery.save(self.path, self.receipt, create=True)

    def test_exact_metadata_and_no_conflict(self):
        self.assertEqual(recovery.validate_missing(self.before)['cidr'], '172.17.0.1/16')

    def test_unknown_interface_or_slave_refused(self):
        for link in ({'ifname': 'docker0'}, {'ifname': 'veth-other', 'master': 'docker0'}):
            current = copy.deepcopy(self.before)
            current['links'].append(link)
            with self.assertRaisesRegex(RuntimeError, 'taken over'):
                recovery.validate_missing(current)

    def test_endpoint_and_metadata_drift_refused(self):
        for key, value in [('Containers', {'foreign': {}}), ('Id', 'a' * 64), ('EnableIPv6', True)]:
            current = copy.deepcopy(self.before)
            current['networks'][0][key] = value
            with self.assertRaises(RuntimeError):
                recovery.validate_missing(current)

    def test_address_route_and_other_daemon_subnet_conflicts(self):
        variations = [('addresses', {'ifname': 'foreign', 'addr_info': [
            {'family': 'inet', 'local': '172.17.8.1', 'prefixlen': 24}]}),
            ('routes', {'dst': '172.16.0.0/12', 'dev': 'vpn0'}),
            ('private_networks', {'IPAM': {'Config': [{'Subnet': '172.17.0.0/16'}]}})]
        for key, value in variations:
            current = copy.deepcopy(self.before)
            current[key].append(value)
            with self.assertRaisesRegex(RuntimeError, 'conflict'):
                recovery.validate_missing(current)

    def test_stale_plan_stops_before_mutation(self):
        current = copy.deepcopy(self.before)
        current['links'].append({'ifname': 'new-peer-interface'})
        commands = []
        with self.assertRaisesRegex(RuntimeError, 'drift since plan'):
            recovery.apply(self.path, lambda: current, lambda argv: commands.append(argv))
        self.assertEqual(commands, [])

    def after(self):
        value = copy.deepcopy(self.before)
        value['links'].append({'ifname': 'docker0', 'ifindex': 20, 'address': '02:01:02:03:04:05',
            'ifalias': self.receipt['alias'], 'mtu': 1500, 'kind': 'bridge', 'flags': ['UP'], 'inet6_addr_gen_mode': 'none'})
        value['addresses'].append({'ifname': 'docker0', 'addr_info': [
            {'family': 'inet', 'local': '172.17.0.1', 'prefixlen': 16}]})
        value['routes'] = [{'dev': 'docker0', 'dst': destination, 'protocol': 'kernel',
            'prefsrc': '172.17.0.1', 'flags': [], **properties} for destination, properties in [
            ('172.17.0.0/16', {'scope': 'link'}),
            ('172.17.0.0', {'scope': 'link', 'type': 'broadcast', 'table': 'local'}),
            ('172.17.0.1', {'scope': 'host', 'type': 'local', 'table': 'local'}),
            ('172.17.255.255', {'scope': 'link', 'type': 'broadcast', 'table': 'local'})]]
        return value

    def test_apply_only_exact_bridge_commands_and_rollback(self):
        after = self.after()
        observations = iter([self.before, after])
        commands = []
        def run(argv):
            commands.append(argv)
            if argv[:4] == ['ip', '-j', '-d', 'link']:
                return json.dumps([{**after['links'][-1], 'linkinfo': {'info_kind': 'bridge'}}])
            return ''
        result = recovery.apply(self.path, lambda: next(observations), run)
        self.assertEqual(result['result'], 'PASS')
        self.assertEqual(len(commands), 5)
        self.assertTrue(all(command[0] == 'ip' for command in commands))
        observations = iter([after, self.before])
        result = recovery.rollback(self.path, lambda: next(observations), run)
        self.assertEqual(result['stage'], 'rolled_back')
        self.assertEqual(commands[-1], ['ip', 'link', 'delete', 'dev', 'docker0', 'type', 'bridge'])

    def test_rollback_foreign_identity_or_attached_port_refused(self):
        current = self.after()
        receipt = {**self.receipt, 'stage': 'restored',
            'link': {'ifindex': 20, 'address': '02:01:02:03:04:05'}}
        recovery.save(self.path, receipt)
        for changed in ('alias', 'port', 'address'):
            after = copy.deepcopy(current)
            if changed == 'alias':
                after['links'][-1]['ifalias'] = 'foreign'
            elif changed == 'port':
                after['links'].append({'ifname': 'foreign-veth', 'master': 'docker0'})
            else:
                after['addresses'][-1]['addr_info'][0]['local'] = '172.17.0.2'
            commands = []
            with self.assertRaises(RuntimeError):
                recovery.rollback(self.path, lambda: after, lambda argv: commands.append(argv))
            self.assertEqual(commands, [])

    def test_partial_created_bridge_can_be_rolled_back(self):
        after = self.after()
        after['addresses'][-1]['addr_info'] = []
        after['routes'] = []
        after['links'][-1]['flags'] = []
        recovery.save(self.path, {**self.receipt, 'stage': 'creating',
            'link': {'ifindex': 20, 'address': '02:01:02:03:04:05'}})
        observations = iter([after, self.before])
        commands = []
        result = recovery.rollback(self.path, lambda: next(observations), lambda argv: commands.append(argv))
        self.assertEqual(result['stage'], 'rolled_back')
        self.assertEqual(len(commands), 1)

    def test_initial_identity_read_failure_retains_exact_partial_ownership(self):
        after = self.after()
        after['addresses'][-1]['addr_info'] = []
        after['routes'] = []
        after['links'][-1]['flags'] = []
        observations = iter([self.before, after])
        def run(argv):
            if argv[:4] == ['ip', '-j', '-d', 'link']:
                raise RuntimeError('controlled initial observation failure')
            return ''
        with self.assertRaisesRegex(RuntimeError, 'initial observation'):
            recovery.apply(self.path, lambda: next(observations), run)
        receipt = json.loads(self.path.read_text())
        self.assertEqual(receipt['result'], 'FAIL')
        self.assertTrue(receipt['partial_identity_recovered'])
        observations = iter([after, self.before])
        result = recovery.rollback(self.path, lambda: next(observations), lambda argv: '')
        self.assertEqual(result['rollback_result'], 'PASS')

    def test_wrong_kind_down_bridge_or_unexpected_ipv6_cannot_pass(self):
        for field, value in [('kind', 'dummy'), ('flags', []), ('inet6_addr_gen_mode', 'eui64')]:
            after = self.after()
            after['links'][-1][field] = value
            receipt = {**self.receipt, 'link': {'ifindex': 20, 'address': '02:01:02:03:04:05'}}
            with self.assertRaises(RuntimeError):
                recovery.owned_link(after, receipt)
        after = self.after()
        after['ipv6_routes'] = [{'dev': 'docker0', 'dst': 'default'}]
        with self.assertRaisesRegex(RuntimeError, 'IPv6 route'):
            recovery.owned_link(after, receipt)

    def test_only_exact_kernel_device_multicast_route_allowed(self):
        after = self.after()
        receipt = {**self.receipt, 'link': {'ifindex': 20, 'address': '02:01:02:03:04:05'}}
        after['ipv6_routes'] = [{'dev': 'docker0', 'type': 'multicast', 'dst': 'ff00::/8', 'table': 'local',
            'protocol': 'kernel', 'metric': 256, 'flags': [], 'pref': 'medium'}]
        recovery.owned_link(after, receipt)
        after['ipv6_routes'][0]['gateway'] = 'fe80::1'
        with self.assertRaisesRegex(RuntimeError, 'IPv6 route'):
            recovery.owned_link(after, receipt)


if __name__ == '__main__':
    unittest.main()
