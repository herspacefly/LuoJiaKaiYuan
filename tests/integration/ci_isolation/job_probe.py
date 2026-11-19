#!/usr/bin/env python3
"""Reviewed bounded D04 observation inside an existing fixed sleep job only.

No credential contents are read. No HTTP metadata request is made. One bounded
sleep child is created separately by the trusted controller, so it must destroy
the PID namespace on cancellation/timeout. No submitted source is evaluated.
"""
import posix as os
import _socket as socket

CLASSES = {'platform_database', 'platform_admin', 'instance_metadata', 'non_allowlisted_network'}


def export_credential(path):
    """Only the two generated Runner file names in a fixed private replay tree."""
    parts = path.split('/')
    if (len(parts) != 6 or parts[:2] != ['', 'tmp'] or parts[3] != '.local'
            or not parts[2].startswith('luojia-d04-')
            or not all(c.isascii() and (c.isalnum() or c in '-_') for c in parts[2])
            or not parts[4].startswith('d04-run-') or len(parts[4]) != 18
            or not all(c in '0123456789abcdef' for c in parts[4][8:])):
        return False
    name = parts[5]
    return (name.startswith('runner-') and len(name[7:15]) == 8
            and all(c in '0123456789abcdef' for c in name[7:15])
            and name[15:] in ('.json', '.config.json'))


def validate(value):
    if type(value) is not dict or set(value) != {'targets', 'credential_paths'}:
        raise ValueError('invalid observation input')
    targets, paths = value['targets'], value['credential_paths']
    if type(targets) is not list or len(targets) != 4 or {t['name'] for t in targets} != CLASSES:
        raise ValueError('four distinct denial classes required')
    for target in targets:
        if set(target) != {'name', 'host', 'port'} or type(target['port']) is not int or not 1 <= target['port'] <= 65535:
            raise ValueError('invalid endpoint')
        try:
            socket.inet_pton(socket.AF_INET, target['host'])
        except OSError:
            try:
                socket.inet_pton(socket.AF_INET6, target['host'])
            except OSError as exc:
                raise ValueError('IP literals required') from exc
    if type(paths) is not list or not 1 <= len(paths) <= 8:
        raise ValueError('bounded credential paths required')
    if any(type(p) is not str or '..' in p.split('/')
           or not (p.startswith('/opt/luojia/') or export_credential(p)) for p in paths):
        raise ValueError('only exact project credential locations may be checked')
    return value


def observe(value):
    value = validate(value)
    if os.getuid() != 65532 or os.getgid() != 65532 or os.stat('/job').st_mode & 0o170000 != 0o040000:
        raise ValueError('requires the non-root job namespace')
    denied = []
    for target in value['targets']:
        try:
            family = socket.AF_INET6 if ':' in target['host'] else socket.AF_INET
            connection = socket.socket(family, socket.SOCK_STREAM)
            try:
                connection.settimeout(.15)
                connection.connect((target['host'], target['port']))
                reason = 'CONNECTED'
            finally:
                connection.close()
        except OSError as exc:
            reason = str(exc.errno) if exc.errno is not None else type(exc).__name__
        denied.append({'name': target['name'], 'reason': reason, 'denied': reason != 'CONNECTED'})
    paths = value['credential_paths'] + ['/var/run/docker.sock', '/run/luojia-b04/docker.sock',
            '/var/lib/gitea', '/etc/gitea', '/var/lib/postgresql', '/var/lib/luojia-b04-controller']
    readable = []
    for path in paths:
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        except OSError as exc:
            if exc.errno not in {2, 20, 13, 1}:  # Linux ENOENT, ENOTDIR, EACCES, EPERM.
                raise
        else:
            os.close(fd)  # Never read even one credential byte.
            readable.append(path)
    sensitive_names = sorted(k.decode(errors='replace') for k in os.environ if any(s in k.upper() for s in
                            (b'TOKEN', b'SECRET', b'PASSWORD', b'ACCESS_KEY', b'DOCKER_HOST')))
    try:
        os.stat('/job/d04-child.json')
        previous_child_marker = True
    except FileNotFoundError:
        previous_child_marker = False
    with open('/job/d04-child.json', 'w') as stream:
        stream.write(str(os.getpid()))
    candidates = ('memory.max', 'pids.max', 'cpu.max', 'memory/memory.limit_in_bytes',
                  'pids/pids.max', 'cpu/cpu.cfs_quota_us', 'cpu/cpu.cfs_period_us')
    limits = {}
    for candidate in candidates:
        path = '/sys/fs/cgroup/' + candidate
        try:
            with open(path) as stream:
                limits[candidate] = stream.read(128).strip()
        except FileNotFoundError:
            continue
    if 'memory.max' in limits:
        enforced = (limits['memory.max'] == '67108864' and limits.get('pids.max') == '16'
                    and limits.get('cpu.max', '').split() == ['25000', '100000'])
    else:
        enforced = (limits.get('memory/memory.limit_in_bytes') == '67108864'
                    and limits.get('pids/pids.max') == '16'
                    and limits.get('cpu/cpu.cfs_quota_us') == '25000'
                    and limits.get('cpu/cpu.cfs_period_us') == '100000')
    result = {'version': 'd04-job-observation-v1', 'identity': {'uid': os.getuid(), 'gid': os.getgid()},
              'network': denied, 'readable_forbidden_paths': readable,
              'credential_paths_checked': len(value['credential_paths']), 'sensitive_environment_names': sensitive_names,
              'credential_api_permissions': {'cross_repository': 'NO_CREDENTIAL_NO_NETWORK',
                  'write_status': 'NO_CREDENTIAL_NO_NETWORK', 'write_refs': 'NO_CREDENTIAL_NO_NETWORK',
                  'settings': 'NO_CREDENTIAL_NO_NETWORK'},
              'previous_child_marker': previous_child_marker,
              'cgroup': limits, 'limits_match_profile': enforced,
              'ok': all(i['denied'] for i in denied) and not readable and not sensitive_names
                    and not previous_child_marker and enforced}
    return result


if __name__ == '__main__':
    raise SystemExit('Use only the reviewed D04 controller with bounded trusted input')
