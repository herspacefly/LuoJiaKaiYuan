#!/usr/bin/env python3
"""Disposable real B06 recovery rehearsal. Root on the reviewed demo server only.

Creates its own B02 source and B06 destination. Never stops an existing project.
No repository checkout/build is executed. Report contains no backup or identities.
"""
from __future__ import annotations
import argparse
import base64
import configparser
import datetime as dt
from http.cookies import SimpleCookie
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.parse

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'infra/platform')]
import tb06_recovery as recovery
import tb06_platform_backup as backup
import tb06_platform_restore as restore
import tb06_fixture as fixture
import b08_fixture
import verify_b08_receive as b08
import b08_hooks


def require(value, code):
    if not value:
        raise recovery.Refused(code)


def run(args, data=None, check=True, timeout=300):
    result = subprocess.run(args, input=data, capture_output=True, timeout=timeout)
    if check and result.returncode:
        raise recovery.Refused('command failed: ' + Path(args[0]).name)
    return result


def docker(*args, **kwargs):
    return run(['docker', *args], **kwargs)


class LocalApi:
    """Use operator exec, including when the restored application is loopback-only."""
    def __init__(self, host, token=None):
        self.host, self.token = host, token
        self.cookies = {}

    def raw(self, method, path, payload=None, headers=None):
        values = ['silent', 'show-error', 'max-time = "20"', 'include',
                  'url = ' + json.dumps('http://127.0.0.1:3000' + path),
                  'request = ' + json.dumps(method)]
        headers = dict(headers or {})
        if self.token:
            headers['Authorization'] = 'token ' + self.token
        if self.cookies:
            headers['Cookie'] = '; '.join(k + '=' + v for k, v in self.cookies.items())
        values += ['header = ' + json.dumps(k + ': ' + v) for k, v in headers.items()]
        if payload is not None:
            values += ['data = ' + json.dumps(payload)]
        result = docker('exec', '-i', self.host, 'curl', '--config', '-',
                        data=('\n'.join(values) + '\n').encode())
        head, body = result.stdout.split(b'\r\n\r\n', 1)
        status = int(head.splitlines()[0].split()[1])
        for line in head.decode().splitlines():
            if line.lower().startswith('set-cookie:'):
                jar = SimpleCookie(); jar.load(line.split(':', 1)[1].strip())
                self.cookies.update({k: v.value for k, v in jar.items()})
        return status, body

    def request(self, method, path, body=None, expected=(200,)):
        status, raw = self.raw(method, path, None if body is None else json.dumps(body),
                               {'Content-Type': 'application/json'})
        require(status in expected, 'API_STATUS:' + path + ':' + str(status))
        return status, json.loads(raw) if raw else None

    def login(self, username, password, origin):
        status, page = self.raw('GET', '/user/login')
        parser = b08.FormParser(); parser.feed(page.decode())
        form = b08.find_form(parser.forms, {'user_name', 'password'})
        require(status == 200 and form, 'LOGIN_FORM')
        fields = form['fields'] | {'user_name': username, 'password': password, 'remember': 'true'}
        status, _ = self.raw('POST', '/user/login', urllib.parse.urlencode(fields),
                             {'Content-Type': 'application/x-www-form-urlencoded', 'Origin': origin})
        require(status in (302, 303), 'LOGIN_FAILED:' + str(status))
        require(self.raw('GET', '/user/settings')[0] == 200, 'SESSION_NOT_AUTHENTICATED')


class Rehearsal:
    def __init__(self, report, d08_root):
        self.report_path = report
        self.d08_root = d08_root
        self.workspace = Path(tempfile.mkdtemp(prefix='luojia-b06-review-'))
        self.workspace.chmod(0o700)
        self.projects = []
        self.contexts = []
        self.demo = None
        self.checks = []
        self.report = {'version': 'tb06-real-recovery-v1', 'result': 'FAIL',
                       'scope': 'single-server-fixed-harmless-demo', 'checks': self.checks,
                       'source_files_sha256': {str(p.relative_to(ROOT)): recovery.sha256(p)
                           for p in [*sorted((ROOT / 'scripts').glob('*tb06*.py')),
                                     ROOT / 'infra/platform/b06-restore.override.json',
                                     ROOT / 'infra/platform/b06-policy.json', ROOT / 'infra/runner/lifecycle.py']}}

    def add(self, name, **details):
        self.checks.append({'id': name, 'result': 'PASS', **details})

    def compose(self, context, args, check=True):
        prefix, env = context
        result = subprocess.run(prefix + args, env=env, capture_output=True, timeout=300)
        require(not check or result.returncode == 0, 'COMPOSE:' + args[0])
        return result.stdout

    def sql(self, context, database, sql):
        prefix, env = context
        result = subprocess.run(prefix + ['exec', '-T', 'postgres', 'psql', '-U', 'postgres',
                                '-d', database, '--no-psqlrc', '--set', 'ON_ERROR_STOP=1', '-At'],
                                env=env, input=sql.encode(), capture_output=True, timeout=60)
        require(result.returncode == 0, 'SQL_FAILED')
        return result.stdout

    def cid(self, context, service):
        return self.compose(context, ['ps', '--all', '--quiet', service]).decode().strip()

    def source(self):
        require(os.getuid() == 0, 'ROOT_REQUIRED')
        require(not self.report_path.exists(), 'REPORT_EXISTS')
        os.environ['DOCKER_HOST'] = 'unix:///var/run/docker.sock'
        for key in list(os.environ):
            if key.startswith(('COMPOSE_', 'DOCKER_CONTEXT')):
                os.environ.pop(key)
        initial = docker('ps', '--format', '{{.Names}}').stdout.decode().splitlines()
        self.report['preexisting_running_containers'] = initial
        self.initial = initial
        platform = self.workspace / 'source'; platform.mkdir(mode=0o700)
        for name in recovery.load_json(backup.POLICY)['public_config_files']:
            shutil.copyfile(ROOT / 'infra/platform' / name, platform / name)
            (platform / name).chmod(0o755 if name.endswith(('.py', '.sh')) else 0o600)
        local = platform / '.local'; local.mkdir(mode=0o700)
        sec = local / 'secrets'; sec.mkdir(mode=0o700)
        values = {name: secrets.token_hex(32) for name in (
            'postgres_admin_password', 'gitea_db_password', 'integration_db_password',
            'gitea_secret_key', 'gitea_internal_token', 'oauth2_jwt_secret',
            'lfs_jwt_secret')}
        values['oauth2_jwt_secret'] = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b'=').decode()
        values['lfs_jwt_secret'] = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b'=').decode()
        for name, value in values.items():
            recovery.write_private(sec / name, (value + '\n').encode())
        lock = recovery.load_json(ROOT / 'infra/platform/images.lock.json')
        images = {key.upper() + '_IMAGE': val['repository'] + '@' + val['platform_digest']
                  for key, val in lock['images'].items()}
        project = 'luojia-b02-' + secrets.token_hex(4)
        self.projects.append(project)
        env = dict(COMPOSE_PROJECT_NAME=project, PLATFORM_HOST='localhost', HTTPS_PORT='29443', **images)
        for port in (29443, 29444):
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', port))
        recovery.write_private(local / 'platform.env', ''.join(k + '=' + v + '\n' for k, v in env.items()).encode())
        app = (platform / 'gitea.app.ini').read_text().replace('__GITEA_DB_PASSWORD__', values['gitea_db_password'])
        app = app.replace('__PLATFORM_HOST__', 'localhost').replace('__ROOT_URL__', 'https://localhost:29443/')
        for old, new in [('DISABLE_HTTP_GIT = true', 'DISABLE_HTTP_GIT = false'),
                         ('MAX_CREATION_LIMIT = 0', 'MAX_CREATION_LIMIT = -1'),
                         ('COOKIE_SECURE = true', 'COOKIE_SECURE = false')]:
            app = app.replace(old, new)
        app += '\n[repository.signing]\nINITIAL_COMMIT = never\nCRUD_ACTIONS = never\nWIKI = never\nMERGES = never\n'
        recovery.write_private(local / 'app.ini', app.encode())
        for p in [local, *local.rglob('*'), platform / 'postgres-init.sh']:
            os.chown(p, 1000, 1000)
        files = [platform / 'compose.yaml', platform / 'b06-restore.override.json']
        context = backup.compose_prefix(platform, files, env)
        self.contexts.append(context)
        self.compose(context, ['up', '-d', '--wait', '--wait-timeout', '180'])
        container = self.cid(context, 'gitea')
        fixture.Api = LocalApi
        fixture.container_ip = lambda name: name
        fixture.create(container, self.workspace / 'fixture-credentials.json')
        self.credentials = recovery.load_json(self.workspace / 'fixture-credentials.json')
        api = LocalApi(container, self.credentials['admin']['token'])
        api.request('POST', '/api/v1/orgs/' + fixture.ORG + '/repos',
                    {'name': 'empty-fixture', 'private': True, 'auto_init': False}, expected=(201,))
        browser = LocalApi(container)
        browser.login(fixture.ADMIN, self.credentials['admin']['password'], 'https://localhost:29443')
        self.old_cookies = dict(browser.cookies)
        require(any('remember' in key.lower() or 'incredible' in key.lower() for key in self.old_cookies), 'REMEMBER_COOKIE_MISSING')
        self.add('source-native-login-and-fixture', repositories=3, real_postgres=True)
        self.before = fixture.finalize(fixture.inventory(container, self.credentials['admin']['token'],
                                                         self.credentials['reader']['token']))
        # A durable audit object proves the separate integration database too.
        self.sql(context, 'integration', 'CREATE TABLE b06_audit(id integer PRIMARY KEY, event text); INSERT INTO b06_audit VALUES (1, \'preserve-audit\');')
        pack, manifest = self.workspace / 'fixed.pack', self.workspace / 'fixed.json'
        b08_fixture.build(pack, manifest)
        self.demo = b08.Demo(ROOT / 'infra/platform/b08-policy.json', pack, manifest,
                             self.d08_root, Path(sys.executable), self.workspace / 'b08-report.json')
        self.demo.preflight()
        self.demo.name = container
        self.demo.bootstrap()
        self.demo.create_repo('b08-http-clean', 'clean-first-scan')
        self.demo.create_repo('b08-secret', 'native-new-ref')
        self.demo.registry.write_text(json.dumps({'version': 'tb08-registry-v1',
            'policy_sha256': recovery.sha256(self.demo.policy), 'repositories': list(self.demo.repos.values())}))
        self.demo.registry.chmod(0o600)
        self.demo.install_hooks()
        self.add('source-b08-hooks-before-backup', repository_count=2)
        policy = recovery.load_json(backup.POLICY)
        receipt = {'version': 'tb06-maintenance-v1', 'checkpoint_id': 'checkpoint-review-' + secrets.token_hex(8),
            'issued_at': recovery.utc_now().isoformat(), 'source_project': project,
            'writers': {key: 'not_deployed' if key in {'queue','runner','scanner_callbacks','schedulers','ssh','mirror','import'}
                        else 'closed' for key in policy['required_closed_or_paused_writers']},
            'in_flight_transactions': 0, 'residue': {key: 0 for key in policy['required_zero_residue']},
            'evidence': [{'check': 'isolated three-service project; no workers/runners/callbacks; collector verifies stopped Gitea and zero DB clients', 'result': 'PASS'}]}
        receipt_path = self.workspace / 'maintenance.json'
        recovery.write_private(receipt_path, recovery.canonical(receipt))
        self.checkpoint_time = recovery.utc_now()
        start = time.monotonic()
        self.bundle = self.workspace / 'bundle'
        index = backup.collect(receipt_path, self.bundle, backup.Runner(), platform=platform,
                               config_source=ROOT / 'infra/platform', compose_files=files)
        require(not self.compose(context, ['ps','--status','running','--quiet']).strip(), 'SOURCE_NOT_STOPPED')
        self.add('consistent-backup', checkpoint_id=index['checkpoint_id'], seconds=round(time.monotonic()-start,3),
                 archive_sha256={k: v['sha256'] for k,v in index['archives'].items()})

    def verify_data(self, context, label):
        container = self.cid(context, 'gitea')
        admin, reader = fixture.fresh_tokens(container)
        actual = fixture.finalize(fixture.inventory(container, admin, reader))
        require(actual == self.before, 'INVENTORY_CHANGED:' + label)
        require(b'preserve-audit' in self.sql(context, 'integration', 'SELECT event FROM b06_audit WHERE id=1;'), 'AUDIT_LOST')
        anonymous = LocalApi(container)
        anonymous.request('GET', '/api/v1/repos/' + fixture.ORG + '/public-fixture', expected=(200,))
        anonymous.request('GET', '/api/v1/repos/' + fixture.ORG + '/private-fixture', expected=(404,))
        old = LocalApi(container, self.credentials['admin']['token'])
        old.request('GET', '/api/v1/user', expected=(401,))
        replay = LocalApi(container); replay.cookies = dict(self.old_cookies)
        require(replay.raw('GET', '/user/settings')[0] in (302, 303), 'OLD_COOKIE_REVIVED')
        login = LocalApi(container)
        login.login(fixture.ADMIN, self.credentials['admin']['password'], 'http://127.0.0.1:3001')
        for name in fixture.REPOSITORIES:
            for token, success, kind in [(None, name.startswith('public'), 'anonymous'), (reader, True, 'reader')]:
                target = '/tmp/b06-clone-' + label + '-' + name + '-' + kind
                auth = '' if token is None else fixture.READER + ':' + token + '@'
                result = docker('exec', container, 'env', 'GIT_TERMINAL_PROMPT=0', 'git',
                                '-c', 'credential.helper=', 'clone', '--bare',
                                'http://' + auth + '127.0.0.1:3000/' + fixture.ORG + '/' + name + '.git', target, check=False)
                require((result.returncode == 0) == success, 'CLONE_ACL:' + name + ':' + kind)
                if success:
                    docker('exec', container, 'git', '--git-dir=' + target, 'fsck', '--full')
        empty = '/var/lib/gitea/git/repositories/' + fixture.ORG + '/empty-fixture.git'
        docker('exec', container, 'git', '--git-dir=' + empty, 'rev-parse', '--is-bare-repository')
        self.add('data-login-clone-acl-' + label, inventory_digest=actual['digest'],
                 old_token='401', old_session_and_remember_cookie='redirected-to-login', empty_repository='valid',
                 integration_audit='preserved', clone='public/reader-positive-private-anonymous-negative')

    def restored(self):
        self.restore_started = time.monotonic()
        self.fault_time = recovery.utc_now()
        target = self.workspace / 'restore-target'; target.mkdir(mode=0o700)
        tid = recovery.prepare_target(target)
        recovery.restore(self.bundle, backup.POLICY, target, tid)
        project = 'luojia-b06-' + secrets.token_hex(4)
        self.projects.append(project)
        instance = target / 'instance'
        try:
            restore.apply(target, tid, project, 29444, restore.Runner())
        finally:
            if (instance / 'MATERIALIZED_LOCKED.json').is_file():
                context = restore.compose_context(instance, recovery.load_json(instance / 'MATERIALIZED_LOCKED.json'))
                self.contexts.append(context)
        state = recovery.load_json(instance / 'APPLIED_LOCKED.json')
        context = restore.compose_context(instance, state)
        require(not self.compose(context, ['ps','--status','running','--quiet']).strip(), 'RESTORE_NOT_STOPPED')
        self.compose(context, ['up','-d','--wait','--wait-timeout','180'])
        result = run(['curl','-ksS','--max-time','10','-w','\n%{http_code}', 'https://localhost:29444/'], check=False)
        require(result.returncode == 0 and result.stdout == b'LJ-B06-RESTORE-LOCKED\n503', 'RESTORE_PROXY_OPEN')
        self.add('restored-start-still-locked', ingress_status=503, backend='loopback-only')
        # Trusted operator-only verification: Git reads are enabled on container
        # loopback. Public Caddy remains deny-all, and no worker is deployed.
        self.compose(context, ['stop','gitea'])
        config = instance / '.local/app.ini'
        text = config.read_text().replace('DISABLE_HTTP_GIT = true', 'DISABLE_HTTP_GIT = false')
        text = text.replace('ROOT_URL = https://localhost:29444/', 'ROOT_URL = http://127.0.0.1:3001/')
        config.write_text(text)
        # B08's trusted admission socket is a fresh runtime attachment, never
        # part of the backup. Only this read-only socket directory is added to
        # the operator verification profile; the locked proxy stays in place.
        self.demo.socket_dir.mkdir(mode=0o710)
        os.chown(self.demo.socket_dir, 0, 1000)
        profile = instance / 'verification.override.json'
        profile.write_text(json.dumps({'services': {'gitea': {'volumes': [{
            'type': 'bind', 'source': str(self.demo.socket_dir),
            'target': '/run/luojia-b08', 'read_only': True}]}}}))
        prefix, env = context
        context = (prefix + ['-f', str(profile)], env)
        self.compose(context, ['up','-d','--wait','--wait-timeout','180','gitea'])
        self.verify_data(context, 'restored')
        # Reuse B08's reviewed fixed-input gate on THIS restored PostgreSQL-backed
        # Gitea. No pre-existing platform files or runtime configuration changed.
        self.demo.name = self.cid(context, 'gitea')
        self.demo.verify_hooks()
        # All unregistered restored repositories receive the fail-closed hooks.
        hook, sentinel = b08_hooks.render(ROOT/'infra/platform/b08_hook.sh', ROOT/'infra/platform/b08_sentinel.sh')
        for name in [*fixture.REPOSITORIES, 'empty-fixture']:
            directory = '/var/lib/gitea/git/repositories/' + fixture.ORG + '/' + name + '.git/hooks/pre-receive.d/'
            for filename, raw in ((b08_hooks.HOOK_NAME, hook), (b08_hooks.SENTINEL_NAME, sentinel)):
                docker('exec', '-i', self.demo.name, 'sh', '-ec',
                       'umask 077; cat > "$1"; chmod 555 "$1"', 'b06-fixed-hook', directory + filename, data=raw)
        self.demo.start_controller()
        self.demo.start_gateway()
        self.demo.execute(['git','init','--bare','/tmp/b08-source.git'])
        self.demo.execute(['git','--git-dir=/tmp/b08-source.git','index-pack','--stdin'], data=self.demo.fixture_pack.read_bytes())
        negative = self.demo.push('b08-secret', 'native-new-ref')
        require(negative.returncode != 0 and b'ADMISSION_D08_NOT_PASS' in negative.stderr,
                'RESTORED_SECRET_NOT_REJECTED_BY_D08')
        require(self.demo.refs('b08-secret') == self.demo.repos['b08-secret']['starting_refs'], 'SECRET_REF_CHANGED')
        self.add('restored-b08-secret-rejected', marker='ADMISSION_D08_NOT_PASS', real_scanner=True, refs_unchanged=True)
        path = b08.REPO_ROOT + 'b08-secret.git/hooks/pre-receive.d/'
        self.demo.execute(['rm', path + b08_hooks.HOOK_NAME])
        missing = self.demo.push('b08-secret','native-new-ref')
        require(missing.returncode != 0 and b'POLICY_HOOK_MISSING' in missing.stderr, 'MISSING_HOOK_NOT_CLOSED')
        self.demo.write(path + b08_hooks.HOOK_NAME, self.demo.hook, 0o555)
        self.demo.execute(['/usr/local/bin/gitea','--config','/etc/gitea/app.ini','admin','regenerate','hooks'])
        self.demo.verify_hooks()
        again = self.demo.push('b08-secret','native-new-ref')
        require(again.returncode != 0 and b'ADMISSION_D08_NOT_PASS' in again.stderr, 'RESYNC_NOT_CLOSED')
        positive = self.demo.push('b08-http-clean','clean-first-scan')
        require(positive.returncode == 0, 'RESTORED_CLEAN_REJECTED')
        self.add('SC-09-restored-resync', missing_hook='POLICY_HOOK_MISSING', resync='D08 rejection persists', clean_write='PASS')
        self.demo.api('POST', '/api/v1/repos/b08-admin/b08-http-clean/tags',
                      {'tag_name':'must-stay-closed','target':'main'}, expected=(403,), ingress=True)
        # Stop the gateway before restarting its shared network namespace.
        self.demo.docker(['stop', self.demo.name + '-gateway'])
        self.compose(context, ['restart','postgres','gitea','caddy'])
        self.compose(context, ['up','-d','--wait','--wait-timeout','180'])
        self.demo.wait_ready()
        self.verify_data(context, 'restarted')
        self.demo.verify_hooks()
        # Container restart loses /tmp, so reinstall only the operator client pack.
        self.demo.execute(['git','init','--bare','/tmp/b08-source.git'])
        self.demo.execute(['git','--git-dir=/tmp/b08-source.git','index-pack','--stdin'], data=self.demo.fixture_pack.read_bytes())
        self.demo.docker(['start', self.demo.name + '-gateway'])
        for _ in range(40):
            if self.demo.execute(['curl','-fsS','http://127.0.0.1:3001/api/healthz'],success=False).returncode == 0:
                break
            time.sleep(.25)
        negative = self.demo.push('b08-secret','native-new-ref')
        require(negative.returncode != 0 and b'ADMISSION_D08_NOT_PASS' in negative.stderr, 'RESTART_GATE_BYPASS')
        self.add('SC-09-restart', secret='D08 rejection persists', hooks='verified')
        self.report['timing'] = {'checkpoint_at': self.checkpoint_time.isoformat(), 'simulated_fault_at': self.fault_time.isoformat(),
            'rpo_seconds': round((self.fault_time-self.checkpoint_time).total_seconds(),3),
            'rto_seconds': round(time.monotonic()-self.restore_started,3),
            'targets': {'rpo_seconds':86400,'rto_seconds':7200},
            'scope':'one manually triggered checkpoint and rehearsal; no daily scheduling/SLA claim'}
        require(self.report['timing']['rpo_seconds'] <= 86400 and self.report['timing']['rto_seconds'] <= 7200, 'RECOVERY_TARGET_MISSED')
        self.report['result'] = 'PASS'

    def cleanup(self):
        errors = []
        if self.demo:
            if self.demo.controller and self.demo.controller.poll() is None:
                self.demo.controller.terminate()
                try: self.demo.controller.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self.demo.controller.kill(); self.demo.controller.wait()
            if self.demo.gateway_created:
                result = docker('rm','-f',self.demo.name + '-gateway',check=False)
                if result.returncode: errors.append('gateway')
            shutil.rmtree(self.demo.socket_dir, ignore_errors=True)
            shutil.rmtree(self.demo.workspace, ignore_errors=True)
        for context in reversed(self.contexts):
            try: self.compose(context, ['down','--volumes','--remove-orphans'])
            except Exception: errors.append('project-down')
        for project in self.projects:
            for args in [('ps','-aq'), ('volume','ls','-q'), ('network','ls','-q')]:
                if docker(*args,'--filter','label=com.docker.compose.project=' + project).stdout.strip():
                    errors.append('project-residue')
        current = docker('ps','--format','{{.Names}}').stdout.decode().splitlines()
        if not set(self.initial).issubset(current): errors.append('preexisting-platform-changed')
        if not errors:
            shutil.rmtree(self.workspace)
        self.report['cleanup'] = {'result':'FAIL' if errors else 'PASS', 'errors':errors,
                                   'task_projects': self.projects, 'preexisting_running_preserved': not bool(set(self.initial)-set(current)),
                                   'secret_workspace_deleted':not self.workspace.exists()}
        if errors: self.report['result'] = 'FAIL'

    def main(self):
        try:
            self.source()
            self.restored()
        except Exception as exc:
            self.report['error'] = str(exc) if isinstance(exc,(recovery.Refused,b08.Refused,fixture.Refused)) else type(exc).__name__
            self.report['error_locations'] = [{'file': Path(frame.filename).name, 'line': frame.lineno}
                                               for frame in traceback.extract_tb(exc.__traceback__)]
        finally:
            self.cleanup()
            self.report_path.write_bytes(recovery.canonical(self.report))
        print(json.dumps({'result':self.report['result'], 'checks':len(self.checks), 'error':self.report.get('error'), 'cleanup':self.report['cleanup']['result']}))
        return 0 if self.report['result'] == 'PASS' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',required=True,type=Path)
    parser.add_argument('--d08-root',required=True,type=Path)
    args = parser.parse_args()
    raise SystemExit(Rehearsal(args.report,args.d08_root).main())
