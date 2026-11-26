"""Direct, bounded HTTPS for account-configured model endpoints."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import http.client
from ipaddress import ip_address, ip_network
import re
import socket
import ssl
from threading import BoundedSemaphore, Timer
from time import monotonic
from urllib.parse import urlsplit

from luojia_gitea.client import GiteaError, Response, UrllibTransport


_LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?')
_PATH_SEGMENT = re.compile(r'[A-Za-z0-9._~-]+')
_GEMINI_MODEL = r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}'
_GEMINI_METHOD = re.compile(_GEMINI_MODEL + ':(?:generateContent|streamGenerateContent)')
_PROTOCOL_SUFFIXES = {'chat_completions': '/chat/completions', 'responses': '/responses', 'messages': '/messages'}
PROTOCOLS = (*_PROTOCOL_SUFFIXES, 'gemini')
AUTH_MODES = ('default', 'bearer', 'azure_api_key')
_REQUEST_HEADERS = {'authorization', 'api-key', 'x-api-key', 'x-goog-api-key', 'anthropic-version',
                    'content-type', 'accept', 'user-agent'}
_IPV6_AUTHORITY = re.compile(r'\[[0-9A-Fa-f:.]+\](?::443)?')
_LOCAL_SUFFIXES = ('.localhost', '.local', '.internal', '.lan', '.home.arpa', '.onion', '.test', '.invalid')
_SPECIAL_IPV4 = (ip_network('192.0.0.0/24'), ip_network('192.88.99.0/24'))
_GLOBAL_IPV6 = ip_network('2000::/3')
_SPECIAL_IPV6 = (ip_network('2002::/16'), ip_network('3fff::/20'))
_LOOKUPS = ThreadPoolExecutor(max_workers=4, thread_name_prefix='chat-model-dns')
_LOOKUP_SLOTS = BoundedSemaphore(4)


def _public_address(address):
    if not address.is_global or address.is_multicast or address.is_reserved:
        return False
    if address.version == 4:
        return not any(address in net for net in _SPECIAL_IPV4)
    return (address in _GLOBAL_IPV6 and address.teredo is None
            and not any(address in net for net in _SPECIAL_IPV6))


def _ip_or_none(host):
    try:
        return ip_address(host)
    except ValueError:
        return None


def _host_name(host):
    return host.rstrip('.').lower()


def valid_model_options(protocol, auth):
    return (protocol in PROTOCOLS and auth in AUTH_MODES
            and (auth != 'azure_api_key' or protocol in ('chat_completions', 'responses')))


def gemini_model_id(value):
    """Convert a Gemini model name into a single safe URL segment."""
    if not isinstance(value, str) or not re.fullmatch(_GEMINI_MODEL, value.removeprefix('models/')):
        raise ValueError('Invalid Gemini model name')
    return value.removeprefix('models/')


def _path(value):
    path = value.rstrip('/')
    if not path:
        return ''
    segments = path[1:].split('/')
    for index, segment in enumerate(segments):
        gemini_method = (index == len(segments) - 1 and index > 0 and segments[index - 1] == 'models'
                         and _GEMINI_METHOD.fullmatch(segment))
        if segment in ('.', '..') or not (_PATH_SEGMENT.fullmatch(segment) or gemini_method):
            raise ValueError('Invalid model endpoint path')
    return path


def protocol_path(value, protocol, host):
    """Resolve the request path for a protocol without changing its origin."""
    path = _path(value)
    for other, suffix in _PROTOCOL_SUFFIXES.items():
        if path.endswith(suffix) and protocol != other:
            raise ValueError('Endpoint path does not match the selected model protocol')
    if protocol == 'gemini':
        if _GEMINI_METHOD.fullmatch(path.rsplit('/', 1)[-1]):
            raise ValueError('Enter the Gemini API base URL and set the model separately')
        return path.removesuffix('/models') or '/v1beta'
    suffix = _PROTOCOL_SUFFIXES.get(protocol)
    if suffix is None or _GEMINI_METHOD.fullmatch(path.rsplit('/', 1)[-1]):
        raise ValueError('Invalid model protocol')
    if path.endswith(suffix):
        return path
    if not path and host in ('api.openai.com', 'api.anthropic.com'):
        path = '/v1'
    return path + suffix


def normalize_destination(value, *, blocked_hosts=()):
    """Validate a transport URL without supplying or rewriting its API path."""
    if (not isinstance(value, str) or not 0 < len(value) <= 512
            or any(ord(char) <= 32 or ord(char) == 127 or char in '\\%?#' for char in value)):
        raise ValueError('Invalid model endpoint')
    parts = urlsplit(value)
    if (parts.scheme != 'https' or not parts.hostname or parts.username is not None
            or parts.password is not None or parts.port not in (None, 443)
            or parts.netloc.endswith(':')
            or '[' in parts.netloc and not _IPV6_AUTHORITY.fullmatch(parts.netloc)):
        raise ValueError('Model endpoint requires public HTTPS on port 443')
    host = _host_name(parts.hostname.encode('idna').decode('ascii'))
    address = _ip_or_none(host)
    if address is None:
        labels = host.split('.')
        if (len(host) > 253 or len(labels) < 2 or not any(char.isalpha() for char in labels[-1])
                or not all(_LABEL.fullmatch(label) for label in labels)
                or host.endswith(_LOCAL_SUFFIXES)):
            raise ValueError('Invalid model hostname')
    elif not _public_address(address):
        raise ValueError('Model address is outside public unicast space')
    blocked = {_host_name(item) for item in blocked_hosts}
    if host in blocked or address is not None and address in {_ip_or_none(item) for item in blocked}:
        raise ValueError('Platform host is outside the model connection boundary')

    authority = f'[{address}]' if address is not None and address.version == 6 else str(address or host)
    return 'https://' + authority + _path(parts.path)


def normalize_endpoint(value, *, protocol='chat_completions', blocked_hosts=()):
    """Accept a public HTTPS API base or a matching full request URL."""
    parts = urlsplit(normalize_destination(value, blocked_hosts=blocked_hosts))
    return 'https://' + parts.netloc + protocol_path(parts.path, protocol, parts.hostname)


def _remaining(deadline):
    seconds = deadline - monotonic()
    if seconds <= 0:
        raise TimeoutError()
    return seconds


def _resolve(host, deadline):
    address = _ip_or_none(host)
    if address is not None:
        return (address,)
    if not _LOOKUP_SLOTS.acquire(blocking=False):
        raise GiteaError('MODEL_DNS_BUSY')
    try:
        task = _LOOKUPS.submit(socket.getaddrinfo, host + '.', 443, socket.AF_UNSPEC, socket.SOCK_STREAM)
    except RuntimeError:
        _LOOKUP_SLOTS.release()
        raise
    task.add_done_callback(lambda _: _LOOKUP_SLOTS.release())
    records = task.result(timeout=min(5, _remaining(deadline)))
    addresses = tuple(dict.fromkeys(ip_address(info[4][0]) for info in records))
    if not addresses or len(addresses) > 32:
        raise GiteaError('MODEL_DNS_INVALID')
    return addresses


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, hostname, address, deadline, context):
        super().__init__(hostname, port=443, timeout=_remaining(deadline), context=context)
        self._address = address
        self._deadline = deadline

    def connect(self):
        family = socket.AF_INET6 if self._address.version == 6 else socket.AF_INET
        sock = socket.socket(family, socket.SOCK_STREAM)
        try:
            sock.settimeout(_remaining(self._deadline))
            sock.connect((str(self._address), 443))
            sock.settimeout(_remaining(self._deadline))
            self.sock = self._context.wrap_socket(sock, server_hostname=self.host)
        finally:
            if self.sock is None:
                sock.close()


def _interrupt(sock):
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


@contextmanager
def _connected_response(connection, method, target, headers, body, deadline):
    timer = None
    try:
        connection.connect()
        timer = Timer(_remaining(deadline), _interrupt, args=(connection.sock,))
        timer.daemon = True
        timer.start()
        connection.request(method, target, body=body, headers={
            **headers, 'Accept-Encoding': 'identity', 'Connection': 'close',
        })
        with connection.getresponse() as response:
            if 300 <= response.status < 400:
                raise GiteaError('MODEL_ENDPOINT_REDIRECT')
            yield response
            _remaining(deadline)
    except ssl.SSLCertVerificationError:
        raise GiteaError('TLS_VERIFICATION_FAILED') from None
    except (OSError, http.client.HTTPException) as exc:
        code = 'UPSTREAM_TIMEOUT' if isinstance(exc, TimeoutError) or monotonic() >= deadline else 'UPSTREAM_UNAVAILABLE'
        raise GiteaError(code) from None
    finally:
        if timer is not None:
            timer.cancel()
        connection.close()


def _ssl_context(ca_file):
    try:
        return ssl.create_default_context(cafile=ca_file)
    except (OSError, ValueError):
        raise GiteaError('INVALID_CA_CONFIGURATION') from None


class ConfiguredModelTransport(UrllibTransport):
    """Call operator-configured HTTPS URLs with the configured CA."""

    def __init__(self, ca_file=None):
        super().__init__(ca_file)
        self._context = _ssl_context(ca_file)

    def stream(self, url, headers, body, timeout):
        parts = urlsplit(url)
        deadline = monotonic() + min(timeout, 60)
        connection = http.client.HTTPSConnection(parts.hostname, parts.port, timeout=_remaining(deadline),
                                                 context=self._context)
        target = parts.path + ('?' + parts.query if parts.query else '')
        return _connected_response(connection, 'POST', target, headers, body, deadline)


class PublicModelTransport:
    """Pin DNS-validated addresses and retain the URL hostname for TLS and HTTP."""

    def __init__(self, blocked_hosts=(), ca_file=None):
        self.blocked_hosts = tuple(_host_name(host) for host in blocked_hosts)
        self._context = _ssl_context(ca_file)

    @contextmanager
    def _open(self, method, url, headers, body, timeout, *, stream=False):
        url, query_separator, query = url.partition('?') if stream else (url, '', '')
        try:
            parts = urlsplit(normalize_destination(url, blocked_hosts=self.blocked_hosts))
        except ValueError:
            raise GiteaError('MODEL_ENDPOINT_REJECTED') from None
        gemini_stream = parts.path.endswith(':streamGenerateContent')
        if ((query_separator and (query != 'alt=sse' or not gemini_stream))
                or gemini_stream and query != 'alt=sse'):
            raise GiteaError('MODEL_INVALID_REQUEST')
        post = method == 'POST' and isinstance(body, bytes) and len(body) <= 512 * 1024
        catalog = method == 'GET' and body is None and parts.path.endswith('/models')
        if not (post or catalog):
            raise GiteaError('MODEL_INVALID_REQUEST')
        names = {name.lower() for name in headers}
        if len(names) != len(headers) or not names <= _REQUEST_HEADERS:
            raise GiteaError('MODEL_INVALID_REQUEST')

        deadline = monotonic() + min(timeout, 60)
        try:
            addresses = _resolve(parts.hostname, deadline)
            # A mixed DNS answer can otherwise route to an unverified network.
            if not all(_public_address(address) for address in addresses):
                raise GiteaError('MODEL_ENDPOINT_REJECTED')
            blocked = {address for host in self.blocked_hosts if host != 'localhost' and not host.endswith(_LOCAL_SUFFIXES)
                       for address in _resolve(host, deadline)}
            if blocked.intersection(addresses):
                raise GiteaError('MODEL_ENDPOINT_REJECTED')

            address = min(addresses, key=lambda item: item.version)
            connection = _PinnedHTTPSConnection(parts.hostname, address, deadline, self._context)
        except (OSError, RuntimeError, ValueError) as exc:
            code = 'UPSTREAM_TIMEOUT' if isinstance(exc, TimeoutError) else 'UPSTREAM_UNAVAILABLE'
            raise GiteaError(code) from None
        target = (parts.path or '/') + ('?' + query if query_separator else '')
        with _connected_response(connection, method, target, headers, body, deadline) as response:
            yield response

    def __call__(self, method, url, headers, body, timeout, max_bytes):
        with self._open(method, url, headers, body, timeout) as response:
            if response.length is not None and response.length > max_bytes:
                raise GiteaError('RESPONSE_TOO_LARGE')
            data = response.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise GiteaError('RESPONSE_TOO_LARGE')
            return Response(response.status, dict(response.getheaders()), data)

    def stream(self, url, headers, body, timeout):
        return self._open('POST', url, headers, body, timeout, stream=True)
