"""Gitea REST client with bounded pagination, retries and credential confinement."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import http.client
import ipaddress
import json
import math
import re
import socket
import ssl
import time
from urllib import error, parse, request
from collections.abc import Callable, Mapping


class GiteaError(Exception):
    """Safe metadata only: never include URL, payload, token or upstream text."""
    def __init__(self, code: str, status: int | None = None,
                 retry_after: float | None = None):
        self.code, self.status, self.retry_after = code, status, retry_after
        super().__init__(code)


@dataclass(frozen=True)
class Response:
    status: int
    headers: Mapping[str, str] = field(repr=False)
    body: bytes = field(repr=False)


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class UrllibTransport:
    """TLS verified, no environment proxy, redirect or netrc credential use."""
    def __init__(self, ca_file=None):
        try:
            context = ssl.create_default_context(cafile=ca_file)
        except (OSError, ValueError):
            raise GiteaError('INVALID_CA_CONFIGURATION') from None
        self._opener = request.build_opener(request.ProxyHandler({}), _NoRedirect(),
                                           request.HTTPSHandler(context=context))

    def __call__(self, method, url, headers, body, timeout, max_bytes):
        req = request.Request(url, data=body, headers=headers, method=method)
        try:
            try:
                stream = self._opener.open(req, timeout=timeout)
            except error.HTTPError as exc:
                stream = exc
            with stream:
                data = stream.read(max_bytes + 1)
                if len(data) > max_bytes:
                    raise GiteaError('RESPONSE_TOO_LARGE')
                return Response(stream.code, dict(stream.headers.items()), data)
        except GiteaError:
            raise
        except (TimeoutError, socket.timeout):
            raise GiteaError('UPSTREAM_TIMEOUT') from None
        except error.URLError as exc:
            code = ('TLS_VERIFICATION_FAILED' if isinstance(exc.reason, ssl.SSLCertVerificationError)
                    else 'UPSTREAM_TIMEOUT' if isinstance(exc.reason, TimeoutError) else 'UPSTREAM_UNAVAILABLE')
            raise GiteaError(code) from None
        except (OSError, http.client.HTTPException, ValueError):
            raise GiteaError('UPSTREAM_UNAVAILABLE') from None


def _integer(value, minimum=1, maximum=10000):
    if type(value) is not int or not minimum <= value <= maximum:
        raise GiteaError('INVALID_CONFIGURATION')
    return value


def _number(value, low, high):
    if type(value) not in (int, float) or not math.isfinite(value) or not low <= value <= high:
        raise GiteaError('INVALID_CONFIGURATION')
    return value


def _loopback(host):
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_base(base, allow_http_loopback=False):
    try:
        p = parse.urlsplit(base)
        port = p.port
        good = (p.hostname and not p.username and not p.password and not p.query
                and not p.fragment and not any(c.isspace() for c in base)
                and not any(c in base for c in ['%', '\\', '?', '#'])
                and p.path.endswith('/api/v1')
                and not any(s in ('.', '..', '') for s in p.path.strip('/').split('/')))
        secure = p.scheme == 'https' or (allow_http_loopback is True and
                   p.scheme == 'http' and _loopback(p.hostname or ''))
        if not good or not secure or (port is not None and port == 0):
            raise ValueError()
        if p.hostname.lower().rstrip('.') in ('github.com', 'api.github.com', 'raw.githubusercontent.com'):
            raise ValueError()
    except (ValueError, TypeError, AttributeError):
        raise GiteaError('INVALID_API_BASE') from None
    return base


def segment(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}', value):
        raise GiteaError('INVALID_RESOURCE_NAME')
    return value


def repository_segment(value):
    """Gitea 28.3 repository names, kept distinct from user/tag constraints."""
    if (not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}', value)
            or '..' in value or value in ('.', '-')
            or value.lower().endswith(('.git', '.wiki', '.rss', '.atom'))):
        raise GiteaError('INVALID_RESOURCE_NAME')
    return value


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result: raise ValueError('duplicate JSON key')
        result[key] = value
    return result


def validate_json_value(value):
    """Require finite JSON and text representable by UTF-8/PostgreSQL.

    Check decoded strings, including keys, so a literal backslash-u0000 remains
    ordinary text while an escaped NUL is refused before storage or hashing.
    """
    json.dumps(value, allow_nan=False, ensure_ascii=False).encode('utf-8')
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            if '\x00' in item:
                raise ValueError('NUL in JSON text')
        elif isinstance(item, dict):
            pending.extend(item.keys())
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)
    return value


class Client:
    def __init__(self, api_base: str, token_provider: Callable[[], str | None], *,
                 transport=None, ca_file=None, allow_http_loopback=False, timeout=5.0,
                 max_bytes=2 * 1024 * 1024, retries=2, max_retry_after=5.0,
                 sleep=time.sleep, clock=lambda: datetime.now(timezone.utc)):
        self.base = validate_base(api_base, allow_http_loopback)
        self._token_provider = token_provider
        self._transport = transport if transport is not None else UrllibTransport(ca_file)
        self.timeout = _number(timeout, .01, 60)
        self.max_bytes = _integer(max_bytes, 1, 8 * 1024 * 1024)
        self.retries = _integer(retries, 0, 3)
        self.max_retry_after = _number(max_retry_after, 0, 30)
        self._sleep, self._clock = sleep, clock

    def _url(self, path, params):
        if not isinstance(path, str) or not re.fullmatch(r'/[A-Za-z0-9_./-]+', path):
            raise GiteaError('INVALID_API_PATH')
        if '//' in path or any(p in ('.', '..') for p in path.split('/')):
            raise GiteaError('INVALID_API_PATH')
        # Callers cannot add URL tokens, sudo identities or arbitrary query keys.
        if set(params) - {'page', 'limit', 'state', 'sort'}:
            raise GiteaError('INVALID_API_QUERY')
        if 'page' in params: _integer(params['page'], 1, 1000)
        if 'limit' in params: _integer(params['limit'], 1, 50)
        if 'state' in params and params['state'] not in ('open', 'closed', 'all'):
            raise GiteaError('INVALID_API_QUERY')
        if 'sort' in params and params['sort'] not in ('oldest', 'recentupdate'):
            raise GiteaError('INVALID_API_QUERY')
        return self.base + path + ('?' + parse.urlencode(params) if params else '')

    def _retry_after(self, headers, attempt):
        raw = headers.get('retry-after')
        if raw is None: return min(.25 * 2 ** attempt, self.max_retry_after)
        try:
            if re.fullmatch(r'[0-9]{1,8}', raw):
                wait = float(raw)
            else:
                stamp = parsedate_to_datetime(raw)
                if stamp.tzinfo is None: raise ValueError()
                wait = max(0., (stamp - self._clock()).total_seconds())
            if not math.isfinite(wait): raise ValueError()
        except (ValueError, TypeError, OverflowError):
            raise GiteaError('INVALID_RETRY_AFTER') from None
        return wait

    def request(self, method, path, *, params=None, payload=None):
        if method not in ('GET', 'POST'):
            raise GiteaError('METHOD_NOT_SUPPORTED')
        return self._request(method, path, params=params, payload=payload)

    def set_repository_private(self, owner, repo, private):
        """PATCH exactly one field: the visibility flag of one repository."""
        if type(private) is not bool:
            raise GiteaError('INVALID_PAYLOAD')
        path = '/repos/%s/%s' % (repository_segment(owner), repository_segment(repo))
        return self._request('PATCH', path, payload={'private': private})[0]

    def _request(self, method, path, *, params=None, payload=None):
        url = self._url(path, params or {})
        if method == 'GET' and payload is not None:
            raise GiteaError('INVALID_PAYLOAD')
        try:
            body = None if payload is None else json.dumps(payload, allow_nan=False).encode()
        except (TypeError, ValueError, RecursionError):
            raise GiteaError('INVALID_PAYLOAD') from None
        if body is not None and len(body) > 65536:
            raise GiteaError('REQUEST_TOO_LARGE')
        for attempt in range(self.retries + 1):
            # Fresh credential for every request/attempt. No cached permission decisions.
            try:
                token = self._token_provider()
            except GiteaError:
                raise
            except Exception:
                raise GiteaError('CREDENTIAL_PROVIDER_FAILED') from None
            if token is not None and (not isinstance(token, str) or
                    not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', token)):
                raise GiteaError('INVALID_CREDENTIAL')
            headers = {'Accept': 'application/json', 'User-Agent': 'luojia-c02/0.1'}
            if token is not None: headers['Authorization'] = 'token ' + token
            if body is not None: headers['Content-Type'] = 'application/json'
            try:
                response = self._transport(method, url, headers, body, self.timeout, self.max_bytes)
            except GiteaError as exc:
                if method == 'GET' and exc.code in ('UPSTREAM_TIMEOUT', 'UPSTREAM_UNAVAILABLE') and attempt < self.retries:
                    self._sleep(min(.25 * 2 ** attempt, self.max_retry_after)); continue
                raise
            if len(response.body) > self.max_bytes:
                raise GiteaError('RESPONSE_TOO_LARGE')
            normalized = {k.lower(): v for k, v in response.headers.items()}
            status = response.status
            if 200 <= status < 300:
                media = normalized.get('content-type', '').split(';')[0].strip().lower()
                if media != 'application/json':
                    raise GiteaError('INVALID_CONTENT_TYPE', status)
                try:
                    data = json.loads(response.body, object_pairs_hook=_unique_object, parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
                    # Reject overflowed finite-looking numbers and escaped lone
                    # surrogates before callers can hash, persist or render them.
                    validate_json_value(data)
                except (ValueError, UnicodeError, RecursionError):
                    raise GiteaError('INVALID_JSON', status) from None
                return data, normalized
            if 300 <= status < 400: raise GiteaError('REDIRECT_REJECTED', status)
            code = {401: 'UNAUTHENTICATED', 403: 'FORBIDDEN', 404: 'NOT_FOUND',
                    429: 'RATE_LIMITED'}.get(status, 'UPSTREAM_FAILURE' if status >= 500 else 'HTTP_ERROR')
            wait = self._retry_after(normalized, attempt) if status in (429, 503) else min(.25 * 2 ** attempt, self.max_retry_after)
            if method == 'GET' and status in (429, 502, 503, 504) and attempt < self.retries and wait <= self.max_retry_after:
                self._sleep(wait); continue
            raise GiteaError(code, status, wait if status in (429, 503) else None)
        raise GiteaError('UPSTREAM_FAILURE')

    def get(self, path, **params):
        return self.request('GET', path, params=params)[0]

    def paginate(self, path, *, limit=50, max_pages=200, max_items=10000, **params):
        _integer(limit, 1, 50); _integer(max_pages, 1, 1000); _integer(max_items, 1, 100000)
        if {'page', 'limit'} & params.keys(): raise GiteaError('INVALID_API_QUERY')
        result, ids, total = [], set(), None
        for page in range(1, max_pages + 1):
            query = {**params, 'page': page, 'limit': limit}
            data, headers = self.request('GET', path, params=query)
            if not isinstance(data, list): raise GiteaError('INVALID_PAGE')
            raw_total = headers.get('x-total-count')
            if raw_total is not None:
                if not re.fullmatch(r'[0-9]{1,10}', raw_total): raise GiteaError('INVALID_TOTAL')
                current = int(raw_total)
                if current > max_items or (total is not None and current != total):
                    raise GiteaError('PAGINATION_CHANGED')
                total = current
            for item in data:
                if not isinstance(item, dict) or type(item.get('id')) is not int or item['id'] <= 0:
                    raise GiteaError('INVALID_ITEM')
                if item['id'] in ids: raise GiteaError('DUPLICATE_ITEM')
                ids.add(item['id']); result.append(item)
                if len(result) > max_items: raise GiteaError('PAGINATION_LIMIT')
            next_link = self._next(headers.get('link', ''), path, query)
            if total is not None:
                if len(result) > total: raise GiteaError('PAGINATION_CHANGED')
                if len(result) == total:
                    if next_link: raise GiteaError('PAGINATION_CHANGED')
                    return result
                if not data: raise GiteaError('PAGINATION_TRUNCATED')
            elif not data:
                if next_link: raise GiteaError('PAGINATION_TRUNCATED')
                return result
            # Without total, continue until empty, even if server clamps page size.
        raise GiteaError('PAGINATION_LIMIT')

    def _next(self, link, path, query):
        next_urls = []
        for part in link.split(','):
            if not part.strip(): continue
            m = re.fullmatch(r'\s*<([^<>]+)>\s*;\s*rel="([A-Za-z ]+)"\s*', part)
            if not m: raise GiteaError('INVALID_PAGINATION_LINK')
            if 'next' in m[2].split(): next_urls.append(m[1])
        if len(next_urls) > 1: raise GiteaError('INVALID_PAGINATION_LINK')
        if next_urls:
            try:
                actual = parse.urlsplit(parse.urljoin(self.base + path, next_urls[0]))
                expected = parse.urlsplit(self._url(path, {**query, 'page': query['page'] + 1}))
            except ValueError:
                raise GiteaError('INVALID_PAGINATION_LINK') from None
            if (actual.scheme, actual.netloc, actual.path) != (expected.scheme, expected.netloc, expected.path) or actual.fragment:
                raise GiteaError('UNSAFE_PAGINATION_LINK')
            if parse.parse_qs(actual.query, keep_blank_values=True) != parse.parse_qs(expected.query):
                raise GiteaError('INVALID_PAGINATION_LINK')
        return bool(next_urls)

    def repositories(self, **limits):
        return self.paginate('/user/repos', **limits)

    def pulls(self, owner, repo, **limits):
        return self.paginate(f'/repos/{segment(owner)}/{repository_segment(repo)}/pulls', state='all', **limits)

    def repository(self, owner, repo):
        return self.get(f'/repos/{segment(owner)}/{repository_segment(repo)}')

    def create_test_tag(self, owner, repo, name, target):
        segment(name)
        if not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', target or ''):
            raise GiteaError('INVALID_TEST_TARGET')
        return self.request('POST', f'/repos/{segment(owner)}/{repository_segment(repo)}/tags',
                            payload={'tag_name': name, 'target': target})[0]