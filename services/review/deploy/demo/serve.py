"""Disposable online walk-through with a fixture-only publisher and isolated Docker volumes."""
from copy import deepcopy
import json
import os
import pwd
import shutil
import time
from pathlib import Path
import secrets
import select
import signal
import socketserver
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread

from cryptography.fernet import Fernet
from flask import send_file
from sqlalchemy import select as sql_select
from sqlalchemy.engine import URL
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.serving import WSGIRequestHandler, make_server

import verify_collaboration as support
from c03.app import db
from review.app import create_app
from review import store, workflow
from review.models import APPROVED, PENDING, PublishRequest, RepositoryAuthor, ReviewRound

HERE = Path(__file__).resolve().parent
ROLE_NAMES = {
    'student-a': '原作者（学生甲）',
    'student-b': '投稿者（学生乙）',
    'fentuanwei': '分团委老师',
    'fendangwei': '分党委老师',
    'zhihuixiaoyuan': '智慧校园部',
    'reader': '普通读者',
}
class QuietHandler(WSGIRequestHandler):
    def log_request(self, code='-', size='-'):
        # Avoid logging the OAuth callback query string.
        pass


PUBLIC = os.environ['REVIEW_DEMO_ORIGIN']
EDGE_CA = Path(os.environ['REVIEW_DEMO_EDGE_CA'])
RUNTIME_BASE = Path(os.environ['REVIEW_DEMO_RUNTIME'])
EDGE_SOCKET = Path(os.environ['REVIEW_DEMO_SOCKET'])
DELIVERY_KEY = Path(os.environ['REVIEW_DEMO_DELIVERY_KEY'])
DEMO_USER = os.environ.get('REVIEW_DEMO_USER', 'luojia-review-demo')

SCHOOL = dict(zip(workflow.SCHOOL_STAGES, ('fentuanwei', 'fendangwei', 'zhihuixiaoyuan')))


def make_stack(folder, project, port, ssh_port, values, socket_dir, gateway_port):
    support.render_app_ini(folder, values, port, ssh_port)
    ini = folder / 'app.ini'
    settings = ini.read_text()
    settings = settings.replace('EMAIL_DOMAIN_ALLOWLIST = whu.edu.cn', 'EMAIL_DOMAIN_ALLOWLIST = example.invalid')
    settings = settings.replace('LFS_START_SERVER = true', 'LFS_START_SERVER = false')
    settings = settings.replace('JWT_SECRET_URI = file:/run/secrets/oauth2_jwt_secret',
                                'JWT_SECRET = ' + values['oauth2_jwt_secret'])
    settings = settings.replace(f'https://localhost:{port}/', PUBLIC + '/')
    settings = settings.replace('DISABLE_REGISTRATION = false', 'DISABLE_REGISTRATION = true')
    settings = settings.replace('SHOW_REGISTRATION_BUTTON = true', 'SHOW_REGISTRATION_BUTTON = false')
    ini.write_text(settings + '\n')
    support.render_caddyfile(folder)
    caddy = folder / 'Caddyfile'
    caddy.write_text(caddy.read_text() + """
http://:8081 {
    @review path /review /review/* /platform/api/v1/review/*
    handle @review {
        reverse_proxy unix//demo-review/review.sock {
            header_up X-Forwarded-Proto https
        }
    }
    reverse_proxy gitea:3000 {
        header_up X-Forwarded-Proto https
    }
}
""")
    model = support.build_profile(folder, project, port, ssh_port)
    for network in ('document_proxy', 'office_proxy'):
        model['networks'].pop(network, None)
        model['services']['caddy']['networks'].pop(network, None)
    sources = {str(support.manage.ROOT / 'postgres-init.sh'), str(ini), str(caddy)}
    for service in model['services'].values():
        service['volumes'] = [m for m in service['volumes'] if m['type'] == 'volume' or m['source'] in sources]
    original_guard = support.guard_profile
    original_guard(model, folder, project, port, ssh_port)
    mounts = {
        'caddy': {'type': 'bind', 'source': str(socket_dir), 'target': '/demo-review', 'read_only': True},
        'gitea': {'type': 'bind', 'source': str(support.manage.ROOT / 'gitea-custom'),
                  'target': '/var/lib/gitea/custom', 'read_only': True},
    }
    gateway = {'host_ip': '127.0.0.1', 'target': 8081, 'published': str(gateway_port),
               'protocol': 'tcp', 'mode': 'ingress'}
    for name, mount in mounts.items():
        model['services'][name]['volumes'].append(mount)
    model['services']['caddy']['ports'].append(gateway)

    def guard(profile, current_folder, current_project, current_port, current_ssh):
        checked = deepcopy(profile)
        for name, entry in mounts.items():
            checked['services'][name]['volumes'].remove(entry)
        checked['services']['caddy']['ports'].remove(gateway)
        original_guard(checked, current_folder, current_project, current_port, current_ssh)

    support.guard_profile = guard
    return support.DisposableStack(folder, project, model, port, ssh_port)


def build_db_relay(project):
    class Handler(socketserver.BaseRequestHandler):
        def handle(self):
            child = subprocess.Popen(
                ['docker', 'exec', '-i', project + '-gitea-1', 'nc', 'postgres', '5432'],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            try:
                while True:
                    ready, _, _ = select.select([self.request, child.stdout], [], [], 1800)
                    if not ready:
                        return
                    if self.request in ready:
                        data = self.request.recv(65536)
                        if not data:
                            return
                        child.stdin.write(data)
                        child.stdin.flush()
                    if child.stdout in ready:
                        data = os.read(child.stdout.fileno(), 65536)
                        if not data:
                            return
                        self.request.sendall(data)
            except OSError:
                return
            finally:
                child.terminate()
                child.communicate(timeout=10)

    relay = socketserver.ThreadingTCPServer(('127.0.0.1', 0), Handler)
    relay.daemon_threads = True
    return relay


def setup_accounts(stack, api, ca, folder, passwords):
    custodian = 'demo-custodian'
    stack.cli(['admin', 'user', 'create', '--username', custodian, '--email',
               'custodian@example.invalid', '--random-password', '--random-password-length', '40',
               '--must-change-password=false', '--admin'])
    def token(username, scope):
        return stack.cli(['admin', 'user', 'generate-access-token', '--username', username,
                          '--token-name', 'walkthrough', '--scopes', scope, '--raw']).strip()
    bootstrap = token(custodian, 'all')
    accounts = {'custodian': {'username': custodian, 'token': bootstrap, 'ca_file': ca}}
    for name, title in ROLE_NAMES.items():
        _, principal, _ = api.request('POST', '/api/v1/admin/users', token=bootstrap, body={
            'username': name, 'full_name': title, 'email': name + '@example.invalid',
            'password': passwords[name], 'must_change_password': False, 'send_notify': False,
        }, expected=(201,))
        accounts[name] = {'username': name, 'id': principal['id'], 'ca_file': ca,
                          'token': token(name, 'write:repository,write:user')}
    support.write_token_files(folder, accounts)
    return accounts


def setup_fixtures(api, folder, accounts, port):
    def repository(account, name):
        _, result, _ = api.request('POST', '/api/v1/user/repos', token=account['token'], body={
            'name': name, 'private': True, 'auto_init': False, 'default_branch': 'main',
            'description': '珞珈开源发布审核演示 · 固定样例',
            'has_issues': False, 'has_wiki': False, 'has_pull_requests': False,
        }, expected=(201,))
        return result

    def seed_version(seed, title, body):
        (seed / 'README.md').write_text(f'# {title}\n\n{body}\n')
        support.require_git_success(support.git_run(['-C', str(seed), 'add', 'README.md']), 'stage fixture text')
        support.require_git_success(support.git_run(['-C', str(seed), 'commit', '-m', title]), 'save fixture commit')
        return support.require_git_success(support.git_run(['-C', str(seed), 'rev-parse', 'HEAD']), 'read fixture SHA')

    a, b, cust = (accounts[key] for key in ('student-a','student-b','custodian'))
    first = repository(a, 'v1-application')
    draft = repository(b, 'v2-draft')
    revised = repository(b, 'v2-revised')
    public = repository(cust, 'campus-example')
    seed = support.init_seed_repo(folder)
    v1 = seed_version(seed, '珞珈开源演示 V1', '公开版本 V1。这个示例用于走查校内发布流程。')
    support.push_seed(seed, port, a['username'], first['name'], a)
    seed_version(seed, '珞珈开源演示 V2 草稿', '草稿待补：请原作者写下“请在 README 补充使用说明”。')
    support.push_seed(seed, port, b['username'], draft['name'], b)
    v2 = seed_version(seed, '珞珈开源演示 V2', '使用说明：登录后打开仓库，即可查看获批的 README。')
    support.push_seed(seed, port, b['username'], revised['name'], b)

    for repo, owner in ((first,a), (draft,b), (revised,b), (public,cust)):
        names = list(SCHOOL.values()) + (['student-a'] if repo['id'] in (draft['id'], revised['id'], public['id']) else [])
        for name in names:
            api.request('PUT', f"/api/v1/repos/{owner['username']}/{repo['name']}/collaborators/{name}",
                        token=owner['token'], body={'permission':'read'}, expected=(204,))
    return first, draft, revised, public, seed, v1, v2


def run_publisher(app, api, accounts, fixtures, port, stop):
    first, _, revised, public, seed, v1, v2 = fixtures
    cust = accounts['custodian']
    target_path = f"/api/v1/repos/{cust['username']}/{public['name']}"
    definitions = {
        first['id']: (first['id'], v1, None),
        public['id']: (revised['id'], v2, v1),
    }
    actors = {phase: accounts[account] for phase, account in SCHOOL.items()}
    actor = {'id': actors[workflow.CAMPUS]['id'], 'login': actors[workflow.CAMPUS]['username']}
    while not stop.wait(2):
        with app.app_context():
            try:
                rows = list(db.session.scalars(sql_select(ReviewRound).where(ReviewRound.phase == workflow.AWAITING)))
                for selected in rows:
                    row = store.get(selected.request_id, lock=True)
                    round_ = db.session.get(ReviewRound, selected.request_id, with_for_update=True, populate_existing=True)
                    if row.status != PENDING or round_.phase != workflow.AWAITING:
                        continue
                    sha = store.snapshot_for(row).commit_sha
                    if definitions.get(row.repo_id) != (round_.source_repo_id, sha, round_.base_sha):
                        continue
                    if round_.target_branch != 'main':
                        continue
                    entries = store.events(row.id)
                    required = {(phase + '_pass', account['id']) for phase, account in actors.items()}
                    if row.repo_id == public['id']:
                        required.add((workflow.AUTHOR + '_pass', accounts['student-a']['id']))
                    if not required <= {(event.stage, event.actor_id) for event in entries}:
                        continue
                    _, target, _ = api.request('GET', target_path, token=cust['token'])
                    state, branch, _ = api.request('GET', target_path + '/branches/main',
                                                   token=cust['token'], expected=(200,404))
                    old = branch['commit']['id'] if state == 200 else None
                    if target['id'] != public['id'] or old not in (round_.base_sha, sha):
                        continue
                    if row.repo_id == public['id'] and target['private']:
                        continue
                    if old != sha:
                        remote = support.http_remote(port, cust, cust['username'], public['name'])
                        support.require_git_success(support.git_run(['-C', str(seed), 'push', remote,
                            sha + ':refs/heads/main'], env=support.git_env(cust)), 'publish fixed fixture commit')
                    _, branch, _ = api.request('GET', target_path + '/branches/main', token=cust['token'])
                    if branch['commit']['id'] != sha:
                        continue
                    if target['private']:
                        api.request('PATCH', target_path, token=cust['token'], body={'private':False}, expected=(200,))
                    _, visible, _ = api.request('GET', target_path + '/branches/main',
                                                token=accounts['reader']['token'])
                    if visible['commit']['id'] != sha:
                        continue
                    if row.repo_id == first['id']:
                        for repo_id in (first['id'], public['id']):
                            if workflow.author(repo_id) is None:
                                db.session.add(RepositoryAuthor(repo_id=repo_id, user_id=row.submitter_id,
                                    login=row.submitter_login, nominated_by_id=row.submitter_id,
                                    nominated_at=store.now(), confirmed_at=store.now()))
                    row.status = APPROVED
                    row.published = True
                    row.published_at = store.now()
                    row.updated_at = max(row.published_at, row.updated_at + 1)
                    round_.phase = 'published'
                    store.record(row.id, 'published', actor, f"{cust['username']}/{public['name']} · {sha}")
                    db.session.commit()
                    print('Fixture published: ' + ('V1' if row.repo_id == first['id'] else 'V2'), flush=True)
            except Exception as error:
                db.session.rollback()
                print('Fixture publication waiting: ' + type(error).__name__, flush=True)


def copy_for_runtime(account, dest, uid, gid):
    token = dest / (account['username'] + '.token')
    token.write_text(account['token'] + '\n')
    token.chmod(0o600)
    os.chown(token, uid, gid)
    account['token_file'] = token
    account['askpass'] = dest / 'askpass'
    account['ca_file'] = dest / 'local-ca.crt'


def main():
    if os.getuid() != 0:
        raise SystemExit('Container provisioning requires the deployment supervisor')
    if not PUBLIC.startswith('https://') or EDGE_SOCKET.exists():
        raise SystemExit('Expected a fresh dedicated edge socket and HTTPS origin')
    identity = pwd.getpwnam(DEMO_USER)
    uid, gid = identity.pw_uid, identity.pw_gid
    if uid == 0:
        raise SystemExit('Refusing privileged public review worker')
    port = support.find_free_port()
    ssh_port = support.find_free_port()
    gateway_port = support.find_free_port()
    if len({port, ssh_port, gateway_port}) != 3:
        raise SystemExit('Expected distinct loopback ports')
    stop = Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    passwords = {name: secrets.token_urlsafe(17) for name in ROLE_NAMES}
    with TemporaryDirectory(prefix=support.FOLDER_PREFIX) as tmp, TemporaryDirectory(prefix='luojia-review-demo-') as runtime:
        folder, dest = Path(tmp), Path(runtime)
        dest.chmod(0o750)
        os.chown(dest, uid, gid)
        sock_dir = dest / 'socket'
        sock_dir.mkdir(mode=0o755)
        sock_dir.chmod(0o755)
        dest.chmod(0o755)
        os.chown(sock_dir, uid, gid)
        project = 'luojia-b03-collab-' + secrets.token_hex(6)
        values = support.create_secret_material(folder)
        stack = make_stack(folder, project, port, ssh_port, values, sock_dir, gateway_port)
        # The two pinned database/Git containers run as UID/GID 1000.
        for entry in [folder / 'app.ini', *(folder / 'secrets').iterdir()]:
            os.chown(entry, 1000, 1000)
        relay = edge = None
        child_pid = None
        try:
            try:
                stack.start()
            except Exception:
                for service in ('postgres', 'gitea', 'caddy'):
                    output = stack.compose(['logs', '--no-color', '--tail', '8', service]).stdout.lower()
                    for label in ('permission denied', 'read-only file system', 'out of memory', 'no space left'):
                        if label in output:
                            print(service + ': ' + label, flush=True)
                raise
            ca = stack.export_ca()
            (dest / 'local-ca.crt').write_bytes(ca.read_bytes())
            (dest / 'local-ca.crt').chmod(0o644)
            api = support.ApiClient(port, ca)
            accounts = setup_accounts(stack, api, ca, folder, passwords)
            bootstrap = accounts['custodian']['token']
            _, oauth, _ = api.request('POST', '/api/v1/user/applications/oauth2', token=bootstrap, body={
                'name':'珞珈开源审核演示', 'confidential_client':True, 'redirect_uris':[PUBLIC + '/review/oauth/callback'],
            }, expected=(201,))
            first, draft, revised, target, seed, v1, v2 = setup_fixtures(api, folder, accounts, port)
            runtime_seed = dest / 'seed'
            shutil.copytree(seed, runtime_seed)
            for path in [runtime_seed, *runtime_seed.rglob('*')]:
                os.chown(path, uid, gid)
            shutil.copyfile(accounts['custodian']['askpass'], dest / 'askpass')
            (dest / 'askpass').chmod(0o755)
            for account in accounts.values():
                copy_for_runtime(account, dest, uid, gid)
            fixtures = (first, draft, revised, target, runtime_seed, v1, v2)
            relay = build_db_relay(project)
            pg = URL.create('postgresql+psycopg', 'integration', values['integration_db_password'],
                            '127.0.0.1', relay.server_address[1], 'integration').render_as_string(hide_password=False)
            roles = {stage:accounts[role]['id'] for stage,role in SCHOOL.items()}
            settings = {'REVIEW_PUBLIC_ORIGIN':PUBLIC, 'REVIEW_GITEA_ORIGIN':PUBLIC,
                'REVIEW_SECRET_KEY':secrets.token_hex(32), 'REVIEW_DATABASE_URL':pg,
                'REVIEW_TOKEN_KEY':Fernet.generate_key(), 'REVIEW_CLIENT_ID':oauth['client_id'],
                'REVIEW_CLIENT_SECRET':oauth['client_secret'], 'REVIEW_CA_FILE':str(EDGE_CA),
                'REVIEW_SESSION_DIR':str(dest / 'sessions'),
                'REVIEW_STAGE_ASSIGNMENTS':json.dumps({str(first['id']):roles, str(target['id']):roles})}
            child_pid = os.fork()
            if child_pid == 0:
                try:
                    relay.server_close()
                    os.setgroups([])
                    os.setgid(gid)
                    os.setuid(uid)
                    os.umask(0o077)
                    app = create_app(settings)
                    @app.get('/review/demo-guide')
                    def guide():
                        return send_file(HERE / 'guide.html')
                    result = app.test_cli_runner().invoke(args=['init-db'])
                    if result.exit_code:
                        raise RuntimeError('Demo schema: ' + type(result.exception).__name__)
                    server = make_server('unix://' + str(sock_dir/'review.sock'), 0, ProxyFix(app, x_proto=1),
                                         threaded=True, request_handler=QuietHandler)
                    (sock_dir/'review.sock').chmod(0o777)
                    Thread(target=server.serve_forever, daemon=True).start()
                    Thread(target=run_publisher, args=(app, api, accounts, fixtures, port, stop), daemon=True).start()
                    stop.wait()
                    server.shutdown()
                    server.server_close()
                except Exception:
                    import traceback
                    traceback.print_exc()
                    os._exit(1)
                os._exit(0)
            Thread(target=relay.serve_forever, daemon=True).start()
            for _ in range(60):
                if (sock_dir/'review.sock').exists():
                    break
                if os.waitpid(child_pid, os.WNOHANG)[0]:
                    child_pid = None
                    raise RuntimeError('Public demo worker exited during startup')
                time.sleep(0.5)
            else:
                raise RuntimeError('Public demo worker startup timed out')
            edge = subprocess.Popen(['socat', f'UNIX-LISTEN:{EDGE_SOCKET},fork,mode=0666',
                                     f'TCP4:127.0.0.1:{gateway_port}'])
            credentials = '\n'.join(f'{name} {passwords[name]}' for name in ROLE_NAMES) + '\n'
            subprocess.run(['openssl', 'pkeyutl', '-encrypt', '-pubin', '-inkey', str(DELIVERY_KEY),
                '-pkeyopt', 'rsa_padding_mode:oaep', '-pkeyopt', 'rsa_oaep_md:sha256',
                '-out', str(RUNTIME_BASE / 'accounts.enc')], input=credentials.encode(), check=True)
            print('Online fixture ready: ' + PUBLIC + '/review/demo-guide; project=' + project, flush=True)
            while not stop.wait(1):
                if edge.poll() is not None or os.waitpid(child_pid, os.WNOHANG)[0]:
                    raise RuntimeError('Demo process stopped')
        finally:
            if edge:
                edge.terminate()
                edge.wait(timeout=10)
            if child_pid:
                try:
                    os.kill(child_pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    os.waitpid(child_pid, 0)
                except ChildProcessError:
                    pass
            if EDGE_SOCKET.is_socket():
                EDGE_SOCKET.unlink()
            if relay:
                relay.shutdown()
                relay.server_close()
            stack.cleanup()


if __name__ == '__main__':
    main()
