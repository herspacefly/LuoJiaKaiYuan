#!/usr/bin/env python3
"""Local-only T-B02 operator entrypoint. Never prints secret-bearing output."""
import argparse
import base64
import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import stat
import subprocess
import sys
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / '.local'
SECRET_NAMES = ('postgres_admin_password', 'gitea_db_password', 'integration_db_password',
                'gitea_secret_key', 'gitea_internal_token', 'oauth2_jwt_secret',
                'lfs_jwt_secret')


class Refused(RuntimeError):
    pass


def run(args, *, timeout=120, env=None, input=None):
    try:
        return subprocess.run(args, input=input, text=True, capture_output=True,
                              timeout=timeout, env=env, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Refused(f'command unavailable or timed out: {args[0]} ({type(e).__name__})') from e


def private_file(path, contents):
    # O_EXCL prevents accidental credential rotation and symlink following.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as f:
        f.write(contents)


def secure_path(path, directory=False):
    if path.is_symlink() or not path.exists():
        raise Refused(f'missing file or symlink: {path.name}')
    s = path.stat()
    if s.st_uid != os.getuid() or stat.S_IMODE(s.st_mode) != (0o700 if directory else 0o600):
        raise Refused(f'owner/mode must be current user and {"0700" if directory else "0600"}: {path.name}')
    if directory != stat.S_ISDIR(s.st_mode):
        raise Refused(f'unexpected file type: {path.name}')


def load_lock():
    return json.loads((ROOT / 'images.lock.json').read_text())


def image_refs(lock):
    """Reject unresolved or tag-only deployment inputs; no invented digest fallback."""
    refs = {}
    for service in ('gitea', 'postgres', 'caddy'):
        item = lock['images'][service]
        digest = item.get('platform_digest')
        if not isinstance(digest, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', digest):
            raise Refused(f'{service}: official linux/amd64 manifest unresolved')
        official = {'gitea': 'docker.gitea.com/gitea', 'postgres': 'docker.io/library/postgres', 'caddy': 'docker.io/library/caddy'}
        if item.get('repository') != official[service]:
            raise Refused('unreviewed image repository')
        refs[service] = item['repository'] + '@' + digest
    return refs


def checked_https_port(value):
    value = str(value)
    if not re.fullmatch(r'[1-9][0-9]{3,4}', value) or not 1024 <= int(value) <= 65535 or value in {'2222', '3000', '5432'}:
        raise Refused('invalid loopback HTTPS port (use 1024–65535, excluding 2222/3000/5432)')
    return value


def init(https_port=8443):
    https_port = checked_https_port(https_port)
    if os.getuid() != 1000:
        raise Refused('this rootless candidate requires local UID1000; review bind-secret ownership before adapting')
    if LOCAL.exists() or LOCAL.is_symlink():
        raise Refused('.local already exists; reuse it, never regenerate credentials over existing data')
    refs = image_refs(load_lock())
    LOCAL.mkdir(mode=0o700)
    secret_dir = LOCAL / 'secrets'
    secret_dir.mkdir(mode=0o700)
    values = {name: secrets.token_hex(32) for name in SECRET_NAMES}
    values['oauth2_jwt_secret'] = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b'=').decode('ascii')
    values['lfs_jwt_secret'] = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b'=').decode('ascii')
    for name, value in values.items():
        private_file(secret_dir / name, value + '\n')
    template = (ROOT / 'gitea.app.ini').read_text()
    template = template.replace('__GITEA_DB_PASSWORD__', values['gitea_db_password'])
    template = template.replace('__OAUTH2_JWT_SECRET__', values['oauth2_jwt_secret'])
    template = template.replace('__ROOT_URL__', f'https://localhost:{https_port}/')
    template = template.replace('__PLATFORM_HOST__', 'localhost')
    if re.search(r'__[A-Z_]+__', template):
        raise Refused('unresolved app.ini placeholder; keep .local for inspection, no services started')
    private_file(LOCAL / 'app.ini', template)
    env = {
        'COMPOSE_PROJECT_NAME': 'luojia-b02-' + secrets.token_hex(4),
        'PLATFORM_HOST': 'localhost', 'HTTPS_PORT': https_port,
        'GITEA_IMAGE': refs['gitea'], 'POSTGRES_IMAGE': refs['postgres'], 'CADDY_IMAGE': refs['caddy'],
    }
    private_file(LOCAL / 'platform.env', ''.join(f'{k}={v}\n' for k, v in env.items()))
    print('initialized ignored .local configuration (0700/0600); no credential values printed')


def settings():
    secure_path(LOCAL, True)
    secure_path(LOCAL / 'secrets', True)
    for name in SECRET_NAMES:
        secure_path(LOCAL / 'secrets' / name)
    secure_path(LOCAL / 'app.ini')
    secure_path(LOCAL / 'platform.env')
    values = dict(line.split('=', 1) for line in (LOCAL / 'platform.env').read_text().splitlines())
    if set(values) != {'COMPOSE_PROJECT_NAME', 'PLATFORM_HOST', 'HTTPS_PORT',
                       'GITEA_IMAGE', 'POSTGRES_IMAGE', 'CADDY_IMAGE'}:
        raise Refused('unexpected local environment keys; cannot change the Engine or Compose target')
    if not re.fullmatch(r'luojia-b02-[0-9a-f]{8}', values.get('COMPOSE_PROJECT_NAME', '')):
        raise Refused('invalid task-owned project name')
    for service, ref in image_refs(load_lock()).items():
        if values.get(service.upper() + '_IMAGE') != ref:
            raise Refused('local image differs from reviewed lock; explicit upgrade procedure required')
    if values['PLATFORM_HOST'] != 'localhost':
        raise Refused('platform hostname must remain localhost')
    checked_https_port(values['HTTPS_PORT'])
    jwt = (LOCAL / 'secrets/oauth2_jwt_secret').read_text().strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', jwt) or len(base64.urlsafe_b64decode(jwt + '=')) != 32:
        raise Refused('OAuth JWT secret must be 32 bytes in unpadded base64url format')
    lfs_jwt = (LOCAL / 'secrets/lfs_jwt_secret').read_text().strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', lfs_jwt) or len(base64.urlsafe_b64decode(lfs_jwt + '=')) != 32:
        raise Refused('LFS JWT secret must be 32 bytes in unpadded base64url format')
    # A changed secret without corresponding DB rotation must not silently start.
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read_string('[DEFAULT]\n' + (LOCAL / 'app.ini').read_text())
    if cfg.get('database', 'PASSWD') != (LOCAL / 'secrets/gitea_db_password').read_text().strip():
        raise Refused('gitea DB credential files disagree')
    if cfg.get('server', 'ROOT_URL') != f"https://localhost:{values['HTTPS_PORT']}/":
        raise Refused('app.ini ROOT_URL differs from the configured loopback HTTPS port')
    return values


def compose(args, *, timeout=120, input=None, standalone=False):
    prefix = ['docker', 'compose']
    if standalone:
        if args != ['config', '--format', 'json']:
            raise Refused('standalone tool is restricted to static config validation')
        tool = LOCAL / 'tools/docker-compose'
        lock = json.loads((ROOT / 'tools.lock.json').read_text())['compose_native']
        if (tool.parent.is_symlink() or tool.is_symlink()
                or hashlib.sha256(tool.read_bytes()).hexdigest() != lock['binary_sha256']):
            raise Refused('standalone Compose differs from reviewed tool lock')
        prefix = [str(tool)]
    values = settings()
    env = {k: v for k, v in os.environ.items() if not k.startswith('COMPOSE_') and k not in values}
    env.update(values)
    cmd = prefix + ['--project-name', values['COMPOSE_PROJECT_NAME'],
           '--env-file', str(LOCAL / 'platform.env'), '-f', str(ROOT / 'compose.yaml')] + args
    return run(cmd, timeout=timeout, env=env, input=input)


def validate_model(model, refs, https_port=8443):
    services = model['services']
    project = model.get('name', '')
    if not re.fullmatch(r'luojia-b02-[0-9a-f]{8}', project):
        raise Refused('invalid Compose project identity')
    expected_volumes = {'postgres_data', 'gitea_data', 'gitea_config', 'caddy_data', 'caddy_config'}
    if set(model.get('volumes', {})) != expected_volumes:
        raise Refused('unexpected persistent volume set')
    for name, volume in model['volumes'].items():
        if (volume.get('external') or volume.get('name') != project + '_' + name
                or volume.get('driver', 'local') != 'local' or volume.get('driver_opts')):
            raise Refused('persistent volumes must belong exclusively to this task project')
    if set(services) != {'postgres', 'gitea', 'caddy'}:
        raise Refused('unexpected service (CI/scanner/integration not authorized here)')
    for name, service in services.items():
        if service.get('image') != refs[name] or service.get('platform') != 'linux/amd64':
            raise Refused('image/platform differs from manifest lock')
        if (service.get('privileged') or service.get('network_mode') or service.get('pid')
                or service.get('ipc') or service.get('devices') or service.get('volumes_from')):
            raise Refused('privileged or shared host namespace')
        if service.get('cap_add'):
            raise Refused('added capabilities forbidden')
        if not service.get('read_only') or service.get('cap_drop') != ['ALL']:
            raise Refused('read-only root and dropping all capabilities required')
        if service.get('security_opt') != ['no-new-privileges:true']:
            raise Refused('no-new-privileges required')
        if name in ('postgres', 'gitea') and service.get('user') != '1000:1000':
            raise Refused('reviewed non-root service identity required')
        limits = {'postgres': (1024**3, 1, 128), 'gitea': (2 * 1024**3, 2, 256),
                  'caddy': (256 * 1024**2, .5, 64)}[name]
        for key, maximum in zip(('mem_limit', 'cpus', 'pids_limit'), limits):
            try:
                value = float(service.get(key, 0))
            except (ValueError, TypeError):
                raise Refused('invalid container resource limit') from None
            if not 0 < value <= maximum:
                raise Refused('missing or excessive container limit: ' + name + '.' + key)
        if not service.get('healthcheck') or service['healthcheck'].get('disable'):
            raise Refused('healthcheck required')
        if name != 'caddy' and service.get('ports'):
            raise Refused('database/Gitea direct ports must not be published')
        for mount in service.get('volumes', []):
            if mount['type'] == 'bind':
                source = Path(mount['source']).resolve()
                # macOS exposes /var as /private/var.  Resolve both sides so a
                # task-owned temporary directory is not mistaken for a foreign
                # host mount solely because one spelling crosses that alias.
                allowed = {(ROOT / 'Caddyfile').resolve(),
                           (ROOT / 'postgres-init.sh').resolve(),
                           (LOCAL / 'app.ini').resolve(),
                           (ROOT / 'gitea-custom').resolve()}
                if source not in allowed or not mount.get('read_only'):
                    raise Refused('unapproved or writable host mount')
        for key, value in service.get('environment', {}).items():
            if re.search(r'PASSWORD|PASSWD|TOKEN|SECRET', key) and not key.endswith('_FILE'):
                raise Refused('secret-bearing environment variable')
    ports = services['caddy'].get('ports', [])
    if (len(ports) != 1 or str(ports[0].get('published')) != checked_https_port(https_port)
            or ports[0].get('host_ip', '0.0.0.0') not in ('127.0.0.1', '0.0.0.0') or ports[0].get('target') != 8443
            or ports[0].get('protocol', 'tcp') != 'tcp'):
        raise Refused('only the configured loopback HTTPS port may be published')
    if set(model['networks']) != {'ingress', 'edge', 'data'} or any(
            bool(network.get('internal')) != (name != 'ingress') or network.get('external')
            or network.get('name') != project + '_' + name
            for name, network in model['networks'].items()):
        raise Refused('only the proxy ingress network may be non-internal; all networks must be task-owned')
    for name, networks in {'postgres': {'data'}, 'gitea': {'edge', 'data', 'ingress'}, 'caddy': {'ingress', 'edge'}}.items():
        if set(services[name].get('networks', {})) != networks:
            raise Refused('service network membership changed: ' + name)
    if set(model.get('secrets', {})) != set(SECRET_NAMES):
        raise Refused('platform secret inventory changed')
    for value in model.get('secrets', {}).values():
        if Path(value['file']).parent.resolve() != (LOCAL / 'secrets').resolve():
            raise Refused('secret outside ignored project secret directory')


def validate_lfs_config(cfg):
    expected = {
        ('server', 'LFS_START_SERVER'): 'true',
        ('server', 'LFS_ALLOW_PURE_SSH'): 'false',
        ('server', 'LFS_JWT_SECRET_URI'): 'file:/run/secrets/lfs_jwt_secret',
        ('server', 'LFS_MAX_FILE_SIZE'): '100000000',
        ('lfs', 'STORAGE_TYPE'): 'local',
        ('lfs', 'PATH'): '/var/lib/gitea/data/lfs',
        ('repository.upload', 'ENABLED'): 'true',
        ('repository.upload', 'FILE_MAX_SIZE'): '100',
        ('repository.upload', 'MAX_FILES'): '1',
    }
    for (section, key), value in expected.items():
        if cfg.get(section, key, fallback='').strip().lower() != value.lower():
            raise Refused('LFS configuration mismatch: ' + section + '.' + key)


def check(*, standalone=False):
    refs = image_refs(load_lock())
    result = compose(['config', '--format', 'json'], standalone=standalone)
    if result.returncode:
        raise Refused('compose config failed (output withheld; inspect locally without copying secrets)')
    validate_model(json.loads(result.stdout), refs, settings()['HTTPS_PORT'])
    # Check nonsecret template too; protecting the proxy alone is insufficient.
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read_string('[DEFAULT]\n' + (LOCAL / 'app.ini').read_text())
    if cfg.get('security', 'INSTALL_LOCK', fallback='').lower() != 'true':
        raise Refused('INSTALL_LOCK must remain true')
    validate_lfs_config(cfg)
    print('PASS: Compose model, pinned images, exposure, secret files, install-lock and LFS settings')


def require_engine():
    result = run(['docker', 'version', '--format', '{{json .Server}}'])
    if result.returncode or not result.stdout.strip():
        raise Refused('Docker Engine unavailable')
    data = json.loads(result.stdout)
    if data.get('Os') != 'linux' or data.get('Arch') != 'amd64':
        raise Refused('requires Linux/amd64 Engine')
    # User authorized 29.9.2 for this closed maintenance profile. This does not
    # authorize untrusted builds, Swarm, CI/scanners or production deployment.
    version = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)', str(data.get('Version', '')))
    if not version or tuple(map(int, version.groups())) < (29, 9, 2):
        raise Refused('Engine outside reviewed stable version range (29.9.2 or newer)')
    api = str(data.get('ApiVersion', ''))
    if not re.fullmatch(r'\d+\.\d+', api) or tuple(map(int, api.split('.'))) < (1, 44):
        raise Refused('Engine API lacks required Compose capabilities')
    result = run(['docker', 'info', '--format', '{{json .}}'])
    if result.returncode:
        raise Refused('cannot verify Engine runtime capabilities')
    info = json.loads(result.stdout)
    if info.get('ServerVersion') != data['Version']:
        raise Refused('Engine identity changed during preflight')
    for feature in ('MemoryLimit', 'CpuCfsPeriod', 'CpuCfsQuota', 'PidsLimit'):
        if info.get(feature) is not True:
            raise Refused('required Engine resource control unavailable: ' + feature)
    if not any(option.startswith('name=seccomp') for option in info.get('SecurityOptions', [])):
        raise Refused('Engine seccomp support required')
    if info.get('Swarm', {}).get('LocalNodeState') != 'inactive':
        raise Refused('this maintenance profile requires an inactive Swarm')


def successful(args, timeout=120):
    result = compose(args, timeout=timeout)
    if result.returncode:
        raise Refused('compose operation failed: ' + args[0] + ' (secret-bearing output withheld)')
    print('PASS: compose ' + args[0])


def export_ca():
    target = LOCAL / 'ca.crt'
    if target.is_symlink():
        raise Refused('CA target cannot be a symlink')
    result = compose(['cp', 'caddy:/data/caddy/pki/authorities/local/root.crt', str(target)])
    if result.returncode:
        raise Refused('local CA not available; start proxy successfully first')
    target.chmod(0o600)
    print('local development CA exported to ignored .local/ca.crt; do not install it globally')


def request(path, method='GET', context=None, *, https_port=8443):
    req = urllib.request.Request(f'https://localhost:{https_port}' + path, data=b'{}' if method == 'POST' else None, method=method)
    # Disable environment proxying for the local test target.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context))
    try:
        with opener.open(req, timeout=8) as response:
            return response.status, response.read(65536)
    except urllib.error.HTTPError as e:
        return e.code, e.read(65536)


def verify_untrusted_ca(https_port=8443):
    try:
        request('/api/healthz', context=ssl.create_default_context(), https_port=https_port)
    except urllib.error.URLError as error:
        if not isinstance(error.reason, ssl.SSLCertVerificationError):
            raise Refused('untrusted CA probe failed without a certificate verification error') from error
    else:
        raise Refused('untrusted local CA unexpectedly accepted')


def verify():
    check()
    https_port = settings()['HTTPS_PORT']
    export_ca()
    context = ssl.create_default_context(cafile=str(LOCAL / 'ca.crt'))
    status, body = request('/api/healthz', context=context, https_port=https_port)
    if status != 200:
        raise Refused('HTTPS upstream health is not ready')
    status, body = request('/api/v1/version', context=context, https_port=https_port)
    if status != 200 or json.loads(body).get('version') != '28.3.0':
        raise Refused('actual Gitea version mismatch')
    for path, method in [('/api/v1/user/repos', 'POST'), ('/user/login', 'POST')]:
        status, _ = request(path, method=method, context=context, https_port=https_port)
        if status not in (200, 201, 303, 401, 403, 422):
            raise Refused(f'unexpected status {status} for {path}')
    verify_untrusted_ca(https_port)
    for port in (2222, 3000, 5432):
        with socket.socket() as sock:
            sock.settimeout(1)
            if sock.connect_ex(('127.0.0.1', port)) == 0:
                raise Refused(f'port {port} reachable; identify owner before acceptance')
    print('PASS: trusted HTTPS health/version, wrong trust rejection, closed write paths and no direct DB/Git/SSH ports')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('init', 'check', 'pull', 'up', 'reload-proxy', 'stop', 'down', 'status', 'export-ca', 'verify'))
    parser.add_argument('--standalone-compose', action='store_true', help='check only: use the locked local Compose binary without Docker integration')
    parser.add_argument('--https-port', type=int, help='init only: alternate localhost HTTPS port (default 8443)')
    args = parser.parse_args(argv)
    if args.standalone_compose and args.command != 'check':
        parser.error('--standalone-compose is permitted only with check')
    if args.https_port is not None and args.command != 'init':
        parser.error('--https-port is permitted only with init')
    try:
        if args.command == 'init':
            init(8443 if args.https_port is None else args.https_port)
        elif args.command == 'check':
            check(standalone=args.standalone_compose)
        elif args.command == 'export-ca':
            export_ca()
        elif args.command == 'verify':
            verify()
        elif args.command == 'status':
            result = compose(['ps', '--format', 'json'])
            if result.returncode:
                raise Refused('compose ps failed')
            print(result.stdout)
        elif args.command in ('pull', 'up', 'reload-proxy'):
            check()
            require_engine()
            if args.command == 'reload-proxy':
                successful(['up', '-d', '--no-deps', '--force-recreate', '--wait', '--wait-timeout', '60', 'caddy'], timeout=120)
            else:
                successful(['pull'] if args.command == 'pull' else ['up', '-d', '--wait', '--wait-timeout', '180'], timeout=600)
        else:
            # Down preserves every named volume. No destructive reset command is provided.
            successful(['stop', '--timeout', '30'] if args.command == 'stop' else ['down', '--timeout', '30'])
    except (Refused, KeyError, ValueError, OSError, configparser.Error) as e:
        message = str(e) if isinstance(e, Refused) else type(e).__name__ + ' in local configuration (details withheld)'
        print('BLOCKED: ' + message, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
