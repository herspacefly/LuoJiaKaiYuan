"""Reproduce AC-API on disposable B02 images, never on the maintenance stack."""
import argparse
import base64
import copy
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import ssl
import sys
import tempfile
import threading
import time

from .client import Client, GiteaError, UrllibTransport
from . import probe

ROOT = Path(__file__).resolve().parents[3]
LOCAL = ROOT / 'services/integration/.local'
# Reuse the reviewed B02 model/Engine checks; no platform secret is read.
sys.path.insert(0, str(ROOT / 'infra/platform'))
import manage  # noqa: E402


def require(value, code):
    if not value:
        raise GiteaError(code)


def successful(result, code):
    if result.returncode and LOCAL.is_dir():
        fd, _ = tempfile.mkstemp(prefix='diagnostic-', suffix='.txt', dir=LOCAL)
        with os.fdopen(fd, 'w') as stream:
            stream.write(result.stdout + '\n' + result.stderr)
    require(result.returncode == 0, code)
    return result.stdout


def guard(profile, folder, project):
    require(re.fullmatch(r'luojia-c02-[0-9a-f]{12}', project) and profile.get('name') == project,
            'UNOWNED_PROJECT')
    require(folder.parent.resolve() == LOCAL.resolve() and folder.name.startswith('c02-')
            and not folder.is_symlink(), 'UNOWNED_DIRECTORY')
    manage.secure_path(folder, True)
    require(set(profile['services']) == {'gitea', 'postgres', 'caddy'}, 'UNEXPECTED_SERVICES')
    volumes = {'postgres_data', 'gitea_data', 'gitea_config', 'caddy_data', 'caddy_config'}
    require(profile['volumes'] == {n: {'name': project + '_' + n} for n in volumes}, 'SHARED_VOLUMES')
    require(profile['networks'] == {n: {'name': project + '_' + n, 'internal': n != 'ingress'}
                                  for n in ('data', 'edge', 'ingress')}, 'SHARED_NETWORKS')
    refs = manage.image_refs(manage.load_lock())
    for name, service in profile['services'].items():
        require(service['image'] == refs[name] and service['platform'] == 'linux/amd64', 'IMAGE_DRIFT')
        require(service.get('read_only') is True and service.get('cap_drop') == ['ALL']
                and service.get('security_opt') == ['no-new-privileges:true'], 'UNSAFE_CONTAINER')
        require(not any(service.get(k) for k in ('privileged', 'cap_add', 'network_mode', 'pid',
                                                'ipc', 'devices', 'volumes_from')), 'UNSAFE_NAMESPACE')
        require(set(service['networks']) == {'postgres': {'data'}, 'gitea': {'data', 'edge'},
                                            'caddy': {'edge', 'ingress'}}[name], 'SHARED_NETWORKS')
        require(service.get('user') == '1000:1000' if name != 'caddy' else True, 'UNSAFE_USER')
        for key, ceiling in zip(('mem_limit', 'cpus', 'pids_limit'),
                                {'postgres': (1024**3, 1, 128), 'gitea': (2*1024**3, 2, 256),
                                 'caddy': (256*1024**2, .5, 64)}[name]):
            require(0 < float(service.get(key, 0)) <= ceiling, 'UNBOUNDED_CONTAINER')
        for mount in service.get('volumes', []):
            require(mount['type'] in ('bind', 'volume'), 'UNSAFE_MOUNT')
            if mount['type'] == 'volume':
                require(mount['source'] in volumes, 'SHARED_VOLUMES')
            else:
                require(mount.get('read_only') and Path(mount['source']) in {
                    folder/'app.ini', folder/'Caddyfile', manage.ROOT/'postgres-init.sh'}, 'UNSAFE_MOUNT')
        if name != 'caddy':
            require(not service.get('ports'), 'DIRECT_PORT')
    ports = profile['services']['caddy'].get('ports', [])
    require(len(ports) == 1 and ports[0]['host_ip'] == '127.0.0.1' and ports[0]['target'] == 8443
            and ports[0]['protocol'] == 'tcp' and 1024 < int(ports[0]['published']) < 65536, 'NONLOCAL_PORT')
    require(set(profile['secrets']) == set(manage.SECRET_NAMES), 'SHARED_SECRETS')
    for name, entry in profile['secrets'].items():
        require(entry == {'file': str(folder/'secrets'/name), 'name': project+'_'+name}, 'SHARED_SECRETS')


def make_profile(folder, project, port):
    refs = manage.image_refs(manage.load_lock())
    env = {k: v for k, v in os.environ.items() if not k.startswith('COMPOSE_')}
    env.update({name.upper()+'_IMAGE': ref for name, ref in refs.items()})
    env.update(COMPOSE_PROJECT_NAME='luojia-b02-' + secrets.token_hex(4), PLATFORM_HOST='localhost', HTTPS_PORT='8443')
    model = json.loads(successful(manage.run(['docker', 'compose', '--env-file', '/dev/null',
        '-f', str(manage.ROOT/'compose.yaml'), 'config', '--format', 'json'], env=env), 'BASELINE_CONFIG_FAILED'))
    manage.validate_model(model, refs)
    profile = copy.deepcopy(model)
    profile['name'] = project
    profile['volumes'] = {n: {'name': project+'_'+n} for n in model['volumes']}
    profile['networks'] = {n: {'name': project+'_'+n, 'internal': n != 'ingress'} for n in model['networks']}
    values = {n: secrets.token_hex(32) for n in manage.SECRET_NAMES}
    values['oauth2_jwt_secret'] = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b'=').decode()
    (folder/'secrets').mkdir(mode=0o700)
    for name, value in values.items():
        manage.private_file(folder/'secrets'/name, value+'\n')
    profile['secrets'] = {n: {'file': str(folder/'secrets'/n), 'name': project+'_'+n} for n in values}
    text = (manage.ROOT/'gitea.app.ini').read_text()
    for key, value in {'__PLATFORM_HOST__': 'localhost', '__ROOT_URL__': f'https://localhost:{port}/',
                       '__GITEA_DB_PASSWORD__': values['gitea_db_password']}.items():
        text = text.replace(key, value)
    text = text.replace('MAX_CREATION_LIMIT = 0', 'MAX_CREATION_LIMIT = 10')
    require(not re.search(r'__[A-Z_]+__', text), 'UNRESOLVED_CONFIG')
    manage.private_file(folder/'app.ini', text)
    # All repository writes occur only in this disposable project. Native Git,
    # Actions, hooks, registration, SSH, packages and the main proxy stay closed.
    caddy = '''{
 admin off
 auto_https disable_redirects
 skip_install_trust
}
https://localhost:8443 {
 tls internal
 request_body {
  max_size 1MB
 }
 @api path /api/v1/* /swagger.v1.json
 handle @api {
  reverse_proxy gitea:3000
 }
 handle {
  respond 403
 }
}
http://127.0.0.1:8080 {
 handle /healthz {
  rewrite * /api/healthz
  reverse_proxy gitea:3000
 }
 handle {
  respond 404
 }
}
'''
    manage.private_file(folder/'Caddyfile', caddy)
    # No secrets in this file. Root Caddy drops DAC_OVERRIDE and therefore needs
    # world-read on this bind, as with B02's tracked 0644 Caddyfile. Parent is0700.
    (folder/'Caddyfile').chmod(0o644)
    for name, service in profile['services'].items():
        for mount in service.get('volumes', []):
            if mount['type'] == 'bind' and mount['target'] == '/etc/gitea/app.ini':
                mount['source'] = str(folder/'app.ini')
            if mount['type'] == 'bind' and mount['target'] == '/etc/caddy/Caddyfile':
                mount['source'] = str(folder/'Caddyfile')
        if name == 'caddy':
            service['ports'] = [{'host_ip': '127.0.0.1', 'published': str(port), 'target': 8443, 'protocol': 'tcp'}]
    guard(profile, folder, project)
    return profile


class FixtureAPI:
    """Operator-only fixture setup. Kept out of the client/probe API surface."""
    def __init__(self, base, ca):
        self.base = base
        self.transport = UrllibTransport(ca)

    def call(self, method, path, payload=None, *, token=None, basic=None, expected=(200, 201)):
        require(path.startswith('/') and not any(c in path for c in ('?', '#', '%', '..')), 'UNSAFE_FIXTURE_PATH')
        headers = {'Content-Type': 'application/json'}
        if token: headers['Authorization'] = 'token ' + token
        if basic: headers['Authorization'] = 'Basic ' + base64.b64encode(':'.join(basic).encode()).decode()
        data = None if payload is None else json.dumps(payload).encode()
        response = self.transport(method, self.base+path, headers, data, 10, 2*1024*1024)
        if response.status not in expected:
            # Paths contain only our fixed fixture names and numeric token IDs.
            # Raw bodies remain in ignored private diagnostics for local analysis.
            if LOCAL.is_dir():
                fd, _ = tempfile.mkstemp(prefix='diagnostic-api-', suffix='.json', dir=LOCAL)
                with os.fdopen(fd, 'w') as stream:
                    json.dump({'method': method, 'path': path, 'status': response.status,
                               'body': response.body.decode(errors='replace')}, stream)
            raise GiteaError('FIXTURE_HTTP_FAILURE', response.status)
        return json.loads(response.body) if response.body else None


class FaultProxy:
    """HTTPS fixture gateway to a real upstream; injected failures are labelled."""
    def __init__(self, upstream, upstream_ca, cert, key):
        self.mode, self.statuses, self.times = 'healthy', [], []
        self.upstream, self.ca = upstream, upstream_ca
        self.started = 0
        outer = self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_GET(self):
                if self.path != '/api/v1/user':
                    self.send_error(404); return
                outer.times.append(time.monotonic())
                mode = outer.mode
                if mode == 'disconnect':
                    outer.statuses.append(None); self.close_connection = True; return
                if mode == 'timeout':
                    outer.statuses.append(None); time.sleep(.2); self.close_connection = True; return
                status = 429 if mode == 'rate' and time.monotonic()-outer.started < 1 else (
                    503 if mode == 'unavailable' or (mode == 'recover503' and len(outer.times) == 1) else 200)
                if status == 200:
                    transport = Client(outer.upstream, lambda: None, ca_file=outer.ca, retries=0)._transport
                    headers = {'Accept': 'application/json'}
                    if self.headers.get('Authorization'): headers['Authorization'] = self.headers['Authorization']
                    try:
                        response = transport('GET', outer.upstream+'/user', headers, None, 2, 65536)
                        status, body = response.status, response.body
                    except GiteaError:
                        status, body = 502, b'{}'
                else:
                    body = b'{}'
                outer.statuses.append(status)
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(body)))
                if status in (429, 503): self.send_header('Retry-After', '1' if status == 429 else '0')
                self.end_headers(); self.wfile.write(body)
            def do_POST(self):
                outer.times.append(time.monotonic()); outer.statuses.append(503)
                self.send_response(503); self.send_header('Content-Length', '0'); self.end_headers()
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        self.server.socket = context.wrap_socket(self.server.socket, server_side=True)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f'https://localhost:{self.server.server_port}/api/v1'

    def reset(self, mode):
        self.mode, self.statuses, self.times, self.started = mode, [], [], time.monotonic()

    def close(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()


def exercise_faults(base, ca, token, folder):
    successful(manage.run(['openssl', 'req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:P-256',
        '-nodes', '-days', '1', '-subj', '/CN=localhost', '-addext', 'subjectAltName=DNS:localhost,IP:127.0.0.1',
        '-keyout', str(folder/'fault.key'), '-out', str(folder/'fault.crt')]), 'FAULT_TLS_SETUP_FAILED')
    (folder/'fault.key').chmod(0o600)
    gateway = FaultProxy(base, ca, str(folder/'fault.crt'), str(folder/'fault.key'))
    results = []
    try:
        for mode, expected, attempts in [('rate', None, 2), ('recover503', None, 2),
                ('unavailable', 'UPSTREAM_FAILURE', 3), ('disconnect', 'UPSTREAM_UNAVAILABLE', 3),
                ('timeout', 'UPSTREAM_TIMEOUT', 3)]:
            gateway.reset(mode)
            waits = []
            def sleep(seconds):
                waits.append(seconds); time.sleep(seconds)
            client = Client(gateway.base, lambda: token, ca_file=folder/'fault.crt',
                            timeout=.05 if mode == 'timeout' else 2, sleep=sleep)
            code = None
            try:
                value = client.get('/user')
                require(type(value.get('id')) is int and value['id'] > 0, 'FAULT_RECOVERY_WRONG_IDENTITY')
            except GiteaError as exc:
                code = exc.code
            require(code == expected and len(gateway.times) == attempts, 'FAULT_EXPECTATION_FAILED')
            if mode == 'rate':
                require(waits == [1] and gateway.times[1]-gateway.times[0] >= .95, 'EARLY_RATE_RETRY')
            results.append({'case': mode, 'result': 'PASS', 'code': code, 'http_statuses': list(gateway.statuses),
                            'attempts': attempts, 'wait_seconds': waits})
        gateway.reset('unavailable')
        try:
            Client(gateway.base, lambda: token, ca_file=folder/'fault.crt').create_test_tag('c02-owner', '.github', 'c02-no-retry', 'a'*40)
            raise GiteaError('POST_SHOULD_HAVE_FAILED')
        except GiteaError as exc:
            require(exc.status == 503 and len(gateway.times) == 1, 'POST_RETRIED')
        results.append({'case': 'post_not_retried', 'result': 'PASS', 'http_statuses': [503], 'attempts': 1})
    finally:
        gateway.close()
    return {'kind': 'real_gitea_with_controlled_https_fault_proxy', 'result': 'PASS',
            'rate_policy': 'GET self-identity: deny for first 1s with 429 and Retry-After:1, then forward to Gitea',
            'limit': 'Test-only proxy policy; no claim that maintenance or native Gitea rate limiting is deployed', 'cases': results}


def verify(source_commit):
    actual_head = successful(manage.run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD']), 'SOURCE_UNAVAILABLE').strip()
    require(source_commit == actual_head, 'SOURCE_COMMIT_MISMATCH')
    inputs = ['services/integration/luojia_gitea', 'services/integration/tests', 'infra/platform']
    require(manage.run(['git', '-C', str(ROOT), 'diff', '--quiet', source_commit, '--', *inputs]).returncode == 0,
            'SOURCE_TREE_DIRTY')
    handoff = json.loads((ROOT/'docs/planning/ai-handoffs/T-B02/handoff.json').read_text())
    probe.check_b02({'b02_source_commit': handoff['source_commit']})
    manage.require_engine()
    if LOCAL.exists(): manage.secure_path(LOCAL, True)
    else: LOCAL.mkdir(mode=0o700)
    folder = Path(tempfile.mkdtemp(prefix='c02-', dir=LOCAL))
    project = 'luojia-c02-' + secrets.token_hex(6)
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0)); port = listener.getsockname()[1]
    report = {'kind': 'real_integration', 'task_id': 'T-C02', 'acceptance_id': 'AC-API', 'result': 'FAIL',
              'source_commit': source_commit, 'b02_source_commit': handoff['source_commit'],
              'checked_at_utc': datetime.now(timezone.utc).isoformat(), 'project': project,
              'scope': 'Disposable B02-pinned Gitea/PostgreSQL/Caddy; reviewed text fixtures only; no builds or repository code execution',
              'checks': [], 'images': manage.image_refs(manage.load_lock())}
    report['tested_file_sha256'] = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                   for p in sorted((ROOT/'services/integration/luojia_gitea').glob('*.py'))}
    attempted = False
    try:
        profile = make_profile(folder, project, port)
        config_path = folder/'compose.json'; manage.private_file(config_path, json.dumps(profile))
        def compose(args, **kwargs):
            guard(profile, folder, project)
            manage.secure_path(config_path)
            require(json.loads(config_path.read_text()) == profile, 'CONFIG_DRIFT')
            return manage.run(['docker', 'compose', '--project-name', project, '--env-file', '/dev/null', '-f', str(config_path), *args], **kwargs)
        for kind in ('container', 'network', 'volume'):
            args = ['docker', kind, 'ls', '-q', '--filter', 'label=com.docker.compose.project='+project]
            if kind == 'container': args.insert(3, '--all')
            require(not successful(manage.run(args), 'OWNERSHIP_INSPECTION_FAILED').strip(), 'PREEXISTING_RESOURCES')
        attempted = True
        started = compose(['up', '-d', '--wait', '--wait-timeout', '180'], timeout=240)
        if started.returncode:
            logs = compose(['logs', '--no-color', '--tail', '30', 'postgres', 'gitea', 'caddy'])
            fd, _ = tempfile.mkstemp(prefix='diagnostic-startup-', suffix='.txt', dir=LOCAL)
            with os.fdopen(fd, 'w') as stream: stream.write(logs.stdout + '\n' + logs.stderr)
        successful(started, 'DISPOSABLE_START_FAILED')
        ids = successful(compose(['ps', '--all', '--quiet']), 'RUNTIME_INSPECTION_FAILED').split()
        require(len(ids) == 3, 'UNEXPECTED_RUNTIME')
        actual = json.loads(successful(manage.run(['docker', 'inspect', *ids]), 'RUNTIME_INSPECTION_FAILED'))
        report['runtime'] = []
        for container in actual:
            labels = container['Config']['Labels']
            name = labels.get('com.docker.compose.service')
            require(labels.get('com.docker.compose.project') == project and name in profile['services'], 'UNOWNED_CONTAINER')
            service_config, host = profile['services'][name], container['HostConfig']
            require(container['Config']['Image'] == service_config['image'] and container['State']['Running']
                    and host['ReadonlyRootfs'] and not host['Privileged'] and host['CapDrop'] == ['ALL'], 'UNSAFE_RUNTIME')
            require(set(container['NetworkSettings']['Networks']) == {project+'_'+n for n in service_config['networks']}, 'SHARED_RUNTIME_NETWORK')
            for mount in container['Mounts']:
                if mount['Type'] == 'volume':
                    require(mount['Name'] in {v['name'] for v in profile['volumes'].values()}, 'SHARED_RUNTIME_VOLUME')
            report['runtime'].append({'service': name, 'image': service_config['image'], 'health': container['State'].get('Health', {}).get('Status'),
                                      'read_only': True, 'privileged': False, 'cap_drop': host['CapDrop'],
                                      'networks': sorted(container['NetworkSettings']['Networks'])})
        successful(compose(['cp', 'caddy:/data/caddy/pki/authorities/local/root.crt', str(folder/'ca.crt')]), 'CA_EXPORT_FAILED')
        ca = str(folder/'ca.crt'); base = f'https://localhost:{port}/api/v1'
        api = FixtureAPI(base, ca)
        require(api.call('GET', '/version')['version'] == '28.3.0', 'VERSION_MISMATCH')
        report['actual_version'] = '28.3.0'
        report['ca_sha256_der'] = hashlib.sha256(ssl.PEM_cert_to_DER_cert(Path(ca).read_text())).hexdigest()
        def cli(args):
            return successful(compose(['exec', '-T', 'gitea', '/usr/local/bin/gitea', '-c', '/etc/gitea/app.ini',
                                       'admin', 'user', *args]), 'FIXTURE_CLI_FAILED')
        passwords = {}
        for name in ('c02-owner', 'c02-outsider'):
            output = cli(['create', '--username', name, '--email', name+'@example.invalid',
                          '--random-password', '--random-password-length', '40', '--must-change-password=false'])
            matches = re.findall(r"^generated random password is '(.*)'$", output, re.MULTILINE)
            require(len(matches) == 1 and len(matches[0]) >= 32, 'PASSWORD_FORMAT_INVALID')
            passwords[name] = matches[0]
        scopes = {'reader': ['read:user', 'read:repository', 'read:issue'],
                  'writer': ['read:user', 'write:repository', 'read:issue'],
                  'outsider': ['read:user', 'read:repository'], 'revocable': ['read:user']}
        tokens, token_ids = {}, {}
        for role, permissions in scopes.items():
            name = 'c02-outsider' if role == 'outsider' else 'c02-owner'
            entry = api.call('POST', f'/users/{name}/tokens', {'name': 'c02-'+role, 'scopes': permissions},
                             basic=(name, passwords[name]))
            tokens[role], token_ids[role] = entry.get('sha1') or entry.get('token'), entry['id']
            require(isinstance(tokens[role], str) and len(tokens[role]) >= 20, 'TOKEN_FORMAT_INVALID')
        report['token_scopes'] = scopes
        setup = api.call('POST', '/users/c02-owner/tokens',
                         {'name': 'c02-fixture-setup', 'scopes': ['write:user', 'write:repository', 'write:issue']},
                         basic=('c02-owner', passwords['c02-owner']))
        writer = setup.get('sha1') or setup.get('token')
        repos = []
        for name in ('.github', '.gitea', '-demo', 'private'):
            repos.append(api.call('POST', '/user/repos', {'name': name, 'private': True, 'auto_init': True,
                            'default_branch': 'main'}, token=writer))
        path = '/repos/c02-owner/.github'
        target = api.call('GET', path+'/branches/main', token=writer)['commit']['id']
        pulls = []
        for index in (1, 2):
            branch = 'c02-branch-'+str(index)
            api.call('POST', path+'/branches', {'new_branch_name': branch, 'old_branch_name': 'main'}, token=writer)
            api.call('POST', path+'/contents/c02-'+str(index)+'.txt', {'branch': branch,
                     'content': base64.b64encode(b'Harmless C02 API fixture.\n').decode(), 'message': 'C02 fixture'}, token=writer)
            pulls.append(api.call('POST', path+'/pulls', {'head': branch, 'base': 'main', 'title': 'C02 fixture '+str(index)}, token=writer))
        api.call('DELETE', '/users/c02-owner/tokens/'+str(setup['id']),
                 basic=('c02-owner', passwords['c02-owner']), expected=(204,))
        report['fixture_setup_identity'] = 'non-admin owner with write:user/write:repository/write:issue; setup token revoked before probe'
        manifest = {'fixture_label': project, 'api_base': base, 'expected_version': '28.3.0',
            'b02_source_commit': handoff['source_commit'], 'confirmed_test_instance': True,
            'allow_http_loopback': False, 'owner': 'c02-owner', 'repository': '.github',
            'private_owner': 'c02-owner', 'private_repository': 'private', 'target_sha': target,
            'tag_prefix': 'c02-'+secrets.token_hex(4), 'expected_repository_ids': [r['id'] for r in repos],
            'expected_pull_ids': [p['id'] for p in pulls], 'tokens': {r: 'C02_'+r.upper()+'_TOKEN' for r in tokens}}
        manifest_path = folder/'manifest.json'; manage.private_file(manifest_path, json.dumps(manifest))
        probe.load_manifest(manifest_path); probe.check_b02(manifest)
        probe_env = {k: v for k, v in os.environ.items() if not k.startswith('C02_')}
        probe_env.update({manifest['tokens'][r]: t for r, t in tokens.items()})
        probe_env['PYTHONPATH'] = str(ROOT/'services/integration')
        common = [sys.executable, '-m', 'luojia_gitea.probe', '--manifest', str(manifest_path),
                  '--source-commit', source_commit, '--ca-file', ca]
        before = folder/'baseline.json'
        baseline_run = manage.run(common+['--phase', 'baseline', '--allow-test-write', '--report', str(before)], env=probe_env)
        report['baseline'] = json.loads(before.read_text())
        require(baseline_run.returncode == 0 and report['baseline']['result'] == 'PASS', 'BASELINE_FAILED')
        # Owner-authenticated operator action. The client/probe cannot revoke or
        # mint tokens. The very same original credential remains in probe_env.
        api.call('DELETE', '/users/c02-owner/tokens/'+str(token_ids['revocable']),
                 basic=('c02-owner', passwords['c02-owner']), expected=(204,))
        report['revocation'] = {'operator': 'disposable account owner via official API', 'token_id': token_ids['revocable'],
                                'same_original_token_used': probe_env[manifest['tokens']['revocable']] == tokens['revocable'],
                                'revoked_at_utc': datetime.now(timezone.utc).isoformat()}
        after = folder/'revoked.json'
        successful(manage.run(common+['--phase', 'revoked', '--baseline-report', str(before), '--report', str(after)], env=probe_env), 'REVOCATION_FAILED')
        report['revoked'] = json.loads(after.read_text())
        client = Client(base, lambda: tokens['reader'], ca_file=ca)
        require(client.get('/user')['is_admin'] is False, 'ADMIN_CREDENTIAL_REJECTED')
        for repo in repos[:3]: require(client.repository('c02-owner', repo['name'])['id'] == repo['id'], 'REPOSITORY_NAME_REGRESSION')
        report['checks'].append({'case': 'legal_repository_names', 'result': 'PASS', 'names': [r['name'] for r in repos[:3]]})
        try:
            Client(base, lambda: tokens['reader'], retries=0).get('/user')
            raise GiteaError('UNTRUSTED_CA_ACCEPTED')
        except GiteaError as exc:
            require(exc.code == 'TLS_VERIFICATION_FAILED', 'CA_REJECTION_NOT_PROVEN')
        report['checks'].append({'case': 'untrusted_ca_rejected', 'result': 'PASS', 'code': 'TLS_VERIFICATION_FAILED'})
        report['faults'] = exercise_faults(base, ca, tokens['reader'], folder)
        report['fixture'] = {'repository_ids_from_create_receipts': manifest['expected_repository_ids'],
                             'pull_ids_from_create_receipts': manifest['expected_pull_ids'], 'target_sha': target,
                             'ids_not_derived_from_tested_pagination': True, 'frozen_during_pagination': True}
        serialized = json.dumps(report)
        require(not any(value in serialized for value in [*tokens.values(), *passwords.values(), writer]), 'CREDENTIAL_IN_REPORT')
        report['credentials_redaction_check'] = 'PASS: no generated credential value in report'
        report['result'] = 'PASS'
    except (GiteaError, manage.Refused, OSError, ValueError, KeyError, TypeError) as exc:
        report['code'] = exc.code if isinstance(exc, GiteaError) else type(exc).__name__
        if isinstance(exc, GiteaError) and exc.status: report['http_status'] = exc.status
        # Safe structural diagnostic only, never stdout/stderr or upstream bodies.
    finally:
        if attempted:
            try:
                successful(compose(['down', '--volumes', '--timeout', '30'], timeout=120), 'CLEANUP_FAILED')
                for kind in ('container', 'volume', 'network'):
                    args = ['docker', kind, 'ls', '-q', '--filter', 'label=com.docker.compose.project='+project]
                    if kind == 'container': args.insert(3, '--all')
                    require(not successful(manage.run(args), 'CLEANUP_INSPECTION_FAILED').strip(), 'CLEANUP_REMAINS')
                report['cleanup'] = {'result': 'PASS', 'removed': 'only own disposable containers/networks/volumes/credentials'}
                shutil.rmtree(folder)
            except (GiteaError, manage.Refused, OSError, ValueError):
                report.update(result='FAIL', cleanup={'result': 'FAIL', 'retained_directory': str(folder)})
        else:
            shutil.rmtree(folder)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--allow-disposable-write', action='store_true')
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        require(args.allow_disposable_write and re.fullmatch(r'[0-9a-f]{40}', args.source_commit), 'EXPLICIT_AUTHORIZATION_REQUIRED')
        report = verify(args.source_commit)
    except (GiteaError, manage.Refused, OSError, ValueError, KeyError, TypeError) as exc:
        report = {'task_id': 'T-C02', 'kind': 'real_integration', 'result': 'BLOCKED',
                  'code': exc.code if isinstance(exc, GiteaError) else type(exc).__name__}
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n')
    print(report['result'], report.get('code', ''))
    return 0 if report['result'] == 'PASS' else 2 if report['result'] == 'BLOCKED' else 1


if __name__ == '__main__':
    sys.exit(main())
