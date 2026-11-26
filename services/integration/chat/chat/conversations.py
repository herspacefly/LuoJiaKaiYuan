"""Account-scoped conversation navigation for both workbench views."""

from flask import jsonify, request

from c03.app import BoundaryError


def title_value(body):
    if 'title' not in body:
        return None
    title = body['title']
    if not isinstance(title, str) or not 0 < len(title) <= 80 or not title.strip() or not title.isprintable():
        raise BoundaryError('INVALID_REQUEST', 400)
    return title.strip()


def register_conversations(blueprint, api, store, principal, document, identifier, uuid_str, readable_receipt):
    @blueprint.route(api + '/conversations', methods=['GET', 'POST'])
    def conversations():
        user, _ = principal()
        if request.method in ('GET', 'HEAD'):
            if (not set(request.args) <= {'archived'} or len(request.args.getlist('archived')) > 1
                    or request.args.get('archived', '0') not in ('0', '1')):
                raise BoundaryError('INVALID_REQUEST', 400)
            return jsonify(conversations=store.conversations(user['id'], archived=request.args.get('archived') == '1'))
        body = document((), ('title', 'fork_from', 'before_turn_id'))
        if ('fork_from' in body) != ('before_turn_id' in body):
            raise BoundaryError('INVALID_REQUEST', 400)
        fork_from = uuid_str(body['fork_from']) if 'fork_from' in body else None
        before_turn_id = uuid_str(body['before_turn_id']) if 'before_turn_id' in body else None
        return jsonify(store.create_conversation(
            user['id'], title_value(body), fork_from=fork_from, before_turn_id=before_turn_id,
        )), 201

    @blueprint.route(api + '/conversations/<conversation_id>', methods=['GET', 'PATCH'])
    def conversation(conversation_id):
        user, client = principal()
        conversation_id = identifier(conversation_id)
        if request.method in ('GET', 'HEAD'):
            conversation = store.get_conversation(user['id'], conversation_id)
            repositories = {}
            for turn in conversation['turns']:
                receipt = readable_receipt(store, user, client, turn['receipt'], repositories=repositories)
                if turn['inherited'] and receipt['status'] == 'needs_confirmation':
                    receipt['next_step'] = None
                turn['receipt'] = receipt
            return jsonify(conversation)
        body = document((), ('title', 'unread', 'archived'))
        if not body or any(type(body[field]) is not bool for field in ('unread', 'archived') if field in body):
            raise BoundaryError('INVALID_REQUEST', 400)
        return jsonify(store.update_conversation(user['id'], conversation_id, title=title_value(body),
                                                 unread=body.get('unread'), archived=body.get('archived')))
