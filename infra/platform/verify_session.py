#!/usr/bin/env python3
"""Real native Gitea login/logout, CSRF and stale-session checks; no repository writes."""
import argparse
from datetime import datetime, timezone
import http.cookiejar
import hashlib
import json
from pathlib import Path
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request

import manage


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def require_status(status, expected, step):
    if status != expected:
        raise manage.Refused(step + ': unexpected HTTP status ' + str(status))


def authenticated_page(body, username):
    text = body.decode('utf-8')
    return 'href="/user/logout"' in text and ('href="/' + username + '"') in text


def verify():
    manage.check()
    manage.require_engine()
    manage.export_ca()
    credential = manage.LOCAL / 'onboarding/b02-c-client.json'
    manage.secure_path(credential)
    account = json.loads(credential.read_text())
    if account.get('username') != 'b02-c-client':
        raise manage.Refused('session test requires the owned non-admin test account')
    context = ssl.create_default_context(cafile=str(manage.LOCAL / 'ca.crt'))
    jar = http.cookiejar.CookieJar()
    def opener(cookies=True):
        handlers = [urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context), NoRedirect()]
        if cookies:
            handlers.append(urllib.request.HTTPCookieProcessor(jar))
        return urllib.request.build_opener(*handlers)
    client = opener()
    def request(path, data=None, stale=None, foreign_origin=False):
        headers = {'Origin': 'https://localhost:8443', 'Referer': 'https://localhost:8443/user/login', 'Sec-Fetch-Site': 'same-origin'}
        if foreign_origin:
            headers.update(Origin='https://outside.example.invalid', Referer='https://outside.example.invalid/',
                           **{'Sec-Fetch-Site': 'cross-site'})
        if stale is not None:
            headers['Cookie'] = stale
        req = urllib.request.Request('https://localhost:8443' + path,
                data=urllib.parse.urlencode(data).encode() if data is not None else None, headers=headers)
        try:
            with (opener(False) if stale is not None else client).open(req, timeout=10) as response:
                return response.status, response.read(2 * 1024**2)
        except urllib.error.HTTPError as error:
            return error.code, error.read(2 * 1024**2)
    require_status(request('/api/v1/user')[0], 401, 'anonymous identity')
    require_status(request('/user/login', {'user_name': account['username'], 'password': account['password']}, foreign_origin=True)[0], 403, 'cross-origin CSRF rejection')
    require_status(request('/user/login')[0], 200, 'native login form')
    require_status(request('/user/login', {'user_name': account['username'], 'password': 'deliberately_wrong_b02_password'})[0], 200, 'wrong password form')
    require_status(request('/api/v1/user')[0], 401, 'wrong password must not create authenticated session')
    if b'href="/user/logout"' in request('/')[1]:
        raise manage.Refused('wrong password created a native authenticated session')
    require_status(request('/user/login', {'user_name': account['username'], 'password': account['password']})[0], 303, 'correct login')
    status, body = request('/')
    require_status(status, 200, 'authenticated session page')
    if not authenticated_page(body, account['username']):
        raise manage.Refused('authenticated page lacks owned user identity and logout link')
    req = urllib.request.Request('https://localhost:8443/api/v1/user'); jar.add_cookie_header(req)
    old_cookie = req.get_header('Cookie')
    if not old_cookie:
        raise manage.Refused('no authenticated cookie available to verify invalidation')
    require_status(request('/user/logout', foreign_origin=True)[0], 403, 'cross-site logout rejected')
    require_status(request('/user/logout')[0], 303, 'logout')
    for stale in (None, old_cookie):
        status, body = request('/', stale=stale)
        require_status(status, 200, 'logged-out public page')
        if authenticated_page(body, account['username']) or b'href="/user/logout"' in body:
            raise manage.Refused('logged-out or replayed session still authenticates')
    return {'kind': 'real_native_login_logout', 'checked_at': datetime.now(timezone.utc).isoformat(), 'result': 'PASS',
            'input_sha256': {name: hashlib.sha256((manage.ROOT / name).read_bytes()).hexdigest()
                              for name in ('Caddyfile', 'verify_session.py')},
            'checks': ['cross-origin CSRF request rejected', 'wrong password does not authenticate',
                       'correct password authenticates non-admin fixture over verified TLS',
                       'cross-site logout rejected; same-origin GET logout invalidates original session cookie server-side'],
            'limits': ['No cookie/password/token exported', 'No public registration or repository writes opened',
                       'Native Gitea session only; no OAuth/SSO/extension-service or full five-role ACL acceptance']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    try:
        report = verify()
    except (manage.Refused, OSError, ValueError, KeyError, manage.configparser.Error) as error:
        report = {'kind': 'real_native_login_logout', 'result': 'FAIL',
                  'reason': str(error) if isinstance(error, manage.Refused) else type(error).__name__}
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
