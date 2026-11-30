#!/usr/bin/env python3
"""Disposable real Gitea create/migrate checks; never runs repository code.

Uses locked official images, SQLite by default or isolated PostgreSQL, loopback-only
ingress and generated users. Optionally checks native pages with real Chromium.
Fetches a tiny public GitHub repository as data; browser credentials stay on stdin.
Deletes only the random container and temporary fixture this command creates.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

import manage
import repository_onboarding as onboarding


def run(args, timeout=120, *, data=None):
    result = subprocess.run(args, input=data, capture_output=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError('command failed: ' + args[0])
    return result.stdout.decode().strip()


def verify(report_path, *, database='sqlite', browser=False, migration_service='git'):
    # Reserve the evidence path before creating any runtime resources.
    fd = os.open(report_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    os.close(fd)
    name = 'luojia-onboarding-' + secrets.token_hex(6)
    checks = []
    report = {'scope': 'disposable ' + database + ' Gitea; Git integrity, not security scanning',
              'database': database, 'real_browser': browser,
              'browser_migration_service': migration_service if browser else None,
              'image': manage.image_refs(manage.load_lock())['gitea'],
              'checks': checks, 'server_changed': False,
              'source_sha256': {path: hashlib.sha256((manage.ROOT / path).read_bytes()).hexdigest()
                  for path in ('verify_repository_onboarding.py', 'repository_onboarding.py',
                      'gitea-custom/public/assets/luojia-repositories.js',
                      'gitea-custom/public/assets/luojia-file-view.js',
                      'gitea-custom/templates/custom/footer.tmpl')}}
    created = False
    pg_created = False
    network_created = False
    pg_name, network_name = name + '-pg', name + '-data'
    try:
        with tempfile.TemporaryDirectory(prefix=name) as folder:
            folder = Path(folder)
            folder.chmod(0o755)
            data = folder / 'data'
            data.mkdir(mode=0o755)
            password = secrets.token_hex(32)
            if database == 'postgres':
                password_file = folder / 'pg-password'
                password_file.write_text(password)
                password_file.chmod(0o600)
                if os.getuid() != 1000: os.chown(password_file, 1000, 1000)
                run(['docker', 'network', 'create', '--internal', '--label',
                     'org.luojia.task=repository-onboarding', network_name])
                network_created = True
                pg_image = manage.image_refs(manage.load_lock())['postgres']
                report['postgres_image'] = pg_image
                run(['docker', 'create', '--name', pg_name, '--label', 'org.luojia.task=repository-onboarding',
                     '--network', network_name, '--user', '1000:1000', '--read-only', '--cap-drop', 'ALL',
                     '--security-opt', 'no-new-privileges:true', '--memory', '512m', '--cpus', '1',
                     '--pids-limit', '128', '--tmpfs', '/tmp:size=64m,mode=1777',
                     '--tmpfs', '/var/run/postgresql:size=16m,mode=1777',
                     '--tmpfs', '/var/lib/postgresql/data:size=256m,uid=1000,gid=1000,mode=0700',
                     '-v', str(password_file) + ':/run/secrets/pg-password:ro',
                     '-e', 'POSTGRES_PASSWORD_FILE=/run/secrets/pg-password',
                     '-e', 'POSTGRES_INITDB_ARGS=--auth-host=scram-sha-256 --auth-local=trust',
                     '-e', 'PGDATA=/var/lib/postgresql/data/pgdata', pg_image])
                pg_created = True
                run(['docker', 'start', pg_name])
                for _ in range(60):
                    ready = subprocess.run(['docker', 'exec', pg_name, 'pg_isready', '-h', '127.0.0.1', '-U', 'postgres'],
                                           capture_output=True, timeout=10)
                    if ready.returncode == 0: break
                    time.sleep(1)
                else: raise RuntimeError('PostgreSQL did not become healthy')
                run(['docker', 'exec', '-i', pg_name, 'psql', '-U', 'postgres', '-v', 'ON_ERROR_STOP=1'],
                    data=("CREATE ROLE gitea LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD '" + password +
                          "';\nCREATE DATABASE gitea OWNER gitea;\n").encode())
            config = onboarding.render(f'''APP_NAME = 珞珈开源仓库入口验收
RUN_USER = git
WORK_PATH = /var/lib/gitea
[database]
DB_TYPE = sqlite3
PATH = /var/lib/gitea/test.db
[server]
HTTP_ADDR = 0.0.0.0
HTTP_PORT = 3000
ROOT_URL = http://localhost:3000/
DISABLE_SSH = true
LFS_START_SERVER = false
[repository]
ROOT = /var/lib/gitea/git/repositories
DEFAULT_BRANCH = main
DISABLE_HTTP_GIT = false
[security]
INSTALL_LOCK = true
SECRET_KEY = {secrets.token_hex(32)}
INTERNAL_TOKEN = {secrets.token_hex(32)}
IMPORT_LOCAL_PATHS = false
DISABLE_GIT_HOOKS = true
DISABLE_WEBHOOKS = true
[service]
DISABLE_REGISTRATION = true
PASSWORD_COMPLEXITY = off
[actions]
ENABLED = false
[git]
HOME_PATH = /var/lib/gitea/git-home
[log]
LEVEL = Warn
''')
            if database == 'postgres':
                config = onboarding.render(config, {'database': {
                    'DB_TYPE': 'postgres', 'HOST': pg_name + ':5432', 'NAME': 'gitea',
                    'USER': 'gitea', 'PASSWD': password, 'SSL_MODE': 'disable'}})
            (data / 'app.ini').write_text(config)
            # Official rootless image uses uid1000; fixture contains only random,
            # disposable secrets, never project credentials or repository code.
            if os.getuid() != 1000:
                os.chown(data, 1000, 1000)
                os.chown(data / 'app.ini', 1000, 1000)
            (data / 'app.ini').chmod(0o600)
            run(['docker', 'create', '--name', name, '--label', 'org.luojia.task=repository-onboarding',
                 '--user', '1000:1000', '--read-only', '--cap-drop', 'ALL',
                 '--security-opt', 'no-new-privileges:true', '--memory', '768m', '--cpus', '1',
                 '--pids-limit', '128', '--tmpfs', '/tmp:size=128m,mode=1777',
                 '-p', '127.0.0.1::3000', '-v', str(data) + ':/var/lib/gitea',
                 '-v', str(manage.ROOT / 'gitea-custom') + ':/var/lib/gitea/custom:ro',
                 '--entrypoint', '/usr/local/bin/gitea', report['image'],
                 '-c', '/var/lib/gitea/app.ini', 'web'])
            created = True
            if database == 'postgres': run(['docker', 'network', 'connect', network_name, name])
            run(['docker', 'start', name])
            port = run(['docker', 'port', name, '3000/tcp']).split(':')[-1]
            origin = 'http://127.0.0.1:' + port
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

            def request(method, path, body=None, token=None, timeout=60):
                headers = {'Accept': 'application/json'}
                if token: headers['Authorization'] = 'token ' + token
                if body is not None: headers['Content-Type'] = 'application/json'
                req = urllib.request.Request(origin + path,
                    data=None if body is None else json.dumps(body).encode(), headers=headers, method=method)
                try:
                    with opener.open(req, timeout=timeout) as response:
                        return response.status, response.read(4 * 1024**2)
                except urllib.error.HTTPError as exc:
                    return exc.code, exc.read(4 * 1024**2)

            def check(label, condition):
                checks.append({'id': label, 'result': 'PASS' if condition else 'FAIL'})
                if not condition: raise RuntimeError(label)

            for _ in range(60):
                try:
                    if request('GET', '/api/healthz')[0] == 200: break
                except (OSError, urllib.error.URLError): pass
                time.sleep(1)
            else: raise RuntimeError('Gitea did not become healthy')

            def cli(arguments):
                return run(['docker', 'exec', name, '/usr/local/bin/gitea', '-c',
                            '/var/lib/gitea/app.ini', 'admin', 'user', *arguments])

            tokens, passwords = {}, {}
            for username, admin in [('onboarding-operator', True), ('onboarding-user', False)]:
                created_user = cli(['create', '--username', username, '--email', username + '@example.invalid',
                     '--random-password', '--must-change-password=false'] + (['--admin'] if admin else []))
                matches = re.findall(r"^generated random password is '(.*)'$", created_user, re.MULTILINE)
                if len(matches) != 1: raise RuntimeError('generated password format')
                passwords[username] = matches[0]
                raw = cli(['generate-access-token', '--username', username, '--token-name', 'fixture',
                           '--scopes', 'all', '--raw'])
                if not re.fullmatch('[a-f0-9]{40}', raw): raise RuntimeError('token format')
                tokens[username] = raw
            user = tokens['onboarding-user']

            # Verify the normalization adapter against the real official API,
            # including an old explicit limit of zero, without reading Gitea SQL.
            class LocalAdmin:
                def request(self, method, path, payload=None):
                    status, raw = request(method, '/api/v1' + path, payload, tokens['onboarding-operator'])
                    if status != 200: raise RuntimeError('admin API ' + str(status))
                    return json.loads(raw)
            local_api = LocalAdmin()
            local_api.request('PATCH', '/admin/users/onboarding-user', {'source_id': 0, 'max_repo_creation': 0})
            check('explicit-zero-limit-rejects-create', request('POST', '/api/v1/user/repos', {'name': 'blocked'}, user)[0] not in (200, 201))
            check('normalize-existing-accounts', onboarding.normalize_users(local_api, True)['api_acknowledged'] == 2)

            for index in range(7):
                status, raw = request('POST', '/api/v1/user/repos', {'name': 'created-' + str(index),
                    'auto_init': True, 'readme': 'Default', 'private': True, 'default_branch': 'main'}, user)
                check('ordinary-user-create-' + str(index), status == 201 and not json.loads(raw)['empty'])
            check('duplicate-name-rejected', request('POST', '/api/v1/user/repos', {'name': 'created-0'}, user)[0] == 409)
            check('anonymous-create-rejected', request('POST', '/api/v1/user/repos', {'name': 'anonymous'})[0] in (401, 403))
            check('unauthorized-owner-rejected', request('POST', '/api/v1/admin/users/onboarding-operator/repos', {'name': 'unauthorized'}, user)[0] == 403)

            status, raw = request('POST', '/api/v1/repos/migrate', {
                'clone_addr': 'https://github.com/octocat/Hello-World.git',
                'repo_name': 'imported', 'private': True, 'mirror': False}, user, timeout=120)
            check('public-github-migration', status == 201 and not json.loads(raw)['empty'])
            repo = '/var/lib/gitea/git/repositories/onboarding-user/imported.git'
            run(['docker', 'exec', name, 'git', '--git-dir=' + repo, 'fsck', '--full', '--strict'])
            check('migrated-object-integrity', True)
            refs = run(['docker', 'exec', name, 'git', '--git-dir=' + repo, 'for-each-ref', '--format=%(refname) %(objectname)', 'refs/heads', 'refs/tags'])
            source_refs = run(['docker', 'exec', name, 'git', 'ls-remote', '--heads', '--tags', 'https://github.com/octocat/Hello-World.git'])
            actual = {line.split()[0]: line.split()[1] for line in refs.splitlines()}
            expected = {line.split()[1]: line.split()[0] for line in source_refs.splitlines() if not line.endswith('^{}')}
            check('migration-preserves-branches-and-tags', actual == expected and bool(actual))
            status, _ = request('POST', '/api/v1/repos/migrate', {'clone_addr': 'http://127.0.0.1:3000/a/b.git', 'repo_name': 'ssrf'}, user)
            check('loopback-migration-rejected', status not in (200, 201))
            check('failed-import-not-published', request('GET', '/api/v1/repos/onboarding-user/ssrf', token=user)[0] == 404)
            status, _ = request('POST', '/api/v1/repos/migrate', {'clone_addr': 'https://github.com/octocat/luojia-nonexistent-' + name + '.git', 'repo_name': 'missing'}, user)
            check('missing-source-not-success', status not in (200, 201))
            status, raw = request('GET', '/api/v1/repos/onboarding-user/missing', token=user)
            # The native API can retain an empty placeholder for a failed clone.
            # It must never contain imported code or be counted as a success.
            check('missing-source-no-imported-code', status == 404 or (status == 200 and json.loads(raw)['empty'] is True))
            footer = request('GET', '/user/login')[1]
            check('native-page-loads-custom-footer', b'/assets/luojia-repositories.js' in footer)
            check('native-page-loads-file-view-enhancer', b'/assets/luojia-file-view.js' in footer)
            check('custom-script-served', request('GET', '/assets/luojia-repositories.js')[0] == 200)
            check('file-view-script-served', request('GET', '/assets/luojia-file-view.js')[0] == 200)
            check('fetch-integrity-enabled', run(['docker', 'exec', name, 'git', 'config', '--file', '/var/lib/gitea/git-home/.gitconfig', '--get', 'fetch.fsckObjects']) == 'true')
            if browser:
                script = manage.ROOT / 'verify_repository_browser.cjs'
                report['source_sha256'][script.name] = hashlib.sha256(script.read_bytes()).hexdigest()
                result = subprocess.run(['node', str(script)], input=json.dumps({
                    'origin': origin, 'username': 'onboarding-user', 'password': passwords['onboarding-user'],
                    'serviceType': 2 if migration_service == 'github' else 1}).encode(),
                    capture_output=True, timeout=240)
                try: outcome = json.loads(result.stdout)
                except ValueError: raise RuntimeError('browser report unavailable') from None
                report['browser_runtime'] = outcome.get('runtime', {})
                if outcome.get('diagnostics'): report['browser_diagnostics'] = outcome['diagnostics']
                for item in outcome['checks']: check(item['id'], item['result'] == 'PASS')
                check('browser-process-completed', result.returncode == 0)
            report['result'] = 'PASS'
    except Exception as exc:
        report['result'] = 'FAIL'
        report['failure'] = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
    finally:
        report.setdefault('cleanup', 'PASS')
        if created:
            try:
                run(['docker', 'rm', '-f', name])
                report['cleanup'] = 'PASS'
            except Exception:
                report['cleanup'] = 'FAIL'
                report['result'] = 'FAIL'
        for owned, args in ((pg_created, ['docker', 'rm', '-f', pg_name]),
                            (network_created, ['docker', 'network', 'rm', network_name])):
            if owned:
                try: run(args)
                except Exception:
                    report['cleanup'] = 'FAIL'
                    report['result'] = 'FAIL'
        report['checked_at'] = datetime.now(timezone.utc).isoformat()
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--database', choices=('sqlite', 'postgres'), default='sqlite')
    parser.add_argument('--browser', action='store_true')
    parser.add_argument('--migration-service', choices=('git', 'github'), default='git')
    args = parser.parse_args()
    raise SystemExit(verify(args.report, database=args.database, browser=args.browser, migration_service=args.migration_service))
