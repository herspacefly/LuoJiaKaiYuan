"""Bounded HTTP adapters for Gitea file I/O and ONLYOFFICE output download."""
from dataclasses import dataclass
import base64
import json
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request

from .core import MAX_FILE_BYTES, OfficeBoundaryError, validate_document_server_url


def _fail(code):
    raise OfficeBoundaryError(code)


def _json(raw):
    try:
        value = json.loads(raw, object_pairs_hook=lambda pairs: _unique(pairs),
                           parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (ValueError, UnicodeError, RecursionError):
        _fail('INVALID_UPSTREAM_RESPONSE')
    if not isinstance(value, dict):
        _fail('INVALID_UPSTREAM_RESPONSE')
    return value


def _unique(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('duplicate key')
        value[key] = item
    return value


def _https_origin(value):
    try:
        parsed = urllib.parse.urlsplit(value)
        port = parsed.port
    except (ValueError, TypeError):
        _fail('INVALID_GITEA_ORIGIN')
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password
            or parsed.path or parsed.query or parsed.fragment or port == 0):
        _fail('INVALID_GITEA_ORIGIN')
    return value.rstrip('/')


def _name(value):
    if (not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', value)
            or value in ('.', '..', '-') or '..' in value
            or value.lower().endswith(('.git', '.wiki', '.rss', '.atom'))):
        _fail('INVALID_REPOSITORY_RESPONSE')
    return value


def _path(value):
    return '/'.join(urllib.parse.quote(part, safe='') for part in value.split('/'))


@dataclass(frozen=True)
class HttpResponse:
    status: int
    headers: dict
    body: bytes


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class BoundedTransport:
    def __init__(self, ca_file=None):
        context = ssl.create_default_context(cafile=ca_file)
        self._opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _NoRedirect(),
            urllib.request.HTTPSHandler(context=context))

    def __call__(self, method, url, headers, body, max_bytes):
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            try:
                stream = self._opener.open(request, timeout=15)
            except urllib.error.HTTPError as exc:
                stream = exc
            with stream:
                declared = stream.headers.get('Content-Length')
                if declared and declared.isdigit() and int(declared) > max_bytes:
                    _fail('FILE_TOO_LARGE')
                data = stream.read(max_bytes + 1)
                if len(data) > max_bytes:
                    _fail('FILE_TOO_LARGE')
                return HttpResponse(stream.status, dict(stream.headers.items()), data)
        except OfficeBoundaryError:
            raise
        except (OSError, TimeoutError, urllib.error.URLError, ValueError):
            _fail('UPSTREAM_UNAVAILABLE')


class GiteaOfficeAdapter:
    def __init__(self, origin, token, *, transport=None, ca_file=None):
        self.origin = _https_origin(origin)
        if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', token):
            _fail('INVALID_GITEA_CREDENTIAL')
        self._token = token
        self._transport = transport or BoundedTransport(ca_file)

    def _request(self, method, path, *, query=None, payload=None,
                 accept='application/json', max_bytes=2 * 1024 * 1024):
        if not path.startswith('/api/v1/') or '//' in path:
            _fail('INVALID_GITEA_PATH')
        url = self.origin + path
        if query:
            url += '?' + urllib.parse.urlencode(query)
        headers = {'Accept': accept, 'Authorization': 'Bearer ' + self._token,
                   'User-Agent': 'luojia-office/0.1'}
        body = None
        if payload is not None:
            try:
                body = json.dumps(payload, ensure_ascii=False, allow_nan=False,
                                  separators=(',', ':')).encode()
            except (TypeError, ValueError, UnicodeError, RecursionError):
                _fail('INVALID_GITEA_REQUEST')
            headers['Content-Type'] = 'application/json'
        response = self._transport(method, url, headers, body, max_bytes)
        if response.status in (401, 403, 404):
            _fail('REPOSITORY_NOT_FOUND')
        if not 200 <= response.status < 300:
            _fail('GITEA_UNAVAILABLE' if response.status >= 500 else 'GITEA_REQUEST_FAILED')
        return response

    def repository(self, repository_id):
        if type(repository_id) is not int or not 0 < repository_id < 2**63:
            _fail('REPOSITORY_NOT_FOUND')
        return _json(self._request('GET', f'/api/v1/repositories/{repository_id}').body)

    def file_metadata(self, repository, branch, path):
        try:
            owner = _name(repository['owner']['login'])
            repo = _name(repository['name'])
        except (KeyError, TypeError):
            _fail('INVALID_REPOSITORY_RESPONSE')
        response = self._request('GET',
            f'/api/v1/repos/{urllib.parse.quote(owner, safe="")}/{urllib.parse.quote(repo, safe="")}/contents/{_path(path)}',
            query={'ref': branch})
        return _json(response.body)

    def download_file(self, repository, ref, path):
        try:
            owner = _name(repository['owner']['login'])
            repo = _name(repository['name'])
        except (KeyError, TypeError):
            _fail('INVALID_REPOSITORY_RESPONSE')
        response = self._request('GET',
            f'/api/v1/repos/{urllib.parse.quote(owner, safe="")}/{urllib.parse.quote(repo, safe="")}/media/{_path(path)}',
            query={'ref': ref}, accept='application/octet-stream', max_bytes=MAX_FILE_BYTES)
        return response.body

    def update_file(self, repository, branch, path, content, *, expected_blob_sha, message):
        if not isinstance(content, bytes) or len(content) > MAX_FILE_BYTES:
            _fail('FILE_TOO_LARGE')
        try:
            owner = _name(repository['owner']['login'])
            repo = _name(repository['name'])
        except (KeyError, TypeError):
            _fail('INVALID_REPOSITORY_RESPONSE')
        payload = {'branch': branch, 'message': message, 'sha': expected_blob_sha,
                   'content': base64.b64encode(content).decode('ascii')}
        # A 100 MB file becomes about 133.4 MB of base64 JSON.  The response is
        # still capped at 2 MiB; request-size admission happens before encoding.
        response = self._request('PUT',
            f'/api/v1/repos/{urllib.parse.quote(owner, safe="")}/{urllib.parse.quote(repo, safe="")}/contents/{_path(path)}',
            payload=payload)
        result = _json(response.body)
        sha = result.get('content', {}).get('sha') if isinstance(result.get('content'), dict) else None
        return {'sha': sha}


class DocumentServerAdapter:
    def __init__(self, origin, *, transport=None, ca_file=None):
        self.origin = _https_origin(origin)
        self._transport = transport or BoundedTransport(ca_file)

    def download_edited(self, url):
        safe = validate_document_server_url(url, self.origin)
        response = self._transport('GET', safe,
            {'Accept': 'application/octet-stream', 'User-Agent': 'luojia-office/0.1'},
            None, MAX_FILE_BYTES)
        if not 200 <= response.status < 300:
            _fail('DOCUMENT_SERVER_UNAVAILABLE')
        return response.body
