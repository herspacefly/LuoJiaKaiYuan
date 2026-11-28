"""Prepare private configuration and backups; does not change live proxy/templates.

Compatible with the existing ECS Python 3.6 control interpreter. Runtime Python
is provided exclusively by the isolated image. Never print configuration values.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--platform-dir', required=True)
    parser.add_argument('--deployment-dir', required=True)
    parser.add_argument('--image', required=True)
    args = parser.parse_args()
    platform = Path(args.platform_dir)
    deployment = Path(args.deployment_dir)
    deployment.mkdir(parents=True, exist_ok=True, mode=0o755)
    backup = deployment / 'backups' / time.strftime('before-pr47-pr48-%Y%m%dT%H%M%SZ', time.gmtime())
    backup.mkdir(parents=True, mode=0o700)
    backup.parent.chmod(0o700)
    paths = ['.local/office.Caddyfile', '.local/app.ini', 'gitea-custom/templates/custom/footer.tmpl']
    snapshot = {}
    for relative in paths:
        source = platform / relative
        target = backup / relative
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        shutil.copy2(str(source), str(target))
        target.chmod(0o600)
        snapshot[relative] = hashlib.sha256(source.read_bytes()).hexdigest()
    asset = platform / 'gitea-custom/public/assets/luojia-sync-fork.js'
    if asset.exists():
        shutil.copy2(str(asset), str(backup / 'luojia-sync-fork.js'))
    with (backup / 'gitea-db.dump').open('wb') as output:
        subprocess.run(['docker', 'exec', 'luojia-b02-a8a11e8d-postgres-1', 'pg_dump', '-U', 'postgres', '-Fc', 'gitea'], stdout=output, stderr=subprocess.DEVNULL, check=True)
    (backup / 'gitea-db.dump').chmod(0o600)
    config = deployment / 'config'
    state = deployment / 'state'
    socket = Path('/run/luojia-chat/repository-sync')
    for directory in [config, state]:
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chown(str(directory), 1000, 1000)
        directory.chmod(0o700)
    socket.mkdir(parents=True, exist_ok=True, mode=0o750)
    os.chown(str(socket), 1000, 991)
    socket.chmod(0o750)
    shutil.copy2(str(platform / '.local/ca.crt'), str(config / 'platform-ca.crt'))
    values = {'public_origin': 'https://121.199.46.119:18443',
              'gitea_origin': 'https://121.199.46.119:18443',
              'ca_file': '/tmp/luojia-ca.pem', 'key_file': '/run/config/key',
              'state_dir': '/var/lib/luojia-sync/state', 'work_root': '/var/lib/luojia-sync/work',
              'command_timeout': 300, 'total_timeout': 1800, 'upstreams': {},
              'upstream_hosts': ['github.com', 'gitlab.com', 'codeberg.org']}
    if (config / 'config.json').exists():
        raise RuntimeError('Existing service configuration requires explicit upgrade, not replacement')
    (config / 'config.json').write_text(json.dumps(values, indent=2) + '\n')
    for path in config.iterdir():
        os.chown(str(path), 1000, 1000)
        path.chmod(0o600)
    env = ['REPOSITORY_SERVICES_IMAGE=' + args.image,
           'REPOSITORY_CONFIG_DIR=' + str(config),
           'REPOSITORY_STATE_DIR=' + str(state),
           'REPOSITORY_SOCKET_DIR=' + str(socket),
           'REPOSITORY_PROXY_GID=991']
    (deployment / 'deployment.env').write_text('\n'.join(env) + '\n')
    (deployment / 'deployment.env').chmod(0o600)
    (deployment / 'backup-path').write_text(str(backup) + '\n')
    (deployment / 'backup-path').chmod(0o600)
    (backup / 'manifest.json').write_text(json.dumps({'before_sha256': snapshot, 'asset_preexisted': asset.exists()}, indent=2) + '\n')
    Path('/etc/tmpfiles.d/luojia-repository-sync.conf').write_text('d /run/luojia-chat/repository-sync 0750 1000 991 -\n')
    print(json.dumps({'prepared': True, 'backup': str(backup), 'database_dump_bytes': (backup / 'gitea-db.dump').stat().st_size, 'live_configuration_changed': False}))


if __name__ == '__main__':
    main()
