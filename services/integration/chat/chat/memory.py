"""长期记忆：账号级的事实、偏好和背景，随每轮请求一起发给所选模型。

记忆完全由用户自己维护，平台不从对话里自动抽取。写入上限 100 条、
单条 500 字符；注入模型时按“置顶优先、最近优先”最多 20 条、2000 字符，
超出部分不发送，界面上会显示实际注入的条数。
"""
from datetime import datetime
from flask import jsonify, request

from c03.app import BoundaryError

MAX_ENTRIES = 100
MAX_CONTENT = 500
INJECT_ENTRIES = 20
INJECT_CHARS = 2000
KINDS = ('fact', 'preference', 'context')


def invalid(code='MEMORY_INVALID'):
    return BoundaryError(code, 400)


def content_value(value):
    if not isinstance(value, str):
        raise invalid()
    text = ' '.join(value.split())
    if not 1 <= len(text) <= MAX_CONTENT:
        raise invalid()
    return text


def kind_value(value):
    if value not in KINDS:
        raise invalid()
    return value


def public_memory(row):
    def stamp(value):
        return value.isoformat() if isinstance(value, datetime) else str(value)
    return {'id': str(row['id']), 'kind': row['kind'], 'content': row['content'],
            'pinned': bool(row['pinned']), 'created_at': stamp(row['created_at']),
            'updated_at': stamp(row['updated_at'])}


def register_memory(blueprint, api, store, principal, document, identifier):
    """把 /memory 的增删改查挂到现有蓝图；辅助函数由调用方注入。"""

    @blueprint.get(api + '/memory')
    def memory_list():
        user, _ = principal()
        entries = [public_memory(row) for row in store.list_memories(user['id'], MAX_ENTRIES)]
        injected = store.injected_memories(user['id'], INJECT_ENTRIES, INJECT_CHARS)
        return jsonify(entries=entries,
                       limits={'entries': MAX_ENTRIES, 'content': MAX_CONTENT,
                               'injected_entries': INJECT_ENTRIES, 'injected_chars': INJECT_CHARS},
                       injection={'entries': len(injected), 'chars': sum(len(item['content']) for item in injected)})

    @blueprint.post(api + '/memory')
    def memory_create():
        user, _ = principal()
        body = document(('content',), ('kind', 'pinned'))
        kind = kind_value(body.get('kind', 'fact'))
        content = content_value(body['content'])
        pinned = body.get('pinned', False)
        if not isinstance(pinned, bool):
            raise invalid()
        if store.count_memories(user['id']) >= MAX_ENTRIES:
            raise BoundaryError('MEMORY_LIMIT', 409)
        row = store.add_memory(user['id'], kind, content, pinned)
        if row is None:
            raise BoundaryError('MEMORY_LIMIT', 409)
        return jsonify(entry=public_memory(row)), 201

    @blueprint.route(api + '/memory/<memory_id>', methods=['PATCH', 'DELETE'])
    def memory_item(memory_id):
        user, _ = principal()
        memory_id = identifier(memory_id)
        if request.method == 'DELETE':
            if not store.delete_memory(user['id'], memory_id):
                raise BoundaryError('NOT_FOUND', 404)
            return '', 204
        body = document((), ('content', 'pinned'))
        if not body:
            raise invalid()
        content = content_value(body['content']) if 'content' in body else None
        pinned = body.get('pinned')
        if 'pinned' in body and not isinstance(pinned, bool):
            raise invalid()
        row = store.update_memory(user['id'], memory_id, content, pinned)
        if row is None:
            raise BoundaryError('NOT_FOUND', 404)
        return jsonify(entry=public_memory(row))

    @blueprint.delete(api + '/memory')
    def memory_clear():
        user, _ = principal()
        store.clear_memories(user['id'])
        return '', 204
