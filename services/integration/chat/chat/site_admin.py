"""Separate short-lived Gitea OAuth for typed site administration actions."""
from hmac import compare_digest
import os
import re
import secrets

from authlib.integrations.requests_client import OAuth2Session
from flask import g, request, session
from sqlalchemy import delete, func, select, update

from c03.app import Attempt, BoundaryError, Grant, db, digest, identity, now, upstream
from cryptography.fernet import InvalidToken
from luojia_gitea.client import GiteaError, segment

LOGIN = '/chat/admin/login'
CALLBACK = '/chat/admin/oauth/callback'
SCOPES = 'read:user write:admin'
SITE_ADMIN_FIELDS = {
    'list_site_users': set(),
    'get_site_user': {'login'},
    'set_site_user_login': {'login', 'prohibit_login'},
    'set_site_user_role': {'login', 'administrator'},
}
SITE_ADMIN_NAMES = {
    'list_site_users': '查询站点用户',
    'get_site_user': '查看站点用户',
    'set_site_user_login': '修改账号登录状态',
    'set_site_user_role': '修改账号管理员角色',
}
SITE_ADMIN_MUTATIONS = {'set_site_user_login', 'set_site_user_role'}
SITE_ADMIN_GUIDE = """站点管理员可用 list_site_users {page?}、get_site_user {login}。
set_site_user_login {login,prohibit_login} 变更账号登录权限，set_site_user_role {login,administrator} 变更站点管理员角色，
两者的状态值均为布尔值。动作由用户确认并使用该用户独立授权的站点管理权限。"""


def register_site_admin(app, settings):
    client_id = settings.get('CHAT_ADMIN_CLIENT_ID') or os.environ.get('CHAT_ADMIN_CLIENT_ID')
    secret = settings.get('CHAT_ADMIN_CLIENT_SECRET') or os.environ.get('CHAT_ADMIN_CLIENT_SECRET')
    if not client_id or not secret:
        return
    if client_id == app.config['C03_CLIENT_ID']:
        raise ValueError('Site admin OAuth requires its own application')
    origin = app.config['C03_GITEA_ORIGIN']
    callback = app.config['C03_PUBLIC_ORIGIN'] + CALLBACK
    instance = digest(origin + '|' + client_id)
    app.extensions['chat_site_admin_instance'] = instance

    def oauth(state=None):
        client = OAuth2Session(client_id, secret, scope=SCOPES, redirect_uri=callback, state=state,
                               code_challenge_method='S256', token_endpoint_auth_method='client_secret_post')
        client.trust_env = False
        client.verify = app.config['C03_CA_FILE'] or True
        return client

    def signed_admin():
        user_id, _ = identity()
        if g.c03_user.get('is_admin') is not True:
            raise BoundaryError('SITE_ADMIN_REQUIRED', 403)
        return user_id

    @app.get(LOGIN)
    def site_admin_login():
        user_id = signed_admin()
        if request.args:
            raise BoundaryError('INVALID_REQUEST', 400)
        stamp = now()
        db.session.execute(delete(Attempt).where(Attempt.expires <= stamp))
        if db.session.scalar(select(func.count()).select_from(Attempt)) >= 120:
            db.session.rollback()
            raise BoundaryError('LOGIN_RATE_LIMITED', 429)
        verifier = secrets.token_urlsafe(48)
        binding = secrets.token_urlsafe(32)
        with oauth() as client:
            location, state = client.create_authorization_url(
                origin + '/login/oauth/authorize', code_verifier=verifier)
        db.session.add(Attempt(id=digest(state), binding=digest(binding),
                               verifier=app.extensions['c03_cipher'].encrypt(verifier.encode()),
                               expires=stamp + 300, used=False))
        db.session.commit()
        session['admin_oauth'] = {'binding': binding, 'state': state, 'user_id': user_id}
        return app.redirect(location)

    @app.get(CALLBACK)
    def site_admin_callback():
        user_id = signed_admin()
        if (request.base_url != callback or not {'state', 'code'} <= set(request.args) <= {'state', 'code', 'scope'}
                or any(len(request.args.getlist(key)) != 1 or not 0 < len(value) <= 4096
                       for key, value in request.args.items())):
            raise BoundaryError('CALLBACK_REJECTED', 400)
        pending = session.pop('admin_oauth', None)
        state = request.args['state']
        if not pending or user_id != pending['user_id'] or not compare_digest(state.encode(), pending['state'].encode()):
            raise BoundaryError('STATE_REJECTED', 400)
        attempt = db.session.get(Attempt, digest(state))
        if attempt is None or attempt.binding != digest(pending['binding']) or attempt.expires <= now():
            raise BoundaryError('STATE_REJECTED', 400)
        claimed = db.session.execute(update(Attempt).where(Attempt.id == attempt.id, Attempt.used.is_(False),
                                                           Attempt.expires > now()).values(used=True))
        db.session.commit()
        if claimed.rowcount != 1:
            raise BoundaryError('AUTHORIZATION_REJECTED', 400)
        try:
            verifier = app.extensions['c03_cipher'].decrypt(attempt.verifier).decode()
            with oauth(state) as client:
                token = client.fetch_token(origin + '/login/oauth/access_token', authorization_response=request.url,
                                           code_verifier=verifier, timeout=(3, 8), allow_redirects=False)
            access = token['access_token']
            if (not isinstance(access, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', access)
                    or token.get('token_type', '').lower() != 'bearer'
                    or set(token.get('scope', SCOPES).split()) != set(SCOPES.split())):
                raise ValueError()
            user = upstream(access).get('/user')
            ttl = min(900, int(token['expires_in']))
            if user['id'] != user_id or user.get('is_admin') is not True or ttl <= 0:
                raise ValueError()
        except Exception as exc:
            app.logger.warning('Site admin OAuth rejected: %s', type(exc).__name__)
            raise BoundaryError('SITE_ADMIN_OAUTH_FAILED', 401) from None
        current = session.get('site_admin_grant')
        if current:
            db.session.execute(delete(Grant).where(Grant.id == current, Grant.user_id == user_id,
                                                  Grant.instance_digest == instance))
        grant = Grant(id=secrets.token_urlsafe(32), user_id=user_id, instance_digest=instance,
                      token=app.extensions['c03_cipher'].encrypt(access.encode()), expires=now() + ttl)
        db.session.add(grant)
        db.session.commit()
        session['site_admin_grant'] = grant.id
        return app.redirect(app.config['C03_PUBLIC_ORIGIN'] + '/chat/')


def bind_site_admin(app, user, client):
    instance = app.extensions.get('chat_site_admin_instance')
    client.site_admin_actor = user if user.get('is_admin') else None
    client.site_admin_enabled = bool(instance)
    client.site_admin_grant = None
    if not (client.site_admin_actor and instance and session.get('site_admin_grant')):
        return
    grant = db.session.get(Grant, session['site_admin_grant'])
    if grant is None or grant.user_id != user['id'] or grant.instance_digest != instance or grant.expires <= now():
        return
    try:
        token = app.extensions['c03_cipher'].decrypt(grant.token).decode()
    except (InvalidToken, UnicodeError):
        return
    client.site_admin_grant = upstream(token), grant.expires


def validate_site_admin_action(action):
    if 'login' in action:
        segment(action['login'])
    for field in ('administrator', 'prohibit_login'):
        if field in action and type(action[field]) is not bool:
            raise ValueError('site admin options require boolean values')


def actor_client(client):
    actor = getattr(client, 'site_admin_actor', None)
    if not actor or actor.get('is_admin') is not True:
        raise BoundaryError('SITE_ADMIN_REQUIRED', 403)
    if not client.site_admin_enabled:
        raise BoundaryError('SITE_ADMIN_UNCONFIGURED', 503)
    grant = client.site_admin_grant
    if not grant or grant[1] <= now():
        raise BoundaryError('SITE_ADMIN_AUTH_REQUIRED', 403)
    elevated = grant[0]
    user = elevated.get('/user')
    if not isinstance(user, dict) or user.get('id') != actor['id'] or user.get('is_admin') is not True:
        raise BoundaryError('SITE_ADMIN_REQUIRED', 403)
    return elevated


def site_user(row):
    if not isinstance(row, dict) or type(row.get('id')) is not int or row['id'] <= 0:
        raise BoundaryError('SITE_ADMIN_INVALID_RESPONSE', 502)
    return {'id': row['id'], 'login': segment(row['login']), 'active': row.get('active'),
            'prohibit_login': row.get('prohibit_login'), 'is_admin': row.get('is_admin')}


def site_user_state(client, login):
    return client.get('/users/' + segment(login))


def read_site_admin(client, action):
    elevated = actor_client(client)
    if action['type'] == 'get_site_user':
        return [site_user(site_user_state(elevated, action['login']))]
    page = action.get('page', 1)
    users = elevated.get('/admin/users', page=page, limit=20)
    if not isinstance(users, list) or len(users) > 20:
        raise BoundaryError('SITE_ADMIN_INVALID_RESPONSE', 502)
    return [site_user(user) for user in users]


def prepare_site_admin(client, action):
    elevated = actor_client(client)
    row = site_user_state(elevated, action['login'])
    before = site_user(row)
    if before['id'] == client.site_admin_actor['id']:
        raise BoundaryError('SITE_ADMIN_SELF_CHANGE', 403)
    if type(row.get('source_id')) is not int or not isinstance(row.get('login_name'), str):
        raise BoundaryError('SITE_ADMIN_INVALID_RESPONSE', 502)
    return {**before, 'source_id': row['source_id'], 'login_name': row['login_name']}


def write_site_admin(client, action, expected):
    elevated = actor_client(client)
    target = '/admin/users/' + segment(expected['login'])
    if action['type'] == 'set_site_user_role':
        field, outgoing, value = 'is_admin', 'admin', action['administrator']
    else:
        field = outgoing = 'prohibit_login'
        value = action[field]
    try:
        elevated.api_json('PATCH', target, payload={outgoing: value, 'source_id': expected['source_id'],
                                                     'login_name': expected['login_name']})
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422, 429):
            raise
    try:
        confirmed = site_user(site_user_state(elevated, expected['login']))
    except GiteaError:
        confirmed = {}
    if confirmed.get(field) is not value or confirmed.get('id') != expected['id']:
        raise BoundaryError('SITE_ADMIN_UNVERIFIED', 503)
    return confirmed
