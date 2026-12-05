"""Publish/update-review service: submit, multi-stage review, publish, merge.

Mounted on the platform's own HTTPS origin by the existing Caddy instance.
Identity is the platform's Gitea OAuth (C03 mount); every decision runs with the
reviewer's own token, so no privileged bot credential exists.

Workflow:
  publish:       分团委 → 分党委 → 智慧校园部 → 公开发布
  branch update: 分团委 → 分党委 → 原创者 → 智慧校园部 → 合入默认分支
"""
import os
import re
from urllib.parse import quote

import time

from flask import (Blueprint, current_app, g, jsonify, make_response, redirect,
                   render_template, request, session)
from sqlalchemy import delete

from c03.app import (Attempt, AuthMount, BoundaryError, Grant, create_app as create_auth_app,
                     db, identity)
from chat.gitea import RepositoryClient
from luojia_gitea.client import GiteaError, segment, validate_json_value

from . import ai_review, store
from .models import (APPROVED, CAMPUS, LEAGUE, ORIGINATOR, PARTY, REJECTED,
                     ROLE_LABELS, STAGE_LABELS)
from .store import ReviewConflict

API = '/platform/api/v1/review'
SCOPES = 'read:user read:repository write:repository'
ENV = ('SECRET_KEY', 'DATABASE_URL', 'TOKEN_KEY', 'PUBLIC_ORIGIN', 'GITEA_ORIGIN',
       'CLIENT_ID', 'CLIENT_SECRET', 'CA_FILE', 'SESSION_DIR', 'LINK_KEY')
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; font-src 'self'; form-action 'self'; frame-src 'self'; frame-ancestors 'none'; base-uri 'none'")
NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$')
BRANCH = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._/-]{0,253}$')
MAX_SUMMARY = 2000
MAX_NOTE = 2000


def invalid(code='INVALID_REQUEST'):
    return BoundaryError(code, 400)


def body(required, optional=()):
    request.max_content_length = 64 * 1024
    try:
        payload = validate_json_value(request.get_json())
    except (ValueError, UnicodeError, RecursionError):
        raise invalid() from None
    if not isinstance(payload, dict) or not set(required) <= set(payload) <= set(required) | set(optional):
        raise invalid()
    return payload


def text(value, limit):
    if not isinstance(value, str):
        raise invalid()
    value = value.strip()
    if len(value) > limit:
        raise invalid()
    return value


def branch_path(value):
    if (not isinstance(value, str) or not BRANCH.fullmatch(value)
            or '..' in value or '//' in value or value.endswith('/')
            or value.endswith('.lock')):
        raise invalid('INVALID_BRANCH')
    return quote(value, safe='')


def principal():
    user_id, client = identity()
    user = g.c03_user
    admin = user.get('is_admin') is True
    return {'id': user_id, 'login': segment(user.get('login')), 'is_admin': admin,
            'role': CAMPUS if admin else store.role_for(user_id)}, client


def repository(client, owner, name):
    """Fetch one repository as the current user; never trust the browser's copy."""
    if not isinstance(owner, str) or not isinstance(name, str) or not NAME.fullmatch(owner) or not NAME.fullmatch(name):
        raise invalid('INVALID_REPOSITORY')
    try:
        repo = client.repository(owner, name)
    except GiteaError as exc:
        if exc.status in (403, 404):
            raise BoundaryError('NOT_FOUND', 404) from None
        raise BoundaryError('GITEA_UNAVAILABLE', 503) from None
    return repository_fields(repo)


def repository_by_id(client, repo_id):
    try:
        repo = client.get('/repositories/' + str(repo_id))
    except GiteaError as exc:
        if exc.status in (403, 404):
            raise BoundaryError('NOT_FOUND', 404) from None
        raise BoundaryError('GITEA_UNAVAILABLE', 503) from None
    fields = repository_fields(repo)
    if fields['id'] != repo_id:
        raise BoundaryError('NOT_FOUND', 404)
    return fields


def repository_fields(repo):
    permissions = repo.get('permissions') if isinstance(repo, dict) else None
    owner_row = repo.get('owner') if isinstance(repo, dict) else None
    if (not isinstance(repo, dict) or type(repo.get('id')) is not int
            or not isinstance(owner_row, dict) or not isinstance(permissions, dict)
            or type(repo.get('private')) is not bool
            or not isinstance(owner_row.get('login'), str) or not NAME.fullmatch(owner_row['login'])
            or not isinstance(repo.get('name'), str) or not NAME.fullmatch(repo['name'])):
        raise BoundaryError('GITEA_UNAVAILABLE', 503)
    description = repo.get('description')
    return {'id': repo['id'], 'owner': owner_row['login'], 'name': repo['name'],
            'private': repo['private'], 'default_branch': repo.get('default_branch', 'HEAD'),
            'description': description.strip() if isinstance(description, str) else '',
            'empty': repo.get('empty') is True, 'can_pull': permissions.get('pull') is True,
            'can_admin': permissions.get('admin') is True,
            'can_push': permissions.get('push') is True}


def create_app(config=None):
    settings = {f'REVIEW_{key}': os.environ.get(f'REVIEW_{key}') for key in ENV}
    settings.update(config or {})
    dsn = settings['REVIEW_DATABASE_URL'] or ''
    if not (dsn.startswith('postgresql+psycopg://') or (settings.get('TESTING') and dsn.startswith('sqlite:'))):
        raise ValueError('REVIEW_DATABASE_URL must target PostgreSQL')
    if settings['REVIEW_PUBLIC_ORIGIN'] != settings['REVIEW_GITEA_ORIGIN']:
        raise ValueError('Review and Gitea must share the public HTTPS origin')
    auth_config = {
        'SECRET_KEY': settings['REVIEW_SECRET_KEY'],
        'SQLALCHEMY_DATABASE_URI': dsn,
        'SESSION_COOKIE_NAME': '__Host-luojia-review',
        'MAX_CONTENT_LENGTH': 64 * 1024,
        'C03_CONTENT_SECURITY_POLICY': CSP,
        'TESTING': settings.get('TESTING', False),
    }
    for key in ('TOKEN_KEY', 'PUBLIC_ORIGIN', 'GITEA_ORIGIN', 'CLIENT_ID', 'CLIENT_SECRET',
                'CA_FILE', 'SESSION_DIR'):
        auth_config[f'C03_{key}'] = settings[f'REVIEW_{key}']
    if settings.get('TESTING') and settings.get('REVIEW_GITEA_TRANSPORT'):
        auth_config['C03_TRANSPORT'] = settings['REVIEW_GITEA_TRANSPORT']
    from .chat_link import enqueue_grant, register_review_link, review_link_auth

    app = create_auth_app(auth_config, mount=AuthMount(
        login='/review/login', callback='/review/oauth/callback', logout='/review/logout',
        landing='/review/', scopes=SCOPES, expose_c03_api=False, client_class=RepositoryClient,
        dedicated_db_prefix='luojia_review_', database_schema='review', ordinary_only=False,
        internal_auth=review_link_auth,
    ))

    if settings.get('TESTING') and settings.get('REVIEW_AI_TEST_TRANSPORT'):
        app.config['REVIEW_AI_TEST_TRANSPORT'] = settings['REVIEW_AI_TEST_TRANSPORT']
    app.config['REVIEW_LINK_KEY'] = settings['REVIEW_LINK_KEY']
    blueprint = Blueprint('review', __name__, static_url_path='/review/static',
                          static_folder='static', template_folder='templates')

    @app.errorhandler(ReviewConflict)
    def conflict(exc):
        code, = exc.args
        return jsonify(error={'code': code, 'request_id': getattr(g, 'request_id', '')}), 409

    @app.errorhandler(GiteaError)
    def gitea_failure(exc):
        return jsonify(error={'code': 'GITEA_UNAVAILABLE', 'request_id': g.request_id}), 503

    def reviewer():
        user, client = principal()
        if not user['is_admin']:
            raise BoundaryError('REVIEWER_REQUIRED', 403)
        return user, client

    def actor_for_stage(user, row, stage):
        if stage is None or row.status != 'pending':
            return False
        current = stage.stage
        if current == CAMPUS:
            return user['is_admin'] or user['role'] == CAMPUS
        if current == LEAGUE:
            return user['role'] == LEAGUE
        if current == PARTY:
            return user['role'] == PARTY
        if current == ORIGINATOR:
            return user['login'] == (stage.originator_login or row.repo_owner)
        return False

    def visible(request_id):
        user, client = principal()
        row = store.get(request_id)
        if row is None:
            raise BoundaryError('NOT_FOUND', 404)
        stage = store.stage_for(request_id)
        allowed = (row.submitter_id == user['id'] or user['is_admin']
                   or (stage is not None and actor_for_stage(user, row, stage)))
        if not allowed:
            raise BoundaryError('NOT_FOUND', 404)
        return user, client, row

    def purge_expired():
        stamp = int(time.time())
        db.session.execute(delete(Grant).where(Grant.expires <= stamp))
        db.session.execute(delete(Attempt).where(Attempt.expires <= stamp))
        db.session.commit()

    @blueprint.get('/review/')
    def page():
        # The review session keeps its own Gitea OAuth token, and switching the
        # site account does not revoke it. Entering the page therefore always runs
        # one silent authorization round-trip, which rebinds the review session to
        # whoever is logged into the site right now. The marker is a one-shot
        # cookie because the C03 callback clears the Flask session; the callback
        # hop consumes it, so a fresh entry (or a refresh) synchronizes again.
        if request.cookies.get('review_sync') != '1':
            response = redirect('/review/login')
            response.set_cookie('review_sync', '1', max_age=60, secure=True,
                                httponly=True, samesite='Lax', path='/review')
            return response
        pending = request.cookies.get('review_role_pending')
        if pending in ('student', LEAGUE, PARTY):
            response = redirect('/review/role?role=' + pending)
            response.delete_cookie('review_role_pending', path='/review')
            return response
        purge_expired()
        response = make_response(render_template('review.html', stage_labels=STAGE_LABELS,
                                                 role_labels=ROLE_LABELS))
        response.delete_cookie('review_sync', path='/review')
        return response

    @blueprint.get('/review/switch')
    def switch_account():
        """Leave both the review session and the site session, then come back."""
        session.clear()
        response = redirect(current_app.config['C03_GITEA_ORIGIN'] + '/user/logout?redirect_to=/review/')
        response.delete_cookie('review_sync', path='/review')
        return response

    @blueprint.get('/review/healthz')
    def health():
        return jsonify(status='alive')

    @blueprint.get('/review/role')
    def role_page():
        return render_template('role.html', role_labels=ROLE_LABELS)

    def identity_status(user):
        claim = store.claim_for(user['id'])
        role = user['role'] or 'student'
        requested = claim.role if claim is not None else None
        return {
            'role': role, 'claimed': claim is not None, 'claimed_role': requested,
            'pending_approval': role == 'student' and requested in (LEAGUE, PARTY),
            'editable': not user['is_admin'] and role == 'student' and claim is None,
            'is_admin': user['is_admin'],
        }

    @blueprint.get(API + '/self-role')
    def self_role_status():
        user, _ = principal()
        return jsonify(identity_status(user))

    @blueprint.post(API + '/self-role')
    def self_role_save():
        user, _ = principal()
        payload = body(('role',))
        role = payload['role']
        if role not in ('student', LEAGUE, PARTY):
            raise invalid('INVALID_ROLE')
        if user['is_admin'] or store.role_record(user['id']) is not None:
            raise BoundaryError('ROLE_LOCKED', 403)
        store.claim_role(user['id'], user['login'], role)
        return jsonify(identity_status(user))

    @blueprint.get(API + '/session')
    def whoami():
        user, _ = principal()
        profile = ai_review.public_profile()
        can_review = (user['is_admin'] or user['role'] in (LEAGUE, PARTY)
                      or bool(store.originator_pending(user['login'])))
        return jsonify(user={**user, 'can_review': can_review}, csrf_token=session.get('csrf'),
                       review_role=user['role'],
                       ai_review=profile.consent() if profile and profile.enabled else None)

    @blueprint.get(API + '/ai-review/settings')
    def ai_settings():
        reviewer()
        profile = ai_review.public_profile()
        return jsonify(settings={**profile.settings(), 'has_key': True} if profile else None)

    @blueprint.put(API + '/ai-review/settings')
    def update_ai_settings():
        reviewer()
        payload = body(('endpoint', 'model', 'enabled'), ('api_key', 'protocol'))
        return jsonify(settings=ai_review.set_profile(payload).settings())

    @blueprint.get(API + '/roles')
    def roles():
        reviewer()
        return jsonify(roles=[{'user_id': row.user_id, 'login': row.login, 'role': row.role,
                               'role_label': ROLE_LABELS.get(row.role, row.role),
                               'granted_by': row.granted_by_login, 'updated_at': row.updated_at}
                              for row in store.role_list()],
                       pending_claims=[{'user_id': row.user_id, 'login': row.login, 'role': row.role,
                                        'role_label': ROLE_LABELS[row.role],
                                        'claimed_at': row.claimed_at}
                                       for row in store.pending_role_claims()],
                       labels=ROLE_LABELS)

    @blueprint.get(API + '/roles/users')
    def role_users():
        """List individual accounts with the site administrator's existing read:user grant."""
        _, client = reviewer()
        rows = []
        seen_ids = set()
        total = None
        for page in range(1, 21):
            try:
                result, headers = client.request('GET', '/users/search', params={'limit': 50, 'page': page})
            except GiteaError:
                raise BoundaryError('GITEA_UNAVAILABLE', 503) from None
            count = headers.get('x-total-count', '')
            batch = result.get('data') if isinstance(result, dict) and result.get('ok') is True else None
            if (not isinstance(batch, list) or not re.fullmatch(r'[0-9]{1,10}', count)
                    or (total is not None and int(count) != total)):
                raise BoundaryError('GITEA_UNAVAILABLE', 503)
            total = int(count)
            for item in batch:
                if (not isinstance(item, dict) or type(item.get('id')) is not int
                        or item['id'] <= 0 or item['id'] in seen_ids
                        or not isinstance(item.get('login'), str) or type(item.get('is_admin')) is not bool):
                    raise BoundaryError('GITEA_UNAVAILABLE', 503)
                seen_ids.add(item['id'])
                rows.append({'user_id': item['id'], 'login': item['login'],
                             'full_name': item.get('full_name') if isinstance(item.get('full_name'), str) else '',
                             'site_admin': item['is_admin']})
            if len(rows) == total:
                break
            if not batch or len(rows) > total:
                raise BoundaryError('GITEA_UNAVAILABLE', 503)
        else:
            raise BoundaryError('GITEA_UNAVAILABLE', 503)
        assigned = {row.user_id: row for row in store.role_list()}
        for item in rows:
            record = assigned.get(item['user_id'])
            if item['site_admin']:
                item['role'] = CAMPUS
            elif record is not None:
                item['role'] = record.role
            else:
                item['role'] = 'student'
            item['role_label'] = ROLE_LABELS.get(item['role'], item['role'])
            item['granted_by'] = record.granted_by_login if record is not None else None
        order = {LEAGUE: 0, PARTY: 1, 'student': 2, CAMPUS: 3}
        rows.sort(key=lambda item: (order.get(item['role'], 4), item['login'].lower()))
        return jsonify(users=rows, labels=ROLE_LABELS)

    @blueprint.post(API + '/roles')
    def grant_role():
        user, client = reviewer()
        payload = body(('role',), ('login', 'user_id'))
        if ('login' in payload) == ('user_id' in payload):
            raise invalid()
        role = payload['role']
        if role not in (LEAGUE, PARTY):
            raise invalid('INVALID_ROLE')
        login = None
        user_id = payload.get('user_id')
        if 'login' in payload:
            try:
                login = segment(text(payload['login'], 255))
            except GiteaError:
                raise invalid('INVALID_ROLE') from None
        elif type(user_id) is not int or not 0 < user_id < 2**63:
            raise invalid()
        try:
            if login is not None:
                target = client.get('/users/' + login)
            else:
                result, _ = client.api_json('GET', '/users/search', query={'uid': user_id, 'limit': 1})
                matches = result.get('data') if isinstance(result, dict) and result.get('ok') is True else None
                if not isinstance(matches, list) or len(matches) > 1:
                    raise BoundaryError('GITEA_UNAVAILABLE', 503)
                target = matches[0] if matches else None
        except GiteaError as exc:
            if exc.status in (403, 404):
                raise BoundaryError('USER_NOT_FOUND', 404) from None
            raise BoundaryError('GITEA_UNAVAILABLE', 503) from None
        if (not isinstance(target, dict) or type(target.get('id')) is not int or target['id'] <= 0
                or not isinstance(target.get('login'), str) or not target['login']
                or (user_id is not None and target['id'] != user_id)
                or (login is not None and target['login'].lower() != login.lower())
                or target.get('type') != 'User'):
            raise BoundaryError('USER_NOT_FOUND', 404)
        if type(target.get('is_admin')) is not bool:
            raise BoundaryError('GITEA_UNAVAILABLE', 503)
        if target['is_admin']:
            raise BoundaryError('ROLE_LOCKED', 403)
        row = store.assign_role(target['login'], target['id'], role, user['login'])
        return jsonify(role={'user_id': row.user_id, 'login': row.login, 'role': row.role,
                             'role_label': ROLE_LABELS.get(row.role, row.role),
                             'granted_by': row.granted_by_login, 'updated_at': row.updated_at}), 201

    @blueprint.delete(API + '/roles/<int:user_id>')
    def revoke_role(user_id):
        reviewer()
        store.remove_role(user_id)
        return jsonify(removed=user_id)

    @blueprint.get(API + '/repositories')
    def repositories():
        user, client = principal()
        rows = []
        page_number = 1
        while page_number <= 3:
            try:
                batch = client.get('/user/repos', limit=50, page=page_number)
            except GiteaError as exc:
                if exc.status == 401:
                    raise BoundaryError('UNAUTHENTICATED', 401) from None
                raise BoundaryError('GITEA_UNAVAILABLE', 503) from None
            if not isinstance(batch, list):
                raise BoundaryError('GITEA_UNAVAILABLE', 503)
            for repo in batch:
                try:
                    fields = repository_fields(repo)
                except BoundaryError:
                    continue
                latest = store.latest_for(fields['id'])
                can_see = latest is not None and (user['is_admin'] or latest.submitter_id == user['id'])
                rows.append({
                    'id': fields['id'], 'owner': fields['owner'], 'name': fields['name'],
                    'private': fields['private'], 'can_admin': fields['can_admin'],
                    'can_submit': fields['can_admin'] or fields['can_push'],
                    'can_update': (not fields['private']) and (fields['can_admin'] or fields['can_push']),
                    'default_branch': fields['default_branch'],
                    'description': repo.get('description') or '',
                    'updated_at': repo.get('updated_at'),
                    'review': None if latest is None else {
                        'status': latest.status,
                        **({'request_id': latest.id, 'attempts': latest.attempts,
                            'decision_note': latest.decision_note, 'decided_by': latest.decided_by_login,
                            'updated_at': latest.updated_at} if can_see else {}),
                    },
                })
            if len(batch) < 50:
                break
            page_number += 1
        return jsonify(user=user, repositories=rows)

    @blueprint.get(API + '/requests')
    def my_requests():
        user, _ = principal()
        return jsonify(requests=[store.serialize(row, with_events=False)
                                 for row in store.for_author(user['id'])])

    @blueprint.get(API + '/pending')
    def pending():
        user, _ = principal()
        if (not user['is_admin'] and user['role'] not in (LEAGUE, PARTY)
                and not store.originator_pending(user['login'])):
            raise BoundaryError('REVIEWER_REQUIRED', 403)
        visible_rows = []
        for row in store.pending_list():
            stage = store.stage_for(row.id)
            can_act = actor_for_stage(user, row, stage)
            if user['is_admin'] or can_act:
                visible_rows.append(store.serialize(row, with_events=False))
                visible_rows[-1]['can_act'] = can_act
        return jsonify(requests=visible_rows, reviewer=user['login'],
                       review_role=user['role'])

    def detail_payload(user, row):
        payload = store.serialize(row)
        stage = store.stage_for(row.id)
        payload['can_act'] = actor_for_stage(user, row, stage)
        is_submitter = row.submitter_id == user['id']
        payload['can_view_candidate'] = bool(payload.get('commit_sha')) and (is_submitter or payload['can_act'])
        payload['can_withdraw'] = row.status == 'pending' and is_submitter
        payload['needs_resubmit'] = row.status == 'pending' and stage is None
        return payload

    @blueprint.get(API + '/requests/<request_id>')
    def request_detail(request_id):
        user, _, row = visible(request_id)
        return jsonify(detail_payload(user, row))

    @blueprint.post(API + '/requests/<request_id>/withdraw')
    def withdraw_request(request_id):
        user, _ = principal()
        row = store.get(request_id, lock=True)
        if row is None or row.submitter_id != user['id']:
            raise BoundaryError('NOT_FOUND', 404)
        payload = body(('version',))
        if type(payload['version']) is not int:
            raise invalid()
        row = store.withdraw(row, user, payload['version'])
        return jsonify(request=detail_payload(user, row))

    @blueprint.get(API + '/requests/<request_id>/candidate')
    def candidate_content(request_id):
        user, client, row = visible(request_id)
        if row.submitter_id != user['id'] and not actor_for_stage(user, row, store.stage_for(row.id)):
            raise BoundaryError('NOT_FOUND', 404)
        snapshot = store.snapshot_for(row)
        if snapshot is None or not snapshot.commit_sha:
            raise BoundaryError('REVIEW_CANDIDATE_UNAVAILABLE', 404)
        repo = repository_by_id(client, row.repo_id)
        if not repo['can_pull']:
            raise BoundaryError('NOT_FOUND', 404)
        offset = request.args.get('offset', '0')
        if not re.fullmatch(r'[0-9]{1,7}', offset):
            raise invalid()
        return jsonify(client.read_repository(repo, ref=snapshot.commit_sha,
                                              path=request.args.get('path', ''), offset=int(offset)))

    @blueprint.get(API + '/repositories/<owner>/<name>/branches')
    def branches(owner, name):
        user, client = principal()
        repo = repository(client, owner, name)
        if not (repo['can_push'] or repo['can_admin']):
            raise BoundaryError('WRITE_PERMISSION_REQUIRED', 403)
        try:
            data = client.get(f'/repos/{segment(owner)}/{segment(name)}/branches')
        except GiteaError as exc:
            if exc.status in (403, 404):
                raise BoundaryError('NOT_FOUND', 404) from None
            raise BoundaryError('GITEA_UNAVAILABLE', 503) from None
        if not isinstance(data, list):
            raise BoundaryError('GITEA_UNAVAILABLE', 503)
        result = []
        for branch in data:
            commit = branch.get('commit') if isinstance(branch, dict) else None
            if isinstance(branch, dict) and isinstance(branch.get('name'), str) and isinstance(commit, dict):
                result.append({'name': branch['name'], 'commit': commit.get('id')})
        return jsonify(default=repo['default_branch'], branches=result)

    def submission_repo(client, owner, name):
        repo = repository(client, owner, name)
        if not (repo['can_push'] or repo['can_admin']):
            raise BoundaryError('WRITE_PERMISSION_REQUIRED', 403)
        if not repo['private']:
            raise BoundaryError('ALREADY_PUBLIC', 409)
        return repo

    def analysis_grant():
        return enqueue_grant() if hasattr(g, 'review_link_credential') else session.get('grant_id')

    @blueprint.get(API + '/repositories/<owner>/<name>/submission-preview')
    def submission_preview(owner, name):
        _, client = principal()
        repo = submission_repo(client, owner, name)
        profile = ai_review.public_profile()
        return jsonify(repo={key: repo[key] for key in ('id', 'owner', 'name', 'private')},
                       commit_sha=ai_review.snapshot(repo, client),
                       ai_review=profile.consent() if profile and profile.enabled else None)

    @blueprint.post(API + '/requests')
    def submit():
        user, client = principal()
        payload = body(('owner', 'name'), ('summary', 'expected_commit_sha', 'ai_review_consent',
                                           'kind', 'branch'))
        kind = payload.get('kind', 'publish')
        if kind not in ('publish', 'branch_update'):
            raise invalid('INVALID_KIND')
        repo = repository(client, payload['owner'], payload['name'])
        if not (repo['can_push'] or repo['can_admin']):
            raise BoundaryError('WRITE_PERMISSION_REQUIRED', 403)
        summary = text(payload.get('summary', ''), MAX_SUMMARY)
        job = None
        branch = base_branch = originator = None
        if kind == 'publish':
            if not repo['private']:
                raise BoundaryError('ALREADY_PUBLIC', 409)
            if not repo['description']:
                raise BoundaryError('DESCRIPTION_REQUIRED', 409)
            snapshot = ai_review.snapshot(repo, client)
            if 'expected_commit_sha' in payload and payload['expected_commit_sha'] != snapshot:
                raise BoundaryError('REVIEW_REPOSITORY_CHANGED', 409)
            if 'ai_review_consent' in payload:
                if 'expected_commit_sha' not in payload:
                    raise invalid()
                job = ai_review.pending_job(snapshot, consent_id=payload['ai_review_consent'],
                                            grant_id=analysis_grant(), user_id=user['id'])
        else:
            if repo['private']:
                raise BoundaryError('NOT_PUBLISHED', 409)
            if 'ai_review_consent' in payload:
                raise invalid('AI_REVIEW_UNAVAILABLE')
            branch = text(payload.get('branch', ''), 255)
            if not branch or branch == repo['default_branch'] or not BRANCH.fullmatch(branch):
                raise invalid('INVALID_BRANCH')
            try:
                data = client.get(f'/repos/{segment(repo["owner"])}/{segment(repo["name"])}/branches/{branch_path(branch)}')
            except GiteaError as exc:
                if exc.status in (403, 404):
                    raise BoundaryError('INVALID_BRANCH', 404) from None
                raise BoundaryError('GITEA_UNAVAILABLE', 503) from None
            commit = data.get('commit') if isinstance(data, dict) else None
            snapshot = commit.get('id') if isinstance(commit, dict) else None
            if not isinstance(snapshot, str) or not re.fullmatch(r'[a-f0-9]{40}(?:[a-f0-9]{24})?', snapshot):
                raise BoundaryError('INVALID_BRANCH', 409)
            base_branch = repo['default_branch']
            originator = repo['owner']
        try:
            row = store.open_request(repo, user, summary, commit_sha=snapshot, static_review=job,
                                     kind=kind, branch=branch, base_branch=base_branch,
                                     originator_login=originator)
        except ReviewConflict:
            raise BoundaryError('ALREADY_PENDING', 409) from None
        return jsonify(request=store.serialize(row)), 201

    def review_job_request(request_id, *, lock=False):
        user, client = reviewer()
        row = store.get(request_id, lock=lock)
        if row is None:
            raise BoundaryError('NOT_FOUND', 404)
        repo = repository_by_id(client, row.repo_id)
        return user, client, row, repo

    @blueprint.get(API + '/requests/<request_id>/ai-review')
    def static_review_status(request_id):
        _, client, row, repo = review_job_request(request_id)
        status = ai_review.job_status(row)
        if status.get('commit') and status['commit'] != ai_review.snapshot(repo, client):
            status.update(status='stale', retryable=False)
        return jsonify(status)

    @blueprint.post(API + '/requests/<request_id>/ai-review')
    def retry_static_review(request_id):
        body(())
        user, client, row, repo = review_job_request(request_id, lock=True)
        if row.status == 'withdrawn':
            raise BoundaryError('REQUEST_STATE_CHANGED', 409)
        candidate = store.snapshot_for(row)
        if candidate is not None and candidate.commit_sha != ai_review.snapshot(repo, client):
            raise BoundaryError('REVIEW_REPOSITORY_CHANGED', 409)
        ai_review.retry(row, grant_id=analysis_grant(), user_id=user['id'])
        return jsonify(ai_review.job_status(row)), 202

    def ensure_branch_protection(client, owner, name, branch):
        """Require the default branch to change only through an approved merge.

        Direct pushes are refused for every account, including the owner. Only
        Gitea site administrators may merge a pull request, so a student cannot
        push to or self-merge the published branch around this review flow.
        """
        path = f'/repos/{segment(owner)}/{segment(name)}/branch_protections'
        try:
            rules = client.get(path)
        except GiteaError as exc:
            if exc.status == 404:
                rules = []
            else:
                raise BoundaryError('BRANCH_PROTECTION_FAILED', 503) from None
        if not isinstance(rules, list):
            raise BoundaryError('BRANCH_PROTECTION_FAILED', 503)
        for rule in rules:
            if not isinstance(rule, dict):
                continue
            if rule.get('rule_name') == branch or rule.get('branch_name') == branch:
                if rule.get('enable_push') is False and rule.get('enable_merge_whitelist') is True:
                    return rule
                raise BoundaryError('BRANCH_PROTECTION_WEAK', 409)
        try:
            admins = client.get('/admin/users', limit=50)
        except GiteaError:
            admins = []
        logins = [row['login'] for row in admins
                  if isinstance(row, dict) and row.get('is_admin') is True
                  and isinstance(row.get('login'), str)] if isinstance(admins, list) else []
        payload = {
            'rule_name': branch,
            'enable_push': False,
            'enable_push_whitelist': False,
            'enable_force_push': False,
            'enable_merge_whitelist': bool(logins),
            'merge_whitelist_usernames': logins,
            'required_approvals': 0,
        }
        try:
            created = client.request('POST', path, payload=payload)[0]
        except GiteaError as exc:
            if exc.status in (403, 409):
                try:
                    rules = client.get(path)
                except GiteaError:
                    rules = []
                for rule in rules if isinstance(rules, list) else []:
                    if isinstance(rule, dict) and (rule.get('rule_name') == branch
                                                   or rule.get('branch_name') == branch):
                        return rule
            raise BoundaryError('BRANCH_PROTECTION_FAILED', 503) from None
        if not isinstance(created, dict):
            raise BoundaryError('BRANCH_PROTECTION_FAILED', 503)
        return created

    def merge_branch(client, owner, name, stage, base):
        def already_merged():
            try:
                compared = client.get(
                    f'/repos/{segment(owner)}/{segment(name)}/compare/'
                    f'{branch_path(base)}...{stage.commit_sha}')
            except GiteaError:
                return False
            return isinstance(compared, dict) and compared.get('total_commits') == 0

        if already_merged():
            return
        pull = None
        try:
            pull, _ = client.request(
                'POST', f'/repos/{segment(owner)}/{segment(name)}/pulls',
                payload={'head': stage.branch, 'base': base,
                         'title': f'审核通过：合入 {stage.branch}',
                         'body': '分支更新审核通过后自动创建并合入。'})
        except GiteaError as exc:
            if exc.status != 409:
                raise
            open_pulls = client.get(f'/repos/{segment(owner)}/{segment(name)}/pulls',
                                    state='open', limit=50)
            for candidate in open_pulls if isinstance(open_pulls, list) else []:
                head = candidate.get('head') if isinstance(candidate, dict) else None
                target = candidate.get('base') if isinstance(candidate, dict) else None
                if (isinstance(head, dict) and isinstance(target, dict)
                        and head.get('ref') == stage.branch and target.get('ref') == base):
                    pull = candidate
                    break
            if pull is None:
                raise
        number = pull.get('number') if isinstance(pull, dict) else None
        if type(number) is not int or number <= 0:
            raise GiteaError('MERGE_REJECTED', 409)
        try:
            client.request(
                'POST', f'/repos/{segment(owner)}/{segment(name)}/pulls/{number}/merge',
                payload={'Do': 'merge', 'head_commit_id': stage.commit_sha,
                         'MergeMessage': f'审核通过：合入 {stage.branch}'})
        except GiteaError as exc:
            # Gitea returns an empty 2xx after a merge. A 405 means the branch
            # is already contained in the base.
            if exc.status not in (200, 201, 204) and not (exc.status == 405 and already_merged()):
                raise

    def apply_final_effect(user, client, row, stage, note):
        kind = 'publish' if stage.kind == 'publish' else 'branch_merge'
        repo = repository_by_id(client, row.repo_id)
        owner, name = repo['owner'], repo['name']
        base = stage.base_branch or repo['default_branch']
        store.begin_effect(row, user, kind=kind, version=row.updated_at, note=note,
                           branch=stage.branch, base_branch=base,
                           commit_sha=stage.commit_sha)
        try:
            ensure_branch_protection(client, owner, name, base)
            if kind == 'publish':
                if repo['private']:
                    client.set_repository_private(owner, name, False)
                observed = repository_by_id(client, row.repo_id)
                if observed['private']:
                    raise BoundaryError('PUBLICATION_UNVERIFIED', 503)
            else:
                merge_branch(client, owner, name, stage, base)
        except BoundaryError as exc:
            code, = exc.args
            store.fail_effect(row.id, code)
            raise
        except GiteaError as exc:
            code = ('MERGE_FAILED' if kind == 'branch_merge' else 'PUBLICATION_FAILED')
            store.fail_effect(row.id, code)
            status = 409 if kind == 'branch_merge' and exc.status in (409, 422) else 503
            raise BoundaryError(code, status) from None
        return store.complete_effect(row.id, user)

    @blueprint.post(API + '/requests/<request_id>/decision')
    def decide(request_id):
        user, client = principal()
        payload = body(('decision', 'version'), ('note',))
        decision = payload['decision']
        if decision not in (APPROVED, REJECTED):
            raise invalid()
        version = payload['version']
        if type(version) is not int:
            raise invalid()
        note = text(payload.get('note', ''), MAX_NOTE)
        row = store.get(request_id, lock=True)
        if row is None:
            raise BoundaryError('NOT_FOUND', 404)
        stage = store.stage_for(request_id)
        if row.status != 'pending' or row.updated_at != version:
            raise BoundaryError('REQUEST_STATE_CHANGED', 409)
        if stage is None and user['is_admin']:
            raise BoundaryError('REVIEW_ROUND_NEEDS_RESUBMIT', 409)
        if not actor_for_stage(user, row, stage):
            raise BoundaryError('STAGE_REVIEWER_REQUIRED', 403)
        if row.submitter_id == user['id']:
            raise BoundaryError('SELF_REVIEW_FORBIDDEN', 403)
        if decision == REJECTED and not note:
            raise BoundaryError('REASON_REQUIRED', 400)
        kind = stage.kind
        final = store.is_final_stage(stage)
        # Middle reviewers of a private repository generally cannot read it
        # through their own Gitea token. Only the final publish step and public
        # branch updates need repository data here.
        repo = repository_by_id(client, row.repo_id) if (kind == 'branch_update' or final) else None
        if repo is not None:
            owner, name = repo['owner'], repo['name']
        if decision == APPROVED and repo is not None:
            if kind == 'publish':
                candidate = store.snapshot_for(row)
                if candidate is not None and candidate.commit_sha != ai_review.snapshot(repo, client):
                    raise BoundaryError('REVIEW_REPOSITORY_CHANGED', 409)
            elif stage is not None:
                try:
                    data = client.get(f'/repos/{segment(owner)}/{segment(name)}/branches/{branch_path(stage.branch)}')
                except GiteaError:
                    raise BoundaryError('REVIEW_REPOSITORY_CHANGED', 409) from None
                commit = data.get('commit') if isinstance(data, dict) else None
                if not isinstance(commit, dict) or commit.get('id') != stage.commit_sha:
                    raise BoundaryError('REVIEW_REPOSITORY_CHANGED', 409)
        try:
            row, next_stage = store.decide_stage(request_id, user, decision, note, version)
        except ReviewConflict:
            raise BoundaryError('REQUEST_STATE_CHANGED', 409) from None
        if decision == APPROVED and final and stage is not None:
            try:
                row = apply_final_effect(user, client, row, stage, note)
            except BoundaryError as exc:
                code, = exc.args
                effect = store.effect_for(request_id)
                return jsonify(error={'code': code, 'request_id': request_id,
                                      'retryable': True,
                                      'effect': effect.status if effect is not None else None}), exc.status
        payload = store.serialize(row)
        payload['next_stage'] = next_stage
        payload['can_act'] = False
        return jsonify(request=payload)

    @blueprint.post(API + '/requests/<request_id>/effect')
    def retry_effect(request_id):
        """Re-apply an approved request whose Gitea side effect did not land."""
        user, client = principal()
        if not user['is_admin']:
            raise BoundaryError('REVIEWER_REQUIRED', 403)
        body(())
        row = store.get(request_id, lock=True)
        if row is None:
            raise BoundaryError('NOT_FOUND', 404)
        stage = store.stage_for(request_id)
        effect = store.effect_for(request_id)
        if (row.status != 'approved' or stage is None or effect is None
                or effect.status == 'applied'):
            raise BoundaryError('REQUEST_STATE_CHANGED', 409)
        repo = repository_by_id(client, row.repo_id)
        if stage.kind == 'publish':
            candidate = store.snapshot_for(row)
            if candidate is not None and candidate.commit_sha != ai_review.snapshot(repo, client):
                raise BoundaryError('REVIEW_REPOSITORY_CHANGED', 409)
        else:
            try:
                data = client.get(
                    f'/repos/{segment(repo["owner"])}/{segment(repo["name"])}/branches/'
                    f'{branch_path(stage.branch)}')
            except GiteaError:
                raise BoundaryError('REVIEW_REPOSITORY_CHANGED', 409) from None
            commit = data.get('commit') if isinstance(data, dict) else None
            if not isinstance(commit, dict) or commit.get('id') != stage.commit_sha:
                raise BoundaryError('REVIEW_REPOSITORY_CHANGED', 409)
        try:
            row = apply_final_effect(user, client, row, stage, effect.note or '')
        except BoundaryError as exc:
            code, = exc.args
            return jsonify(error={'code': code, 'request_id': request_id,
                                  'retryable': True}), exc.status
        return jsonify(request=store.serialize(row))

    @blueprint.post(API + '/effects/backfill')
    def backfill_protection():
        """Install the protected-branch rule on already published repositories."""
        user, client = principal()
        if not user['is_admin']:
            raise BoundaryError('REVIEWER_REQUIRED', 403)
        body(())
        checked = protected = failed = 0
        for row in store.published_requests():
            checked += 1
            try:
                repo = repository_by_id(client, row.repo_id)
                ensure_branch_protection(client, repo['owner'], repo['name'],
                                         repo['default_branch'])
                protected += 1
            except (BoundaryError, GiteaError):
                failed += 1
        return jsonify(checked=checked, protected=protected, failed=failed)

    @blueprint.get(API + '/repositories/<owner>/<name>/history')
    def history(owner, name):
        user, client = principal()
        repo = repository(client, owner, name)
        if not (repo['can_pull'] or user['is_admin']):
            raise BoundaryError('NOT_FOUND', 404)
        rows = store.repo_history(repo['id'], submitter_id=None if user['is_admin'] else user['id'])
        return jsonify(repo={'owner': repo['owner'], 'name': repo['name']},
                       requests=[store.serialize(row) for row in rows])

    @app.cli.command('run-ai-review')
    def run_ai_review():
        ai_review.work_once()

    app.register_blueprint(blueprint)
    register_review_link(app)
    return app
