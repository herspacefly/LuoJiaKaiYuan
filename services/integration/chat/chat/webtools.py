"""Bounded calls to DeepSeek's standalone Search and Fetch APIs."""
import ipaddress
import json
import re
import unicodedata
from urllib.parse import unquote, urlsplit, urlunsplit

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, UrllibTransport, validate_json_value

SEARCH_URL = 'https://api.deepseek.com/v1/tools/search'
FETCH_URL = 'https://api.deepseek.com/v1/tools/fetch'
MAX_RESULTS = 5
MAX_RESPONSE_BYTES = 128 * 1024
MAX_WEB_CONTENT = 8000
DNS_LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')
GLOBAL_IPV6 = ipaddress.IPv6Network('2000::/3')
NONPUBLIC_DOMAINS = {'alt', 'corp', 'home', 'internal', 'intranet', 'lan', 'local', 'localhost', 'onion'}
STATUS_ERRORS = {
    401: 'WEB_KEY_REJECTED', 402: 'WEB_BALANCE_REQUIRED',
    408: 'WEB_TIMEOUT', 429: 'WEB_RATE_LIMITED', 504: 'WEB_TIMEOUT',
}


def normalize_web_url(value):
    """Normalize a browser link without resolving or connecting to its host."""
    if (not isinstance(value, str) or not 1 <= len(value) <= 2048
            or any(char.isspace() or unicodedata.category(char).startswith('C') or char == '\\'
                   for char in value)):
        raise ValueError('Invalid public web URL')
    try:
        parts = urlsplit(value)
        host = parts.hostname
        if (parts.scheme not in ('http', 'https') or not host or '@' in parts.netloc
                or '%' in host or parts.netloc.endswith(':')
                or (parts.netloc.startswith('[') and not re.fullmatch(r'\[[^]]+\](?::[0-9]+)?', parts.netloc))
                or parts.port not in (None, 80 if parts.scheme == 'http' else 443)):
            raise ValueError()
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            host = host.encode('idna').decode('ascii').lower().removesuffix('.')
            labels = host.split('.')
            if (len(host) > 253 or len(labels) < 2 or labels[-1] in NONPUBLIC_DOMAINS
                    or re.fullmatch(r'(?:[0-9]+|0x[0-9a-f]*)', labels[-1])
                    or not all(DNS_LABEL.fullmatch(label) for label in labels)):
                raise ValueError() from None
        else:
            if not address.is_global or address.is_multicast or address.is_reserved:
                raise ValueError()
            if address.version == 6:
                # Only native global unicast, excluding embedded-address forms.
                if address.sixtofour or address.teredo or address.ipv4_mapped:
                    raise ValueError()
                if address not in GLOBAL_IPV6:
                    raise ValueError()
                host = '[' + address.compressed + ']'
            else:
                host = str(address)
    except (ValueError, UnicodeError):
        raise ValueError('Invalid public web URL') from None
    return urlunsplit((parts.scheme, host, parts.path or '/', parts.query, ''))


def _text(value, limit, *, preserve_lines=False):
    if not isinstance(value, str):
        raise BoundaryError('WEB_INVALID_RESPONSE', 502)
    cleaned = ''.join(c for c in value if c in '\n\t' or not unicodedata.category(c).startswith('C'))
    return (cleaned if preserve_lines else ' '.join(cleaned.split())).strip()[:limit]


class WebTools:
    def __init__(self, transport=None, *, blocked_hosts=()):
        self.transport = transport if transport is not None else UrllibTransport()
        self.blocked_hosts = {host.lower().rstrip('.') for host in blocked_hosts if host}

    def url(self, value):
        url = normalize_web_url(value)
        if urlsplit(url).hostname in self.blocked_hosts:
            raise ValueError('Invalid public web URL')
        return url

    def _request(self, endpoint, key, payload):
        if not isinstance(key, str) or not re.fullmatch(r'[!-~]{8,4096}', key):
            raise BoundaryError('WEB_KEY_REQUIRED', 409)
        if any(isinstance(value, str) and (key in value or key in unquote(value))
               for value in payload.values()):
            code = 'WEB_INVALID_QUERY' if endpoint == SEARCH_URL else 'WEB_INVALID_URL'
            raise BoundaryError(code, 400)
        try:
            response = self.transport('POST', endpoint, {
                'Accept': 'application/json', 'Content-Type': 'application/json',
                'Authorization': 'Bearer ' + key, 'User-Agent': 'luojia-chat/2',
            }, json.dumps(payload, ensure_ascii=False).encode('utf-8'), 8, MAX_RESPONSE_BYTES)
        except GiteaError as exc:
            code = {'UPSTREAM_TIMEOUT': 'WEB_TIMEOUT', 'RESPONSE_TOO_LARGE': 'WEB_INVALID_RESPONSE'}.get(
                exc.code, 'WEB_UNAVAILABLE')
            raise BoundaryError(code, 502) from None
        if response.status != 200:
            code = STATUS_ERRORS.get(response.status, 'WEB_UNAVAILABLE')
            if endpoint == FETCH_URL:
                code = {403: 'WEB_FETCH_DENIED', 404: 'WEB_FETCH_UNAVAILABLE'}.get(response.status, code)
            raise BoundaryError(code, 502)
        types = (value for name, value in response.headers.items() if name.lower() == 'content-type')
        if next(types, '').split(';', 1)[0].strip().lower() != 'application/json' or len(response.body) > MAX_RESPONSE_BYTES:
            raise BoundaryError('WEB_INVALID_RESPONSE', 502)
        try:
            value = validate_json_value(json.loads(response.body))
            encoded_key = json.dumps(key, ensure_ascii=False)[1:-1]
            if not isinstance(value, dict) or encoded_key in json.dumps(value, ensure_ascii=False):
                raise ValueError()
            return value
        except (ValueError, RecursionError):
            raise BoundaryError('WEB_INVALID_RESPONSE', 502) from None

    def search(self, key, query):
        if (not isinstance(query, str) or not 1 <= len(query.strip()) <= 128
                or any(unicodedata.category(char).startswith('C') for char in query)):
            raise BoundaryError('WEB_INVALID_QUERY', 400)
        result = self._request(SEARCH_URL, key, {'query': query.strip(), 'count': MAX_RESULTS, 'need_content': False})
        rows = result.get('results')
        if not isinstance(rows, list) or len(rows) > MAX_RESULTS:
            raise BoundaryError('WEB_INVALID_RESPONSE', 502)
        sources = []
        visited = set()
        for row in rows:
            if not isinstance(row, dict):
                raise BoundaryError('WEB_INVALID_RESPONSE', 502)
            try:
                url = self.url(row.get('url'))
            except ValueError:
                continue
            if url in visited:
                continue
            visited.add(url)
            title = _text(row.get('title'), 180) or urlsplit(url).hostname
            sources.append({'title': title, 'url': url, 'snippet': _text(row.get('snippet'), 240),
                            'excerpt': _text(row.get('summary'), 800)})
        summary = f'找到 {len(sources)} 条网页资料。' if sources else '此次搜索未找到可用网页资料。'
        return {'type': 'web_search', 'status': 'succeeded', 'summary': summary, 'sources': sources}

    def fetch(self, key, url):
        try:
            url = self.url(url)
        except ValueError:
            raise BoundaryError('WEB_INVALID_URL', 400) from None
        result = self._request(FETCH_URL, key, {'url': url})
        content = _text(result.get('content'), MAX_WEB_CONTENT + 1, preserve_lines=True)
        if not content:
            raise BoundaryError('WEB_FETCH_UNAVAILABLE', 502)
        title = _text(result.get('title'), 180) or urlsplit(url).hostname
        truncated = len(content) > MAX_WEB_CONTENT
        summary = f'已读取网页的前 {MAX_WEB_CONTENT} 个字符。' if truncated else '已读取网页内容。'
        return {'type': 'web_fetch', 'status': 'succeeded', 'summary': summary,
                'sources': [{'title': title, 'url': url}], 'content': content[:MAX_WEB_CONTENT],
                'truncated': truncated}
