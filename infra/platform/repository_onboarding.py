#!/usr/bin/env python3
"""Prepare an existing app.ini upgrade; normalize account limits via official API.

Preparation never changes the input configuration or starts/restarts a service.
Account normalization defaults to a read-only plan; --apply is an operator action.
"""
import argparse
import configparser
import json
import os
from pathlib import Path
import re
import stat
import sys
import urllib.parse

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'services/integration'))
from luojia_gitea.client import GiteaError, UrllibTransport, validate_base


SETTINGS = {
    'repository': {'MAX_CREATION_LIMIT': '-1', 'USER_MAX_CREATION_LIMIT': '-1',
                   'ORG_MAX_CREATION_LIMIT': '-1', 'DISABLE_MIGRATIONS': 'false'},
    'git.config': {'fetch.fsckObjects': 'true', 'transfer.fsckObjects': 'true',
                   'receive.fsckObjects': 'true'},
    # Gitea still checks resolved IPs on connection/redirect, denying private,
    # loopback and link-local destinations. Do not allow internal source URLs.
    'migrations': {'EGRESS_MODE': 'lax', 'ALLOWED_HOST_LIST': '', 'SKIP_TLS_VERIFY': 'false'},
}


def render(original, settings=None):
    settings = SETTINGS if settings is None else settings
    parser = configparser.ConfigParser(interpolation=None, strict=True)
    parser.read_string('[DEFAULT]\n' + original)
    lines = original.splitlines(keepends=True)
    # Edit only owned keys and preserve comments, unrelated policies and secrets.
    for section, values in settings.items():
        pattern = re.compile(r'^\s*\[' + re.escape(section) + r'\]\s*$', re.I)
        start = next((i for i, line in enumerate(lines) if pattern.match(line.strip())), None)
        if start is None:
            if lines and not lines[-1].endswith('\n'): lines[-1] += '\n'
            lines.extend(['\n[' + section + ']\n'])
            start = len(lines) - 1
        end = next((i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith('[')), len(lines))
        body = lines[start + 1:end]
        for key, value in values.items():
            key_pattern = re.compile(r'^\s*' + re.escape(key) + r'\s*=', re.I)
            index = next((i for i, line in enumerate(body) if key_pattern.match(line)), None)
            replacement = key + ' = ' + value + '\n'
            if index is None:
                if body and not body[-1].endswith('\n'): body[-1] += '\n'
                body.append(replacement)
            else: body[index] = replacement
        lines[start + 1:end] = body
    result = ''.join(lines)
    checked = configparser.ConfigParser(interpolation=None, strict=True)
    checked.read_string('[DEFAULT]\n' + result)
    for section, values in settings.items():
        for key, value in values.items():
            if checked.get(section, key) != value:
                raise ValueError('configuration verification failed')
    return result


def private_read(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'r') as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077
                or info.st_uid not in (os.getuid(), 0)):
            raise ValueError('input must be an owned private regular file (0600)')
        return stream.read()


def prepare(source, output):
    original = private_read(source)
    rendered = render(original)
    # Exclusive private directory avoids replacing any existing preparation.
    output.mkdir(mode=0o700)
    for name, contents in [('app.ini.before', original), ('app.ini', rendered)]:
        fd = os.open(output / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as stream: stream.write(contents)
    return {'status': 'PREPARED_NOT_DEPLOYED', 'configuration': str(output / 'app.ini'),
            'backup': str(output / 'app.ini.before')}


class AdminAPI:
    def __init__(self, origin, token, ca_file=None):
        self.base = validate_base(origin.rstrip('/') + '/api/v1')
        if not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', token):
            raise ValueError('invalid token file')
        self.token = token
        self.transport = UrllibTransport(ca_file)

    def request(self, method, path, payload=None):
        headers = {'Authorization': 'token ' + self.token, 'Accept': 'application/json'}
        body = None
        if payload is not None:
            body = json.dumps(payload).encode()
            headers['Content-Type'] = 'application/json'
        response = self.transport(method, self.base + path, headers, body, 10, 4 * 1024**2)
        if response.status not in (200, 201):
            raise ValueError('account API failed with HTTP ' + str(response.status))
        return json.loads(response.body)


def normalize_users(api, apply=False):
    identity = api.request('GET', '/user')
    if identity.get('is_admin') is not True:
        raise ValueError('site administrator required')
    accounts, seen = [], set()
    for page in range(1, 1001):
        rows = api.request('GET', '/admin/users?limit=50&page=' + str(page))
        if not isinstance(rows, list): raise ValueError('invalid account listing')
        for row in rows:
            if (type(row.get('id')) is not int or row['id'] in seen or
                    not isinstance(row.get('login'), str) or
                    type(row.get('source_id')) is not int or
                    not isinstance(row.get('login_name'), str)):
                raise ValueError('incomplete or repeated account listing')
            seen.add(row['id'])
            accounts.append(row)
        if len(rows) < 50: break
    else:
        raise ValueError('account pagination budget exceeded; no changes attempted')
    # Gitea's User API omits MaxRepoCreation even for administrators. Normalize
    # every user idempotently; never invent a readback of a field it omits.
    changes = accounts
    updated = 0
    if apply:
        for row in changes:
            path = '/admin/users/' + urllib.parse.quote(row['login'], safe='')
            result = api.request('PATCH', path, {'max_repo_creation': -1,
                'source_id': row['source_id'], 'login_name': row['login_name']})
            if (result.get('id') != row['id'] or result.get('source_id') != row['source_id']
                    or result.get('login_name') != row['login_name']):
                raise ValueError('account update not confirmed; rerun the plan to reconcile')
            updated += 1
    return {'status': 'APPLIED' if apply else 'PLAN_ONLY', 'accounts': len(accounts),
            'accounts_to_normalize': len(changes), 'api_acknowledged': updated,
            'limit_readback': 'NOT_EXPOSED_BY_GITEA_API'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    prep = sub.add_parser('prepare')
    prep.add_argument('--config', type=Path, required=True)
    prep.add_argument('--output', type=Path, required=True)
    users = sub.add_parser('normalize-users')
    users.add_argument('--origin', required=True)
    users.add_argument('--token-file', type=Path, required=True)
    users.add_argument('--ca-file')
    users.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    try:
        if args.command == 'prepare': result = prepare(args.config, args.output)
        else:
            api = AdminAPI(args.origin, private_read(args.token_file).strip(), args.ca_file)
            result = normalize_users(api, args.apply)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (ValueError, OSError, configparser.Error, GiteaError):
        # ConfigParser/transport failures may contain credentials. Never echo them.
        print('FAILED: preparation or account normalization failed; no service restart attempted', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
