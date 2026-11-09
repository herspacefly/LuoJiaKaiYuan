#!/usr/bin/env python3
"""Create local B02 handoff accounts through Gitea's official CLI; never print credentials."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import ssl
import sys
import urllib.error
import urllib.request

import manage

ACCOUNTS = (
    ('b02-local-admin', 'local-operator', True),
    ('b02-c-client', 'integration-test', False),
    ('b02-d-reviewer', 'security-test', False),
)


def cli(args):
    result = manage.compose(['exec', '-T', 'gitea', '/usr/local/bin/gitea',
                             '-c', '/etc/gitea/app.ini', 'admin', 'user', *args])
    if result.returncode:
        raise manage.Refused('Gitea account command failed; credential-bearing output withheld')
    return result.stdout


def users():
    result = {}
    for line in cli(['list']).splitlines():
        fields = line.split()
        if not fields or not fields[0].isdigit():
            continue
        if len(fields) != 7 or fields[3] not in ('true', 'false') or fields[4] not in ('true', 'false'):
            raise manage.Refused('unsupported Gitea user list; no account changes attempted')
        result[fields[1]] = {'id': int(fields[0]), 'email': fields[2],
                             'active': fields[3] == 'true', 'admin': fields[4] == 'true'}
    return result


def write_state(path, value):
    if path.exists() or path.is_symlink():
        manage.secure_path(path)
    temporary = path.with_suffix('.pending')
    manage.private_file(temporary, json.dumps(value, indent=2) + '\n')
    temporary.replace(path)


def self_identity(token=None):
    context = ssl.create_default_context(cafile=str(manage.LOCAL / 'ca.crt'))
    request = urllib.request.Request('https://localhost:8443/api/v1/user',
                                     headers={'Authorization': 'token ' + token} if token else {})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context))
    try:
        with opener.open(request, timeout=8) as response:
            return response.status, json.loads(response.read(65536))
    except urllib.error.HTTPError as error:
        return error.code, None


def bootstrap(*, prepare_read_tokens=False):
    manage.check()
    manage.require_engine()
    project = manage.settings()['COMPOSE_PROJECT_NAME']
    folder = manage.LOCAL / 'onboarding'
    if folder.exists() or folder.is_symlink():
        manage.secure_path(folder, True)
    else:
        folder.mkdir(mode=0o700)
    journal = folder / 'state.json'
    if journal.exists() or journal.is_symlink():
        manage.secure_path(journal)
        state = json.loads(journal.read_text())
        if state.get('project') != project or set(state.get('accounts', {})) - {a[0] for a in ACCOUNTS}:
            raise manage.Refused('onboarding journal belongs to another project or profile')
    else:
        state = {'project': project, 'accounts': {}}
        write_state(journal, state)
    current = users()
    for username, purpose, admin in ACCOUNTS:
        email = username + '@example.invalid'
        entry = state['accounts'].get(username)
        credential = folder / (username + '.json')
        if entry is not None:
            if entry.get('state') != 'ready':
                raise manage.Refused('incomplete account operation retained; inspect local journal before recovery')
            manage.secure_path(credential)
            account = current.get(username)
            if not account or account != entry['observed']:
                raise manage.Refused('existing account differs from recorded identity; will not overwrite it')
            saved = json.loads(credential.read_text())
            if saved.get('username') != username or not isinstance(saved.get('password'), str) or len(saved['password']) < 32:
                raise manage.Refused('local account credential file invalid; will not rotate automatically')
            continue
        if username in current or credential.exists() or credential.is_symlink():
            raise manage.Refused('pre-existing account/credential without ownership journal; preserved')
        # Journal before I/O: an ambiguous create failure must not cause password
        # rotation, adoption of an unrelated account, or a falsely successful retry.
        state['accounts'][username] = {'state': 'creating'}
        write_state(journal, state)
        args = ['create', '--username', username, '--email', email, '--random-password',
                '--random-password-length', '40', '--must-change-password=false']
        args += ['--admin'] if admin else ['--restricted']
        output = cli(args)
        matches = re.findall(r"^generated random password is '(.*)'$", output, re.MULTILINE)
        if len(matches) != 1 or len(matches[0]) < 32:
            raise manage.Refused('cannot safely parse generated account password; operation journal retained')
        manage.private_file(credential, json.dumps({'username': username, 'password': matches[0]}, indent=2) + '\n')
        current = users()
        account = current.get(username)
        if not account or account['email'] != email or account['admin'] != admin or not account['active']:
            raise manage.Refused('created account role/identity mismatch; journal retained for inspection')
        state['accounts'][username] = {'state': 'ready', 'observed': account}
        write_state(journal, state)
    token_checks = []
    if prepare_read_tokens:
        manage.export_ca()
        if self_identity()[0] != 401 or self_identity('deliberately_invalid_b02_token')[0] != 401:
            raise manage.Refused('anonymous/wrong-token identity request was not rejected with 401')
        for username, _, admin in ACCOUNTS:
            if admin:
                continue
            credential = folder / (username + '.json')
            saved = json.loads(credential.read_text())
            entry = state['accounts'][username]
            if 'read_token' not in saved:
                if entry.get('token_state'):
                    raise manage.Refused('incomplete token operation retained; no automatic token duplication')
                entry['token_state'] = 'creating'
                write_state(journal, state)
                token = cli(['generate-access-token', '--username', username,
                             '--token-name', 'b02-identity-' + project, '--scopes', 'read:user', '--raw']).strip()
                if not re.fullmatch(r'[A-Za-z0-9_-]{20,128}', token):
                    raise manage.Refused('unexpected token response format; token output withheld')
                saved.update(read_token=token, token_scopes=['read:user'])
                write_state(credential, saved)
                entry['token_state'] = 'ready'
                write_state(journal, state)
            if entry.get('token_state') != 'ready' or saved.get('token_scopes') != ['read:user']:
                raise manage.Refused('local token scope/state differs from read-only profile')
            status, identity = self_identity(saved['read_token'])
            if (status != 200 or not isinstance(identity, dict) or identity.get('login') != username or identity.get('id') != entry['observed']['id']
                    or identity.get('is_admin') is not False):
                raise manage.Refused('authenticated read-only identity does not match non-admin account')
            token_checks.append({'username': username, 'status': 200, 'admin': False, 'scopes': ['read:user']})
    report = {
        'kind': 'local_account_bootstrap', 'connection_contract_version': 'b02-local-handoff-v1',
        'checked_at': datetime.now(timezone.utc).isoformat(),
        'result': 'PASS', 'project': project, 'url': 'https://localhost:8443/',
        'accounts': [{'username': name, 'purpose': purpose, **state['accounts'][name]['observed'],
                      'credential_file': 'infra/platform/.local/onboarding/' + name + '.json',
                      'restricted_requested': not admin} for name, purpose, admin in ACCOUNTS],
        'authenticated_identity_checks': token_checks,
        'connection': {'url': 'https://localhost:8443/', 'scope': 'host-loopback only; not a cross-machine address',
                       'ca_file': 'infra/platform/.local/ca.crt', 'identity_endpoint': 'GET /api/v1/user',
                       'ca_sha256_der': hashlib.sha256(ssl.PEM_cert_to_DER_cert((manage.LOCAL / 'ca.crt').read_text())).hexdigest()
                                        if (manage.LOCAL / 'ca.crt').is_file() else None,
                       'credential_injection': 'load only the approved account JSON; send read_token in Authorization over verified TLS',
                       'integration_database': {'host': 'postgres:5432', 'database': 'integration', 'role': 'integration',
                           'scope': 'approved internal data network only, not host/public TCP',
                           'password_file': 'infra/platform/.local/secrets/integration_db_password'},
                       'ssh': 'disabled on maintenance stack; disposable transport/auth probe available',
                       'login_post': 'exact same-origin only; native session tested separately', 'repository_writes': 'closed', 'oauth_webhook': 'not provisioned'},
        'limits': ['No repository/org ACL or five-role acceptance',
                   'Exact self-identity read, same-origin login POST and same-origin native logout GET only; repository writes stay closed',
                   'Read-only identity tokens created only with explicit --prepare-read-tokens; no credentials sent to members',
                   'This verifies token self-identity only; native login/logout evidence is in session.json; no repository ACL, OAuth or token revocation acceptance',
                   'Only non-admin C/D credential files may be handed to approved local consumers; never the operator file'],
    }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--prepare-read-tokens', action='store_true', help='Create only read:user tokens and verify TLS self-identity/401 cases')
    args = parser.parse_args()
    try:
        report = bootstrap(prepare_read_tokens=args.prepare_read_tokens)
    except (manage.Refused, OSError, ValueError, KeyError, manage.configparser.Error) as error:
        report = {'kind': 'local_account_bootstrap', 'result': 'FAIL',
                  'reason': str(error) if isinstance(error, manage.Refused) else type(error).__name__}
    if args.report:
        args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
