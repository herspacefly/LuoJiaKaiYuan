#!/usr/bin/env python3
"""Install only the task-owned runtime, never touch the platform daemon."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parent
DATA = Path('/var/lib/luojia-b04')
DISK = Path('/var/lib/luojia-b04.ext4')
SOCKET = 'unix:///run/luojia-b04/docker.sock'


def run(args, timeout=120):
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                            env={'PATH': '/usr/sbin:/usr/bin:/sbin:/bin'})
    if result.returncode:
        raise RuntimeError('runtime setup failed: ' + args[0] + ' ' + result.stderr[-1200:])
    return result.stdout.strip()


def verify_mount():
    facts = json.loads(run(['findmnt', '-J', '--mountpoint', str(DATA),
                           '-o', 'TARGET,SOURCE,FSTYPE,OPTIONS']))['filesystems']
    if len(facts) != 1:
        raise RuntimeError('runtime must have exactly one dedicated filesystem')
    mount = facts[0]
    if (mount['target'] != str(DATA) or mount['fstype'] != 'ext4'
            or not {'nodev', 'nosuid'} <= set(mount['options'].split(','))
            or not mount['source'].startswith('/dev/loop')):
        raise RuntimeError('foreign or unsafe runtime mount')
    backing = run(['losetup', '--noheadings', '--output', 'BACK-FILE', mount['source']])
    if backing != str(DISK):
        raise RuntimeError('runtime mount has a foreign backing file')


def validate_runtime_configuration(configuration):
    expected = {'hosts': [SOCKET], 'data-root': str(DATA),
                'containerd': '/run/luojia-b04/containerd.sock',
                'containerd-namespace': 'luojia-b04',
                'exec-root': '/run/luojia-b04/exec', 'cgroup-parent': 'luojia-b04.slice',
                'bridge': 'none', 'iptables': False, 'ip6tables': False,
                'ip-forward': False, 'ip-masq': False}
    if any(configuration.get(key) != value for key, value in expected.items()):
        raise RuntimeError('private runtime configuration drift')


def validate_containerd_configuration(configuration):
    plugins = configuration.get('plugins', {})
    if (configuration.get('version') != 4
            or configuration.get('root') != '/var/lib/luojia-b04/containerd'
            or configuration.get('state') != '/run/luojia-b04/containerd-state'
            or plugins.get('io.containerd.server.v1.grpc', {}).get('address') != '/run/luojia-b04/containerd.sock'
            or plugins.get('io.containerd.server.v1.ttrpc', {}).get('address') != '/run/luojia-b04/containerd.sock.ttrpc'):
        raise RuntimeError('private containerd configuration drift')


def validate_runtime_service(service):
    # The installed Engine accepts the JSON namespace key but does not apply
    # it consistently. Use its explicit supported CLI option and verify info.
    required = ('ExecStart=/usr/bin/dockerd --config-file='
                '/opt/luojia/b04-demo/infra/runner/runtime/daemon.json '
                '--containerd-plugins-namespace=luojia-b04-plugins')
    if required not in service.splitlines():
        raise RuntimeError('private plugin namespace CLI option missing')


def main():
    if os.geteuid() != 0 or ROOT != Path('/opt/luojia/b04-demo/infra/runner'):
        raise RuntimeError('install the reviewed bundle at /opt/luojia/b04-demo; requires root')
    validate_runtime_configuration(json.loads((ROOT / 'runtime/daemon.json').read_text()))
    validate_runtime_service((ROOT / 'runtime/luojia-b04-docker.service').read_text())
    run(['/usr/bin/dockerd', '--validate', '--containerd-plugins-namespace=luojia-b04-plugins',
         '--config-file=' + str(ROOT / 'runtime/daemon.json')])
    containerd_config = ROOT / 'runtime/containerd.toml'
    validate_containerd_configuration(tomllib.loads(containerd_config.read_text()))
    # Validate the binary's effective configuration, not just TOML syntax:
    # containerd 4 moved listener addresses into server plugin sections.
    validate_containerd_configuration(tomllib.loads(run([
        '/usr/bin/containerd', '--config', str(containerd_config), 'config', 'dump'])))
    if DATA.is_symlink() or DISK.is_symlink():
        raise RuntimeError('task runtime path is a symlink')
    DATA.mkdir(mode=0o700, exist_ok=True)
    if not os.path.ismount(DATA) and any(DATA.iterdir()):
        raise RuntimeError('refusing to hide an existing nonempty runtime directory')
    if os.path.ismount(DATA):
        verify_mount()
    if not DISK.exists():
        if shutil.disk_usage('/var/lib').free < 12 * 1024**3:
            raise RuntimeError('reserve at least 10GiB for platform plus 2GiB runtime')
        with open(DISK, 'xb') as handle:
            handle.truncate(2 * 1024**3)
        DISK.chmod(0o600)
        run(['mkfs.ext4', '-q', '-F', str(DISK)])
    if (DISK.stat().st_size != 2 * 1024**3 or DISK.stat().st_uid != 0
            or not stat.S_ISREG(DISK.stat().st_mode) or DISK.stat().st_mode & 0o077
            or DISK.stat().st_nlink != 1):
        raise RuntimeError('unexpected runtime filesystem owner or capacity')
    # Explicit files, no glob/prune/deletion, no overwrite of foreign services.
    for source in (ROOT / 'runtime').iterdir():
        if source.suffix in {'.json', '.toml'}:
            continue
        target = Path('/etc/systemd/system') / source.name
        if target.exists() and target.read_bytes() != source.read_bytes():
            raise RuntimeError('existing unit differs: review before replacement ' + source.name)
        if not target.exists():
            target.write_bytes(source.read_bytes())
            target.chmod(0o644)
    run(['systemctl', 'daemon-reload'])
    run(['systemctl', 'enable', r'var-lib-luojia\x2db04.mount',
         'luojia-b04-docker.service', 'luojia-b04-containerd.service', 'luojia-b04-recover.service'])
    run(['systemctl', 'start', r'var-lib-luojia\x2db04.mount'])
    verify_mount()
    DATA.chmod(0o700)
    run(['systemctl', 'start', 'luojia-b04-docker.service'])
    info = json.loads(run(['docker', '--host', SOCKET, 'info', '--format', '{{json .}}']))
    if info['DockerRootDir'] != str(DATA) or info['CgroupDriver'] != 'systemd':
        raise RuntimeError('private runtime identity mismatch')
    if info.get('Containerd') != {
            'Address': '/run/luojia-b04/containerd.sock',
            'Namespaces': {'Containers': 'luojia-b04', 'Plugins': 'luojia-b04-plugins'}}:
        raise RuntimeError('runtime reused a foreign containerd address/namespace')
    print(json.dumps({'ready': True, 'daemon_id': info['ID'], 'data_root': info['DockerRootDir'],
                      'docker_version': info['ServerVersion'], 'socket': SOCKET,
                      'cgroup_driver': info['CgroupDriver'], 'containerd': info['Containerd'],
                      'disk_bytes': DISK.stat().st_size}))


if __name__ == '__main__':
    main()
