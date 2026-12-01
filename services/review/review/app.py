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
from luojia_gitea.client import GiteaError, segment, validate_json_value

from . import store
from .models import APPROVED, REJECTED
from .store import ReviewConflict

API = '/platform/api/v1/review'
SCOPES = 'read:user read:repository write:repository'
ENV = ('SECRET_KEY', 'DATABASE_URL', 'TOKEN_KEY', 'PUBLIC_ORIGIN', 'GITEA_ORIGIN',
       'CLIENT_ID', 'CLIENT_SECRET', 'CA_FILE', 'SESSION_DIR')
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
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
    if not isinstance(owner, str) or not isinstance(name, str) or not NAME.match(owner) or not NAME.match(name):
        raise invalid('INVALID_REPOSITORY')
    try:
        repo = client.repository(owner, name)
    except GiteaError as exc:
        if exc.status in (403, 404):
            raise BoundaryError('NOT_FOUND', 404) from None
        raise BoundaryError('GITEA_UNAVAILABLE', 503) from None
    permissions = repo.get('permissions') if isinstance(repo, dict) else None
    owner_row = repo.get('owner') if isinstance(repo, dict) else None
    if (not isinstance(repo, dict) or type(repo.get('id')) is not int
            or not isinstance(owner_row, dict) or not isinstance(permissions, dict)
            or not isinstance(repo.get('name'), str)):
        raise BoundaryError('GITEA_UNAVAILABLE', 503)
    return {'id': repo['id'], 'owner': owner_row.get('login'), 'name': repo['name'],
            'private': repo.get('private') is True,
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
    app = create_auth_app(auth_config, mount=AuthMount(
        login='/review/login', callback='/review/oauth/callback', logout='/review/logout',
        landing='/review/', scopes=SCOPES, expose_c03_api=False,
        dedicated_db_prefix='luojia_review_', database_schema='review', ordinary_only=False,
    ))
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
        if row is None or (row.submitter_id != user['id'] and not user['is_admin']):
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
        return jsonify(user=user, csrf_token=session['csrf'])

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
                if not isinstance(repo, dict) or type(repo.get('id')) is not int:
                    continue
                owner = repo.get('owner') or {}
                permissions = repo.get('permissions') or {}
                latest = store.latest_for(repo['id'])
                rows.append({
                    'id': repo['id'], 'owner': owner.get('login'), 'name': repo.get('name'),
                    'private': repo.get('private') is True,
                    'can_admin': permissions.get('admin') is True,
                    'description': repo.get('description') or '',
                    'updated_at': repo.get('updated_at'),
                    'review': None if latest is None else {
                        'status': latest.status,
                        'request_id': latest.id,
                        'attempts': latest.attempts,
                        'decision_note': latest.decision_note,
                        'decided_by': latest.decided_by_login,
                        'updated_at': latest.updated_at,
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
        reviewer_user, _ = reviewer()
        return jsonify(requests=[store.serialize(row, with_events=False)
                                 for row in store.pending_list()],
                       reviewer=reviewer_user['login'])

    @blueprint.get(API + '/requests/<request_id>')
    def request_detail(request_id):
        visible(request_id)
        row = store.get(request_id)
        return jsonify(store.serialize(row))

    @blueprint.post(API + '/requests')
    def submit():
        user, client = principal()
        payload = body(('owner', 'name'), ('summary',))
        repo = repository(client, payload['owner'], payload['name'])
        if not (repo['can_push'] or repo['can_admin']):
            raise BoundaryError('WRITE_PERMISSION_REQUIRED', 403)
        if not repo['private']:
            raise BoundaryError('ALREADY_PUBLIC', 409)
        summary = text(payload.get('summary', ''), MAX_SUMMARY)
        try:
            row = store.open_request(repo, user, summary)
        except ReviewConflict:
            raise BoundaryError('ALREADY_PENDING', 409) from None
        return jsonify(request=store.serialize(row)), 201

    @blueprint.post(API + '/requests/<request_id>/decision')
    def decide(request_id):
        reviewer_user, client = reviewer()
        payload = body(('decision', 'version'), ('note',))
        decision = payload['decision']
        if decision not in (APPROVED, REJECTED):
            raise invalid()
        version = payload['version']
        if type(version) is not int:
            raise invalid()
        note = text(payload.get('note', ''), MAX_NOTE)
        row = store.get(request_id)
        if row is None:
            raise BoundaryError('NOT_FOUND', 404)
        if row.status != 'pending':
            raise BoundaryError('REQUEST_STATE_CHANGED', 409)
        if row.submitter_id == reviewer_user['id']:
            raise BoundaryError('SELF_REVIEW_FORBIDDEN', 403)
        if decision == REJECTED and not note:
            raise BoundaryError('REASON_REQUIRED', 400)
        owner, name = row.repo_owner, row.repo_name
        repo = repository(client, owner, name)
        flipped = False
        if decision == APPROVED and repo['private']:
            try:
                client.set_repository_private(owner, name, False)
            except GiteaError:
                raise BoundaryError('PUBLICATION_FAILED', 503) from None
            flipped = True
        try:
            row = store.decide(request_id, reviewer_user, decision, note, version)
        except ReviewConflict:
            if flipped:
                # Compensate the external effect before reporting the conflict.
                try:
                    client.set_repository_private(owner, name, True)
                except GiteaError:
                    current_app.logger.warning('review visibility compensation failed for %s', request_id)
            raise BoundaryError('REQUEST_STATE_CHANGED', 409) from None
        return jsonify(request=store.serialize(row))

    @blueprint.get(API + '/repositories/<owner>/<name>/history')
    def history(owner, name):
        principal()
        rows = store.repo_history(owner, name)
        return jsonify(repo={'owner': owner, 'name': name},
                       requests=[store.serialize(row) for row in rows])

    app.register_blueprint(blueprint)
    return app
