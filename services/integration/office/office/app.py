"""OAuth-backed HTTP adapter for the LuoJia ONLYOFFICE workflow."""
from datetime import timedelta
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import time
from urllib.parse import urlencode, urlsplit

from authlib.integrations.requests_client import OAuth2Session
from cachelib import FileSystemCache
from cryptography.fernet import Fernet, InvalidToken
from flask import Flask, Response, g, jsonify, redirect, request, session
from flask_session import Session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from luojia_gitea.client import Client, GiteaError, UrllibTransport, validate_base
from .adapters import DocumentServerAdapter, GiteaOfficeAdapter
from .core import (CallbackAction, OfficeBoundaryError, parse_callback,
                   verify_jwt)
from .workflow import EditSession, open_document, save_document

db = SQLAlchemy()
PREFIX = '/platform/api/v1/office'
SCOPES = 'read:user write:repository'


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
    if set(args) != {'repository_id', 'branch', 'path'}:
        raise BoundaryError('INVALID_REQUEST', 400)
    try:
        repository_id = int(args['repository_id'])
    except (TypeError, ValueError):
        raise BoundaryError('INVALID_REQUEST', 400) from None
    if not 0 < repository_id < 2**63:
        raise BoundaryError('INVALID_REQUEST', 400)
    # Full branch/path validation occurs in open_document before any Gitea write.
    branch, path = args['branch'], args['path']
    if not isinstance(branch, str) or not isinstance(path, str) or len(branch) > 255 or len(path.encode()) > 1024:
        raise BoundaryError('INVALID_REQUEST', 400)
    return {'repository_id': repository_id, 'branch': branch, 'path': path}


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
        OFFICE_DOCUMENT_JWT_SECRET=os.environ.get('OFFICE_DOCUMENT_JWT_SECRET'),
        OFFICE_CLIENT_ID=os.environ.get('OFFICE_CLIENT_ID'),
        OFFICE_CLIENT_SECRET=os.environ.get('OFFICE_CLIENT_SECRET'),
        OFFICE_CA_FILE=os.environ.get('OFFICE_CA_FILE'),
        OFFICE_DOCUMENT_CA_FILE=os.environ.get('OFFICE_DOCUMENT_CA_FILE'),
        OFFICE_SESSION_DIR=os.environ.get('OFFICE_SESSION_DIR'),
        SESSION_TYPE='cachelib', SESSION_COOKIE_NAME='__Host-luojia-office',
        SESSION_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_PATH='/',
        SESSION_PERMANENT=True, PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
        SESSION_REFRESH_EACH_REQUEST=False, MAX_CONTENT_LENGTH=1024 * 1024,
    )
    if config:
        app.config.update(config)
    if not app.config['SECRET_KEY'] or len(app.config['SECRET_KEY']) < 32:
        raise ValueError('OFFICE_SECRET_KEY must contain at least 32 random characters')
    public = _origin(app.config['OFFICE_PUBLIC_ORIGIN'], 'invalid public origin')
    gitea_origin = _origin(app.config['OFFICE_GITEA_ORIGIN'], 'invalid Gitea origin')
    document_origin = _origin(app.config['OFFICE_DOCUMENT_SERVER_ORIGIN'], 'invalid document origin')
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
        identifier = session.get('grant_id')
        if identifier:
            db.session.execute(delete(Edit).where(Edit.grant_id == identifier))
            db.session.execute(delete(Grant).where(Grant.id == identifier))
            db.session.commit()
        session.clear()
        if pending:
            session['pending'] = pending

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
        if request.method not in ('GET', 'HEAD', 'OPTIONS') and not callback_path:
            if request.path == PREFIX + '/auth/logout':
                if db.session.get(Grant, session.get('grant_id', '')) is None:
                    raise BoundaryError('UNAUTHENTICATED', 401)
            else:
                identity()
            expected, supplied = session.get('csrf', ''), request.headers.get('X-CSRF-Token', '')
            if (request.headers.get('Origin') != public or not expected
                    or not hmac.compare_digest(expected.encode(), supplied.encode())):
                raise BoundaryError('CSRF_REJECTED', 403)

    @app.after_request
    def secure_headers(response):
        response.headers.update({'Cache-Control': 'no-store', 'Pragma': 'no-cache',
            'Referrer-Policy': 'no-referrer', 'X-Content-Type-Options': 'nosniff',
            'Strict-Transport-Security': 'max-age=31536000'})
        if request.endpoint == 'editor':
            response.headers['Content-Security-Policy'] = (
                f"default-src 'none'; script-src 'nonce-{g.csp_nonce}' {document_origin}; "
                f"frame-src {document_origin}; connect-src {document_origin}; img-src data: {document_origin}; "
                "style-src 'unsafe-inline'; frame-ancestors 'self'")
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
        if db.session.get(Revision, 1) is None:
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
            return redirect(public + '/platform/office/editor?' + urlencode(pending))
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
        target = _pending(request.args)
        try:
            grant, token = identity()
        except BoundaryError as exc:
            if exc.status != 401:
                raise
            session['pending'] = target
            return redirect(public + PREFIX + '/auth/login')
        session.pop('pending', None)
        session_id, capability = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        expires = min(grant.expires, now() + 1800)
        edit, config_value = open_document(gitea_adapter(token), **target,
            user_id=grant.user_id, user_name=grant.user_name, session_id=session_id,
            read_capability=capability, public_origin=public,
            jwt_secret=jwt_secret, expires=expires)
        db.session.add(Edit(id=edit.id, grant_id=grant.id, user_id=edit.user_id,
            repository_id=edit.repository_id, branch=edit.branch, path=edit.path,
            opened_blob_sha=edit.opened_blob_sha, current_blob_sha=edit.current_blob_sha,
            document_key=edit.document_key, capability_digest=digest(capability),
            editable=edit.editable, expires=edit.expires, closed=False))
        db.session.commit()
        script = document_origin + '/web-apps/apps/api/documents/api.js'
        raw = json.dumps(config_value, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
        html = (f'<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
                f'<meta name="viewport" content="width=device-width,initial-scale=1">'
                f'<title>{"编辑" if edit.editable else "预览"} Office 文件</title>'
                f'<div id="editor" style="position:fixed;inset:0"></div>'
                f'<script nonce="{g.csp_nonce}" src="{script}"></script>'
                f'<script nonce="{g.csp_nonce}">new DocsAPI.DocEditor("editor",{raw});</script></html>')
        return Response(html, content_type='text/html; charset=utf-8')

    def edit_grant(session_id, capability=None):
        row = db.session.get(Edit, session_id)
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

    @app.get(PREFIX + '/file/<session_id>')
    def office_file(session_id):
        capability = request.args.get('cap', '')
        row, _, token = edit_grant(session_id, capability)
        authorization = request.headers.get('Authorization', '')
        signed = authorization.removeprefix('Bearer ') if authorization.startswith('Bearer ') else ''
        claims = verify_jwt(signed, jwt_secret, require_exp=False)
        if (claims.get('operation') != 'download'
                or claims.get('payload', {}).get('url') != request.url):
            raise BoundaryError('NOT_FOUND', 404)
        adapter = gitea_adapter(token)
        repository = adapter.repository(row.repository_id)
        if repository.get('permissions', {}).get('pull') is not True:
            raise BoundaryError('NOT_FOUND', 404)
        content = adapter.download_file(repository, row.opened_blob_sha, row.path)
        return Response(content, content_type='application/octet-stream',
                        headers={'Content-Disposition': 'attachment'})

    @app.post(PREFIX + '/callback/<session_id>')
    def callback(session_id):
        try:
            row, _, token = edit_grant(session_id)
            body = request.get_json(force=False, silent=True)
            if not isinstance(body, dict):
                raise OfficeBoundaryError('INVALID_CALLBACK')
            auth = request.headers.get('Authorization', '')
            header_token = auth.removeprefix('Bearer ') if auth.startswith('Bearer ') else None
            action, download_url, status = parse_callback(body, expected_key=row.document_key,
                jwt_secret=jwt_secret, document_server_origin=document_origin,
                authorization_token=header_token)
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
            factory = app.config.get('OFFICE_DOCUMENT_ADAPTER_FACTORY')
            document_adapter = factory() if factory else DocumentServerAdapter(
                document_origin, ca_file=app.config['OFFICE_DOCUMENT_CA_FILE'])
            content = document_adapter.download_edited(download_url)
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
            app.logger.warning('Office callback rejected: code=%s request_id=%s',
                               code, g.request_id)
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
