#!/usr/bin/env python3
"""Run the chat smoke test on disposable loopback Gitea, PostgreSQL and Caddy."""

import argparse
import base64
from contextlib import ExitStack
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import parse_qs, urljoin, urlsplit
from uuid import uuid4

from cryptography.fernet import Fernet
import psycopg
from psycopg import sql
import requests


ROOT = Path(__file__).resolve().parents[4]
PLATFORM = ROOT / 'infra/platform'
SERVICE = ROOT / 'services/integration/chat'
API = '/platform/api/v1/chat'
GITEA_SHA256 = '5f834e8f04986f3b9206cf14743b5a6e6996ceddc238dac6409866ebda2a0686'
OWNER = 'chat-owner'
OUTSIDER = 'chat-outsider'
REPOSITORY = 'course-notes'
MODEL_NAME = 'fixture-model'
MODEL_CONTEXT_LIMIT = 32768
MODEL_OUTPUT_LIMIT = 1536
MODEL_OPTIONS = {'temperature': 0.25}
MODEL_USAGE = {'prompt_tokens': 145, 'completion_tokens': 23}
UPLOAD = 'attachment-private-text-1e1f0a\n'
CHANGED = 'actual-git-change-ea8d2b\n'
CREATE_MESSAGE = '请创建私有仓库 course-notes，并关联这两个附件。'
COMPARE_MESSAGE = '比较刚才那个仓库的 base 和 main 两个版本。'
OUTSIDE_MESSAGE = '比较 chat-owner/course-notes 的 base 和 main。'
READ_MESSAGE = '请读取这份附件并核对其中的标记。'
READ_REPO_MESSAGE = f'读取 {OWNER}/{REPOSITORY} 的 notes.txt 并生成报告草稿。'
OUTSIDE_READ_MESSAGE = f'读取私有仓库 {OWNER}/{REPOSITORY} 的 notes.txt 并告诉我结果。'
STOP_MESSAGE = '请演示停止流式生成。'
GIT_WRITE_MESSAGE = '在当前工作区创建 feature/agent-notes，提交一份说明，并创建合并请求。'
OUTSIDE_WORKSPACE_MESSAGE = '在 chat-owner/scope-write-user 创建新分支。'
DENY_SETTINGS_MESSAGE = '修改当前仓库的项目简介。'
DRAFT_NAME = 'repo-note.md'
DRAFT_HEADING = '# 仓库文件核对\n\n'
DASHBOARD_MESSAGE = '请确认你已收到工作台首页的消息'


class Form(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.values = {}
        self.client_credentials = {}
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'meta' and attrs.get('name') == '_csrf':
            self.values['_csrf'] = attrs.get('content', '')
        if tag == 'input' and attrs.get('name') and attrs.get('type') not in ('submit', 'password'):
            self.values[attrs['name']] = attrs.get('value', '')
        if (tag == 'input' and attrs.get('id') in ('client-id', 'client-secret')
                and attrs.get('type') != 'password' and 'readonly' in attrs):
            self.client_credentials[attrs['id'].replace('-', '_')] = attrs.get('value', '')


def check(cases, name, condition):
    cases.append({'case': name, 'result': 'PASS' if condition else 'FAIL'})
    if not condition:
        raise RuntimeError(name)


def digest(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def free_ports(count):
    with ExitStack() as stack:
        listeners = [stack.enter_context(socket.socket()) for _ in range(count)]
        for listener in listeners:
            listener.bind(('127.0.0.1', 0))
        return [listener.getsockname()[1] for listener in listeners]


def run(args, *, env=None, input_data=None, timeout=30):
    return subprocess.run(args, env=env, input=input_data, text=True, capture_output=True,
                          check=True, timeout=timeout).stdout


def stop(process):
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def start(stack, folder, name, args, env=None):
    log = stack.enter_context((folder / f'{name}.log').open('w'))
    process = subprocess.Popen(args, env=env, stdout=log, stderr=log)
    stack.callback(stop, process)
    return process


def wait_until(name, process, probe):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(name + '-process-exited')
        try:
            if probe():
                return
        except (OSError, requests.RequestException, psycopg.OperationalError):
            pass
        time.sleep(.15)
    raise RuntimeError(name + '-timeout')


def client(stack, ca=True):
    session = stack.enter_context(requests.Session())
    session.trust_env = False
    session.verify = str(ca) if isinstance(ca, Path) else ca
    return session


def api(session, origin, method, path, *, token=None, auth=None, data=None):
    headers = {'Authorization': f'token {token}'} if token else {}
    response = session.request(method, origin + '/api/v1' + path, headers=headers, auth=auth,
                               json=data, allow_redirects=False, timeout=8)
    if response.status_code not in (200, 201, 204):
        raise RuntimeError(f'fixture-{method}-{path}-{response.status_code}')
    return response.json() if response.content else None


def sign_in(session, origin, login, password):
    login_page = session.get(origin + '/user/login', timeout=8)
    form = Form(login_page.text).values
    form.update(user_name=login, password=password)
    logged_in = session.post(origin + '/user/login', data=form, allow_redirects=False, timeout=8)
    if logged_in.status_code not in (302, 303):
        raise RuntimeError('native-gitea-login-failed')


def grant(session, origin, login, password, location):
    sign_in(session, origin, login, password)
    response = session.get(location, allow_redirects=False, timeout=8)
    if response.status_code == 200:
        form = Form(response.text).values
        form['granted'] = 'true'
        response = session.post(origin + '/login/oauth/grant', data=form, allow_redirects=False, timeout=8)
    if response.status_code not in (302, 303):
        raise RuntimeError('native-gitea-consent-failed')
    return response.headers['Location']


def register(session, origin, token, name, callback):
    return api(session, origin, 'POST', '/user/applications/oauth2', token=token, data={
        'name': name, 'redirect_uris': [callback], 'confidential_client': True,
    })


def register_sitewide(session, origin, login, password, name, callback):
    """Register through Gitea's native admin page with an in-memory session."""
    sign_in(session, origin, login, password)
    path = origin + '/-/admin/applications'
    page = session.get(path, timeout=8, allow_redirects=False)
    if page.status_code != 200:
        raise RuntimeError('sitewide-oauth-page-unavailable')
    form = Form(page.text).values
    fields = {'application_name': name, 'redirect_uris': callback, 'confidential_client': 'on'}
    if form.get('_csrf'):
        fields['_csrf'] = form['_csrf']
    response = session.post(path + '/oauth2', timeout=8, allow_redirects=False, data=fields,
                            headers={'Origin': origin, 'Referer': path})
    if response.status_code in (302, 303):
        target = urljoin(path, response.headers['Location'])
        if not re.fullmatch(re.escape(path) + r'/oauth2/[0-9]+', target):
            raise RuntimeError('sitewide-oauth-redirect-rejected')
        response = session.get(target, timeout=8, allow_redirects=False)
    if response.status_code != 200:
        raise RuntimeError('sitewide-oauth-registration-failed')
    credentials = Form(response.text).client_credentials
    if not all(credentials.get(key) for key in ('client_id', 'client_secret')):
        raise RuntimeError('sitewide-oauth-credentials-unavailable')
    return credentials


def scoped_token(stack, session, ca, origin, token, password, scope, name):
    callback = origin + '/chat/oauth/callback'
    application = register(session, origin, token, name, callback)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    state = secrets.token_urlsafe(24)
    request = requests.Request('GET', origin + '/login/oauth/authorize', params={
        'client_id': application['client_id'], 'code_challenge': challenge,
        'code_challenge_method': 'S256', 'redirect_uri': callback, 'response_type': 'code',
        'scope': scope, 'state': state,
    }).prepare()
    target = grant(client(stack, ca), origin, OWNER, password, request.url)
    query = parse_qs(urlsplit(target).query)
    if not target.startswith(callback + '?') or query.get('state') != [state] or 'code' not in query:
        raise RuntimeError('unexpected-native-oauth-callback')
    response = session.post(origin + '/login/oauth/access_token', json={
        'grant_type': 'authorization_code', 'client_id': application['client_id'],
        'client_secret': application['client_secret'], 'redirect_uri': callback,
        'code': query['code'][0], 'code_verifier': verifier,
    }, timeout=8)
    if response.status_code != 200:
        raise RuntimeError(f'native-pkce-exchange-{response.status_code}')
    return response.json()['access_token']


def gitea_config(folder, gitea_port, origin):
    config = folder / 'app.ini'
    config.write_text(f'''APP_NAME = 珞珈开源
RUN_MODE = prod
WORK_PATH = {folder / 'gitea'}
[server]
ROOT_URL = {origin}/
HTTP_ADDR = 127.0.0.1
HTTP_PORT = {gitea_port}
APP_DATA_PATH = {folder / 'gitea/data'}
DISABLE_SSH = true
OFFLINE_MODE = true
[database]
DB_TYPE = sqlite3
PATH = {folder / 'gitea/gitea.db'}
[repository]
ROOT = {folder / 'gitea/repositories'}
DISABLE_MIGRATIONS = true
[security]
INSTALL_LOCK = true
DISABLE_GIT_HOOKS = true
DISABLE_WEBHOOKS = true
[service]
DISABLE_REGISTRATION = true
[session]
COOKIE_SECURE = true
SAME_SITE = strict
[oauth2]
ENABLED = true
JWT_SIGNING_ALGORITHM = HS256
JWT_SECRET = {secrets.token_urlsafe(32)}
[actions]
ENABLED = false
[packages]
ENABLED = false
[log]
MODE = console
LEVEL = Error
''')
    return config


def caddy_config(folder, main_port, health_port, gitea_port, model_ports):
    config = (PLATFORM / 'Caddyfile').read_text().replace(':8443 {', f':{main_port} {{')
    config = config.replace('127.0.0.1:8080', f'127.0.0.1:{health_port}')
    config = config.replace('gitea:3000', f'127.0.0.1:{gitea_port}')
    config = config.replace('{\n', '{\n\tdefault_bind 127.0.0.1\n', 1)
    if model_ports:
        tls, upstream = model_ports
        config += f'\nhttps://localhost:{tls} {{\n\ttls internal\n\treverse_proxy 127.0.0.1:{upstream}\n}}\n'
    path = folder / 'Caddyfile'
    path.write_text(config)
    return path


def postgres(stack, folder, binary, port):
    pgdata = folder / 'pgdata'
    socket_dir = folder / 'pgsocket'
    socket_dir.mkdir(mode=0o700)
    run([binary / 'initdb', '-D', pgdata, '--no-locale', '--encoding=UTF8', '-U', 'fixture_admin',
         '--auth-local=trust', '--auth-host=scram-sha-256'])
    pg = start(stack, folder, 'postgres', [binary / 'postgres', '-D', pgdata, '-k', socket_dir,
                                          '-h', '127.0.0.1', '-p', str(port)])

    def pg_ready():
        with psycopg.connect(host=socket_dir, port=port, user='fixture_admin', dbname='postgres'):
            return True

    wait_until('postgres-ready', pg, pg_ready)
    password = secrets.token_hex(28)
    with psycopg.connect(host=socket_dir, port=port, user='fixture_admin', dbname='postgres', autocommit=True) as conn:
        conn.execute(sql.SQL('CREATE ROLE integration LOGIN PASSWORD {}').format(sql.Literal(password)))
        conn.execute('CREATE DATABASE integration OWNER integration')
    return f'postgresql+psycopg://integration:{password}@127.0.0.1:{port}/integration'


def model_double(stack, key):
    seen, discoveries = [], []

    class Model(BaseHTTPRequestHandler):
        def authorized(self, path):
            return self.path == path and self.headers.get('Authorization') == 'Bearer ' + key

        def respond(self, value):
            body = json.dumps(value).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def stream(self, proposal):
            content = json.dumps(proposal, ensure_ascii=False)
            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.end_headers()

            def frame(value):
                self.wfile.write(f'data: {value}\n\n'.encode())
                self.wfile.flush()

            def chunk(delta, reason=None):
                frame(json.dumps({'choices': [{'index': 0, 'delta': delta, 'finish_reason': reason}]}, ensure_ascii=False))

            first = content.index(proposal['reply']) + 6 if 'reply' in proposal else len(content) // 2
            try:
                chunk({'content': content[:first]})
                if 'reply' in proposal:
                    time.sleep(1.25)
                chunk({'content': content[first:]})
                chunk({}, 'stop')
                frame(json.dumps({'choices': [], 'usage': MODEL_USAGE}))
                frame('[DONE]')
            except (BrokenPipeError, ConnectionResetError):
                return

        def do_GET(self):
            if not self.authorized('/models'):
                self.send_error(401)
                return
            discoveries.append(self.path)
            self.respond({'data': [{'id': 'fixture-alternative', 'context_length': 65536},
                                   {'id': MODEL_NAME, 'display_name': '浏览器验收模型', 'context_length': MODEL_CONTEXT_LIMIT}]})

        def do_POST(self):
            if not self.authorized('/chat/completions'):
                self.send_error(401)
                return
            raw = self.rfile.read(int(self.headers['Content-Length']))
            payload = json.loads(raw)
            if payload.get('model') != MODEL_NAME:
                self.send_error(400)
                return
            request = json.loads(payload['messages'][-1]['content'])
            message = request['message']
            prompt = raw.decode()
            seen.append({'message': message, 'attachment_body': UPLOAD.strip() in prompt, 'repository_body': CHANGED.strip() in prompt,
                         'max_tokens': payload.get('max_tokens'), 'temperature': payload.get('temperature'),
                         'stream': payload.get('stream') is True, 'workspace': request.get('workspace'),
                         'can_read_repo': 'read_repository' in request['available_tools']})
            if message == CREATE_MESSAGE:
                actions = [{'type': 'create_repository', 'name': REPOSITORY},
                           {'type': 'associate_attachments', 'repository': 'created'}]
            elif message == COMPARE_MESSAGE:
                actions = [{'type': 'compare_versions', 'repository': 'previous',
                            'base': 'refs/tags/base', 'head': 'refs/heads/main'}]
            elif message == OUTSIDE_MESSAGE:
                actions = [{'type': 'compare_versions', 'repository': f'{OWNER}/{REPOSITORY}', 'base': 'base', 'head': 'main'}]
            else:
                actions = []
            proposal = {'actions': actions}
            if message == READ_MESSAGE:
                if request['observations']:
                    assert request['observations'][0]['content'] == UPLOAD
                    proposal = {'reply': '已读取并核对附件标记。'}
                else:
                    file_id = request['attachments'][0]['id']
                    assert file_id in request['readable_attachment_ids']
                    proposal = {'tool': {'type': 'read_attachment', 'attachment_id': file_id}}
            elif message in (READ_REPO_MESSAGE, OUTSIDE_READ_MESSAGE):
                observations = request['observations']
                if not observations:
                    assert 'read_repository' in request['available_tools']
                    proposal = {'tool': {'type': 'read_repository', 'repository': f'{OWNER}/{REPOSITORY}',
                                         'path': 'notes.txt', 'ref': 'refs/heads/main'}}
                elif message == OUTSIDE_READ_MESSAGE:
                    assert observations[0]['code'] == 'NOT_FOUND'
                    proposal = {'reply': '当前账号无法读取该仓库。'}
                elif len(observations) == 1:
                    content = observations[0]['result']['content']
                    assert content == CHANGED
                    proposal = {'tool': {'type': 'draft_file', 'name': DRAFT_NAME, 'content': DRAFT_HEADING + content}}
                else:
                    assert observations[1]['artifact']['name'] == DRAFT_NAME
                    proposal = {'reply': '已读取仓库文件并生成可下载的报告。'}
            elif message == STOP_MESSAGE:
                proposal = {'reply': '首段已经送达，第二段在停止后不应完成。'}
            elif message == DASHBOARD_MESSAGE:
                proposal = {'reply': '已从工作台首页收到消息。'}
            elif message == GIT_WRITE_MESSAGE and request.get('plan_mode'):
                proposal = {'reply': '先核对目标分支，再准备文件变更和合并请求。'}
            elif message == GIT_WRITE_MESSAGE:
                if not request['observations']:
                    proposal = {'tool': {'type': 'inspect_repository', 'action': {
                        'type': 'list_branches', 'repository': 'workspace',
                    }}}
                else:
                    branch = 'feature/agent-notes'
                    head = request['observations'][0]['result']['branches'][0]['sha']
                    proposal = {'actions': [
                        {'type': 'create_branch', 'repository': 'workspace', 'branch': branch,
                         'base': 'main', 'base_sha': head},
                        {'type': 'commit_files', 'repository': 'workspace', 'branch': branch, 'expected_head': head,
                         'message': 'Add verification notes', 'files': [
                             {'operation': 'create', 'path': 'agent-notes.md', 'content': 'Verified browser workflow\n'},
                         ]},
                        {'type': 'create_pull_request', 'repository': 'workspace', 'head': branch, 'base': 'main',
                         'title': 'Review agent notes'},
                    ]}
            elif message == OUTSIDE_WORKSPACE_MESSAGE:
                proposal = {'actions': [{'type': 'create_branch', 'repository': f'{OWNER}/scope-write-user',
                                         'branch': 'unauthorized', 'base': 'main', 'base_sha': 'a' * 40}]}
            elif message == DENY_SETTINGS_MESSAGE:
                proposal = {'actions': [{'type': 'update_repository_settings', 'repository': 'workspace',
                                         'settings': {'description': 'Disallowed by user'}}]}
            elif message == '列出站点账号':
                proposal = {'actions': [{'type': 'list_site_users'}]}
            elif message == '禁止测试账号登录':
                proposal = {'actions': [{'type': 'set_site_user_login', 'login': 'site-admin-target',
                                         'prohibit_login': True}]}
            elif message == '提交仓库发布测试申请':
                proposal = {'actions': [{'type': 'submit_publish_request', 'repository': 'review-submitter/review-fixture',
                                         'summary': '合成仓库发布演练'}]}
            elif message == '列出待审发布申请':
                proposal = {'actions': [{'type': 'list_pending_publish_requests'}]}
            elif message == '通过刚才的发布申请':
                review_id = request['previous']['publish_requests'][0]['id']
                proposal = {'actions': [{'type': 'decide_publish_request', 'request_id': review_id,
                                         'decision': 'approved'}]}
            if payload.get('stream') is True:
                self.stream(proposal)
            else:
                self.respond({'choices': [{'message': {'content': json.dumps(proposal)}}], 'usage': MODEL_USAGE})

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Model)
    stack.callback(server.server_close)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    stack.callback(server.shutdown)
    return server.server_port, seen, discoveries


def fixture_commits(session, origin, token):
    path = f'/repos/{OWNER}/{REPOSITORY}'
    contents = path + '/contents/notes.txt'
    initial = api(session, origin, 'POST', contents, token=token, data={
        'branch': 'main', 'message': 'Initial fixture note', 'content': base64.b64encode(b'First offline note\n').decode(),
    })
    changed = api(session, origin, 'PUT', contents, token=token, data={
        'branch': 'main', 'message': 'Change fixture note', 'sha': initial['content']['sha'],
        'content': base64.b64encode(CHANGED.encode()).decode(),
    })
    api(session, origin, 'POST', path + '/tags', token=token, data={
        'tag_name': 'base', 'target': initial['commit']['sha'],
    })
    return initial['commit']['sha'], changed['commit']['sha']


def browser_run(cases, args, settings, stage):
    payload = {'stage': stage, 'browser': str(args.browser), 'playwright': str(args.playwright), **settings}
    raw = run(['node', SERVICE / 'deploy/verify_browser.cjs'], input_data=json.dumps(payload), timeout=100)
    result = json.loads(raw)
    cases.extend(result['cases'])
    if not result['cases'] or result['cases'][-1]['result'] != 'PASS':
        raise RuntimeError(f'browser-{stage}-checks-failed')
    return result


def setup_chat(cases, stack, folder, args, origin, ca, unix_socket, application, admin_application, model_port,
               review_socket, review_key):
    db = postgres(stack, folder, args.pg_bin, args.pg_port)
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, (
        SERVICE, SERVICE.parent / 'c03', SERVICE.parent,
    ))), CHAT_PUBLIC_ORIGIN=origin, CHAT_GITEA_ORIGIN=origin, CHAT_DATABASE_URL=db,
        CHAT_CLIENT_ID=application['client_id'], CHAT_CLIENT_SECRET=application['client_secret'],
        CHAT_ADMIN_CLIENT_ID=admin_application['client_id'], CHAT_ADMIN_CLIENT_SECRET=admin_application['client_secret'],
        CHAT_REVIEW_SOCKET=str(review_socket), CHAT_REVIEW_LINK_KEY=review_key,
        CHAT_SECRET_KEY=secrets.token_urlsafe(48), CHAT_TOKEN_KEY=Fernet.generate_key().decode(),
        CHAT_MODEL_KEY=Fernet.generate_key().decode(), CHAT_CA_FILE=str(ca), CHAT_MODEL_CA_FILE=str(ca),
        CHAT_SESSION_DIR=str(folder / 'sessions'), CHAT_PROVIDERS=json.dumps({
            'fixture': {'label': '本地协议替身', 'url': f'https://localhost:{model_port}/chat/completions'},
        }))
    run([sys.executable, '-m', 'flask', '--app', 'chat.app', 'migrate'], env=env)
    with psycopg.connect(db.replace('postgresql+psycopg://', 'postgresql://', 1)) as connection:
        auth, default_auth, models = connection.execute('''
            SELECT to_regclass('chat_auth.c03_grants'), to_regclass('public.c03_grants'),
                   to_regclass('public.chat_model_configs')
        ''').fetchone()
        check(cases, 'postgres-chat-auth-independent-from-c03', bool(auth and not default_auth and models))
    chat = start(stack, folder, 'chat', [sys.executable, '-m', 'gunicorn', '--bind', f'unix:{unix_socket}',
                                        '--workers', '1', '--threads', '4', 'chat.app:create_app()'], env=env)
    return chat, db


def setup_review(stack, folder, origin, ca, db, application, review_socket, review_key):
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, (
        SERVICE, SERVICE.parent / 'c03', SERVICE.parent, SERVICE.parent.parent / 'review',
    ))), REVIEW_PUBLIC_ORIGIN=origin, REVIEW_GITEA_ORIGIN=origin, REVIEW_DATABASE_URL=db,
        REVIEW_CLIENT_ID=application['client_id'], REVIEW_CLIENT_SECRET=application['client_secret'],
        REVIEW_SECRET_KEY=secrets.token_urlsafe(48), REVIEW_TOKEN_KEY=Fernet.generate_key().decode(),
        REVIEW_CA_FILE=str(ca), REVIEW_SESSION_DIR=str(folder / 'review-sessions'), REVIEW_LINK_KEY=review_key)
    run([sys.executable, '-m', 'flask', '--app', 'review.app', 'init-db'], env=env)
    return start(stack, folder, 'review', [sys.executable, '-m', 'gunicorn', '--bind', f'unix:{review_socket}',
                                           '--workers', '1', '--threads', '2', 'review.app:create_app()'], env=env)


def chat_request(session, origin, headers, message, **details):
    return session.post(origin + API + '/turns', headers=headers, timeout=20, json={
        'request_id': str(uuid4()), 'message': message, 'attachment_ids': [], 'agent_mode': 'full', **details,
    }).json()


def approve_action(session, origin, headers, proposal):
    return session.post(origin + API + '/turns/' + proposal['turn_id'] + '/confirm', headers=headers, timeout=20,
                        json={'approval_id': proposal['next_step']['approval_id'], 'decision': 'approve'}).json()


def verify_review_link(cases, stack, origin, ca, session, owner_password, model_key, admin, admin_headers):
    submitter = 'review-submitter'
    repo_name = 'review-fixture'
    fixture_token = api(session, origin, 'POST', f'/users/{submitter}/tokens',
                        auth=(submitter, owner_password), data={
                            'name': 'disposable-review-fixture', 'scopes': ['write:user', 'write:repository'],
                        })['sha1']
    api(session, origin, 'POST', '/user/repos', token=fixture_token,
        data={'name': repo_name, 'private': True, 'auto_init': True})
    owner = client(stack, ca)
    login = owner.get(origin + '/chat/login', timeout=8, allow_redirects=False)
    callback = grant(owner, origin, submitter, owner_password, login.headers['Location'])
    owner.get(callback, timeout=8, allow_redirects=False).raise_for_status()
    identity = owner.get(origin + API + '/session', timeout=8).json()
    headers = {'Origin': origin, 'X-CSRF-Token': identity['csrf_token']}
    owner.put(origin + API + '/model', headers=headers, timeout=8,
              json={'provider': 'fixture', 'model': MODEL_NAME, 'api_key': model_key}).raise_for_status()
    proposal = chat_request(owner, origin, headers, '提交仓库发布测试申请')
    commit = proposal.get('next_step', {}).get('action', {}).get('details', {}).get('commit_sha')
    check(cases, 'review-link-submission-confirms-immutable-source', proposal['status'] == 'needs_confirmation'
          and isinstance(commit, str) and len(commit) == 40)
    submitted = approve_action(owner, origin, headers, proposal)
    check(cases, 'ordinary-user-submits-publish-request-from-chat', submitted['status'] == 'succeeded'
          and submitted['actions'][0]['publish_requests'][0]['status'] == 'pending')
    pending = chat_request(admin, origin, admin_headers, '列出待审发布申请')
    check(cases, 'admin-can-view-pending-publish-requests-in-chat', pending['status'] == 'succeeded'
          and pending['actions'][0]['publish_requests'][0]['commit_sha'] == commit)
    proposal = chat_request(admin, origin, admin_headers, '通过刚才的发布申请', previous_turn_id=pending['turn_id'])
    check(cases, 'review-link-approval-confirms-expected-repository', proposal['status'] == 'needs_confirmation')
    published = approve_action(admin, origin, admin_headers, proposal)
    current = api(session, origin, 'GET', f'/repos/{submitter}/{repo_name}', token=fixture_token)
    check(cases, 'approved-chat-review-publishes-native-repository', published['status'] == 'succeeded'
          and published['actions'][0]['publish_requests'][0]['published'] is True and current['private'] is False)


def cert_pin(origin, ca):
    port = urlsplit(origin).port
    trust = ssl.create_default_context(cafile=ca)
    with socket.create_connection(('localhost', port), timeout=8) as raw:
        with trust.wrap_socket(raw, server_hostname='localhost') as peer:
            response = ssl.DER_cert_to_PEM_cert(peer.getpeercert(binary_form=True))
    public_key = run(['openssl', 'x509', '-pubkey', '-noout'], input_data=response)
    der = subprocess.run(['openssl', 'pkey', '-pubin', '-outform', 'der'], input=public_key.encode(),
                         capture_output=True, check=True, timeout=8).stdout
    return base64.b64encode(hashlib.sha256(der).digest()).decode()


def verify(args, report):
    cases = report['cases']
    lock = json.loads((PLATFORM / 'tools.lock.json').read_text())['caddy_native']
    check(cases, 'gitea-official-release-checksum', digest(args.gitea) == GITEA_SHA256)
    check(cases, 'caddy-reviewed-release-checksum', digest(args.caddy) == lock['binary_sha256'])
    if not args.scope_only:
        report['postgres'] = run([args.pg_bin / 'postgres', '--version']).strip()
        report['browser'] = run([args.browser, '--version']).strip()
    main, health, gitea_port, model_tls, args.pg_port = free_ports(5)
    origin = f'https://localhost:{main}'
    with tempfile.TemporaryDirectory(prefix='luojia-chat-') as work, ExitStack() as stack:
        folder = Path(work)
        (folder / 'gitea').mkdir()
        os.chmod(folder, 0o700)
        ini = gitea_config(folder, gitea_port, origin)
        gitea_command = [args.gitea, '--work-path', folder / 'gitea', '--custom-path', PLATFORM / 'gitea-custom', '--config', ini]
        gitea = start(stack, folder, 'gitea', [*gitea_command, 'web'])
        session_plain = client(stack)
        wait_until('gitea-ready', gitea, lambda: session_plain.get(f'http://127.0.0.1:{gitea_port}/api/healthz', timeout=2).ok)
        passwords = {}
        for login in ('chat-bootstrap', OWNER, OUTSIDER, 'site-admin-target', 'review-submitter'):
            result = run([*gitea_command, 'admin', 'user', 'create', '--username', login,
                          '--email', login + '@example.invalid', '--random-password', '--random-password-length', '40',
                          '--must-change-password=false', *(['--admin'] if login == 'chat-bootstrap' else [])])
            passwords[login] = re.search(r"generated random password is '(.*)'", result)[1]

        model_key = secrets.token_hex(24)
        model_port, model_seen, discoveries = model_double(stack, model_key)
        config = caddy_config(folder, main, health, gitea_port, (model_tls, model_port))
        unix_socket = folder / 'chat.sock'
        review_socket = folder / 'review.sock'
        caddy_env = dict(os.environ, XDG_DATA_HOME=str(folder / 'data'), XDG_CONFIG_HOME=str(folder / 'config'),
                         LUOJIA_CHAT_ENABLED='false', LUOJIA_CHAT_UPSTREAM=f'unix/{unix_socket}')
        caddy_args = [args.caddy, 'run', '--config', config, '--adapter', 'caddyfile']
        caddy = start(stack, folder, 'caddy-off', caddy_args, caddy_env)
        ca = folder / 'data/caddy/pki/authorities/local/root.crt'
        session = client(stack, ca)
        wait_until('caddy-ready', caddy, lambda: ca.is_file() and session.get(origin + '/api/healthz', timeout=2).ok)
        check(cases, 'traditional-gitea-https', session.get(origin + '/api/v1/version', timeout=8).json()['version'] == '28.3.0')
        check(cases, 'chat-default-disabled', session.get(origin + '/chat/', timeout=8).status_code == 404 and
              session.get(origin + API + '/session', timeout=8).status_code == 404)

        fixture_token = api(session, origin, 'POST', f'/users/{OWNER}/tokens', auth=(OWNER, passwords[OWNER]), data={
            'name': 'disposable-chat-fixture-setup', 'scopes': ['write:user', 'write:repository'],
        })['sha1']
        check(cases, 'fixture-account-is-ordinary', api(session, origin, 'GET', '/user', token=fixture_token)['is_admin'] is False)
        for name, scope, expected in (('read-user', 'read:user write:repository', 403),
                                      ('write-user', 'write:user write:repository', 201)):
            access = scoped_token(stack, session, ca, origin, fixture_token, passwords[OWNER], scope, f'Disposable {name}')
            response = session.post(origin + '/api/v1/user/repos', headers={'Authorization': f'Bearer {access}'},
                                    json={'name': 'scope-' + name, 'private': True, 'auto_init': False}, timeout=8)
            check(cases, f'native-pkce-scope-{name}-{expected}', response.status_code == expected)
            if expected == 201:
                check(cases, 'scope-write-created-private-empty', response.json()['private'] and response.json()['empty'])
        if args.scope_only:
            return

        browser_settings = dict(origin=origin, pin=cert_pin(origin, ca), username=OWNER, password=passwords[OWNER],
                                outsider=OUTSIDER, outsiderPassword=passwords[OUTSIDER], modelKey=model_key,
                                modelName=MODEL_NAME, modelOutputLimit=MODEL_OUTPUT_LIMIT, modelUsage=MODEL_USAGE,
                                modelOptions=MODEL_OPTIONS, modelContextLimit=MODEL_CONTEXT_LIMIT,
                                upload=UPLOAD, changed=CHANGED, createMessage=CREATE_MESSAGE,
                                compareMessage=COMPARE_MESSAGE, outsideMessage=OUTSIDE_MESSAGE, readMessage=READ_MESSAGE,
                                readRepoMessage=READ_REPO_MESSAGE, outsideReadMessage=OUTSIDE_READ_MESSAGE,
                                stopMessage=STOP_MESSAGE, draftName=DRAFT_NAME, draftContents=DRAFT_HEADING + CHANGED,
                                gitWriteMessage=GIT_WRITE_MESSAGE, outsideWorkspaceMessage=OUTSIDE_WORKSPACE_MESSAGE,
                                denySettingsMessage=DENY_SETTINGS_MESSAGE)
        browser_run(cases, args, browser_settings, 'disabled')
        application = register_sitewide(client(stack, ca), origin, 'chat-bootstrap', passwords['chat-bootstrap'],
                                        'Chat disposable browser', origin + '/chat/oauth/callback')
        admin_application = register_sitewide(client(stack, ca), origin, 'chat-bootstrap', passwords['chat-bootstrap'],
                                              'Chat admin disposable browser', origin + '/chat/admin/oauth/callback')
        review_application = register_sitewide(client(stack, ca), origin, 'chat-bootstrap', passwords['chat-bootstrap'],
                                                'Publish review disposable browser', origin + '/review/oauth/callback')
        check(cases, 'sitewide-confidential-oauth-app-registration', bool(application))
        review_key = secrets.token_hex(32)
        chat, database = setup_chat(cases, stack, folder, args, origin, ca, unix_socket, application, admin_application,
                                    model_tls, review_socket, review_key)
        review = setup_review(stack, folder, origin, ca, database, review_application, review_socket, review_key)
        wait_until('chat-socket-ready', chat, unix_socket.is_socket)
        wait_until('review-socket-ready', review, review_socket.is_socket)
        stop(caddy)
        caddy = start(stack, folder, 'caddy-on', caddy_args, {
            **caddy_env, 'LUOJIA_CHAT_ENABLED': 'true', 'LUOJIA_REVIEW_ENABLED': 'true',
            'LUOJIA_REVIEW_UPSTREAM': f'unix/{review_socket}',
        })
        wait_until('chat-https-ready', caddy, lambda: session.get(origin + '/chat/healthz', timeout=2).ok)
        bootstrap = client(stack, ca)
        initial = bootstrap.get(origin + '/chat/login', timeout=8, allow_redirects=False)
        target = grant(bootstrap, origin, 'chat-bootstrap', passwords['chat-bootstrap'], initial.headers['Location'])
        granted = bootstrap.get(target, timeout=8, allow_redirects=False)
        admin_session = bootstrap.get(origin + API + '/session', timeout=8)
        check(cases, 'native-admin-account-can-hold-chat-grant', granted.status_code in (302, 303) and
              admin_session.status_code == 200 and admin_session.json()['user']['login'] == 'chat-bootstrap')
        admin_login = bootstrap.get(origin + '/chat/admin/login', timeout=8, allow_redirects=False)
        admin_target = grant(bootstrap, origin, 'chat-bootstrap', passwords['chat-bootstrap'],
                             admin_login.headers['Location'])
        admin_granted = bootstrap.get(admin_target, timeout=8, allow_redirects=False)
        check(cases, 'native-separate-site-admin-oauth', admin_granted.status_code in (302, 303))
        admin_headers = {'Origin': origin, 'X-CSRF-Token': admin_session.json()['csrf_token']}
        stored_model = bootstrap.put(origin + API + '/model', json={'provider': 'fixture', 'model': MODEL_NAME,
                                    'api_key': model_key}, headers=admin_headers, timeout=8)
        check(cases, 'admin-chat-can-configure-personal-model', stored_model.ok)
        def admin_turn(message):
            return bootstrap.post(origin + API + '/turns', headers=admin_headers, timeout=15, json={
                'request_id': str(uuid4()), 'message': message, 'attachment_ids': [], 'agent_mode': 'full',
            }).json()
        listed = admin_turn('列出站点账号')
        check(cases, 'native-site-admin-scoped-list-users', listed['status'] == 'succeeded' and
              any(user['login'] == 'site-admin-target' for user in listed['actions'][0]['site_users']))
        proposed = admin_turn('禁止测试账号登录')
        check(cases, 'native-site-admin-user-change-requires-approval', proposed['status'] == 'needs_confirmation')
        approved = bootstrap.post(origin + API + '/turns/' + proposed['turn_id'] + '/confirm',
                                  headers=admin_headers, timeout=20, json={
                                      'approval_id': proposed['next_step']['approval_id'], 'decision': 'approve',
                                  }).json()
        check(cases, 'native-site-admin-user-change-verified', approved['status'] == 'succeeded' and
              approved['actions'][0]['site_users'][0]['prohibit_login'] is True)
        check(cases, 'only-expected-administrator-prompts-reached-provider',
              [entry['message'] for entry in model_seen] == ['列出站点账号', '禁止测试账号登录'])
        check(cases, 'private-review-link-not-proxied', session.get(
            origin + '/_internal/review/pending', timeout=8, allow_redirects=False).status_code == 404)
        verify_review_link(cases, stack, origin, ca, session, passwords['review-submitter'], model_key,
                           bootstrap, admin_headers)
        model_seen.clear()
        wrong_account = str(admin_session.json()['user']['id'] + 1)
        mismatch = bootstrap.get(origin + API + '/conversations',
                                 headers={'X-Chat-Account-ID': wrong_account}, timeout=8)
        check(cases, 'stale-chat-tab-account-guard', mismatch.status_code == 409 and
              mismatch.json()['error']['code'] == 'CHAT_ACCOUNT_CHANGED')
        panel_headers = bootstrap.get(origin + '/chat/panel/', timeout=8).headers
        page_headers = bootstrap.get(origin + '/chat/', timeout=8).headers
        check(cases, 'selected-panel-allows-only-same-origin-embedding',
              "frame-ancestors 'self'" in panel_headers['Content-Security-Policy'] and
              "frame-ancestors 'none'" in page_headers['Content-Security-Policy'] and
              "frame-ancestors 'none'" in admin_session.headers['Content-Security-Policy'])
        browser_settings['pin'] = cert_pin(origin, ca)
        created = browser_run(cases, args, browser_settings, 'create')
        check(cases, 'provider-model-list-queried-with-fixture-authorization', '/models' in discoveries)
        repo = api(session, origin, 'GET', f'/repos/{OWNER}/{REPOSITORY}', token=fixture_token)
        check(cases, 'actual-gitea-private-empty-repository', repo['private'] and repo['empty'] and repo['owner']['login'] == OWNER)
        base, head = fixture_commits(session, origin, fixture_token)
        browser_run(cases, args, {**browser_settings, 'base': base, 'head': head, 'state': created['state'],
                                 'receipt': created['receipt'], 'conversationId': created['conversationId'],
                                 'repositoryPath': f'/{OWNER}/{REPOSITORY}'}, 'compare')
        dashboard_turn = model_seen.pop()
        check(cases, 'dashboard-emits-one-stream-without-inheriting-another-workspace',
              dashboard_turn['message'] == DASHBOARD_MESSAGE and dashboard_turn['stream']
              and not dashboard_turn['workspace'] and not dashboard_turn['repository_body']
              and not dashboard_turn['attachment_body'])
        check(cases, 'provider-only-observed-expected-turns', [entry['message'] for entry in model_seen] == [
            CREATE_MESSAGE, COMPARE_MESSAGE, READ_REPO_MESSAGE, READ_REPO_MESSAGE, READ_REPO_MESSAGE,
            OUTSIDE_MESSAGE, OUTSIDE_READ_MESSAGE, OUTSIDE_READ_MESSAGE, READ_MESSAGE, READ_MESSAGE, STOP_MESSAGE,
            GIT_WRITE_MESSAGE, GIT_WRITE_MESSAGE, OUTSIDE_WORKSPACE_MESSAGE, GIT_WRITE_MESSAGE,
            GIT_WRITE_MESSAGE, DENY_SETTINGS_MESSAGE, GIT_WRITE_MESSAGE,
        ])
        check(cases, 'provider-received-native-stream-flag-for-all-browser-turns', all(entry['stream'] for entry in model_seen))
        check(cases, 'selected-workspace-is-sent-with-default-account-repository-read',
              not any(item['workspace'] for item in model_seen[:10]) and
              all(item['workspace'] == {'repository': f'{OWNER}/{REPOSITORY}'} and item['can_read_repo'] is True
                  for item in model_seen[10:]))
        check(cases, 'provider-used-generation-settings-from-saved-json',
              all(entry['max_tokens'] == MODEL_OUTPUT_LIMIT and entry['temperature'] == MODEL_OPTIONS['temperature']
                  for entry in model_seen if entry['message'] not in (OUTSIDE_MESSAGE, OUTSIDE_READ_MESSAGE)))
        check(cases, 'body-only-reached-provider-after-explicit-attachment-tool',
              [entry['attachment_body'] for entry in model_seen] == [False] * 9 + [True] + [False] * 8)
        check(cases, 'repository-bytes-only-in-owner-observations-after-read',
              [entry['repository_body'] for entry in model_seen] == [False, False, False, True, True] + [False] * 13)
        path = f'/repos/{OWNER}/{REPOSITORY}'
        committed = api(session, origin, 'GET', path + '/contents/agent-notes.md?ref=feature/agent-notes', token=fixture_token)
        check(cases, 'actual-native-git-push-pr-and-denial',
              base64.b64decode(committed['content']) == b'Verified browser workflow\n' and
              api(session, origin, 'GET', path + '/pulls/1', token=fixture_token)['merged'] is False and
              api(session, origin, 'GET', path, token=fixture_token)['description'] != 'Disallowed by user')
        stop(caddy)
        caddy = start(stack, folder, 'caddy-rollback', caddy_args, caddy_env)
        wait_until('rollback-gitea-ready', caddy, lambda: session.get(origin + '/api/healthz', timeout=2).ok)
        check(cases, 'proxy-rollback-chat-404-gitea-data-available', session.get(origin + '/chat/', timeout=8).status_code == 404 and
              api(session, origin, 'GET', f'/repos/{OWNER}/{REPOSITORY}', token=fixture_token)['id'] == repo['id'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gitea', type=Path, required=True)
    parser.add_argument('--caddy', type=Path, default=PLATFORM / '.local/tools/caddy')
    parser.add_argument('--pg-bin', type=Path)
    parser.add_argument('--browser', type=Path, help='Playwright-compatible Chromium executable')
    parser.add_argument('--playwright', type=Path, help='Installed Playwright package directory')
    parser.add_argument('--scope-only', action='store_true')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if not args.scope_only and not all((args.pg_bin, args.browser, args.playwright)):
        parser.error('full run requires --pg-bin, --browser and --playwright')
    for name in ('gitea', 'caddy', 'pg_bin', 'browser', 'playwright'):
        value = getattr(args, name)
        if value is not None:
            setattr(args, name, value.resolve(strict=True))
    report = {'result': 'FAIL', 'checked_at': datetime.now(timezone.utc).isoformat(),
              'gitea': '28.3.0 (native release, disposable SQLite)', 'caddy': '2.11.9 (native release)',
              'python': sys.version.split()[0],
              'scope': 'native OAuth scope only' if args.scope_only else 'native disposable HTTPS browser, PostgreSQL integration, model protocol double',
              'commercial_model': 'NOT_RUN', 'compose': 'NOT_RUN', 'cases': []}
    try:
        verify(args, report)
        report['result'] = 'PASS'
    except (OSError, RuntimeError, ValueError, requests.RequestException, psycopg.Error, subprocess.SubprocessError) as error:
        report['error'] = type(error).__name__
        if isinstance(error, RuntimeError):
            report['error_case'] = str(error)
        if isinstance(error, subprocess.CalledProcessError):
            report['subprocess'] = Path(error.cmd[0]).name
            report['exit_code'] = error.returncode
    data = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    if args.report:
        args.report.write_text(data)
    print(data, end='')
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
