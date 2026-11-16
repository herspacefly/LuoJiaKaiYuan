"""Independent D02 ACL observations against an owned B03 disposable stack.

Only generated text, local commits and official Gitea interfaces are used. Raw
server bodies, Git diagnostics, passwords, cookies and tokens never enter reports.
"""
from __future__ import annotations

import base64
import html
import hashlib
import http.cookiejar
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

import verify_collaboration as b03
from luojia_gitea.client import Client, GiteaError


ROLES = ('anonymous', 'nonmember', 'read', 'write', 'admin')
VISIBILITIES = ('public', 'private')


def expected_read(role, visibility, transport):
    if role not in ROLES or visibility not in VISIBILITIES or transport not in ('api', 'web', 'https', 'ssh'):
        raise ValueError('INVALID_MATRIX_COORDINATE')
    return role != 'anonymous' if transport == 'ssh' and visibility == 'public' else (
        visibility == 'public' or role in ('read', 'write', 'admin'))


def expected_write(role):
    if role not in ROLES:
        raise ValueError('INVALID_ROLE')
    return role in ('write', 'admin')


def expected_api_denial(role, visibility):
    if visibility == 'private' and role in ('anonymous', 'nonmember'):
        return 404
    return 401 if role == 'anonymous' else 403


def expected_merge_status(role, visibility):
    if expected_write(role):
        return 200
    if visibility == 'private' and role in ('anonymous', 'nonmember'):
        return 404
    return 401 if role == 'anonymous' else 405


def permission_bits(role):
    if role not in ROLES:
        raise ValueError('INVALID_ROLE')
    return {'admin': role == 'admin', 'push': expected_write(role),
            'pull': role in ('read', 'write', 'admin')}


def team_authority(team):
    fields = ('permission', 'units', 'units_map', 'includes_all_repositories', 'can_create_org_repo')
    authority = {key: team.get(key) for key in fields}
    b03.require(isinstance(authority['units'], list)
                and all(isinstance(unit, str) for unit in authority['units']), 'D02_TEAM_UNITS_SHAPE')
    # REST serializes units without a stable order. Sorting changes no authority
    # or multiplicity; permission values and every unit capability stay exact.
    authority['units'] = sorted(authority['units'])
    return authority


def assert_git_outcome(result, allowed):
    if allowed:
        b03.require_git_success(result, 'D02_GIT_ALLOWED')
    else:
        try:
            b03.require_git_rejection(result, 'D02_GIT_DENIED')
        except b03.manage.Refused:
            # Gitea 28 serv.go emits the requested mode: receive-pack says
            # "write" where the reused B03 clone classifier only knew "read".
            output = (result.stdout + '\n' + result.stderr).lower()
            transport_errors = ('could not resolve host', 'connection refused', 'operation timed out',
                                'network is unreachable', 'host key verification failed', 'ssl certificate problem')
            b03.require(result.returncode != 0 and 'has no "write" permission' in output
                        and not any(marker in output for marker in transport_errors), 'D02_GIT_DENIAL_UNCLASSIFIED')
    return {'exit_code': result.returncode, 'expected': 'allow' if allowed else 'deny',
            'rejection_kind': None if allowed else 'authentication_or_repository_policy'}


def record(report, case_id, *, role, transport, visibility, operation, **metadata):
    report['checks'].append({'id': case_id, 'category': 'real_integration', 'result': 'PASS',
                             'role': role, 'transport': transport, 'visibility': visibility,
                             'operation': operation, **metadata})
    report.pop('active_case', None)


def begin(report, case_id, role, transport, visibility, operation):
    report['active_case'] = {'id': case_id, 'role': role, 'transport': transport,
                            'visibility': visibility, 'operation': operation, 'result': 'FAIL'}


def repository(ctx, visibility):
    return getattr(ctx, visibility + '_repository', visibility + '-collaboration')


def api_path(ctx, visibility):
    return f'/api/v1/repos/{ctx.organization}/{repository(ctx, visibility)}'


def token(ctx, role):
    return None if role == 'anonymous' else ctx.accounts[role]['token']


def server_error_category(payload):
    """Classify an upstream failure without exporting its arbitrary body."""
    message = payload.get('message', '') if isinstance(payload, dict) else payload
    message = message.lower() if isinstance(message, str) else ''
    for markers, category in (
            (('permission denied', 'access denied'), 'filesystem_permission'),
            (('no such file', 'object does not exist', 'branch does not exist', 'repository not found'),
             'repository_object_unavailable'),
            (('database', 'connection refused', 'connection reset'), 'dependency_unavailable'),
            (('no space left', 'disk quota'), 'storage_unavailable'),
            (('panic', 'nil pointer'), 'server_panic')):
        if any(marker in message for marker in markers):
            return category
    return 'unclassified'


def request(ctx, method, path, *, role='bootstrap', body=None, statuses=(200,)):
    if hasattr(ctx, '_d02_report'):
        ctx._d02_report['active_request'] = {'role': role, 'method': method, 'path': path}
    response = ctx.api.request(method, path, token=token(ctx, role), body=body, expected=tuple(range(100, 600)))
    if hasattr(ctx, '_d02_report'):
        ctx._d02_report['active_request']['http_status'] = response[0]
        if response[0] >= 500:
            ctx._d02_report['active_request']['server_error_category'] = server_error_category(response[1])
            encoded = json.dumps(response[1], sort_keys=True, ensure_ascii=False).encode()
            ctx._d02_report['active_request']['error_body_sha256'] = hashlib.sha256(encoded).hexdigest()
        if path.endswith('/merge') and response[0] >= 400 and isinstance(response[1], dict):
            known_errors = {'User not allowed to merge PR': 'merge_permission',
                            'Please try again later': 'merge_check_pending',
                            'The PR is already merged': 'already_merged',
                            'Work in progress PRs cannot be merged': 'work_in_progress'}
            ctx._d02_report['active_request']['merge_error'] = known_errors.get(response[1].get('message'), 'unclassified')
            reasons = {'Does not have enough approvals': 'approvals_missing',
                       'The head branch is behind the base branch': 'outdated_branch',
                       'Not all required status checks successful': 'status_checks',
                       'There are requested changes': 'changes_requested',
                       'There are official review requests': 'review_requests'}
            for suffix, category in reasons.items():
                message = response[1].get('message')
                if isinstance(message, str) and message.endswith(suffix):
                    ctx._d02_report['active_request']['merge_error'] = category
    b03.require(response[0] in statuses, 'D02_UNEXPECTED_HTTP_STATUS')
    return response


def branch(ctx, visibility, name):
    status, data, _ = request(ctx, 'GET', api_path(ctx, visibility) + '/branches/' + name,
                              statuses=(200, 404))
    return data['commit']['id'] if status == 200 else None


def wait_for_pull_ready(ctx, path, head, timeout=10):
    """Wait on bounded GETs for Gitea's asynchronous merge check; never retry POST."""
    deadline = time.monotonic() + timeout
    polls = 0
    while True:
        _, current, _ = request(ctx, 'GET', path, role='admin')
        polls += 1
        b03.require(current.get('head', {}).get('sha') == head and current.get('merged') is False
                    and current.get('state') == 'open', 'D02_PR_CANDIDATE_CHANGED')
        if current.get('mergeable') is True:
            return polls
        b03.require(time.monotonic() < deadline, 'D02_PR_CHECK_NOT_READY')
        time.sleep(.2)


def check_fixture_read(ctx, data, visibility):
    b03.require(isinstance(data, dict) and data.get('private') is (visibility == 'private')
                and data.get('owner', {}).get('login') == ctx.organization
                and data.get('name') == repository(ctx, visibility), 'D02_WRONG_REPOSITORY_OWNER')


def web_principal(body):
    """Read the signed-in user's settings field, never a public navbar link."""
    class Principal(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.values = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == 'input' and attrs.get('id') == 'username' and attrs.get('name') == 'name':
                self.values.append(attrs.get('value'))
    parser = Principal()
    parser.feed(body.decode('utf-8', errors='strict'))
    return parser.values[0] if len(parser.values) == 1 else None


def make_web(ctx, role):
    """Return a request closure preserving exactly one role's native cookie jar."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=str(ctx.folder / 'ca.crt'))),
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), b03.NoRedirect())
    base = f'https://localhost:{ctx.stack.https_port}'

    def web(path, data=None):
        report = getattr(ctx, '_d02_report', None)
        if report is not None:
            report['active_web'] = {'role': role, 'method': 'GET' if data is None else 'POST', 'path': path}
        req = urllib.request.Request(base + path, headers={'Origin': base, 'Referer': base + '/user/login',
            'Sec-Fetch-Site': 'same-origin'},
            data=None if data is None else urllib.parse.urlencode(data).encode())
        try:
            with opener.open(req, timeout=20) as response:
                web.last_location = response.headers.get('Location', '')
                if report is not None:
                    report['active_web']['http_status'] = response.status
                return response.status, response.read(b03.MAX_HTTP_BODY)
        except urllib.error.HTTPError as error:
            web.last_location = error.headers.get('Location', '')
            if report is not None:
                report['active_web']['http_status'] = error.code
            return error.code, error.read(b03.MAX_HTTP_BODY)
    web.last_location = ''
    if role != 'anonymous':
        if hasattr(ctx, '_d02_report'):
            begin(ctx._d02_report, 'native-cookie-' + role, role, 'web', 'private', 'identity')
        status, _ = web('/user/login', {'user_name': ctx.accounts[role]['username'],
                                      'password': ctx.accounts[role]['password']})
        b03.require(status == 303, 'D02_NATIVE_LOGIN_FAILED')
        # API v1 buildAuthGroup intentionally has no Session auth method and is
        # not an endpoint for verifying native browser cookies. The protected
        # profile form renders SignedUser.Name, unlike a public profile link.
        status, identity = web('/user/settings')
        b03.require(status == 200 and web_principal(identity) == ctx.accounts[role]['username'],
                    'D02_COOKIE_WRONG_PRINCIPAL')
    return web


def wrong_key(ctx):
    key = ctx.folder / 'd02-unregistered-ed25519'
    b03.require(not key.exists(), 'D02_WRONG_KEY_PATH_EXISTS')
    result = b03.manage.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)])
    b03.require(result.returncode == 0, 'D02_WRONG_KEY_GENERATION_FAILED')
    key.chmod(0o600)
    return key


def git_env(ctx, role, transport, unregistered):
    account = None if role == 'anonymous' else ctx.accounts[role]
    if transport == 'https':
        return b03.git_env(account, ca_file=ctx.folder / 'ca.crt')
    if account is None:
        account = {**ctx.accounts['read'], 'key': unregistered}
    return b03.git_env(account, ctx.stack.ssh_port, ctx.known_hosts)


def remote(ctx, role, visibility, transport):
    name = repository(ctx, visibility)
    if transport == 'ssh':
        return b03.ssh_remote(ctx.organization, name)
    return b03.http_remote(ctx.stack.https_port, None if role == 'anonymous' else ctx.accounts[role],
                           ctx.organization, name)


def assert_actor_boundaries(ctx, report):
    _, teams, _ = request(ctx, 'GET', f'/api/v1/orgs/{ctx.organization}/teams')
    owners = [team for team in teams if team['name'] == 'Owners']
    b03.require(len(owners) == 1, 'D02_OWNER_TEAM_AMBIGUOUS')
    _, members, _ = request(ctx, 'GET', f'/api/v1/teams/{owners[0]["id"]}/members')
    owner_names = {member['login'] for member in members}
    ids = set()
    for role in ROLES[1:]:
        begin(report, 'identity-' + role, role, 'api', 'private', 'identity')
        status, identity, _ = request(ctx, 'GET', '/api/v1/user', role=role)
        b03.require(identity.get('is_admin') is False and identity.get('login') == ctx.accounts[role]['username']
                    and identity['login'] not in owner_names and identity['id'] not in ids,
                    'D02_TEST_ACTOR_HAS_UNEXPECTED_AUTHORITY')
        ids.add(identity['id'])
        record(report, 'identity-' + role, role=role, transport='api', visibility='private',
               operation='identity', method='GET', request='/api/v1/user', http_status=status,
               site_admin=False, organization_owner=False, principal_id=identity['id'])


def api_matrix(ctx, report):
    seed_sha = b03.require_git_success(b03.git_run(['-C', str(ctx.seed), 'rev-parse', 'HEAD']), 'D02_SEED_SHA')
    for visibility in VISIBILITIES:
        base = api_path(ctx, visibility)
        for role in ROLES:
            begin(report, f'api-{visibility}-{role}-read', role, 'api', visibility, 'read')
            allowed = expected_read(role, visibility, 'api')
            status, data, _ = request(ctx, 'GET', base, role=role, statuses=(200, 404))
            b03.require(status == (200 if allowed else 404), 'D02_API_READ_STATUS')
            if allowed:
                check_fixture_read(ctx, data, visibility)
                if role in ('read', 'write', 'admin'):
                    b03.require(data.get('permissions') == permission_bits(role), 'D02_API_PERMISSION_BITS')
                _, content, _ = request(ctx, 'GET', base + '/contents/README.md', role=role)
                b03.require(base64.b64decode(content['content']) == (ctx.seed / 'README.md').read_bytes(),
                            'D02_API_CONTENT_MISMATCH')
            else:
                _, missing, _ = request(ctx, 'GET', base.rsplit('/', 1)[0] + '/d02-does-not-exist',
                                         role=role, statuses=(404,))
                b03.require(data == missing, 'D02_PRIVATE_EXISTENCE_DIFFERENTIAL')
            record(report, f'api-{visibility}-{role}-read', role=role, transport='api', visibility=visibility,
                   operation='read', method='GET', request=base, http_status=status,
                   expected='allow' if allowed else 'deny', ownership_verified=allowed)
            ref = 'd02-api-' + role + '-' + visibility
            begin(report, f'api-{visibility}-{role}-write', role, 'api', visibility, 'write')
            b03.require(branch(ctx, visibility, ref) is None, 'D02_API_REF_PREEXISTS')
            status, _, _ = request(ctx, 'POST', base + '/branches', role=role,
                body={'new_branch_name': ref, 'old_branch_name': 'main'}, statuses=(201, 401, 403, 404))
            allowed = expected_write(role)
            b03.require(status == (201 if allowed else expected_api_denial(role, visibility)), 'D02_API_WRITE_STATUS')
            actual = branch(ctx, visibility, ref)
            b03.require(actual == (seed_sha if allowed else None), 'D02_API_WRITE_STATE')
            record(report, f'api-{visibility}-{role}-write', role=role, transport='api', visibility=visibility,
                   operation='write', method='POST', request=base + '/branches', http_status=status,
                   expected='allow' if allowed else 'deny', ref=ref, ref_after=actual)


def web_matrix(ctx, report, sessions):
    for visibility in VISIBILITIES:
        name = repository(ctx, visibility)
        base = f'/{ctx.organization}/{name}'
        # Positive writes run first to establish working form/session/CSRF controls.
        for role in ('write', 'admin', 'read', 'nonmember', 'anonymous'):
            begin(report, f'web-{visibility}-{role}-read', role, 'web', visibility, 'read')
            web = sessions[role]
            status, body = web(base + '/src/branch/main/README.md')
            allowed = expected_read(role, visibility, 'web')
            b03.require(status == (200 if allowed else 404), 'D02_WEB_READ_STATUS')
            marker = html.escape((ctx.seed / 'README.md').read_text().strip().splitlines()[-1]).encode()
            if allowed:
                b03.require(marker in body, 'D02_WEB_CONTENT_MISSING')
            else:
                b03.require(marker not in body, 'D02_WEB_PRIVATE_CONTENT_DISCLOSED')
            record(report, f'web-{visibility}-{role}-read', role=role, transport='web', visibility=visibility,
                   operation='read', method='GET', request=base + '/src/branch/main/README.md',
                   http_status=status, expected='allow' if allowed else 'deny', cookie_principal=role)
            ref = f'd02-web-{role}-{visibility}'
            begin(report, f'web-{visibility}-{role}-write', role, 'web', visibility, 'write')
            b03.require(branch(ctx, visibility, ref) is None, 'D02_WEB_REF_PREEXISTS')
            target = base + '/_new/main/'
            page_status, page = web(target)
            fields = {'tree_path': f'd02-{role}.txt', 'content': 'D02 harmless native Web ACL fixture.\n',
                'commit_summary': 'test: D02 native Web ACL', 'commit_choice': 'commit-to-new-branch',
                'new_branch_name': ref, 'last_commit': branch(ctx, visibility, 'main')}
            match = re.search(rb'name="_csrf"[^>]*value="([^"]+)"', page)
            if match:
                fields['_csrf'] = html.unescape(match[1].decode())
            status, response = web(target, fields)
            actual = branch(ctx, visibility, ref)
            allowed = expected_write(role)
            if allowed:
                b03.require(page_status == 200 and status == 200 and actual is not None, 'D02_WEB_WRITE_FAILED')
                try:
                    parsed = json.loads(response)
                except ValueError:
                    raise b03.manage.Refused('D02_WEB_WRITE_INVALID_RESPONSE') from None
                b03.require(isinstance(parsed, dict) and bool(parsed.get('redirect')), 'D02_WEB_WRITE_NO_REDIRECT')
                _, content, _ = request(ctx, 'GET', api_path(ctx, visibility) + f'/contents/d02-{role}.txt?ref={ref}')
                b03.require(base64.b64decode(content['content']).decode() == fields['content'], 'D02_WEB_WRITE_WRONG_CONTENT')
            else:
                b03.require(status in ((303,) if role == 'anonymous' else (403, 404)) and actual is None,
                            'D02_WEB_WRITE_UNEXPECTEDLY_ALLOWED')
                if role == 'anonymous':
                    b03.require(urllib.parse.urlsplit(web.last_location).path == '/user/login',
                                'D02_WEB_ANONYMOUS_NOT_LOGIN_REDIRECT')
                # Form errors from CSRF are not ACL evidence: native same-origin requests
                # and established positive writes share the exact request implementation.
                b03.require(b'csrf' not in response.lower(), 'D02_WEB_DENIAL_ONLY_CSRF')
            record(report, f'web-{visibility}-{role}-write', role=role, transport='web', visibility=visibility,
                   operation='write', method='POST', request=target, http_status=status, form_get_status=page_status,
                   expected='allow' if allowed else 'deny', ref=ref, ref_after=actual, cookie_principal=role)
            begin(report, f'web-{visibility}-{role}-settings', role, 'web', visibility, 'settings')
            status, _ = web(base + '/settings')
            b03.require(status == (200 if role == 'admin' else 303 if role == 'anonymous' else 404),
                        'D02_WEB_SETTINGS_STATUS')
            record(report, f'web-{visibility}-{role}-settings', role=role, transport='web', visibility=visibility,
                   operation='settings', method='GET', request=base + '/settings', http_status=status,
                   expected='allow' if role == 'admin' else 'deny')


def git_matrix(ctx, report, unregistered):
    seed_sha = b03.require_git_success(b03.git_run(['-C', str(ctx.seed), 'rev-parse', 'HEAD']), 'D02_SEED_SHA')
    clones = ctx.folder / 'd02-clones'
    clones.mkdir(mode=0o700)
    for transport in ('https', 'ssh'):
        for visibility in VISIBILITIES:
            for role in ROLES:
                begin(report, f'{transport}-{visibility}-{role}-read', role, transport, visibility, 'read')
                endpoint = remote(ctx, role, visibility, transport)
                env = git_env(ctx, role, transport, unregistered)
                destination = clones / f'{transport}-{visibility}-{role}'
                result = b03.git_run(['clone', '--no-checkout', endpoint, str(destination)], env=env, timeout=90)
                allowed = expected_read(role, visibility, transport)
                outcome = assert_git_outcome(result, allowed)
                if allowed:
                    actual = b03.require_git_success(b03.git_run(['-C', str(destination), 'rev-parse', 'HEAD']),
                                                      'D02_CLONE_SHA')
                    b03.require(actual == seed_sha, 'D02_CLONE_WRONG_COMMIT')
                    content = b03.require_git_success(b03.git_run(['-C', str(destination), 'show', 'HEAD:README.md']),
                                                       'D02_CLONE_CONTENT')
                    b03.require(content == (ctx.seed / 'README.md').read_text().strip(), 'D02_CLONE_WRONG_CONTENT')
                record(report, f'{transport}-{visibility}-{role}-read', role=role, transport=transport,
                       visibility=visibility, operation='read', command='git clone --no-checkout',
                       repository_owner=ctx.organization, **outcome)
                ref = f'd02-{transport}-{visibility}-{role}'
                begin(report, f'{transport}-{visibility}-{role}-write', role, transport, visibility, 'write')
                b03.require(branch(ctx, visibility, ref) is None, 'D02_GIT_REF_PREEXISTS')
                result = b03.git_run(['-C', str(ctx.seed), 'push', endpoint, f'HEAD:refs/heads/{ref}'],
                                      env=env, timeout=90)
                allowed = expected_write(role)
                outcome = assert_git_outcome(result, allowed)
                actual = branch(ctx, visibility, ref)
                b03.require(actual == (seed_sha if allowed else None), 'D02_GIT_WRITE_STATE')
                record(report, f'{transport}-{visibility}-{role}-write', role=role, transport=transport,
                       visibility=visibility, operation='write', command='git push HEAD:refs/heads/<owned-ref>',
                       ref=ref, ref_after=actual, repository_owner=ctx.organization, **outcome)


def administration_boundaries(ctx, report):
    for visibility in VISIBILITIES:
        base = api_path(ctx, visibility)
        _, before, _ = request(ctx, 'GET', base)
        for role in ROLES:
            begin(report, f'api-{visibility}-{role}-settings', role, 'api', visibility, 'settings')
            description = f'D02 setting by {role}'
            status, _, _ = request(ctx, 'PATCH', base, role=role, body={'description': description},
                                    statuses=(200, 401, 403, 404))
            expected = 200 if role == 'admin' else expected_api_denial(role, visibility)
            b03.require(status == expected, 'D02_API_SETTINGS_STATUS')
            _, actual, _ = request(ctx, 'GET', base)
            b03.require(actual['description'] == (description if role == 'admin' else before['description']),
                        'D02_API_SETTINGS_STATE')
            before = actual
            record(report, f'api-{visibility}-{role}-settings', role=role, transport='api', visibility=visibility,
                   operation='settings', method='PATCH', request=base, http_status=status,
                   expected='allow' if role == 'admin' else 'deny', state_verified=True)
    path = f'/api/v1/teams/{ctx.team_ids["writers"]}'
    begin(report, 'writer-escalation-denied', 'write', 'api', 'private', 'escalation')
    _, before_team, _ = request(ctx, 'GET', path)
    status, _, _ = request(ctx, 'PATCH', path, role='write', body={'permission': 'admin'}, statuses=(403,))
    _, actual, _ = request(ctx, 'GET', path)
    # B03 uses unit-level team permissions. Its top-level mode can be "none"
    # while repo.code is writable; compare the real baseline, then independently
    # assert repository capability bits rather than inventing a top-level mode.
    before_authority = team_authority(before_team)
    after_authority = team_authority(actual)
    report['active_case'].update(team_authority_before=before_authority, team_authority_after=after_authority)
    b03.require(after_authority == before_authority, 'D02_WRITER_ESCALATION_APPLIED')
    _, capabilities, _ = request(ctx, 'GET', api_path(ctx, 'private'), role='write')
    b03.require(capabilities.get('permissions') == permission_bits('write'), 'D02_WRITER_ESCALATION_CAPABILITIES')
    record(report, 'writer-escalation-denied', role='write', transport='api', visibility='private',
           operation='escalation', method='PATCH', request=path, http_status=status,
           team_authority_before=before_authority, team_authority_after=after_authority,
           repository_permissions_after=capabilities['permissions'])
    begin(report, 'admin-unassigned-private-denied', 'admin', 'api', 'private', 'unassigned')
    request(ctx, 'POST', f'/api/v1/orgs/{ctx.organization}/repos', body={'name': 'd02-unassigned',
            'private': True, 'auto_init': False}, statuses=(201,))
    path = f'/api/v1/repos/{ctx.organization}/d02-unassigned'
    status, _, _ = request(ctx, 'GET', path, role='admin', statuses=(404,))
    record(report, 'admin-unassigned-private-denied', role='admin', transport='api', visibility='private',
           operation='unassigned', method='GET', request=path, http_status=status)


def revoke_roles(ctx, report, sessions, unregistered):
    for role, team_name in (('read', 'readers'), ('write', 'writers'), ('admin', 'administrators')):
        path = f'/api/v1/teams/{ctx.team_ids[team_name]}/members/{ctx.accounts[role]["username"]}'
        request(ctx, 'DELETE', path, statuses=(204,))
        try:
            for visibility in VISIBILITIES:
                for transport in ('api', 'web', 'https', 'ssh'):
                    begin(report, f'revoke-{role}-{visibility}-{transport}', role, transport, visibility, 'revoke-read')
                    allowed = visibility == 'public'
                    if transport == 'api':
                        status, _, _ = request(ctx, 'GET', api_path(ctx, visibility), role=role, statuses=(200, 404))
                        b03.require(status == (200 if allowed else 404), 'D02_REVOKED_API_READ')
                        outcome = {'http_status': status}
                    elif transport == 'web':
                        status, _ = sessions[role](f'/{ctx.organization}/{repository(ctx, visibility)}/src/branch/main/README.md')
                        b03.require(status == (200 if allowed else 404), 'D02_REVOKED_WEB_READ')
                        outcome = {'http_status': status, 'same_original_cookie': True}
                    else:
                        result = b03.git_run(['ls-remote', remote(ctx, role, visibility, transport), 'refs/heads/main'],
                            env=git_env(ctx, role, transport, unregistered), timeout=60)
                        outcome = assert_git_outcome(result, allowed)
                        # Public readability survives membership removal; verify
                        # that the original transport credential lost write too.
                        rejected_ref = f'd02-revoked-{role}-{visibility}-{transport}'
                        b03.require(branch(ctx, visibility, rejected_ref) is None, 'D02_REVOKED_GIT_REF_PREEXISTS')
                        pushed = b03.git_run(['-C', str(ctx.seed), 'push',
                            remote(ctx, role, visibility, transport), 'HEAD:refs/heads/' + rejected_ref],
                            env=git_env(ctx, role, transport, unregistered), timeout=60)
                        push_outcome = assert_git_outcome(pushed, False)
                        b03.require(branch(ctx, visibility, rejected_ref) is None, 'D02_REVOKED_GIT_WRITE_APPLIED')
                        outcome.update(revoked_push_exit_code=push_outcome['exit_code'],
                                       revoked_push_ref=rejected_ref, ref_before=None, ref_after=None)
                    outcome['expected'] = 'allow' if allowed else 'deny'
                    record(report, f'revoke-{role}-{visibility}-{transport}', role=role, transport=transport,
                           visibility=visibility, operation='revoke-read',
                           same_original_credential=True, **outcome)
                ref = f'd02-revoked-{role}-{visibility}'
                begin(report, f'revoke-{role}-{visibility}-write', role, 'api', visibility, 'revoke-write')
                status, _, _ = request(ctx, 'POST', api_path(ctx, visibility) + '/branches', role=role,
                    body={'new_branch_name': ref, 'old_branch_name': 'main'}, statuses=(403, 404))
                b03.require(branch(ctx, visibility, ref) is None, 'D02_REVOKED_WRITE_APPLIED')
                record(report, f'revoke-{role}-{visibility}-write', role=role, transport='api', visibility=visibility,
                       operation='revoke-write', http_status=status, ref=ref, ref_after=None)
                begin(report, f'revoke-{role}-{visibility}-settings', role, 'api', visibility, 'revoke-settings')
                _, before, _ = request(ctx, 'GET', api_path(ctx, visibility))
                status, _, _ = request(ctx, 'PATCH', api_path(ctx, visibility), role=role,
                    body={'description': 'D02 revoked must fail'}, statuses=(403, 404))
                _, after, _ = request(ctx, 'GET', api_path(ctx, visibility))
                b03.require(after['description'] == before['description'], 'D02_REVOKED_SETTINGS_APPLIED')
                record(report, f'revoke-{role}-{visibility}-settings', role=role, transport='api', visibility=visibility,
                       operation='revoke-settings', http_status=status)
        finally:
            request(ctx, 'PUT', path, statuses=(204,))
            if role == 'admin':
                team = f'/api/v1/teams/{ctx.team_ids[team_name]}'
                request(ctx, 'PATCH', team, body={'permission': 'read'})
                request(ctx, 'PATCH', team, body={'permission': 'admin'})
            _, restored, _ = request(ctx, 'GET', api_path(ctx, 'private'), role=role)
            b03.require(restored['permissions'] == permission_bits(role), 'D02_ROLE_RESTORE_FAILED')


def token_revocation(ctx, report, unregistered):
    role = 'write'
    account = ctx.accounts[role]
    original = account['token']
    begin(report, 'token-revoked-api', role, 'api', 'private', 'revoke-token-api')
    status, before, _ = request(ctx, 'GET', '/api/v1/user', role=role)
    result = b03.git_run(['ls-remote', remote(ctx, role, 'private', 'https'), 'refs/heads/main'],
                         env=git_env(ctx, role, 'https', unregistered))
    assert_git_outcome(result, True)
    positive_ref = 'd02-token-before-revocation'
    result = b03.git_run(['-C', str(ctx.seed), 'push', remote(ctx, role, 'private', 'https'),
                         'HEAD:refs/heads/' + positive_ref], env=git_env(ctx, role, 'https', unregistered))
    assert_git_outcome(result, True)
    b03.require(branch(ctx, 'private', positive_ref) is not None, 'D02_TOKEN_PUSH_POSITIVE_CONTROL')
    path = f'/api/v1/users/{account["username"]}/tokens/{account["token_id"]}'
    encoded = base64.b64encode((account['username'] + ':' + account['password']).encode()).decode()
    req = urllib.request.Request(ctx.api.base + path, method='DELETE', headers={'Authorization': 'Basic ' + encoded})
    with ctx.api.opener.open(req, timeout=20) as response:
        b03.require(response.status == 204, 'D02_TOKEN_REVOKE_FAILED')
    b03.require(account['token'] == original, 'D02_ORIGINAL_TOKEN_CHANGED')
    status, _, _ = request(ctx, 'GET', '/api/v1/user', role=role, statuses=(401,))
    record(report, 'token-revoked-api', role=role, transport='api', visibility='private',
           operation='revoke-token-api', method='GET', request='/api/v1/user', http_status=status,
           before_status=200, same_original_token=True, original_principal_id=before['id'])
    begin(report, 'token-revoked-https', role, 'https', 'private', 'revoke-token-https')
    result = b03.git_run(['ls-remote', remote(ctx, role, 'private', 'https'), 'refs/heads/main'],
                         env=git_env(ctx, role, 'https', unregistered))
    outcome = assert_git_outcome(result, False)
    rejected_ref = 'd02-token-after-revocation'
    b03.require(branch(ctx, 'private', rejected_ref) is None, 'D02_TOKEN_REVOKED_REF_PREEXISTS')
    pushed = b03.git_run(['-C', str(ctx.seed), 'push', remote(ctx, role, 'private', 'https'),
                         'HEAD:refs/heads/' + rejected_ref], env=git_env(ctx, role, 'https', unregistered))
    push_outcome = assert_git_outcome(pushed, False)
    b03.require(branch(ctx, 'private', rejected_ref) is None, 'D02_TOKEN_REVOKED_PUSH_APPLIED')
    record(report, 'token-revoked-https', role=role, transport='https', visibility='private',
           operation='revoke-token-https', same_original_token=True, private_push_exit_code=push_outcome['exit_code'],
           private_push_ref=rejected_ref, ref_before=None, ref_after=None, **outcome)
    begin(report, 'token-revocation-does-not-revoke-ssh', role, 'ssh', 'private', 'ssh-token-independent')
    result = b03.git_run(['ls-remote', remote(ctx, role, 'private', 'ssh'), 'refs/heads/main'],
                         env=git_env(ctx, role, 'ssh', unregistered))
    outcome = assert_git_outcome(result, True)
    record(report, 'token-revocation-does-not-revoke-ssh', role=role, transport='ssh', visibility='private',
           operation='ssh-token-independent', **outcome)


def protection_and_merge(ctx, report, unregistered):
    # Both repositories receive the identical reviewed B03 main protection.
    for visibility in VISIBILITIES:
        base = api_path(ctx, visibility)
        request(ctx, 'POST', base + '/branch_protections', role='admin', body=ctx.policy['branch_policy'], statuses=(201,))
        before = branch(ctx, visibility, 'main')
        tree = b03.require_git_success(b03.git_run(['-C', str(ctx.seed), 'rev-parse', 'HEAD^{tree}']), 'D02_TREE')
        for role in ('write', 'admin'):
            identity = ctx.accounts[role]
            signing = ['-C', str(ctx.seed), '-c', 'gpg.format=ssh', '-c',
                       'user.signingkey=' + str(identity['key']), '-c',
                       'user.name=' + identity['username'], '-c',
                       'user.email=' + identity['username'] + '@example.invalid']
            direct = b03.require_git_success(b03.git_run([*signing, 'commit-tree', '-S', tree, '-p', before,
                              '-m', 'test: D02 signed protected direct push']), 'D02_DIRECT_COMMIT')
            rewrite = b03.require_git_success(b03.git_run([*signing, 'commit-tree', '-S', tree,
                              '-m', 'test: D02 signed actual non-fast-forward rewrite']), 'D02_FORCE_COMMIT')
            ancestry = b03.git_run(['-C', str(ctx.seed), 'merge-base', '--is-ancestor', before, rewrite])
            b03.require(ancestry.returncode == 1, 'D02_FORCE_FIXTURE_IS_FAST_FORWARD')
            for transport in ('https', 'ssh'):
                for operation, candidate, options in (('protect-direct', direct, []), ('protect-force', rewrite, ['--force'])):
                    begin(report, f'{operation}-{visibility}-{role}-{transport}', role, transport, visibility, operation)
                    control_ref = f'd02-control-{operation}-{role}-{transport}'
                    control = b03.git_run(['-C', str(ctx.seed), 'push',
                        remote(ctx, role, visibility, transport), candidate + ':refs/heads/' + control_ref],
                        env=git_env(ctx, role, transport, unregistered), timeout=60)
                    assert_git_outcome(control, True)
                    b03.require(branch(ctx, visibility, control_ref) == candidate, 'D02_SIGNED_CANDIDATE_CONTROL_FAILED')
                    _, commit, _ = request(ctx, 'GET', base + '/git/commits/' + candidate)
                    verification = (commit.get('commit') or {}).get('verification') or commit.get('verification') or {}
                    reason = verification.get('reason')
                    report['active_case']['signature_verification'] = {
                        'verified': verification.get('verified'),
                        'reason': reason if isinstance(reason, str) and re.fullmatch(r'[A-Za-z0-9_. -]{1,120}', reason) else 'unclassified',
                        'signature_present': bool(verification.get('signature')),
                    }
                    b03.require(verification.get('verified') is True, 'D02_SIGNED_CANDIDATE_NOT_VERIFIED')
                    result = b03.git_run(['-C', str(ctx.seed), 'push', *options,
                        remote(ctx, role, visibility, transport), candidate + ':refs/heads/main'],
                        env=git_env(ctx, role, transport, unregistered), timeout=60)
                    outcome = assert_git_outcome(result, False)
                    after = branch(ctx, visibility, 'main')
                    b03.require(after == before, 'D02_PROTECTED_MAIN_CHANGED')
                    record(report, f'{operation}-{visibility}-{role}-{transport}', role=role, transport=transport,
                        visibility=visibility, operation=operation, before_sha=before, after_sha=after,
                        candidate_sha=candidate, non_fast_forward=operation == 'protect-force',
                        signed_candidate=True, same_candidate_unprotected_ref=control_ref,
                        positive_control_exit_code=control.returncode, **outcome)
        # Each role receives a real open, review-approved PR on the same fixture.
        for role in ROLES:
            begin(report, f'merge-{visibility}-{role}', role, 'api', visibility, 'merge')
            name = 'd02-merge-' + visibility + '-' + role
            request(ctx, 'POST', base + '/branches', role='write',
                body={'new_branch_name': name, 'old_branch_name': 'main'}, statuses=(201,))
            request(ctx, 'POST', base + '/contents/' + name + '.txt', role='write', body={
                'branch': name, 'content': base64.b64encode(b'D02 harmless merge ACL fixture.\n').decode(),
                'message': 'test: D02 merge ACL fixture'}, statuses=(201,))
            _, pr, _ = request(ctx, 'POST', base + '/pulls', role='write',
                body={'head': name, 'base': 'main', 'title': 'D02 merge ACL ' + role}, statuses=(201,))
            index = pr['number']
            ready_polls = wait_for_pull_ready(ctx, base + f'/pulls/{index}', pr['head']['sha'])
            request(ctx, 'POST', base + f'/pulls/{index}/reviews', role='admin',
                body={'event': 'APPROVED', 'body': 'D02 independent fixture reviewer',
                      'commit_id': pr['head']['sha']}, statuses=(200,))
            before = branch(ctx, visibility, 'main')
            status, response, _ = request(ctx, 'POST', base + f'/pulls/{index}/merge', role=role,
                body={'do': 'squash', 'head_commit_id': pr['head']['sha']}, statuses=(200, 401, 403, 404, 405))
            allowed = expected_write(role)
            b03.require(status == expected_merge_status(role, visibility), 'D02_MERGE_STATUS')
            if status == 405:
                b03.require(isinstance(response, dict) and response.get('message') == 'User not allowed to merge PR',
                            'D02_MERGE_DENIAL_NOT_ACL')
            after = branch(ctx, visibility, 'main')
            _, actual, _ = request(ctx, 'GET', base + f'/pulls/{index}')
            b03.require(actual.get('merged') is allowed and (after != before) is allowed, 'D02_MERGE_STATE')
            control = {}
            if not allowed:
                # The same already-approved PR and payload must merge for an
                # authorized actor, ruling out conflicts/signature/policy 405s.
                control_status, _, _ = request(ctx, 'POST', base + f'/pulls/{index}/merge', role='admin',
                    body={'do': 'squash', 'head_commit_id': pr['head']['sha']}, statuses=(200,))
                control_sha = branch(ctx, visibility, 'main')
                _, control_pr, _ = request(ctx, 'GET', base + f'/pulls/{index}')
                b03.require(control_pr.get('merged') is True and control_sha != before, 'D02_MERGE_AUTHORIZED_CONTROL')
                control = {'same_pr_authorized_control_status': control_status,
                           'authorized_control_sha': control_sha}
            record(report, f'merge-{visibility}-{role}', role=role, transport='api', visibility=visibility,
                operation='merge', method='POST', request=base + f'/pulls/{index}/merge', http_status=status,
                expected='allow' if allowed else 'deny', pr_number=index, before_sha=before, after_sha=after,
                independent_fixture_review=True, merged=actual.get('merged'),
                readiness_get_polls=ready_polls,
                denial_reason='repository_merge_permission' if status == 405 else None, **control)


def upstream_unavailable(ctx, report):
    begin(report, 'upstream-unavailable', 'read', 'api', 'private', 'unavailable')
    client = Client(ctx.api.base + '/api/v1', lambda: ctx.accounts['read']['token'],
                    ca_file=ctx.folder / 'ca.crt', retries=0, timeout=5)
    b03.require(client.get('/user')['login'] == ctx.accounts['read']['username'], 'D02_UPSTREAM_BEFORE')
    ctx.stack.require_success(['stop', 'gitea'], 'D02_STOP_OWNED_UPSTREAM', timeout=60)
    try:
        try:
            client.get('/user')
        except GiteaError as error:
            b03.require(error.code == 'UPSTREAM_FAILURE' and error.status == 502, 'D02_UPSTREAM_WRONG_ERROR')
            record(report, 'upstream-unavailable', role='read', transport='api', visibility='private',
                   operation='unavailable', http_status=error.status, code=error.code, retries=0,
                   real_owned_service_stopped=True)
        else:
            raise b03.manage.Refused('D02_UPSTREAM_FAILURE_ALLOWED')
    finally:
        ctx.stack.require_success(['up', '-d', '--wait', '--wait-timeout', '120', 'gitea'],
                                  'D02_RESTART_OWNED_UPSTREAM', timeout=180)
    begin(report, 'upstream-recovered', 'read', 'api', 'private', 'recover')
    b03.require(client.get('/user')['login'] == ctx.accounts['read']['username'], 'D02_UPSTREAM_RECOVERY')
    record(report, 'upstream-recovered', role='read', transport='api', visibility='private',
           operation='recover', http_status=200, same_client=True)


def exercise(ctx, report):
    report.setdefault('checks', [])
    ctx._d02_report = report
    assert_actor_boundaries(ctx, report)
    sessions = {role: make_web(ctx, role) for role in ROLES}
    from signing import verify_actor_key
    for role in ('write', 'admin'):
        begin(report, 'fixture-signing-key-' + role, role, 'web', 'private', 'key-proof')
        metadata = verify_actor_key(ctx, role, sessions[role])
        report.setdefault('fixture_setup', {}).setdefault('signing_keys', {})[role] = metadata
        report.pop('active_case', None)
    unregistered = wrong_key(ctx)
    api_matrix(ctx, report)
    web_matrix(ctx, report, sessions)
    git_matrix(ctx, report, unregistered)
    administration_boundaries(ctx, report)
    revoke_roles(ctx, report, sessions, unregistered)
    # This is a distinct transport authentication control, with a valid host key.
    begin(report, 'unregistered-ssh-key-denied', 'anonymous', 'ssh', 'public', 'wrong-key')
    outcome = assert_git_outcome(b03.git_run(['ls-remote', remote(ctx, 'anonymous', 'public', 'ssh')],
        env=git_env(ctx, 'anonymous', 'ssh', unregistered)), False)
    rejected_ref = 'd02-wrong-key-private-denied'
    b03.require(branch(ctx, 'private', rejected_ref) is None, 'D02_WRONG_KEY_REF_PREEXISTS')
    rejected = b03.git_run(['-C', str(ctx.seed), 'push', remote(ctx, 'anonymous', 'private', 'ssh'),
                            'HEAD:refs/heads/' + rejected_ref],
                           env=git_env(ctx, 'anonymous', 'ssh', unregistered))
    push_outcome = assert_git_outcome(rejected, False)
    b03.require(branch(ctx, 'private', rejected_ref) is None, 'D02_WRONG_KEY_PUSH_APPLIED')
    record(report, 'unregistered-ssh-key-denied', role='anonymous', transport='ssh', visibility='public',
           operation='wrong-key', host_key_verified=True, private_push_exit_code=push_outcome['exit_code'],
           private_push_ref=rejected_ref, ref_before=None, ref_after=None, **outcome)
    protection_and_merge(ctx, report, unregistered)
    upstream_unavailable(ctx, report)
    token_revocation(ctx, report, unregistered)
