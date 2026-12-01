"""输入框的偏好设置、附件预览、会话用量与上下文压缩。

界面上的输入框沿用 Claude 风格的设置项：目标模式、权限、计划模式、推理深度、
上下文与宠物。它们只影响"下一次发送"的行为，因此存在一张按账号的记录表里，
而不是塞进模型配置。会话用量与压缩状态属于对话本身，跟随对话保存。

压缩采用本地摘要：把较早的若干轮提炼成一段按序号的简要记录，随后续对话一起
发给模型，从而释放上下文。它不调用模型，因此结果确定、可测试，也不会产生额外
费用；界面上明确标注为"本地压缩"。
"""

from decimal import Decimal, InvalidOperation

from flask import Response, jsonify, request

from c03.app import BoundaryError

from .pricing import estimate


EFFORTS = ('minimal', 'low', 'medium', 'high', 'maximal')
EFFORT_LABELS = {
    'minimal': 'Minimal',
    'low': 'Low',
    'medium': 'Medium',
    'high': 'High',
    'maximal': 'Max',
}
PETS = ('crab', 'deepy', 'whalegirl', 'off')
PET_LABELS = {'crab': '像素螃蟹', 'deepy': 'Deepy', 'whalegirl': '鲸鱼少女', 'off': '不显示'}
TARGETS = ('computer', 'workspace', 'chat')
TARGET_LABELS = {'computer': 'AI 控制电脑', 'workspace': '只改工作区', 'chat': '只对话'}
PERMISSIONS = ('read_only', 'workspace', 'full')
PERMISSION_LABELS = {'read_only': '只读', 'workspace': '工作区读写', 'full': '完全权限'}
DEFAULTS = {'effort': 'high', 'plan': False, 'target': 'computer', 'permission': 'full', 'pet': 'crab'}
COMPACT_KEEP_TURNS = 4
COMPACT_DIGEST_LIMIT = 6000
IMAGE_SIGNATURES = (
    (b'\x89PNG\r\n\x1a\n', 'image/png'),
    (b'\xff\xd8\xff', 'image/jpeg'),
    (b'GIF87a', 'image/gif'),
    (b'GIF89a', 'image/gif'),
)


def sniff_image(data):
    """按文件头判断图片类型；只有确实能当图片预览的内容才返回类型。"""
    if not isinstance(data, (bytes, bytearray)) or len(data) < 12:
        return None
    for signature, mimetype in IMAGE_SIGNATURES:
        if data.startswith(signature):
            return mimetype
    if data.startswith(b'RIFF') and data[8:12] == b'WEBP':
        return 'image/webp'
    return None


def composer_view(raw):
    """把存储值收敛成完整设置；旧记录或缺字段都退回默认值。"""
    settings = dict(DEFAULTS)
    if isinstance(raw, dict):
        for key in DEFAULTS:
            if key in raw:
                settings[key] = raw[key]
    if settings['effort'] not in EFFORTS:
        settings['effort'] = DEFAULTS['effort']
    if settings['target'] not in TARGETS:
        settings['target'] = DEFAULTS['target']
    if settings['permission'] not in PERMISSIONS:
        settings['permission'] = DEFAULTS['permission']
    if settings['pet'] not in PETS:
        settings['pet'] = DEFAULTS['pet']
    settings['plan'] = settings['plan'] is True
    return settings


def composer_patch(body):
    """校验一次局部更新；未知字段一律拒绝，避免把任意 JSON 写进设置表。"""
    if not isinstance(body, dict) or not body or set(body) - set(DEFAULTS):
        raise BoundaryError('INVALID_REQUEST', 400)
    patch = {}
    for key, value in body.items():
        if key == 'plan':
            if type(value) is not bool:
                raise BoundaryError('INVALID_REQUEST', 400)
        elif key == 'effort' and value not in EFFORTS:
            raise BoundaryError('INVALID_REQUEST', 400)
        elif key == 'target' and value not in TARGETS:
            raise BoundaryError('INVALID_REQUEST', 400)
        elif key == 'permission' and value not in PERMISSIONS:
            raise BoundaryError('INVALID_REQUEST', 400)
        elif key == 'pet' and value not in PETS:
            raise BoundaryError('INVALID_REQUEST', 400)
        patch[key] = value
    return patch


def text_tokens(text):
    """与前端 chat-metrics 相同的粗略估算，用于说明压缩前后的规模。"""
    ascii_count = other_count = 0
    for char in str(text or ''):
        if ord(char) < 128:
            ascii_count += 1
        else:
            other_count += 1
    return -(-ascii_count // 4) + other_count


def clip(text, limit):
    line = ' '.join(str(text or '').split())
    return line if len(line) <= limit else line[:limit - 1] + '…'


def digest_of(turns):
    """较早对话的确定性摘要：逐轮保留用户诉求与助手结论的第一句。"""
    lines = []
    for index, turn in enumerate(turns, 1):
        receipt = turn.get('receipt') or {}
        message = clip(turn.get('message'), 120)
        reply = clip(receipt.get('reply') or receipt.get('summary'), 160)
        entry = f'{index}. 用户：{message}'
        if reply:
            entry += f'\n   助手：{reply}'
        lines.append(entry)
    body = '\n'.join(lines)
    if len(body) > COMPACT_DIGEST_LIMIT:
        body = body[:COMPACT_DIGEST_LIMIT - 1] + '…'
    return f'此前对话摘要（本地压缩，共 {len(turns)} 轮）：\n{body}'


def turn_usage(receipt):
    """单轮用量；旧记录只有 model_usage，也照样计入。"""
    usage = receipt.get('turn_usage')
    if not isinstance(usage, dict):
        usage = receipt.get('model_usage')
    if not isinstance(usage, dict):
        return None
    known = {}
    for key in ('input_tokens', 'output_tokens', 'cached_tokens', 'steps'):
        value = usage.get(key)
        if type(value) is int and value >= 0:
            known[key] = value
    if 'input_tokens' not in known and 'output_tokens' not in known:
        return None
    known.setdefault('steps', 1)
    return known


def session_stats(conversation):
    """按对话累计的用量与费用估算；缓存命中率只在模型回传缓存用量时给出。"""
    input_tokens = output_tokens = cached_tokens = calls = 0
    cost = Decimal('0')
    model_name = None
    for turn in conversation['turns']:
        receipt = turn.get('receipt') or {}
        usage = turn_usage(receipt)
        if usage is None:
            continue
        input_tokens += usage.get('input_tokens', 0)
        output_tokens += usage.get('output_tokens', 0)
        cached_tokens += usage.get('cached_tokens', 0)
        calls += usage.get('steps', 1)
        model_name = receipt.get('model_usage', {}).get('model') or model_name
        if usage.get('input_tokens') is not None:
            priced = estimate({'input_tokens': usage.get('input_tokens', 0),
                               'output_tokens': usage.get('output_tokens', 0),
                               'model': model_name})
            if priced is not None:
                try:
                    cost += Decimal(str(priced['total_cny']))
                except (InvalidOperation, TypeError):
                    pass
    hit = None
    if input_tokens > 0:
        hit = round(cached_tokens * 100 / (input_tokens + cached_tokens), 1)
    return {
        'turns': len(conversation['turns']),
        'calls': calls,
        'input_tokens': input_tokens,
        'output_tokens': output_tokens,
        'cached_tokens': cached_tokens,
        'cache_hit': hit,
        'cost_cny': str(cost) if cost > 0 else None,
        'model': model_name,
    }


def register_composer(blueprint, api, store, principal, identifier):
    """注册输入框设置、附件预览、会话用量与压缩接口。"""

    @blueprint.get(api + '/composer')
    def composer_settings():
        user, _ = principal()
        return jsonify(
            settings=composer_view(store.composer_settings(user['id'])),
            choices={
                'efforts': [{'value': value, 'label': EFFORT_LABELS[value]} for value in EFFORTS],
                'pets': [{'value': value, 'label': PET_LABELS[value]} for value in PETS],
                'targets': [{'value': value, 'label': TARGET_LABELS[value]} for value in TARGETS],
                'permissions': [{'value': value, 'label': PERMISSION_LABELS[value]} for value in PERMISSIONS],
            },
        )

    @blueprint.put(api + '/composer')
    def save_composer_settings():
        user, _ = principal()
        patch = composer_patch(request.get_json(silent=True))
        current = composer_view(store.composer_settings(user['id']))
        current.update(patch)
        return jsonify(settings=composer_view(store.save_composer_settings(user['id'], current)))

    @blueprint.get(api + '/attachments/<attachment_id>/preview')
    def attachment_preview(attachment_id):
        user, _ = principal()
        item = store.download(user['id'], identifier(attachment_id))
        if item is None:
            raise BoundaryError('NOT_FOUND', 404)
        mimetype = sniff_image(item[1])
        if mimetype is None:
            raise BoundaryError('NOT_AN_IMAGE', 415)
        return Response(item[1], mimetype=mimetype, headers={
            'Content-Disposition': 'inline',
            'Cache-Control': 'private, max-age=600',
            'X-Content-Type-Options': 'nosniff',
        })

    @blueprint.get(api + '/conversations/<conversation_id>/stats')
    def conversation_stats(conversation_id):
        user, _ = principal()
        conversation = store.get_conversation(user['id'], identifier(conversation_id))
        return jsonify(session_stats(conversation), compaction=store.compaction(user['id'], conversation['id']))

    @blueprint.route(api + '/conversations/<conversation_id>/compaction', methods=['POST', 'DELETE'])
    def compaction(conversation_id):
        user, _ = principal()
        conversation = store.get_conversation(user['id'], identifier(conversation_id))
        if request.method == 'DELETE':
            store.clear_compaction(user['id'], conversation['id'])
            return '', 204
        turns = conversation['turns']
        if len(turns) <= COMPACT_KEEP_TURNS:
            raise BoundaryError('NOTHING_TO_COMPACT', 409)
        older = turns[:-COMPACT_KEEP_TURNS]
        digest = digest_of(older)
        before = text_tokens(''.join(str(turn.get('message') or '') for turn in older))
        value = {
            'digest': digest,
            'turn_count': len(older),
            'kept': COMPACT_KEEP_TURNS,
            'tokens_before': before,
            'tokens_after': text_tokens(digest),
        }
        return jsonify(compaction=store.save_compaction(user['id'], conversation['id'], value))
