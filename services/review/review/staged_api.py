"""Gitea boundary for the staged ledger.

This layer reads candidate versions. It cannot mutate a repository or mark a
round published. A production publication controller is a separate dependency.
"""
from flask import current_app, g, jsonify, request

from c03.app import BoundaryError
from chat.gitea import valid_ref
from luojia_gitea.client import GiteaError

from . import store, workflow


def enabled():
    return bool(current_app.config['REVIEW_STAGE_ASSIGNMENTS'])


def resolve(client, repo, ref):
    if not valid_ref(ref):
        raise BoundaryError('REVIEW_CANDIDATE_INVALID', 400)
    try:
        sha = client.resolve(repo, ref)
    except (GiteaError, BoundaryError):
        raise BoundaryError('REVIEW_CANDIDATE_UNAVAILABLE', 409) from None
    if not isinstance(sha, str) or not workflow.SHA.fullmatch(sha):
        raise BoundaryError('REVIEW_CANDIDATE_INVALID', 409)
    return sha


def require_browser():
    if hasattr(g, 'review_link_credential'):
        raise BoundaryError('REVIEW_USE_WORKBENCH', 403)


def prepare(user, client, target, source=None):
    if not workflow.roles(target['id']):
        raise BoundaryError('REVIEW_TARGET_UNASSIGNED', 409)
    if not target['can_pull']:
        raise BoundaryError('NOT_FOUND', 404)
    if user['id'] in workflow.roles(target['id']).values():
        raise BoundaryError('SELF_REVIEW_FORBIDDEN', 403)
    if target['private']:
        if not target['can_admin']:
            raise BoundaryError('WRITE_PERMISSION_REQUIRED', 403)
        if source and source['id'] != target['id']:
            raise BoundaryError('REVIEW_CANDIDATE_INVALID', 400)
        source = target
        base_sha = None
    else:
        original = workflow.author(target['id'])
        if original is None or original.confirmed_at is None:
            raise BoundaryError('REVIEW_AUTHOR_REQUIRED', 409)
        if not source or source['id'] == target['id'] or not source['private']:
            raise BoundaryError('REVIEW_PRIVATE_SOURCE_REQUIRED', 409)
        base_sha = resolve(client, target, target['default_branch'])
    if not source['private'] or not source['can_pull'] or not source['can_push']:
        raise BoundaryError('WRITE_PERMISSION_REQUIRED', 403)
    sha = resolve(client, source, source['default_branch'])
    if base_sha and resolve(client, source, base_sha) != base_sha:
        raise BoundaryError('REVIEW_BASE_UNAVAILABLE', 409)
    return source, sha, base_sha


def read_candidate(client, row, round_):
    from .app import repository_by_id

    source = repository_by_id(client, round_.source_repo_id)
    if not source['private'] or not source['can_pull']:
        raise BoundaryError('REVIEW_CANDIDATE_UNAVAILABLE', 409)
    snapshot = store.snapshot_for(row)
    if snapshot is None or snapshot.commit_sha is None:
        raise BoundaryError('REVIEW_CANDIDATE_UNAVAILABLE', 409)
    sha = snapshot.commit_sha
    if resolve(client, source, sha) != sha:
        raise BoundaryError('REVIEW_CANDIDATE_UNAVAILABLE', 409)
    return source, sha


def verify_approval(client, row, round_):
    from .app import repository_by_id

    read_candidate(client, row, round_)
    target = repository_by_id(client, row.repo_id)
    if (not target['can_pull'] or target['default_branch'] != round_.target_branch
            or target['private'] != (round_.base_sha is None)):
        raise BoundaryError('REVIEW_TARGET_CHANGED', 409)
    if round_.base_sha and resolve(client, target, round_.target_branch) != round_.base_sha:
        raise BoundaryError('REVIEW_TARGET_CHANGED', 409)


def register(blueprint, api):
    # Import after app construction so these routes share its existing OAuth,
    # validation and error handlers.
    from .app import body, invalid, principal, repository, text, MAX_NOTE

    @blueprint.get(api + '/repositories/<owner>/<name>/author')
    def get_author(owner, name):
        user, client = principal()
        target = repository(client, owner, name)
        if not workflow.roles(target['id']) or target['private'] or not target['can_pull']:
            raise BoundaryError('NOT_FOUND', 404)
        record = workflow.author(target['id'])
        return jsonify(author=workflow.author_view(record), can_nominate=target['can_admin'],
                       can_confirm=bool(record and record.user_id == user['id'] and not record.confirmed_at))

    @blueprint.post(api + '/repositories/<owner>/<name>/author')
    def nominate_author(owner, name):
        from .app import NAME

        require_browser()
        user, client = principal()
        target = repository(client, owner, name)
        if not workflow.roles(target['id']) or target['private'] or not target['can_admin']:
            raise BoundaryError('NOT_FOUND', 404)
        payload = body(('login',))
        login = payload['login']
        if not isinstance(login, str) or not NAME.fullmatch(login):
            raise invalid()
        nominee = client.get('/users/' + login)
        if (not isinstance(nominee, dict) or type(nominee.get('id')) is not int or nominee['id'] <= 0
                or not isinstance(nominee.get('login'), str) or not NAME.fullmatch(nominee['login'])):
            raise BoundaryError('REVIEW_AUTHOR_UNAVAILABLE', 409)
        if nominee['id'] in workflow.roles(target['id']).values():
            raise BoundaryError('REVIEW_AUTHOR_SCHOOL_ROLE', 409)
        record = workflow.nominate(target['id'], user['id'], nominee)
        return jsonify(author=workflow.author_view(record))

    @blueprint.post(api + '/repositories/<owner>/<name>/author/confirm')
    def confirm_author(owner, name):
        require_browser()
        user, client = principal()
        target = repository(client, owner, name)
        if not workflow.roles(target['id']) or target['private'] or not target['can_pull']:
            raise BoundaryError('NOT_FOUND', 404)
        payload = body(('version',))
        if type(payload['version']) is not int:
            raise invalid()
        record = workflow.confirm_author(target['id'], user['id'], payload['version'])
        return jsonify(author=workflow.author_view(record))

    @blueprint.post(api + '/requests/<request_id>/withdraw')
    def withdraw(request_id):
        require_browser()
        user, _ = principal()
        payload = body(('version',), ('note',))
        if type(payload['version']) is not int:
            raise invalid()
        row = store.get(request_id, lock=True)
        round_ = workflow.round_for(request_id)
        if row is None or round_ is None or row.submitter_id != user['id']:
            raise BoundaryError('NOT_FOUND', 404)
        if not workflow.roles(row.repo_id):
            raise BoundaryError('REVIEW_TARGET_UNASSIGNED', 409)
        row = workflow.transition(row, round_, user, workflow.WITHDRAWN,
                                  text(payload.get('note', ''), MAX_NOTE), payload['version'])
        return jsonify(request=workflow.present(row, round_))

    @blueprint.get(api + '/requests/<request_id>/candidate')
    def candidate(request_id):
        user, client = principal()
        row = store.get(request_id)
        round_ = workflow.round_for(request_id)
        if (row is None or round_ is None or not workflow.roles(row.repo_id)
                or (row.submitter_id != user['id'] and not workflow.can_decide(row, round_, user['id']))):
            raise BoundaryError('NOT_FOUND', 404)
        source, sha = read_candidate(client, row, round_)
        if request.args.get('view') == 'diff':
            if not round_.base_sha:
                raise invalid()
            diff = client.diff(source, round_.base_sha, sha).decode('utf-8', errors='replace')
            return jsonify(commit_sha=sha, base_sha=round_.base_sha, diff=diff)
        offset = request.args.get('offset', '0')
        if not offset.isascii() or not offset.isdigit() or len(offset) > 7:
            raise invalid()
        return jsonify(client.read_repository(source, ref=sha, path=request.args.get('path', ''),
                                              offset=int(offset)))
