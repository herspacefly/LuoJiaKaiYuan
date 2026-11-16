#!/usr/bin/env python3
"""Own one reviewed, unused private-daemon bridge; never repair platform links.

CLI operations require root and a private persistent receipt. The injected UID
and command runner exist for trusted local tests only and have no CLI option.
Every CI container must still use network=none. No firewall or host sysctl is set.
This helper checks host addresses/routes, not Docker IPAM. Before installation
or out-of-band network maintenance, inspect both exact daemons and their IPAM
under the controller lock; preserve that external preflight with the deployment.
"""
import argparse
from contextlib import contextmanager
import copy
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
from datetime import datetime, timezone

VERSION = 'tb04-private-bridge-v1'
BRIDGE = 'lj-b04-ci'
CIDR = '198.18.255.253/30'
INTERFACE = ipaddress.ip_interface(CIDR)
NETWORK = INTERFACE.network
RECEIPT = Path('/var/lib/luojia-b04-network/bridge.json')
SOCKET_PATH = '/run/luojia-b04/docker.sock'
UNIT = 'luojia-b04-docker.service'
MAX_RECEIPT_BYTES = 2 * 1024 * 1024
POLICY = {'version': VERSION, 'bridge': BRIDGE, 'cidr': CIDR, 'job_network': 'none',
          'default_address_pools': [], 'mtu': 1500, 'iptables': False, 'ip6tables': False,
          'ip_forward': False, 'ip_masq': False, 'ipv6_addrgenmode': 'none'}


class Refused(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise Refused(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def command(argv, **kwargs):
    return subprocess.run(argv, capture_output=True, text=True, timeout=10,
                          env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LANG': 'C'}, **kwargs)


def _pairs(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, 'duplicate receipt key')
        value[key] = item
    return value


class RuntimeNetwork:
    def __init__(self, receipt=RECEIPT, *, runner=command, owner_uid=0):
        self.receipt = Path(receipt)
        self.runner, self.owner_uid = runner, owner_uid
        self.source_sha256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()

    def _run(self, argv):
        result = self.runner(argv)
        require(result.returncode == 0, 'private bridge command failed: ' + argv[0])
        return result.stdout.strip()

    def _json(self, argv):
        try:
            value = json.loads(self._run(argv))
        except (ValueError, RecursionError):
            raise Refused('private bridge observation invalid') from None
        require(type(value) is list and all(type(item) is dict for item in value),
                'private bridge observation invalid')
        return value

    def snapshot(self):
        return {'links': self._json(['ip', '-j', '-d', 'link', 'show']),
                'addresses': self._json(['ip', '-j', 'address', 'show']),
                'routes4': self._json(['ip', '-j', '-4', 'route', 'show', 'table', 'all']),
                'routes6': self._json(['ip', '-j', '-6', 'route', 'show', 'table', 'all']),
                'rules4': self._json(['ip', '-j', '-4', 'rule', 'show']),
                'rules6': self._json(['ip', '-j', '-6', 'rule', 'show'])}

    def _file_metadata(self, metadata):
        require(stat.S_ISREG(metadata.st_mode) and metadata.st_uid == self.owner_uid
                and metadata.st_mode & 0o077 == 0 and metadata.st_nlink == 1,
                'receipt/lock must be private, owned and regular')

    @contextmanager
    def _locked(self):
        require(os.geteuid() == self.owner_uid, 'private bridge operation requires root')
        source = Path(__file__).lstat()
        require(stat.S_ISREG(source.st_mode) and source.st_uid == self.owner_uid
                and source.st_mode & 0o022 == 0, 'private bridge helper must be owned and not writable by others')
        require(self.receipt.is_absolute(), 'absolute receipt location required')
        for part in (self.receipt.parent, *self.receipt.parent.parents):
            require(not part.is_symlink(), 'linked receipt ancestor refused')
        self.receipt.parent.mkdir(mode=0o700, exist_ok=True)
        metadata = self.receipt.parent.stat()
        require(stat.S_ISDIR(metadata.st_mode) and metadata.st_uid == self.owner_uid
                and metadata.st_mode & 0o077 == 0, 'receipt directory must be private and owned')
        fd = os.open(self.receipt.with_suffix('.lock'), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        try:
            self._file_metadata(os.fstat(fd))
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Refused('private bridge operation already active') from None
            yield
        finally:
            os.close(fd)

    def _load(self):
        try:
            fd = os.open(self.receipt, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except FileNotFoundError:
            return None
        try:
            self._file_metadata(os.fstat(fd))
            raw = os.read(fd, MAX_RECEIPT_BYTES + 1)
        finally:
            os.close(fd)
        require(len(raw) <= MAX_RECEIPT_BYTES, 'receipt exceeds bound')
        try:
            receipt = json.loads(raw, object_pairs_hook=_pairs)
        except (ValueError, RecursionError, UnicodeError):
            raise Refused('receipt is not valid bounded JSON') from None
        require(type(receipt) is dict and receipt.get('version') == VERSION
                and receipt.get('policy') == POLICY and receipt.get('policy_sha256') == digest(POLICY)
                and receipt.get('source_sha256') == self.source_sha256,
                'private bridge receipt policy/source mismatch')
        require(type(receipt.get('alias')) is str and receipt['alias'].startswith('luojia-b04:')
                and len(receipt['alias']) == len('luojia-b04:') + 32
                and all(char in '0123456789abcdef' for char in receipt['alias'].split(':')[1]),
                'private bridge ownership alias invalid')
        require(receipt.get('phase') in {'preparing', 'active', 'failed', 'rollback_pending', 'rollback_failed', 'rolled_back'}
                and type(receipt.get('history')) is list and len(receipt['history']) <= 32, 'receipt phase/history invalid')
        if 'creation' in receipt:
            creation = receipt['creation']
            require(type(creation) is dict and creation.get('create_acknowledged') is True
                    and creation.get('snapshot_sha256') == digest(creation.get('snapshot'))
                    and creation.get('before_sha256') == receipt.get('before_sha256'),
                    'partial creation snapshot digest mismatch')
        for key in ('before', 'after', 'failure_snapshot', 'rollback_before', 'rollback_after', 'rollback_failure_snapshot'):
            if key in receipt:
                require(receipt.get(key + '_sha256') == digest(receipt[key]), 'receipt snapshot digest mismatch')
        return receipt

    def _write(self, receipt):
        receipt['updated_at_utc'] = timestamp()
        raw = (json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode()
        require(len(raw) <= MAX_RECEIPT_BYTES, 'receipt exceeds bound')
        temporary = self.receipt.with_name(self.receipt.name + '.tmp-' + secrets.token_hex(8))
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            with os.fdopen(fd, 'wb') as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.receipt)
            directory_fd = os.open(self.receipt.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        finally:
            temporary.unlink(missing_ok=True)

    def _link(self, snapshot):
        links = [link for link in snapshot['links'] if link.get('ifname') == BRIDGE]
        require(len(links) <= 1, 'ambiguous private bridge observation')
        return links[0] if links else None

    def _bare_identity(self, link):
        require(type(link) is dict and type(link.get('ifindex')) is int and link['ifindex'] > 0
                and link.get('ifname') == BRIDGE
                and link.get('linkinfo', {}).get('info_kind') == 'bridge' and not link.get('master')
                and type(link.get('mtu')) is int and link['mtu'] == POLICY['mtu']
                and type(link.get('address')) is str
                and re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}', link['address']),
                'private bridge ownership/type/MTU/MAC mismatch')
        return {'ifindex': link['ifindex'], 'ifname': BRIDGE, 'mtu': link['mtu'],
                'mac': link['address'], 'kind': 'bridge'}

    def _identity(self, link, receipt):
        bare = self._bare_identity(link)
        require(link.get('ifalias') == receipt['alias'], 'private bridge alias ownership mismatch')
        identity = {key: value for key, value in bare.items() if key != 'kind'}
        identity['ifalias'] = receipt['alias']
        if receipt.get('identity') is not None:
            require(receipt['identity'] == identity, 'private bridge identity drift')
        return identity

    def _unused_new_link(self, snapshot):
        link = self._link(snapshot)
        identity = self._bare_identity(link)
        require('UP' not in link.get('flags', []) and not any(
            item.get('master') in {BRIDGE, identity['ifindex']} or item.get('master_index') == identity['ifindex']
            for item in snapshot['links']), 'partial bridge must be down and have no ports')
        own = [item for item in snapshot['addresses'] if item.get('ifname') == BRIDGE]
        require(len(own) == 1 and own[0].get('addr_info') == [], 'partial bridge must have no addresses')
        require(not any(route.get('dev') == BRIDGE for route in snapshot['routes4']),
                'partial bridge must have no IPv4 routes')
        self._conflicts(snapshot, owned=True)
        return identity

    def _creation_proof(self, before, observed):
        identity = self._unused_new_link(observed)
        require(self._link(before) is None and all(item.get('ifindex') != identity['ifindex'] for item in before['links'])
                and self._link(observed).get('ifalias') in {None, ''}, 'new bridge transaction identity not proven')
        require(self._foreign_digest(before) == self._foreign_digest(observed),
                'foreign host network changed during create')
        return {'create_acknowledged': True, 'identity': identity, 'snapshot': observed,
                'snapshot_sha256': digest(observed), 'before_sha256': digest(before)}

    def _verify_partial_creation(self, snapshot, receipt):
        proof = receipt.get('creation')
        require(type(proof) is dict and proof.get('create_acknowledged') is True
                and proof.get('before_sha256') == receipt['before_sha256']
                and proof.get('snapshot_sha256') == digest(proof.get('snapshot')),
                'exact partial creation receipt required')
        expected = self._creation_proof(receipt['before'], proof['snapshot'])
        require(proof == expected and self._unused_new_link(snapshot) == proof['identity']
                and self._link(snapshot).get('ifalias') in {None, '', receipt['alias']},
                'partial creation identity or alias drift')


    def _conflicts(self, snapshot, *, owned=False):
        for interface in snapshot['addresses']:
            for address in interface.get('addr_info', []):
                if address.get('family') != 'inet':
                    continue
                try:
                    assigned = ipaddress.ip_interface(str(address['local']) + '/' + str(address['prefixlen']))
                except (KeyError, ValueError):
                    raise Refused('host address observation invalid') from None
                if assigned.network.overlaps(NETWORK):
                    require(owned and interface.get('ifname') == BRIDGE and assigned == INTERFACE,
                            'private bridge address conflicts with host')
        for route in snapshot['routes4']:
            destination = route.get('dst', 'default')
            private_device = route.get('dev') == BRIDGE
            if private_device:
                require(owned and not route.get('gateway') and not route.get('multipath') and not route.get('nhid')
                        and route.get('protocol') in {'kernel', 2}
                        and route.get('table', 'main') in {'main', 'local', 254, 255}
                        and route.get('type', 'unicast') in {'unicast', 'local', 'broadcast'},
                        'unknown private bridge route refused')
            require(not any(hop.get('dev') == BRIDGE for hop in route.get('multipath', [])),
                    'private bridge multipath route refused')
            if destination in {'default', '0.0.0.0/0'}:
                require(not private_device, 'private bridge default route refused')
                continue
            try:
                network = ipaddress.ip_network(destination, strict=False)
            except ValueError:
                raise Refused('host route observation invalid') from None
            if private_device:
                require(network.subnet_of(NETWORK), 'private bridge route escaped reviewed CIDR')
            if network.overlaps(NETWORK):
                require(owned and private_device and network.subnet_of(NETWORK),
                        'private bridge route conflicts with host')
        for route in snapshot['routes6']:
            require(not any(hop.get('dev') == BRIDGE for hop in route.get('multipath', [])),
                    'private bridge IPv6 multipath route refused')
            if route.get('dev') == BRIDGE:
                # Linux can retain this local multicast route even when IPv6
                # address generation is disabled. It grants no unicast address.
                require(owned and route.get('dst') == 'ff00::/8' and route.get('type') == 'multicast'
                        and route.get('table') in {'local', 255} and route.get('protocol') in {'kernel', 2}
                        and not route.get('gateway') and not route.get('nhid') and not route.get('multipath'),
                        'private bridge IPv6 route refused')

    def _verify(self, snapshot, receipt, *, complete=True):
        link = self._link(snapshot)
        identity = self._identity(link, receipt)
        require(not any(item.get('master') in {BRIDGE, identity['ifindex']}
                        or item.get('master_index') == identity['ifindex'] for item in snapshot['links']),
                'private bridge has attached interfaces')
        own = [item for item in snapshot['addresses'] if item.get('ifname') == BRIDGE]
        require(len(own) == 1, 'private bridge address observation missing')
        addresses = own[0].get('addr_info', [])
        expected = [{'family': 'inet', 'local': str(INTERFACE.ip), 'prefixlen': INTERFACE.network.prefixlen}]
        actual = [{key: address.get(key) for key in ('family', 'local', 'prefixlen')} for address in addresses]
        require(actual == expected if complete else actual in ([], expected), 'private bridge address drift')
        if complete:
            require('UP' in link.get('flags', []), 'private bridge is not administratively up')
            require(link.get('inet6_addr_gen_mode') == 'none', 'private bridge IPv6 address generation drift')
        self._conflicts(snapshot, owned=True)
        if complete:
            require(any(route.get('dev') == BRIDGE and route.get('dst') == str(NETWORK)
                        and route.get('protocol') in {'kernel', 2} for route in snapshot['routes4']),
                    'private bridge connected route missing')
        return identity

    def _foreign_digest(self, snapshot):
        # Lifetime counters/operstate are observations, not configuration.
        fields = ('ifindex', 'ifname', 'ifalias', 'address', 'mtu', 'master', 'link_type', 'inet6_addr_gen_mode')
        timers = {'hello_timer', 'tcn_timer', 'topology_change_timer', 'gc_timer',
                  'hold_timer', 'message_age_timer', 'forward_delay_timer'}
        def details(item):
            value = copy.deepcopy(item.get('linkinfo', {}))
            for section in ('info_data', 'info_slave_data'):
                for timer in timers:
                    value.get(section, {}).pop(timer, None)
            return value
        links = [{**{key: item.get(key) for key in fields},
                  'up': 'UP' in item.get('flags', []), 'linkinfo': details(item)}
                 for item in snapshot['links'] if item.get('ifname') != BRIDGE]
        addresses = [{'ifname': item.get('ifname'), 'addresses': [
            {key: address.get(key) for key in ('family', 'local', 'prefixlen', 'scope', 'label')}
            for address in item.get('addr_info', [])]} for item in snapshot['addresses'] if item.get('ifname') != BRIDGE]
        routes = {key: [{field: value for field, value in item.items() if field != 'expires'}
                        for item in snapshot[key] if item.get('dev') != BRIDGE] for key in ('routes4', 'routes6')}
        sort = lambda items: sorted(items, key=lambda item: json.dumps(item, sort_keys=True))
        return digest({'links': sort(links), 'addresses': sort(addresses),
                       **{key: sort(value) for key, value in routes.items()},
                       'rules4': sort(snapshot['rules4']), 'rules6': sort(snapshot['rules6'])})

    def _daemon_stopped(self, *, prestart=False):
        values = self._run(['systemctl', 'show', UNIT, '--property=ActiveState', '--property=SubState', '--property=MainPID'])
        state = dict(line.split('=', 1) for line in values.splitlines() if '=' in line)
        stopped = state.get('ActiveState') in {'inactive', 'failed'} and state.get('MainPID') == '0'
        preparing = (prestart and state.get('ActiveState') == 'activating'
                     and state.get('SubState') == 'start-pre' and state.get('MainPID') == '0')
        require(stopped or preparing, 'private daemon must be stopped before bridge mutation')
        listeners = self._run(['ss', '-H', '-xl'])
        require(not any(SOCKET_PATH in line.split() for line in listeners.splitlines()),
                'private daemon socket still listening')

    def ensure(self):
        with self._locked():
            receipt = self._load()
            before = self.snapshot()
            link = self._link(before)
            if link is not None:
                require(receipt is not None and receipt.get('phase') == 'active', 'unknown existing private bridge refused')
                self._verify(before, receipt)
                return receipt
            self._conflicts(before)
            self._daemon_stopped(prestart=True)
            history = [] if receipt is None else receipt.get('history', []) + [{
                'receipt_sha256': digest(receipt), 'phase': receipt.get('phase'), 'identity': receipt.get('identity')}]
            require(len(history) <= 32, 'bridge generation history requires archival')
            receipt = {'version': VERSION, 'policy': POLICY, 'policy_sha256': digest(POLICY),
                       'source_sha256': self.source_sha256, 'alias': 'luojia-b04:' + secrets.token_hex(16),
                       'phase': 'preparing', 'before': before, 'before_sha256': digest(before),
                       'history': history, 'created_at_utc': timestamp()}
            self._write(receipt)
            try:
                # Some vendor kernels acknowledge alias-on-create without
                # setting it. First persist the exact newly created, unused
                # kernel object, then label it in a separate verified step.
                self._run(['ip', 'link', 'add', 'name', BRIDGE, 'mtu', str(POLICY['mtu']), 'type', 'bridge'])
                observed = self.snapshot()
                receipt['creation'] = self._creation_proof(before, observed)
                self._write(receipt)
                self._run(['ip', 'link', 'set', 'dev', BRIDGE, 'alias', receipt['alias']])
                labelled = self.snapshot()
                require(self._bare_identity(self._link(labelled)) == receipt['creation']['identity'],
                        'created bridge changed during alias assignment')
                receipt['identity'] = self._identity(self._link(labelled), receipt)
                self._write(receipt)
                self._run(['ip', 'link', 'set', 'dev', BRIDGE, 'addrgenmode', 'none'])
                self._run(['ip', 'address', 'add', CIDR, 'dev', BRIDGE])
                self._run(['ip', 'link', 'set', 'dev', BRIDGE, 'up'])
                after = self.snapshot()
                self._verify(after, receipt)
                require(self._foreign_digest(before) == self._foreign_digest(after), 'foreign host network changed during ensure')
                receipt.update(phase='active', after=after, after_sha256=digest(after))
                self._write(receipt)
                return receipt
            except Exception as error:
                receipt.update(phase='failed', error_class=type(error).__name__)
                try:
                    failed = self.snapshot()
                    receipt.update(failure_snapshot=failed, failure_snapshot_sha256=digest(failed))
                except Exception as observation_error:
                    receipt['failure_observation_error_class'] = type(observation_error).__name__
                self._write(receipt)
                raise

    def check(self):
        with self._locked():
            receipt = self._load()
            require(receipt is not None and receipt.get('phase') == 'active', 'active bridge receipt required')
            self._verify(self.snapshot(), receipt)
            return receipt

    def rollback(self):
        with self._locked():
            receipt = self._load()
            require(receipt is not None, 'bridge receipt required for rollback')
            self._daemon_stopped()
            before = self.snapshot()
            removed = self._link(before) is not None
            previous_phase = receipt.get('rollback_previous_phase', receipt['phase'])
            if removed:
                if receipt.get('identity') is None:
                    self._verify_partial_creation(before, receipt)
                else:
                    self._verify(before, receipt, complete=previous_phase == 'active')
            receipt.update(phase='rollback_pending', rollback_previous_phase=previous_phase,
                           rollback_before=before, rollback_before_sha256=digest(before),
                           rollback_delete_acknowledged=False)
            self._write(receipt)  # Durable intent precedes the first destructive step.
            try:
                if removed:
                    self._run(['ip', 'link', 'delete', 'dev', BRIDGE])
                    receipt['rollback_delete_acknowledged'] = True
                after = self.snapshot()
                require(self._link(after) is None and self._foreign_digest(before) == self._foreign_digest(after),
                        'bridge rollback changed foreign host network')
                receipt.update(phase='rolled_back', rollback_removed=removed, rollback_after=after,
                               rollback_after_sha256=digest(after))
                self._write(receipt)
                return receipt
            except Exception as error:
                receipt.update(phase='rollback_failed', rollback_error_class=type(error).__name__)
                try:
                    failed = self.snapshot()
                    receipt.update(rollback_failure_snapshot=failed, rollback_failure_snapshot_sha256=digest(failed))
                except Exception as observation_error:
                    receipt['rollback_observation_error_class'] = type(observation_error).__name__
                self._write(receipt)
                raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('ensure', 'check', 'rollback'))
    parser.add_argument('--receipt', type=Path, default=RECEIPT)
    args = parser.parse_args(argv)
    receipt = getattr(RuntimeNetwork(args.receipt), args.action)()
    print(json.dumps({'version': VERSION, 'phase': receipt['phase'], 'bridge': BRIDGE, 'cidr': CIDR,
                      'identity': receipt.get('identity'), 'receipt': str(args.receipt), 'receipt_sha256': digest(receipt)}))


if __name__ == '__main__':
    try:
        main()
    except (Refused, OSError, subprocess.SubprocessError) as error:
        print(json.dumps({'result': 'FAIL', 'error_class': type(error).__name__}))
        raise SystemExit(2)
