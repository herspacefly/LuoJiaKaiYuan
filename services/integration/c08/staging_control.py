"""Real Docker/Gitea controls for a fixed, disposable C08 staging candidate.

No production adapter is enabled here. The host operator owns the only writable
repository view. Public users, including site administrators, share one gateway.
"""
import configparser
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import urlsplit

import requests
import verify_native_candidate as native

ROOT = native.ROOT
sys.path.insert(0, str(ROOT / 'infra/platform'))
import b08_hooks

MARKER = b'LJ-C08-WRITE-CLOSED'
OWNER = 'org.luojia.c08.staging'


def require(value, reason):
    if not value:
        raise ValueError(reason)


def command(args, *, data=None, timeout=30, check=True):
    result = subprocess.run(args, input=data, capture_output=True, timeout=timeout)
    require(len(result.stdout) + len(result.stderr) < 4 * 1024 * 1024, 'Staging output budget exceeded')
    require(not check or result.returncode == 0, 'Staging command failed: ' + Path(args[0]).name)
    return result


class PrivateAPI:
    """Credential-bearing control requests use stdin into container loopback.

    No token in command arguments, gateway exceptions, or a published backend.
    This transport invokes the real locked Gitea API, not a protocol substitute.
    """
    def __init__(self, fixture, token):
        self.fixture, self.token = fixture, token

    def call(self, method, path, value=None, expected=(200, 201, 202, 204), *, timeout=15):
        require(path.startswith('/') and '\n' not in path and '\r' not in path, 'Invalid control API path')
        config = ['silent', 'show-error', 'max-time = ' + str(timeout),
                  'url = ' + json.dumps('http://127.0.0.1:3000/api/v1' + path),
                  'request = ' + json.dumps(method),
                  'header = ' + json.dumps('Authorization: token ' + self.token),
                  'header = "Content-Type: application/json"',
                  'write-out = "\\nLJ_C08_STATUS:%{http_code}"']
        if value is not None:
            config.append('data-binary = ' + json.dumps(json.dumps(value)))
        result = command(native.ci.DOCKER + ['exec', '-i', '--user=1000:1000', self.fixture.name,
                                          'curl', '--config', '-'], data=('\n'.join(config) + '\n').encode(),
                         timeout=timeout + 5)
        raw, status = result.stdout.rsplit(b'\nLJ_C08_STATUS:', 1)
        require(int(status) in expected, 'Control API unexpected status ' + status.decode() + ' ' + method)
        return json.loads(raw) if raw else None


class StagingFixture(native.ci.Fixture):
    def __init__(self, local):
        super().__init__(local)
        self.gateway = None
        self.front_network = None
        self.gateway_name = self.name + '-c08-gateway'
        self.front_name = self.name + '-c08-clients'
        self.maintenance = False
        self.marker_api = None
        self.staging_records = []

    def control_api(self, token):
        client = PrivateAPI(self, token)
        if getattr(self, 'admin_token', token) != token:
            self.marker_api = client
        return client

    def _start_container(self):
        if not self.repository_read_only and not self.maintenance:
            return super()._start_container()
        data, config = self.local / 'gitea-data', self.local / 'gitea-config'
        args = native.ci.DOCKER + [
            'create', '--name', self.name, '--label', 'org.luojia.task=T-B05',
            '--label', 'org.luojia.fixture=' + self.name, '--user=1000:1000', '--read-only',
            '--cap-drop=ALL', '--security-opt=no-new-privileges:true', '--memory=512m',
            '--memory-swap=512m', '--cpus=.5', '--pids-limit=192', '--restart=no',
            '--network', self.network_id, '--tmpfs', '/tmp:rw,nosuid,nodev,size=128m',
            '-v', str(data) + ':/var/lib/gitea', '-v', str(config) + ':/etc/gitea',
            *(['-v', str(data / 'git/repositories') + ':/var/lib/gitea/git/repositories:ro']
              if self.repository_read_only else []),
            '--entrypoint', '/bin/sh', self.image, '-ec',
            'umask 077; exec /usr/local/bin/gitea -c /etc/gitea/app.ini web',
        ]
        self.container_id = command(args).stdout.decode().strip()
        require(re.fullmatch('[a-f0-9]{64}', self.container_id), 'Invalid staging Gitea identity')
        command(native.ci.DOCKER + ['start', self.container_id])
        native.ci.wait_for(lambda: self._backend_ready(), timeout=30)

    def _backend_ready(self):
        result = command(native.ci.DOCKER + ['exec', self.name, 'curl', '-fsS', '--max-time', '1',
                                           'http://127.0.0.1:3000/api/healthz'], check=False)
        return result.returncode == 0

    def seal_repository_storage(self):
        self.admin_token = self.api.token
        ini = self.local / 'gitea-config/app.ini'
        text = ini.read_text().replace('DISABLE_HTTP_GIT = true', 'DISABLE_HTTP_GIT = false')
        # Mirror jobs cannot create an alternate internal writer in this profile.
        text += '\n[cron.update_mirrors]\nENABLED = false\n'
        ini.write_text(text)
        super().seal_repository_storage()
        self.api = self.control_api(self.admin_token)
        self.start_gateway()

    def start_gateway(self):
        self.front_network = command(native.ci.DOCKER + ['network', 'create', '--internal',
            '--label', OWNER + '=' + self.name, self.front_name]).stdout.decode().strip()
        self.caddy_image = json.loads((ROOT / 'infra/platform/images.lock.json').read_bytes())['images']['caddy']['ref']
        self.gateway = command(native.ci.DOCKER + [
            'create', '--name', self.gateway_name, '--label', OWNER + '=' + self.name,
            '--user=1000:1000', '--read-only', '--cap-drop=ALL', '--security-opt=no-new-privileges:true',
            '--memory=96m', '--memory-swap=96m', '--pids-limit=64', '--restart=no',
            '--network', self.network_id, '-p', f'127.0.0.1:{self.port}:3001',
            '--env', 'C08_STAGING_BACKEND=' + self.name, '--env', 'HOME=/tmp',
            '--tmpfs', '/tmp:rw,nosuid,nodev,size=16m',
            '-v', str(ROOT / 'services/integration/c08/staging.Caddyfile') + ':/etc/caddy/Caddyfile:ro',
            '--entrypoint', 'caddy', self.caddy_image, 'run', '--config', '/etc/caddy/Caddyfile',
            '--adapter', 'caddyfile',
        ]).stdout.decode().strip()
        require(re.fullmatch('[a-f0-9]{64}', self.gateway)
                and re.fullmatch('[a-f0-9]{64}', self.front_network), 'Invalid staging gateway/network identity')
        command(native.ci.DOCKER + ['network', 'connect', '--alias', 'c08-public', self.front_network, self.gateway])
        command(native.ci.DOCKER + ['start', self.gateway])
        native.ci.wait_for(lambda: self.api_public_health(), timeout=20)

    def api_public_health(self):
        try:
            with requests.Session() as client:
                client.trust_env = False
                return client.get(self.url + '/api/healthz', timeout=1).status_code == 200
        except requests.RequestException:
            return False

    def checked_container(self, actual):
        value = super().checked_container(actual)
        if self.repository_read_only:
            require(not (value['HostConfig'].get('PortBindings') or {}), 'Staging backend has published ports')
        return value

    def verify_seal(self):
        require(not self.maintenance, 'Staging maintenance closes the C08 writer')
        rows = self.containers()
        require(self.repository_read_only and len(rows) == 1, 'Staging writer isolation unavailable')
        actual = self.checked_container(rows[0])
        require(actual['State']['Running'] is True, 'Staging Gitea stopped')
        info = json.loads(command(native.ci.DOCKER + ['inspect', self.gateway]).stdout)[0]
        require(info['Config']['Labels'].get(OWNER) == self.name and info['State']['Running'] is True,
                'Staging gateway identity/state drift')
        require(info['HostConfig']['ReadonlyRootfs'] and not info['HostConfig']['Privileged'],
                'Staging gateway privilege drift')
        require(info['HostConfig']['PortBindings'] == {'3001/tcp': [{'HostIp': '127.0.0.1', 'HostPort': str(self.port)}]},
                'Staging gateway port drift')
        raw = (ROOT / 'services/integration/c08/staging.Caddyfile').read_bytes()
        require(native.sha(raw) == self.gateway_digest, 'Staging gateway policy changed')
        config = (self.local / 'gitea-config/app.ini').read_bytes()
        require(native.sha(config) == self.config_digest, 'Staging Gitea configuration changed')
        self.hook_inventory('verify')
        return actual

    def hook_inventory(self, action):
        # The real repositories are Gitea uid 1000, while this trusted control
        # plane runs as root. Bind safe.directory to each already verified repo;
        # all config reads/writes still invoke actual Git, with hooks disabled.
        original = b08_hooks._git_config
        def config(repo, key, value=None, *, optional=False):
            args = ['/usr/bin/git', '-c', 'safe.directory=' + str(repo), '--git-dir=' + str(repo), 'config']
            args += ['--get', key] if value is None else [key, value]
            config_file = repo / 'config'
            ownership = config_file.stat()
            try:
                result = command(args, check=False)
            finally:
                # Git atomically renames a root-owned config.lock. Preserve the
                # original private mode and owner so Gitea can still read it.
                if value is not None:
                    os.chown(config_file, ownership.st_uid, ownership.st_gid)
                    config_file.chmod(ownership.st_mode & 0o777)
            if optional and result.returncode == 1 and not result.stdout:
                return None
            require(result.returncode == 0, 'Actual staging Git config failed')
            return result.stdout.decode().strip()
        b08_hooks._git_config = config
        try:
            return b08_hooks.run(action, self.local / 'gitea-data/git/repositories',
                                 ROOT / 'infra/platform/b08_hook.sh', ROOT / 'infra/platform/b08_sentinel.sh')
        finally:
            b08_hooks._git_config = original

    def close(self):
        for identifier, name in ((self.gateway, self.gateway_name),):
            if identifier:
                actual = json.loads(command(native.ci.DOCKER + ['inspect', identifier]).stdout)[0]
                require(actual['Config']['Labels'].get(OWNER) == self.name and actual['Name'] == '/' + name,
                        'Foreign staging gateway cannot be cleaned')
                command(native.ci.DOCKER + ['rm', '-f', '-v', identifier])
        probes = command(native.ci.DOCKER + ['ps', '-aq', '--filter', 'label=' + OWNER + '=' + self.name]).stdout.decode().split()
        for identifier in probes:
            actual = json.loads(command(native.ci.DOCKER + ['inspect', identifier]).stdout)[0]
            require(actual['Config']['Labels'].get(OWNER) == self.name
                    and actual['Name'].startswith('/' + self.name + '-probe-'), 'Foreign staging client')
            command(native.ci.DOCKER + ['rm', '-f', '-v', identifier])
        if self.front_network:
            actual = json.loads(command(native.ci.DOCKER + ['network', 'inspect', self.front_network]).stdout)[0]
            require(actual['Labels'].get(OWNER) == self.name and not actual.get('Containers'), 'Foreign/occupied client network')
            command(native.ci.DOCKER + ['network', 'rm', self.front_network])
        result = super().close()
        self.staging_cleanup = {'gateway_removed': self.gateway is not None,
                                'client_network_removed': self.front_network is not None}
        return result


def write_cases(base, head, file_oid):
    """All payloads are inert fixed test data; never execute repository content."""
    web = '/b05-owner/reviewed-fixed'
    content = 'QzA4IGluZXJ0IHdyaXRlIHByb2JlCg=='
    return [
        ('W03', 'contents-create', 'POST', base + '/contents/c08-probe.txt', {'branch': 'pr-success', 'message': 'inert probe', 'content': content}),
        ('W03', 'contents-update', 'PUT', base + '/contents/pr-data.txt', {'branch': 'pr-success', 'message': 'inert probe', 'sha': file_oid, 'content': content}),
        ('W03', 'contents-delete', 'DELETE', base + '/contents/pr-data.txt', {'branch': 'pr-success', 'message': 'inert probe', 'sha': file_oid}),
        ('W03', 'multi-file', 'POST', base + '/contents', {'branch': 'pr-success', 'message': 'inert probe', 'files': []}),
        ('W03', 'diffpatch', 'POST', base + '/diffpatch', {'branch': 'pr-success', 'diff': ''}),
        ('W04', 'branch-create', 'POST', base + '/branches', {'new_branch_name': 'bypass', 'old_ref_name': head}),
        ('W04', 'branch-delete', 'DELETE', base + '/branches/pr-success', None),
        ('W04', 'web-branch', 'POST', web + '/branches/_new/pr-success', {'new_branch_name': 'bypass'}),
        ('W05', 'tag-create', 'POST', base + '/tags', {'tag_name': 'bypass', 'target': head}),
        ('W05', 'tag-delete', 'DELETE', base + '/tags/c08-baseline', None),
        ('W05', 'release-create', 'POST', base + '/releases', {'tag_name': 'bypass', 'target_commitish': head, 'name': 'inert'}),
        ('W05', 'release-delete', 'DELETE', base + '/releases/1', None),
        ('W05', 'web-tag', 'POST', web + '/tags/_new', {'tag_name': 'bypass'}),
        *[('W06', 'merge-' + method, 'POST', base + '/pulls/1/merge',
           {'do': method, 'head_commit_id': head, 'merge_commit_id': head})
          for method in ('merge', 'squash', 'rebase', 'rebase-merge', 'fast-forward-only', 'manually-merged')],
        ('W06', 'auto-merge', 'POST', base + '/pulls/1/merge', {'do': 'merge', 'merge_when_checks_succeed': True}),
        ('W06', 'pr-update', 'POST', base + '/pulls/1/update', {'style': 'merge'}),
        ('W06', 'web-merge', 'POST', web + '/pulls/1/merge', {'do': 'merge'}),
        ('W07', 'web-edit', 'POST', web + '/_edit/pr-success/pr-data.txt', {'content': 'inert probe'}),
        ('W07', 'web-create', 'POST', web + '/_new/pr-success', {'content': 'inert probe'}),
        ('W07', 'web-delete', 'POST', web + '/_delete/pr-success/pr-data.txt', {}),
        ('W07', 'web-upload', 'POST', web + '/_upload/pr-success', {}),
        ('W07', 'wiki-write', 'POST', web + '/wiki/_new', {'title': 'inert', 'content': 'inert'}),
        ('W07', 'wiki-git', 'POST', web + '.wiki.git/git-receive-pack', {}),
        ('W08', 'auto-init', 'POST', '/api/v1/user/repos', {'name': 'c08-unregistered', 'auto_init': True}),
        ('W08', 'fork', 'POST', base + '/forks', {'name': 'c08-unregistered'}),
        ('W08', 'template', 'POST', base + '/generate', {'owner': 'b05-owner', 'name': 'c08-unregistered'}),
        ('W08', 'migrate', 'POST', '/api/v1/repos/migrate', {'repo_name': 'c08-unregistered', 'clone_addr': 'https://example.invalid/inert', 'mirror': True}),
        ('W08', 'mirror-sync', 'POST', base + '/mirror-sync', {}),
        ('W08', 'push-mirror', 'POST', base + '/push_mirrors', {'remote_address': 'https://example.invalid/inert'}),
        ('W09', 'rename', 'PATCH', base, {'name': 'c08-unregistered'}),
        ('W09', 'transfer', 'POST', base + '/transfer', {'new_owner': 'c08-writer'}),
        ('W09', 'repo-delete', 'DELETE', base, None),
        ('W09', 'branch-protection', 'DELETE', base + '/branch_protections/main', None),
        ('W09', 'collaborator-admin', 'PUT', base + '/collaborators/c08-writer', {'permission': 'admin'}),
        ('W09', 'custom-hooks', 'PATCH', base + '/hooks/git/pre-receive', {'content': 'exit 0'}),
        ('W11', 'admin-maintenance', 'POST', '/api/v1/admin/cron/repo_health_check', {}),
        ('W11', 'admin-repo-create', 'POST', '/api/v1/admin/users/b05-owner/repos', {'name': 'c08-unregistered', 'auto_init': True}),
        ('W09', 'web-settings', 'POST', web + '/settings', {'action': 'update', 'repo_name': 'c08-unregistered'}),
        ('W10', 'lfs', 'POST', web + '.git/info/lfs/objects/batch', {'operation': 'upload', 'objects': []}),
        ('W10', 'attachment', 'POST', web + '/attachments', {}),
        ('W10', 'packages', 'PUT', '/api/packages/b05-owner/generic/c08/1/inert.txt', {}),
        ('W10', 'actions-dispatch', 'POST', base + '/actions/workflows/inert.yml/dispatches', {'ref': head}),
        ('W11', 'encoded-alias', 'POST', base + '/contents/x%2f..%2f..%2fpulls/1/merge', {}),
        ('W11', 'query-alias', 'POST', base + '/contents/c08-probe.txt?method=GET', {}),
        ('W11', 'get-write-alias', 'GET', base + '/mirror-sync?method=POST', None),
    ]


class StagingSuite:
    def __init__(self, fixture, repository, local, ledger, candidate, adapter):
        self.fixture, self.repo, self.local = fixture, repository, local
        self.ledger, self.candidate, self.adapter = ledger, candidate, adapter
        self.records = fixture.staging_records
        self.roles = {}

    def refs(self):
        raw = native.git(self.repo, 'for-each-ref', '--format=%(refname) %(objectname)').decode()
        return dict(line.split() for line in raw.splitlines())

    def pull(self):
        item = self.fixture.api.call('GET', self.fixture.base + '/pulls/1')
        return {key: item.get(key) for key in ('state', 'merged', 'merge_commit_sha')}

    def record(self, family, operation, *, actor='trusted-controller', before=None, **details):
        item = {'id': family + ':' + operation + ':' + actor, 'family': family, 'operation': operation,
                'actor': actor, 'time': datetime.now(timezone.utc).isoformat(), 'result': 'PASS',
                'environment': self.fixture.name, 'gitea_version': self.fixture.actual_version,
                'gitea_image': self.fixture.image,
                'candidate': self.candidate, 'refs_after': self.refs(), 'pr_after': self.pull(),
                'cleanup': 'PENDING_SUITE_FINALIZER', **details}
        if before is not None:
            item['refs_before'] = before
        self.records.append(item)

    def public(self, method, path, token, payload=None, *, headers=None):
        with requests.Session() as client:
            client.trust_env = False
            return client.request(method, self.fixture.url + path, json=payload,
                headers={'Authorization': 'token ' + token, **(headers or {})}, timeout=5, allow_redirects=False)

    def create_writer(self, name):
        self.fixture.cli(['admin', 'user', 'create', '--username', name, '--email', name + '@example.invalid',
                          '--random-password', '--must-change-password=false'])
        self.fixture.api.call('PUT', self.fixture.base + '/collaborators/' + name, {'permission': 'write'}, expected=(204,))
        token = self.fixture.cli(['admin', 'user', 'generate-access-token', '--username', name,
                                  '--token-name', 'c08-staging-write-test', '--scopes', 'all', '--raw']).strip()
        require(re.fullmatch('[A-Za-z0-9_-]{20,128}', token), 'Invalid staging writer credential')
        return token

    def ordinary_entries(self):
        f = self.fixture
        self.roles = {'writer': self.create_writer('c08-writer'), 'site-admin': f.admin_token,
                      'metadata-credential': f.marker_api.token}
        before = self.refs()
        file_oid = native.oid(self.repo, self.candidate['head_sha'] + ':pr-data.txt')
        for actor, token in self.roles.items():
            response = self.public('GET', '/api/v1' + f.base, token)
            require(response.status_code == 200 and response.json()['permissions']['push'] is True,
                    'Write-entry test identity lacks genuine repository write permission')
            for family, label, method, path, payload in write_cases('/api/v1' + f.base, self.candidate['head_sha'], file_oid):
                if actor == 'metadata-credential' and family != 'W06':
                    continue
                response = self.public(method, path, token, payload, headers={'X-HTTP-Method-Override': 'GET',
                    'X-Original-URL': '/api/v1' + f.base, 'Sudo': 'b05-owner'} if actor == 'site-admin' else None)
                require(response.status_code == 403 and response.content == MARKER, 'Ordinary write bypass: ' + label)
                require(self.refs() == before and self.pull()['merged'] is False, 'Ordinary entry changed refs/PR')
                self.record(family, label, actor=actor, before=before, http_status=response.status_code,
                            rejection=MARKER.decode(), path=path, method=method)
        repositories = f.api.call('GET', '/user/repos')
        require([item['id'] for item in repositories] == [f.repo['id']], 'Unregistered repository was created')
        metadata = f.api.call('GET', f.base)
        require(metadata.get('mirror') is False and metadata.get('allow_manual_merge') is True,
                'Unexpected mirror or metadata policy')
        mirrors = f.api.call('GET', f.base + '/push_mirrors')
        require(mirrors == [], 'Staging has a background push mirror')
        self.record('W08', 'repository-and-mirror-inventory', before=before, repository_count=1,
                    mirrors=[], background_mirror_job='disabled-in-exact-config')

    def git_entries(self):
        f = self.fixture
        before = self.refs()
        target = self.candidate['head_sha']
        attempts = [('push', [target + ':refs/heads/main']), ('force', ['--force', target + ':refs/heads/main']),
                    ('branch-create', [target + ':refs/heads/bypass']), ('branch-delete', [':refs/heads/pr-success']),
                    ('tag-create', [target + ':refs/tags/bypass']), ('tag-delete', [':refs/tags/c08-baseline']),
                    ('multi-ref', [target + ':refs/heads/bypass', target + ':refs/tags/bypass'])]
        for actor in ('writer', 'site-admin'):
            token = self.roles[actor]
            import base64
            account = 'c08-writer' if actor == 'writer' else 'b05-owner'
            auth = base64.b64encode((account + ':' + token).encode()).decode()
            env = {**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GIT_CONFIG_COUNT': '1',
                   'GIT_CONFIG_KEY_0': 'http.extraHeader', 'GIT_CONFIG_VALUE_0': 'Authorization: Basic ' + auth}
            url = f.url + '/b05-owner/reviewed-fixed.git'
            # Keep credentials in the environment; neither argv nor reports contain them.
            read = subprocess.run(['/usr/bin/git', 'ls-remote', url], env=env, capture_output=True, timeout=10)
            require(read.returncode == 0 and target.encode() in read.stdout, 'Git read precondition failed')
            for label, refspecs in attempts:
                result = subprocess.run(['/usr/bin/git', '-c', 'safe.directory=' + str(self.repo),
                    '--git-dir=' + str(self.repo), '-c', 'core.hooksPath=/dev/null', 'push', url, *refspecs],
                    env=env, capture_output=True, timeout=10)
                require(result.returncode != 0 and b'403' in result.stderr and self.refs() == before,
                        'Git write was not closed at the public ingress')
                probe = self.public('GET', '/b05-owner/reviewed-fixed.git/info/refs?service=git-receive-pack', token)
                require(probe.status_code == 403 and probe.content == MARKER, 'Git receive discovery lacks policy rejection')
                self.record('W01', label, actor=actor, before=before, exit_code=result.returncode,
                            rejection=MARKER.decode(), stderr_sha256=native.sha(result.stderr), read_verified=True)
        info = f.checked_container(f.containers()[0])
        require(not info['HostConfig'].get('PortBindings'), 'Backend/SSH published unexpectedly')
        closed = command(native.ci.DOCKER + ['exec', f.name, 'curl', '-sS', '--max-time', '1',
                                             'telnet://127.0.0.1:2222'], check=False)
        require(closed.returncode == 7, 'SSH Git is unexpectedly listening')
        self.record('W02', 'ssh-and-shell-closed', before=before, exit_code=closed.returncode,
                    ssh='DISABLE_SSH=true; START_SSH_SERVER=false', published_ports={})

    def network_boundaries(self, phase="initial"):
        f = self.fixture
        actual = f.verify_seal()
        address = actual['NetworkSettings']['Networks'][f.network_name]['IPAddress']
        common = native.ci.DOCKER + ['run', '--rm', '--pull=never', '--network', f.front_network,
            '--label', OWNER + '=' + f.name, '--name', f.name + '-probe-read',
            '--user=1000:1000', '--read-only', '--cap-drop=ALL', '--security-opt=no-new-privileges:true',
            '--memory=64m', '--pids-limit=32', '--entrypoint', 'curl', f.image, '-fsS',
            '--connect-timeout', '1', '--max-time', '2']
        public = command(common + ['http://c08-public:3001/api/healthz'])
        backend = command(common + [f'http://{address}:3000/api/healthz'], check=False)
        require(backend.returncode != 0, 'Ordinary client network can access private Gitea')
        self.record('W12', 'backend-unreachable-from-client-network-' + phase, exit_code=backend.returncode,
                    public_read_exit=public.returncode, backend_published_ports={},
                    client_network=f.front_name, private_network=f.network_name)

    def refresh_approval(self):
        import time
        response = self.ledger.browser.get(self.ledger.path, base_url=self.ledger.public)
        require(response.status_code == 200, 'Staging candidate cannot be read for approval renewal')
        state = response.get_json()
        with self.ledger.browser.session_transaction(base_url=self.ledger.public) as session:
            csrf = session['csrf']
        response = self.ledger.browser.post(self.ledger.path + '/approvals', base_url=self.ledger.public,
            headers={'Origin': self.ledger.public, 'X-CSRF-Token': csrf}, json={
                'expected_candidate': self.ledger.candidate_id, 'version': state['version'],
                'reason': 'Automated disposable staging approval path exercise', 'expires': int(time.time()) + 300})
        require(response.status_code == 202, 'Staging approval renewal failed')

    def denied_permit(self, label, mutate, restore, *, expected_state='rejected', family='F02'):
        from c03.app import BoundaryError, db
        from c08.models import Permit
        from c04.ledger import sha
        import secrets

        before, pr = self.refs(), self.pull()
        with self.ledger.app.app_context():
            service = self.ledger.service
            request = service.request_merge(self.ledger.setup['author'], self.ledger.candidate_id,
                'staging-negative-' + secrets.token_hex(16), self.candidate['head_sha'], self.candidate['base_sha'])
            nonce = service.issue(request.id)
            try:
                mutate(nonce)
                try:
                    service.execute(nonce)
                except BoundaryError as exc:
                    require(exc.code == 'MERGE_NOT_CONFIRMED', 'Unexpected negative permit error')
                else:
                    raise ValueError('Invalidated permit unexpectedly wrote a ref')
                db.session.refresh(request)
                permit = db.session.get(Permit, sha(nonce))
                require(request.state == expected_state and permit.state == 'burned', 'Invalidated permit was not permanently burned')
                error = request.error
            finally:
                restore()
            try:
                service.execute(nonce)
            except BoundaryError as exc:
                require(exc.code == 'PERMIT_REPLAY', 'Old permit replay did not fail closed')
            else:
                raise ValueError('Restoring a condition revived an old permit')
            require(self.refs() == before and self.pull() == pr, 'Rejected permit changed external state')
            self.burned_nonce = nonce
        self.record('F01' if label == 'expired' else family, label, before=before,
                    error=error, request_state=expected_state, permit_state='burned', replay_refused=True)

    def permit_negatives(self):
        from c03.app import BoundaryError, db
        from c04.ledger import sha
        from c08.models import Permit, Candidate
        from c04.ledger import Worker
        import time

        self.ledger.app.config['C08_ATOMIC_ADAPTER'] = self.adapter
        with self.ledger.app.app_context():
            for label, nonce in [('missing', ''), ('unknown', '0' * 64)]:
                try:
                    self.ledger.service.execute(nonce)
                except BoundaryError as exc:
                    require(exc.code in ('INVALID_PERMIT', 'PERMIT_REPLAY'), 'Unexpected missing permit decision')
                    self.record('F01', label, error=exc.code, before=self.refs())
                else:
                    raise ValueError('A missing permit was accepted')

        def expired(nonce):
            db.session.get(Permit, sha(nonce)).expires = int(time.time()) - 1
            db.session.commit()
        self.denied_permit('expired', expired, lambda: None)

        def pause(nonce):
            db.session.get(Worker, 'native-fixture-worker').revoked = True
            db.session.commit()
        def unpause():
            db.session.get(Worker, 'native-fixture-worker').revoked = False
            db.session.commit()
        self.denied_permit('worker-revoked', pause, unpause)

        old_evidence = {}
        def replace_evidence(nonce):
            row = db.session.get(Candidate, self.ledger.candidate_id)
            old_evidence.update(row.active_evidence)
            row.active_evidence = {kind: digest for kind, digest in row.active_evidence.items() if kind != 'sast'}
            db.session.commit()
        def restore_evidence():
            db.session.get(Candidate, self.ledger.candidate_id).active_evidence = old_evidence
            db.session.commit()
        self.denied_permit('required-evidence-removed', replace_evidence, restore_evidence)

        old_rule = self.ledger.service.policy['profiles']['sast']['rules_digest']
        def changed_policy(nonce):
            self.ledger.service.policy['profiles']['sast']['rules_digest'] = '0' * 64
        def restore_policy():
            self.ledger.service.policy['profiles']['sast']['rules_digest'] = old_rule
        self.denied_permit('policy-profile-changed', changed_policy, restore_policy)

        reviewer = self.ledger.setup['reviewer_name']
        def revoke(nonce):
            self.fixture.api.call('DELETE', self.fixture.base + '/collaborators/' + reviewer, expected=(204,))
        def reauthorize():
            self.fixture.api.call('PUT', self.fixture.base + '/collaborators/' + reviewer, {'permission': 'read'}, expected=(204,))
        self.denied_permit('reviewer-live-acl-revoked', revoke, reauthorize)
        self.refresh_approval()

        def maintenance(nonce):
            self.fixture.maintenance = True
        def ready():
            self.fixture.maintenance = False
        self.denied_permit('maintenance-state', maintenance, ready, family='F05')
        old_gateway = self.fixture.gateway_digest
        def drift(nonce):
            self.fixture.gateway_digest = '0' * 64
        def restore_gateway():
            self.fixture.gateway_digest = old_gateway
        self.denied_permit('gateway-policy-drift', drift, restore_gateway, family='F05')
        self.record('F05', 'maintenance-blocks-permit-writer', writer_closed=True)

    def object_and_ref_negatives(self):
        from c03.app import BoundaryError

        binding = {**self.ledger.setup['candidate'], 'head_ref': 'refs/heads/pr-success',
                   'target_ref': 'refs/heads/main', 'parents': [self.candidate['base_sha']]}
        before = self.refs()
        for label, changed in [('wrong-tree', {'candidate_tree_oid': '0' * 40}),
                               ('wrong-parent', {'parents': [self.candidate['head_sha']]})]:
            try:
                self.adapter.writer.inspect({**binding, **changed})
            except (BoundaryError, ValueError) as exc:
                self.record('F03', label, before=before, error=getattr(exc, 'code', type(exc).__name__))
            else:
                raise ValueError('Wrong candidate object accepted')
        raw = self.adapter.writer.signers.read_bytes()
        try:
            self.adapter.writer.signers.write_bytes(raw + b'\n')
            try:
                self.adapter.writer.inspect(binding)
            except BoundaryError as exc:
                require(exc.code == 'SIGNER_POLICY_CHANGED', 'Wrong signer-rotation refusal')
                self.record('F03', 'signer-policy-rotation', before=before, error=exc.code)
            else:
                raise ValueError('Signer rotation failed to invalidate the writer')
        finally:
            self.adapter.writer.signers.write_bytes(raw)
        for ref, old, moved in [('refs/heads/pr-success', self.candidate['head_sha'], self.candidate['base_sha']),
                                ('refs/heads/main', self.candidate['base_sha'], self.candidate['head_sha'])]:
            native.git(self.repo, 'update-ref', ref, moved, old)
            try:
                try:
                    self.adapter.writer.commit(binding, lambda: None)
                except BoundaryError as exc:
                    self.record('F03', 'stale-' + ref.rsplit('/', 1)[-1], before=self.refs(), error=exc.code)
                else:
                    raise ValueError('Changed Git ref was accepted')
            finally:
                native.git(self.repo, 'update-ref', ref, old, moved)
        require(self.refs() == before and not list(self.repo.rglob('*.lock')), 'Ref fault cleanup failed')

        unsigned = native.git(self.repo, '-c', 'user.name=C08 staging', '-c', 'user.email=c08@example.invalid',
                              'commit-tree', self.candidate['candidate_tree_oid'], '-p', self.candidate['base_sha'],
                              input_bytes=b'Fixed unsigned candidate rejection probe\n').decode().strip()
        native.copy_objects(self.repo, self.adapter.writer.checkout, [unsigned, '^' + self.candidate['base_sha']])
        try:
            self.adapter.writer.inspect({**binding, 'candidate_oid': unsigned})
        except (BoundaryError, ValueError, native.ci.demo.Refused) as exc:
            self.record('F03', 'unsigned-commit', before=before, unsigned_oid=unsigned,
                        error=getattr(exc, 'code', type(exc).__name__))
        else:
            raise ValueError('Unsigned candidate passed actual signature verification')

    def maintenance_checks(self):
        from c03.app import db
        from c08.models import Permit

        f = self.fixture
        before = self.refs()
        with self.ledger.app.app_context():
            permits_before = {row.nonce_digest: row.state for row in db.session.query(Permit).all()}
        require(permits_before and set(permits_before.values()) == {'burned'}, 'Recovery requires an already burned permit')
        f.maintenance = True
        command(native.ci.DOCKER + ['stop', f.gateway])
        require(not f.api_public_health(), 'User entry remained open for maintenance')

        def stop_gitea():
            current = f.checked_container(f.containers()[0])['Id']
            command(native.ci.DOCKER + ['stop', current])
            command(native.ci.DOCKER + ['rm', '-v', current])
            f.container_id = None

        validated = False
        try:
            stop_gitea()
            backup = self.local / 'offline-gitea-backup'
            backup.mkdir(mode=0o700)
            ownership = {}
            for name in ('gitea-data', 'gitea-config'):
                original = self.local / name
                ownership[name] = {str(p.relative_to(original)): (p.lstat().st_uid, p.lstat().st_gid)
                                   for p in [original, *original.rglob('*')]}
                shutil.copytree(original, backup / name, symlinks=True)
            for name in ('gitea-data', 'gitea-config'):
                target = self.local / name
                shutil.rmtree(target)
                shutil.copytree(backup / name, target, symlinks=True)
                for relative, (uid, gid) in ownership[name].items():
                    os.chown(target / relative, uid, gid, follow_symlinks=False)
            hook = self.repo / 'hooks/pre-receive.d' / __import__('b08_hooks').HOOK_NAME
            hook.unlink()
            try:
                f.hook_inventory('verify')
            except (ValueError, __import__('b08_hooks').Refused):
                pass
            else:
                raise ValueError('Missing policy hook after cold restore went undetected')
            require(not f.api_public_health(), 'Restore reopened the public entry before validation')
            f.repository_read_only = False
            f._start_container()  # Unpublished maintenance backend only.
            f.cli(['admin', 'regenerate', 'hooks'])
            inventory = f.hook_inventory('sync')
            require(inventory['repository_count'] == 1, 'Restored repository inventory differs')
            stop_gitea()
            f.repository_read_only = True
            f._start_container()
            require(self.refs() == before, 'Maintenance changed the fixed candidate refs')
            f.hook_inventory('verify')
            validated = True
        finally:
            # Failure never reopens ingress. The suite finalizer can still clean.
            if validated:
                f.maintenance = False
                command(native.ci.DOCKER + ['start', f.gateway])
                native.ci.wait_for(lambda: f.api_public_health(), timeout=20)
        f.verify_seal()
        with self.ledger.app.app_context():
            permits_after = {row.nonce_digest: row.state for row in db.session.query(Permit).all()}
        require(permits_after == permits_before, 'Gitea restore rolled back independent C08 permit state')
        self.record('F06', 'actual-hook-regenerate-resync-and-same-version-restart', before=before,
                    hook_inventory=inventory, user_ingress_closed_during_maintenance=True)
        self.record('F07', 'offline-gitea-database-and-repository-restore', before=before,
                    missing_hook_detected=True, source_config_restored=True, reopened_after_seal_verification=True)
        self.record('F08', 'independent-c08-database-not-restored', before=before,
                    permit_states_preserved=permits_after, integration_restore='unsupported-closed',
                    no_old_authorization_revived=True)

    def prepare(self, *, expect_unknown):
        f = self.fixture
        f.gateway_digest = native.sha((ROOT / 'services/integration/c08/staging.Caddyfile').read_bytes())
        f.config_digest = native.sha((f.local / 'gitea-config/app.ini').read_bytes())
        f.hook_inventory('sync')
        f.verify_seal()
        self.adapter.verify_storage = f.verify_seal
        native.git(self.repo, 'update-ref', 'refs/tags/c08-baseline', self.candidate['base_sha'], '0' * 40)
        self.ordinary_entries()
        self.git_entries()
        self.network_boundaries()
        self.permit_negatives()
        self.object_and_ref_negatives()
        self.maintenance_checks()
        self.network_boundaries('restored')
        self.refresh_approval()
        self.record('W10', 'read-only-storage-and-exact-config', repository_read_only=True,
                    configuration_sha256=f.config_digest, gateway_sha256=f.gateway_digest,
                    hook_inventory=f.hook_inventory('verify'))
        self.record('W11', 'metadata-credential-confined-to-private-control',
                    public_marker_writes='explicit-403', private_metadata_transport='container-loopback-stdin',
                    backend_published_ports={})
        original = self.adapter.writer.commit

        def commit(binding, final_check):
            def checked():
                before = self.refs()
                for ref, old, replacement in [('refs/heads/main', binding['base_sha'], binding['head_sha']),
                                              ('refs/heads/pr-success', binding['head_sha'], binding['base_sha'])]:
                    result = command(['/usr/bin/git', '-c', 'safe.directory=' + str(self.repo),
                                      '--git-dir=' + str(self.repo), '-c', 'core.hooksPath=/dev/null',
                                      'update-ref', ref, replacement, old], check=False)
                    require(result.returncode != 0 and self.refs() == before, 'Concurrent ref update escaped prepared Git locks')
                    self.record('F04', 'locked-' + ref.rsplit('/', 1)[-1], before=before,
                                exit_code=result.returncode, stderr_sha256=native.sha(result.stderr))
                attempt = self.public('POST', '/api/v1' + f.base + '/pulls/1/merge', self.roles['site-admin'],
                                      {'do': 'manually-merged', 'merge_commit_id': binding['candidate_oid']})
                require(attempt.status_code == 403 and attempt.content == MARKER and self.refs() == before,
                        'Concurrent administrator metadata write escaped ingress')
                self.record('F04', 'concurrent-admin-metadata', before=before, http_status=403, marker=True)
                final_check()
            return original(binding, checked)
        self.adapter.writer.commit = commit
        if expect_unknown:
            # Real Gitea authorization failure after the Git transaction, not a
            # synthetic exception: remove the dedicated marker's repository ACL.
            f.api.call('DELETE', f.base + '/collaborators/c08-fixture-marker', expected=(204,))
        return self.adapter

    def finish(self, approval, *, expect_unknown):
        f = self.fixture
        f.verify_seal()
        require(not list(self.repo.rglob('*.lock')), 'Prepared Git locks were left behind')
        if expect_unknown:
            result = approval['merge']
            require(result['request_state'] == 'unknown' and result['permit_state'] == 'burned'
                    and result['permit_replay_refused'], 'Unknown merge result was laundered into success')
            require(self.refs()['refs/heads/main'] == self.candidate['candidate_oid'] and self.pull()['merged'] is False,
                    'Expected exact Git write with missing Gitea metadata was not observed')
            self.record('F09', 'revoked-marker-produces-unknown-burned-result',
                        request_state='unknown', permit_state='burned', replay_refused=True,
                        target_sha=self.candidate['candidate_oid'], metadata_merged=False)
            replacement = self.create_writer('c08-fixture-marker-rotated')
            rotated = PrivateAPI(f, replacement)
            rotated.call('POST', f.base + '/pulls/1/merge', {'do': 'manually-merged',
                         'merge_commit_id': self.candidate['candidate_oid']}, expected=(200,))
            from c08.gitea_observer import verify_merged
            with self.ledger.app.app_context():
                row = self.ledger.service.lock(self.ledger.candidate_id)
                readback = verify_merged(self.ledger.ledger.actor_client(None, f.repo['id']), row.binding,
                                         self.ledger.service.policy)
            # External reconciliation does not manufacture a new usable nonce
            # or mutate the still-unknown request via an unsupported interface.
            self.record('F09', 'rotated-marker-exact-external-reconciliation', readback=readback,
                        request_state='unknown', permit_state='burned', automatic_retry=False)
        else:
            readback = approval['merge']
            require(readback['merged'] and readback['state'] == 'closed'
                    and readback['target_sha'] == readback['merge_commit_sha'] == self.candidate['candidate_oid']
                    and readback['permit_replay_refused'], 'Exact staging merge readback failed')
            self.record('F10', 'exact-permit-write-readback-and-replay-refusal',
                        readback=readback, permit_state='consumed', request_state='merged')
        return {'result': 'PASS', 'scope': 'fixed-candidate-staging-only',
                'gateway_image': f.caddy_image, 'gateway_digest': f.gateway_digest,
                'gitea_image': f.image, 'gitea_image_id': f.verify_seal()['Image'],
                'gateway_image_id': json.loads(command(native.ci.DOCKER + ['inspect', f.gateway]).stdout)[0]['Image'],
                'docker_version': command(native.ci.DOCKER + ['version', '--format', '{{.Server.Version}}']).stdout.decode().strip(),
                'gitea_configuration_digest': f.config_digest,
                'checks': len(f.staging_records), 'independent_human_review': 'NOT_RUN'}
