"""Pure rules for a small, version-safe ONLYOFFICE integration.

This module deliberately performs no network or database access.  The HTTP
adapter must re-check the Gitea user and repository permission for every open,
download and save, then use these helpers before crossing either boundary.
"""
from dataclasses import dataclass
from enum import Enum
import base64
import hashlib
import hmac
import json
import posixpath
import re
import time
from urllib.parse import quote, urlencode, urlsplit, urlunsplit

MAX_FILE_BYTES = 100_000_000
EDITABLE_EXTENSIONS = frozenset({'docx', 'xlsx', 'pptx', 'pdf'})
DOCUMENT_TYPES = {'docx': 'word', 'xlsx': 'cell', 'pptx': 'slide', 'pdf': 'pdf'}
_SHA = re.compile(r'(?:[0-9a-f]{40}|[0-9a-f]{64})')
_SESSION = re.compile(r'[A-Za-z0-9_-]{32,128}')


class OfficeBoundaryError(ValueError):
    """Safe public error code; never embeds a URL, token, path, or payload."""


class CallbackAction(Enum):
    ACK = 'ack'
    SAVE_FINAL = 'save-final'
    SAVE_FORCE = 'save-force'


def _fail(code):
    raise OfficeBoundaryError(code)


def _origin(value, name):
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except (ValueError, TypeError):
        _fail(name)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.path or parsed.query or parsed.fragment or any(c.isspace() for c in value)
            or port == 0):
        _fail(name)
    return value.rstrip('/')


def validate_storage_origin(value):
    """Allow public HTTPS or one explicit Docker DNS name over internal HTTP."""
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except (ValueError, TypeError):
        _fail('INVALID_STORAGE_ORIGIN')
    if parsed.scheme == 'https':
        return _origin(value, 'INVALID_STORAGE_ORIGIN')
    if (parsed.scheme != 'http' or not port
            or not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', parsed.hostname or '')
            or parsed.hostname in {'localhost', 'localhost.localdomain'}
            or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment
            or any(c.isspace() for c in value)):
        _fail('INVALID_STORAGE_ORIGIN')
    return value.rstrip('/')


def _b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii')


def _decode64(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]+', value):
        _fail('INVALID_JWT')
    try:
        return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))
    except (ValueError, TypeError):
        _fail('INVALID_JWT')


def _json_object(raw, code):
    try:
        value = json.loads(raw, object_pairs_hook=lambda pairs: _unique(pairs),
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError, TypeError, UnicodeError, RecursionError):
        _fail(code)
    if not isinstance(value, dict):
        _fail(code)
    return value


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate key')
        result[key] = value
    return result


def sign_jwt(payload, secret):
    if not isinstance(secret, bytes) or len(secret) < 32 or not isinstance(payload, dict):
        _fail('INVALID_JWT_CONFIGURATION')
    header = _b64url(b'{"alg":"HS256","typ":"JWT"}')
    try:
        body = _b64url(json.dumps(payload, ensure_ascii=False, allow_nan=False,
                                  separators=(',', ':'), sort_keys=True).encode())
    except (TypeError, ValueError, UnicodeError, RecursionError):
        _fail('INVALID_JWT_PAYLOAD')
    signed = f'{header}.{body}'.encode()
    return f'{header}.{body}.{_b64url(hmac.new(secret, signed, hashlib.sha256).digest())}'


def verify_jwt(token, secret, *, clock=time.time, require_exp=True):
    if not isinstance(secret, bytes) or len(secret) < 32 or not isinstance(token, str) or len(token) > 64_000:
        _fail('INVALID_JWT')
    parts = token.split('.')
    if len(parts) != 3:
        _fail('INVALID_JWT')
    header = _json_object(_decode64(parts[0]), 'INVALID_JWT')
    if header != {'alg': 'HS256', 'typ': 'JWT'}:
        _fail('INVALID_JWT')
    expected = _b64url(hmac.new(secret, f'{parts[0]}.{parts[1]}'.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(expected, parts[2]):
        _fail('INVALID_JWT')
    payload = _json_object(_decode64(parts[1]), 'INVALID_JWT')
    stamp = int(clock())
    if 'exp' in payload:
        if type(payload['exp']) is not int or not stamp - 30 < payload['exp'] <= stamp + 7200:
            _fail('EXPIRED_JWT')
    elif require_exp:
        _fail('EXPIRED_JWT')
    return payload


def file_extension(path):
    name = path.rsplit('/', 1)[-1]
    return name.rsplit('.', 1)[-1].lower() if '.' in name else ''


def safe_file_path(value):
    if (not isinstance(value, str) or not value or len(value.encode()) > 1024
            or value.startswith('/') or '\\' in value or '\x00' in value
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        _fail('INVALID_FILE_PATH')
    normalized = posixpath.normpath(value)
    if normalized != value or normalized.startswith('../') or normalized in ('.', '..'):
        _fail('INVALID_FILE_PATH')
    if file_extension(value) not in EDITABLE_EXTENSIONS:
        _fail('UNSUPPORTED_FILE_TYPE')
    return value


def safe_branch(value):
    if (not isinstance(value, str) or not value or len(value.encode()) > 255
            or value.startswith(('/', '-')) or value.endswith(('/', '.', '.lock'))
            or '..' in value or '@{' in value or '\\' in value
            or any(ord(c) <= 32 or ord(c) == 127 or c in '~^:?*[' for c in value)):
        _fail('INVALID_BRANCH')
    return value


@dataclass(frozen=True)
class OfficeTarget:
    repository_id: int
    branch: str
    path: str
    blob_sha: str
    size: int

    def __post_init__(self):
        if type(self.repository_id) is not int or not 0 < self.repository_id < 2**63:
            _fail('INVALID_REPOSITORY')
        safe_branch(self.branch)
        safe_file_path(self.path)
        if not isinstance(self.blob_sha, str) or not _SHA.fullmatch(self.blob_sha):
            _fail('INVALID_BLOB_SHA')
        if type(self.size) is not int or not 0 <= self.size <= MAX_FILE_BYTES:
            _fail('FILE_TOO_LARGE')

    @property
    def extension(self):
        return file_extension(self.path)

    @property
    def document_key(self):
        material = f'v1\0{self.repository_id}\0{self.branch}\0{self.path}\0{self.blob_sha}'.encode()
        return hashlib.sha256(material).hexdigest()


def draft_document_key(target, session_id):
    return hashlib.sha256(f'{target.document_key}\0{session_id}'.encode()).hexdigest()


def capability_url(public_origin, route, session_id, capability):
    origin = validate_storage_origin(public_origin)
    if not route.startswith('/') or '//' in route or not _SESSION.fullmatch(session_id):
        _fail('INVALID_SESSION')
    if not isinstance(capability, str) or not re.fullmatch(r'[A-Za-z0-9_-]{32,256}', capability):
        _fail('INVALID_CAPABILITY')
    return origin + route.rstrip('/') + '/' + quote(session_id, safe='') + '?' + urlencode({'cap': capability})


def build_editor_config(target, *, title, user_id, user_name, session_id,
                        read_capability, public_origin, jwt_secret, expires,
                        editable=True, storage_origin=None, manual_save=False):
    if not isinstance(target, OfficeTarget):
        _fail('INVALID_TARGET')
    if (not isinstance(title, str) or not title.strip() or len(title) > 255
            or not isinstance(user_name, str) or not user_name.strip() or len(user_name) > 128
            or type(user_id) is not int or user_id <= 0 or type(expires) is not int
            or type(editable) is not bool):
        _fail('INVALID_EDITOR_IDENTITY')
    stamp = int(time.time())
    if not stamp < expires <= stamp + 3600:
        _fail('INVALID_SESSION_EXPIRY')
    storage = validate_storage_origin(storage_origin or public_origin)
    document_url = capability_url(storage, '/platform/api/v1/office/file', session_id, read_capability)
    callback_url = storage + '/platform/api/v1/office/callback/' + quote(session_id, safe='')
    is_pdf = target.extension == 'pdf'
    config = {
        'document': {
            'fileType': target.extension,
            'key': draft_document_key(target, session_id) if manual_save else target.document_key,
            'title': title,
            'url': document_url,
            'permissions': {
                'chat': False, 'comment': is_pdf and editable, 'copy': True, 'download': True,
                'edit': editable, 'print': True, 'protect': False, 'review': False,
                'fillForms': is_pdf and editable,
            },
        },
        'documentType': DOCUMENT_TYPES[target.extension],
        'editorConfig': {
            'callbackUrl': callback_url,
            'lang': 'zh-CN', 'mode': 'edit' if editable else 'view',
            'user': {'id': str(user_id), 'name': user_name},
            'customization': {
                'autosave': True,
                'compactHeader': True,
                'forcesave': not manual_save,
                'help': False,
                'hideRightMenu': True,
            },
        },
        'height': '100%',
        'type': 'desktop',
        'width': '100%',
    }
    config['token'] = sign_jwt({**config, 'exp': expires}, jwt_secret)
    return config


def validate_document_server_url(value, document_server_origin):
    origin = _origin(document_server_origin, 'INVALID_DOCUMENT_SERVER_ORIGIN')
    try:
        candidate = urlsplit(value)
        expected = urlsplit(origin)
    except (ValueError, TypeError):
        _fail('UNSAFE_DOCUMENT_URL')
    if (candidate.scheme, candidate.hostname, candidate.port) != (expected.scheme, expected.hostname, expected.port):
        _fail('UNSAFE_DOCUMENT_URL')
    if candidate.username or candidate.password or not candidate.path.startswith('/') or candidate.fragment:
        _fail('UNSAFE_DOCUMENT_URL')
    return urlunsplit(candidate)


def parse_callback(body, *, expected_key, jwt_secret, document_server_origin,
                   authorization_token=None, clock=time.time):
    return inspect_callback(body, expected_key=expected_key, jwt_secret=jwt_secret,
        document_server_origin=document_server_origin,
        authorization_token=authorization_token, clock=clock)[:3]


def inspect_callback(body, *, expected_key, jwt_secret, document_server_origin,
                     authorization_token=None, clock=time.time):
    if not isinstance(body, dict) or set(body) - {
            'actions', 'changeshistory', 'changesurl', 'encrypted', 'filetype', 'forcesavetype',
            'formsdataurl', 'history', 'key', 'lastsave', 'notmodified', 'status',
            'token', 'url', 'userdata', 'users'}:
        _fail('INVALID_CALLBACK')
    token = body.get('token') or authorization_token
    # ONLYOFFICE outbox tokens do not contain exp by default.  Their lifetime is
    # instead bounded by the server-side edit session addressed by callbackUrl.
    claims = verify_jwt(token, jwt_secret, clock=clock, require_exp=False)
    if claims.get('operation', 'callback') != 'callback':
        _fail('INVALID_CALLBACK_OPERATION')
    signed = claims.get('payload', claims)
    if not isinstance(signed, dict):
        _fail('INVALID_CALLBACK')
    for field in ('key', 'status', 'url', 'userdata', 'forcesavetype', 'filetype'):
        if field in body and signed.get(field) != body[field]:
            _fail('CALLBACK_SIGNATURE_MISMATCH')
    # With outbox.inBody enabled ONLYOFFICE may send only {token: ...}; the
    # signed payload then is the authoritative request.  If clear parameters
    # are also present they must match, as checked above.
    effective = {**signed, **{key: value for key, value in body.items() if key != 'token'}}
    lastsave = effective.get('lastsave')
    if lastsave is not None and (not isinstance(lastsave, str) or not lastsave
            or len(lastsave) > 64 or any(ord(char) < 32 for char in lastsave)):
        _fail('INVALID_CALLBACK')
    if ('notmodified' in effective and effective['notmodified'] is not None
            and type(effective['notmodified']) is not bool):
        _fail('INVALID_CALLBACK')
    if ('encrypted' in effective and type(effective['encrypted']) is not bool):
        _fail('INVALID_CALLBACK')
    if effective.get('key') != expected_key or signed.get('key') != expected_key:
        _fail('DOCUMENT_KEY_MISMATCH')
    status = effective.get('status')
    if type(status) is not int or status not in (1, 2, 3, 4, 6, 7):
        _fail('INVALID_CALLBACK_STATUS')
    if status in (1, 4):
        return CallbackAction.ACK, None, status, signed
    if status in (3, 7):
        _fail('DOCUMENT_SERVER_SAVE_FAILED')
    url = validate_document_server_url(effective.get('url'), document_server_origin)
    return (CallbackAction.SAVE_FINAL if status == 2 else CallbackAction.SAVE_FORCE), url, status, signed
