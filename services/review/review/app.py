"""Publish-review service: submit, review, publish, and keep the record.

Mounted on the platform's own HTTPS origin by the existing Caddy instance.
Identity is the platform's Gitea OAuth (C03 mount); every decision runs with the
reviewer's own token, so no privileged bot credential exists.
"""
import os
import re

import time

from flask import (Blueprint, current_app, g, jsonify, make_response, redirect,
                   render_template, request, session)
from sqlalchemy import delete

from c03.app import (Attempt, AuthMount, BoundaryError, Grant, create_app as create_auth_app,
                     db, identity)
from chat.gitea import RepositoryClient
from luojia_gitea.client import GiteaError, segment, validate_json_value

from . import ai_review, staged_api, store, workflow
from .models import APPROVED, REJECTED
from .store import ReviewConflict

API = '/platform/api/v1/review'
SCOPES = 'read:user read:repository write:repository'
ENV = ('SECRET_KEY', 'DATABASE_URL', 'TOKEN_KEY', 'PUBLIC_ORIGIN', 'GITEA_ORIGIN',
       'CLIENT_ID', 'CLIENT_SECRET', 'CA_FILE', 'SESSION_DIR', 'LINK_KEY', 'STAGE_ASSIGNMENTS')
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; font-src 'self'; form-action 'self'; frame-src 'self'; frame-ancestors 'none'; base-uri 'none'")
NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$')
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


def principal():
    user_id, client = identity()
    user = g.c03_user
    return {'id': user_id, 'login': segment(user.get('login')),
            'is_admin': user.get('is_admin') is True}, client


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
    return {'id': repo['id'], 'owner': owner_row['login'], 'name': repo['name'],
            'private': repo['private'], 'default_branch': repo.get('default_branch', 'HEAD'),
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
    app.config['REVIEW_STAGE_ASSIGNMENTS'] = workflow.assignments(settings['REVIEW_STAGE_ASSIGNMENTS'])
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

    def visible(request_id):
        user, client = principal()
        row = store.get(request_id)
        if row is None:
            raise BoundaryError('NOT_FOUND', 404)
        round_ = workflow.round_for(row.id)
        if round_ is not None:
            allowed = workflow.can_read_record(row, round_, user['id'])
            if allowed and row.submitter_id != user['id']:
                allowed = repository_by_id(client, row.repo_id)['can_pull']
        else:
            allowed = row.submitter_id == user['id'] or user['is_admin']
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
        purge_expired()
        response = make_response(render_template('review.html'))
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

    @blueprint.get(API + '/session')
    def whoami():
        user, _ = principal()
        profile = ai_review.public_profile()
        staged = staged_api.enabled()
        return jsonify(user=user, csrf_token=session.get('csrf'), staged=staged,
                       can_review=(workflow.is_school_reviewer(user['id']) or workflow.has_author_role(user['id']))
                       if staged else user['is_admin'],
                       ai_review=profile.consent() if profile and profile.enabled and not staged else None)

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
                latest_round = workflow.round_for(latest.id) if latest else None
                can_see = latest is not None and (latest.submitter_id == user['id']
                                                  or (latest_round is None and user['is_admin']))
                staged = bool(workflow.roles(fields['id']))
                summary = workflow.present(latest, latest_round, with_events=False) if can_see else None
                review = None
                if summary is not None:
                    review = {'status': summary['status'], 'request_id': latest.id, 'attempts': latest.attempts,
                              'decision_note': latest.decision_note, 'decided_by': latest.decided_by_login,
                              'updated_at': latest.updated_at}
                elif latest and latest_round is None and not staged_api.enabled():
                    review = {'status': latest.status}
                rows.append({
                    'id': fields['id'], 'owner': fields['owner'], 'name': fields['name'],
                    'private': fields['private'], 'can_admin': fields['can_admin'],
                    'can_submit': fields['can_admin'] or fields['can_push'],
                    'staged': staged, 'can_nominate': staged and not fields['private'] and fields['can_admin'],
                    'description': repo.get('description') or '',
                    'updated_at': repo.get('updated_at'),
                    'review': review,
                })
            if len(batch) < 50:
                break
            page_number += 1
        return jsonify(user=user, repositories=rows)

    @blueprint.get(API + '/requests')
    def my_requests():
        user, _ = principal()
        return jsonify(requests=[workflow.present(row, with_events=False)
                                 for row in store.for_author(user['id'])])

    @blueprint.get(API + '/pending')
    def pending():
        if staged_api.enabled():
            user, _ = principal()
            return jsonify(requests=[workflow.present(row, round_, with_events=False)
                                     for row, round_ in workflow.queue(user['id'])],
                           reviewer=user['login'])
        reviewer_user, _ = reviewer()
        return jsonify(requests=[store.serialize(row, with_events=False)
                                 for row in store.pending_list() if workflow.round_for(row.id) is None],
                       reviewer=reviewer_user['login'])

    @blueprint.get(API + '/requests/<request_id>')
    def request_detail(request_id):
        user, _, row = visible(request_id)
        payload = workflow.present(row)
        payload['can_withdraw'] = bool(payload.get('phase') and row.status == 'pending'
                                       and user['id'] == row.submitter_id and workflow.roles(row.repo_id))
        return jsonify(payload)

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
        user, client = principal()
        if staged_api.enabled():
            staged_api.require_browser()
            target = repository(client, owner, name)
            source_owner = request.args.get('source_owner')
            source_name = request.args.get('source_name')
            source = repository(client, source_owner, source_name) if source_owner or source_name else None
            _, sha, base = staged_api.prepare(user, client, target, source)
            return jsonify(repo={key: target[key] for key in ('id', 'owner', 'name', 'private')},
                           commit_sha=sha, base_sha=base, ai_review=None)
        repo = submission_repo(client, owner, name)
        profile = ai_review.public_profile()
        return jsonify(repo={key: repo[key] for key in ('id', 'owner', 'name', 'private')},
                       commit_sha=ai_review.snapshot(repo, client),
                       ai_review=profile.consent() if profile and profile.enabled else None)

    @blueprint.post(API + '/requests')
    def submit():
        user, client = principal()
        if staged_api.enabled():
            staged_api.require_browser()
            payload = body(('owner', 'name', 'summary', 'expected_commit_sha'),
                           ('source_owner', 'source_name', 'expected_base_sha'))
            target = repository(client, payload['owner'], payload['name'])
            source = None
            if 'source_owner' in payload or 'source_name' in payload:
                source = repository(client, payload.get('source_owner'), payload.get('source_name'))
            source, sha, base = staged_api.prepare(user, client, target, source)
            if (sha, base) != (payload['expected_commit_sha'], payload.get('expected_base_sha')):
                raise BoundaryError('REVIEW_REPOSITORY_CHANGED', 409)
            summary = text(payload['summary'], MAX_SUMMARY)
            if not summary:
                raise invalid()
            row, round_ = workflow.add_round(target, source, sha, base, user, summary)
            return jsonify(request=workflow.present(row, round_)), 201
        payload = body(('owner', 'name'), ('summary', 'expected_commit_sha', 'ai_review_consent'))
        repo = submission_repo(client, payload['owner'], payload['name'])
        previous = store.latest_for(repo['id'])
        if previous and workflow.round_for(previous.id):
            raise BoundaryError('REVIEW_USE_STAGED_WORKFLOW', 409)
        summary = text(payload.get('summary', ''), MAX_SUMMARY)
        job = None
        snapshot = ai_review.snapshot(repo, client)
        if 'expected_commit_sha' in payload and payload['expected_commit_sha'] != snapshot:
            raise BoundaryError('REVIEW_REPOSITORY_CHANGED', 409)
        if 'ai_review_consent' in payload:
            if 'expected_commit_sha' not in payload:
                raise invalid()
            job = ai_review.pending_job(snapshot, consent_id=payload['ai_review_consent'],
                                       grant_id=analysis_grant(), user_id=user['id'])
        try:
            row = store.open_request(repo, user, summary, commit_sha=snapshot, static_review=job)
        except ReviewConflict:
            raise BoundaryError('ALREADY_PENDING', 409) from None
        return jsonify(request=store.serialize(row)), 201

    def review_job_request(request_id, *, lock=False):
        user, client = reviewer()
        row = store.get(request_id, lock=lock)
        if row is None or workflow.round_for(request_id):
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
        candidate = store.snapshot_for(row)
        if candidate is not None and candidate.commit_sha != ai_review.snapshot(repo, client):
            raise BoundaryError('REVIEW_REPOSITORY_CHANGED', 409)
        ai_review.retry(row, grant_id=analysis_grant(), user_id=user['id'])
        return jsonify(ai_review.job_status(row)), 202

    @blueprint.post(API + '/requests/<request_id>/decision')
    def decide(request_id):
        reviewer_user, client = principal() if staged_api.enabled() else reviewer()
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
        round_ = workflow.round_for(request_id)
        if round_ is not None and workflow.roles(row.repo_id):
            staged_api.require_browser()
            if row.status != 'pending' or row.updated_at != version:
                raise BoundaryError('REQUEST_STATE_CHANGED', 409)
            if not workflow.can_decide(row, round_, reviewer_user['id']):
                raise BoundaryError('REVIEW_STAGE_REQUIRED', 403)
            if decision == APPROVED:
                staged_api.verify_approval(client, row, round_)
            row = workflow.transition(row, round_, reviewer_user, decision, note, version)
            return jsonify(request=workflow.present(row, round_))
        if round_ is not None or staged_api.enabled():
            raise BoundaryError('REVIEW_USE_STAGED_WORKFLOW', 409)
        if row.status != 'pending' or row.updated_at != version:
            raise BoundaryError('REQUEST_STATE_CHANGED', 409)
        if row.submitter_id == reviewer_user['id']:
            raise BoundaryError('SELF_REVIEW_FORBIDDEN', 403)
        if decision == REJECTED and not note:
            raise BoundaryError('REASON_REQUIRED', 400)
        repo = repository_by_id(client, row.repo_id)
        owner, name = repo['owner'], repo['name']
        if decision == APPROVED:
            candidate = store.snapshot_for(row)
            if candidate is not None and candidate.commit_sha != ai_review.snapshot(repo, client):
                raise BoundaryError('REVIEW_REPOSITORY_CHANGED', 409)
        if decision == APPROVED and repo['private']:
            try:
                client.set_repository_private(owner, name, False)
            except GiteaError as exc:
                if exc.status in (400, 401, 403, 404, 409, 422, 429):
                    raise BoundaryError('PUBLICATION_FAILED', 503) from None
            try:
                observed = repository_by_id(client, row.repo_id)
            except BoundaryError:
                raise BoundaryError('PUBLICATION_UNVERIFIED', 503) from None
            if observed['private']:
                raise BoundaryError('PUBLICATION_FAILED', 503)
        try:
            row = store.decide(request_id, reviewer_user, decision, note, version)
        except ReviewConflict:
            code = 'PUBLICATION_UNVERIFIED' if decision == APPROVED else 'REQUEST_STATE_CHANGED'
            raise BoundaryError(code, 503 if decision == APPROVED else 409) from None
        return jsonify(request=store.serialize(row))

    @blueprint.get(API + '/repositories/<owner>/<name>/history')
    def history(owner, name):
        user, client = principal()
        repo = repository(client, owner, name)
        if not (repo['can_pull'] or user['is_admin']):
            raise BoundaryError('NOT_FOUND', 404)
        if staged_api.enabled():
            rows = []
            for row in store.repo_history(repo['id']):
                round_ = workflow.round_for(row.id)
                if row.submitter_id == user['id'] or (round_ and workflow.can_read_record(row, round_, user['id'])):
                    rows.append(row)
        else:
            rows = store.repo_history(repo['id'], submitter_id=None if user['is_admin'] else user['id'])
            rows = [row for row in rows if row.submitter_id == user['id'] or workflow.round_for(row.id) is None]
        return jsonify(repo={'owner': repo['owner'], 'name': repo['name']},
                       requests=[workflow.present(row) for row in rows])

    @app.cli.command('run-ai-review')
    def run_ai_review():
        ai_review.work_once()

    staged_api.register(blueprint, API)
    app.register_blueprint(blueprint)
    register_review_link(app)
    return app
