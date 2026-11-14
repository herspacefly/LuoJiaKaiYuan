"""T-D02 fixtures on the unchanged, guarded T-B03 disposable platform profile."""
from __future__ import annotations

import base64
import json
from pathlib import Path
import re
import urllib.request

import verify_collaboration as b03

ROOT = Path(__file__).resolve().parents[3]
# Organization write scope is required to test that the ACL itself rejects team
# privilege escalation; a read-only scope could otherwise mask an ACL defect.
SCOPES = ('write:repository', 'write:organization', 'write:issue', 'write:user')


def own_token_list(api, account):
    """Gitea token management uses the owner's password, never a site token."""
    encoded = base64.b64encode((account['username'] + ':' + account['password']).encode()).decode()
    request = urllib.request.Request(api.base + '/api/v1/users/' + account['username'] + '/tokens',
                                     headers={'Authorization': 'Basic ' + encoded})
    with api.opener.open(request, timeout=10) as response:
        b03.require(response.status == 200, 'D02_TOKEN_LIST_STATUS')
        data = json.loads(response.read(b03.MAX_HTTP_BODY))
    b03.require(isinstance(data, list), 'D02_TOKEN_LIST_SHAPE')
    return data


def accounts(stack, api, folder, ca_file):
    result = {}
    for role, username in {'bootstrap': 'b03-bootstrap', **b03.ROLE_USERNAMES}.items():
        args = ['admin', 'user', 'create', '--username', username, '--email', username + '@example.invalid',
                '--random-password', '--random-password-length', '40', '--must-change-password=false']
        if role == 'bootstrap':
            args.append('--admin')
        password = b03.parse_created_password(stack.cli(args))
        token_name = 'td02-' + role
        scopes = ['all'] if role == 'bootstrap' else list(SCOPES)
        token = stack.cli(['admin', 'user', 'generate-access-token', '--username', username,
                           '--token-name', token_name, '--scopes', ','.join(scopes), '--raw']).strip()
        b03.require(re.fullmatch(r'[A-Za-z0-9_-]{20,128}', token) is not None, 'D02_TOKEN_FORMAT')
        account = dict(username=username, password=password, token=token,
                       token_name=token_name, ca_file=ca_file)
        listed = [t for t in own_token_list(api, account) if t['name'] == token_name]
        b03.require(len(listed) == 1 and type(listed[0]['id']) is int, 'D02_TOKEN_ID')
        account['token_id'] = listed[0]['id']
        if role != 'bootstrap':
            b03.require(set(listed[0]['scopes']) == set(SCOPES), 'D02_ROLE_TOKEN_SCOPES')
        result[role] = account
        key = folder / ('id_' + role + '_ed25519')
        generated = b03.manage.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C',
                                   username + '@example.invalid', '-f', str(key)])
        b03.require(generated.returncode == 0, 'D02_KEY_GENERATION')
        key.chmod(0o600)
        public = key.with_suffix('.pub')
        public.chmod(0o600)
        # Same key capability for every actor: a read-only SSH key could conceal
        # a broken repository ACL, just as a read-only token scope could.
        api.request('POST', '/api/v1/user/keys', token=token,
                    body={'title': token_name, 'key': public.read_text().strip(), 'read_only': False},
                    expected=(201,))
        account['key'] = key
    b03.write_token_files(folder, result)
    return result


def seed_repository(folder):
    seed = folder / 'seed'
    seed.mkdir(mode=0o700)
    (seed / 'README.md').write_bytes((ROOT / 'tests/fixtures/permissions/README.md').read_bytes())
    commands = [
        ['init', '-b', 'main', str(seed)],
        ['-C', str(seed), 'config', 'user.name', 'T-D02 synthetic fixture'],
        ['-C', str(seed), 'config', 'user.email', 'td02@example.invalid'],
        ['-C', str(seed), 'add', 'README.md'],
        ['-C', str(seed), 'commit', '-m', 'test: initialize harmless T-D02 fixture'],
    ]
    for command in commands:
        b03.require_git_success(b03.git_run(command), 'D02_SEED')
    return seed
