"""Opt-in chat workbench mounted on the platform origin."""
from base64 import urlsafe_b64decode, urlsafe_b64encode
from copy import deepcopy
import hashlib
import hmac
from io import BytesIO
import json
import os
from pathlib import PurePath
import re
from threading import BoundedSemaphore
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import click
from cryptography.fernet import Fernet, InvalidToken
from flask import Blueprint, current_app, g, jsonify, render_template, request, send_file, session
import psycopg
from sqlalchemy.engine import make_url

from c03.app import AuthMount, BoundaryError, create_app as create_auth_app, identity
from luojia_gitea.client import GiteaError, repository_segment, segment, validate_json_value

from .account import recheck_team_receipt
from .agent import Agent, WEB_MODES
from .award_actions import AWARD_CASES, awards_call
from .balance import ProviderBalance
from .catalog import presets, public_presets
from .composer import EFFORTS, compacted_context, register_composer
from .configuration import (existing_ciphertext, flatten, model_destination, model_parameters,
                            public_model, public_search_backends, request_option_text, valid_name, validate_key)
from .conversations import accessible_workspace, register_conversations
from .endpoint import PublicModelTransport
from .gitea import RepositoryClient, repository_readable
from . import keyless, pricing
from .memory import register_memory
from .metrics import register_metrics
from .model import Model, read_providers
from .public_repository_search import PublicRepositorySearch
from .search import SearchHub
from .site_admin import SITE_ADMIN_FIELDS, bind_site_admin, register_site_admin
from .store import ConversationError, MissingAttachment, PRESERVE_SEARCH_KEY, QuotaExceeded, StaleTurn, Store
from .stream import TurnStream, event_response, frame
from .turns import AGENT_MODES, TurnRunner, TurnStopped, error_message, explicit_file_action, is_explicit_create, validate_plan

API = '/platform/api/v1/chat'
SCOPES = 'write:user write:repository write:organization write:notification'
ATTACHMENT_LIMIT = 10 * 1024 * 1024
MAX_JSON = 48 * 1024
MODEL_OPTIONS = ('endpoint', 'protocol', 'auth', 'api_key')
EXECUTION_COMMAND = re.compile(r'^(?:执行|/run)[：:]\s*([\s\S]+)$', re.IGNORECASE)
ENV = ('SECRET_KEY', 'DATABASE_URL', 'TOKEN_KEY', 'MODEL_KEY', 'PUBLIC_ORIGIN', 'GITEA_ORIGIN',
       'CLIENT_ID', 'CLIENT_SECRET', 'CA_FILE', 'SESSION_DIR', 'PROVIDERS', 'MODEL_CA_FILE')
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")


def invalid():
    return BoundaryError('INVALID_REQUEST', 400)


def search_key_cipher(model_key):
    key = hmac.digest(urlsafe_b64decode(model_key), b'luojia-chat/search-key/v1', 'sha256')
    return Fernet(urlsafe_b64encode(key))


def document(required, optional=()):
    request.max_content_length = MAX_JSON
    try:
        body = validate_json_value(request.get_json())
    except (ValueError, UnicodeError, RecursionError):
        raise invalid() from None
    if not isinstance(body, dict) or not set(required) <= set(body) <= set(required) | set(optional):
        raise invalid()
    return body


def uuid_str(value):
    try:
        if not isinstance(value, str) or str(UUID(value)) != value:
            raise ValueError()
    except ValueError:
        raise invalid() from None
    return value


def identifier(value):
    try:
        return uuid_str(value)
    except BoundaryError:
        raise BoundaryError('NOT_FOUND', 404) from None


def principal():
    user_id, client = identity()
    expected = request.headers.get('X-Chat-Account-ID')
    if expected is not None and expected != str(user_id):
        raise BoundaryError('CHAT_ACCOUNT_CHANGED', 409)
    bind_site_admin(current_app, g.c03_user, client)
    return {'id': user_id, 'login': segment(g.c03_user.get('login'))}, client


def fingerprint(secret, body):
    encoded = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
    return hmac.new(secret.encode() if isinstance(secret, str) else secret,
                    encoded, hashlib.sha256).hexdigest()


def process_input():
    body = document(('request_id', 'message', 'attachment_ids'),
                    ('previous_turn_id', 'context', 'attachment_content', 'repository_content', 'web_search',
                     'conversation_id', 'agent_mode', 'effort', 'plan'))
    uuid_str(body['request_id'])
    message = body['message']
    ids = body['attachment_ids']
    previous = body.get('previous_turn_id')
    context = body.get('context', [])
    if (not isinstance(message, str) or not 0 < len(message.strip()) <= 4000
            or len(message) > 4000 or not isinstance(ids, list) or len(ids) > 5
            or not isinstance(context, list) or len(context) > 8):
        raise invalid()
    if len({uuid_str(value) for value in ids}) != len(ids):
        raise invalid()
    if previous is not None:
        uuid_str(previous)
    for item in context:
        if (not isinstance(item, dict) or set(item) != {'role', 'content'}
                or item['role'] not in ('user', 'assistant') or not isinstance(item['content'], str)
                or not 0 < len(item['content']) <= 1000):
            raise invalid()
    normalized = {'request_id': body['request_id'], 'message': message.strip(), 'attachment_ids': ids,
                  'previous_turn_id': previous, 'context': context}
    if 'conversation_id' in body:
        normalized['conversation_id'] = uuid_str(body['conversation_id'])
    if 'attachment_content' in body:
        if type(body['attachment_content']) is not bool:
            raise invalid()
        normalized['attachment_content'] = body['attachment_content']
    if 'repository_content' in body:
        if type(body['repository_content']) is not bool:
            raise invalid()
        normalized['repository_content'] = body['repository_content']
    if 'web_search' in body:
        if body['web_search'] not in WEB_MODES:
            raise invalid()
        normalized['web_search'] = body['web_search']
    if 'agent_mode' in body:
        if body['agent_mode'] not in AGENT_MODES:
            raise invalid()
        normalized['agent_mode'] = body['agent_mode']
    if 'effort' in body:
        if body['effort'] not in EFFORTS:
            raise invalid()
        normalized['effort'] = body['effort']
    if 'plan' in body:
        if type(body['plan']) is not bool:
            raise invalid()
        normalized['plan'] = body['plan']
    return normalized


def response_receipt(receipt):
    return jsonify(public_receipt(receipt)), 202 if receipt['status'] == 'processing' else 200


def public_receipt(receipt):
    return {key: value for key, value in receipt.items() if key != '_source_repositories'}


def readable_receipt(store, user, client, receipt, *, repositories=None):
    """Recheck recorded repository access and availability before exposing a receipt."""
    result = deepcopy(receipt)
    live_ids = {item['id'] for action in result['actions'] for item in action.get('attachments', [])}
    live_ids.update(item['id'] for item in result.get('attachments', []))
    live_ids.update(tool['artifact']['id'] for tool in result.get('tools', []) if 'artifact' in tool)
    repos = {} if repositories is None else repositories

    def accessible(repo):
        if repo['id'] not in repos:
            try:
                repos[repo['id']] = client.repo_by_id(repo['id'])
            except BoundaryError as exc:
                if exc.status != 404:
                    raise
                repos[repo['id']] = None
        return repos[repo['id']]

    admin_operations = {'list_pending_publish_requests', 'get_publish_analysis',
                        'retry_publish_analysis', 'decide_publish_request', *SITE_ADMIN_FIELDS}

    def admin_access():
        if 'review_admin' not in repos:
            repos['review_admin'] = client.get('/user').get('is_admin') is True
        return repos['review_admin']

    live = set()
    if live_ids:
        items = store.visible_attachments(user['id'], list(live_ids),
                                          authorize=lambda repo_id: accessible({'id': repo_id}) is not None)
        live = {item['id'] for item in items}
    result['attachments'] = [{**item, 'available': True} if item['id'] in live else {'id': item['id'], 'name': '文件不可用',
                             'available': False} for item in result.get('attachments', [])]
    for tool in result.get('tools', []):
        if 'artifact' in tool:
            if tool['artifact']['id'] in live:
                tool['artifact']['available'] = True
            else:
                tool.pop('artifact')
                tool.update(status='unavailable', summary='生成的文件已过期或当前账号无法访问。')

    for index, action in enumerate(result['actions']):
        if action['type'] in AWARD_CASES and action.get('awards_data'):
            saved = action['awards_data'].get('cases', [])
            try:
                if action['type'] == 'list_award_review_cases':
                    permitted = {row['id'] for row in awards_call(client, '/cases.json')['cases']}
                else:
                    permitted = {entry['id'] for entry in saved
                                 if awards_call(client, f"/case/{entry['id']}.json")}
            except BoundaryError:
                permitted = set()
            action['awards_data'] = {'cases': [entry for entry in saved if entry['id'] in permitted]}
        action = result['actions'][index] = recheck_team_receipt(client, action)
        if action['type'] in admin_operations and action['status'] == 'succeeded' and not admin_access():
            result['actions'][index] = {'type': action['type'], 'status': 'unavailable',
                                        'summary': '当前账号已无审核员权限。', 'code': 'REVIEWER_REQUIRED'}
            continue
        if 'publish_requests' in action:
            current = []
            for item in action['publish_requests']:
                repo = accessible(item['repository'])
                if repo is not None:
                    current.append({**item, 'repository': repo})
            if len(current) != len(action['publish_requests']):
                action['summary'] = f'当前可查看 {len(current)} 条发布审核记录。'
            action['publish_requests'] = current
        if 'repositories' in action:
            # Recheck the current bounded listing in one Gitea request.
            listing = ('listing', action.get('page', 1))
            if listing not in repos:
                candidates = client.get('/user/repos', limit=20, page=listing[1])
                if not isinstance(candidates, list):
                    raise GiteaError('INVALID_REPOSITORY_LIST')
                repos[listing] = [client.repo_info(candidate) for candidate in candidates]
            wanted = {repo['id'] for repo in action['repositories']}
            allowed = {repo['id']: repo for repo in repos[listing] if repo['id'] in wanted}
            action['repositories'] = [allowed[repo['id']] for repo in action['repositories'] if repo['id'] in allowed]
            if len(allowed) != len(wanted):
                action['summary'] = f'当前可查看 {len(allowed)} 个查询结果。'
        if 'repository' not in action:
            continue
        repo = accessible(action['repository'])
        if repo is None:
            result['actions'][index] = {'type': action['type'], 'status': 'unavailable',
                                        'summary': '当前账号已无法访问这一项。', 'code': 'NOT_FOUND'}
            continue
        action['repository'] = repo
        if 'attachments' in action:
            action['attachments'] = [{**item, 'available': True} if item['id'] in live else
                                     {'id': item['id'], 'name': '文件不可用', 'available': False}
                                     for item in action['attachments']]
    for index, tool in enumerate(result.get('tools', [])):
        if 'repository' in tool:
            repo = accessible(tool['repository'])
            if repo is None:
                result['tools'][index] = {'type': tool['type'], 'status': 'unavailable',
                                          'summary': '当前账号已无法访问这一项。', 'code': 'NOT_FOUND'}
            else:
                tool['repository'] = repo
    step = result.get('next_step') or {}
    if step.get('type') == 'approve_action' and step.get('action', {}).get('type') in admin_operations and not admin_access():
        result['next_step'] = {'type': 'error', 'code': 'REVIEWER_REQUIRED'}
    preview_repo = step.get('action', {}).get('repository') if step.get('type') == 'approve_action' else None
    unavailable_sources = any(accessible({'id': repo_id}) is None
                              for repo_id in result.pop('_source_repositories', []))
    if unavailable_sources or (preview_repo and accessible(preview_repo) is None):
        result.pop('reply', None)
        result['next_step'] = (None if result['status'] == 'processing' else
                               {'type': 'error', 'code': 'REPOSITORY_ACCESS_REVOKED'})
        result['summary'] = '当前账号已无法访问这一轮所用的仓库内容。'
    return result


def conversation_references(receipt):
    targets = {action['repository']['id'] for action in receipt['actions'] if 'repository' in action}
    repositories = {repo['id']: repo for action in receipt['actions']
                    for repo in ([action['repository']] if 'repository' in action else action.get('repositories', []))}
    tool_repos = [tool['repository'] for tool in receipt.get('tools', []) if 'repository' in tool]
    repositories.update((repo['id'], repo) for repo in tool_repos)
    if not targets:
        targets = set(repositories)
    hints = []
    for action in receipt['actions']:
        if 'repository' not in action:
            continue
        hint = {'repository': f"{action['repository']['owner']}/{action['repository']['name']}"}
        if 'branches' in action:
            hint['branches'] = action['branches']
        if 'commits' in action:
            hint['commits'] = [commit['sha'] for commit in action['commits']]
        if 'comparison' in action:
            hint.update({key: action['comparison'][key] for key in ('base_sha', 'head_sha')})
        hints.append(hint)
    attachments = {item['id']: item for item in receipt['attachments'] if item['available']}
    for tool in receipt.get('tools', []):
        item = tool.get('artifact')
        if item and item['available']:
            attachments[item['id']] = item
    for action in receipt['actions']:
        for item in action.get('attachments', []):
            if item['available']:
                attachments[item['id']] = {**attachments.get(item['id'], {}), **item}
    previous = {'repositories': list(repositories.values()), 'versions': hints, 'attachments': list(attachments.values())}
    publish_requests = [item for action in receipt['actions'] for item in action.get('publish_requests', [])]
    if publish_requests:
        previous['publish_requests'] = publish_requests[:25]
    for key in ('awards', 'claims', 'cases'):
        items = [row for action in receipt['actions'] for row in action.get('awards_data', {}).get(key, [])]
        if items:
            previous['award_' + key] = items[:25]
    sync_tasks = [action['upstream_sync']['task_id'] for action in receipt['actions'] if 'upstream_sync' in action]
    if sync_tasks:
        previous['upstream_sync_tasks'] = sync_tasks
    return next(iter(targets)) if len(targets) == 1 else None, previous


def download_bytes(data, name):
    return send_file(BytesIO(data), mimetype='application/octet-stream', as_attachment=True,
                     download_name=name, conditional=False, etag=False)


def create_app(config=None):
    settings = {f'CHAT_{key}': os.environ.get(f'CHAT_{key}') for key in ENV}
    settings.update(config or {})
    providers = {**presets(), **read_providers(settings['CHAT_PROVIDERS'] or '{}')}
    dsn = settings['CHAT_DATABASE_URL'] or ''
    parsed = make_url(dsn)
    if (parsed.drivername != 'postgresql+psycopg'
            or not (parsed.database == 'integration' or (parsed.database or '').startswith('luojia_chat_'))
            or not (parsed.username == 'integration' or (parsed.username or '').startswith('luojia_chat_'))
            or not parsed.password):
        raise ValueError('CHAT_DATABASE_URL must use a dedicated integration database and role')
    if not settings['CHAT_TOKEN_KEY'] or settings['CHAT_TOKEN_KEY'] == settings['CHAT_MODEL_KEY']:
        raise ValueError('Use distinct chat session-token and model encryption keys')
    cipher = Fernet(settings['CHAT_MODEL_KEY'])
    search_cipher = search_key_cipher(settings['CHAT_MODEL_KEY'])
    auth_config = {
        'SECRET_KEY': settings['CHAT_SECRET_KEY'],
        'SQLALCHEMY_DATABASE_URI': dsn,
        'SESSION_COOKIE_NAME': '__Host-luojia-chat',
        'MAX_CONTENT_LENGTH': ATTACHMENT_LIMIT + 128 * 1024,
        'MAX_FORM_PARTS': 8,
        'C03_CONTENT_SECURITY_POLICY': CSP,
        'C03_CONTENT_SECURITY_POLICY_BY_ENDPOINT': {
            'chat.panel': CSP.replace("frame-ancestors 'none'", "frame-ancestors 'self'"),
        },
        'TESTING': settings.get('TESTING', False),
    }
    for key in ('TOKEN_KEY', 'PUBLIC_ORIGIN', 'GITEA_ORIGIN', 'CLIENT_ID', 'CLIENT_SECRET', 'CA_FILE', 'SESSION_DIR'):
        auth_config[f'C03_{key}'] = settings[f'CHAT_{key}']
    if settings.get('TESTING') and settings.get('CHAT_GITEA_TRANSPORT'):
        auth_config['C03_TRANSPORT'] = settings['CHAT_GITEA_TRANSPORT']
    if settings['CHAT_GITEA_ORIGIN'] != settings['CHAT_PUBLIC_ORIGIN']:
        raise ValueError('Chat and Gitea must share the public HTTPS origin')
    app = create_auth_app(auth_config, mount=AuthMount(
        login='/chat/login', callback='/chat/oauth/callback', logout='/chat/logout',
        landing='/chat/', scopes=SCOPES, client_class=RepositoryClient, expose_c03_api=False,
        dedicated_db_prefix='luojia_chat_', database_schema='chat_auth', ordinary_only=False,
    ))
    register_site_admin(app, settings)
    blueprint = Blueprint('chat', __name__, static_url_path='/chat/static', static_folder='static',
                          template_folder='templates')
    store = Store(dsn)
    # Keep one of the four deployment worker threads free for API calls such as Stop.
    stream_slots = BoundedSemaphore(3)
    blocked_model_hosts = (urlsplit(settings['CHAT_PUBLIC_ORIGIN']).hostname,)
    custom_transport = PublicModelTransport(blocked_hosts=blocked_model_hosts)
    if settings.get('TESTING') and settings.get('CHAT_CUSTOM_MODEL_TRANSPORT'):
        custom_transport = settings['CHAT_CUSTOM_MODEL_TRANSPORT']
    model = Model(providers, settings['CHAT_MODEL_CA_FILE'],
                  settings.get('CHAT_MODEL_TRANSPORT') if settings.get('TESTING') else None,
                  custom_transport=custom_transport)

    search = SearchHub(settings.get('CHAT_WEB_TRANSPORT') if settings.get('TESTING') else None,
                       blocked_hosts=blocked_model_hosts)
    public_search = PublicRepositorySearch(settings.get('CHAT_PUBLIC_REPOSITORY_TRANSPORT')
                                           if settings.get('TESTING') else None)
    balances = ProviderBalance(settings.get('CHAT_BALANCE_TRANSPORT') if settings.get('TESTING') else None)

    def saved_config(user_id):
        current = store.model(user_id)
        return flatten(providers, current) if current else None

    def model_key(config):
        try:
            return cipher.decrypt(config['ciphertext']).decode()
        except InvalidToken:
            raise BoundaryError('MODEL_KEY_REJECTED', 409) from None

    def saved_search_key(config):
        try:
            return search_cipher.decrypt(config['search_ciphertext']).decode()
        except InvalidToken:
            return None

    def model_view(config):
        public = public_model(providers, config)
        if public is not None:
            public['provider_balance'] = model.balance_provider(public)
        return public

    def find_turn(user, turn_id):
        row = store.get_turn(user['id'], identifier(turn_id))
        if row is None:
            raise BoundaryError('NOT_FOUND', 404)
        return row

    @app.errorhandler(psycopg.Error)
    def storage_error(exc):
        return jsonify(error={'code': 'STORAGE_UNAVAILABLE', 'request_id': g.request_id}), 503

    @app.errorhandler(StaleTurn)
    def stale_turn(exc):
        return jsonify(error={'code': 'TURN_STATE_CHANGED', 'request_id': g.request_id}), 409

    @app.errorhandler(ConversationError)
    def conversation_failure(exc):
        code, = exc.args
        return jsonify(error={'code': code, 'request_id': g.request_id}), 404 if code == 'NOT_FOUND' else 409

    register_conversations(blueprint, API, store, principal, document, identifier, uuid_str, readable_receipt)
    register_metrics(blueprint, API, store, principal)
    register_memory(blueprint, API, store, principal, document, identifier)
    register_composer(blueprint, API, store, principal, identifier)

    @app.errorhandler(GiteaError)
    def gitea_failure(exc):
        return jsonify(error={'code': 'GITEA_UNAVAILABLE', 'request_id': g.request_id}), 503

    @blueprint.get('/chat/')
    def page():
        return render_template('chat.html')

    @blueprint.get('/chat/panel/')
    def panel():
        dashboard = request.args.getlist('surface') == ['dashboard']
        return render_template('chat.html', panel=True, dashboard=dashboard)

    @blueprint.get('/chat/healthz')
    def health():
        return jsonify(status='alive')

    @blueprint.get(API + '/session')
    def whoami():
        user, _ = principal()
        return jsonify(user=user, csrf_token=session['csrf'])

    @blueprint.get(API + '/workspaces/<int:repository_id>')
    def workspace(repository_id):
        _, client = principal()
        if not 0 < repository_id < 2**53:
            raise BoundaryError('NOT_FOUND', 404)
        return jsonify(workspace=client.repo_by_id(repository_id))

    @blueprint.route(API + '/model', methods=['GET', 'PUT', 'DELETE'])
    def model_settings():
        user, _ = principal()
        user_id = user['id']
        if request.method in ('GET', 'HEAD'):
            return jsonify(model=model_view(store.model(user_id)),
                           providers=public_presets(providers), search_providers=public_search_backends())
        if request.method == 'DELETE':
            store.delete_model(user_id)
            return '', 204
        payload = document(('provider', 'model'), (*MODEL_OPTIONS, 'search_provider', 'search_model',
                                                   'search_api_key', 'reasoning_effort', 'max_output_tokens',
                                                   'context_window_tokens', 'request_options'))
        target = model_destination(providers, payload, blocked_model_hosts)
        name = payload['model']
        if not valid_name(name):
            raise invalid()
        prior = saved_config(user_id)
        expected = None
        if 'api_key' in payload:
            key = validate_key(payload['api_key'])
            ciphertext = cipher.encrypt(key.encode())
        else:
            expected = ciphertext = existing_ciphertext(prior, target)
            key = model_key(prior)
        settings = model_parameters(payload, target, prior)
        exposed = (name, target['endpoint'] or '', settings['search_model'] or '',
                   *request_option_text(settings['request_options']))
        if any(key in value for value in exposed):
            raise invalid()
        search_ciphertext = PRESERVE_SEARCH_KEY
        if 'search_api_key' in payload:
            search_key = payload['search_api_key']
            if search_key != '':
                validate_key(search_key)
                if settings['search_provider'] == 'auto' or any(search_key in value for value in exposed):
                    raise invalid()
            search_ciphertext = search_cipher.encrypt(search_key.encode()) if search_key else None
        elif prior and prior.get('search_ciphertext') and settings['search_provider'] == prior['search_provider']:
            retained = saved_search_key(prior)
            if retained and any(retained in value for value in exposed):
                raise invalid()
        saved = store.put_model(user_id, target['provider'], name.strip(), ciphertext, endpoint=target['endpoint'],
                                search_ciphertext=search_ciphertext, settings=settings, expected_ciphertext=expected)
        if saved is None:
            raise BoundaryError('MODEL_SETTINGS_CHANGED', 409)
        return jsonify(model=model_view({**saved, 'settings': settings}))

    @blueprint.post(API + '/models/discover')
    def discover_models():
        user, _ = principal()
        payload = document(('provider',), MODEL_OPTIONS)
        target = model_destination(providers, payload, blocked_model_hosts)
        if 'api_key' in payload:
            key = validate_key(payload['api_key'])
        else:
            prior = saved_config(user['id'])
            existing_ciphertext(prior, target)
            key = model_key(prior)
        if key in (target['endpoint'] or ''):
            raise invalid()
        return jsonify(models=model.discover(target, key))

    @blueprint.get(API + '/usage')
    def usage():
        user, _ = principal()
        return jsonify(days=30, rows=store.usage(user['id']))

    @blueprint.get(API + '/usage/provider')
    def provider_usage():
        user, _ = principal()
        config = saved_config(user['id'])
        provider = model.balance_provider(config) if config else None
        if provider is None:
            raise BoundaryError('BALANCE_UNAVAILABLE', 422)
        return jsonify(balances.query(provider, model_key(config)))

    @blueprint.post(API + '/attachments')
    def upload():
        user, _ = principal()
        files = request.files.getlist('files')
        if (request.mimetype != 'multipart/form-data' or request.form
                or set(request.files) != {'files'} or not 1 <= len(files) <= 5):
            raise invalid()
        total, payload = 0, []
        for item in files:
            name = PurePath((item.filename or '').replace('\\', '/')).name
            if (not 0 < len(name) <= 255 or name in ('.', '..')
                    or any(ord(char) < 32 or ord(char) == 127 for char in name)):
                raise invalid()
            data = item.stream.read(ATTACHMENT_LIMIT - total + 1)
            total += len(data)
            if total > ATTACHMENT_LIMIT:
                raise BoundaryError('ATTACHMENT_LIMIT', 413)
            payload.append((name, data))
        try:
            return jsonify(attachments=store.upload(user['id'], payload)), 201
        except QuotaExceeded:
            raise BoundaryError('ATTACHMENT_QUOTA', 409) from None

    @blueprint.route(API + '/attachments/<attachment_id>', methods=['GET', 'DELETE'])
    def attachment(attachment_id):
        user, client = principal()
        attachment_id = identifier(attachment_id)
        if request.method == 'DELETE':
            if not store.remove(user['id'], attachment_id):
                raise BoundaryError('NOT_FOUND', 404)
            return '', 204
        item = store.download(user['id'], attachment_id,
                              authorize=lambda repo_id: repository_readable(client, repo_id))
        if item is None:
            raise BoundaryError('NOT_FOUND', 404)
        response = download_bytes(item[1], item[0])
        response.headers['Cache-Control'] = 'private, no-store'
        return response

    def execute_turn(user, client, body, receipt, *, workspace_id=None, emit=None):
        agent_mode = body.get('agent_mode')
        planning = body.get('plan') is True
        if planning:
            # 计划模式只做分析和阅读，不改动任何内容。
            agent_mode = 'read_only'
            receipt['plan_mode'] = True
            receipt['agent_mode'] = agent_mode
        elif agent_mode is not None:
            explicit_execution = EXECUTION_COMMAND.fullmatch(body['message'])
            if explicit_execution:
                agent_mode = 'full'
                receipt['agent_mode'] = agent_mode
                body = {**body, 'message': explicit_execution[1].strip()}
        if body.get('effort'):
            receipt['effort'] = body['effort']
        runner = TurnRunner(store, user, client, receipt, body['attachment_ids'], None, workspace=workspace_id, emit=emit,
                            agent_mode=agent_mode)
        try:
            runner.check_active()
            attachments = store.attachments(user['id'], body['attachment_ids'],
                                            authorize=runner.authorize_attachment_source) if body['attachment_ids'] else []
            share = body.get('attachment_content', False)
            receipt['attachments'] = [{**item, 'state': 'staged', 'available': True,
                                       **({'content_shared': True} if share else {})} for item in attachments]
            previous = None
            if body['previous_turn_id']:
                row = find_turn(user, body['previous_turn_id'])
                previous_receipt = readable_receipt(store, user, client, row['receipt'])
                runner.previous, previous = conversation_references(previous_receipt)
                if (previous_receipt.get('next_step') or {}).get('code') == 'REPOSITORY_ACCESS_REVOKED':
                    body = {**body, 'context': [item for item in body['context'] if item['role'] == 'user']}
                else:
                    for source in row['receipt'].get('_source_repositories', ()):
                        runner.note_repository({'id': source})
            if agent_mode is not None and not planning:
                action = explicit_file_action(body['message'], workspace=workspace_id, previous=runner.previous,
                                              mode=agent_mode, attachments=body['attachment_ids'])
                if action is not None:
                    validate_plan({'actions': [action]}, set(body['attachment_ids']))
                    return runner.run_in_mode([action])
            config = saved_config(user['id'])
            if config is None:
                raise BoundaryError('MODEL_NOT_CONFIGURED', 409)
            workspace = accessible_workspace(client, workspace_id)
            if workspace_id is not None and workspace is None and agent_mode != 'full':
                raise BoundaryError('WORKSPACE_UNAVAILABLE', 404)
            key = model_key(config)
            mode = body.get('web_search', 'off')
            web = None
            web_key = None
            if mode != 'off':
                official = model.official_provider(config)
                selected = config['search_provider']
                backend = official if selected == 'auto' else selected
                if backend in ('openai', 'anthropic', 'deepseek') and backend == official:
                    web_key = key
                if selected != 'auto' and config.get('search_ciphertext'):
                    web_key = saved_search_key(config)
                if backend and backend != 'gemini':
                    web = search.backend(backend, config.get('search_model'))
            past_attachments = (previous or {}).get('attachments', [])
            allowed = {item['id'] for item in attachments + past_attachments}
            shared = ({item['id'] for item in attachments}
                      | {item['id'] for item in past_attachments if item.get('content_shared') is True}) if share else set()
            payload = {'message': body['message'], 'attachments': attachments, 'previous': previous,
                       'login': user['login'], 'readable_attachment_ids': sorted(shared), 'web_search_mode': mode}
            memories = store.injected_memories(user['id'])
            if memories:
                payload['memories'] = memories
            if agent_mode is not None:
                payload['agent_mode'] = agent_mode
            if body.get('effort'):
                payload['reasoning_effort'] = body['effort']
            if planning:
                payload['plan_mode'] = ('PLAN_ONLY：只输出分步计划与需要确认的点，不要执行任何写操作，'
                                        '也不要在计划里附带可直接执行的 action。')
            if workspace:
                payload['workspace'] = {'repository': f"{workspace['owner']}/{workspace['name']}"}
            turn_usage = {'input_tokens': 0, 'output_tokens': 0, 'cached_tokens': 0, 'steps': 0}

            def record_usage(value):
                store.record_usage(user['id'], config['provider'], config['model'], value)
                turn_usage['steps'] += 1
                if value is not None:
                    receipt['model_usage'] = {'provider': config['provider'], 'model': config['model'], **value}
                    for key in ('input_tokens', 'output_tokens'):
                        turn_usage[key] += value[key]
                    turn_usage['cached_tokens'] += value.get('cached_tokens', 0)
                    receipt['turn_usage'] = {'provider': config['provider'], 'model': config['model'],
                                             **{key: turn_usage[key]
                                                for key in ('input_tokens', 'output_tokens', 'cached_tokens')},
                                             'steps': turn_usage['steps']}

            agent = Agent(model, web, runner, config=config, key=key, web_key=web_key, mode=mode,
                          shared=shared, repository_content=body.get('repository_content', agent_mode is not None),
                          on_usage=record_usage, emit=emit, public_search=public_search)
            context = body['context']
            if body.get('conversation_id'):
                summary = compacted_context(store, user, client, body['conversation_id'], readable_receipt)
                if summary:
                    context = summary + context[-7:]
            plan = agent.run(context, payload, allowed)
            if 'question' in plan:
                return runner.save('needs_input', '需要补充信息。',
                                   {'type': 'clarify', 'message': plan['question'].strip()})
            if 'reply' in plan:
                failed = any(tool['status'] != 'succeeded' for tool in receipt['tools'])
                receipt['reply'] = plan['reply'].strip()
                return runner.save('partial' if failed else 'succeeded', '已回复，部分工具未完成。' if failed else '已回复。')
            if agent_mode is not None:
                return runner.run_in_mode(plan['actions'])
            explicit = next((item['name'] for item in plan['actions'] if item['type'] == 'create_repository'
                             and is_explicit_create(body['message'], item['name'])), None)
            return runner.run(plan['actions'], explicit_name=explicit)
        except TurnStopped:
            return runner.stop()
        except (BoundaryError, InvalidToken, MissingAttachment, GiteaError) as exc:
            code = ('MODEL_KEY_REJECTED' if isinstance(exc, InvalidToken) else
                    'ATTACHMENT_NOT_FOUND' if isinstance(exc, MissingAttachment) else exc.code)
            return runner.save('failed', error_message(code), {'type': 'error', 'code': code})

    @blueprint.get(API + '/cost')
    def cost():
        user, _ = principal()
        period = request.args.get('days', 'all')
        if period not in ('all', '30', '7'):
            raise invalid()
        window = None if period == 'all' else int(period)
        rate = pricing.exchange_rate()
        rows, total, priced_calls, unpriced = [], pricing.Decimal(0), 0, []
        for row in store.usage_window(user['id'], window):
            usage = {'model': row['model'], 'input_tokens': row['input_tokens'],
                     'output_tokens': row['output_tokens']}
            priced = row['reported_calls'] > 0 and pricing.estimate(usage, rate)
            if priced:
                priced_calls += row['reported_calls']
                total += priced['total_cny']
            else:
                unpriced.append(row['model'])
            rows.append({'provider': row['provider'], 'model': row['model'],
                         'calls': row['calls'], 'reported_calls': row['reported_calls'],
                         'input_tokens': row['input_tokens'], 'output_tokens': row['output_tokens'],
                         'priced': bool(priced),
                         'input_cny': str(priced['input_usd'] * rate) if priced else None,
                         'output_cny': str(priced['output_usd'] * rate) if priced else None,
                         'total_cny': str(priced['total_cny']) if priced else None})
        return jsonify(period=period, currency='CNY', exchange_rate=str(rate),
                       calls=sum(row['calls'] for row in rows), priced_calls=priced_calls,
                       total_cny=str(total.quantize(pricing.MONEY)), rows=rows,
                       unpriced_models=sorted(set(unpriced)), prices=pricing.public_prices())

    @blueprint.get(API + '/search')
    def free_search():
        user, _ = principal()
        try:
            query = keyless.query_value(request.args.get('q', ''))
        except keyless.KeylessError:
            raise BoundaryError('SEARCH_INVALID_QUERY', 400) from None
        count = request.args.get('count', '6')
        if count not in ('6', '8', '10'):
            raise invalid()
        if not store.charge_search(user['id'], 60):
            raise BoundaryError('SEARCH_LIMIT', 429)
        try:
            result = keyless.search(query, int(count))
        except keyless.KeylessError as error:
            raise BoundaryError(error.code, error.status) from None
        return jsonify(provider='free', **result)

    @blueprint.post(API + '/turns/stream', defaults={'streamed': True})
    @blueprint.route(API + '/turns', methods=['GET', 'POST'])
    def turns(streamed=False):
        user, client = principal()
        if request.method in ('GET', 'HEAD'):
            if set(request.args) != {'request_id'} or len(request.args.getlist('request_id')) != 1:
                raise invalid()
            row = store.get_request(user['id'], identifier(request.args['request_id']))
            if row is None:
                raise BoundaryError('NOT_FOUND', 404)
            return response_receipt(readable_receipt(store, user, client, row['receipt']))
        body = process_input()
        receipt = {'version': 1, 'turn_id': str(uuid4()), 'status': 'processing',
                   'summary': '正在处理。', 'actions': [], 'next_step': None, 'attachments': [], 'tools': []}
        if 'agent_mode' in body:
            receipt['agent_mode'] = body['agent_mode']
        hashed = fingerprint(current_app.config['SECRET_KEY'], body)
        claim_options = ({key: body[key] for key in ('conversation_id', 'message', 'previous_turn_id')}
                         if 'conversation_id' in body else {})
        if streamed and not stream_slots.acquire(blocking=False):
            raise BoundaryError('STREAM_CAPACITY_REACHED', 429)
        handed_off = False
        try:
            row, claimed = store.claim(user['id'], body['request_id'], hashed, receipt, **claim_options)
            if not claimed:
                if not hmac.compare_digest(row['fingerprint'], hashed):
                    raise BoundaryError('REQUEST_ID_CONFLICT', 409)
                previous = readable_receipt(store, user, client, row['receipt'])
                return event_response(frame('receipt', previous)) if streamed else response_receipt(previous)
            workspace_id = row['workspace_id'] if 'conversation_id' in body else None
            if not streamed:
                return response_receipt(execute_turn(user, client, body, receipt, workspace_id=workspace_id))
            result = TurnStream().response(
                lambda stream: public_receipt(execute_turn(
                    user, client, body, receipt, workspace_id=workspace_id, emit=stream.emit)),
                receipt, g.request_id, stream_slots.release, current_app.logger,
            )
            handed_off = True
            return result
        finally:
            if streamed and not handed_off:
                stream_slots.release()

    @blueprint.get(API + '/turns/<turn_id>')
    def turn(turn_id):
        user, client = principal()
        row = find_turn(user, turn_id)
        return response_receipt(readable_receipt(store, user, client, row['receipt']))

    @blueprint.post(API + '/turns/<turn_id>/stop')
    def stop_turn(turn_id):
        user, client = principal()
        row = store.request_stop(user['id'], identifier(turn_id))
        if row is None:
            raise BoundaryError('NOT_FOUND', 404)
        return response_receipt(readable_receipt(store, user, client, row['receipt']))

    @blueprint.post(API + '/turns/<turn_id>/confirm')
    def confirm(turn_id):
        user, client = principal()
        body = document((), ('name', 'approval_id', 'decision'))
        if set(body) == {'approval_id', 'decision'}:
            approval_id = uuid_str(body['approval_id'])
            decision = body['decision']
            if decision not in ('approve', 'deny'):
                raise invalid()
            current = find_turn(user, turn_id)['receipt']
            if current['status'] == 'needs_confirmation' and decision == 'approve':
                view = readable_receipt(store, user, client, current)
                if (view.get('next_step') or {}).get('code') == 'REPOSITORY_ACCESS_REVOKED':
                    raise BoundaryError('REPOSITORY_ACCESS_REVOKED', 409)
            row = store.claim_agent_approval(user['id'], turn_id, approval_id, decision)
            if row is None:
                current = find_turn(user, turn_id)['receipt']
                if current['status'] == 'needs_confirmation':
                    raise BoundaryError('CONFIRMATION_MISMATCH', 409)
                return response_receipt(readable_receipt(store, user, client, current))
            if decision == 'deny':
                return response_receipt(readable_receipt(store, user, client, row['receipt']))
            pending = row['pending']
            runner = TurnRunner(store, user, client, row['receipt'], pending['attachment_ids'], pending['previous'],
                                workspace=pending['workspace'], agent_mode=pending['agent_mode'])
            try:
                result = runner.run_in_mode([pending['action'], *pending['remaining']], approved=pending)
            except TurnStopped:
                result = runner.stop()
            return response_receipt(result)
        if set(body) != {'name'}:
            raise invalid()
        name = body['name']
        try:
            repository_segment(name)
        except GiteaError:
            raise invalid() from None
        find_turn(user, turn_id)
        row = store.claim_confirmation(user['id'], turn_id, name)
        if row is None:
            current = find_turn(user, turn_id)['receipt']
            if current['status'] == 'needs_confirmation':
                raise BoundaryError('CONFIRMATION_MISMATCH', 409)
            return response_receipt(readable_receipt(store, user, client, current))
        pending = row['pending']
        runner = TurnRunner(store, user, client, row['receipt'], pending['attachment_ids'], pending['previous'],
                            workspace=pending.get('workspace'))
        try:
            result = runner.run(pending['actions'], confirmed_name=name)
        except TurnStopped:
            result = runner.stop()
        return response_receipt(result)

    @blueprint.get(API + '/turns/<turn_id>/diff')
    def diff(turn_id):
        user, client = principal()
        index = request.args.get('action', '0')
        if (set(request.args) - {'action', 'download'} or len(request.args.getlist('action')) > 1
                or len(request.args.getlist('download')) > 1 or index not in ('0', '1', '2', '3')
                or request.args.get('download', '0') not in ('0', '1')):
            raise invalid()
        actions = find_turn(user, turn_id)['receipt']['actions']
        if int(index) >= len(actions) or 'comparison' not in actions[int(index)]:
            raise BoundaryError('NOT_FOUND', 404)
        action = actions[int(index)]
        repo = client.repo_by_id(action['repository']['id'])
        comparison = action['comparison']
        data = client.diff(repo, comparison['base_sha'], comparison['head_sha'])
        if request.args.get('download') == '1':
            return download_bytes(data, f"{repo['name']}.diff")
        return jsonify(diff=data.decode('utf-8', 'backslashreplace'))

    @app.cli.command('migrate')
    @click.pass_context
    def migrate(ctx):
        ctx.invoke(app.cli.commands['init-db'])
        store.migrate()
        click.echo('Chat schema v1 ready')

    @app.cli.command('purge')
    @click.pass_context
    def purge(ctx):
        ctx.invoke(app.cli.commands['purge-expired'])
        click.echo(f'Expired chat attachments removed: {store.purge()}')

    app.register_blueprint(blueprint)
    return app
