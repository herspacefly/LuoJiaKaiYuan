"""Private bridge tests use a synthetic kernel and private temporary receipts.

No ip/systemctl/ss command is executed. Tests run as the current unprivileged
UID through explicit constructor injection; the real CLI always requires root.
"""
import copy
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location('private_network_under_test', Path(__file__).parents[1] / 'runtime_network.py')
network = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(network)


def baseline():
    return {'links': [
        {'ifindex': 1, 'ifname': 'lo', 'link_type': 'loopback', 'flags': ['UP'], 'mtu': 65536},
        {'ifindex': 2, 'ifname': 'eth0', 'link_type': 'ether', 'flags': ['UP'], 'mtu': 1500},
        {'ifindex': 3, 'ifname': 'docker0', 'flags': ['UP'], 'mtu': 1500, 'linkinfo': {'info_kind': 'bridge'}}],
        'addresses': [
            {'ifname': 'lo', 'addr_info': [{'family': 'inet', 'local': '127.0.0.1', 'prefixlen': 8, 'scope': 'host'}]},
            {'ifname': 'eth0', 'addr_info': [{'family': 'inet', 'local': '10.0.0.2', 'prefixlen': 24, 'scope': 'global'}]},
            {'ifname': 'docker0', 'addr_info': [{'family': 'inet', 'local': '172.17.0.1', 'prefixlen': 16, 'scope': 'global'}]}],
        'routes4': [{'dst': 'default', 'dev': 'eth0', 'gateway': '10.0.0.1'},
                    {'dst': '10.0.0.0/24', 'dev': 'eth0', 'protocol': 'kernel'},
                    {'dst': '172.17.0.0/16', 'dev': 'docker0', 'protocol': 'kernel'}],
        'routes6': [], 'rules4': [{'priority': 0, 'table': 'local'}, {'priority': 32766, 'table': 'main'}], 'rules6': []}


class KernelDouble:
    def __init__(self):
        self.facts = baseline()
        self.calls = []
        self.mutations = []
        self.service = {'ActiveState': 'inactive', 'SubState': 'dead', 'MainPID': '0'}
        self.listeners = ''
        self.fail = None
        self.after_up = None
        self.addrgenmode = None
        self.ignore_alias = False
        self.on_alias = None
        self.next_index = 40

    def private(self):
        return next(item for item in self.facts['links'] if item['ifname'] == network.BRIDGE)

    def __call__(self, argv):
        self.calls.append(copy.deepcopy(argv))
        if argv[:4] == ['ip', '-j', '-d', 'link']:
            value = self.facts['links']
        elif argv[:3] == ['ip', '-j', 'address']:
            value = self.facts['addresses']
        elif argv[:4] in (['ip', '-j', '-4', 'route'], ['ip', '-j', '-6', 'route']):
            value = self.facts['routes' + argv[2][1:]]
        elif argv[:4] in (['ip', '-j', '-4', 'rule'], ['ip', '-j', '-6', 'rule']):
            value = self.facts['rules' + argv[2][1:]]
        elif argv[:2] == ['systemctl', 'show']:
            return subprocess.CompletedProcess(argv, 0, '\n'.join(key + '=' + value for key, value in self.service.items()), '')
        elif argv == ['ss', '-H', '-xl']:
            return subprocess.CompletedProcess(argv, 0, self.listeners, '')
        else:
            self.mutations.append(copy.deepcopy(argv))
            stage = 'add' if argv[:3] == ['ip', 'link', 'add'] else ('address' if argv[:3] == ['ip', 'address', 'add']
                    else 'delete' if argv[:3] == ['ip', 'link', 'delete']
                    else 'alias' if argv[:4] == ['ip', 'link', 'set', 'dev'] and argv[5] == 'alias' else argv[-1])
            if stage == self.fail:
                return subprocess.CompletedProcess(argv, 1, '', 'synthetic kernel failure')
            if stage == 'add':
                self.next_index += 1
                self.facts['links'].append({'ifindex': self.next_index, 'ifname': network.BRIDGE,
                    'ifalias': '', 'flags': [], 'mtu': 1500,
                    'address': '02:00:00:00:00:' + format(self.next_index, '02x'), 'inet6_addr_gen_mode': 'eui64',
                    'linkinfo': {'info_kind': 'bridge'}})
                self.facts['addresses'].append({'ifname': network.BRIDGE, 'addr_info': []})
            elif stage == 'alias':
                if self.on_alias:
                    self.on_alias()
                if not self.ignore_alias:
                    self.private()['ifalias'] = argv[-1]
            elif stage == 'address':
                own = next(item for item in self.facts['addresses'] if item['ifname'] == network.BRIDGE)
                own['addr_info'] = [{'family': 'inet', 'local': str(network.INTERFACE.ip),
                                     'prefixlen': network.NETWORK.prefixlen, 'scope': 'global'}]
                self.facts['routes4'].append({'dst': str(network.NETWORK), 'dev': network.BRIDGE,
                    'protocol': 'kernel', 'scope': 'link', 'prefsrc': str(network.INTERFACE.ip)})
                self.facts['routes4'].append({'dst': str(network.INTERFACE.ip), 'dev': network.BRIDGE,
                    'protocol': 'kernel', 'type': 'local', 'table': 'local', 'scope': 'host'})
            elif stage == 'none':
                self.addrgenmode = 'none'
                self.private()['inet6_addr_gen_mode'] = 'none'
            elif stage == 'up':
                self.private()['flags'].append('UP')
                if self.after_up:
                    self.after_up(self.facts)
            elif stage == 'delete':
                self.facts['links'] = [item for item in self.facts['links'] if item['ifname'] != network.BRIDGE]
                self.facts['addresses'] = [item for item in self.facts['addresses'] if item['ifname'] != network.BRIDGE]
                for key in ('routes4', 'routes6'):
                    self.facts[key] = [item for item in self.facts[key] if item.get('dev') != network.BRIDGE]
            else:
                raise AssertionError('unexpected synthetic command: ' + repr(argv))
            return subprocess.CompletedProcess(argv, 0, '', '')
        return subprocess.CompletedProcess(argv, 0, json.dumps(value), '')


class PrivateBridgeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='tb04-private-bridge-test-')
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.path = self.folder / 'private' / 'bridge.json'
        self.kernel = KernelDouble()
        self.controller = network.RuntimeNetwork(self.path, runner=self.kernel, owner_uid=os.geteuid())

    def receipt(self):
        return json.loads(self.path.read_text())

    def rewrite(self, value):
        self.path.write_text(json.dumps(value))
        self.path.chmod(0o600)

    def active(self):
        return self.controller.ensure()

    def test_ensure_has_persistent_owned_receipt_hashes_and_preserves_foreign_network(self):
        before = copy.deepcopy(self.kernel.facts)
        receipt = self.active()
        self.assertEqual(receipt['phase'], 'active')
        self.assertEqual(receipt['before'], before)
        self.assertEqual(receipt['before_sha256'], network.digest(before))
        self.assertEqual(receipt['after_sha256'], network.digest(receipt['after']))
        self.assertEqual(receipt['source_sha256'], self.controller.source_sha256)
        self.assertEqual(receipt['policy_sha256'], network.digest(network.POLICY))
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o700)
        self.assertEqual(self.kernel.addrgenmode, 'none')
        self.assertEqual(self.controller._foreign_digest(before), self.controller._foreign_digest(self.kernel.facts))
        self.assertTrue(all('docker0' not in argv for argv in self.kernel.mutations))
        self.assertEqual(self.controller.check()['identity'], receipt['identity'])

    def test_alias_is_set_separately_only_after_exact_new_creation_proof_is_persisted(self):
        recorded = []
        def before_alias():
            receipt = self.receipt()
            recorded.append(receipt)
            self.assertEqual(receipt['phase'], 'preparing')
            self.assertNotIn('identity', receipt)
            self.assertEqual(receipt['creation']['identity']['ifindex'], self.kernel.private()['ifindex'])
            self.assertEqual(receipt['creation']['snapshot_sha256'], network.digest(receipt['creation']['snapshot']))
            self.assertEqual(self.kernel.private()['ifalias'], '')
        self.kernel.on_alias = before_alias
        receipt = self.active()
        self.assertEqual(len(recorded), 1)
        create = next(argv for argv in self.kernel.mutations if argv[:3] == ['ip', 'link', 'add'])
        self.assertNotIn('alias', create)
        self.assertEqual(self.kernel.private()['ifalias'], receipt['alias'])
        self.assertEqual(receipt['identity']['mac'], receipt['creation']['identity']['mac'])

    def test_alias_error_or_acknowledged_but_ignored_label_is_not_a_pass_and_is_exactly_rollbackable(self):
        for ignored in (False, True):
            with self.subTest(ignored=ignored):
                self.kernel.fail = None if ignored else 'alias'
                self.kernel.ignore_alias = ignored
                with self.assertRaises(network.Refused):
                    self.controller.ensure()
                receipt = self.receipt()
                self.assertEqual(receipt['phase'], 'failed')
                self.assertNotIn('identity', receipt)
                self.assertTrue(receipt['creation']['create_acknowledged'])
                self.assertEqual(self.kernel.private()['ifalias'], '')
                self.kernel.fail = None
                self.assertTrue(self.controller.rollback()['rollback_removed'])
                self.assertEqual(self.kernel.facts, baseline())

    def test_partial_creation_identity_ports_address_alias_or_proof_drift_never_adopts_foreign_object(self):
        self.kernel.fail = 'alias'
        with self.assertRaises(network.Refused):
            self.controller.ensure()
        self.kernel.fail = None
        original_facts, original_receipt = copy.deepcopy(self.kernel.facts), self.receipt()
        def changed_index(): self.kernel.private().update(ifindex=999)
        def changed_mac(): self.kernel.private().update(address='02:00:00:00:00:fe')
        def changed_mtu(): self.kernel.private().update(mtu=9000)
        def changed_kind(): self.kernel.private()['linkinfo'].update(info_kind='dummy')
        def changed_alias(): self.kernel.private().update(ifalias='unrelated-owner')
        def added_port(): self.kernel.facts['links'].append({'ifname': 'foreign-veth', 'ifindex': 999, 'master': network.BRIDGE})
        def added_address(): self.kernel.facts['addresses'][-1]['addr_info'].append({'family':'inet','local':'192.0.2.1','prefixlen':24})
        def changed_proof():
            receipt = self.receipt()
            receipt['creation']['snapshot_sha256'] = 'b' * 64
            self.rewrite(receipt)
        for mutate in (changed_index, changed_mac, changed_mtu, changed_kind, changed_alias, added_port, added_address, changed_proof):
            self.kernel.facts = copy.deepcopy(original_facts)
            self.rewrite(copy.deepcopy(original_receipt))
            count = len(self.kernel.mutations)
            mutate()
            with self.subTest(mutation=mutate.__name__), self.assertRaises(network.Refused):
                self.controller.rollback()
            self.assertEqual(len(self.kernel.mutations), count)

    def test_existing_owned_bridge_ensure_is_read_only_even_when_daemon_active(self):
        receipt = self.active()
        count = len(self.kernel.mutations)
        self.kernel.service = {'ActiveState': 'active', 'SubState': 'running', 'MainPID': '77'}
        self.kernel.listeners = 'u_str LISTEN 0 4096 ' + network.SOCKET_PATH + ' 77 * 0'
        self.assertEqual(self.controller.ensure()['identity'], receipt['identity'])
        self.assertEqual(len(self.kernel.mutations), count)

    def test_exec_start_pre_may_create_only_with_no_main_daemon_or_listener(self):
        self.kernel.service = {'ActiveState': 'activating', 'SubState': 'start-pre', 'MainPID': '0'}
        self.assertEqual(self.active()['phase'], 'active')

    def test_active_daemon_or_nonprestart_activation_refuses_first_create(self):
        for state in ({'ActiveState': 'active', 'SubState': 'running', 'MainPID': '9'},
                      {'ActiveState': 'activating', 'SubState': 'start', 'MainPID': '0'},
                      {'ActiveState': 'activating', 'SubState': 'start-pre', 'MainPID': '9'}):
            self.kernel.service = state
            with self.subTest(state=state), self.assertRaises(network.Refused):
                self.controller.ensure()
            self.assertFalse(self.kernel.mutations)

    def test_unmanaged_private_socket_listener_refuses_first_create(self):
        self.kernel.listeners = 'u_str LISTEN 0 4096 ' + network.SOCKET_PATH + ' 88 * 0'
        with self.assertRaisesRegex(network.Refused, 'listening'):
            self.controller.ensure()
        self.assertFalse(self.kernel.mutations)

    def test_unknown_same_name_interface_never_adopted(self):
        self.kernel.facts['links'].append({'ifname': network.BRIDGE, 'ifindex': 30, 'linkinfo': {'info_kind': 'bridge'}})
        with self.assertRaisesRegex(network.Refused, 'unknown existing'):
            self.controller.ensure()
        self.assertFalse(self.kernel.mutations)

    def test_existing_host_address_conflict_refuses_before_create(self):
        self.kernel.facts['addresses'][1]['addr_info'].append({'family': 'inet', 'local': '198.18.0.1', 'prefixlen': 15})
        with self.assertRaisesRegex(network.Refused, 'address conflicts'):
            self.controller.ensure()
        self.assertFalse(self.kernel.mutations)

    def test_any_table_overlapping_route_including_nexthop_route_is_refused(self):
        for route in ({'dst': '198.18.0.0/15', 'table': 100, 'dev': 'eth0'},
                      {'dst': '198.18.255.252/30', 'nhid': 6},
                      {'dst': '198.18.255.252/30', 'multipath': [{'dev': 'eth0', 'gateway': '10.0.0.1'}]}):
            self.kernel.facts = baseline()
            self.kernel.facts['routes4'].append(route)
            with self.subTest(route=route), self.assertRaisesRegex(network.Refused, 'route conflicts'):
                self.controller.ensure()
            self.assertFalse(self.kernel.mutations)

    def test_own_route_extra_network_default_gateway_or_non_kernel_is_refused(self):
        self.active()
        original = copy.deepcopy(self.kernel.facts)
        routes = ({'dst': '203.0.113.0/24', 'dev': network.BRIDGE, 'protocol': 'kernel'},
                  {'dst': 'default', 'dev': network.BRIDGE, 'protocol': 'kernel'},
                  {'dst': str(network.NETWORK), 'dev': network.BRIDGE, 'protocol': 'static'},
                  {'dst': str(network.NETWORK), 'dev': network.BRIDGE, 'protocol': 'kernel', 'gateway': '198.18.255.254'},
                  {'dst': 'default', 'multipath': [{'dev': network.BRIDGE}]} )
        count = len(self.kernel.mutations)
        for route in routes:
            self.kernel.facts = copy.deepcopy(original)
            self.kernel.facts['routes4'].append(route)
            with self.subTest(route=route), self.assertRaises(network.Refused):
                self.controller.check()
        self.assertEqual(len(self.kernel.mutations), count)

    def test_attached_port_unknown_address_or_missing_connected_route_is_refused(self):
        self.active()
        original = copy.deepcopy(self.kernel.facts)
        def member(facts):
            facts['links'].append({'ifname': 'unknown-veth', 'ifindex': 300, 'master': network.BRIDGE})
        def address(facts):
            facts['addresses'][-1]['addr_info'].append({'family': 'inet6', 'local': 'fe80::1', 'prefixlen': 64})
        def missing_route(facts):
            facts['routes4'] = [r for r in facts['routes4'] if r.get('dst') != str(network.NETWORK)]
        for mutate in (member, address, missing_route):
            self.kernel.facts = copy.deepcopy(original)
            mutate(self.kernel.facts)
            with self.subTest(mutation=mutate.__name__), self.assertRaises(network.Refused):
                self.controller.check()

    def test_kernel_local_ipv6_multicast_without_ipv6_address_is_allowed(self):
        self.active()
        self.kernel.facts['routes6'].append({'dst': 'ff00::/8', 'dev': network.BRIDGE,
            'type': 'multicast', 'table': 'local', 'protocol': 'kernel', 'metric': 256})
        self.assertEqual(self.controller.check()['phase'], 'active')
        self.assertTrue(self.controller.rollback()['rollback_removed'])
        self.assertEqual(self.kernel.facts, baseline())

    def test_other_ipv6_routes_or_changed_multicast_origin_are_refused(self):
        self.active()
        original = copy.deepcopy(self.kernel.facts)
        allowed = {'dst': 'ff00::/8', 'dev': network.BRIDGE, 'type': 'multicast', 'table': 'local', 'protocol': 'kernel'}
        for changes in ({'dst': 'fe80::/64'}, {'dst': 'default'}, {'type': 'unicast'}, {'table': 'main'},
                        {'protocol': 'static'}, {'gateway': 'fe80::1'}, {'nhid': 8}):
            self.kernel.facts = copy.deepcopy(original)
            self.kernel.facts['routes6'].append({**allowed, **changes})
            with self.subTest(changes=changes), self.assertRaises(network.Refused):
                self.controller.check()

    def test_ipv6_generation_mode_drift_is_refused_before_address_generation(self):
        self.active()
        for value in ('eui64', 'random', 'stable_secret', None):
            self.kernel.private()['inet6_addr_gen_mode'] = value
            with self.subTest(mode=value), self.assertRaisesRegex(network.Refused, 'generation drift'):
                self.controller.check()

    def test_rollback_confirmation_failure_keeps_durable_intent_and_failure_evidence(self):
        self.active()
        original = self.controller.snapshot
        count = [0]
        def observe():
            count[0] += 1
            if count[0] == 2:
                raise network.Refused('synthetic after-removal snapshot failure')
            return original()
        with mock.patch.object(self.controller, 'snapshot', side_effect=observe), self.assertRaises(network.Refused):
            self.controller.rollback()
        receipt = self.receipt()
        self.assertEqual(receipt['phase'], 'rollback_failed')
        self.assertTrue(receipt['rollback_delete_acknowledged'])
        self.assertIn('rollback_before_sha256', receipt)
        self.assertEqual(receipt['rollback_failure_snapshot_sha256'], network.digest(receipt['rollback_failure_snapshot']))
        self.assertFalse(any(item['ifname'] == network.BRIDGE for item in self.kernel.facts['links']))
        self.assertEqual(self.controller.rollback()['phase'], 'rolled_back')

    def test_rollback_final_receipt_write_failure_does_not_leave_old_active_phase(self):
        self.active()
        original = self.controller._write
        def write(receipt):
            if receipt.get('phase') == 'rolled_back':
                raise OSError('synthetic final receipt write failure')
            return original(receipt)
        with mock.patch.object(self.controller, '_write', side_effect=write), self.assertRaises(OSError):
            self.controller.rollback()
        receipt = self.receipt()
        self.assertEqual(receipt['phase'], 'rollback_failed')
        self.assertTrue(receipt['rollback_delete_acknowledged'])
        self.assertEqual(receipt['rollback_error_class'], 'OSError')

    def test_receipt_or_kernel_identity_drift_refuses_ensure_and_rollback(self):
        self.active()
        original = copy.deepcopy(self.kernel.facts)
        for key, value in (('ifalias', 'unknown-owner'), ('ifindex', 999), ('linkinfo', {'info_kind': 'dummy'}), ('mtu', 9000), ('address', '02:00:00:00:00:fe')):
            self.kernel.facts = copy.deepcopy(original)
            self.kernel.private()[key] = value
            count = len(self.kernel.mutations)
            with self.subTest(field=key), self.assertRaises(network.Refused):
                self.controller.rollback()
            self.assertEqual(len(self.kernel.mutations), count)

    def test_foreign_network_change_during_ensure_fails_and_leaves_auditable_owned_object(self):
        self.kernel.after_up = lambda facts: facts['routes4'].append({'dst': '203.0.113.0/24', 'dev': 'eth0'})
        with self.assertRaisesRegex(network.Refused, 'foreign host network changed'):
            self.controller.ensure()
        receipt = self.receipt()
        self.assertEqual(receipt['phase'], 'failed')
        self.assertEqual(receipt['failure_snapshot_sha256'], network.digest(receipt['failure_snapshot']))
        self.assertEqual(self.kernel.private()['ifalias'], receipt['alias'])
        self.assertFalse(any(argv[:3] == ['ip', 'link', 'delete'] for argv in self.kernel.mutations))

    def test_foreign_stp_vlan_configuration_drift_is_not_hidden_by_normalization(self):
        def changed(facts):
            facts['links'][2]['linkinfo']['info_data'] = {'stp_state': 1, 'vlan_filtering': 1}
        self.kernel.after_up = changed
        with self.assertRaisesRegex(network.Refused, 'foreign host network changed'):
            self.controller.ensure()
        self.assertEqual(self.receipt()['phase'], 'failed')

    def test_only_known_bridge_timer_values_are_normalized(self):
        self.kernel.facts['links'][2]['linkinfo']['info_data'] = {'stp_state': 0, 'vlan_filtering': 0, 'hello_timer': 20}
        def timer(facts):
            facts['links'][2]['linkinfo']['info_data']['hello_timer'] = 19
        self.kernel.after_up = timer
        self.assertEqual(self.active()['phase'], 'active')

    def test_partial_create_failure_has_precise_explicit_rollback(self):
        self.kernel.fail = 'address'
        with self.assertRaises(network.Refused):
            self.controller.ensure()
        receipt = self.receipt()
        self.assertEqual(receipt['phase'], 'failed')
        self.assertIn('identity', receipt)
        self.kernel.fail = None
        rolled_back = self.controller.rollback()
        self.assertEqual(rolled_back['phase'], 'rolled_back')
        self.assertTrue(rolled_back['rollback_removed'])
        self.assertEqual(self.kernel.facts, baseline())

    def test_successful_rollback_removes_only_owned_bridge_and_is_idempotent(self):
        self.active()
        rolled_back = self.controller.rollback()
        self.assertEqual(rolled_back['phase'], 'rolled_back')
        self.assertEqual(self.kernel.facts, baseline())
        self.assertEqual(self.kernel.mutations[-1], ['ip', 'link', 'delete', 'dev', network.BRIDGE])
        count = len(self.kernel.mutations)
        self.assertFalse(self.controller.rollback()['rollback_removed'])
        self.assertEqual(len(self.kernel.mutations), count)

    def test_rollback_requires_stopped_daemon_and_no_listener(self):
        self.active()
        self.kernel.service = {'ActiveState': 'active', 'SubState': 'running', 'MainPID': '6'}
        count = len(self.kernel.mutations)
        with self.assertRaisesRegex(network.Refused, 'stopped'):
            self.controller.rollback()
        self.assertEqual(len(self.kernel.mutations), count)
        self.kernel.service = {'ActiveState': 'inactive', 'SubState': 'dead', 'MainPID': '0'}
        self.kernel.listeners = 'u_str LISTEN 0 4096 ' + network.SOCKET_PATH + ' 8 * 0'
        with self.assertRaisesRegex(network.Refused, 'listening'):
            self.controller.rollback()
        self.assertEqual(len(self.kernel.mutations), count)

    def test_kernel_delete_failure_never_claims_rolled_back(self):
        self.active()
        self.kernel.fail = 'delete'
        with self.assertRaises(network.Refused):
            self.controller.rollback()
        self.assertEqual(self.receipt()['phase'], 'rollback_failed')
        self.assertFalse(self.receipt()['rollback_delete_acknowledged'])
        self.assertIsNotNone(self.kernel.private())

    def test_reboot_missing_bridge_can_recreate_with_new_generation_and_prestart_proof(self):
        old = self.active()
        self.kernel.facts = baseline()
        self.kernel.service = {'ActiveState': 'activating', 'SubState': 'start-pre', 'MainPID': '0'}
        new = self.controller.ensure()
        self.assertNotEqual(new['alias'], old['alias'])
        self.assertNotEqual(new['identity']['ifindex'], old['identity']['ifindex'])
        self.assertEqual(new['history'][-1]['receipt_sha256'], network.digest(old))
        self.assertEqual(new['history'][-1]['identity'], old['identity'])

    def test_check_missing_receipt_or_missing_recorded_bridge_is_refused(self):
        with self.assertRaisesRegex(network.Refused, 'active bridge receipt'):
            self.controller.check()
        self.active()
        self.kernel.facts = baseline()
        with self.assertRaises(network.Refused):
            self.controller.check()

    def test_tampered_policy_source_or_snapshot_digest_refused_before_mutation(self):
        self.active()
        original = self.receipt()
        for key, value in (('policy_sha256', '0' * 64), ('source_sha256', '0' * 64),
                           ('before_sha256', '0' * 64), ('after_sha256', '0' * 64), ('phase', 'unknown')):
            changed = copy.deepcopy(original)
            changed[key] = value
            self.rewrite(changed)
            count = len(self.kernel.mutations)
            with self.subTest(field=key), self.assertRaises(network.Refused):
                self.controller.ensure()
            self.assertEqual(len(self.kernel.mutations), count)

    def test_receipt_link_hardlink_fifo_and_world_readability_refused_without_blocking(self):
        self.active()
        original = self.path.read_bytes()
        self.path.chmod(0o644)
        with self.assertRaises(network.Refused):
            self.controller.check()
        self.path.chmod(0o600)
        hardlink = self.folder / 'receipt-hardlink'
        os.link(self.path, hardlink)
        with self.assertRaises(network.Refused):
            self.controller.check()
        hardlink.unlink()
        self.path.unlink()
        self.path.symlink_to(self.folder / 'missing')
        with self.assertRaises(OSError):
            self.controller.check()
        self.path.unlink()
        os.mkfifo(self.path, 0o600)
        with self.assertRaises(network.Refused):
            self.controller.check()
        self.path.unlink()
        self.path.write_bytes(original)
        self.path.chmod(0o600)

    def test_active_creation_proof_digest_is_verified_even_after_alias_confirmed(self):
        self.active()
        receipt = self.receipt()
        receipt['creation']['snapshot']['links'].clear()
        self.rewrite(receipt)
        count = len(self.kernel.mutations)
        with self.assertRaisesRegex(network.Refused, 'creation snapshot digest'):
            self.controller.check()
        self.assertEqual(len(self.kernel.mutations), count)

    def test_nonprivate_or_linked_directory_and_default_cli_root_guard(self):
        self.path.parent.mkdir(mode=0o755)
        with self.assertRaises(network.Refused):
            self.controller.ensure()
        self.path.parent.rmdir()
        (self.folder / 'real').mkdir(mode=0o700)
        self.path.parent.symlink_to(self.folder / 'real', target_is_directory=True)
        with self.assertRaises(network.Refused):
            self.controller.ensure()
        self.path.parent.unlink()
        default = network.RuntimeNetwork(self.path, runner=self.kernel)
        with mock.patch.object(network.os, 'geteuid', return_value=1000), self.assertRaises(network.Refused):
            default.ensure()
        self.assertFalse(self.kernel.mutations)

    def test_root_private_regular_lock_and_exclusive_operation_required(self):
        self.path.parent.mkdir(mode=0o700)
        lock = self.path.with_suffix('.lock')
        fd = os.open(lock, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaisesRegex(network.Refused, 'already active'):
                self.controller.ensure()
        finally:
            os.close(fd)
        lock.chmod(0o666)
        with self.assertRaises(network.Refused):
            self.controller.ensure()
        self.assertFalse(self.kernel.mutations)

    def test_invalid_json_or_source_mode_cannot_mutate(self):
        self.active()
        self.path.write_text('{"version":"one","version":"two"}')
        self.path.chmod(0o600)
        with self.assertRaises(network.Refused):
            self.controller.check()
        # Patch the source lstat return alone; never chmod the real source.
        original_lstat = network.Path.lstat
        def lstat(path):
            if path == Path(network.__file__):
                return type('SourceStat', (), {'st_mode': stat.S_IFREG | 0o666, 'st_uid': os.geteuid()})()
            return original_lstat(path)
        with mock.patch.object(network.Path, 'lstat', lstat), self.assertRaises(network.Refused):
            self.controller.ensure()


if __name__ == '__main__':
    unittest.main(verbosity=2)
