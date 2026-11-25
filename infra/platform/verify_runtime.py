#!/usr/bin/env python3
"""Opt-in controlled deployment probe; synthetic data only, no uploaded code."""
import json
import argparse
import secrets
import hashlib
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
# Load the operator from this file location, independent of the working directory.
import importlib.util
spec = importlib.util.spec_from_file_location('b02_operator', Path(__file__).with_name('manage.py'))
operator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(operator)


def db(sql, role='postgres', database='postgres', expect=True):
    if role not in ('postgres', 'gitea', 'integration') or database not in ('postgres', 'gitea', 'integration'):
        raise operator.Refused('invalid fixed probe database/role')
    if role == 'postgres':
        command = ['exec', '-T', 'postgres', 'psql', '-U', role, '-d', database, '-XAt', '-v', 'ON_ERROR_STOP=1']
    else:
        # Fixed operator-authored shell, never interpolate content from a repository.
        script = 'export LC_ALL=C PGPASSWORD="$(cat /run/secrets/' + role + '_db_password)"; exec psql -h 127.0.0.1 -U ' + role + ' -d ' + database + ' -XAt -v ON_ERROR_STOP=1'
        command = ['exec', '-T', 'postgres', 'sh', '-ec', script]
    result = operator.compose(command, input=sql, timeout=30)
    if expect and result.returncode:
        raise operator.Refused('DB probe outcome mismatch (SQL/credentials/output withheld)')
    if not expect:
        require_db_denial(result, 'permission denied for database "' + database + '"')
    return result.stdout.strip()


def require_db_denial(result, diagnostic):
    # psql exit 2 means a failed connection. Engine/exec errors and other server
    # failures cannot establish the expected authentication/authorization denial.
    if result.returncode != 2 or not any(
            line.rstrip().endswith('FATAL:  ' + diagnostic)
            for line in result.stderr.splitlines()):
        raise operator.Refused('expected PostgreSQL denial not established (raw output withheld)')



def expected_mounts(service, project):
    """Exact persistent/config/secret mounts for the closed maintenance profile."""
    volume_targets = {
        'postgres': {'postgres_data': '/var/lib/postgresql/data'},
        'gitea': {'gitea_data': '/var/lib/gitea', 'gitea_config': '/etc/gitea'},
        'caddy': {'caddy_data': '/data', 'caddy_config': '/config'},
    }
    mounts = {target: {'type': 'volume', 'name': project + '_' + name, 'rw': True}
              for name, target in volume_targets[service].items()}
    bindings = {'postgres': {'/docker-entrypoint-initdb.d/10-luojia.sh': operator.ROOT / 'postgres-init.sh'},
                'gitea': {'/etc/gitea/app.ini': operator.LOCAL / 'app.ini'},
                'caddy': {'/etc/caddy/Caddyfile': operator.ROOT / 'Caddyfile'}}[service]
    secret_names = {'postgres': ('postgres_admin_password', 'gitea_db_password', 'integration_db_password'),
                    'gitea': ('gitea_secret_key', 'gitea_internal_token', 'oauth2_jwt_secret',
                               'lfs_jwt_secret'), 'caddy': ()}[service]
    bindings.update({'/run/secrets/' + name: operator.LOCAL / 'secrets' / name for name in secret_names})
    mounts.update({target: {'type': 'bind', 'source': str(source.resolve()), 'rw': False}
                   for target, source in bindings.items()})
    return mounts


def verify_owned_resources(project):
    volume_names = {project + '_' + name: name for name in
                    ('postgres_data', 'gitea_data', 'gitea_config', 'caddy_data', 'caddy_config')}
    result = operator.run(['docker', 'volume', 'inspect', *volume_names])
    if result.returncode:
        raise operator.Refused('cannot verify effective persistent volume ownership')
    volumes = json.loads(result.stdout)
    if len(volumes) != len(volume_names) or {item['Name'] for item in volumes} != set(volume_names):
        raise operator.Refused('persistent volume inventory incomplete or duplicated')
    for volume in volumes:
        labels = volume.get('Labels') or {}
        if (labels.get('com.docker.compose.project') != project
                or labels.get('com.docker.compose.volume') != volume_names[volume['Name']]
                or volume.get('Driver') != 'local' or volume.get('Options')):
            raise operator.Refused('persistent volume belongs to another project or uses host driver options')
    network_names = {project + '_' + name: name for name in ('ingress', 'edge', 'data')}
    result = operator.run(['docker', 'network', 'inspect', *network_names])
    if result.returncode:
        raise operator.Refused('cannot verify effective network ownership')
    networks = json.loads(result.stdout)
    if len(networks) != len(network_names) or {item['Name'] for item in networks} != set(network_names):
        raise operator.Refused('network inventory incomplete or duplicated')
    for network in networks:
        name = network_names[network['Name']]
        labels = network.get('Labels') or {}
        if (labels.get('com.docker.compose.project') != project
                or labels.get('com.docker.compose.network') != name or network.get('Driver') != 'bridge'
                or network.get('Internal') is not (name != 'ingress')):
            raise operator.Refused('effective network ownership or isolation differs from the closed profile')


def verify_mounts(container, service, project):
    expected = expected_mounts(service, project)
    mounts = container.get('Mounts', [])
    if len(mounts) != len(expected) or {item['Destination'] for item in mounts} != set(expected):
        raise operator.Refused('effective mount destinations incomplete, duplicated or outside the closed profile')
    summary = []
    for mount in mounts:
        target = mount['Destination']
        wanted = expected[target]
        if mount.get('Type') != wanted['type'] or mount.get('RW') is not wanted['rw']:
            raise operator.Refused('effective mount type or write permission changed')
        item = {'target': target, 'type': wanted['type'], 'read_only': not wanted['rw']}
        if wanted['type'] == 'volume':
            if mount.get('Name') != wanted['name'] or mount.get('Driver') != 'local':
                raise operator.Refused('effective mount uses another persistent volume')
            item['owned_volume'] = wanted['name']
        else:
            source = mount.get('Source', '')
            if source != wanted['source']:
                # Desktop can translate a reviewed WSL file bind into a daemon
                # transport path. Accept only that exact transport format AND
                # identical mounted bytes; never accept an arbitrary host path.
                if not re.fullmatch(r'/run/desktop/mnt/host/wsl/docker-desktop-bind-mounts/[^/]+/[0-9a-f]{64}', source):
                    raise operator.Refused('effective host bind source is outside the reviewed workspace')
                digest = hashlib.sha256(Path(wanted['source']).read_bytes()).hexdigest()
                result = operator.compose(['exec', '-T', service, 'sha256sum', '--', target])
                if result.returncode or result.stdout.split()[:1] != [digest]:
                    raise operator.Refused('Desktop translated mount does not contain the reviewed configuration bytes')
                item['source_check'] = 'verified Desktop file transport; digest not exported'
            else:
                item['source_check'] = 'exact reviewed workspace file'
        summary.append(item)
    expected_tmpfs = {'postgres': {'/tmp': 'size=64m,mode=1777', '/var/run/postgresql': 'size=16m,mode=1777'},
                      'gitea': {'/tmp': 'size=256m,mode=1777'}, 'caddy': {'/tmp': 'size=32m,mode=1777'}}[service]
    if container['HostConfig'].get('Tmpfs') != expected_tmpfs:
        raise operator.Refused('effective temporary mounts differ from bounded profile')
    return summary


def inspect_runtime():
    """Read effective Engine configuration without exporting environment/secrets."""
    project = operator.settings()['COMPOSE_PROJECT_NAME']
    result = operator.compose(['ps', '--all', '-q'])
    ids = result.stdout.split()
    if result.returncode or len(ids) != 3:
        raise operator.Refused('expected exactly three task-owned containers')
    result = operator.run(['docker', 'inspect', *ids])
    if result.returncode:
        raise operator.Refused('cannot inspect effective container configuration')
    summary = {}
    refs = operator.image_refs(operator.load_lock())
    memberships = {'postgres': {'data'}, 'gitea': {'edge', 'data'}, 'caddy': {'ingress', 'edge'}}
    containers = json.loads(result.stdout)
    verify_owned_resources(project)
    for container in containers:
        config, host = container['Config'], container['HostConfig']
        labels = config['Labels']
        service = labels.get('com.docker.compose.service')
        if labels.get('com.docker.compose.project') != project or service not in refs or service in summary:
            raise operator.Refused('unexpected or foreign runtime container')
        if config['Image'] != refs[service] or container['State'].get('Health', {}).get('Status') != 'healthy':
            raise operator.Refused('runtime image/health mismatch')
        if (not host.get('ReadonlyRootfs') or host.get('Privileged') or host.get('CapDrop') != ['ALL']
                or host.get('CapAdd') or 'no-new-privileges:true' not in host.get('SecurityOpt', [])):
            raise operator.Refused('effective container privilege differs from closed profile')
        limits = {'postgres': (1024**3, 10**9, 128), 'gitea': (2 * 1024**3, 2 * 10**9, 256),
                  'caddy': (256 * 1024**2, 500000000, 64)}[service]
        if any(not 0 < host.get(key, 0) <= maximum
               for key, maximum in zip(('Memory', 'NanoCpus', 'PidsLimit'), limits)):
            raise operator.Refused('effective runtime resource limit missing or excessive')
        if service != 'caddy' and config.get('User') != '1000:1000':
            raise operator.Refused('effective service user changed')
        if (host.get('PidMode') or host.get('UTSMode') or host.get('IpcMode') not in ('private', '')
                or host.get('Devices') or host.get('VolumesFrom')):
            raise operator.Refused('effective container shares namespaces, devices or foreign volumes')
        mounts = verify_mounts(container, service, project)
        networks = container['NetworkSettings']['Networks']
        if set(networks) != {project + '_' + name for name in memberships[service]}:
            raise operator.Refused('effective runtime network membership changed')
        published = {port: bindings for port, bindings in container['NetworkSettings']['Ports'].items() if bindings}
        expected = {'8443/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '8443'}]} if service == 'caddy' else {}
        if published != expected:
            raise operator.Refused('effective published ports differ from loopback HTTPS only')
        summary[service] = {'image': config['Image'], 'health': 'healthy', 'user': config.get('User', ''),
                            'read_only': True, 'cap_drop': host['CapDrop'], 'security_opt': host['SecurityOpt'],
                            'memory_bytes': host['Memory'], 'nano_cpus': host['NanoCpus'], 'pids_limit': host['PidsLimit'],
                            'networks': sorted(memberships[service]), 'published_ports': published, 'mounts': mounts,
                            'owned_volumes_and_networks_verified': True}
    if set(summary) != set(refs):
        raise operator.Refused('runtime service coverage incomplete')
    return summary


def main(report_path=None):
    report = {'kind': 'deployment', 'checked_at': datetime.now(timezone.utc).isoformat(),
              'result': 'BLOCKED', 'checks': [], 'limitations': [
        'Maintenance SSH disabled; disposable SSH transport/auth separately recorded in ssh.json; clone/push NOT_RUN',
        'No scanner/CI/isolation/recovery acceptance or human independent review',
        'Tests only own synthetic rows/files; not a B06 backup/blank restore test']}
    marker = 'b02_' + secrets.token_hex(12)
    created_db = False
    created_file = False
    try:
        operator.require_engine()
        report['result'] = 'FAIL'
        operator.verify()
        report['checks'].append('HTTPS version/health, certificate and closed ingress')
        report['effective_runtime'] = inspect_runtime()
        report['checks'].append('effective Engine image/health/privileges/resources, exact mounts, owned volumes/network isolation and loopback ports')
        roles = db("SELECT rolname || ':' || rolsuper || ':' || rolcreatedb || ':' || rolcreaterole FROM pg_roles WHERE rolname IN ('gitea','integration') ORDER BY rolname;")
        if roles.splitlines() != ['gitea:false:false:false', 'integration:false:false:false']:
            raise operator.Refused('service roles have incorrect privileges')
        for role in ('gitea', 'integration'):
            if db('SELECT current_user;', role, role) != role:
                raise operator.Refused('service DB authentication failed')
        db('SELECT 1;', 'gitea', 'integration', expect=False)
        db('SELECT 1;', 'integration', 'gitea', expect=False)
        bad = operator.compose(['exec', '-T', 'postgres', 'sh', '-ec',
                                'LC_ALL=C PGPASSWORD=deliberately_wrong psql -h 127.0.0.1 -U gitea -d gitea -c "SELECT 1"'], timeout=30)
        require_db_denial(bad, 'password authentication failed for user "gitea"')
        for role in ('gitea', 'integration'):
            if db('SELECT current_user;', role, role) != role:
                raise operator.Refused('service DB unavailable after negative probes')
        report['checks'].append('independent least-privilege DB identities, cross-DB and wrong-password rejection')
        # Unique table prevents collisions with C migrations or user records.
        created_db = True
        db('BEGIN; CREATE TABLE ' + marker + '(value text NOT NULL); INSERT INTO ' + marker + " VALUES ('" + marker + "'); COMMIT;", 'integration', 'integration')
        created_file = True
        result = operator.compose(['exec', '-T', 'gitea', 'sh', '-ec',
                                  'umask 077; printf %s ' + marker + ' > /var/lib/gitea/' + marker])
        if result.returncode:
            raise operator.Refused('Gitea volume synthetic marker write failed')
        operator.successful(['down', '--timeout', '30'])
        operator.successful(['up', '-d', '--wait', '--wait-timeout', '180'], timeout=240)
        operator.verify()
        if db('SELECT value FROM ' + marker + ';', 'integration', 'integration') != marker:
            raise operator.Refused('DB marker lost across down/up')
        result = operator.compose(['exec', '-T', 'gitea', 'cat', '/var/lib/gitea/' + marker])
        if result.returncode or result.stdout != marker:
            raise operator.Refused('Gitea marker lost across down/up')
        report['checks'].append('own synthetic DB row and Gitea volume marker preserved across down/up')
        report['result'] = 'PASS'
    except (operator.Refused, ValueError, OSError, operator.configparser.Error) as e:
        report['reason'] = str(e) if isinstance(e, operator.Refused) else type(e).__name__
    finally:
        if created_db:
            try:
                db('DROP TABLE IF EXISTS ' + marker + ';', 'integration', 'integration')
            except (operator.Refused, OSError, ValueError, operator.configparser.Error):
                report['result'] = 'FAIL'
                report['cleanup'] = 'own synthetic DB table retained: ' + marker
        if created_file:
            try:
                result = operator.compose(['exec', '-T', 'gitea', 'rm', '-f', '/var/lib/gitea/' + marker])
                if result.returncode:
                    raise operator.Refused('marker cleanup failed')
            except (operator.Refused, OSError, ValueError, operator.configparser.Error):
                report['result'] = 'FAIL'
                report['cleanup_file'] = '/var/lib/gitea/' + marker
    if report_path:
        Path(report_path).write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    sys.exit(main(parser.parse_args().report))
