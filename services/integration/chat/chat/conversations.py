"""Account-scoped conversation navigation for both workbench views."""

import re

from flask import jsonify, request

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError


MAX_WORKSPACE_ID = 2**53 - 1
WORKSPACES_PER_PAGE = 50
MAX_WORKSPACE_PAGE = 10000


def title_value(body):
    if 'title' not in body:
        return None
    title = body['title']
    if not isinstance(title, str) or not 0 < len(title) <= 80 or not title.strip() or not title.isprintable():
        raise BoundaryError('INVALID_REQUEST', 400)
    return title.strip()


def accessible_workspace(client, workspace_id):
    if workspace_id is None:
        return None
    try:
        return client.repo_by_id(workspace_id)
    except BoundaryError as exc:
        if exc.status != 404:
            raise
        return None


def workspace_value(body, client):
    workspace_id = body.get('workspace_id')
    if workspace_id is None:
        return None
    if type(workspace_id) is not int or not 1 <= workspace_id <= MAX_WORKSPACE_ID:
        raise BoundaryError('INVALID_REQUEST', 400)
    if accessible_workspace(client, workspace_id) is None:
        raise BoundaryError('NOT_FOUND', 404)
    return workspace_id


def workspace_page(client, page):
    raw, headers = client.request('GET', '/user/repos', params={'page': page, 'limit': WORKSPACES_PER_PAGE})
    if not isinstance(raw, list) or len(raw) > WORKSPACES_PER_PAGE:
        raise GiteaError('INVALID_REPOSITORY_LIST')
    repositories = []
    for candidate in raw:
        try:
            repo = client.allowed_repo(candidate)
        except BoundaryError as exc:
            if exc.status != 404:
                raise
            continue
        if repo['id'] <= MAX_WORKSPACE_ID:
            repositories.append(repo)
    total = headers.get('x-total-count', '')
    has_more = 'rel="next"' in headers.get('link', '')
    has_more = has_more or (page * WORKSPACES_PER_PAGE < int(total)
                            if re.fullmatch('[0-9]{1,10}', total) else len(raw) == WORKSPACES_PER_PAGE)
    return repositories, page < MAX_WORKSPACE_PAGE and has_more


def register_conversations(blueprint, api, store, principal, document, identifier, uuid_str, readable_receipt):
    @blueprint.get(api + '/workspaces')
    def workspaces():
        _, client = principal()
        value = request.args.get('page', '1')
        if (set(request.args) - {'page'} or len(request.args.getlist('page')) > 1
                or not re.fullmatch('[1-9][0-9]{0,4}', value) or int(value) > MAX_WORKSPACE_PAGE):
            raise BoundaryError('INVALID_REQUEST', 400)
        rows, more = workspace_page(client, int(value))
        return jsonify(workspaces=rows, has_more=more)

    @blueprint.get(api + '/conversations/search')
    def search_conversations():
        user, client = principal()
        query = request.args.get('q', '').strip()
        if (set(request.args) != {'q'} or len(request.args.getlist('q')) != 1
                or not 1 <= len(query) <= 100 or '\x00' in query):
            raise BoundaryError('INVALID_REQUEST', 400)
        access = {}

        def can_read(repo_id):
            if repo_id not in access:
                access[repo_id] = accessible_workspace(client, repo_id) is not None
            return access[repo_id]

        results = []
        for row in store.search_conversations(user['id'], query):
            sources = row.pop('_source_repositories', ())
            title_matched = row.pop('_title_matched', False)
            if all(can_read(repo_id) for repo_id in sources):
                results.append(row)
            elif title_matched:
                results.append(dict(row, excerpt=None, turn_id=None, role=None))
        return jsonify(conversations=results)

    @blueprint.route(api + '/conversations', methods=['GET', 'POST'])
    def conversations():
        user, client = principal()
        if request.method in ('GET', 'HEAD'):
            if (not set(request.args) <= {'archived'} or len(request.args.getlist('archived')) > 1
                    or request.args.get('archived', '0') not in ('0', '1')):
                raise BoundaryError('INVALID_REQUEST', 400)
            rows = store.conversations(user['id'], archived=request.args.get('archived') == '1')
            repo_ids = {row['workspace_id'] for row in rows if row['workspace_id'] is not None}
            if repo_ids:
                repositories, _more = workspace_page(client, 1)
                workspaces = {item['id']: item for item in repositories if item['id'] in repo_ids}
                # A linked repository may be beyond the first page. Resolve only
                # missing IDs, once each, using the same fresh access check.
                for repo_id in sorted(repo_ids - workspaces.keys()):
                    workspaces[repo_id] = accessible_workspace(client, repo_id)
                for row in rows:
                    row['workspace'] = workspaces.get(row['workspace_id'])
            return jsonify(conversations=rows)
        body = document((), ('title', 'fork_from', 'before_turn_id', 'workspace_id'))
        if (('fork_from' in body) != ('before_turn_id' in body)
                or 'fork_from' in body and 'workspace_id' in body):
            raise BoundaryError('INVALID_REQUEST', 400)
        fork_from = uuid_str(body['fork_from']) if 'fork_from' in body else None
        before_turn_id = uuid_str(body['before_turn_id']) if 'before_turn_id' in body else None
        return jsonify(store.create_conversation(
            user['id'], title_value(body), fork_from=fork_from, before_turn_id=before_turn_id,
            workspace_id=workspace_value(body, client),
        )), 201

    @blueprint.route(api + '/conversations/<conversation_id>', methods=['GET', 'PATCH'])
    def conversation(conversation_id):
        user, client = principal()
        conversation_id = identifier(conversation_id)
        if request.method in ('GET', 'HEAD'):
            conversation = store.get_conversation(user['id'], conversation_id)
            workspace_id = conversation['workspace_id']
            conversation['workspace'] = accessible_workspace(client, workspace_id)
            repositories = {workspace_id: conversation['workspace']} if workspace_id is not None else {}
            for turn in conversation['turns']:
                receipt = readable_receipt(store, user, client, turn['receipt'], repositories=repositories)
                if turn['inherited'] and receipt['status'] == 'needs_confirmation':
                    receipt['next_step'] = None
                turn['receipt'] = receipt
            return jsonify(conversation)
        body = document((), ('title', 'unread', 'archived', 'workspace_id'))
        if not body or any(type(body[field]) is not bool for field in ('unread', 'archived') if field in body):
            raise BoundaryError('INVALID_REQUEST', 400)
        options = {'workspace_id': workspace_value(body, client)} if 'workspace_id' in body else {}
        return jsonify(store.update_conversation(user['id'], conversation_id, title=title_value(body),
                                                 unread=body.get('unread'), archived=body.get('archived'), **options))
