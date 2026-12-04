"""Local-only access to the same publish workflow used by the review page."""
from hmac import compare_digest
import re
import secrets

from flask import current_app, g, request

from c03.app import BoundaryError, Grant, db, digest, now, upstream
from luojia_gitea.client import GiteaError

PREFIX = '/_internal/review'
KEY = re.compile(r'[a-f0-9]{64}')
BEARER = re.compile(r'Bearer ([A-Za-z0-9_.-]{1,4096})')
ROUTES = (
    ('my_requests', '/requests', 'GET'),
    ('submit', '/requests', 'POST'),
    ('pending', '/pending', 'GET'),
    ('request_detail', '/requests/<request_id>', 'GET'),
    ('decide', '/requests/<request_id>/decision', 'POST'),
    ('submission_preview', '/repositories/<owner>/<name>/submission-preview', 'GET'),
    ('static_review_status', '/requests/<request_id>/ai-review', 'GET'),
    ('retry_static_review', '/requests/<request_id>/ai-review', 'POST'),
)


def review_link_auth():
    if not request.path.startswith(PREFIX + '/'):
        return False
    key = current_app.config.get('REVIEW_LINK_KEY') or ''
    presented = request.headers.get('X-Review-Link', '')
    if not KEY.fullmatch(key) or not KEY.fullmatch(presented) or not compare_digest(key, presented):
        raise BoundaryError('NOT_FOUND', 404)
    bearer = BEARER.fullmatch(request.headers.get('Authorization', ''))
    expires = request.headers.get('X-Review-Grant-Expires', '')
    if not bearer or not re.fullmatch(r'[0-9]{1,12}', expires) or int(expires) <= now():
        raise BoundaryError('UNAUTHENTICATED', 401)
    token = bearer[1]
    client = upstream(token)
    try:
        user = client.get('/user')
    except GiteaError as exc:
        if exc.status in (401, 403, 404):
            raise BoundaryError('UNAUTHENTICATED', 401) from None
        raise BoundaryError('IDENTITY_UNAVAILABLE', 503) from None
    if not isinstance(user, dict) or type(user.get('id')) is not int or user['id'] <= 0:
        raise BoundaryError('UNAUTHENTICATED', 401)
    g.c03_identity = (user['id'], client)
    g.c03_user = user
    g.review_link_credential = (token, min(int(expires), now() + 1800))
    return True


def enqueue_grant():
    """Use the original OAuth lifetime only for an explicitly approved background review."""
    token, expires = g.review_link_credential
    config = current_app.config
    instance = digest(config['C03_GITEA_ORIGIN'] + '|' + config['C03_CLIENT_ID'])
    grant = Grant(id=secrets.token_urlsafe(32), user_id=g.c03_user['id'], instance_digest=instance,
                  token=current_app.extensions['c03_cipher'].encrypt(token.encode()), expires=expires)
    db.session.add(grant)
    db.session.flush()
    return grant.id


def register_review_link(app):
    for endpoint, path, method in ROUTES:
        app.add_url_rule(PREFIX + path, 'internal_review_' + endpoint,
                         app.view_functions['review.' + endpoint], methods=[method])
