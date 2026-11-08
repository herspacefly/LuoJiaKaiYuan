#!/usr/bin/env python3
"""Validate the pinned native Caddy, then test real proxy with a synthetic upstream."""
import argparse
from datetime import datetime, timezone
import hashlib
import io
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import threading
import tarfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parent


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class Upstream(BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({'synthetic_upstream': True}).encode()
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    do_POST = do_GET

    def log_message(self, *args):
        pass


def fetch(port, path, method, context, origin='same'):
    # http.client preserves dot segments/encoded URIs needed for negative cases.
    import http.client
    conn = http.client.HTTPSConnection('localhost', port, context=context, timeout=3)
    try:
        headers = {} if origin is None else {'Origin': 'https://localhost:' + str(port) if origin == 'same' else origin}
        if origin == 'same':
            headers['Sec-Fetch-Site'] = 'same-origin'
        conn.request(method, path, body=b'{}' if method == 'POST' else None, headers=headers)
        res = conn.getresponse()
        res.read()
        return res.status
    finally:
        conn.close()


def install_tool(lock):
    """Install only the reviewed official archive; never run downloaded installers."""
    url = 'https://github.com/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_linux_amd64.tar.gz'
    if lock['asset_url'] != url:
        raise RuntimeError('unreviewed native tool source')
    local = ROOT / '.local'
    if local.is_symlink() or not local.is_dir():
        raise RuntimeError('run manage.py init first')
    folder = local / 'tools'
    if folder.is_symlink():
        raise RuntimeError('tool directory cannot be symlink')
    folder.mkdir(mode=0o700, exist_ok=True)
    tool = folder / 'caddy'
    if tool.exists() or tool.is_symlink():
        if tool.is_symlink() or hashlib.sha256(tool.read_bytes()).hexdigest() != lock['binary_sha256']:
            raise RuntimeError('existing native tool differs; preserve it for review')
        return
    with urllib.request.urlopen(url, timeout=45) as response:
        archive = response.read(64 * 1024 * 1024 + 1)
    if len(archive) > 64 * 1024 * 1024 or hashlib.sha512(archive).hexdigest() != lock['archive_sha512']:
        raise RuntimeError('official archive SHA512 mismatch or size exceeded')
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as bundle:
        member = bundle.getmember('caddy')
        if not member.isfile() or member.size > 100 * 1024 * 1024:
            raise RuntimeError('invalid native binary archive member')
        binary = bundle.extractfile(member).read()
    if hashlib.sha256(binary).hexdigest() != lock['binary_sha256']:
        raise RuntimeError('extracted native tool SHA256 mismatch')
    fd = os.open(tool, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o700)
    with os.fdopen(fd, 'wb') as output:
        output.write(binary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--install-tool', action='store_true', help='Install the pinned official native Caddy into ignored .local/tools')
    args = parser.parse_args()
    result = {'kind': 'protocol_double', 'checked_at': datetime.now(timezone.utc).isoformat(),
              'result': 'FAIL', 'checks': [], 'limits': 'Real native Caddy + synthetic HTTP upstream only; Gitea/PG/Compose and SSH NOT_RUN'}
    process = None
    server = None
    log = None
    try:
        tool = ROOT / '.local/tools/caddy'
        lock = json.loads((ROOT / 'tools.lock.json').read_text())['caddy_native']
        result['input_sha256'] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in ('Caddyfile','check_proxy.py','tools.lock.json')}
        result['native_binary_sha256'] = lock['binary_sha256']
        if args.install_tool:
            install_tool(lock)
        if hashlib.sha256(tool.read_bytes()).hexdigest() != lock['binary_sha256']:
            raise RuntimeError('native tool hash differs from reviewed lock')
        working = ROOT / '.local' / ('proxy-check-' + os.urandom(4).hex())
        working.mkdir(mode=0o700)
        https_port, health_port = free_port(), free_port()
        server = ThreadingHTTPServer(('127.0.0.1', 0), Upstream)
        upstream_port = server.server_port
        threading.Thread(target=server.serve_forever, daemon=True).start()
        config = (ROOT / 'Caddyfile').read_text().replace(':8443 {', ':' + str(https_port) + ' {')
        config = config.replace('127.0.0.1:8080', '127.0.0.1:' + str(health_port))
        config = config.replace('gitea:3000', '127.0.0.1:' + str(upstream_port))
        config = config.replace('{\n', '{\n\tdefault_bind 127.0.0.1\n', 1)
        config_file = working / 'Caddyfile'
        config_file.write_text(config)
        env = dict(os.environ, PLATFORM_HOST='localhost', HTTPS_PORT=str(https_port),
                   XDG_DATA_HOME=str(working / 'data'), XDG_CONFIG_HOME=str(working / 'config'))
        adapted = subprocess.run([str(tool), 'adapt', '--config', str(config_file), '--adapter', 'caddyfile'], env=env, capture_output=True, text=True, timeout=20)
        if adapted.returncode:
            raise RuntimeError('native proxy adapt failed')
        listeners = [address for server_config in json.loads(adapted.stdout)['apps']['http']['servers'].values() for address in server_config['listen']]
        if len(listeners) != 2 or any(not address.startswith('127.0.0.1:') for address in listeners):
            raise RuntimeError('native probe must bind only IPv4 loopback')
        result['checks'].append({'step': 'native listeners restricted to loopback', 'result': 'PASS'})
        checked = subprocess.run([str(tool), 'validate', '--config', str(config_file), '--adapter', 'caddyfile'],
                                 env=env, capture_output=True, text=True, timeout=20)
        if checked.returncode:
            # Only operator-authored config/tool output, never service credential logs.
            result['validation_error'] = checked.stderr[-4000:]
            raise RuntimeError('Caddyfile rejected by pinned native Caddy')
        result['checks'].append({'step': 'pinned Caddy validate', 'result': 'PASS'})
        log = (working / 'caddy.log').open('w')
        process = subprocess.Popen([str(tool), 'run', '--config', str(config_file), '--adapter', 'caddyfile'], env=env, stdout=log, stderr=log)
        ca = working / 'data/caddy/pki/authorities/local/root.crt'
        deadline = time.monotonic() + 15
        context = None
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError('native Caddy exited before readiness')
            if ca.exists():
                try:
                    context = ssl.create_default_context(cafile=str(ca))
                    if fetch(https_port, '/api/healthz', 'GET', context) == 200:
                        break
                except (OSError, ssl.SSLError):
                    pass
            time.sleep(.1)
        else:
            raise RuntimeError('native Caddy readiness timed out')
        cases = [('/', 'GET', 200), ('/api/v1/version', 'GET', 200), ('/api/healthz', 'HEAD', 200),
                 ('/api/v1/user', 'GET', 200), ('/api/v1/user', 'POST', 403),
                 ('/api/v1/user?sudo=b02-local-admin', 'GET', 403), ('/api/v1/user/tokens', 'GET', 403),
                 ('/assets/css/index.css?v=1', 'GET', 200), ('/repo/create', 'GET', 403),
                 ('/api/v1/user/repos', 'POST', 403), ('/user/login', 'POST', 200),
                 ('/user/logout', 'POST', 403), ('/user/logout', 'GET', 200),
                 ('/%61pi/v1/version', 'GET', 403), ('//api/v1/version', 'GET', 403),
                 ('/x/../api/v1/version', 'GET', 403), ('/assets/../repo/create', 'GET', 403),
                 ('/assets/%2e%2e/repo/create', 'GET', 403), ('/api/v1/version?x=1', 'GET', 403)]
        for path, method, expected in cases:
            actual = fetch(https_port, path, method, context)
            result['checks'].append({'path': path, 'method': method, 'expected': expected,
                                     'actual': actual, 'result': 'PASS' if actual == expected else 'FAIL'})
            if actual != expected:
                raise RuntimeError('proxy allowlist case failed')
        for path in ('/user/login', '/user/logout'):
            for origin in (None, 'null', 'https://outside.example.invalid', 'https://localhost:' + str(https_port) + '.evil.invalid'):
                actual = fetch(https_port, path, 'POST' if path.endswith('login') else 'GET', context, origin)
                result['checks'].append({'path': path, 'origin': origin, 'actual': actual, 'expected': 403,
                                         'result': 'PASS' if actual == 403 else 'FAIL'})
                if actual != 403:
                    raise RuntimeError('session origin protection failed')
        try:
            fetch(https_port, '/', 'GET', ssl.create_default_context())
        except ssl.SSLCertVerificationError:
            result['checks'].append({'step': 'untrusted CA rejected', 'result': 'PASS'})
        else:
            raise RuntimeError('untrusted CA unexpectedly accepted')
        result['result'] = 'PASS'
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired, tarfile.TarError, urllib.error.URLError) as e:
        result['reason'] = str(e) if isinstance(e, RuntimeError) else type(e).__name__
    finally:
        if process:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        if server:
            server.shutdown()
            server.server_close()
        if log:
            log.close()
    if args.report:
        args.report.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
