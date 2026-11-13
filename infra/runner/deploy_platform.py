#!/usr/bin/env python3
"""Reuse the merged B02 platform on the B04 demo host, without job privileges.

Run as root on the approved Linux/cgroup-v1 demo host. The source directory must
contain the unchanged B02 platform files. No credential value is printed.
"""
import argparse
import configparser
import hashlib
import json
import os
from pathlib import Path
import pwd
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.request


def command(args, *, timeout=120, env=None, user=None):
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                            env=env, user=user)
    if result.returncode:
        # Compose can include secret-bearing configuration in error messages.
        raise RuntimeError('command failed: ' + args[0] + ' ' + str(result.returncode))
    return result.stdout


def deploy(root):
    if os.geteuid() != 0 or root != Path('/opt/luojia/b04-platform'):
        raise RuntimeError('requires root and the exact approved B04 platform directory')
    if root.is_symlink() or any(p.is_symlink() for p in root.parents):
        raise RuntimeError('symlinked platform path refused')
    account = pwd.getpwuid(1000)
    python = Path(account.pw_dir) / 'luojia-venv/bin/python'
    if not python.exists():
        raise RuntimeError('approved Python 3.12 host interpreter missing')
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(('DOCKER_', 'COMPOSE_'))}
    env['DOCKER_HOST'] = 'unix:///var/run/docker.sock'
    local = root / '.local'
    os.chown(root, 1000, account.pw_gid)
    if not local.exists():
        command([str(python), str(root / 'manage.py'), 'init'], env=env,
                user=1000)
    # Validate credential ownership and the original closed-entry configuration
    # as its real owner. This check does not access the Engine.
    command([str(python), '-c',
             'import sys;sys.path.insert(0,sys.argv[1]);import manage;manage.settings()',
             str(root)], env=env, user=1000)
    closed = configparser.ConfigParser(interpolation=None)
    closed.read_string('[DEFAULT]\n' + (local / 'app.ini').read_text())
    required = {('server', 'DISABLE_SSH'): 'true',
                ('repository', 'DISABLE_HTTP_GIT'): 'true',
                ('repository', 'DISABLE_DOWNLOAD_SOURCE_ARCHIVES'): 'true',
                ('security', 'INSTALL_LOCK'): 'true',
                ('security', 'DISABLE_GIT_HOOKS'): 'true',
                ('security', 'DISABLE_WEBHOOKS'): 'true',
                ('actions', 'ENABLED'): 'false', ('packages', 'ENABLED'): 'false',
                ('service', 'DISABLE_REGISTRATION'): 'true'}
    if any(closed.get(section, key, fallback='').lower() != expected
           for (section, key), expected in required.items()):
        raise RuntimeError('existing closed-entry platform configuration drifted')
    values = dict(line.split('=', 1) for line in (local / 'platform.env').read_text().splitlines())
    project = values['COMPOSE_PROJECT_NAME']
    if not re.fullmatch(r'luojia-b02-[0-9a-f]{8}', project):
        raise RuntimeError('unexpected platform project')
    # Dedicated aggregate resource budget; never change a foreign cgroup.
    parent = 'luojia-b04-platform'
    limits = {'memory': {'memory.limit_in_bytes': 1536 * 1024**2},
              'cpu': {'cpu.cfs_period_us': 100000, 'cpu.cfs_quota_us': 100000},
              'pids': {'pids.max': 512}}
    for controller, settings in limits.items():
        group = Path('/sys/fs/cgroup') / controller / parent
        group.mkdir(exist_ok=True)
        for filename, value in settings.items():
            (group / filename).write_text(str(value))
    override = root / 'b04-demo.override.json'
    content = {'services': {
        'postgres': {'cgroup_parent': parent, 'mem_limit': '256m', 'cpus': 0.25},
        'gitea': {'cgroup_parent': parent, 'mem_limit': '640m', 'cpus': 0.65},
        'caddy': {'cgroup_parent': parent, 'mem_limit': '64m', 'cpus': 0.10}}}
    if override.is_symlink():
        raise RuntimeError('symlinked override refused')
    reviewed_override = json.dumps(content, indent=2) + '\n'
    if override.exists() and override.read_text() != reviewed_override:
        raise RuntimeError('existing demo override drifted; preserve it for review')
    override.write_text(reviewed_override)
    override.chmod(0o644)
    env.update(values)
    prefix = ['docker', '--host', 'unix:///var/run/docker.sock', 'compose',
              '--project-name', project, '--env-file', str(local / 'platform.env'),
              '-f', str(root / 'compose.yaml'), '-f', str(override)]
    model = json.loads(command(prefix + ['config', '--format', 'json'], env=env))
    sys.path.insert(0, str(root))
    import manage
    manage.validate_model(model, manage.image_refs(manage.load_lock()))
    # Reuse exact verified cache entries without contacting the registry again.
    # A cache miss pulls only its immutable digest, never a moving tag.
    for reference in manage.image_refs(manage.load_lock()).values():
        inspect = ['docker', '--host', 'unix:///var/run/docker.sock', 'image',
                   'inspect', '--format', '{{json .RepoDigests}}', reference]
        found = subprocess.run(inspect, capture_output=True, text=True, env=env, timeout=15)
        if found.returncode:
            command(['docker', '--host', 'unix:///var/run/docker.sock', 'pull', reference],
                    timeout=900, env=env)
            found = subprocess.run(inspect, capture_output=True, text=True, env=env, timeout=15)
        # Docker normalizes docker.io/library in its digest names.
        expected = reference.removeprefix('docker.io/library/')
        if found.returncode or not any(
                digest.removeprefix('docker.io/library/') == expected
                for digest in json.loads(found.stdout)):
            raise RuntimeError('cached image differs from its immutable platform digest')
    command(prefix + ['up', '-d', '--wait', '--wait-timeout', '180'], timeout=240, env=env)
    command(prefix + ['cp', 'caddy:/data/caddy/pki/authorities/local/root.crt',
                      str(local / 'ca.crt')], env=env)
    (local / 'ca.crt').chmod(0o600)
    context = ssl.create_default_context(cafile=str(local / 'ca.crt'))
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                         urllib.request.HTTPSHandler(context=context))
    results = {}
    for path, expected in [('/api/healthz', 200), ('/api/v1/version', 200),
                           ('/repo/create', 403), ('/api/v1/repos/x/y/contents/a', 403)]:
        try:
            with opener.open('https://localhost:8443' + path, timeout=10) as response:
                status, body = response.status, response.read(65536)
        except urllib.error.HTTPError as error:
            status, body = error.code, error.read(65536)
        if status != expected:
            raise RuntimeError('unexpected route result ' + path)
        results[path] = status
        if path == '/api/v1/version' and json.loads(body).get('version') != '28.3.0':
            raise RuntimeError('Gitea version mismatch')
    containers = []
    for service in ('postgres', 'gitea', 'caddy'):
        identifier = command(prefix + ['ps', '-q', service], env=env).strip()
        item = json.loads(command(['docker', '--host', 'unix:///var/run/docker.sock',
                                  'inspect', identifier], env=env))[0]
        containers.append({'service': service, 'id': item['Id'], 'image_id': item['Image'],
                           'ips': {k: v['IPAddress'] for k, v in item['NetworkSettings']['Networks'].items()},
                           'health': item['State']['Health']['Status'],
                           'memory': item['HostConfig']['Memory'],
                           'nano_cpus': item['HostConfig']['NanoCpus'],
                           'cgroup_parent': item['HostConfig']['CgroupParent']})
    hashes = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
              for name in ('compose.yaml', 'images.lock.json', 'Caddyfile',
                           'gitea.app.ini', 'postgres-init.sh', 'manage.py')}
    report = {'schema_version': 1, 'scope': 'B04 same-host controlled B02 platform; no repository execution',
              'project': project, 'platform_socket': 'unix:///var/run/docker.sock',
              'ca_path': str(local / 'ca.crt'), 'credential_directory': str(local / 'secrets'),
              'routes': results, 'containers': containers, 'source_hashes': hashes,
              'aggregate_budget': {'memory_bytes': 1536 * 1024**2, 'cpus': 1, 'pids': 512},
              'result': 'PASS'}
    target = root / 'b04-platform-receipt.json'
    target.write_text(json.dumps(report, indent=2) + '\n')
    target.chmod(0o600)
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('/opt/luojia/b04-platform'))
    args = parser.parse_args()
    try:
        deploy(args.root)
    except Exception as error:
        print('REFUSED: ' + (str(error) if isinstance(error, RuntimeError) else type(error).__name__),
              file=sys.stderr)
        sys.exit(1)
