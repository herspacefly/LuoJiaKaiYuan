#!/usr/bin/env python3
"""Verify T-B03 core collaboration in an owned, disposable Gitea stack.

The probe uses only generated repositories and text, never executes repository
content, never joins the maintenance project, and removes only its random
Compose project. Credentials live in a private task-owned temporary directory
and are never printed or written to the report.
"""
from __future__ import annotations

import argparse
import base64
import configparser
import copy
from datetime import datetime, timezone
import hashlib
import http.cookiejar
import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import ssl
import stat
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

import manage
from repository_onboarding import render as render_config


POLICY_PATH = manage.ROOT / 'collaboration-policy.json'
PROJECT_PATTERN = re.compile(r'luojia-b03-collab-[0-9a-f]{12}')
FOLDER_PREFIX = 'collaboration-probe-'
FOLDER_NAME = FOLDER_PREFIX + 'tb03'
PROBE_PARENT = Path('/private/tmp') if Path('/private/tmp').is_dir() else Path(tempfile.gettempdir()).resolve()
SIGNING_KEY_PATH = '/var/lib/gitea/signing/gitea_signing_key.pub'
GITEA_COMMAND = (
    'umask 077; mkdir -p /var/lib/gitea/git /var/lib/gitea/custom /var/lib/gitea/signing /tmp/gitea; '
    'cp /run/secrets/gitea_signing_key /var/lib/gitea/signing/gitea_signing_key; '
    'cp /run/secrets/gitea_signing_key.pub /var/lib/gitea/signing/gitea_signing_key.pub; '
    'chmod 600 /var/lib/gitea/signing/gitea_signing_key /var/lib/gitea/signing/gitea_signing_key.pub; '
    'exec /usr/local/bin/gitea -c /etc/gitea/app.ini web')
ROLE_USERNAMES = {
    'nonmember': 'b03-outsider',
    'read': 'b03-reader',
    'write': 'b03-writer',
    'admin': 'b03-admin',
}
TOKEN_SCOPES = {
    'nonmember': ['read:repository', 'read:organization', 'read:issue', 'write:user'],
    'read': ['read:repository', 'read:organization', 'write:issue', 'write:user'],
    'write': ['write:repository', 'read:organization', 'write:issue', 'write:user'],
    'admin': ['write:repository', 'read:organization', 'write:issue', 'write:user'],
    'bootstrap': ['all'],
}
EXPECTED_IMAGE_REFS = manage.image_refs(manage.load_lock())
MAX_HTTP_BODY = 4 * 1024 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Audit:
    def __init__(self):
        self.checks = []

    def pass_(self, check_id, category, actual):
        self.checks.append({'id': check_id, 'category': category, 'result': 'PASS', 'actual': actual})

    def not_run(self, check_id, category, actual):
        self.checks.append({'id': check_id, 'category': category, 'result': 'NOT_RUN', 'actual': actual})


def require(condition, message):
    if not condition:
        raise manage.Refused(message)


def read_policy(path=POLICY_PATH):
    policy = json.loads(path.read_text())
    require(policy.get('version') == 'tb03-collaboration-v1', 'unsupported collaboration policy version')
    roles = policy.get('roles')
    require(isinstance(roles, list) and [item.get('name') for item in roles] ==
            ['anonymous', 'nonmember', 'read', 'write', 'admin'], 'five-role order/profile changed')
    require({item['name']: item.get('username') for item in roles} ==
            {'anonymous': None, **ROLE_USERNAMES}, 'five-role usernames changed')
    require({item['name']: item.get('expected_private_permission') for item in roles} ==
            {'anonymous': 'none', 'nonmember': 'none', 'read': 'read', 'write': 'write', 'admin': 'admin'},
            'role permission expectations changed')
    organization = policy.get('organization', {})
    require(organization.get('name') == 'b03-collaboration' and organization.get('visibility') == 'public',
            'organization fixture changed')
    require([(item.get('name'), item.get('permission'), item.get('member')) for item in organization.get('teams', [])] == [
        ('readers', 'read', 'b03-reader'),
        ('writers', 'write', 'b03-writer'),
        ('administrators', 'admin', 'b03-admin'),
    ], 'organization team matrix changed')
    require(policy.get('repositories') == [
        {'name': 'public-collaboration', 'private': False},
        {'name': 'private-collaboration', 'private': True},
    ], 'public/private repository fixtures changed')
    branch = policy.get('branch_policy', {})
    required_branch = {
        'rule_name': 'main', 'enable_push': False, 'enable_force_push': False,
        'enable_force_push_allowlist': False, 'enable_push_whitelist': False,
        'enable_merge_whitelist': False, 'enable_status_check': False,
        'status_check_contexts': [], 'required_approvals': 1,
        'dismiss_stale_approvals': True, 'ignore_stale_approvals': False,
        'block_on_rejected_reviews': True, 'block_on_outdated_branch': True,
        'block_on_official_review_requests': True, 'block_admin_merge_override': True,
        'require_signed_commits': True,
    }
    require(branch == required_branch, 'branch protection must stay fail-closed without fake status contexts')
    merge = policy.get('merge_policy', {})
    require(merge == {
        'allow_merge_commits': False, 'allow_rebase': False, 'allow_rebase_explicit': False,
        'allow_squash_merge': True, 'allow_fast_forward_only_merge': False,
        'default_merge_style': 'squash', 'server_signing_format': 'ssh',
        'server_signing_mode': 'always',
    }, 'Squash/signing policy changed')
    exposure = policy.get('exposure', {})
    require(exposure == {
        'bind_host': '127.0.0.1', 'https_target_port': 8443, 'ssh_target_port': 2222,
        'database_published': False, 'actions_enabled': False, 'packages_enabled': False,
        'webhooks_enabled': False, 'custom_hooks_enabled': False,
    }, 'disposable exposure boundary changed')
    required_limits = {
        'trusted status producer or candidate binding',
        'final-ref atomic authorization and anti-replay',
        'global receive policy for every write path',
        'production or cross-machine readiness',
        'complete AC-CORE, AC-AUTH, AC-GATE, or AC-PUSH acceptance',
    }
    require(set(policy.get('not_claimed', [])) == required_limits, 'required acceptance limitations missing')
    return policy


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_free_port():
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        return listener.getsockname()[1]


def ensure_local_root():
    created = False
    if manage.LOCAL.exists() or manage.LOCAL.is_symlink():
        manage.secure_path(manage.LOCAL, True)
    else:
        manage.LOCAL.mkdir(mode=0o700)
        created = True
    return created


def write_executable(path, content):
    manage.private_file(path, content)
    path.chmod(0o700)


def create_secret_material(folder):
    secret_dir = folder / 'secrets'
    secret_dir.mkdir(mode=0o700)
    values = {name: secrets.token_hex(32) for name in manage.SECRET_NAMES}
    values['oauth2_jwt_secret'] = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b'=').decode()
    for name, value in values.items():
        manage.private_file(secret_dir / name, value + '\n')
    signing_key = secret_dir / 'gitea_signing_key'
    result = manage.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C',
                         'luojia-b03-server-signing@example.invalid', '-f', str(signing_key)])
    require(result.returncode == 0, 'cannot generate disposable server signing key')
    signing_key.chmod(0o600)
    signing_key.with_suffix('.pub').chmod(0o600)
    return values


def render_app_ini(folder, values, https_port, ssh_port):
    text = (manage.ROOT / 'gitea.app.ini').read_text()
    replacements = {
        '__PLATFORM_HOST__': 'localhost',
        '__ROOT_URL__': f'https://localhost:{https_port}/',
        '__GITEA_DB_PASSWORD__': values['gitea_db_password'],
        'APP_NAME = 珞珈开源（受控开发）': 'APP_NAME = 珞珈开源（T-B03 临时协作验收）',
        'DISABLE_SSH = false': 'DISABLE_SSH = false',
        'START_SSH_SERVER = false': 'START_SSH_SERVER = true',
        'SSH_PORT = 2222': f'SSH_PORT = {ssh_port}\nSSH_LISTEN_PORT = 2222\nSSH_SERVER_HOST_KEYS = /var/lib/gitea/ssh/gitea.ed25519',
        'DISABLE_HTTP_GIT = false': 'DISABLE_HTTP_GIT = false',
        'ALLOW_FORK_WITHOUT_MAXIMUM_LIMIT = false': 'ALLOW_FORK_WITHOUT_MAXIMUM_LIMIT = true',
        'MAX_CREATION_LIMIT = -1': 'MAX_CREATION_LIMIT = 5',
        'USER_MAX_CREATION_LIMIT = -1': 'USER_MAX_CREATION_LIMIT = 5',
        'ORG_MAX_CREATION_LIMIT = -1': 'ORG_MAX_CREATION_LIMIT = 5',
    }
    for old, new in replacements.items():
        if old.startswith('__'):
            expected_count = 2 if old == '__PLATFORM_HOST__' else 1
            require(text.count(old) == expected_count,
                    'base app.ini changed at expected placeholder: ' + old)
            text = text.replace(old, new)
            continue
        pattern = re.compile(r'^' + re.escape(old) + r'$', re.MULTILINE)
        require(len(pattern.findall(text)) == 1,
                'base app.ini changed at expected collaboration setting: ' + old.split(' = ')[0])
        text = pattern.sub(lambda _match: new, text, count=1)
    signing_public = (folder / 'secrets/gitea_signing_key.pub').read_text().strip()
    # The live baseline now supports onboarding. The disposable collaboration
    # profile retains its original closed migration/automation boundaries.
    text = render_config(text, {
        'repository': {'DISABLE_MIGRATIONS': 'true', 'DISABLED_REPO_UNITS': 'repo.wiki,repo.packages,repo.actions'},
        'security': {'DISABLE_GIT_HOOKS': 'true', 'DISABLE_WEBHOOKS': 'true'},
        'service': {'DISABLE_REGISTRATION': 'true'},
        **{section: {'ENABLED': 'false'} for section in ('actions', 'packages', 'attachment', 'mirror', 'mailer', 'federation', 'cron.update_mirrors', 'cron.update_checker')},
    })
    require(re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/=]+ .+', signing_public) is not None,
            'unexpected server signing public key')
    text += f'''\n[repository.pull-request]\nDEFAULT_MERGE_STYLE = squash\n\n[repository.signing]\nSIGNING_KEY = {SIGNING_KEY_PATH}\nSIGNING_NAME = 珞珈开源 T-B03 合并服务\nSIGNING_EMAIL = b03-merge@example.invalid\nSIGNING_FORMAT = ssh\nDEFAULT_TRUST_MODEL = collaboratorcommitter\nINITIAL_COMMIT = always\nCRUD_ACTIONS = always\nWIKI = never\nMERGES = always\nTRUSTED_SSH_KEYS = {signing_public}\n'''
    require(not re.search(r'__[A-Z_]+__', text), 'unresolved app.ini placeholder')
    target = folder / 'app.ini'
    manage.private_file(target, text)
    return text


def render_caddyfile(folder):
    text = '''{
\tadmin off
\tauto_https disable_redirects
\tskip_install_trust
\tservers {
\t\tprotocols h1 h2
\t}
}

https://localhost:8443 {
\ttls internal
\theader {
\t\tX-Content-Type-Options nosniff
\t\tX-Frame-Options SAMEORIGIN
\t\tReferrer-Policy no-referrer
\t\tX-Luojia-Mode t-b03-disposable-collaboration
\t}
\trequest_body {
\t\tmax_size 32MB
\t}
\treverse_proxy gitea:3000 {
\t\theader_up -X-WEBAUTH-USER
\t\theader_up -X-WEBAUTH-EMAIL
\t\theader_up -X-WEBAUTH-FULLNAME
\t\theader_up -X-Forwarded-User
\t\theader_up -X-Original-URL
\t\theader_up -X-Rewrite-URL
\t\theader_up X-Forwarded-Proto https
\t}
}

http://127.0.0.1:8080 {
\thandle /healthz {
\t\trewrite * /api/healthz
\t\treverse_proxy gitea:3000
\t}
\thandle {
\t\trespond 404
\t}
}
'''
    target = folder / 'Caddyfile'
    manage.private_file(target, text)
    # This file has no secrets. Caddy runs as container root with ALL
    # capabilities dropped and cannot read a UID1000-owned 0600 bind on Linux.
    # The enclosing host workspace stays 0700; credential files stay 0600.
    target.chmod(0o644)
    return text


def render_base_model(folder, project, https_port):
    refs = EXPECTED_IMAGE_REFS
    env_values = {
        'COMPOSE_PROJECT_NAME': project,
        'PLATFORM_HOST': 'localhost',
        'HTTPS_PORT': str(https_port),
        'GITEA_IMAGE': refs['gitea'], 'POSTGRES_IMAGE': refs['postgres'], 'CADDY_IMAGE': refs['caddy'],
    }
    env_file = folder / 'platform.env'
    manage.private_file(env_file, ''.join(f'{key}={value}\n' for key, value in env_values.items()))
    env = {key: value for key, value in os.environ.items() if not key.startswith('COMPOSE_')}
    env.update(env_values)
    result = manage.run(['docker', 'compose', '--project-name', project, '--env-file', str(env_file),
                         '-f', str(manage.ROOT / 'compose.yaml'), 'config', '--format', 'json'], env=env)
    require(result.returncode == 0, 'cannot render base Compose model; raw output withheld')
    return json.loads(result.stdout)


def build_profile(folder, project, https_port, ssh_port):
    model = render_base_model(folder, project, https_port)
    model['name'] = project
    for name in model['volumes']:
        model['volumes'][name] = {'name': f'{project}_{name}'}
    for name, internal in (('ingress', False), ('edge', True), ('data', True)):
        model['networks'][name] = {'name': f'{project}_{name}', 'internal': internal}
    model['networks']['ssh_ingress'] = {'name': f'{project}_ssh_ingress', 'internal': False}
    model['services']['gitea']['networks'] = {'edge': None, 'data': None, 'ssh_ingress': None}
    model['services']['gitea']['ports'] = [{
        'host_ip': '127.0.0.1', 'target': 2222, 'published': str(ssh_port), 'protocol': 'tcp', 'mode': 'ingress'}]
    model['services']['gitea']['command'] = [GITEA_COMMAND]
    model['services']['gitea']['volumes'] = [mount for mount in model['services']['gitea']['volumes']
        if mount.get('target') not in ('/var/lib/gitea/custom/templates/custom/footer.tmpl',
                                     '/var/lib/gitea/custom/public/assets/luojia-repositories.js')]
    model['services']['caddy']['ports'] = [{
        'host_ip': '127.0.0.1', 'target': 8443, 'published': str(https_port), 'protocol': 'tcp', 'mode': 'ingress'}]
    for mount in model['services']['gitea']['volumes']:
        if mount['type'] == 'bind' and mount['target'] == '/etc/gitea/app.ini':
            mount['source'] = str(folder / 'app.ini')
    for mount in model['services']['caddy']['volumes']:
        if mount['type'] == 'bind' and mount['target'] == '/etc/caddy/Caddyfile':
            mount['source'] = str(folder / 'Caddyfile')
    for name, entry in model['secrets'].items():
        entry.update(name=f'{project}_{name}', file=str(folder / 'secrets' / name))
    for name, target in (('gitea_signing_key', '/run/secrets/gitea_signing_key'),
                         ('gitea_signing_key_pub', '/run/secrets/gitea_signing_key.pub')):
        model['secrets'][name] = {'name': f'{project}_{name}', 'file': str(folder / 'secrets' / name.replace('_pub', '.pub'))}
        model['services']['gitea']['secrets'].append({'source': name, 'target': target})
    return model


def guard_profile(model, folder, project, https_port, ssh_port):
    require(PROJECT_PATTERN.fullmatch(project) is not None and model.get('name') == project,
            'collaboration probe project identity changed')
    allowed_parents = {manage.LOCAL.resolve(), PROBE_PARENT.resolve()}
    require(folder.parent.resolve() in allowed_parents and folder.name.startswith(FOLDER_PREFIX)
            and not folder.is_symlink(), 'collaboration probe folder is not task-owned')
    manage.secure_path(folder, True)
    require(set(model.get('services', {})) == {'postgres', 'gitea', 'caddy'}, 'unexpected probe service')
    require(set(model.get('volumes', {})) == {'postgres_data', 'gitea_data', 'gitea_config', 'caddy_data', 'caddy_config'},
            'unexpected probe volume')
    for name, entry in model['volumes'].items():
        require(entry == {'name': f'{project}_{name}'}, 'probe volume is shared or external')
    expected_networks = {
        'ingress': {'name': f'{project}_ingress', 'internal': False},
        'ssh_ingress': {'name': f'{project}_ssh_ingress', 'internal': False},
        'edge': {'name': f'{project}_edge', 'internal': True},
        'data': {'name': f'{project}_data', 'internal': True},
    }
    require(model.get('networks') == expected_networks, 'probe network ownership or isolation changed')
    expected_membership = {
        'postgres': {'data'}, 'gitea': {'edge', 'data', 'ssh_ingress'}, 'caddy': {'edge', 'ingress'}}
    for service_name, service in model['services'].items():
        require(service.get('image') == EXPECTED_IMAGE_REFS[service_name] and service.get('platform') == 'linux/amd64',
                'probe image/platform drift')
        require(service.get('read_only') is True and service.get('cap_drop') == ['ALL']
                and service.get('security_opt') == ['no-new-privileges:true'], 'probe container hardening changed')
        require(not any(service.get(key) for key in ('privileged', 'network_mode', 'pid', 'ipc', 'devices', 'volumes_from', 'cap_add')),
                'probe gained a host namespace, device, or capability')
        require(set(service.get('networks', {})) == expected_membership[service_name], 'probe network membership changed')
        require(service.get('healthcheck') and not service['healthcheck'].get('disable'), 'probe healthcheck missing')
        for mount in service.get('volumes', []):
            if mount['type'] == 'bind':
                allowed = {manage.ROOT / 'postgres-init.sh', folder / 'app.ini', folder / 'Caddyfile'}
                require(Path(mount['source']).resolve() in allowed and mount.get('read_only'),
                        'probe contains an unapproved or writable host bind')
            elif mount['type'] == 'volume':
                require(mount['source'] in model['volumes'], 'probe contains an external volume')
    require(not model['services']['postgres'].get('ports'), 'database must not publish a host port')
    require(model['services']['caddy'].get('ports') == [{
        'host_ip': '127.0.0.1', 'target': 8443, 'published': str(https_port), 'protocol': 'tcp', 'mode': 'ingress'}],
        'only random loopback HTTPS may be published by Caddy')
    require(model['services']['gitea'].get('ports') == [{
        'host_ip': '127.0.0.1', 'target': 2222, 'published': str(ssh_port), 'protocol': 'tcp', 'mode': 'ingress'}],
        'only random loopback SSH may be published by Gitea')
    require(model['services']['gitea'].get('command') == [GITEA_COMMAND],
            'Gitea command no longer stages the disposable signing key safely')
    require(set(model.get('secrets', {})) == set(manage.SECRET_NAMES) | {'gitea_signing_key', 'gitea_signing_key_pub'},
            'probe secret set changed')
    for entry in model['secrets'].values():
        require(Path(entry['file']).parent.resolve() == (folder / 'secrets').resolve(), 'probe reuses a non-owned secret')


def validate_rendered_settings(app_ini, caddyfile, signing_public):
    cfg = configparser.ConfigParser(interpolation=None, strict=True)
    cfg.optionxform = str
    cfg.read_string('[DEFAULT]\n' + app_ini)
    expected = {
        ('server', 'DISABLE_SSH'): 'false', ('server', 'START_SSH_SERVER'): 'true',
        ('repository', 'DISABLE_HTTP_GIT'): 'false', ('repository', 'DISABLE_MIGRATIONS'): 'true',
        ('repository', 'DISABLED_REPO_UNITS'): 'repo.wiki,repo.packages,repo.actions',
        ('security', 'DISABLE_GIT_HOOKS'): 'true', ('security', 'DISABLE_WEBHOOKS'): 'true',
        ('security', 'EGRESS_MODE'): 'strict', ('actions', 'ENABLED'): 'false',
        ('packages', 'ENABLED'): 'false', ('attachment', 'ENABLED'): 'false',
        ('mirror', 'ENABLED'): 'false', ('repository.pull-request', 'DEFAULT_MERGE_STYLE'): 'squash',
        ('repository.signing', 'SIGNING_FORMAT'): 'ssh', ('repository.signing', 'MERGES'): 'always',
        ('repository.signing', 'SIGNING_KEY'): SIGNING_KEY_PATH,
        ('repository.signing', 'TRUSTED_SSH_KEYS'): signing_public,
    }
    for (section, key), value in expected.items():
        require(cfg.get(section, key, fallback='').strip().lower() == value.lower(),
                f'unsafe or missing rendered setting: {section}.{key}')
    require('reverse_proxy gitea:3000' in caddyfile and 'X-Luojia-Mode t-b03-disposable-collaboration' in caddyfile,
            'disposable proxy route/header missing')
    require('tls internal' in caddyfile and 'admin off' in caddyfile, 'disposable proxy TLS/admin boundary missing')


def require_engine_for_probe():
    result = manage.run(['docker', 'version', '--format', '{{json .Server}}'])
    require(result.returncode == 0 and result.stdout.strip(), 'Docker Engine unavailable')
    server = json.loads(result.stdout)
    require(server.get('Os') == 'linux' and server.get('Arch') in ('amd64', 'arm64'),
            'probe requires a Linux Engine with amd64 or reviewed Desktop emulation')
    version = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)', str(server.get('Version', '')))
    require(version and tuple(map(int, version.groups())) >= (29, 9, 2), 'Engine older than reviewed B02 floor')
    info = manage.run(['docker', 'info', '--format', '{{json .}}'])
    require(info.returncode == 0, 'cannot inspect Engine safety capabilities')
    data = json.loads(info.stdout)
    for feature in ('MemoryLimit', 'CpuCfsPeriod', 'CpuCfsQuota', 'PidsLimit'):
        require(data.get(feature) is True, 'missing Engine limit: ' + feature)
    require(any(value.startswith('name=seccomp') for value in data.get('SecurityOptions', [])), 'Engine seccomp unavailable')
    require(data.get('Swarm', {}).get('LocalNodeState') == 'inactive', 'probe refuses an active Swarm')
    return {'engine_version': server['Version'], 'engine_api': server.get('ApiVersion'),
            'engine_arch': server['Arch'], 'container_platform': 'linux/amd64',
            'emulated_container_platform': server['Arch'] != 'amd64'}


class DisposableStack:
    def __init__(self, folder, project, model, https_port, ssh_port):
        self.folder = folder
        self.project = project
        self.model = model
        self.https_port = https_port
        self.ssh_port = ssh_port
        self.config = folder / 'compose.json'
        manage.private_file(self.config, json.dumps(model))
        self.started = False

    def compose(self, args, timeout=180, input=None):
        guard_profile(self.model, self.folder, self.project, self.https_port, self.ssh_port)
        manage.secure_path(self.config)
        require(json.loads(self.config.read_text()) == self.model, 'probe Compose file changed after validation')
        return manage.run(['docker', 'compose', '--project-name', self.project, '--env-file', '/dev/null',
                           '-f', str(self.config), *args], timeout=timeout, input=input)

    def require_success(self, args, step, timeout=180, input=None):
        result = self.compose(args, timeout=timeout, input=input)
        require(result.returncode == 0, step + ' failed; raw output withheld')
        return result.stdout

    def assert_fresh(self):
        commands = [
            ['docker', 'ps', '--all', '-q', '--filter', f'label=com.docker.compose.project={self.project}'],
            ['docker', 'volume', 'ls', '-q', '--filter', f'name={self.project}_'],
            ['docker', 'network', 'ls', '-q', '--filter', f'name={self.project}_'],
        ]
        for command in commands:
            result = manage.run(command)
            require(result.returncode == 0 and not result.stdout.strip(), 'random probe project already has resources')

    def start(self):
        self.assert_fresh()
        self.started = True
        result = self.compose(['up', '-d', '--wait', '--wait-timeout', '240'], timeout=600)
        if result.returncode != 0:
            state_result = self.compose(['ps', '--all', '--format', 'json'], timeout=30)
            states = []
            if state_result.returncode == 0 and state_result.stdout.strip():
                try:
                    decoded = json.loads(state_result.stdout)
                    entries = decoded if isinstance(decoded, list) else [decoded]
                except json.JSONDecodeError:
                    entries = []
                    for line in state_result.stdout.splitlines():
                        try:
                            entries.append(json.loads(line))
                        except json.JSONDecodeError:
                            entries = []
                            break
                states = [{key: entry.get(key) for key in ('Service', 'State', 'Health', 'ExitCode')}
                          for entry in entries if isinstance(entry, dict)]
            raw_error = (result.stdout + '\n' + result.stderr).lower()
            categories = (
                ('port is already allocated', 'host-port-allocation-conflict'),
                ('address already in use', 'host-port-allocation-conflict'),
                ('unhealthy', 'container-unhealthy'),
                ('dependency failed', 'dependency-health-failure'),
                ('no matching manifest', 'container-platform-unavailable'),
                ('failed to create', 'engine-create-failure'),
                ('context canceled', 'engine-context-cancelled'),
                ('permission denied', 'engine-permission-denied'),
            )
            category = next((label for marker, label in categories if marker in raw_error), 'unclassified')
            detail = json.dumps(states, sort_keys=True, separators=(',', ':')) if states else 'unavailable'
            excerpt = re.sub(r'\x1b\[[0-9;]*m', '', (result.stderr or result.stdout).strip())
            excerpt = excerpt.replace(str(self.folder), '<probe-folder>').replace(self.project, '<probe-project>')
            excerpt = re.sub(r'(?i)\b[a-z0-9_-]{32,}\b', '<redacted-long-value>', excerpt)
            excerpt = (re.sub(r'\s+', ' ', excerpt)[-500:] or 'unavailable')
            # Before account creation, Caddy's startup log contains only this
            # generated proxy configuration and bind/listen diagnostics.
            proxy_logs = self.compose(['logs', '--no-color', '--tail', '15', 'caddy'], timeout=30)
            proxy_diagnostic = (proxy_logs.stdout + '\n' + proxy_logs.stderr).strip()
            proxy_diagnostic = proxy_diagnostic.replace(str(self.folder), '<probe-folder>').replace(self.project, '<probe-project>')
            proxy_diagnostic = re.sub(r'(?i)\b[a-z0-9_-]{32,}\b', '<redacted-long-value>', proxy_diagnostic)[-1500:]
            raise manage.Refused('disposable collaboration stack startup failed; category=' + category
                                 + '; service states=' + detail + '; diagnostic=' + excerpt
                                 + '; proxy=' + proxy_diagnostic)

    def export_ca(self):
        target = self.folder / 'ca.crt'
        self.require_success(['cp', 'caddy:/data/caddy/pki/authorities/local/root.crt', str(target)],
                             'disposable CA export')
        target.chmod(0o600)
        return target

    def cli(self, args):
        return self.require_success(['exec', '-T', 'gitea', '/usr/local/bin/gitea',
                                     '-c', '/etc/gitea/app.ini', *args], 'Gitea CLI operation')

    def cleanup(self):
        if self.started:
            self.require_success(['down', '--volumes', '--remove-orphans', '--timeout', '30'],
                                 'disposable collaboration cleanup', timeout=180)
        leftovers = []
        for kind, command in (
            ('containers', ['docker', 'ps', '--all', '-q', '--filter', f'label=com.docker.compose.project={self.project}']),
            ('volumes', ['docker', 'volume', 'ls', '-q', '--filter', f'name={self.project}_']),
            ('networks', ['docker', 'network', 'ls', '-q', '--filter', f'name={self.project}_']),
        ):
            result = manage.run(command)
            if result.returncode or result.stdout.strip():
                leftovers.append(kind)
        require(not leftovers, 'disposable resources remain: ' + ','.join(leftovers))


class ApiClient:
    def __init__(self, https_port, ca_file):
        self.base = f'https://localhost:{https_port}'
        self.context = ssl.create_default_context(cafile=str(ca_file))
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                                  urllib.request.HTTPSHandler(context=self.context), NoRedirect())

    def request(self, method, path, token=None, body=None, expected=(200,)):
        headers = {'Accept': 'application/json'}
        data = None
        if token:
            headers['Authorization'] = 'token ' + token
        if body is not None:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, method=method, data=data, headers=headers)
        try:
            with self.opener.open(request, timeout=20) as response:
                status, payload, response_headers = response.status, response.read(MAX_HTTP_BODY), response.headers
        except urllib.error.HTTPError as error:
            status, payload, response_headers = error.code, error.read(MAX_HTTP_BODY), error.headers
        parsed = None
        if payload:
            try:
                parsed = json.loads(payload)
            except json.JSONDecodeError:
                parsed = payload.decode('utf-8', errors='replace')
        if status not in expected:
            # Classify trusted server errors without exporting arbitrary bodies.
            message = str(parsed.get('message', '')) if isinstance(parsed, dict) else ''
            known = ('scope', 'Branch protection already exist', 'owner or a collaborator',
                     'not allowed', 'must be', 'admin')
            category = next((marker for marker in known if marker in message), 'unclassified')
            raise manage.Refused(f'{method} {path}: unexpected HTTP status {status}; category={category}')
        return status, parsed, response_headers


def parse_created_password(output):
    matches = re.findall(r"^generated random password is '(.*)'$", output, re.MULTILINE)
    require(len(matches) == 1 and len(matches[0]) >= 32, 'cannot safely parse generated password')
    return matches[0]


def create_accounts(stack):
    accounts = {}
    # The first account bootstraps the instance and owns the organization.
    # None of the four tested actors may inherit that authority.
    for role, username in {'bootstrap': 'b03-bootstrap', **ROLE_USERNAMES}.items():
        args = ['admin', 'user', 'create', '--username', username, '--email', f'{username}@example.invalid',
                '--random-password', '--random-password-length', '40', '--must-change-password=false']
        if role == 'bootstrap':
            args.append('--admin')
        password = parse_created_password(stack.cli(args))
        token = stack.cli(['admin', 'user', 'generate-access-token', '--username', username,
                           '--token-name', f'tb03-{role}', '--scopes', ','.join(TOKEN_SCOPES[role]), '--raw']).strip()
        require(re.fullmatch(r'[A-Za-z0-9_-]{20,128}', token) is not None, 'unexpected access token format')
        accounts[role] = {'username': username, 'password': password, 'token': token}
    return accounts


def assert_server_signing_key(stack, api, expected_public, audit):
    derived = stack.require_success(
        ['exec', '-T', 'gitea', 'ssh-keygen', '-y', '-f', SIGNING_KEY_PATH.removesuffix('.pub')],
        'server SSH signing-key preflight').strip()
    expected_parts = expected_public.split()[:2]
    require(derived.split()[:2] == expected_parts, 'staged server signing private/public key mismatch')
    _, exposed, _ = api.request('GET', '/api/v1/signing-key.pub', expected=(200,))
    require(isinstance(exposed, str) and exposed.strip().split()[:2] == expected_parts,
            'Gitea signing-key API does not expose the configured SSH public key')
    audit.pass_('SEC-signing-key-preflight', 'deployment',
                'staged 0600 private key derived the configured public key; Gitea signing-key API returned the same key')


def create_actor_keys(folder, api, accounts):
    for role, account in accounts.items():
        key = folder / f'id_{role}_ed25519'
        result = manage.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C',
                             f'{account["username"]}@example.invalid', '-f', str(key)])
        require(result.returncode == 0, 'cannot generate disposable role SSH key')
        key.chmod(0o600)
        key.with_suffix('.pub').chmod(0o600)
        api.request('POST', '/api/v1/user/keys', token=account['token'], body={
            'title': f'tb03-{role}-auth', 'key': key.with_suffix('.pub').read_text().strip(), 'read_only': role == 'read'},
            expected=(201,))
        account['key'] = key


def write_askpass(folder):
    script = folder / 'git-askpass.sh'
    write_executable(script, '''#!/bin/sh
case "$1" in
  *Username*) printf '%s\\n' "$LJ_GIT_USERNAME" ;;
  *Password*) exec cat "$LJ_GIT_TOKEN_FILE" ;;
  *) exit 1 ;;
esac
''')
    return script


def write_token_files(folder, accounts):
    askpass = write_askpass(folder)
    for role, account in accounts.items():
        token_file = folder / 'secrets' / f'{role}_git_token'
        manage.private_file(token_file, account['token'] + '\n')
        account['token_file'] = token_file
        account['askpass'] = askpass


def git_env(account=None, ssh_port=None, known_hosts=None, ca_file=None):
    env = dict(os.environ)
    env.update(LC_ALL='C', LANG='C', GIT_TERMINAL_PROMPT='0',
               GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
    if ca_file is None and account is not None:
        ca_file = account.get('ca_file')
    if ca_file is not None:
        env['GIT_SSL_CAINFO'] = str(ca_file)
    if account is None:
        env['GIT_ASKPASS'] = '/usr/bin/false'
    else:
        env.update(GIT_ASKPASS=str(account['askpass']), LJ_GIT_USERNAME=account['username'],
                   LJ_GIT_TOKEN_FILE=str(account['token_file']))
        if ssh_port is not None:
            require(known_hosts is not None, 'known_hosts required for SSH')
            env['GIT_SSH_COMMAND'] = ' '.join([
                'ssh', '-F', '/dev/null', '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes',
                '-o', 'StrictHostKeyChecking=yes', '-o', 'GlobalKnownHostsFile=/dev/null',
                '-o', 'UserKnownHostsFile=' + str(known_hosts), '-o', 'HostKeyAlgorithms=ssh-ed25519',
                '-i', str(account['key']), '-p', str(ssh_port)])
    return env


def git_run(args, *, cwd=None, env=None, timeout=60):
    return manage.run(['git', '-c', 'credential.helper=', *args],
                      env=env or git_env(), timeout=timeout)


def require_git_success(result, step):
    require(result.returncode == 0, step + ' failed; raw Git output withheld')
    return result.stdout.strip()


def require_git_rejection(result, step):
    output = (result.stdout + '\n' + result.stderr).lower()
    require(result.returncode != 0, step + ' unexpectedly succeeded')
    transport_only = ('could not resolve host', 'connection refused', 'operation timed out', 'network is unreachable',
                      'host key verification failed', 'ssl certificate problem')
    require(not any(marker in output for marker in transport_only), step + ' failed only at transport')
    accepted = ('403', '404', 'authentication failed', 'repository not found', 'permission denied',
                'could not read username', 'terminal prompts disabled', 'protected branch',
                'has no "read" permission', 'pre-receive hook declined', 'remote rejected', 'not allowed to push')
    if not any(marker in output for marker in accepted):
        diagnostic = re.sub(r'(?i)\b[a-z0-9_-]{20,}\b', '<redacted-long-value>', output)
        diagnostic = re.sub(r'\s+', ' ', diagnostic).strip()[:300] or 'unavailable'
        raise manage.Refused(step + ' lacks an authorization/policy rejection; diagnostic=' + diagnostic)


def http_remote(https_port, account, organization, repository):
    prefix = f'{account["username"]}@' if account else ''
    return f'https://{prefix}localhost:{https_port}/{organization}/{repository}.git'


def ssh_remote(organization, repository):
    return f'ssh://git@127.0.0.1/{organization}/{repository}.git'


def init_seed_repo(folder):
    seed = folder / 'seed'
    seed.mkdir(mode=0o700)
    require_git_success(git_run(['init', '-b', 'main', str(seed)]), 'seed repository init')
    (seed / '.gitea/ISSUE_TEMPLATE').mkdir(parents=True)
    for source in sorted((manage.ROOT.parent.parent / '.gitea/ISSUE_TEMPLATE').glob('*.md')):
        shutil.copyfile(source, seed / '.gitea/ISSUE_TEMPLATE' / source.name)
    shutil.copyfile(manage.ROOT.parent.parent / '.gitea/PULL_REQUEST_TEMPLATE.md', seed / '.gitea/PULL_REQUEST_TEMPLATE.md')
    (seed / 'README.md').write_text('# T-B03 collaboration fixture\n\nGenerated safe text only.\n')
    for command in (
        ['-C', str(seed), 'config', 'user.name', 'T-B03 fixture administrator'],
        ['-C', str(seed), 'config', 'user.email', 'b03-admin@example.invalid'],
        ['-C', str(seed), 'add', 'README.md', '.gitea/ISSUE_TEMPLATE', '.gitea/PULL_REQUEST_TEMPLATE.md'],
        ['-C', str(seed), 'commit', '-m', 'chore: initialize T-B03 collaboration fixture'],
    ):
        require_git_success(git_run(command), 'seed repository commit')
    return seed


def push_seed(seed, https_port, organization, repository, admin):
    remote = http_remote(https_port, admin, organization, repository)
    require_git_success(git_run(['-C', str(seed), 'push', remote, 'main:main'], env=git_env(admin), timeout=120),
                        'initial safe fixture push')


def configure_repository(api, admin_token, organization, repository, merge_policy):
    body = {key: value for key, value in merge_policy.items() if key.startswith('allow_') or key == 'default_merge_style'}
    body.update(has_issues=True, has_pull_requests=True, default_branch='main')
    _, data, _ = api.request('PATCH', f'/api/v1/repos/{organization}/{repository}', token=admin_token,
                             body=body, expected=(200,))
    for key, expected in body.items():
        require(data.get(key) == expected, 'repository merge/default setting not applied: ' + key)
    return data


def team_payload(team):
    payload = {
        'name': team['name'], 'description': 'T-B03 ' + team['permission'] + ' role',
        'permission': team['permission'], 'includes_all_repositories': False, 'can_create_org_repo': False,
    }
    # Gitea 28 treats a nonempty units/units_map as unit-level permissions and
    # resets the repository-level access mode. Admin must use permission alone.
    if team['permission'] != 'admin':
        payload['units'] = ['repo.code', 'repo.issues', 'repo.pulls']
    return payload


def create_org_teams_repos(api, policy, accounts, seed, https_port, audit):
    admin_token = accounts['bootstrap']['token']
    organization = policy['organization']['name']
    api.request('POST', '/api/v1/orgs', token=admin_token, body={
        'username': organization, 'full_name': 'T-B03 disposable collaboration organization',
        'visibility': policy['organization']['visibility'], 'repo_admin_change_team_access': False}, expected=(201,))
    team_ids = {}
    for team in policy['organization']['teams']:
        _, created, _ = api.request('POST', f'/api/v1/orgs/{organization}/teams', token=admin_token,
                                    body=team_payload(team), expected=(201,))
        if team['permission'] == 'admin':
            require(created.get('permission') == 'admin', 'repository-level admin team permission not applied')
        team_ids[team['name']] = created['id']
        api.request('PUT', f'/api/v1/teams/{created["id"]}/members/{team["member"]}',
                    token=admin_token, expected=(204,))
    for repository in policy['repositories']:
        api.request('POST', f'/api/v1/orgs/{organization}/repos', token=admin_token, body={
            'name': repository['name'], 'description': 'T-B03 generated safe fixture',
            'private': repository['private'], 'auto_init': False, 'default_branch': 'main',
            'has_issues': True, 'has_pull_requests': True}, expected=(201,))
        push_seed(seed, https_port, organization, repository['name'], accounts['bootstrap'])
        for team_id in team_ids.values():
            api.request('PUT', f'/api/v1/teams/{team_id}/repos/{organization}/{repository["name"]}',
                        token=admin_token, expected=(204,))
        configure_repository(api, accounts['admin']['token'], organization, repository['name'], policy['merge_policy'])
    audit.pass_('ORG-01/02', 'real_integration',
                'public fixture organization and explicit read/write/admin teams created; fixed members and both repositories attached')
    return team_ids


def assert_admin_team_boundary(api, policy, accounts, team_ids, audit):
    organization = policy['organization']['name']
    bootstrap = accounts['bootstrap']['token']
    admin = accounts['admin']['token']
    _, identity, _ = api.request('GET', '/api/v1/user', token=admin)
    require(identity.get('login') == accounts['admin']['username'] and identity.get('is_admin') is False,
            'tested repository administrator must not be a site administrator')
    _, teams, _ = api.request('GET', f'/api/v1/orgs/{organization}/teams', token=bootstrap)
    owners = [team for team in teams if team['name'] == 'Owners']
    require(len(owners) == 1, 'organization owner team missing or ambiguous')
    _, members, _ = api.request('GET', f'/api/v1/teams/{owners[0]["id"]}/members', token=bootstrap)
    require(accounts['admin']['username'] not in {item['login'] for item in members},
            'tested repository administrator must not be an organization owner')
    api.request('POST', f'/api/v1/orgs/{organization}/repos', token=bootstrap,
                body={'name': 'unassigned-control', 'private': True, 'auto_init': False}, expected=(201,))
    api.request('GET', f'/api/v1/repos/{organization}/unassigned-control', token=admin, expected=(404,))
    base = f'/api/v1/repos/{organization}/private-collaboration'
    _, changed, _ = api.request('PATCH', base, token=admin,
                                 body={'description': 'team administrator authorized setting'}, expected=(200,))
    require(changed.get('description') == 'team administrator authorized setting', 'team administrator setting failed')
    membership = f'/api/v1/teams/{team_ids["administrators"]}/members/{accounts["admin"]["username"]}'
    api.request('DELETE', membership, token=bootstrap, expected=(204,))
    try:
        api.request('GET', base, token=admin, expected=(404,))
        api.request('PATCH', base, token=admin, body={'description': 'must be denied'}, expected=(404,))
    finally:
        api.request('PUT', membership, token=bootstrap, expected=(204,))
        # Gitea 28.3.0 AddTeamMember inserts membership but does not recalculate
        # the legacy repository-admin access record removed by RemoveTeamMember.
        # Reapply the exact fixture role through supported APIs (reduce first,
        # then restore); do not write the DB or silently use bootstrap authority.
        team_path = f'/api/v1/teams/{team_ids["administrators"]}'
        api.request('PATCH', team_path, token=bootstrap, body={'permission': 'read'}, expected=(200,))
        _, restored_team, _ = api.request('PATCH', team_path, token=bootstrap,
                                           body={'permission': 'admin'}, expected=(200,))
        require(restored_team.get('permission') == 'admin', 'fixture admin team role reconciliation failed')
    _, restored, _ = api.request('GET', base, token=admin, expected=(200,))
    require(restored.get('permissions', {}).get('admin') is True, 'admin team restoration did not restore admin capability')
    audit.pass_('ORG-02-admin-boundary', 'real_integration',
                'non-site-admin and non-owner actor changed assigned repository settings; unassigned private repository denied; removal denied access; membership restore plus explicit read-to-admin role reconciliation restored admin capability')


def assert_api_permissions(api, policy, accounts, audit):
    organization = policy['organization']['name']
    private_repo = 'private-collaboration'
    public_repo = 'public-collaboration'
    api.request('GET', f'/api/v1/repos/{organization}/{public_repo}', expected=(200,))
    api.request('GET', f'/api/v1/repos/{organization}/{private_repo}', expected=(404,))
    api.request('GET', f'/api/v1/repos/{organization}/{private_repo}', token=accounts['nonmember']['token'], expected=(404,))
    expected = {
        'read': {'admin': False, 'push': False, 'pull': True},
        'write': {'admin': False, 'push': True, 'pull': True},
        'admin': {'admin': True, 'push': True, 'pull': True},
    }
    for role, permissions in expected.items():
        _, data, _ = api.request('GET', f'/api/v1/repos/{organization}/{private_repo}',
                                 token=accounts[role]['token'], expected=(200,))
        require(data.get('permissions') == permissions,
                f'{role} API capability mismatch: actual={data.get("permissions")!r}, expected={permissions!r}')
    api.request('PATCH', f'/api/v1/repos/{organization}/{private_repo}', token=accounts['write']['token'],
                body={'description': 'unauthorized change'}, expected=(403,))
    audit.pass_('AC-AUTH-api', 'real_integration',
                'anonymous/nonmember private API returned 404; role-scoped pull/push/admin capability bits matched; writer settings change returned 403')


def prepare_known_hosts(stack, folder):
    public = stack.require_success(['exec', '-T', 'gitea', 'cat', '/var/lib/gitea/ssh/gitea.ed25519.pub'],
                                   'SSH host key extraction').strip()
    require(public.startswith('ssh-ed25519 '), 'unexpected Gitea SSH host key')
    path = folder / 'known_hosts'
    manage.private_file(path, f'[127.0.0.1]:{stack.ssh_port} {public}\n')
    fingerprint = require_git_success(manage.run(['ssh-keygen', '-lf', str(path)]), 'SSH host key fingerprint')
    return path, fingerprint


def clone_and_push_matrix(folder, stack, api, policy, accounts, known_hosts, audit):
    organization = policy['organization']['name']
    public_repo = 'public-collaboration'
    private_repo = 'private-collaboration'
    clones = folder / 'clones'
    clones.mkdir(mode=0o700)
    require_git_success(git_run(['clone', http_remote(stack.https_port, None, organization, public_repo),
                                 str(clones / 'anonymous-public')], env=git_env(ca_file=folder / 'ca.crt'), timeout=120),
                        'anonymous public HTTPS clone')
    result = git_run(['clone', http_remote(stack.https_port, None, organization, private_repo),
                      str(clones / 'anonymous-private')], env=git_env(ca_file=folder / 'ca.crt'), timeout=60)
    require_git_rejection(result, 'anonymous private HTTPS clone')
    result = git_run(['clone', http_remote(stack.https_port, accounts['nonmember'], organization, private_repo),
                      str(clones / 'outsider-private')], env=git_env(accounts['nonmember']), timeout=60)
    require_git_rejection(result, 'nonmember private HTTPS clone')
    for role in ('read', 'write'):
        require_git_success(git_run(['clone', http_remote(stack.https_port, accounts[role], organization, private_repo),
                                     str(clones / f'{role}-https')], env=git_env(accounts[role]), timeout=120),
                            role + ' private HTTPS clone')
    read_repo = clones / 'read-https'
    (read_repo / 'read-denied.txt').write_text('safe read-only negative fixture\n')
    for command in (['-C', str(read_repo), 'config', 'user.name', 'T-B03 reader'],
                    ['-C', str(read_repo), 'config', 'user.email', 'b03-reader@example.invalid'],
                    ['-C', str(read_repo), 'add', 'read-denied.txt'],
                    ['-C', str(read_repo), 'commit', '-m', 'test: reader push must be rejected']):
        require_git_success(git_run(command), 'reader negative fixture commit')
    result = git_run(['-C', str(read_repo), 'push', 'origin', 'HEAD:refs/heads/read-denied'],
                     env=git_env(accounts['read']), timeout=60)
    require_git_rejection(result, 'read-only HTTPS push')

    writer_repo = clones / 'write-https'
    require_git_success(git_run(['-C', str(writer_repo), 'switch', '-c', 'feature/template-and-pr']), 'writer feature branch')
    (writer_repo / 'feature.txt').write_text('T-B03 safe feature content\n')
    for command in (['-C', str(writer_repo), 'config', 'user.name', 'T-B03 writer'],
                    ['-C', str(writer_repo), 'config', 'user.email', 'b03-writer@example.invalid'],
                    ['-C', str(writer_repo), 'add', 'feature.txt'],
                    ['-C', str(writer_repo), 'commit', '-m', 'feat: add safe collaboration fixture'],
                    ['-C', str(writer_repo), 'push', '-u', 'origin', 'feature/template-and-pr']):
        require_git_success(git_run(command, env=git_env(accounts['write']), timeout=120), 'writer HTTPS feature push')

    ssh_writer = clones / 'write-ssh'
    ssh_env = git_env(accounts['write'], stack.ssh_port, known_hosts)
    require_git_success(git_run(['clone', ssh_remote(organization, private_repo), str(ssh_writer)],
                                env=ssh_env, timeout=120), 'writer private SSH clone')
    require_git_success(git_run(['-C', str(ssh_writer), 'switch', '-c', 'ssh-collaboration']), 'SSH branch create')
    (ssh_writer / 'ssh.txt').write_text('T-B03 safe SSH fixture\n')
    for command in (['-C', str(ssh_writer), 'config', 'user.name', 'T-B03 writer'],
                    ['-C', str(ssh_writer), 'config', 'user.email', 'b03-writer@example.invalid'],
                    ['-C', str(ssh_writer), 'add', 'ssh.txt'],
                    ['-C', str(ssh_writer), 'commit', '-m', 'feat: verify SSH collaboration'],
                    ['-C', str(ssh_writer), 'tag', 'tb03-v1'],
                    ['-C', str(ssh_writer), 'push', 'origin', 'ssh-collaboration', 'tb03-v1']):
        require_git_success(git_run(command, env=ssh_env, timeout=120), 'writer SSH branch/tag push')
    ssh_reader = clones / 'read-ssh'
    reader_ssh_env = git_env(accounts['read'], stack.ssh_port, known_hosts)
    require_git_success(git_run(['clone', ssh_remote(organization, private_repo), str(ssh_reader)],
                                env=reader_ssh_env, timeout=120), 'reader private SSH clone')
    result = git_run(['-C', str(ssh_reader), 'push', 'origin', 'main:refs/heads/read-ssh-denied'],
                     env=reader_ssh_env, timeout=60)
    require_git_rejection(result, 'read-only SSH push')
    outsider_env = git_env(accounts['nonmember'], stack.ssh_port, known_hosts)
    result = git_run(['clone', ssh_remote(organization, private_repo), str(clones / 'outsider-ssh')],
                     env=outsider_env, timeout=60)
    require_git_rejection(result, 'nonmember private SSH clone')
    _, branches, _ = api.request('GET', f'/api/v1/repos/{organization}/{private_repo}/branches',
                                  token=accounts['admin']['token'], expected=(200,))
    require({'main', 'feature/template-and-pr', 'ssh-collaboration'} <= {item['name'] for item in branches},
            'server branch list missing expected refs')
    _, tags, _ = api.request('GET', f'/api/v1/repos/{organization}/{private_repo}/tags',
                              token=accounts['admin']['token'], expected=(200,))
    require('tb03-v1' in {item['name'] for item in tags}, 'server tag list missing tb03-v1')
    audit.pass_('REP-02/06 AC-AUTH-git', 'real_integration',
                'verified-TLS HTTPS and pinned-host SSH clone/push; anonymous/nonmember/read-only negatives were policy/auth rejections; branch/tag refs present')
    return writer_repo


def test_fork(api, organization, accounts, audit):
    _, fork, _ = api.request('POST', f'/api/v1/repos/{organization}/public-collaboration/forks',
                             token=accounts['write']['token'], body={}, expected=(202,))
    require(fork.get('owner', {}).get('login') == accounts['write']['username'] and fork.get('fork') is True,
            'fork owner/relationship mismatch')
    audit.pass_('REP-07', 'real_integration', 'writer created a personal fork of the generated public repository')


def native_web_session(folder, account, https_port):
    context = ssl.create_default_context(cafile=str(folder / 'ca.crt'))
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context),
                                          urllib.request.HTTPCookieProcessor(jar), NoRedirect())
    base = f'https://localhost:{https_port}'

    def web(path, data=None):
        headers = {'Origin': base, 'Referer': base + '/user/login', 'Sec-Fetch-Site': 'same-origin'}
        request = urllib.request.Request(base + path,
            data=urllib.parse.urlencode(data).encode() if data is not None else None, headers=headers)
        try:
            with opener.open(request, timeout=20) as response:
                return response.status, response.read(MAX_HTTP_BODY)
        except urllib.error.HTTPError as error:
            return error.code, error.read(MAX_HTTP_BODY)

    status, _ = web('/user/login', {'user_name': account['username'], 'password': account['password']})
    require(status == 303, 'native actor login failed during UI verification')
    return web


class BlameRows(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.row = None
        self.in_code = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'tr':
            self.row = {'links': [], 'lines': [], 'code': ''}
        if self.row is not None:
            if tag == 'a':
                self.row['links'].append(attrs.get('href', ''))
            if 'data-line-number' in attrs:
                self.row['lines'].append(attrs['data-line-number'])
            if tag == 'code':
                self.in_code = True

    def handle_data(self, data):
        if self.row is not None and self.in_code:
            self.row['code'] += data

    def handle_endtag(self, tag):
        if tag == 'code':
            self.in_code = False
        if tag == 'tr' and self.row is not None:
            self.rows.append(self.row)
            self.row = None
            self.in_code = False


def validate_blame_view(text, repository_path, head):
    parser = BlameRows()
    parser.feed(text)
    expected_link = f'{repository_path}/commit/{head}'
    require(any(row['lines'] == ['1'] and row['code'].strip() == 'T-B03 safe feature content'
                and expected_link in row['links'] for row in parser.rows),
            'blame line 1 must attribute the exact fixture content to its known commit')


def assert_repository_views(api, folder, organization, accounts, https_port, writer_repo, audit):
    token = accounts['read']['token']
    base = f'/api/v1/repos/{organization}/private-collaboration'
    head = require_git_success(git_run(['-C', str(writer_repo), 'rev-parse', 'feature/template-and-pr']), 'view fixture head')
    parent = require_git_success(git_run(['-C', str(writer_repo), 'rev-parse', head + '^']), 'view fixture parent')
    _, directory, _ = api.request('GET', base + '/contents?ref=' + head, token=token)
    require({'README.md', 'feature.txt'} <= {item['name'] for item in directory}, 'repository directory content missing')
    _, readme, _ = api.request('GET', base + '/contents/README.md?ref=' + head, token=token)
    require(base64.b64decode(readme['content'], validate=False).decode() == (writer_repo / 'README.md').read_text(),
            'README contents differ from the local committed fixture')
    _, history, _ = api.request('GET', base + '/commits?sha=' + head, token=token)
    require([item['sha'] for item in history[:2]] == [head, parent], 'server commit history differs from Git')
    author = history[0]['commit']['author']
    require(author['name'] == 'T-B03 writer' and author['email'] == 'b03-writer@example.invalid',
            'blamed fixture commit author differs from the local Git author')
    _, comparison, _ = api.request('GET', base + f'/compare/{parent}...{head}', token=token)
    require(comparison.get('total_commits') == 1 and [item['sha'] for item in comparison['commits']] == [head],
            'server comparison does not identify the fixture commit')
    web = native_web_session(folder, accounts['read'], https_port)
    repo = f'/{organization}/private-collaboration'
    for path, markers in (
        (f'{repo}/src/commit/{head}', ('README.md', 'feature.txt', 'T-B03 collaboration fixture')),
        (f'{repo}/src/commit/{head}/README.md', ('T-B03 collaboration fixture', 'Generated safe text only.')),
        (f'{repo}/commits/commit/{head}', ('feat: add safe collaboration fixture', 'chore: initialize T-B03 collaboration fixture')),
        (f'{repo}/commit/{head}', ('feature.txt', 'T-B03 safe feature content')),
    ):
        status, body = web(path)
        text = html.unescape(body.decode(errors='replace'))
        missing = [marker for marker in markers if marker not in text]
        require(status == 200 and not missing,
                f'repository file/history/diff/blame view failed: {path}; status={status}; missing={missing!r}')
    status, body = web(f'{repo}/blame/commit/{head}/feature.txt')
    require(status == 200, 'blame page unavailable')
    validate_blame_view(body.decode(errors='replace'), repo, head)
    audit.pass_('REP-03/05', 'real_integration',
                'reader browsed directory and rendered README, two-commit history, added-file diff and line blame with expected author/content/SHA; API file/history/comparison matched local Git')


def assert_template_api_and_ui(api, folder, organization, accounts, https_port, audit):
    _, templates, _ = api.request('GET', f'/api/v1/repos/{organization}/private-collaboration/issue_templates',
                                  token=accounts['write']['token'], expected=(200,))
    expected_names = {'Bug / 缺陷报告', 'Feature / 功能建议', 'Task / 开发任务'}
    require({item.get('name') for item in templates} == expected_names, 'Gitea issue-template API did not parse all three templates')
    require(any('## 影响与预期' in item.get('content', '') for item in templates), 'parsed bug template content missing')
    web = native_web_session(folder, accounts['write'], https_port)
    status, choose = web(f'/{organization}/private-collaboration/issues/new/choose')
    require(status == 200 and all(name.encode() in choose for name in expected_names), 'issue chooser did not render all template names')
    choose_text = html.unescape(choose.decode(errors='replace'))
    template_hrefs = [html.unescape(value) for value in re.findall(r'href=["\']([^"\']+)["\']', choose_text)
                      if 'template=' in html.unescape(value)]
    bug_hrefs = [value for value in template_hrefs if 'bug_report.md' in urllib.parse.unquote(value)]
    require(len(bug_hrefs) == 1, 'issue chooser did not expose exactly one bug template link')
    bug_link = urllib.parse.urlsplit(bug_hrefs[0])
    require(not bug_link.netloc and bug_link.path.startswith(f'/{organization}/private-collaboration/issues/new'),
            'issue template link escaped the generated repository')
    bug_path = bug_link.path + (('?' + bug_link.query) if bug_link.query else '')
    status, bug_form = web(bug_path)
    require(status == 200 and '## 影响与预期' in html.unescape(bug_form.decode(errors='replace')),
            'issue form did not prefill the default-branch bug template')
    status, pr_form = web(f'/{organization}/private-collaboration/compare/main...feature/template-and-pr')
    pr_text = html.unescape(pr_form.decode(errors='replace'))
    require(status == 200 and '## 问题与结果' in pr_text and '模板 UI 验证' in pr_text,
            'pull request form did not prefill the default-branch PR template')
    audit.pass_('ISS-03/PR-06', 'real_integration',
                'Gitea parsed three default-branch issue templates and native issue/PR forms rendered their actual prefilled content')


def issue_flow(api, organization, accounts, audit):
    base = f'/api/v1/repos/{organization}/private-collaboration'
    admin = accounts['admin']['token']
    writer = accounts['write']['token']
    _, label, _ = api.request('POST', base + '/labels', token=admin,
                              body={'name': 'tb03-verified', 'color': '0052cc', 'description': 'generated fixture'}, expected=(201,))
    _, milestone, _ = api.request('POST', base + '/milestones', token=admin,
                                  body={'title': 'T-B03 milestone', 'description': 'generated fixture'}, expected=(201,))
    _, issue, _ = api.request('POST', base + '/issues', token=writer, body={
        'title': '[Task] T-B03 generated issue', 'body': 'Safe generated collaboration fixture.',
        'labels': [label['id']], 'milestone': milestone['id'], 'assignees': [accounts['write']['username']]}, expected=(201,))
    index = issue['number']
    api.request('POST', base + f'/issues/{index}/comments', token=accounts['read']['token'],
                body={'body': 'Reader collaboration comment on generated issue.'}, expected=(201,))
    _, closed, _ = api.request('PATCH', base + f'/issues/{index}', token=writer, body={'state': 'closed'}, expected=(201,))
    require(closed.get('state') == 'closed', 'issue close did not persist')
    _, reopened, _ = api.request('PATCH', base + f'/issues/{index}', token=writer, body={'state': 'open'}, expected=(201,))
    require(reopened.get('state') == 'open' and reopened.get('milestone', {}).get('id') == milestone['id']
            and label['id'] in {item['id'] for item in reopened.get('labels', [])}, 'issue reopen/metadata mismatch')
    audit.pass_('ISS-01/02', 'real_integration',
                'writer created labeled/assigned/milestoned issue, reader commented, writer closed and reopened with metadata retained')


def get_main_sha(api, organization, token):
    _, branch, _ = api.request('GET', f'/api/v1/repos/{organization}/private-collaboration/branches/main',
                               token=token, expected=(200,))
    return branch['commit']['id']


def protect_main(api, policy, organization, accounts, audit):
    payload = copy.deepcopy(policy['branch_policy'])
    _, actual, _ = api.request('GET', f'/api/v1/repos/{organization}/private-collaboration', token=accounts['admin']['token'])
    require(actual.get('permissions', {}).get('admin') is True, 'admin actor lost repository administration before protection')
    _, protection, _ = api.request('POST', f'/api/v1/repos/{organization}/private-collaboration/branch_protections',
                                   token=accounts['admin']['token'], body=payload, expected=(201,))
    for key, value in payload.items():
        require(protection.get(key) == value, 'branch protection field mismatch: ' + key)
    audit.pass_('REP-16/SEC-01/02', 'real_integration',
                'main protection requires one approval and signed commits, blocks stale/rejected/outdated/requested review and admin merge override; no status contexts configured')


def create_rewrite_commit(writer_repo, signing_key):
    tree = require_git_success(git_run(['-C', str(writer_repo), 'rev-parse', 'main^{tree}']), 'rewrite fixture tree')
    # No parent: the proposed ref really replaces history, even in a one-commit repository.
    rewrite = require_git_success(git_run(['-C', str(writer_repo), '-c', 'gpg.format=ssh', '-c',
        'user.signingkey=' + str(signing_key), 'commit-tree', '-S', tree, '-m', 'test: denied signed history rewrite']),
        'signed non-fast-forward fixture')
    result = git_run(['-C', str(writer_repo), 'merge-base', '--is-ancestor', 'main', rewrite])
    require(result.returncode == 1, 'force-push fixture must be a genuine non-fast-forward update')
    return rewrite


def protected_push_negatives(writer_repo, api, organization, accounts, audit):
    original = get_main_sha(api, organization, accounts['admin']['token'])
    result = git_run(['-C', str(writer_repo), 'push', 'origin', 'feature/template-and-pr:main'],
                     env=git_env(accounts['write']), timeout=60)
    require_git_rejection(result, 'writer direct push to protected main')
    require(get_main_sha(api, organization, accounts['admin']['token']) == original,
            'protected main changed after direct-push rejection')
    rewrite = create_rewrite_commit(writer_repo, accounts['write']['key'])
    result = git_run(['-C', str(writer_repo), 'push', '--force', 'origin', rewrite + ':main'],
                     env=git_env(accounts['write']), timeout=60)
    require_git_rejection(result, 'writer force push to protected main')
    require(get_main_sha(api, organization, accounts['admin']['token']) == original,
            'protected main changed after force-push rejection')
    audit.pass_('SC-06-core', 'real_integration',
                'writer direct push and signed non-fast-forward history rewrite were rejected and main SHA remained unchanged')


def pull_request_flow(api, organization, accounts, folder, audit):
    base = f'/api/v1/repos/{organization}/private-collaboration'
    writer = accounts['write']['token']
    admin = accounts['admin']['token']
    before = get_main_sha(api, organization, admin)
    _, pr, _ = api.request('POST', base + '/pulls', token=writer, body={
        'title': 'feat: T-B03 safe collaboration change', 'body': 'Generated PR only.',
        'head': 'feature/template-and-pr', 'base': 'main'}, expected=(201,))
    number = pr['number']
    head_sha = pr['head']['sha']
    api.request('POST', base + f'/pulls/{number}/reviews', token=writer,
                body={'event': 'APPROVED', 'body': 'author self approval must not count'}, expected=(422,))
    _, changes, _ = api.request('POST', base + f'/pulls/{number}/reviews', token=admin, body={
        'event': 'REQUEST_CHANGES', 'body': 'Generated request-changes review.', 'commit_id': head_sha,
        'comments': [{'path': 'feature.txt', 'new_position': 1, 'old_position': 0,
                      'body': 'Generated inline review comment.'}]}, expected=(200,))
    require(changes.get('state') == 'REQUEST_CHANGES' and changes.get('comments_count', 0) >= 1,
            'request-changes inline review not recorded')
    api.request('POST', base + f'/pulls/{number}/merge', token=admin,
                body={'do': 'squash', 'head_commit_id': head_sha}, expected=(405, 409))
    require(get_main_sha(api, organization, admin) == before, 'main changed despite requested-changes block')
    _, approved, _ = api.request('POST', base + f'/pulls/{number}/reviews', token=admin,
                                 body={'event': 'APPROVED', 'body': 'Generated independent approval.',
                                       'commit_id': head_sha}, expected=(200,))
    require(approved.get('state') == 'APPROVED', 'independent approval not recorded')
    api.request('POST', base + f'/pulls/{number}/merge', token=admin,
                body={'do': 'merge', 'head_commit_id': head_sha}, expected=(405, 409))
    require(get_main_sha(api, organization, admin) == before, 'main changed despite disabled merge-commit method')
    api.request('POST', base + f'/pulls/{number}/merge', token=admin,
                body={'do': 'squash', 'head_commit_id': head_sha}, expected=(200,))
    _, merged_pr, _ = api.request('GET', base + f'/pulls/{number}', token=admin, expected=(200,))
    require(merged_pr.get('merged') is True and merged_pr.get('merge_commit_sha'), 'PR did not become merged')
    merged_sha = merged_pr['merge_commit_sha']
    _, commit, _ = api.request('GET', base + f'/git/commits/{merged_sha}', token=admin, expected=(200,))
    verification = (commit.get('commit') or {}).get('verification') or commit.get('verification') or {}
    require(bool(verification.get('signature')), 'server Squash commit lacks a signature')
    require(verification.get('verified') is True,
            'server Squash signature is not trusted: reason=' + repr(verification.get('reason')))
    clone = folder / 'clones/merged-verification'
    https_port = urllib.parse.urlsplit(api.base).port
    require(https_port is not None, 'API base lacks HTTPS port')
    require_git_success(git_run(['clone', http_remote(https_port, accounts['read'], organization,
                                                       'private-collaboration'), str(clone)], env=git_env(accounts['read']), timeout=120),
                        'merged-content verification clone')
    main_sha = require_git_success(git_run(['-C', str(clone), 'rev-parse', 'main']), 'merged main SHA')
    require(main_sha == merged_sha, 'API and Git merge SHA differ')
    parents = require_git_success(git_run(['-C', str(clone), 'rev-list', '--parents', '-n', '1', main_sha]), 'Squash parents').split()
    require(len(parents) == 2, 'Squash commit must have exactly one parent')
    commit_text = require_git_success(git_run(['-C', str(clone), 'cat-file', '-p', main_sha]), 'signed commit object')
    require('gpgsig -----BEGIN SSH SIGNATURE-----' in commit_text, 'Squash commit object lacks SSH signature')
    feature_tree = require_git_success(git_run(['-C', str(clone), 'rev-parse', 'origin/feature/template-and-pr^{tree}']), 'feature tree')
    main_tree = require_git_success(git_run(['-C', str(clone), 'rev-parse', 'main^{tree}']), 'main tree')
    require(feature_tree == main_tree and (clone / 'feature.txt').read_text() == 'T-B03 safe feature content\n',
            'Squash content differs from reviewed feature tree')
    audit.pass_('PR-01/02/03/04 SEC-02', 'real_integration',
                'author self-approval rejected; admin inline request-changes blocked merge; independent approval recorded; merge method rejected; Squash content/tree/one-parent commit and server SSH signature verified')
    return merged_sha


def revoke_and_restore_reader(api, organization, team_ids, accounts, audit):
    team_id = team_ids['readers']
    admin = accounts['bootstrap']['token']
    reader = accounts['read']['token']
    api.request('DELETE', f'/api/v1/teams/{team_id}/members/{accounts["read"]["username"]}', token=admin, expected=(204,))
    api.request('GET', f'/api/v1/repos/{organization}/private-collaboration', token=reader, expected=(404,))
    api.request('PUT', f'/api/v1/teams/{team_id}/members/{accounts["read"]["username"]}', token=admin, expected=(204,))
    api.request('GET', f'/api/v1/repos/{organization}/private-collaboration', token=reader, expected=(200,))
    audit.pass_('ORG-01/AC-AUTH-revoke', 'real_integration',
                'removing reader team membership immediately hid private repository; re-adding restored read access')


def write_report(report_path, report):
    # Publish a fresh failure before touching the Engine or credentials. Atomic
    # replacement also prevents an interrupted write from leaving half a JSON.
    report_path.parent.mkdir(parents=True, exist_ok=True)
    require(not report_path.is_symlink(), 'report must not be a symlink')
    fd, temporary = tempfile.mkstemp(prefix='.' + report_path.name + '-', dir=report_path.parent)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(report, stream, indent=2, ensure_ascii=False)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, report_path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def run_real_probe(report_path):
    report = {
        'task_id': 'T-B03', 'kind': 'real_disposable_core_collaboration',
        'checked_at': datetime.now(timezone.utc).isoformat(), 'result': 'FAIL',
        'checks': [], 'cleanup': 'NOT_RUN: no task resources created',
    }
    write_report(report_path, report)
    try:
        execute_real_probe(report)
    except (Exception, KeyboardInterrupt) as error:
        report['result'] = 'FAIL'
        # Unknown exceptions can contain response bodies, URLs or credentials.
        report['reason'] = str(error) if isinstance(error, manage.Refused) else type(error).__name__
    finally:
        write_report(report_path, report)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report['result'] == 'PASS' else 1


def execute_real_probe(report):
    folder = PROBE_PARENT / FOLDER_NAME
    folder_created = False
    stack = None
    try:
        policy = read_policy()
        report['environment'] = require_engine_for_probe()
        report['profile_version'] = policy['version']
        report['limits'] = policy['not_claimed']
        report['input_sha256'] = {
            'policy': sha256(POLICY_PATH), 'script': sha256(Path(__file__)),
            'base_manage': sha256(manage.ROOT / 'manage.py'),
            'base_compose': sha256(manage.ROOT / 'compose.yaml'),
            'base_app_ini': sha256(manage.ROOT / 'gitea.app.ini'),
            'gitea_issue_templates': {path.name: sha256(path) for path in sorted((manage.ROOT.parent.parent / '.gitea/ISSUE_TEMPLATE').glob('*.md'))},
            'gitea_pr_template': sha256(manage.ROOT.parent.parent / '.gitea/PULL_REQUEST_TEMPLATE.md'),
        }
        require(not folder.exists() and not folder.is_symlink(), 'fixed task-owned probe folder already exists')
        folder.mkdir(mode=0o700)
        folder_created = True
        folder.chmod(0o700)
        project = 'luojia-b03-collab-' + secrets.token_hex(6)
        report['project'] = project
        https_port = find_free_port()
        ssh_port = find_free_port()
        while ssh_port == https_port:
            ssh_port = find_free_port()
        audit = Audit()
        report['checks'] = audit.checks
        values = create_secret_material(folder)
        app_ini = render_app_ini(folder, values, https_port, ssh_port)
        caddyfile = render_caddyfile(folder)
        signing_public = (folder / 'secrets/gitea_signing_key.pub').read_text().strip()
        validate_rendered_settings(app_ini, caddyfile, signing_public)
        model = build_profile(folder, project, https_port, ssh_port)
        guard_profile(model, folder, project, https_port, ssh_port)
        if hasattr(os, 'sync'):
            os.sync()
        audit.pass_('TB03-CONFIG', 'deployment',
                    'pinned linux/amd64 images, owned volumes/secrets, loopback HTTPS/SSH, no DB port/socket/privilege; Actions/packages/webhooks/custom hooks disabled')
        stack = DisposableStack(folder, project, model, https_port, ssh_port)
        stack.start()
        ca_file = stack.export_ca()
        api = ApiClient(https_port, ca_file)
        _, version, _ = api.request('GET', '/api/v1/version', expected=(200,))
        require(version.get('version') == '28.3.0', 'actual Gitea version mismatch')
        try:
            urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                f'https://localhost:{https_port}/api/healthz', timeout=8)
        except urllib.error.URLError as error:
            require(isinstance(error.reason, ssl.SSLCertVerificationError), 'untrusted TLS failed for another reason')
        else:
            raise manage.Refused('untrusted local CA unexpectedly accepted')
        audit.pass_('OPS-02-profile', 'deployment', 'Gitea 28.3.0 healthy behind verified local TLS; default trust rejected private CA')
        assert_server_signing_key(stack, api, signing_public, audit)
        accounts = create_accounts(stack)
        for account in accounts.values():
            account['ca_file'] = ca_file
        create_actor_keys(folder, api, accounts)
        write_token_files(folder, accounts)
        seed = init_seed_repo(folder)
        team_ids = create_org_teams_repos(api, policy, accounts, seed, https_port, audit)
        assert_api_permissions(api, policy, accounts, audit)
        assert_admin_team_boundary(api, policy, accounts, team_ids, audit)
        known_hosts, fingerprint = prepare_known_hosts(stack, folder)
        report['ssh_host_key_fingerprint'] = fingerprint
        writer_repo = clone_and_push_matrix(folder, stack, api, policy, accounts, known_hosts, audit)
        assert_repository_views(api, folder, policy['organization']['name'], accounts, stack.https_port, writer_repo, audit)
        test_fork(api, policy['organization']['name'], accounts, audit)
        assert_template_api_and_ui(api, folder, policy['organization']['name'], accounts, https_port, audit)
        issue_flow(api, policy['organization']['name'], accounts, audit)
        protect_main(api, policy, policy['organization']['name'], accounts, audit)
        protected_push_negatives(writer_repo, api, policy['organization']['name'], accounts, audit)
        merged_sha = pull_request_flow(api, policy['organization']['name'], accounts, folder, audit)
        report['verified_merge_sha'] = merged_sha
        revoke_and_restore_reader(api, policy['organization']['name'], team_ids, accounts, audit)
        audit.not_run('AC-GATE-trusted-source-final-ref', 'real_integration',
                      'T-C08 not implemented: native statuses/verified badge do not prove trusted producer, candidate binding, anti-replay, or final-ref authorization')
        audit.not_run('AC-PUSH-global-entry-coverage', 'real_integration',
                      'T-C07/T-B08 not implemented: this task did not claim Web/API/import/mirror/new-repo global receive protection')
        report['result'] = 'PASS'
    finally:
        try:
            if stack is not None:
                stack.cleanup()
            if folder_created:
                shutil.rmtree(folder)
                report['cleanup'] = 'PASS: random task containers/networks/volumes and credential workspace removed'
        except Exception:
            report['result'] = 'FAIL'
            report['cleanup'] = 'FAIL: retained task workspace for scoped recovery: ' + str(folder)
            raise


def check_policy_only():
    policy = read_policy()
    required_templates = sorted((manage.ROOT.parent.parent / '.gitea/ISSUE_TEMPLATE').glob('*.md'))
    require([path.name for path in required_templates] == ['bug_report.md', 'feature_request.md', 'task.md'],
            'expected Gitea issue template set changed')
    require((manage.ROOT.parent.parent / '.gitea/PULL_REQUEST_TEMPLATE.md').is_file(), 'Gitea PR template missing')
    print(json.dumps({'task_id': 'T-B03', 'kind': 'static_policy', 'result': 'PASS',
                      'profile_version': policy['version'], 'issue_templates': [path.name for path in required_templates],
                      'pr_template': '.gitea/PULL_REQUEST_TEMPLATE.md'}, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, help='Run the disposable real probe and save a redacted JSON report')
    parser.add_argument('--check-policy', action='store_true', help='Validate only the committed policy/template inputs')
    args = parser.parse_args()
    if args.check_policy == bool(args.report):
        parser.error('choose exactly one of --check-policy or --report')
    try:
        return check_policy_only() if args.check_policy else run_real_probe(args.report)
    except (manage.Refused, OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print('FAIL: ' + (str(error) if isinstance(error, manage.Refused) else type(error).__name__), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
