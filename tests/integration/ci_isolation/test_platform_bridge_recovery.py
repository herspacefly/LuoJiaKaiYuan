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


class KernelDouble:
    """Models the real compatibility issue: add attributes are ignored."""
    def __init__(self, before, receipt, complete):
        self.state, self.receipt, self.complete = copy.deepcopy(before), receipt, complete
        self.commands, self.observations = [], 0
        self.ignore_alias, self.ignore_mac, self.fail_observation = False, False, None

    def observe(self):
        self.observations += 1
        if self.observations == self.fail_observation:
            raise RuntimeError('controlled initial observation failure')
        return copy.deepcopy(self.state)

    def run(self, argv):
        self.commands.append(argv)
        if argv[:3] == ['ip', 'link', 'add']:
            # Even if old callers include alias/address in add, this trusted
            # double deliberately creates only the kernel default attributes.
            self.state['links'].append({'ifname': 'docker0', 'ifindex': 20, 'address': '02:bb:cc:dd:ee:ff',
                'ifalias': None, 'mtu': 1500, 'kind': 'bridge', 'flags': [], 'operstate': 'DOWN',
                'inet6_addr_gen_mode': 'eui64'})
            self.state['addresses'].append({'ifname': 'docker0', 'addr_info': []})
        elif argv[:5] == ['ip', 'link', 'set', 'dev', 'docker0']:
            link = self.state['links'][-1]
            if argv[5] == 'alias' and not self.ignore_alias:
                link['ifalias'] = argv[6]
            elif argv[5] == 'address' and not self.ignore_mac:
                link['address'] = argv[6]
            elif argv[5] == 'addrgenmode':
                link['inet6_addr_gen_mode'] = argv[6]
            elif argv[5] == 'up':
                link['flags'] = ['UP']
                for route in self.state['routes']:
                    route['flags'] = []
        elif argv[:3] == ['ip', 'address', 'add']:
            self.state['addresses'][-1] = copy.deepcopy(self.complete['addresses'][-1])
            self.state['routes'] = copy.deepcopy(self.complete['routes'])
        elif argv == ['ip', 'link', 'delete', 'dev', 'docker0', 'type', 'bridge']:
            self.state = recovery.without_created(self.state)
        else:
            raise AssertionError('unexpected trusted maintenance command: ' + repr(argv))
        return ''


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
            'ifalias': self.receipt['alias'], 'mtu': 1500, 'kind': 'bridge', 'flags': ['UP'],
            'operstate': 'DOWN', 'inet6_addr_gen_mode': 'none'})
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
        kernel = KernelDouble(self.before, self.receipt, self.after())
        result = recovery.apply(self.path, kernel.observe, kernel.run)
        self.assertEqual(result['result'], 'PASS')
        self.assertEqual(kernel.commands[0], ['ip', 'link', 'add', 'name', 'docker0', 'type', 'bridge'])
        self.assertEqual(kernel.commands[1], ['ip', 'link', 'set', 'dev', 'docker0', 'alias', self.receipt['alias']])
        self.assertEqual(kernel.commands[2], ['ip', 'link', 'set', 'dev', 'docker0', 'address', self.receipt['mac']])
        self.assertEqual(len(kernel.commands), 6)
        self.assertTrue(result['alias_verified'] and result['mac_verified'])
        self.assertIs(result['create_acknowledged'], True)
        self.assertIs(result['creation']['create_acknowledged'], True)
        self.assertEqual(result['creation']['identity']['address'], '02:bb:cc:dd:ee:ff')
        self.assertEqual(result['creation']['identity']['flags'], [])
        self.assertFalse(any(item.get('addr_info') for item in result['creation']['snapshot']['addresses']))
        result = recovery.rollback(self.path, kernel.observe, kernel.run)
        self.assertEqual(result['stage'], 'rolled_back')
        self.assertEqual(kernel.commands[-1], ['ip', 'link', 'delete', 'dev', 'docker0', 'type', 'bridge'])
        self.assertEqual(kernel.state, self.before)

    def predecessor_receipt(self):
        recovery.save(self.path, self.receipt)
        kernel = KernelDouble(self.before, self.receipt, self.after())
        receipt = recovery.apply(self.path, kernel.observe, kernel.run)
        receipt['source_sha256'] = recovery.RESTORED_PREDECESSOR
        receipt['creation'] = recovery.seal_creation(receipt['creation']['snapshot'], receipt,
            accepted_source=recovery.RESTORED_PREDECESSOR)
        kernel.state['ipv6_routes'] = [{'dev': 'docker0', 'type': 'multicast', 'dst': 'ff00::/8',
            'table': 'local', 'protocol': 'kernel', 'metric': 256, 'flags': ['linkdown'], 'pref': 'medium'}]
        recovery.save(self.path, receipt)
        return kernel, receipt

    def test_exact_restored_predecessor_can_be_rolled_back_without_resigning_origin(self):
        kernel, receipt = self.predecessor_receipt()
        kernel.commands.clear()
        result = recovery.rollback(self.path, kernel.observe, kernel.run)
        self.assertEqual(result['source_sha256'], recovery.RESTORED_PREDECESSOR)
        self.assertEqual(result['creation'], receipt['creation'])
        self.assertEqual(result['rollback_operator_source_sha256'], recovery.SOURCE_SHA256)
        self.assertEqual(result['rollback_result'], 'PASS')
        self.assertEqual(kernel.commands, [['ip', 'link', 'delete', 'dev', 'docker0', 'type', 'bridge']])

    def test_predecessor_partial_other_source_tamper_and_unknown_ipv6_never_deleted(self):
        for mutation in ('partial', 'unknown-source', 'proof', 'alias', 'mac', 'route', 'flags'):
            kernel, receipt = self.predecessor_receipt()
            if mutation == 'partial':
                receipt['stage'], receipt['result'] = 'marking_alias', 'FAIL'
            elif mutation == 'unknown-source':
                receipt['source_sha256'] = 'c' * 64
            elif mutation == 'proof':
                receipt['creation']['binding_sha256'] = 'c' * 64
            elif mutation == 'alias':
                kernel.state['links'][-1]['ifalias'] = None
            elif mutation == 'mac':
                kernel.state['links'][-1]['address'] = receipt['creation']['identity']['address']
            elif mutation == 'route':
                kernel.state['ipv6_routes'][0]['dst'] = '::/0'
            else:
                kernel.state['ipv6_routes'][0]['flags'] = ['onlink']
            recovery.save(self.path, receipt)
            kernel.commands.clear()
            with self.subTest(mutation=mutation), self.assertRaises(RuntimeError):
                recovery.rollback(self.path, kernel.observe, kernel.run)
            self.assertEqual(kernel.commands, [])

    def test_apply_cannot_consume_pinned_predecessor_plan(self):
        receipt = {**self.receipt, 'source_sha256': recovery.RESTORED_PREDECESSOR}
        recovery.save(self.path, receipt)
        commands = []
        with self.assertRaisesRegex(RuntimeError, 'source changed'):
            recovery.apply(self.path, lambda: self.before, lambda argv: commands.append(argv))
        self.assertEqual(commands, [])

    def test_rollback_foreign_identity_or_attached_port_refused(self):
        kernel = KernelDouble(self.before, self.receipt, self.after())
        recovery.apply(self.path, kernel.observe, kernel.run)
        current = kernel.observe()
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
        for attr in ('ignore_alias', 'ignore_mac'):
            recovery.save(self.path, self.receipt)
            kernel = KernelDouble(self.before, self.receipt, self.after())
            setattr(kernel, attr, True)
            with self.subTest(ignored_assignment=attr), self.assertRaisesRegex(RuntimeError, 'assignment not observed'):
                recovery.apply(self.path, kernel.observe, kernel.run)
            failed = json.loads(self.path.read_text())
            self.assertEqual(failed['result'], 'FAIL')
            self.assertTrue(failed['partial_rollback_eligible'])
            self.assertNotIn('link', failed)
            self.assertFalse(any(command[:3] == ['ip', 'address', 'add'] or command[-1:] == ['up']
                                 for command in kernel.commands))
            result = recovery.rollback(self.path, kernel.observe, kernel.run)
            self.assertEqual(result['stage'], 'rolled_back')
            self.assertEqual(kernel.state, self.before)

    def test_initial_identity_read_failure_retains_exact_partial_ownership(self):
        kernel = KernelDouble(self.before, self.receipt, self.after())
        kernel.fail_observation = 2
        with self.assertRaisesRegex(RuntimeError, 'initial observation'):
            recovery.apply(self.path, kernel.observe, kernel.run)
        receipt = json.loads(self.path.read_text())
        self.assertEqual(receipt['result'], 'FAIL')
        self.assertTrue(receipt['partial_identity_recovered'])
        self.assertNotIn('link', receipt)
        result = recovery.rollback(self.path, kernel.observe, kernel.run)
        self.assertEqual(result['rollback_result'], 'PASS')

    def test_creation_snapshot_is_durable_before_alias_mac_or_address_assignment(self):
        kernel = KernelDouble(self.before, self.receipt, self.after())
        observed_stages = []
        def run(argv):
            if argv[:5] == ['ip', 'link', 'set', 'dev', 'docker0']:
                durable = json.loads(self.path.read_text())
                observed_stages.append(durable['stage'])
                self.assertEqual(durable['creation']['snapshot_sha256'], recovery.digest(durable['creation']['snapshot']))
                if argv[5] == 'alias':
                    self.assertEqual(durable['stage'], 'marking_alias')
                    self.assertIs(durable['create_acknowledged'], True)
                    self.assertNotIn('link', durable)
                    self.assertIsNone(durable['creation']['snapshot']['links'][-1]['ifalias'])
                elif argv[5] == 'address':
                    self.assertEqual(durable['stage'], 'marking_mac')
                    self.assertTrue(durable['alias_verified'])
                    self.assertNotIn('link', durable)
                elif argv[5] == 'addrgenmode':
                    self.assertEqual(durable['stage'], 'identified')
                    self.assertEqual(durable['link']['address'], self.receipt['mac'])
                    self.assertTrue(durable['mac_verified'])
            return kernel.run(argv)
        result = recovery.apply(self.path, kernel.observe, run)
        self.assertEqual(result['result'], 'PASS')
        self.assertEqual(observed_stages[:3], ['marking_alias', 'marking_mac', 'identified'])

    def failed_plain_creation(self):
        kernel = KernelDouble(self.before, self.receipt, self.after())
        kernel.ignore_alias = True
        with self.assertRaises(RuntimeError):
            recovery.apply(self.path, kernel.observe, kernel.run)
        return kernel, json.loads(self.path.read_text())

    def test_missing_or_tampered_creation_proof_cannot_authorize_partial_delete(self):
        kernel, original = self.failed_plain_creation()
        mutations = {
            'missing': lambda r: r.pop('creation'),
            'unacknowledged': lambda r: r.update(create_acknowledged=False),
            'proof_ack': lambda r: r['creation'].update(create_acknowledged=False),
            'binding': lambda r: r['creation'].update(binding_sha256='0' * 64),
            'snapshot': lambda r: r['creation']['snapshot']['links'][-1].update(ifindex=99),
            'source': lambda r: r.update(source_sha256='0' * 64),
        }
        for name, mutate in mutations.items():
            receipt = copy.deepcopy(original)
            mutate(receipt)
            recovery.save(self.path, receipt)
            commands = []
            with self.subTest(change=name), self.assertRaises(RuntimeError):
                recovery.rollback(self.path, kernel.observe, lambda argv: commands.append(argv))
            self.assertEqual(commands, [])

    def test_partial_creation_refuses_foreign_identity_ports_addresses_or_routes(self):
        kernel, receipt = self.failed_plain_creation()
        original = kernel.observe()
        mutations = {
            'ifindex': lambda s: s['links'][-1].update(ifindex=21),
            'MAC': lambda s: s['links'][-1].update(address='02:99:99:99:99:99'),
            'alias': lambda s: s['links'][-1].update(ifalias='foreign-nonce'),
            'mtu': lambda s: s['links'][-1].update(mtu=9000),
            'kind': lambda s: s['links'][-1].update(kind='dummy'),
            'port': lambda s: s['links'].append({'ifname': 'foreign-veth', 'master_index': 20}),
            'address': lambda s: s['addresses'][-1]['addr_info'].append({'family': 'inet', 'local': '172.17.0.2', 'prefixlen': 16}),
            'route': lambda s: s['routes'].append({'dev': 'docker0', 'dst': 'default'}),
            'multipath': lambda s: s['routes'].append({'dst': '192.0.2.0/24', 'multipath': [{'dev': 'docker0'}]}),
            'oif': lambda s: s['routes'].append({'dst': '192.0.2.0/24', 'oif': 20}),
            'ipv6': lambda s: s['ipv6_routes'].append({'dev': 'docker0', 'dst': 'default'}),
        }
        for name, mutate in mutations.items():
            state = copy.deepcopy(original)
            mutate(state)
            recovery.save(self.path, receipt)
            commands = []
            with self.subTest(change=name), self.assertRaises(RuntimeError):
                recovery.rollback(self.path, lambda: state, lambda argv: commands.append(argv))
            self.assertEqual(commands, [])

    def test_creation_capture_rejects_existing_configuration_or_foreign_changes(self):
        for change in ('address', 'ports', 'foreign_state'):
            recovery.save(self.path, self.receipt)
            kernel = KernelDouble(self.before, self.receipt, self.after())
            def run(argv):
                output = kernel.run(argv)
                if argv[:3] == ['ip', 'link', 'add']:
                    if change == 'address':
                        kernel.state['addresses'][-1]['addr_info'] = [{'family': 'inet6', 'local': 'fe80::1', 'prefixlen': 64}]
                    elif change == 'ports':
                        kernel.state['links'].append({'ifname': 'foreign-veth', 'master': 'docker0'})
                    else:
                        kernel.state['links'].append({'ifname': 'unexpected-other-interface'})
                return output
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                recovery.apply(self.path, kernel.observe, run)
            failed = json.loads(self.path.read_text())
            self.assertNotIn('creation', failed)
            self.assertFalse(any(command[:3] == ['ip', 'link', 'delete'] for command in kernel.commands))

    def test_creation_proof_allows_only_initial_or_reviewed_target_mac_with_empty_alias(self):
        kernel, receipt = self.failed_plain_creation()
        kernel.state['links'][-1]['address'] = self.receipt['mac']
        recovery.save(self.path, receipt)
        result = recovery.rollback(self.path, kernel.observe, kernel.run)
        self.assertEqual(result['rollback_result'], 'PASS')
        self.assertEqual(kernel.state, self.before)

    def test_confirmed_alias_or_mac_cannot_regress_into_a_partial_cleanup_identity(self):
        kernel = KernelDouble(self.before, self.receipt, self.after())
        receipt = recovery.apply(self.path, kernel.observe, kernel.run)
        self.assertTrue(receipt['alias_verified'] and receipt['mac_verified'])
        original = kernel.observe()
        for change in ('cleared_alias', 'initial_MAC'):
            recovery.save(self.path, receipt)
            current = copy.deepcopy(original)
            if change == 'cleared_alias':
                current['links'][-1]['ifalias'] = None
            else:
                current['links'][-1]['address'] = receipt['creation']['identity']['address']
            commands = []
            with self.subTest(change=change), self.assertRaisesRegex(RuntimeError, 'identity/alias/MAC drift'):
                recovery.rollback(self.path, lambda: current, lambda argv: commands.append(argv))
            self.assertEqual(commands, [])

    def test_create_error_or_timeout_cannot_claim_a_new_foreign_anonymous_bridge(self):
        for error in (RuntimeError('EEXIST: foreign bridge appeared'), TimeoutError('unacknowledged command timeout')):
            recovery.save(self.path, self.receipt)
            kernel = KernelDouble(self.before, self.receipt, self.after())
            def unacknowledged(argv):
                if argv[:3] == ['ip', 'link', 'add']:
                    # Another actor can create an indistinguishable anonymous
                    # interface after the missing-before snapshot. Our create
                    # failed, so this observation never grants us ownership.
                    kernel.run(argv)
                    raise error
                return kernel.run(argv)
            with self.subTest(error=type(error).__name__), self.assertRaises(type(error)):
                recovery.apply(self.path, kernel.observe, unacknowledged)
            failed = json.loads(self.path.read_text())
            self.assertIs(failed['create_acknowledged'], False)
            self.assertNotIn('creation', failed)
            self.assertNotIn('partial_rollback_eligible', failed)
            commands = []
            with self.assertRaisesRegex(RuntimeError, 'creation proof required'):
                recovery.rollback(self.path, kernel.observe, lambda argv: commands.append(argv))
            self.assertEqual(commands, [])
            self.assertTrue(any(link.get('ifname') == 'docker0' for link in kernel.state['links']))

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
