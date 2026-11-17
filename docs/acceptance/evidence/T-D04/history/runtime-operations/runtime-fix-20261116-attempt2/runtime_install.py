import fcntl
import hashlib
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time

TASK = Path('/opt/luojia/d04-review-20261115')
WORK = TASK / 'runtime-fix-20261116-attempt2'
FIRST = TASK / 'runtime-fix-20261116'
TARGET = Path('/opt/luojia/b04-demo/infra/runner')
FILES = ('setup_runtime.py', 'runtime_network.py', 'restart_probe.py',
         'runtime/daemon.json', 'runtime/luojia-b04-docker.service')
report = {'result': 'FAIL', 'started_at_epoch': time.time(),
          'commands': [], 'rollback': [
          'systemctl stop luojia-b04-docker.service',
          '/home/herspacefly/luojia-venv/bin/python /opt/luojia/b04-demo/infra/runner/runtime_network.py rollback',
          'Keep daemon stopped; never restart with the legacy bridge=none configuration.'],
          'platform_network_recovery': 'NOT_RUN_IN_THIS_STEP'}
safe_work = False
mutation_started = False

def save():
    if not safe_work:
        return
    temporary = WORK / 'install-result.tmp'
    temporary.write_text(json.dumps(report, indent=2) + '\n')
    temporary.chmod(0o600)
    os.replace(temporary, WORK / 'install-result.json')

def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run(argv, timeout=12):
    item = {'argv': argv, 'started_at_epoch': time.time()}
    report['commands'].append(item)
    p = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                       env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LANG': 'C'})
    item.update(returncode=p.returncode, finished_at_epoch=time.time())
    require(p.returncode == 0, 'command failed: ' + argv[0])
    return p.stdout.strip()

def rootsafe(path, private=False):
    require(path.is_absolute() and not path.is_symlink()
            and all(not part.is_symlink() for part in path.parents), 'linked target refused')
    info = path.stat()
    require(info.st_uid == 0 and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and not info.st_mode & (0o077 if private else 0o022), 'foreign file owner/mode')

def unchanged_target(name):
    path = TARGET / name
    previous = manifest['previous_sha256'][name]
    if previous is None:
        require(not os.path.lexists(path), 'unknown target already exists')
    else:
        rootsafe(path)
        require(sha(path) == previous, 'parallel B04 change ' + name)

def service_identity():
    fields = dict(line.split('=', 1) for line in run(['systemctl', 'show', 'luojia-b04-docker.service',
        '--property=MainPID', '--property=FragmentPath', '--property=DropInPaths']).splitlines())
    require(fields['FragmentPath'] == '/etc/systemd/system/luojia-b04-docker.service'
            and fields['DropInPaths'] == '' and fields['MainPID'].isdigit(), 'unknown service fragment/override')
    pid = int(fields['MainPID'])
    if pid:
        argv = Path('/proc', str(pid), 'cmdline').read_bytes().rstrip(b'\0').split(b'\0')
        require(argv == [b'/usr/bin/dockerd', b'--config-file=/opt/luojia/b04-demo/infra/runner/runtime/daemon.json',
                         b'--containerd-plugins-namespace=luojia-b04-plugins'], 'foreign service process')
    return fields

try:
    require(os.geteuid() == 0 and not (WORK / 'backup').exists(), 'root and fresh backup required')
    require(WORK.resolve() == WORK and WORK.stat().st_uid == 0 and not WORK.stat().st_mode & 0o077,
            'private task work directory required')
    safe_work = True
    rootsafe(WORK / 'install-manifest.json', private=True)
    manifest = json.loads((WORK / 'install-manifest.json').read_text())
    require(re.fullmatch('[0-9a-f]{40}', manifest['source_commit']), 'exact source SHA required')
    STAGE = TASK / ('source-' + manifest['source_commit'])
    require(STAGE.resolve() == STAGE and STAGE.stat().st_uid == 0 and not STAGE.stat().st_mode & 0o077,
            'private source directory required')
    report.update(source_commit=manifest['source_commit'], source_sha256=manifest['source_sha256'])
    required = {'infra/runner/' + name for name in FILES}
    required.update('infra/runner/' + name for name in ('demo.py', 'lifecycle.py', 'admission.py', 'manage.py'))
    required.add('tests/integration/ci_isolation/platform_bridge_recovery.py')
    require(required <= set(manifest['source_sha256']), 'stage dependency coverage incomplete')
    for name, expected in manifest['source_sha256'].items():
        require(not Path(name).is_absolute() and '..' not in Path(name).parts
                and re.fullmatch('[0-9a-f]{64}', expected), 'invalid manifest path/hash')
        path = STAGE / name
        rootsafe(path)
        require(sha(path) == expected, 'stage source mismatch ' + name)
    # All stage dependencies are verified before executing their module bodies.
    sys.path.insert(0, str(STAGE / 'infra/runner'))
    import restart_probe
    import setup_runtime
    for name in FILES:
        unchanged_target(name)
    unit = Path('/etc/systemd/system/luojia-b04-docker.service')
    rootsafe(unit)
    require(sha(unit) == manifest['installed_unit_previous_sha256'], 'installed unit changed')
    setup_runtime.validate_runtime_configuration(json.loads((STAGE / 'infra/runner/runtime/daemon.json').read_text()))
    setup_runtime.validate_runtime_service((STAGE / 'infra/runner/runtime/luojia-b04-docker.service').read_text())
    run(['/usr/bin/dockerd', '--validate', '--containerd-plugins-namespace=luojia-b04-plugins',
         '--config-file=' + str(STAGE / 'infra/runner/runtime/daemon.json')])
    fd = os.open('/run/luojia-b04/controller.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(fd)
        require(info.st_uid == 0 and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and not info.st_mode & 0o077, 'unsafe controller lock')
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for name in FILES:
            unchanged_target(name)
        require(sha(unit) == manifest['installed_unit_previous_sha256'], 'installed unit drift')
        report['service_before'] = service_identity()
        report['network_before'] = restart_probe.collect_network_snapshot()
        require(not any(link.get('ifname') == 'lj-b04-ci' for link in report['network_before']['links']), 'bridge already exists')
        candidate = ipaddress.ip_network('198.18.255.252/30')
        report['daemon_preflight'] = {}
        for label, socket, expected in [('platform', 'unix:///var/run/docker.sock', '3cfffb26-4dac-4ead-a194-f1f7d8f6297e'),
            ('execution', 'unix:///run/luojia-b04/docker.sock', '8c298ed1-2c1c-4681-80df-0564c5a3e3ad')]:
            base = ['docker', '--host', socket]
            if label == 'execution':
                state = service_identity()
                require(state['MainPID'] == '0', 'offline resume requires stopped private daemon')
                require(run(['systemctl', 'show', 'luojia-b04-docker.service', '--property=ActiveState', '--value']) == 'inactive', 'private daemon active')
                require(not any('/run/luojia-b04/docker.sock' in line.split() for line in run(['ss', '-H', '-xl']).splitlines()), 'private socket listening')
                require(not run(['ctr', '--address', '/run/luojia-b04/containerd.sock', '--namespace', 'luojia-b04', 'containers', 'list', '--quiet']), 'private containerd residue')
                rootsafe(FIRST / 'offline-state.json', private=True)
                offline = json.loads((FIRST / 'offline-state.json').read_text())
                db = Path(offline['private_db']['path'])
                require(db == Path('/var/lib/luojia-b04/network/files/local-kv.db'), 'wrong network DB')
                rootsafe(db)
                report['offline_database_directory_chain'] = []
                for directory in (db.parent, *db.parent.parents):
                    metadata = directory.lstat()
                    require(not directory.is_symlink() and stat.S_ISDIR(metadata.st_mode)
                        and metadata.st_uid == 0 and not metadata.st_mode & 0o022, 'network database directory writable/foreign')
                    report['offline_database_directory_chain'].append({'path': str(directory), 'uid': metadata.st_uid,
                        'gid': metadata.st_gid, 'mode': oct(stat.S_IMODE(metadata.st_mode))})
                dbfd = os.open(db, os.O_RDONLY | os.O_NOFOLLOW)
                try:
                    fcntl.flock(dbfd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    initial_stat = os.fstat(dbfd)
                    raw_db = bytearray()
                    while True:
                        piece = os.read(dbfd, 65536)
                        if not piece: break
                        raw_db.extend(piece)
                    final_stat = os.fstat(dbfd)
                    identity = lambda st: (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_uid)
                    require(identity(initial_stat) == identity(final_stat)
                        and hashlib.sha256(raw_db).hexdigest() == offline['private_db']['sha256'], 'network database changed while observed')
                    report['offline_database_current'] = {'device': final_stat.st_dev, 'inode': final_stat.st_ino,
                        'size': final_stat.st_size, 'mtime_ns': final_stat.st_mtime_ns, 'ctime_ns': final_stat.st_ctime_ns,
                        'sha256': hashlib.sha256(raw_db).hexdigest(), 'exclusive_flock_obtained': True}
                finally:
                    os.close(dbfd)
                require(sha(db) == offline['private_db']['sha256']
                    and db.stat().st_mtime == offline['private_db']['mtime_epoch']
                    and db.stat().st_ctime == offline['private_db']['ctime_epoch'], 'offline network DB changed')
                rootsafe(FIRST / 'failed-install-result.json', private=True)
                original = json.loads((FIRST / 'failed-install-result.json').read_text())
                stop = min(item['started_at_epoch'] for item in original['commands'] if item['argv'][:2] == ['systemctl', 'stop'])
                query = min(item['started_at_epoch'] for item in original['commands']
                    if item['argv'][:5] == ['docker', '--host', socket, 'network', 'inspect'])
                require(db.stat().st_mtime < query and db.stat().st_ctime < query, 'DB changed after last live view')
                previous = original['daemon_preflight']['execution']
                require(previous == offline['last_live'] and previous['id'] == expected
                    and previous['socket'] == socket and {item['Name'] for item in previous['networks']} == {'host', 'none'}
                    and all(not (item.get('IPAM', {}).get('Config') or []) and not item.get('Containers') for item in previous['networks']), 'offline private network provenance mismatch')
                report['daemon_preflight'][label] = {**previous, 'mode': 'LAST_LIVE_SAME_UNCHANGED_DATABASE_WHILE_STOPPED',
                    'database': offline['private_db'], 'original_source_commit': original['source_commit'], 'original_network_query_epoch': query, 'original_stop_epoch': stop}
                continue
            data = json.loads(run(base + ['info', '--format', '{{json .}}']))
            require(data['ID'] == expected, 'foreign daemon')
            identifiers = run(base + ['network', 'ls', '-q']).split()
            networks = json.loads(run(base + ['network', 'inspect', *identifiers]))
            for network in networks:
                for config in network.get('IPAM', {}).get('Config') or []:
                    prefix = ipaddress.ip_network(config['Subnet'])
                    require(prefix.version != 4 or not prefix.overlaps(candidate), 'IPAM conflict')
            if label == 'execution':
                require(data['DockerRootDir'] == '/var/lib/luojia-b04' and data['Containerd'] == {
                    'Address': '/run/luojia-b04/containerd.sock', 'Namespaces': {
                    'Containers': 'luojia-b04', 'Plugins': 'luojia-b04-plugins'}}, 'foreign execution runtime')
                require(not run(base + ['ps', '-aq']), 'active/residual private jobs')
            report['daemon_preflight'][label] = {'id': data['ID'], 'socket': socket, 'networks': networks}
        report['phase'] = 'preflight_passed'
        save()
        mutation_started = True
        run(['systemctl', 'stop', 'luojia-b04-docker.service'], timeout=40)
        backup = WORK / 'backup'
        backup.mkdir(mode=0o700)
        for name in FILES:
            unchanged_target(name)
            target = TARGET / name
            if target.exists():
                saved = backup / name
                saved.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
                shutil.copyfile(target, saved)
                saved.chmod(0o600)
                require(sha(saved) == manifest['previous_sha256'][name], 'backup source drift')
            temporary = target.with_name(target.name + '.d04-new')
            with open(temporary, 'xb') as stream:
                stream.write((STAGE / 'infra/runner' / name).read_bytes())
            temporary.chmod(0o644)
            os.replace(temporary, target)
        old_receipt = setup_runtime.network.RECEIPT
        rootsafe(old_receipt, private=True)
        old = json.loads(old_receipt.read_text())
        rootsafe(FIRST / 'partial-rescue.json', private=True)
        rescue = json.loads((FIRST / 'partial-rescue.json').read_text())
        require(rescue['result'] == 'PASS' and rescue['differences'] == [] and old == rescue['rollback'], 'old rollback receipt no longer matches verified rescue')
        require(old['phase'] == 'rolled_back' and old['source_sha256'] == manifest['previous_sha256']['runtime_network.py'], 'old source receipt not safely rolled back')
        require(not any(link.get('ifname') == 'lj-b04-ci' for link in restart_probe.collect_network_snapshot()['links']), 'private bridge appeared')
        report['archived_previous_receipt_sha256'] = sha(old_receipt)
        require(not os.path.lexists(WORK / 'previous-rolledback-bridge.json'), 'archive already exists')
        os.rename(old_receipt, WORK / 'previous-rolledback-bridge.json')
        network = setup_runtime.network.RuntimeNetwork()
        report['bridge_receipt'] = network.ensure()
        setup_runtime.install_runtime_unit(TARGET / 'runtime/luojia-b04-docker.service', unit)
        run(['systemctl', 'daemon-reload'])
        report['phase'] = 'configured_private_daemon_stopped'
        save()
    finally:
        os.close(fd)
    # Release job mutex before the dependent automatic recovery takes it.
    report['setup'] = json.loads(run(['/home/herspacefly/luojia-venv/bin/python',
        str(TARGET / 'setup_runtime.py')], timeout=60))
    report['automatic_recovery_unit'] = restart_probe.wait_for_automatic_recovery()
    report['effective_unit'] = run(['systemctl', 'show', 'luojia-b04-docker.service',
        '--property=ExecStart', '--property=ExecStartPre', '--property=ActiveState'])
    report['installed_unit_sha256'] = sha(unit)
    require(sha(unit) == sha(TARGET / 'runtime/luojia-b04-docker.service'), 'installed unit bytes drift')
    fd = os.open('/run/luojia-b04/controller.lock', os.O_RDWR | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        report['service_after'] = service_identity()
        spec = importlib.util.spec_from_file_location('d04_restoration_guard',
            STAGE / 'tests/integration/ci_isolation/platform_bridge_recovery.py')
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        actual_guard = guard.observe()
        require(len(actual_guard['private_networks']) == 3 and
            {item['Name'] for item in actual_guard['private_networks']} == {'bridge', 'host', 'none'}, 'unexpected private network metadata')
        report['actual_private_networks'] = actual_guard['private_networks']
        report['actual_private_runtime'] = actual_guard['private_identity']
        report['network_after'] = restart_probe.collect_network_snapshot()
        stripped = json.loads(json.dumps(report['network_after']))
        for key in ('links', 'addresses'):
            stripped[key] = [item for item in stripped[key] if item.get('ifname') != 'lj-b04-ci']
        for key in ('routes', 'ipv6_routes'):
            stripped[key] = [item for item in stripped[key] if item.get('dev') != 'lj-b04-ci']
        report['unexpected_network_differences'] = restart_probe.network_diff(report['network_before'], stripped)
        require(not report['unexpected_network_differences'], 'unexpected host/platform state change; preserve scene')
    finally:
        os.close(fd)
    report['result'], report['phase'] = 'PASS', 'private_runtime_installed'
except Exception as error:
    report['error'] = type(error).__name__ + ': ' + str(error)
    if mutation_started:
        try:
            service_identity()
            allowed = {manifest['installed_unit_previous_sha256'],
                       manifest['source_sha256']['infra/runner/runtime/luojia-b04-docker.service']}
            require(sha(Path('/etc/systemd/system/luojia-b04-docker.service')) in allowed, 'changed unit; stop refused')
            run(['systemctl', 'stop', 'luojia-b04-docker.service'], timeout=40)
            report['failure_private_runtime_stopped'] = True
        except Exception as stop_error:
            report['failure_stop_refused'] = type(stop_error).__name__ + ': ' + str(stop_error)
    raise
finally:
    report['finished_at_epoch'] = time.time()
    save()
