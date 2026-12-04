"""Fixed-origin OAuth, opaque server sessions, and uncached object authorization."""
from datetime import timedelta
from dataclasses import dataclass
import hashlib
import hmac
import os
import re
import secrets
import time
from pathlib import Path
from cachelib import FileSystemCache
from requests.exceptions import RequestException
from typing import Callable
from urllib.parse import urlsplit

from authlib.integrations.requests_client import OAuth2Session
from cryptography.fernet import Fernet, InvalidToken
from flask import Flask, abort, current_app, g, jsonify, request, session
from flask_session import Session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import delete, func, select, update, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.schema import CreateSchema
from werkzeug.exceptions import HTTPException

from luojia_gitea.client import Client, GiteaError, UrllibTransport, validate_base

db = SQLAlchemy()
PREFIX = '/platform/api/v1'
SCOPES = 'read:user read:repository'


@dataclass(frozen=True)
class AuthMount:
    login: str = PREFIX + '/auth/login'
    callback: str = PREFIX + '/auth/callback'
    logout: str = PREFIX + '/auth/logout'
    landing: str = PREFIX + '/session'
    scopes: str = SCOPES
    client_class: type = Client
    expose_c03_api: bool = True
    dedicated_db_prefix: str = 'luojia_c03'
    database_schema: str | None = None
    ordinary_only: bool = False
    internal_auth: Callable[[], bool] | None = None


class Grant(db.Model):
    __tablename__ = 'c03_grants'
    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.BigInteger, nullable=False)
    instance_digest = db.Column(db.String(64), nullable=False)
    token = db.Column(db.LargeBinary, nullable=False)
    expires = db.Column(db.BigInteger, nullable=False, index=True)


class Attempt(db.Model):
    __tablename__ = 'c03_oauth_attempts'
    id = db.Column(db.String(64), primary_key=True)
    binding = db.Column(db.String(64), nullable=False)
    verifier = db.Column(db.LargeBinary, nullable=False)
    expires = db.Column(db.BigInteger, nullable=False, index=True)
    used = db.Column(db.Boolean, nullable=False, default=False)


class Revision(db.Model):
    __tablename__ = 'c03_schema_revision'
    id = db.Column(db.Integer, primary_key=True)


class BoundaryError(Exception):
    def __init__(self, code, status):
        self.code, self.status = code, status
        super().__init__(code)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def now():
    return int(time.time())


def invalidate():
    identifier = session.get('grant_id')
    if identifier:
        db.session.execute(delete(Grant).where(Grant.id == identifier))
        db.session.commit()
    session.clear()


def upstream(token):
    app = current_app
    transport = app.config.get('C03_TRANSPORT') or UrllibTransport(app.config['C03_CA_FILE'])

    def bearer(method, url, headers, body, timeout, max_bytes):
        headers = dict(headers)
        if 'Authorization' in headers:
            headers['Authorization'] = 'Bearer ' + token
        return transport(method, url, headers, body, timeout, max_bytes)

    client_class = app.extensions['c03_auth_mount'].client_class
    return client_class(app.config['C03_GITEA_ORIGIN'] + '/api/v1', lambda: token,
                        transport=bearer, retries=0, timeout=5,
                        allow_http_loopback=app.config['C03_ALLOW_HTTP_LOOPBACK'])


def identity():
    if hasattr(g, 'c03_identity'):
        return g.c03_identity
    grant = db.session.get(Grant, session.get('grant_id', ''))
    expected_instance = digest(current_app.config['C03_GITEA_ORIGIN'] + '|' + current_app.config['C03_CLIENT_ID'])
    if grant is None or grant.expires <= now() or grant.instance_digest != expected_instance:
        invalidate()
        raise BoundaryError('UNAUTHENTICATED', 401)
    try:
        token = current_app.extensions['c03_cipher'].decrypt(grant.token).decode()
        client = upstream(token)
        user = client.get('/user')
        if not isinstance(user, dict) or type(user.get('id')) is not int or user['id'] != grant.user_id:
            invalidate()
            raise BoundaryError('UNAUTHENTICATED', 401)
        if current_app.extensions['c03_auth_mount'].ordinary_only and user.get('is_admin') is not False:
            invalidate()
            raise BoundaryError('ORDINARY_ACCOUNT_REQUIRED', 403)
    except InvalidToken:
        invalidate()
        raise BoundaryError('UNAUTHENTICATED', 401) from None
    except GiteaError as exc:
        if exc.status in (401, 403):
            invalidate()
            raise BoundaryError('UNAUTHENTICATED', 401) from None
        raise BoundaryError('IDENTITY_UNAVAILABLE', 503) from None
    client.grant_expires = grant.expires
    g.c03_identity = (user['id'], client)
    g.c03_user = user
    return g.c03_identity


def require_repository(repository_id, *, write=False):
    """C04+ call this on EVERY read/write; never trust a browser's repo owner/role."""
    if type(repository_id) is not int or not 0 < repository_id < 2**63:
        raise BoundaryError('NOT_FOUND', 404)
    _, client = identity()
    try:
        repo = client.get('/repositories/' + str(repository_id))
    except GiteaError as exc:
        if exc.status in (403, 404):
            raise BoundaryError('NOT_FOUND', 404) from None
        if exc.status == 401:
            invalidate()
            raise BoundaryError('UNAUTHENTICATED', 401) from None
        raise BoundaryError('AUTHORIZATION_UNAVAILABLE', 503) from None
    permissions = repo.get('permissions', {}) if isinstance(repo, dict) else {}
    if (not isinstance(repo, dict) or type(repo.get('id')) is not int or repo.get('id') != repository_id or not isinstance(permissions, dict) or permissions.get('pull') is not True
            or (write and permissions.get('push') is not True)):
        raise BoundaryError('NOT_FOUND', 404)
    return {'repository_id': repository_id,
            'permissions': {p: permissions.get(p) is True for p in ('pull', 'push', 'admin')}}


def create_app(config=None, *, mount=AuthMount()):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get('C03_SECRET_KEY'),
        SQLALCHEMY_DATABASE_URI=os.environ.get('C03_DATABASE_URL'),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        C03_TOKEN_KEY=os.environ.get('C03_TOKEN_KEY'),
        C03_PUBLIC_ORIGIN=os.environ.get('C03_PUBLIC_ORIGIN'),
        C03_GITEA_ORIGIN=os.environ.get('C03_GITEA_ORIGIN'),
        C03_CLIENT_ID=os.environ.get('C03_CLIENT_ID'),
        C03_CLIENT_SECRET=os.environ.get('C03_CLIENT_SECRET'),
        C03_CA_FILE=os.environ.get('C03_CA_FILE'),
        C03_ALLOW_HTTP_LOOPBACK=False,
        SESSION_TYPE='cachelib', C03_SESSION_DIR=os.environ.get('C03_SESSION_DIR'),
        SESSION_COOKIE_NAME='__Host-c03', SESSION_COOKIE_SECURE=True,
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_PATH='/',
        SESSION_PERMANENT=True, PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        SESSION_REFRESH_EACH_REQUEST=False, MAX_CONTENT_LENGTH=8192,
        C03_CONTENT_SECURITY_POLICY="default-src 'none'; frame-ancestors 'none'",
    )
    if config:
        app.config.update(config)
    app.extensions['c03_auth_mount'] = mount
    if not app.config['SECRET_KEY'] or len(app.config['SECRET_KEY']) < 32:
        raise ValueError('C03_SECRET_KEY must contain at least 32 random characters')
    for key in ('C03_PUBLIC_ORIGIN', 'C03_GITEA_ORIGIN'):
        value = app.config[key]
        validate_base((value or '') + '/api/v1', app.config['C03_ALLOW_HTTP_LOOPBACK'])
        if urlsplit(value).path:
            raise ValueError('C03 origins must not contain paths')
    if not app.config['C03_CLIENT_ID'] or not app.config['C03_CLIENT_SECRET']:
        raise ValueError('OAuth confidential client configuration required')
    uri = app.config['SQLALCHEMY_DATABASE_URI'] or ''
    if not (uri.startswith('postgresql+psycopg://') or
            (app.config.get('TESTING') and uri.startswith('sqlite:'))):
        raise ValueError('Independent PostgreSQL database required (SQLite is test-only)')
    if uri.startswith('postgresql+psycopg://'):
        parsed = make_url(uri)
        if (not parsed.username or not parsed.password or
                not (parsed.username == 'integration' or parsed.username.startswith(mount.dedicated_db_prefix)) or
                not (parsed.database == 'integration' or (parsed.database or '').startswith(mount.dedicated_db_prefix))):
            raise ValueError('Dedicated integration database and role required')
        app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_pre_ping': True, 'connect_args': {'connect_timeout': 5}}
        if mount.database_schema:
            app.config['SQLALCHEMY_ENGINE_OPTIONS']['execution_options'] = {
                'schema_translate_map': {None: mount.database_schema},
            }
    app.extensions['c03_cipher'] = Fernet(app.config['C03_TOKEN_KEY'])
    app.config['TRUSTED_HOSTS'] = [urlsplit(app.config['C03_PUBLIC_ORIGIN']).hostname]
    db.init_app(app)
    folder = Path(app.config['C03_SESSION_DIR'] or '')
    if not app.config['C03_SESSION_DIR'] or not folder.is_absolute():
        raise ValueError('Absolute private C03_SESSION_DIR required')
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.is_symlink() or folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077:
        raise ValueError('C03_SESSION_DIR must be owned by service user and mode 0700')
    app.config['SESSION_CACHELIB'] = FileSystemCache(str(folder), threshold=1000, mode=0o600)
    Session(app)
    callback = app.config['C03_PUBLIC_ORIGIN'] + mount.callback

    def oauth(state=None):
        client = OAuth2Session(app.config['C03_CLIENT_ID'], app.config['C03_CLIENT_SECRET'],
                               scope=mount.scopes, redirect_uri=callback, state=state,
                               code_challenge_method='S256', token_endpoint_auth_method='client_secret_post')
        client.trust_env = False
        client.verify = app.config['C03_CA_FILE'] or True
        return client

    @app.before_request
    def boundary():
        g.request_id = secrets.token_hex(12)
        if request.host != urlsplit(app.config['C03_PUBLIC_ORIGIN']).netloc:
            raise BoundaryError('INVALID_ORIGIN', 400)
        if not request.is_secure and not app.config['C03_ALLOW_HTTP_LOOPBACK']:
            raise BoundaryError('HTTPS_REQUIRED', 400)
        if any(k.lower().startswith(('x-user', 'x-auth', 'x-remote-user')) or k.lower() == 'remote-user'
               for k in request.headers.keys()):
            raise BoundaryError('UNTRUSTED_IDENTITY_HEADER', 400)
        if mount.internal_auth is not None and mount.internal_auth():
            return
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            if request.path == mount.logout:
                # Revocation must remain available during an identity-provider outage.
                grant = db.session.get(Grant, session.get('grant_id', ''))
                if grant is None:
                    raise BoundaryError('UNAUTHENTICATED', 401)
            else:
                identity()
            expected = session.get('csrf')
            supplied = request.headers.get('X-CSRF-Token', '')
            if (request.headers.get('Origin') != app.config['C03_PUBLIC_ORIGIN'] or
                    not expected or not hmac.compare_digest(expected.encode(), supplied.encode())):
                raise BoundaryError('CSRF_REJECTED', 403)

    @app.after_request
    def headers(response):
        policy = app.config.get('C03_CONTENT_SECURITY_POLICY_BY_ENDPOINT', {}).get(
            request.endpoint, app.config['C03_CONTENT_SECURITY_POLICY'])
        response.headers.update({'Cache-Control': 'no-store', 'Pragma': 'no-cache',
                                 'Referrer-Policy': 'no-referrer', 'X-Content-Type-Options': 'nosniff',
                                 'Content-Security-Policy': policy,
                                 'Strict-Transport-Security': 'max-age=31536000'})
        return response

    @app.errorhandler(BoundaryError)
    def safe_error(exc):
        return jsonify(error={'code': exc.code, 'request_id': getattr(g, 'request_id', '')}), exc.status

    @app.errorhandler(SQLAlchemyError)
    def database_error(exc):
        db.session.rollback()
        return safe_error(BoundaryError('STORAGE_UNAVAILABLE', 503))

    @app.errorhandler(HTTPException)
    def http_error(exc):
        return safe_error(BoundaryError('INVALID_REQUEST', exc.code))

    @app.errorhandler(Exception)
    def unexpected_error(exc):
        return safe_error(BoundaryError('INTERNAL_ERROR', 500))

    def health():
        return jsonify(status='alive')

    def readiness():
        if db.session.get(Revision, 1) is None:
            raise BoundaryError('MIGRATION_REQUIRED', 503)
        # Identity dependency must be live; no cached success and no privileged token.
        try:
            version = upstream(None).get('/version')
        except GiteaError:
            raise BoundaryError('IDENTITY_UNAVAILABLE', 503) from None
        if not isinstance(version, dict) or not isinstance(version.get('version'), str) or not version['version'].strip():
            raise BoundaryError('IDENTITY_UNAVAILABLE', 503)
        return jsonify(status='ready')

    @app.get(mount.login)
    def login():
        if request.args:
            raise BoundaryError('INVALID_REQUEST', 400)
        stamp = now()
        db.session.execute(delete(Attempt).where(Attempt.expires <= stamp))
        if db.session.scalar(select(func.count()).select_from(Attempt)) >= 120:
            db.session.rollback()
            raise BoundaryError('LOGIN_RATE_LIMITED', 429)
        # Clear prior login and rotate SID; keep a nonempty session for Flask-Session regeneration.
        invalidate()
        session['binding'] = secrets.token_urlsafe(32)
        app.session_interface.regenerate(session)
        verifier = secrets.token_urlsafe(48)
        with oauth() as client:
            location, state = client.create_authorization_url(
                app.config['C03_GITEA_ORIGIN'] + '/login/oauth/authorize', code_verifier=verifier)
        db.session.add(Attempt(id=digest(state), binding=digest(session['binding']),
                               verifier=app.extensions['c03_cipher'].encrypt(verifier.encode()),
                               expires=stamp + 300, used=False))
        db.session.commit()
        session['oauth_state'] = state
        return app.redirect(location)

    @app.get(mount.callback)
    def authorize():
        if request.base_url != callback:
            raise BoundaryError('CALLBACK_REJECTED', 400)
        if (set(request.args) - {'state', 'code', 'scope', 'error', 'error_description', 'error_uri'}
                or any(len(request.args.getlist(k)) != 1 for k in request.args)
                or any(len(v) > 4096 for v in request.args.values())):
            raise BoundaryError('CALLBACK_REJECTED', 400)
        expected = session.pop('oauth_state', '')
        state = request.args.get('state', '')
        if not expected or not hmac.compare_digest(state.encode(), expected.encode()):
            raise BoundaryError('STATE_REJECTED', 400)
        attempt = db.session.get(Attempt, digest(state))
        if (attempt is None or attempt.expires <= now() or attempt.used or
                attempt.binding != digest(session.get('binding', ''))):
            raise BoundaryError('STATE_REJECTED', 400)
        consumed = db.session.execute(update(Attempt).where(Attempt.id == attempt.id,
            Attempt.used.is_(False), Attempt.expires > now()).values(used=True))
        db.session.commit()
        if consumed.rowcount != 1 or request.args.get('error') or not request.args.get('code'):
            raise BoundaryError('AUTHORIZATION_REJECTED', 400)
        stage = 'exchange'
        try:
            verifier = app.extensions['c03_cipher'].decrypt(attempt.verifier).decode()
            with oauth(state) as client:
                token = client.fetch_token(app.config['C03_GITEA_ORIGIN'] + '/login/oauth/access_token',
                    authorization_response=request.url, code_verifier=verifier,
                    timeout=(3, 8), allow_redirects=False)
            stage = 'token-format'
            access = token['access_token']
            if not isinstance(access, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', access):
                raise ValueError()
            if token.get('token_type', '').lower() != 'bearer':
                raise ValueError()
            # Exact narrow scopes; Gitea's legacy OIDC/default scopes can grant broad access.
            stage = 'token-scope'
            # RFC6749 section5.1: omitted scope means identical to the requested scope.
            if set(token.get('scope', mount.scopes).split()) != set(mount.scopes.split()):
                raise ValueError()
            stage = 'principal'
            user = upstream(access).get('/user')
            if type(user.get('id')) is not int or user['id'] <= 0:
                raise ValueError()
            stage = 'expiry'
            ttl = min(1800, int(token['expires_in']))
            if ttl <= 0:
                raise ValueError()
        except Exception as exc:
            app.logger.warning('C03 OAuth rejected: stage=%s type=%s', stage, type(exc).__name__)
            session.clear()
            if (isinstance(exc, RequestException) or
                    (isinstance(exc, GiteaError) and exc.status not in (401, 403))):
                raise BoundaryError('IDENTITY_UNAVAILABLE', 503) from None
            raise BoundaryError('OAUTH_FAILED', 401) from None
        if mount.ordinary_only and user.get('is_admin') is not False:
            session.clear()
            raise BoundaryError('ORDINARY_ACCOUNT_REQUIRED', 403)
        session.clear()
        session['authenticated'] = True
        app.session_interface.regenerate(session)
        grant = Grant(id=secrets.token_urlsafe(32), user_id=user['id'],
                      instance_digest=digest(app.config['C03_GITEA_ORIGIN'] + '|' + app.config['C03_CLIENT_ID']),
                      token=app.extensions['c03_cipher'].encrypt(access.encode()), expires=now() + ttl)
        db.session.add(grant)
        db.session.commit()
        session['grant_id'] = grant.id
        session['csrf'] = secrets.token_urlsafe(32)
        return app.redirect(app.config['C03_PUBLIC_ORIGIN'] + mount.landing)

    def whoami():
        user_id, _ = identity()
        return jsonify(user_id=user_id, csrf_token=session['csrf'])

    @app.post(mount.logout)
    def logout():
        invalidate()
        return '', 204

    def access(repository_id):
        return jsonify(require_repository(repository_id))

    if mount.expose_c03_api:
        app.get(PREFIX + '/health')(health)
        app.get(PREFIX + '/readiness')(readiness)
        app.get(PREFIX + '/session')(whoami)
        app.get(PREFIX + '/repositories/<int:repository_id>/access')(access)

    @app.cli.command('init-db')
    def init_db():
        """Idempotent v1 bootstrap in an EMPTY, independent integration database."""
        if db.engine.dialect.name == 'postgresql':
            role = db.session.execute(text('SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication FROM pg_roles WHERE rolname=current_user')).one()
            if any(role):
                raise ValueError('Integration role must not have elevated PostgreSQL privileges')
            if mount.database_schema:
                db.session.execute(CreateSchema(mount.database_schema, if_not_exists=True))
                db.session.commit()
        db.create_all()
        if any(row.id != 1 for row in db.session.scalars(select(Revision))):
            raise ValueError('Unsupported C03 schema revision; refuse implicit downgrade')
        if db.session.get(Revision, 1) is None:
            db.session.add(Revision(id=1))
            db.session.commit()
        print('C03 schema v1 ready')

    @app.cli.command('purge-expired')
    def purge_expired():
        db.session.execute(delete(Grant).where(Grant.expires <= now()))
        db.session.execute(delete(Attempt).where(Attempt.expires <= now()))
        db.session.commit()
        print('Expired C03 credentials and sessions removed')

    return app
