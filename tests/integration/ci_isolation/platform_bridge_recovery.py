#!/usr/bin/env python3
"""Precisely restore this demo's missing Docker built-in bridge, without restart.

This trusted maintenance tool never accepts repository/job input. Plan, apply
and rollback retain private snapshots. Unknown interfaces, endpoints, metadata
or address conflicts stop the operation. It never replaces routes or rules.
"""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import time

DEPLOY = Path('/opt/luojia/b04-demo/infra/runner')
sys.path.insert(0, str(DEPLOY))
DOCKER = ['docker', '--host', 'unix:///var/run/docker.sock']
DAEMON = '3cfffb26-4dac-4ead-a194-f1f7d8f6297e'
NETWORK = '2fcb00061ae7369c990722e66e9fddfa970e75e32bd0c18fb898b13c89d93d3f'
NAME = 'docker0'
VERSION = 'd04-platform-bridge-recovery-v1'
SOURCE_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
# This exact reviewed predecessor created the live restored bridge before the
# address-family/idle multicast observation fix. New apply never accepts it.
RESTORED_PREDECESSOR = '2e8df2519ea73d44c313c0afb9a556fbf86d484a37f6664a9895db86b8681510'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def command(argv):
    result = subprocess.run(argv, capture_output=True, text=True, timeout=10,
                            env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LANG': 'C'})
    require(result.returncode == 0, 'maintenance command failed: ' + argv[0])
    return result.stdout.strip()


def private_path(path):
    require(path.is_absolute() and not path.is_symlink()
            and all(not part.is_symlink() for part in (path.parent, *path.parent.parents)), 'symlink receipt refused')
    parent = path.parent.stat()
    require(parent.st_uid == 0 and not parent.st_mode & 0o077, 'receipt directory must be root private')
    if path.exists():
        info = path.stat()
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_nlink == 1
                and not info.st_mode & 0o077, 'unsafe receipt refused')


def save(path, value, create=False):
    private_path(path)
    require(not create or not path.exists(), 'receipt exists; refuse overwrite')
    temporary = path.with_name(path.name + '.tmp-' + secrets.token_hex(8))
    try:
        with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'w') as stream:
            json.dump(value, stream, indent=2, sort_keys=True)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        if create:
            os.link(temporary, path, follow_symlinks=False)
        else:
            os.replace(temporary, path)
        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def maintenance_lock():
    fd = os.open('/run/luojia-b04/controller.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        metadata = os.fstat(fd)
        require(stat.S_ISREG(metadata.st_mode) and metadata.st_uid == 0
                and metadata.st_nlink == 1 and not metadata.st_mode & 0o077, 'unsafe controller lock')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def parameters(network):
    options = network.get('Options') or {}
    configs = network.get('IPAM', {}).get('Config')
    require(network.get('Id') == NETWORK and network.get('Name') == 'bridge'
            and network.get('Driver') == 'bridge' and network.get('Scope') == 'local'
            and network.get('EnableIPv4') is True and network.get('EnableIPv6') is False
            and options.get('com.docker.network.bridge.default_bridge') == 'true'
            and options.get('com.docker.network.bridge.name') == NAME
            and options.get('com.docker.network.driver.mtu') == '1500'
            and network.get('Containers') == {}, 'built-in default bridge identity/endpoints drift')
    require(type(configs) is list and len(configs) == 1, 'single explicit IPv4 IPAM required')
    require(set(configs[0]) == {'Subnet', 'Gateway'}, 'unexpected default bridge IPAM fields')
    subnet = ipaddress.ip_network(configs[0]['Subnet'])
    gateway = ipaddress.ip_address(configs[0]['Gateway'])
    require(str(subnet) == '172.17.0.0/16' and str(gateway) == '172.17.0.1', 'demo IPAM drift')
    return {'name': NAME, 'cidr': str(gateway) + '/' + str(subnet.prefixlen),
            'subnet': str(subnet), 'mtu': 1500, 'network_id': NETWORK, 'daemon_id': DAEMON}


def conflict_check(snapshot, target):
    subnet = ipaddress.ip_network(target['subnet'])
    require(all(link.get('ifname') != NAME and link.get('master') != NAME
                for link in snapshot['links']), 'existing interface/slave must not be taken over')
    ranges = []
    for interface in snapshot['addresses']:
        for address in interface.get('addr_info', []):
            if address.get('family') == 'inet':
                ranges.append(ipaddress.ip_network(address['local'] + '/' + str(address['prefixlen']), strict=False))
    for route in snapshot['routes']:
        if route.get('dst') not in (None, 'default'):
            prefix = ipaddress.ip_network(route['dst'], strict=False)
            if prefix.version == 4:
                ranges.append(prefix)
    for network in snapshot['networks']:
        if network['Id'] == NETWORK:
            continue
        for config in network.get('IPAM', {}).get('Config') or []:
            if config.get('Subnet'):
                prefix = ipaddress.ip_network(config['Subnet'])
                if prefix.version == 4:
                    ranges.append(prefix)
    require(not any(subnet.overlaps(prefix) for prefix in ranges), 'platform bridge address/route conflict')


def observe(run=command):
    # Imported only on the reviewed server; local tests inject snapshots.
    import restart_probe
    daemon = json.loads(run(DOCKER + ['info', '--format', '{{json .}}']))
    require(daemon['ID'] == DAEMON, 'foreign platform daemon')
    config = json.loads((DEPLOY / 'runtime/daemon.json').read_text())
    require(config.get('bridge') == 'lj-b04-ci' and config.get('default-address-pools') == []
            and all(config.get(key) is False for key in ('iptables', 'ip6tables', 'ip-forward', 'ip-masq')),
            'fix private daemon configuration before platform bridge recovery')
    import runtime_network
    runtime_network.RuntimeNetwork().check()
    state = dict(line.split('=', 1) for line in run(['systemctl', 'show', 'luojia-b04-docker.service',
        '--property=ActiveState', '--property=MainPID']).splitlines())
    require(state.get('ActiveState') == 'active' and state.get('MainPID', '').isdigit()
            and int(state['MainPID']) > 0, 'private daemon not active')
    argv = Path('/proc', state['MainPID'], 'cmdline').read_bytes().rstrip(b'\0').split(b'\0')
    require(argv == [b'/usr/bin/dockerd', b'--config-file=/opt/luojia/b04-demo/infra/runner/runtime/daemon.json',
                     b'--containerd-plugins-namespace=luojia-b04-plugins'], 'private daemon command override refused')
    private = ['docker', '--host', 'unix:///run/luojia-b04/docker.sock']
    info = json.loads(run(private + ['info', '--format', '{{json .}}']))
    require(info['ID'] == '8c298ed1-2c1c-4681-80df-0564c5a3e3ad'
            and info['DockerRootDir'] == '/var/lib/luojia-b04', 'private daemon identity drift')
    private_networks = json.loads(run(private + ['network', 'inspect', *run(private + ['network', 'ls', '-q']).split()]))
    bridge = [network for network in private_networks if network['Name'] == 'bridge']
    require(len(bridge) == 1 and bridge[0].get('Driver') == 'bridge'
            and bridge[0].get('Options', {}).get('com.docker.network.bridge.name') == 'lj-b04-ci'
            and bridge[0].get('Containers') == {}
            and bridge[0].get('IPAM', {}).get('Config') == [{'Subnet': '198.18.255.252/30', 'Gateway': '198.18.255.253'}],
            'private daemon effective bridge mismatch')
    snapshot = restart_probe.collect_network_snapshot()
    snapshot['links'] = restart_probe._ip_snapshot(run(['ip', '-j', '-d', 'link', 'show']))
    # Keep detailed bridge configuration; normalize only explicit timer values.
    timers = {'hello_timer', 'tcn_timer', 'topology_change_timer', 'gc_timer',
              'hold_timer', 'message_age_timer', 'forward_delay_timer'}
    for item in snapshot['links']:
        details = item.get('linkinfo', {})
        item['kind'] = details.get('info_kind')
        for section in ('info_data', 'info_slave_data'):
            for timer in timers:
                details.get(section, {}).pop(timer, None)
    snapshot['rules4'] = json.loads(run(['ip', '-j', '-4', 'rule', 'show']))
    snapshot['rules6'] = json.loads(run(['ip', '-j', '-6', 'rule', 'show']))
    snapshot['private_networks'] = private_networks
    snapshot['private_identity'] = {'id': info['ID'], 'pid': state['MainPID'], 'argv': [value.decode() for value in argv]}
    snapshot['private_containers'] = run(['docker', '--host', 'unix:///run/luojia-b04/docker.sock', 'ps', '-aq'])
    require(not snapshot['private_containers'], 'pause jobs before maintenance')
    return snapshot


def validate_missing(snapshot):
    networks = [network for network in snapshot['networks'] if network['Id'] == NETWORK]
    require(len(networks) == 1, 'default network missing')
    target = parameters(networks[0])
    conflict_check(snapshot, target)
    for network in snapshot.get('private_networks', []):
        for config in network.get('IPAM', {}).get('Config') or []:
            if config.get('Subnet'):
                prefix = ipaddress.ip_network(config['Subnet'])
                require(prefix.version != 4 or not prefix.overlaps(ipaddress.ip_network(target['subnet'])),
                        'private daemon subnet conflict')
    return target


def owned_link(snapshot, receipt, complete=True):
    links = [link for link in snapshot['links'] if link.get('ifname') == NAME]
    require(len(links) == 1, 'owned restored bridge missing')
    link = links[0]
    require(link.get('ifindex') == receipt['link']['ifindex']
            and link.get('address') == receipt['link']['address']
            and link.get('ifalias') == receipt['alias'] and link.get('mtu') == receipt['link'].get('mtu', 1500)
            and (not complete or link.get('mtu') == receipt.get('target', {}).get('mtu', 1500))
            and link.get('kind') == 'bridge' and not link.get('master'), 'restored bridge ownership drift')
    require(not any(item.get('master') in (NAME, link['ifindex'])
                    or item.get('master_index') == link['ifindex'] for item in snapshot['links']), 'restored bridge has ports')
    for route in snapshot['routes'] + snapshot['ipv6_routes']:
        require(not any(hop.get('dev') == NAME or hop.get('oif') == link['ifindex']
                        for hop in route.get('multipath', []))
                and not (route.get('dev') != NAME and route.get('oif') == link['ifindex']),
                'unknown route references restored bridge')
    parameters(next(network for network in snapshot['networks'] if network['Id'] == NETWORK))
    addresses = [address for item in snapshot['addresses'] if item.get('ifname') == NAME
                 for address in item.get('addr_info', [])]
    valid = len(addresses) == 1 and addresses[0].get('family') == 'inet' \
            and addresses[0].get('local') == '172.17.0.1' and addresses[0].get('prefixlen') == 16
    require(valid if complete else not addresses or valid,
            'restored bridge address drift')
    if complete:
        require('UP' in link.get('flags', []) and link.get('inet6_addr_gen_mode') == 'none', 'bridge up/IPv6 mode drift')
    expected_routes = {'172.17.0.0/16': ('unicast', 'main', 'link'),
        '172.17.0.0': ('broadcast', 'local', 'link'), '172.17.0.1': ('local', 'local', 'host'),
        '172.17.255.255': ('broadcast', 'local', 'link')}
    actual_routes = [item for item in snapshot['routes'] if item.get('dev') == NAME]
    destinations = []
    for route in actual_routes:
        destination = route.get('dst')
        require(destination in expected_routes, 'unexpected restored IPv4 route')
        kind, table, scope = expected_routes[destination]
        require(route.get('type', 'unicast') == kind and route.get('table', 'main') == table
                and route.get('scope') == scope and route.get('protocol') == 'kernel'
                and route.get('prefsrc') == '172.17.0.1' and route.get('flags') in ([], ['linkdown'])
                and set(route) <= {'type', 'dst', 'dev', 'table', 'protocol', 'scope', 'prefsrc', 'flags'},
                'unexpected restored IPv4 route')
        destinations.append(destination)
    require(len(destinations) == len(set(destinations))
            and (set(destinations) == set(expected_routes) if complete else True), 'restored routes incomplete/duplicate')
    for route in snapshot['ipv6_routes']:
        if route.get('dev') != NAME:
            continue
        # IPv6 address generation is disabled. Linux may still install this
        # device-local multicast route when the bridge gains carrier. No global
        # prefix, gateway or default route is allowed or erased from evidence.
        require(route.get('type') == 'multicast' and route.get('dst') == 'ff00::/8'
                and route.get('table') == 'local' and route.get('protocol') == 'kernel'
                and route.get('metric') == 256 and route.get('flags') in ([], ['linkdown'])
                and route.get('pref') == 'medium' and set(route) <= {
                    'type', 'dst', 'dev', 'table', 'protocol', 'metric', 'flags', 'pref'},
                'unexpected restored IPv6 route')
    return link


def without_created(snapshot):
    value = json.loads(json.dumps(snapshot))
    for key in ('links', 'addresses'):
        value[key] = [item for item in value[key] if item.get('ifname') != NAME]
    for key in ('routes', 'ipv6_routes'):
        value[key] = [item for item in value[key] if item.get('dev') != NAME]
    return value


def creation_identity(snapshot, receipt):
    """Seal only an absent-before plain bridge, before assigning any attribute."""
    require(without_created(snapshot) == receipt['before'], 'foreign state changed during bridge creation')
    links = [link for link in snapshot['links'] if link.get('ifname') == NAME]
    require(len(links) == 1, 'one newly created bridge required')
    link = links[0]
    require(type(link.get('ifindex')) is int and link['ifindex'] > 0
            and type(link.get('mtu')) is int and 68 <= link['mtu'] <= 65535
            and type(link.get('address')) is str and re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}', link['address'])
            and link.get('kind') == 'bridge' and link.get('operstate') == 'DOWN'
            and 'UP' not in link.get('flags', []) and link.get('ifalias') in {None, ''}
            and not link.get('master'), 'plain bridge creation identity incomplete/foreign')
    require(not any(item.get('master') in (NAME, link['ifindex']) or item.get('master_index') == link['ifindex']
                    for item in snapshot['links']), 'new bridge already has ports')
    require(not any(item.get('addr_info') for item in snapshot['addresses'] if item.get('ifname') == NAME)
            and not any(item.get('dev') == NAME or item.get('oif') == link['ifindex']
                or any(hop.get('dev') == NAME or hop.get('oif') == link['ifindex'] for hop in item.get('multipath', []))
                for item in snapshot['routes'] + snapshot['ipv6_routes']), 'new bridge already has addresses/routes')
    return {key: link[key] for key in ('ifindex', 'address', 'mtu', 'kind', 'operstate', 'flags')}


def seal_creation(snapshot, receipt, *, accepted_source=SOURCE_SHA256):
    require(receipt.get('create_acknowledged') is True, 'successful plain bridge create acknowledgement required')
    require(receipt.get('source_sha256') == accepted_source and validate_missing(receipt['before']) == receipt['target'],
            'creation proof plan/source binding invalid')
    require(type(receipt.get('alias')) is str and re.fullmatch(r'luojia:d04:restore:[0-9a-f]{32}', receipt['alias'])
            and type(receipt.get('mac')) is str and re.fullmatch(r'02:(?:[0-9a-f]{2}:){4}[0-9a-f]{2}', receipt['mac']),
            'creation proof nonce/target MAC invalid')
    identity = creation_identity(snapshot, receipt)
    proof = {'identity': identity, 'create_acknowledged': True, 'snapshot': snapshot, 'snapshot_sha256': digest(snapshot),
             'before_sha256': digest(receipt['before'])}
    proof['binding_sha256'] = digest({**{k: proof[k] for k in ('identity', 'create_acknowledged', 'snapshot_sha256', 'before_sha256')},
        'alias': receipt['alias'], 'mac': receipt['mac'], 'source_sha256': receipt['source_sha256']})
    return proof


def partial_owned_link(snapshot, receipt, *, accepted_source=SOURCE_SHA256):
    """A creation proof is required even when alias/MAC assignment failed."""
    proof = receipt.get('creation')
    require(type(proof) is dict and proof == seal_creation(proof['snapshot'], receipt, accepted_source=accepted_source),
            'trusted bridge creation proof missing or changed')
    initial = proof['identity']
    links = [link for link in snapshot['links'] if link.get('ifname') == NAME]
    require(len(links) == 1, 'owned partial bridge missing')
    link = links[0]
    formal = receipt.get('link') is not None or receipt.get('stage') in {'identified', 'restored'}
    alias_confirmed = receipt.get('alias_verified') is True or receipt.get('mac_verified') is True or formal
    mac_confirmed = receipt.get('mac_verified') is True or formal
    allowed_aliases = {receipt['alias']} if alias_confirmed else {None, '', receipt['alias']}
    allowed_addresses = {receipt['mac']} if mac_confirmed else {initial['address'], receipt['mac']}
    require(link.get('ifindex') == initial['ifindex'] and link.get('kind') == 'bridge'
            and link.get('address') in allowed_addresses
            and link.get('mtu') in {initial['mtu'], receipt['target']['mtu']}
            and link.get('ifalias') in allowed_aliases, 'partial bridge identity/alias/MAC drift')
    # Reuse the complete address/route/endpoint/port whitelist. Its identity
    # expectations are limited to the two explicitly reviewed partial states.
    adapted = {**receipt, 'alias': link.get('ifalias'), 'link': {
        'ifindex': initial['ifindex'], 'address': link['address'], 'mtu': link['mtu']}}
    return owned_link(snapshot, adapted, complete=False)


def require_unconfigured(snapshot, link):
    require(link.get('operstate') == 'DOWN' and 'UP' not in link.get('flags', [])
            and not any(item.get('addr_info') for item in snapshot['addresses'] if item.get('ifname') == NAME)
            and not any(item.get('dev') == NAME for item in snapshot['routes'] + snapshot['ipv6_routes']),
            'bridge configured before formal identity verification')


def apply(path, observe_fn=observe, run=command):
    private_path(path)
    receipt = json.loads(path.read_text())
    require(receipt['version'] == VERSION and receipt['stage'] == 'planned', 'fresh plan required')
    require(not receipt.get('creation') and receipt.get('create_acknowledged') in {None, False}, 'fresh unacknowledged creation plan required')
    require(receipt.get('source_sha256') == SOURCE_SHA256, 'recovery source changed since plan')
    before = observe_fn()
    require(before == receipt['before'], 'network drift since plan; inspect and make a new plan')
    target = validate_missing(before)
    require(target == receipt['target'], 'target metadata drift')
    receipt['stage'] = 'creating'
    receipt['create_acknowledged'] = False
    save(path, receipt)
    try:
        run(['ip', 'link', 'add', 'name', NAME, 'type', 'bridge'])
        receipt['create_acknowledged'] = True  # Only the command runner's confirmed successful return is an acknowledgement.
        save(path, receipt)
        receipt['creation'] = seal_creation(observe_fn(), receipt)
        receipt['stage'] = 'marking_alias'
        save(path, receipt)  # Persist the DOWN/empty new-link proof before any assignment.
        require(receipt['creation']['identity']['mtu'] == target['mtu'], 'new bridge MTU differs from reviewed platform target')
        run(['ip', 'link', 'set', 'dev', NAME, 'alias', receipt['alias']])
        observed = observe_fn()
        link = partial_owned_link(observed, receipt)
        require_unconfigured(observed, link)
        require(link.get('ifalias') == receipt['alias']
                and link.get('address') == receipt['creation']['identity']['address'], 'bridge alias assignment not observed')
        receipt['alias_verified'], receipt['alias_snapshot_sha256'] = True, digest(observed)
        receipt['stage'] = 'marking_mac'
        save(path, receipt)
        run(['ip', 'link', 'set', 'dev', NAME, 'address', receipt['mac']])
        observed = observe_fn()
        link = partial_owned_link(observed, receipt)
        require_unconfigured(observed, link)
        require(link.get('ifalias') == receipt['alias'] and link.get('address') == receipt['mac'],
                'bridge MAC assignment not observed')
        receipt['link'] = {'ifindex': link['ifindex'], 'address': link['address'], 'mtu': link['mtu']}
        receipt['mac_verified'], receipt['identity_snapshot_sha256'] = True, digest(observed)
        receipt['stage'] = 'identified'
        save(path, receipt)
        run(['ip', 'link', 'set', 'dev', NAME, 'addrgenmode', 'none'])
        run(['ip', 'address', 'add', target['cidr'], 'brd', '+', 'dev', NAME])
        run(['ip', 'link', 'set', 'dev', NAME, 'up'])
        after = observe_fn()
        receipt['after'] = after
        owned_link(after, receipt)
        require(without_created(after) == before, 'unexpected host/platform network change; preserve scene')
        routes = [item for item in after['routes'] if item.get('dev') == NAME]
        require(len(routes) == 4 and {item.get('dst') for item in routes} == {
            '172.17.0.0/16', '172.17.0.0', '172.17.0.1', '172.17.255.255'}, 'unexpected restored routes')
        receipt['stage'], receipt['result'] = 'restored', 'PASS'
    except Exception as exc:
        receipt['result'], receipt['error'] = 'FAIL', type(exc).__name__ + ': ' + str(exc)
        try:
            receipt['after_failure'] = observe_fn()
            if not receipt.get('creation') and receipt.get('create_acknowledged') is True:
                receipt['creation'] = seal_creation(receipt['after_failure'], receipt)
                receipt['partial_identity_recovered'] = True
            partial_owned_link(receipt['after_failure'], receipt)
            receipt['partial_rollback_eligible'] = True
        except Exception:
            pass
        raise
    finally:
        save(path, receipt)
    return receipt


def rollback_source(receipt):
    source = receipt.get('source_sha256')
    if source == SOURCE_SHA256:
        return source
    require(source == RESTORED_PREDECESSOR and receipt.get('stage') == 'restored'
            and receipt.get('result') == 'PASS' and receipt.get('alias_verified') is True
            and receipt.get('mac_verified') is True and type(receipt.get('link')) is dict,
            'recovery source changed; only the pinned successfully restored predecessor may be rolled back')
    return source


def rollback(path, observe_fn=observe, run=command):
    private_path(path)
    receipt = json.loads(path.read_text())
    require(receipt['version'] == VERSION and receipt.get('creation'), 'owned bridge creation proof required')
    source = rollback_source(receipt)
    before = observe_fn()
    if source == RESTORED_PREDECESSOR:
        owned_link(before, receipt)  # A legacy restored object must still be complete.
    partial_owned_link(before, receipt, accepted_source=source)
    receipt['rollback_operator_source_sha256'] = SOURCE_SHA256
    receipt['rollback_before'] = before
    receipt['stage'] = 'rolling_back'
    save(path, receipt)
    try:
        run(['ip', 'link', 'delete', 'dev', NAME, 'type', 'bridge'])
        receipt['rollback_delete_completed'] = True
        after = observe_fn()
        receipt['rollback_after'] = after
        require(after == without_created(before), 'rollback affected unexpected host state; preserve scene')
        receipt['stage'], receipt['rollback_result'] = 'rolled_back', 'PASS'
    except Exception as exc:
        receipt['rollback_result'], receipt['rollback_error'] = 'FAIL', type(exc).__name__ + ': ' + str(exc)
        try:
            receipt['rollback_after_failure'] = observe_fn()
        except Exception:
            pass
        raise
    finally:
        save(path, receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('plan', 'apply', 'rollback'))
    parser.add_argument('--receipt', required=True, type=Path)
    args = parser.parse_args()
    require(os.geteuid() == 0, 'root required')
    with maintenance_lock():
        if args.operation == 'plan':
            before = observe()
            mac_suffix = secrets.token_bytes(5)
            receipt = {'version': VERSION, 'stage': 'planned', 'target': validate_missing(before), 'before': before,
                       'alias': 'luojia:d04:restore:' + secrets.token_hex(16), 'created_at_epoch': time.time(),
                       'mac': '02:' + ':'.join(f'{value:02x}' for value in mac_suffix),
                       'source_sha256': SOURCE_SHA256,
                       'rollback': 'same exact source: rollback --receipt ' + str(args.receipt)}
            save(args.receipt, receipt, create=True)
        else:
            receipt = (apply if args.operation == 'apply' else rollback)(args.receipt)
    print(json.dumps({'stage': receipt['stage'], 'target': receipt['target'], 'receipt': str(args.receipt),
                      'result': receipt.get('result', 'NOT_RUN')}))


if __name__ == '__main__':
    main()
