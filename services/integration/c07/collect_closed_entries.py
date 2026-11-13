#!/usr/bin/env python3
"""Read-only check of the existing maintenance boundary; never opens writes."""
import argparse
import configparser
import hashlib
import json
from pathlib import Path
import ssl
import subprocess
import urllib.error
import urllib.request

PLATFORM = Path('/opt/luojia/b04-platform')
ROUTES = {
    'http_push': ('POST', '/c07-fixture/c07-probe.git/git-receive-pack'),
    'push_to_create': ('POST', '/c07-fixture/c07-new.git/git-receive-pack'),
    'repository_seed': ('POST', '/api/v1/user/repos'),
    'web_editor': ('POST', '/c07-fixture/c07-probe/_edit/main/c07.txt'),
    'web_upload': ('POST', '/c07-fixture/c07-probe/_upload/main'),
    'api_contents': ('POST', '/api/v1/repos/c07-fixture/c07-probe/contents/c07.txt'),
    'api_git_objects': ('POST', '/api/v1/repos/c07-fixture/c07-probe/git/trees'),
    'api_diffpatch': ('POST', '/api/v1/repos/c07-fixture/c07-probe/diffpatch'),
    'merge_squash': ('POST', '/api/v1/repos/c07-fixture/c07-probe/pulls/1/merge'),
    'merge_other': ('POST', '/c07-fixture/c07-probe/pulls/1/merge'),
    'import': ('POST', '/api/v1/repos/migrate'),
    'mirror': ('POST', '/api/v1/repos/c07-fixture/c07-probe/mirror-sync'),
    'fork': ('POST', '/api/v1/repos/c07-fixture/c07-probe/forks'),
    'template': ('POST', '/api/v1/repos/c07-fixture/c07-probe/generate'),
    'wiki': ('POST', '/c07-fixture/c07-probe.wiki.git/git-receive-pack'),
    'lfs': ('POST', '/c07-fixture/c07-probe.git/info/lfs/objects/batch'),
    'attachments': ('POST', '/attachments'),
    'release_assets': ('POST', '/api/v1/repos/c07-fixture/c07-probe/releases/1/assets'),
    'packages': ('PUT', '/api/packages/c07-fixture/generic/c07/1/c07.txt'),
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """A different URL cannot prove the requested boundary is closed."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def docker(*args):
    result = subprocess.run(['docker', '--host', 'unix:///var/run/docker.sock', *args],
                            capture_output=True, timeout=20, check=True)
    return result.stdout


def snapshot(project):
    ids = docker('ps', '-q', '--filter', 'label=com.docker.compose.project=' + project).decode().split()
    if len(ids) != 3:
        raise RuntimeError('three platform services required')
    data = json.loads(docker('inspect', *ids))
    return {v['Config']['Labels']['com.docker.compose.service']:
            {'id': v['Id'], 'image': v['Image'], 'health': v['State'].get('Health', {}).get('Status')}
            for v in data}


def collect():
    receipt = json.loads((PLATFORM / 'b04-platform-receipt.json').read_text())
    if receipt['project'] != 'luojia-b02-28e4378a':
        raise RuntimeError('unreviewed platform project')
    before = snapshot(receipt['project'])
    if any(v['health'] != 'healthy' for v in before.values()):
        raise RuntimeError('platform unhealthy')
    config = configparser.ConfigParser(interpolation=None)
    config.read_string('[DEFAULT]\n' + (PLATFORM / '.local/app.ini').read_text())
    checks = [('server', 'DISABLE_SSH', 'true'), ('repository', 'DISABLE_HTTP_GIT', 'true'),
              ('actions', 'ENABLED', 'false'), ('packages', 'ENABLED', 'false')]
    flags = {s + '.' + k: config.get(s, k, fallback='').lower() for s, k, _ in checks}
    if any(flags[s + '.' + k] != v for s, k, v in checks):
        raise RuntimeError('closed-entry settings drifted')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=str(PLATFORM / '.local/ca.crt'))))
    controls = {}
    for path in ('/api/v1/version', '/api/healthz'):
        with opener.open('https://localhost:8443' + path, timeout=5) as response:
            body = response.read(65537)
            if response.status != 200 or len(body) > 65536:
                raise RuntimeError('positive control failed')
            if path == '/api/v1/version' and json.loads(body).get('version') != '28.3.0':
                raise RuntimeError('positive control target version mismatch')
            controls[path] = {'status': response.status, 'body_sha256': hashlib.sha256(body).hexdigest()}
    observations = []
    for entry, (method, path) in ROUTES.items():
        req = urllib.request.Request('https://localhost:8443' + path, data=b'{}', method=method,
                                     headers={'Content-Type': 'application/json'})
        try:
            response = opener.open(req, timeout=5)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            body = response.read(65537)
            denied = response.code == 403 and body == b'LJ-MAINTENANCE: repository writes and unverified routes are closed'
            if not denied:
                raise RuntimeError('maintenance boundary did not reject: ' + entry)
            observations.append({'entry': entry, 'method': method, 'path': path, 'http_status': response.code,
                                 'body_sha256': hashlib.sha256(body).hexdigest(), 'maintenance_marker': True,
                                 'outcome': 'DEMONSTRABLY_CLOSED_AT_PROXY',
                                 'scope': 'Request stopped before auth/routing; not a backend feature or hook test'})
    gitea = json.loads(docker('inspect', before['gitea']['id']))[0]
    bindings = gitea['HostConfig'].get('PortBindings') or {}
    if any(str(port).startswith('2222') or str(port).startswith('22/') for port in bindings):
        raise RuntimeError('unexpected public SSH binding')
    observations += [
        {'entry': 'ssh_push', 'outcome': 'DISABLED_CONFIGURATION_AND_NO_PUBLISHED_PORT', 'disable_ssh': True},
        {'entry': 'restore', 'outcome': 'MAINTENANCE_ONLY_NO_PUBLIC_RESTORE_API',
         'scope': 'Restore execution and restored policy remain untested; B06/B07 prerequisite before opening'}]
    after = snapshot(receipt['project'])
    if after != before:
        raise RuntimeError('platform identity or health changed')
    caddy = PLATFORM / 'Caddyfile'
    return {'version': 'c07-closed-entries-v1', 'result': 'PASS_CLOSED_BOUNDARY_ONLY',
            'controls': controls, 'configuration': flags, 'caddy_sha256': hashlib.sha256(caddy.read_bytes()).hexdigest(),
            'observations': observations, 'platform_before': before, 'platform_after': after,
            'platform_unchanged_and_healthy': True, 'production_authorization': False}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    result = collect()
    args.report.write_text(json.dumps(result, indent=2) + '\n')
    print(result['result'])
