"""OAuth-backed HTTP adapter for the LuoJia ONLYOFFICE workflow."""
from datetime import timedelta
import html
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import time
from urllib.parse import quote, urlencode, urlsplit

from authlib.integrations.requests_client import OAuth2Session
from cachelib import FileSystemCache
from cryptography.fernet import Fernet, InvalidToken
from flask import Flask, Response, g, jsonify, redirect, request, session
from flask_session import Session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import delete, func, inspect, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import deferred
from werkzeug.middleware.proxy_fix import ProxyFix

from luojia_gitea.client import Client, GiteaError, UrllibTransport, validate_base
from .adapters import DocumentServerAdapter, GiteaOfficeAdapter
from .core import (CallbackAction, OfficeBoundaryError, inspect_callback,
                   capability_url, file_extension, safe_branch, safe_file_path,
                   validate_storage_origin, verify_jwt)
from .workflow import EditSession, open_document, save_document


PAGE_STYLES = ('<link rel="stylesheet" href="/assets/css/luojia-ui.css?v=1">'
               '<link rel="stylesheet" href="/assets/css/ark-pixel.css?v=2">'
               '<link rel="stylesheet" href="/assets/css/luojia-assistant.css?v=6">')


def assistant_markup(repository_id, nonce):
    context = (f' data-assistant-repository-id="{repository_id}"'
               if type(repository_id) is int and 0 < repository_id < 2**53 else '')
    return (f'<div data-luojia-assistant{context}></div>'
            f'<script nonce="{nonce}" src="/assets/js/luojia-assistant.js?v=5" defer></script>')


db = SQLAlchemy()
PREFIX = '/platform/api/v1/office'
SCOPES = 'read:user write:repository'
SAVE_TIMEOUT = 75


class Grant(db.Model):
    __tablename__ = 'office_grants'
    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.BigInteger, nullable=False)
    user_name = db.Column(db.String(128), nullable=False)
    instance_digest = db.Column(db.String(64), nullable=False)
    token = db.Column(db.LargeBinary, nullable=False)
    expires = db.Column(db.BigInteger, nullable=False, index=True)


class Attempt(db.Model):
    __tablename__ = 'office_oauth_attempts'
    id = db.Column(db.String(64), primary_key=True)
    binding = db.Column(db.String(64), nullable=False)
    verifier = db.Column(db.LargeBinary, nullable=False)
    expires = db.Column(db.BigInteger, nullable=False, index=True)
    used = db.Column(db.Boolean, nullable=False, default=False)


class Edit(db.Model):
    __tablename__ = 'office_edits'
    id = db.Column(db.String(128), primary_key=True)
    grant_id = db.Column(db.String(64), nullable=False, index=True)
    user_id = db.Column(db.BigInteger, nullable=False)
    repository_id = db.Column(db.BigInteger, nullable=False)
    branch = db.Column(db.String(255), nullable=False)
    path = db.Column(db.String(1024), nullable=False)
    opened_blob_sha = db.Column(db.String(64), nullable=False)
    current_blob_sha = db.Column(db.String(64), nullable=False)
    document_key = db.Column(db.String(64), nullable=False)
    capability_digest = db.Column(db.String(64), nullable=False)
    editable = db.Column(db.Boolean, nullable=False)
    expires = db.Column(db.BigInteger, nullable=False, index=True)
    last_event_digest = db.Column(db.String(64))
    closed = db.Column(db.Boolean, nullable=False, default=False)


class Draft(db.Model):
    __tablename__ = 'office_drafts'
    edit_id = db.Column(db.String(128), db.ForeignKey('office_edits.id', ondelete='CASCADE'),
                        primary_key=True)
    pending_id = db.Column(db.String(64))
    pending_until = db.Column(db.BigInteger, nullable=False, default=0)
    snapshot_id = db.Column(db.String(64))
    content = deferred(db.Column(db.LargeBinary))
    committed_id = db.Column(db.String(64))


class Revision(db.Model):
    __tablename__ = 'office_schema_revision'
    id = db.Column(db.Integer, primary_key=True)


class BoundaryError(Exception):
    def __init__(self, code, status):
        self.code, self.status = code, status
        super().__init__(code)


def now():
    return int(time.time())


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def _origin(value, label):
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except (TypeError, ValueError):
        raise ValueError(label) from None
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.path or parsed.query or parsed.fragment or port == 0):
        raise ValueError(label)
    return value.rstrip('/')


def _pending(args):
    keys = set(args)
    if (keys not in ({'repository_id', 'branch', 'path'},
                     {'owner', 'repo', 'branch', 'path'})
            or any(len(args.getlist(key)) != 1 for key in args)):
        raise BoundaryError('INVALID_REQUEST', 400)
    # Full branch/path validation occurs in open_document before any Gitea write.
    branch, path = args['branch'], args['path']
    if not isinstance(branch, str) or not isinstance(path, str) or len(branch) > 255 or len(path.encode()) > 1024:
        raise BoundaryError('INVALID_REQUEST', 400)
    if 'repository_id' in keys:
        try:
            repository_id = int(args['repository_id'])
        except (TypeError, ValueError):
            raise BoundaryError('INVALID_REQUEST', 400) from None
        if not 0 < repository_id < 2**63:
            raise BoundaryError('INVALID_REQUEST', 400)
        return {'repository_id': repository_id, 'branch': branch, 'path': path}
    owner, repo = args['owner'], args['repo']
    if (not isinstance(owner, str) or not isinstance(repo, str)
            or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', owner)
            or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', repo)
            or owner in ('.', '..', '-') or repo in ('.', '..', '-')
            or '..' in owner or '..' in repo):
        raise BoundaryError('INVALID_REQUEST', 400)
    return {'owner': owner, 'repo': repo, 'branch': branch, 'path': path}


def _editor_pending(args):
    if len(args.getlist('embed')) > 1 or args.get('embed') not in (None, '1'):
        raise BoundaryError('INVALID_REQUEST', 400)
    values = args.copy()
    embedded = values.pop('embed', None) == '1'
    return _pending(values), embedded


def _lfs_pending(args):
    if (set(args) != {'owner', 'repo', 'branch', 'directory'}
            or any(len(args.getlist(key)) != 1 for key in args)):
        raise BoundaryError('INVALID_REQUEST', 400)
    owner, repo = args['owner'], args['repo']
    if (not isinstance(owner, str) or not isinstance(repo, str)
            or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', owner)
            or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', repo)
            or owner in ('.', '..', '-') or repo in ('.', '..', '-')
            or '..' in owner or '..' in repo):
        raise BoundaryError('INVALID_REQUEST', 400)
    branch = safe_branch(args['branch'])
    directory = args['directory'].strip('/')
    if directory:
        safe_file_path(directory + '/upload.docx')
    return {'owner': owner, 'repo': repo, 'branch': branch, 'directory': directory}


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get('OFFICE_SECRET_KEY'),
        SQLALCHEMY_DATABASE_URI=os.environ.get('OFFICE_DATABASE_URL'),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        OFFICE_TOKEN_KEY=os.environ.get('OFFICE_TOKEN_KEY'),
        OFFICE_PUBLIC_ORIGIN=os.environ.get('OFFICE_PUBLIC_ORIGIN'),
        OFFICE_GITEA_ORIGIN=os.environ.get('OFFICE_GITEA_ORIGIN'),
        OFFICE_DOCUMENT_SERVER_ORIGIN=os.environ.get('OFFICE_DOCUMENT_SERVER_ORIGIN'),
        OFFICE_DOCUMENT_STORAGE_ORIGIN=os.environ.get('OFFICE_DOCUMENT_STORAGE_ORIGIN'),
        OFFICE_DOCUMENT_JWT_SECRET=os.environ.get('OFFICE_DOCUMENT_JWT_SECRET'),
        OFFICE_CLIENT_ID=os.environ.get('OFFICE_CLIENT_ID'),
        OFFICE_CLIENT_SECRET=os.environ.get('OFFICE_CLIENT_SECRET'),
        OFFICE_CA_FILE=os.environ.get('OFFICE_CA_FILE'),
        OFFICE_DOCUMENT_CA_FILE=os.environ.get('OFFICE_DOCUMENT_CA_FILE'),
        OFFICE_TRUSTED_PROXY=os.environ.get('OFFICE_TRUSTED_PROXY', '0') == '1',
        OFFICE_SESSION_DIR=os.environ.get('OFFICE_SESSION_DIR'),
        OFFICE_MAX_FILE_BYTES=100_000_000,
        SESSION_TYPE='cachelib', SESSION_COOKIE_NAME='__Host-luojia-office',
        SESSION_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_PATH='/',
        SESSION_PERMANENT=True, PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        SESSION_REFRESH_EACH_REQUEST=False, MAX_CONTENT_LENGTH=101 * 1000 * 1000,
    )
    if config:
        app.config.update(config)
    if type(app.config['OFFICE_TRUSTED_PROXY']) is not bool:
        raise ValueError('OFFICE_TRUSTED_PROXY must be boolean')
    file_limit = app.config['OFFICE_MAX_FILE_BYTES']
    if type(file_limit) is not int or not 0 < file_limit <= 100_000_000:
        raise ValueError('OFFICE_MAX_FILE_BYTES must be at most 100 MB')
    if app.config['OFFICE_TRUSTED_PROXY']:
        # The HTTP listener must then be reachable only from the one Caddy
        # instance on a dedicated internal Docker network.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    if not app.config['SECRET_KEY'] or len(app.config['SECRET_KEY']) < 32:
        raise ValueError('OFFICE_SECRET_KEY must contain at least 32 random characters')
    public = _origin(app.config['OFFICE_PUBLIC_ORIGIN'], 'invalid public origin')
    gitea_origin = _origin(app.config['OFFICE_GITEA_ORIGIN'], 'invalid Gitea origin')
    document_origin = _origin(app.config['OFFICE_DOCUMENT_SERVER_ORIGIN'], 'invalid document origin')
    storage_origin = validate_storage_origin(
        app.config['OFFICE_DOCUMENT_STORAGE_ORIGIN'] or public)
    validate_base(gitea_origin + '/api/v1')
    if not app.config['OFFICE_CLIENT_ID'] or not app.config['OFFICE_CLIENT_SECRET']:
        raise ValueError('OAuth confidential client configuration required')
    jwt_secret = (app.config['OFFICE_DOCUMENT_JWT_SECRET'] or '').encode()
    if len(jwt_secret) < 32:
        raise ValueError('OFFICE_DOCUMENT_JWT_SECRET must contain at least 32 bytes')
    uri = app.config['SQLALCHEMY_DATABASE_URI'] or ''
    if not (uri.startswith('postgresql+psycopg://') or
            (app.config.get('TESTING') and uri.startswith('sqlite:'))):
        raise ValueError('Integration PostgreSQL required (SQLite is test-only)')
    if uri.startswith('postgresql+psycopg://'):
        parsed = make_url(uri)
        if (not parsed.username or not parsed.password or parsed.username != 'integration'
                or parsed.database != 'integration'):
            raise ValueError('Existing integration database and role required')
        app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
            'pool_pre_ping': True, 'connect_args': {'connect_timeout': 5}}
    app.extensions['office_cipher'] = Fernet(app.config['OFFICE_TOKEN_KEY'])
    app.config['TRUSTED_HOSTS'] = [urlsplit(public).hostname]
    db.init_app(app)
    folder = Path(app.config['OFFICE_SESSION_DIR'] or '')
    if not app.config['OFFICE_SESSION_DIR'] or not folder.is_absolute():
        raise ValueError('Absolute private OFFICE_SESSION_DIR required')
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.is_symlink() or folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077:
        raise ValueError('OFFICE_SESSION_DIR must be owned by service user and mode 0700')
    app.config['SESSION_CACHELIB'] = FileSystemCache(str(folder), threshold=1000, mode=0o600)
    Session(app)
    oauth_callback = public + PREFIX + '/auth/callback'

    def oauth(state=None):
        client = OAuth2Session(app.config['OFFICE_CLIENT_ID'], app.config['OFFICE_CLIENT_SECRET'],
            scope=SCOPES, redirect_uri=oauth_callback, state=state,
            code_challenge_method='S256', token_endpoint_auth_method='client_secret_post')
        client.trust_env = False
        client.verify = app.config['OFFICE_CA_FILE'] or True
        return client

    def identity_client(token):
        transport = app.config.get('OFFICE_IDENTITY_TRANSPORT') or UrllibTransport(app.config['OFFICE_CA_FILE'])
        def bearer(method, url, headers, body, timeout, max_bytes):
            headers = dict(headers)
            if 'Authorization' in headers:
                headers['Authorization'] = 'Bearer ' + token
            return transport(method, url, headers, body, timeout, max_bytes)
        return Client(gitea_origin + '/api/v1', lambda: token, transport=bearer,
                      retries=0, timeout=5)

    def invalidate(*, keep_pending=False):
        pending = session.get('pending') if keep_pending else None
        pending_embed = session.get('pending_embed') if keep_pending else None
        lfs_pending = session.get('lfs_pending') if keep_pending else None
        identifier = session.get('grant_id')
        if identifier:
            db.session.execute(delete(Edit).where(Edit.grant_id == identifier))
            db.session.execute(delete(Grant).where(Grant.id == identifier))
            db.session.commit()
        session.clear()
        if pending:
            session['pending'] = pending
            if pending_embed:
                session['pending_embed'] = True
        if lfs_pending:
            session['lfs_pending'] = lfs_pending

    def identity():
        if hasattr(g, 'office_identity'):
            return g.office_identity
        grant = db.session.get(Grant, session.get('grant_id', ''))
        expected = digest(gitea_origin + '|' + app.config['OFFICE_CLIENT_ID'])
        if grant is None or grant.expires <= now() or grant.instance_digest != expected:
            invalidate(keep_pending=True)
            raise BoundaryError('UNAUTHENTICATED', 401)
        try:
            token = app.extensions['office_cipher'].decrypt(grant.token).decode()
            user = identity_client(token).get('/user')
            if user.get('id') != grant.user_id:
                raise InvalidToken()
        except (InvalidToken, KeyError, TypeError):
            invalidate(keep_pending=True)
            raise BoundaryError('UNAUTHENTICATED', 401) from None
        except GiteaError as exc:
            if exc.status in (401, 403):
                invalidate(keep_pending=True)
                raise BoundaryError('UNAUTHENTICATED', 401) from None
            raise BoundaryError('IDENTITY_UNAVAILABLE', 503) from None
        g.office_identity = grant, token
        return grant, token

    def gitea_adapter(token):
        factory = app.config.get('OFFICE_GITEA_ADAPTER_FACTORY')
        return factory(token) if factory else GiteaOfficeAdapter(
            gitea_origin, token, ca_file=app.config['OFFICE_CA_FILE'])

    @app.before_request
    def boundary():
        g.request_id = secrets.token_hex(12)
        g.csp_nonce = secrets.token_urlsafe(18)
        if request.host != urlsplit(public).netloc or not request.is_secure:
            raise BoundaryError('INVALID_ORIGIN', 400)
        if any(k.lower().startswith(('x-user', 'x-auth', 'x-remote-user')) or k.lower() == 'remote-user'
               for k in request.headers.keys()):
            raise BoundaryError('UNTRUSTED_IDENTITY_HEADER', 400)
        callback_path = request.path.startswith(PREFIX + '/callback/')
        lfs_upload = request.path == '/platform/lfs/upload'
        if (not lfs_upload and request.content_length is not None
                and request.content_length > 1024 * 1024):
            raise BoundaryError('REQUEST_TOO_LARGE', 413)
        if request.method not in ('GET', 'HEAD', 'OPTIONS') and not callback_path:
            if request.path == PREFIX + '/auth/logout':
                if db.session.get(Grant, session.get('grant_id', '')) is None:
                    raise BoundaryError('UNAUTHENTICATED', 401)
            else:
                identity()
            expected = session.get('csrf', '')
            supplied = request.headers.get('X-CSRF-Token', '') or request.form.get('_csrf', '')
            if (request.headers.get('Origin') != public or not expected
                    or not hmac.compare_digest(expected.encode(), supplied.encode())):
                raise BoundaryError('CSRF_REJECTED', 403)

    @app.after_request
    def secure_headers(response):
        response.headers.update({'Cache-Control': 'no-store', 'Pragma': 'no-cache',
            'Referrer-Policy': ('same-origin' if request.endpoint == 'lfs_upload'
                                else 'no-referrer'),
            'X-Content-Type-Options': 'nosniff',
            'Strict-Transport-Security': 'max-age=31536000'})
        if request.endpoint == 'editor':
            response.headers['Content-Security-Policy'] = (
                f"default-src 'none'; script-src 'nonce-{g.csp_nonce}' {document_origin}; "
                f"frame-src 'self' {document_origin}; connect-src 'self' {document_origin}; img-src data: {document_origin}; "
                "style-src 'self' 'unsafe-inline'; frame-ancestors 'self'")
        elif request.endpoint == 'lfs_upload':
            response.headers['Content-Security-Policy'] = (
                f"default-src 'none'; script-src 'nonce-{g.csp_nonce}'; style-src 'self' 'unsafe-inline'; "
                "frame-src 'self'; connect-src 'self'; form-action 'self'; "
                "frame-ancestors 'self'")
        else:
            response.headers['Content-Security-Policy'] = "default-src 'none'; frame-ancestors 'none'"
        return response

    @app.errorhandler(BoundaryError)
    def boundary_error(exc):
        return jsonify(error={'code': exc.code, 'request_id': g.request_id}), exc.status

    @app.errorhandler(OfficeBoundaryError)
    def office_error(exc):
        return boundary_error(BoundaryError(str(exc), 400))

    @app.errorhandler(SQLAlchemyError)
    def storage_error(exc):
        db.session.rollback()
        return boundary_error(BoundaryError('STORAGE_UNAVAILABLE', 503))

    @app.get(PREFIX + '/health')
    def health():
        return jsonify(status='alive')

    @app.get(PREFIX + '/readiness')
    def readiness():
        if (db.session.get(Revision, 1) is None
                or not inspect(db.engine).has_table(Draft.__tablename__)):
            raise BoundaryError('MIGRATION_REQUIRED', 503)
        return jsonify(status='ready')

    @app.get(PREFIX + '/auth/login')
    def login():
        if request.args:
            raise BoundaryError('INVALID_REQUEST', 400)
        stamp = now()
        db.session.execute(delete(Attempt).where(Attempt.expires <= stamp))
        if db.session.scalar(select(func.count()).select_from(Attempt)) >= 120:
            raise BoundaryError('LOGIN_RATE_LIMITED', 429)
        invalidate(keep_pending=True)
        session['binding'] = secrets.token_urlsafe(32)
        app.session_interface.regenerate(session)
        verifier = secrets.token_urlsafe(48)
        with oauth() as client:
            location, state = client.create_authorization_url(
                gitea_origin + '/login/oauth/authorize', code_verifier=verifier)
        db.session.add(Attempt(id=digest(state), binding=digest(session['binding']),
            verifier=app.extensions['office_cipher'].encrypt(verifier.encode()),
            expires=stamp + 300, used=False))
        db.session.commit()
        session['oauth_state'] = state
        return redirect(location)

    @app.get(PREFIX + '/auth/callback')
    def auth_callback():
        if (request.base_url != oauth_callback
                or set(request.args) - {
                    'state', 'code', 'scope', 'error', 'error_description', 'error_uri'}
                or any(len(request.args.getlist(key)) != 1 for key in request.args)
                or any(len(value) > 4096 for value in request.args.values())):
            raise BoundaryError('CALLBACK_REJECTED', 400)
        expected, state = session.pop('oauth_state', ''), request.args.get('state', '')
        attempt = db.session.get(Attempt, digest(state)) if state else None
        if (not expected or not hmac.compare_digest(expected.encode(), state.encode())
                or attempt is None or attempt.used or attempt.expires <= now()
                or attempt.binding != digest(session.get('binding', ''))):
            raise BoundaryError('STATE_REJECTED', 400)
        consumed = db.session.execute(update(Attempt).where(
            Attempt.id == attempt.id, Attempt.used.is_(False), Attempt.expires > now()
        ).values(used=True))
        db.session.commit()
        if consumed.rowcount != 1:
            raise BoundaryError('STATE_REJECTED', 400)
        if request.args.get('error') or not request.args.get('code'):
            raise BoundaryError('AUTHORIZATION_REJECTED', 400)
        try:
            verifier = app.extensions['office_cipher'].decrypt(attempt.verifier).decode()
            with oauth(state) as client:
                result = client.fetch_token(gitea_origin + '/login/oauth/access_token',
                    authorization_response=request.url, code_verifier=verifier,
                    timeout=(3, 8), allow_redirects=False)
            token = result['access_token']
            if (result.get('token_type', '').lower() != 'bearer'
                    or set(result.get('scope', SCOPES).split()) != set(SCOPES.split())
                    or not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', token)):
                raise ValueError()
            user = identity_client(token).get('/user')
            if type(user.get('id')) is not int or not isinstance(user.get('login'), str):
                raise ValueError()
            ttl = min(1800, int(result['expires_in']))
            if ttl <= 0:
                raise ValueError()
        except Exception as exc:
            app.logger.warning('Office OAuth rejected: type=%s', type(exc).__name__)
            invalidate(keep_pending=True)
            raise BoundaryError('OAUTH_FAILED', 401) from None
        pending = session.get('pending')
        pending_embed = session.get('pending_embed') is True
        lfs_pending = session.get('lfs_pending')
        session.clear()
        session['authenticated'] = True
        app.session_interface.regenerate(session)
        grant = Grant(id=secrets.token_urlsafe(32), user_id=user['id'],
            user_name=user.get('full_name') or user['login'],
            instance_digest=digest(gitea_origin + '|' + app.config['OFFICE_CLIENT_ID']),
            token=app.extensions['office_cipher'].encrypt(token.encode()), expires=now() + ttl)
        db.session.add(grant); db.session.commit()
        session['grant_id'] = grant.id
        session['csrf'] = secrets.token_urlsafe(32)
        if pending:
            query = dict(pending)
            if pending_embed:
                query['embed'] = '1'
            return redirect(public + '/platform/office/editor?' + urlencode(query))
        if lfs_pending:
            return redirect(public + '/platform/lfs/upload?' + urlencode(lfs_pending))
        return redirect(public + PREFIX + '/session')

    @app.get(PREFIX + '/session')
    def whoami():
        grant, _ = identity()
        return jsonify(user_id=grant.user_id, csrf_token=session['csrf'])

    @app.post(PREFIX + '/auth/logout')
    def logout():
        invalidate()
        return '', 204

    @app.get('/platform/office/editor')
    def editor():
        target, embedded = _editor_pending(request.args)
        try:
            grant, token = identity()
        except BoundaryError as exc:
            if exc.status != 401:
                raise
            session['pending'] = target
            if embedded:
                session['pending_embed'] = True
            return redirect(public + PREFIX + '/auth/login')
        session.pop('pending', None)
        session.pop('pending_embed', None)
        adapter = gitea_adapter(token)
        repository = None
        if 'repository_id' not in target:
            repository = adapter.repository_by_name(target['owner'], target['repo'])
            repository_id = repository.get('id') if isinstance(repository, dict) else None
            if (type(repository_id) is not int or not 0 < repository_id < 2**63
                    or repository.get('name') != target['repo']
                    or repository.get('owner', {}).get('login') != target['owner']):
                raise BoundaryError('REPOSITORY_NOT_FOUND', 404)
            target = {'repository_id': repository_id, 'branch': target['branch'],
                      'path': target['path']}
        if repository is None:
            repository = adapter.repository(target['repository_id'])
        if (not isinstance(repository, dict) or repository.get('id') != target['repository_id']
                or repository.get('permissions', {}).get('pull') is not True):
            raise BoundaryError('REPOSITORY_NOT_FOUND', 404)
        session_id, capability = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        expires = min(grant.expires, now() + 1800)
        edit, config_value = open_document(adapter, **target,
            user_id=grant.user_id, user_name=grant.user_name, session_id=session_id,
            read_capability=capability, public_origin=public,
            jwt_secret=jwt_secret, expires=expires, storage_origin=storage_origin, manual_save=embedded)
        db.session.add(Edit(id=edit.id, grant_id=grant.id, user_id=edit.user_id,
            repository_id=edit.repository_id, branch=edit.branch, path=edit.path,
            opened_blob_sha=edit.opened_blob_sha, current_blob_sha=edit.current_blob_sha,
            document_key=edit.document_key, capability_digest=digest(capability),
            editable=edit.editable, expires=edit.expires, closed=False))
        if edit.manual_save:
            db.session.flush()
            db.session.add(Draft(edit_id=edit.id))
        db.session.commit()
        script = document_origin + '/web-apps/apps/api/documents/api.js'
        filename = edit.path.rsplit('/', 1)[-1]
        raw = json.dumps(config_value, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
        ready_status = json.dumps('ready' if edit.editable else 'readonly')
        draft_access = json.dumps({'editId': edit.id, 'csrf': session['csrf']}
                                  if edit.manual_save else None).replace('</', '<\\/')
        page_html = (f'<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
                f'<meta name="viewport" content="width=device-width,initial-scale=1">'
                f'<title>{"编辑" if edit.editable else "预览"} {html.escape(filename)}</title>'
                '<style>html,body,#editor{width:100%;height:100%;margin:0;overflow:hidden}'
                'body{background:#f4f6f7;font:14px/1.5 system-ui,sans-serif}'
                '.status{position:absolute;left:50%;top:0;z-index:1;transform:translateX(-50%);'
                'box-sizing:border-box;width:min(100% - 32px,560px);margin:12vh auto;padding:22px;'
                'border:1px solid #d8e4df;border-radius:12px;background:#fff;color:#172c28}'
                '.status h1{font-size:20px;margin:0 0 8px}.status button{padding:8px 13px;border:0;border-radius:8px;'
                'background:#116752;color:#fff;cursor:pointer}</style></head><body>'
                '<div id="editor"></div><div id="loading" class="status" role="status">正在连接在线编辑器……</div>'
                '<div id="load-error" class="status" hidden><h1>编辑器暂时没有加载成功</h1>'
                '<p>请检查文档服务后重试。</p>'
                '<button id="retry" type="button">重新加载</button></div>'
                f'<script nonce="{g.csp_nonce}">\n'
                f'const config = {raw};\n'
                f'const scriptUrl = {json.dumps(script)};\n'
                f'const draftAccess = {draft_access};\n'
                '''const loading = document.getElementById('loading');
const failure = document.getElementById('load-error');
function notifyParent(status, data = {}) {
    if (window.parent !== window) {
        window.parent.postMessage({type: 'luojia-office-status', status, ...data}, location.origin);
    }
}
function finishLoading() {
    clearTimeout(timer);
    loading.hidden = true;
    failure.hidden = true;
}
function showFailure() {
    finishLoading();
    failure.hidden = false;
    notifyParent('error');
}
document.getElementById('retry').addEventListener('click', () => location.reload());
const timer = setTimeout(showFailure, 45000);
const source = document.createElement('script');
source.src = scriptUrl;
source.onerror = showFailure;
source.onload = () => {
    config.events = {
        onAppReady: () => { loading.hidden = true; },
        onDocumentReady: () => {
            finishLoading();
'''
                f'            notifyParent({ready_status}, draftAccess);\n'
                '''        },
        onDocumentStateChange: ({data}) => {
            if (draftAccess && typeof data === 'boolean') {
                notifyParent(data ? 'editing' : 'synced');
            }
        },
        onError: showFailure,
    };
    try {
        new DocsAPI.DocEditor("editor", config);
    } catch {
        showFailure();
    }
};
document.head.append(source);
</script></body></html>''')
        return Response(page_html, content_type='text/html; charset=utf-8')

    @app.route('/platform/lfs/upload', methods=['GET', 'POST'])
    def lfs_upload():
        target = _lfs_pending(request.args)
        try:
            grant, token = identity()
        except BoundaryError as exc:
            if exc.status != 401 or request.method != 'GET':
                raise
            session['lfs_pending'] = target
            return redirect(public + PREFIX + '/auth/login')
        session.pop('lfs_pending', None)
        adapter = gitea_adapter(token)
        repository = adapter.repository_by_name(target['owner'], target['repo'])
        permissions = repository.get('permissions', {}) if isinstance(repository, dict) else {}
        if (repository.get('name') != target['repo']
                or repository.get('owner', {}).get('login') != target['owner']
                or permissions.get('push') is not True):
            raise BoundaryError('REPOSITORY_NOT_FOUND', 404)
        if request.method == 'GET':
            title = html.escape(target['directory'] or '仓库根目录')
            action = html.escape(public + '/platform/lfs/upload?' + urlencode(target), quote=True)
            csrf = html.escape(session['csrf'], quote=True)
            page = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>上传 LFS 文档</title>{PAGE_STYLES}<style>
*{{box-sizing:border-box}}body{{margin:0;font:15px/1.6 var(--lj-type,system-ui,sans-serif);color:var(--lj-ink,#172c28);background:var(--lj-canvas,#f4f8f7)}}
.office-header{{display:flex;align-items:center;gap:12px;padding:12px max(16px,calc((100% - 900px)/2));background:var(--lj-surface,#fff);border-bottom:1px solid var(--lj-line,#d8e4df)}}
.office-header a{{color:inherit;text-decoration:none;font-weight:700}}main{{width:min(100% - 32px,760px);margin:clamp(20px,5vw,52px) auto}}
.office-heading,.office-form{{border:1px solid var(--lj-line,#d8e4df);border-radius:12px;padding:clamp(12px,3vw,22px)}}
.office-heading{{margin-bottom:12px;background:var(--lj-raised,#edf5f2);overflow-wrap:anywhere}}.office-form{{background:var(--lj-surface,#fff)}}
h1{{font-size:clamp(21px,4vw,28px);margin:0}}p{{margin:6px 0 0}}label{{display:block;margin:12px 0 4px;font-weight:620}}
input,button{{font:inherit}}input[type=file],input[type=text]{{width:100%;min-width:0;padding:7px 9px;color:inherit;background:var(--lj-canvas,#f4f8f7);border:1px solid var(--lj-line,#d8e4df);border-radius:8px}}
.office-form button{{margin-top:14px;min-height:36px;padding:6px 12px;background:var(--lj-accent,#116752);color:var(--lj-accent-ink,#fff);border:0;border-radius:8px;font-weight:650;cursor:pointer}}
:focus-visible{{outline:2px solid var(--lj-focus,#087c73);outline-offset:3px}}.hint{{color:var(--lj-muted,#4d6560)}}
</style></head><body><header class="office-header"><a href="/">珞珈开源</a><span aria-hidden="true">/</span><span>上传文档</span></header>
<main><header class="office-heading"><h1>上传文档大文件</h1>
<p>保存到 <strong>{title}</strong>。系统会把 DOCX、XLSX、PPTX 或 PDF 原件存入 LFS，并生成可追踪的新版本。</p></header>
<div class="office-form">
<form method="post" enctype="multipart/form-data" action="{action}">
<input type="hidden" name="_csrf" value="{csrf}"><label for="file">选择一个文档（最大 100 MB）</label>
<input id="file" name="file" type="file" accept=".docx,.xlsx,.pptx,.pdf" required>
<label for="message">版本说明</label><input id="message" name="message" type="text" maxlength="100" value="docs: 上传文档">
<p class="hint">上传完成后会回到文件页面，可直接查看与编辑、下载原件或查看历史。</p>
<button type="submit">上传并保存版本</button></form></div></main>{assistant_markup(repository.get('id'), g.csp_nonce)}</body></html>'''
            return Response(page, content_type='text/html; charset=utf-8')
        upload = request.files.get('file')
        if upload is None or not upload.filename or upload.filename != upload.filename.rsplit('/', 1)[-1] \
                or '\\' in upload.filename:
            raise BoundaryError('INVALID_FILE', 400)
        path = '/'.join(filter(None, (target['directory'], upload.filename)))
        safe_file_path(path)
        try:
            content = upload.stream.read(file_limit + 1)
        finally:
            upload.close()
        if len(content) > file_limit:
            raise BoundaryError('FILE_TOO_LARGE', 413)
        message = request.form.get('message', '').strip()
        if not message or len(message) > 100 or any(ord(char) < 32 for char in message):
            raise BoundaryError('INVALID_MESSAGE', 400)
        adapter.create_lfs_file(repository, target['branch'], path, content, message=message)
        location = (public + '/' + quote(target['owner'], safe='') + '/' +
                    quote(target['repo'], safe='') + '/src/branch/' +
                    quote(target['branch'], safe='') + '/' +
                    '/'.join(quote(part, safe='') for part in path.split('/')))
        return redirect(location, code=303)

    def edit_grant(session_id, capability=None, *, lock=False):
        row = db.session.get(Edit, session_id, with_for_update=lock)
        if row is None or row.expires <= now():
            raise BoundaryError('NOT_FOUND', 404)
        if capability is not None and not hmac.compare_digest(
                row.capability_digest, digest(capability)):
            raise BoundaryError('NOT_FOUND', 404)
        grant = db.session.get(Grant, row.grant_id)
        if grant is None or grant.expires <= now() or grant.user_id != row.user_id:
            raise BoundaryError('NOT_FOUND', 404)
        try:
            token = app.extensions['office_cipher'].decrypt(grant.token).decode()
        except InvalidToken:
            raise BoundaryError('NOT_FOUND', 404) from None
        return row, grant, token

    def draft_access(session_id, *, lock=False):
        current_grant, _ = identity()
        row, grant, token = edit_grant(session_id, lock=lock)
        if not row.editable or grant.id != current_grant.id:
            raise BoundaryError('NOT_FOUND', 404)
        draft = db.session.get(Draft, row.id)
        if draft is None:
            raise BoundaryError('NOT_FOUND', 404)
        return row, draft, token

    def document_adapter():
        factory = app.config.get('OFFICE_DOCUMENT_ADAPTER_FACTORY')
        return factory() if factory else DocumentServerAdapter(
            document_origin, ca_file=app.config['OFFICE_DOCUMENT_CA_FILE'])

    @app.post(PREFIX + '/draft/<session_id>')
    def request_draft(session_id):
        row, draft, token = draft_access(session_id, lock=True)
        if row.closed:
            raise BoundaryError('EDIT_SESSION_CLOSED', 409)
        repository = gitea_adapter(token).repository(row.repository_id)
        if repository.get('permissions', {}).get('push') is not True:
            raise BoundaryError('NOT_FOUND', 404)
        values = request.get_json(silent=True)
        if (not isinstance(values, dict) or set(values) != {'id'}
                or not isinstance(values['id'], str)
                or not re.fullmatch(r'[A-Za-z0-9_-]{32,64}', values['id'])):
            raise BoundaryError('INVALID_REQUEST', 400)
        request_id = values['id']
        if draft.snapshot_id == request_id and draft.committed_id != request_id:
            return jsonify(status='saved', id=request_id)
        if draft.committed_id == request_id:
            return jsonify(status='unchanged')
        if draft.pending_id and draft.pending_until > now():
            if draft.pending_id == request_id:
                return jsonify(status='pending', id=request_id), 202
            raise BoundaryError('DRAFT_IN_PROGRESS', 409)

        key = row.document_key
        draft.pending_id = request_id
        draft.pending_until = now() + SAVE_TIMEOUT
        db.session.commit()  # The Document Server callback can arrive during the request.
        try:
            if document_adapter().force_save(key, request_id, jwt_secret):
                return jsonify(status='pending', id=request_id), 202
        except OfficeBoundaryError:
            _, draft, _ = draft_access(session_id, lock=True)
            if draft.snapshot_id == request_id:
                return jsonify(status='saved', id=request_id)
            # A transport failure can happen after the command was accepted.
            # Retain its identity so a late callback and a retry refer to one save.
            raise

        _, draft, _ = draft_access(session_id, lock=True)
        if draft.snapshot_id == request_id and draft.committed_id != request_id:
            return jsonify(status='saved', id=request_id)
        # No-change responses can also follow an uncertain earlier command.
        # Never label a previous snapshot as this request's current contents.
        raise BoundaryError('DRAFT_NOT_READY', 409)

    @app.get(PREFIX + '/draft/<session_id>/<request_id>')
    def draft_status(session_id, request_id):
        _, draft, _ = draft_access(session_id)
        if draft.snapshot_id == request_id and draft.committed_id != request_id:
            return jsonify(status='saved', id=request_id)
        if draft.pending_id == request_id and draft.pending_until > now():
            return jsonify(status='pending', id=request_id), 202
        raise BoundaryError('DRAFT_UNAVAILABLE', 409)

    @app.post(PREFIX + '/commit/<session_id>')
    def commit_draft(session_id):
        row, draft, token = draft_access(session_id, lock=True)
        values = request.get_json(silent=True)
        if not isinstance(values, dict) or set(values) != {'id', 'summary', 'description'}:
            raise BoundaryError('INVALID_REQUEST', 400)
        snapshot, summary, description = values['id'], values['summary'], values['description']
        if (not isinstance(snapshot, str) or not isinstance(summary, str)
                or not summary.strip() or len(summary) > 100
                or any(ord(char) < 32 or ord(char) == 127 for char in summary)
                or not isinstance(description, str) or len(description) > 1000
                or any(ord(char) < 32 and char not in '\n\t' for char in description)):
            raise BoundaryError('INVALID_MESSAGE', 400)
        if draft.committed_id == snapshot:
            return jsonify(blob_sha=row.current_blob_sha)
        if (draft.snapshot_id != snapshot or draft.content is None
                or (draft.pending_id and draft.pending_until > now())):
            raise BoundaryError('DRAFT_UNAVAILABLE', 409)

        message = summary.strip()
        if description.strip():
            message += '\n\n' + description.strip()
        edit = EditSession(id=row.id, user_id=row.user_id, repository_id=row.repository_id,
            branch=row.branch, path=row.path, opened_blob_sha=row.opened_blob_sha,
            current_blob_sha=row.current_blob_sha, document_key=row.document_key,
            editable=row.editable, expires=row.expires, manual_save=True)
        saved = save_document(gitea_adapter(token), edit, draft.content,
                              CallbackAction.SAVE_FORCE, message=message)
        row.current_blob_sha = saved.current_blob_sha
        draft.committed_id = snapshot
        draft.content = None
        db.session.commit()
        return jsonify(blob_sha=saved.current_blob_sha)

    @app.get(PREFIX + '/file/<session_id>')
    def office_file(session_id):
        capability = request.args.get('cap', '')
        row, _, token = edit_grant(session_id, capability)
        authorization = request.headers.get('Authorization', '')
        signed = authorization.removeprefix('Bearer ') if authorization.startswith('Bearer ') else ''
        claims = verify_jwt(signed, jwt_secret, require_exp=False)
        expected_url = capability_url(storage_origin, PREFIX + '/file', session_id, capability)
        if (claims.get('operation') != 'download'
                or claims.get('payload', {}).get('url') != expected_url):
            raise BoundaryError('NOT_FOUND', 404)
        adapter = gitea_adapter(token)
        repository = adapter.repository(row.repository_id)
        if repository.get('permissions', {}).get('pull') is not True:
            raise BoundaryError('NOT_FOUND', 404)
        metadata = adapter.file_metadata(repository, row.branch, row.path)
        immutable_ref = metadata.get('last_commit_sha') if isinstance(metadata, dict) else None
        if (not isinstance(metadata, dict) or metadata.get('sha') != row.opened_blob_sha
                or not isinstance(immutable_ref, str)
                or not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', immutable_ref)):
            raise BoundaryError('NOT_FOUND', 404)
        content = adapter.download_file(repository, immutable_ref, row.path)
        return Response(content, content_type='application/octet-stream',
                        headers={'Content-Disposition': 'attachment'})

    @app.post(PREFIX + '/callback/<session_id>')
    def callback(session_id):
        body = None
        try:
            row, _, token = edit_grant(session_id, lock=True)
            body = request.get_json(force=False, silent=True)
            if not isinstance(body, dict):
                raise OfficeBoundaryError('INVALID_CALLBACK')
            auth = request.headers.get('Authorization', '')
            header_token = auth.removeprefix('Bearer ') if auth.startswith('Bearer ') else None
            action, download_url, status, signed = inspect_callback(body, expected_key=row.document_key,
                jwt_secret=jwt_secret, document_server_origin=document_origin,
                authorization_token=header_token)
            draft = db.session.get(Draft, row.id)
            if draft is not None:
                if status == 2:
                    row.closed = True
                    db.session.commit()
                if (status != 6 or type(signed.get('forcesavetype')) is not int
                        or signed['forcesavetype'] != 0):
                    return jsonify(error=0)
                if signed.get('userdata') == draft.snapshot_id and draft.snapshot_id:
                    return jsonify(error=0)
                if not draft.pending_id or signed.get('userdata') != draft.pending_id:
                    raise OfficeBoundaryError('DRAFT_REQUEST_MISMATCH')
                if signed.get('filetype') != file_extension(row.path):
                    raise OfficeBoundaryError('UNEXPECTED_SAVE_FORMAT')
                content = document_adapter().download_edited(download_url)
                if not content or len(content) > file_limit:
                    raise OfficeBoundaryError('INVALID_DRAFT_SIZE')
                draft.content = content
                draft.snapshot_id = draft.pending_id
                draft.pending_id = None
                db.session.commit()
                return jsonify(error=0)
            event = digest(json.dumps(
                [row.document_key, status, download_url], ensure_ascii=False,
                separators=(',', ':')))
            if row.last_event_digest == event:
                return jsonify(error=0)
            if row.closed:
                raise OfficeBoundaryError('EDIT_SESSION_CLOSED')
            if action is CallbackAction.ACK:
                row.last_event_digest = event
                if status == 4:
                    row.closed = True
                db.session.commit()
                return jsonify(error=0)
            content = document_adapter().download_edited(download_url)
            edit = EditSession(id=row.id, user_id=row.user_id, repository_id=row.repository_id,
                branch=row.branch, path=row.path, opened_blob_sha=row.opened_blob_sha,
                current_blob_sha=row.current_blob_sha, document_key=row.document_key,
                editable=row.editable, expires=row.expires)
            saved = save_document(gitea_adapter(token), edit, content, action)
            row.current_blob_sha = saved.current_blob_sha
            row.last_event_digest = event
            if action is CallbackAction.SAVE_FINAL:
                row.closed = True
            db.session.commit()
            return jsonify(error=0)
        except (OfficeBoundaryError, BoundaryError, SQLAlchemyError) as exc:
            db.session.rollback()
            code = (exc.code if isinstance(exc, BoundaryError) else str(exc)
                    if isinstance(exc, OfficeBoundaryError) else 'STORAGE_UNAVAILABLE')
            fields = ('unavailable' if not isinstance(body, dict) else ','.join(
                f'{key}:{type(value).__name__}' for key, value in sorted(body.items())
                if key != 'token') or 'token-only')
            app.logger.warning('Office callback rejected: code=%s fields=%s request_id=%s',
                               code, fields, g.request_id)
            return jsonify(error=1)

    @app.cli.command('init-db')
    def init_db():
        if db.engine.dialect.name == 'postgresql':
            role = db.session.execute(text(
                'SELECT rolsuper, rolcreatedb, rolcreaterole, rolreplication '
                'FROM pg_roles WHERE rolname=current_user')).one()
            if any(role):
                raise ValueError(
                    'Integration role must not have elevated PostgreSQL privileges')
        db.create_all()
        rows = list(db.session.scalars(select(Revision)))
        if any(row.id != 1 for row in rows):
            raise ValueError('Unsupported Office schema revision')
        if not rows:
            db.session.add(Revision(id=1)); db.session.commit()
        print('Office schema v1 ready')

    @app.cli.command('purge-expired')
    def purge_expired():
        stamp = now()
        db.session.execute(delete(Edit).where(Edit.expires <= stamp))
        db.session.execute(delete(Attempt).where(Attempt.expires <= stamp))
        db.session.execute(delete(Grant).where(Grant.expires <= stamp))
        db.session.commit()
        print('Expired Office sessions removed')

    return app
