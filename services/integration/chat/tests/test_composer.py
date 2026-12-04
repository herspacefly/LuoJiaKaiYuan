"""输入框设置、附件预览判定、会话用量与本地压缩的单元测试。"""

import pytest

from c03.app import BoundaryError
from chat.composer import (COMPACT_DIGEST_LIMIT, DEFAULTS, composer_patch, composer_view, digest_of,
                           session_stats, sniff_image)


PNG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 32
JPEG = b'\xff\xd8\xff\xe0' + b'\x00' * 32
GIF = b'GIF89a' + b'\x00' * 32
WEBP = b'RIFF\x24\x00\x00\x00WEBPVP8 ' + b'\x00' * 16


def test_sniff_image_recognises_the_previewable_types():
    assert sniff_image(PNG) == 'image/png'
    assert sniff_image(JPEG) == 'image/jpeg'
    assert sniff_image(GIF) == 'image/gif'
    assert sniff_image(WEBP) == 'image/webp'


def test_sniff_image_rejects_anything_that_is_not_an_image():
    assert sniff_image(b'%PDF-1.7' + b'\x00' * 32) is None
    assert sniff_image(b'RIFF\x24\x00\x00\x00WAVEfmt ') is None
    assert sniff_image(b'short') is None
    assert sniff_image('text') is None


def test_composer_view_fills_defaults_and_drops_unknown_values():
    assert composer_view(None) == DEFAULTS
    viewed = composer_view({'effort': 'low', 'pet': 'whale', 'plan': 'yes', 'target': 'nowhere'})
    assert viewed['effort'] == 'low'
    assert viewed['pet'] == DEFAULTS['pet']
    assert viewed['plan'] is False
    assert viewed['target'] == DEFAULTS['target']


def test_composer_patch_accepts_known_fields_only():
    assert composer_patch({'plan': True, 'effort': 'maximal'}) == {'plan': True, 'effort': 'maximal'}
    assert composer_view({'pet': 'spark', 'permission': 'workspace'})['pet'] == 'crab'
    assert composer_view({'pet': 'spark', 'permission': 'workspace'})['permission'] == 'workspace'
    for body in (None, [], {}, {'unknown': 1}, {'plan': 'yes'}, {'effort': 'huge'}, {'pet': 'cat'}, {'pet': 'spark'},
                 {'target': 'nowhere'}, {'permission': 'root'}):
        with pytest.raises(BoundaryError) as raised:
            composer_patch(body)
        assert raised.value.status == 400


def test_digest_keeps_the_shape_of_the_compacted_turns():
    turns = [
        {'message': '  帮我看看仓库  ', 'receipt': {'reply': '这个仓库用 Flask。'}},
        {'message': '再补一个测试', 'receipt': {'summary': '已经补好。'}},
        {'message': 'x' * 400, 'receipt': {}},
    ]
    digest = digest_of(turns)
    assert digest.startswith('此前对话摘要（本地压缩，共 3 轮）')
    assert '1. 用户：帮我看看仓库' in digest
    assert '助手：这个仓库用 Flask。' in digest
    assert '2. 用户：再补一个测试' in digest
    assert '助手：已经补好。' in digest
    assert '…' in digest
    assert len(digest_of(turns * 20)) == COMPACT_DIGEST_LIMIT


def test_session_stats_sums_turns_and_reports_cache_hit():
    conversation = {'turns': [
        {'receipt': {'turn_usage': {'input_tokens': 100, 'output_tokens': 20, 'cached_tokens': 80, 'steps': 2},
                     'model_usage': {'model': 'deepseek-chat'}}},
        {'receipt': {'model_usage': {'input_tokens': 50, 'output_tokens': 10, 'model': 'deepseek-chat'}}},
        {'receipt': {}},
    ]}
    stats = session_stats(conversation)
    assert stats['turns'] == 3
    assert stats['calls'] == 3
    assert stats['input_tokens'] == 150
    assert stats['output_tokens'] == 30
    assert stats['cached_tokens'] == 80
    assert stats['cache_hit'] == 34.8
    assert stats['model'] == 'deepseek-chat'


def test_session_stats_ignores_unreported_usage():
    stats = session_stats({'turns': [{'receipt': {'summary': '没有用量'}}]})
    assert stats['input_tokens'] == 0
    assert stats['cache_hit'] is None
    assert stats['cost_cny'] is None


def test_new_account_follows_the_workspace_and_keeps_saved_choices():
    assert composer_view(None)['permission'] == 'auto'
    assert composer_patch({'permission': 'auto'}) == {'permission': 'auto'}
    assert composer_view({'permission': 'read_only'})['permission'] == 'read_only'
    assert composer_view({'permission': 'full'})['permission'] == 'full'
    assert composer_view({'permission': 'workspace'})['permission'] == 'workspace'


def test_session_stats_accepts_usage_without_a_model_record():
    stats = session_stats({'turns': [{
        'receipt': {'turn_usage': {'input_tokens': 100, 'output_tokens': 20}, 'model_usage': None},
    }]})
    assert stats['calls'] == 1
    assert stats['input_tokens'] == 100
    assert stats['cost_cny'] is None
