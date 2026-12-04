"""Native streaming fixtures for workbench model proposals."""
from codecs import BOM_UTF8
from contextlib import contextmanager
from io import BytesIO
import json
from unittest import TestCase

from c03.app import BoundaryError
from chat.model import Model
from chat.turns import TurnStopped


KEY = 'fixture-account-secret'
USAGE = {'input_tokens': 12, 'output_tokens': 7}


def event(value, *, separator='\n'):
    content = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return ('data: ' + content + separator * 2).encode()


def choice(text=None, *, reason=None, **delta):
    return {'choices': [{'index': 0, 'delta': {'content': text, **delta}, 'finish_reason': reason}]}


def completion(plan):
    return {'choices': [{'message': {'content': json.dumps(plan)}}],
            'usage': {'prompt_tokens': 12, 'completion_tokens': 7}}


class FixtureResponse(BytesIO):
    status = 200
    length = None

    def read1(self, count):
        return super().read1(min(7, count))

    def getheader(self, name, default=None):
        return self.media if name == 'Content-Type' else default


class FixtureTransport:
    active = False

    def __init__(self, body, media='text/event-stream'):
        self.response = FixtureResponse(body)
        self.response.media = media

    @contextmanager
    def stream(self, endpoint, headers, body, timeout):
        self.call = (endpoint, headers, json.loads(body), timeout)
        self.active = True
        try:
            with self.response:
                yield self.response
        finally:
            self.active = False


class ModelStreamTests(TestCase):
    def propose(self, protocol, endpoint, transport, *, key=KEY):
        self.deltas = []
        self.usage = []
        model = Model({}, custom_transport=transport)

        def delta(text):
            if text:
                self.deltas.append((text, transport.active))

        return model.propose({'provider': 'custom', 'protocol': protocol, 'endpoint': endpoint,
                              'model': 'fixture'}, key, [], {'message': '请求'},
                             on_delta=delta, on_usage=self.usage.append)

    def test_chat_completions_decodes_partial_reply_before_completion_and_reports_usage(self):
        chunks = [choice(reasoning_content='hidden reasoning'), choice(' { "rep'), choice('ly" : "第一段'),
                  choice('\\n\\uD83D'), choice('\\uDE00，然后说：'), choice('\\"好了\\"。" }'),
                  choice(reason='stop'), {'choices': [], 'usage': {'prompt_tokens': 12, 'completion_tokens': 7}}]
        transport = FixtureTransport(b''.join(event(chunk, separator='\r\n') for chunk in chunks + ['[DONE]']))
        expected = '第一段\n😀，然后说："好了"。'
        self.assertEqual(self.propose('chat_completions', 'https://api.openai.com', transport), {'reply': expected})
        self.assertEqual(''.join(text for text, _ in self.deltas), expected)
        self.assertGreater(len(self.deltas), 1)
        self.assertTrue(all(active for _, active in self.deltas))
        self.assertEqual(self.usage, [USAGE])
        url, headers, request, timeout = transport.call
        self.assertEqual((url, headers['Accept'], timeout), ('https://api.openai.com/v1/chat/completions',
                                                             'text/event-stream', 20))
        self.assertTrue(request['stream'])
        self.assertEqual(request['stream_options'], {'include_usage': True})

    def test_responses_ignores_reasoning_and_uses_authoritative_completion(self):
        chunks = [{'type': 'response.reasoning_text.delta', 'delta': 'private'},
                  {'type': 'response.output_text.delta', 'delta': '{"reply":"One'},
                  {'type': 'response.output_text.delta', 'delta': ' two"}'},
                  {'type': 'response.completed', 'response': {
                      'status': 'completed', 'usage': USAGE,
                      'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': '{"reply":"One two"}'}]}],
                  }}]
        transport = FixtureTransport(b''.join(map(event, chunks)))
        self.assertEqual(self.propose('responses', 'https://api.openai.com', transport), {'reply': 'One two'})
        self.assertEqual(self.deltas, [('One', True), (' two', True)])
        self.assertEqual(self.usage, [USAGE])
        self.assertFalse(transport.call[2]['store'])
        self.assertTrue(transport.call[2]['stream'])

    def test_anthropic_merges_cumulative_usage_and_excludes_thinking(self):
        chunks = [{'type': 'message_start', 'message': {'usage': {'input_tokens': 12, 'output_tokens': 1}}},
                  {'type': 'content_block_delta', 'delta': {'type': 'thinking_delta', 'thinking': 'private'}},
                  {'type': 'content_block_start', 'content_block': {'type': 'text', 'text': ''}},
                  {'type': 'content_block_delta', 'delta': {'type': 'text_delta', 'text': '```json\n{"question":"版本'}},
                  {'type': 'content_block_delta', 'delta': {'type': 'text_delta', 'text': '是什么？"}\n```'}},
                  {'type': 'message_delta', 'delta': {'stop_reason': 'end_turn'}, 'usage': {'output_tokens': 7}},
                  {'type': 'message_stop'}]
        transport = FixtureTransport(b''.join(map(event, chunks)))
        self.assertEqual(self.propose('messages', 'https://api.anthropic.com', transport), {'question': '版本是什么？'})
        self.assertEqual(self.deltas, [('版本', True), ('是什么？', True)])
        self.assertEqual(self.usage, [USAGE])
        self.assertTrue(transport.call[2]['stream'])

    def test_gemini_uses_stream_method_and_excludes_thought_parts(self):
        def candidate(parts, **fields):
            return {'candidates': [{'index': 0, 'content': {'parts': parts}, **fields}]}

        chunks = [candidate([{'text': 'private', 'thought': True}, {'text': '{"reply":"你好'}]),
                  candidate([{'text': '世界"}'}], finishReason='STOP'),
                  {'usageMetadata': {'promptTokenCount': 12, 'candidatesTokenCount': 7}}]
        transport = FixtureTransport(b''.join(map(event, chunks)))
        self.assertEqual(self.propose('gemini', 'https://generativelanguage.googleapis.com', transport), {'reply': '你好世界'})
        self.assertEqual(self.deltas, [('你好', True), ('世界', True)])
        self.assertEqual(self.usage, [USAGE])
        self.assertEqual(transport.call[0],
                         'https://generativelanguage.googleapis.com/v1beta/models/fixture:streamGenerateContent?alt=sse')
        self.assertNotIn('stream', transport.call[2])

    def test_multi_event_tool_plan_reassembles_without_previewing_tool_arguments(self):
        chunks = [choice('{"tool":{"type":"draft_file","content":"private tool'), choice(' material"}}'),
                  choice(reason='stop'), '[DONE]']
        transport = FixtureTransport(b''.join(map(event, chunks)))
        self.assertEqual(self.propose('chat_completions', 'https://gateway.example/v1', transport),
                         {'tool': {'type': 'draft_file', 'content': 'private tool material'}})
        self.assertEqual(self.deltas, [])
        self.assertEqual(self.usage, [None])

    def test_stream_can_prefer_usage_or_finish_without_usage(self):
        chunks = [choice('{"reply":"完成"}'), choice(reason='stop')]
        transport = FixtureTransport(b''.join(map(event, chunks)))
        self.assertEqual(self.propose('chat_completions', 'https://gateway.example/v1', transport), {'reply': '完成'})
        self.assertEqual(self.usage, [None])
        self.assertNotIn('stream_options', transport.call[2])

    def test_compatible_gateway_can_reply_with_bounded_json(self):
        transport = FixtureTransport(json.dumps(completion({'reply': '完成'})).encode(), 'application/json; charset=utf-8')
        self.assertEqual(self.propose('chat_completions', 'https://gateway.example/v1', transport), {'reply': '完成'})
        self.assertEqual(self.deltas, [('完成', False)])
        self.assertEqual(self.usage, [USAGE])

    def test_stream_cancellation_closes_transport_without_processing_upstream_content(self):
        transport = FixtureTransport(BOM_UTF8 + b': heartbeat\r\n\r\n' + event(choice('{"reply":"完成"}'))
                                     + event('[DONE]'))
        model = Model({}, custom_transport=transport)

        def stopped(text):
            self.assertEqual(text, '')
            raise TurnStopped

        with self.assertRaises(TurnStopped):
            model.propose({'provider': 'custom', 'endpoint': 'https://gateway.example/v1', 'model': 'fixture'},
                          KEY, [], {'message': '请求'}, on_delta=stopped)
        self.assertFalse(transport.active)
        self.assertTrue(transport.response.closed)

    def test_truncated_invalid_refused_or_credential_bearing_streams_are_rejected(self):
        key = 'fixture-"account-secret'
        for chunks in ([choice('{"reply":"未完成"}')],
                       [choice('{"reply":"未完成"}'), {'error': {'message': 'internal'}}, '[DONE]'],
                       [choice('{"reply":"到达上限"}'), choice(reason='length'), '[DONE]'],
                       [choice(refusal='private refusal'), '[DONE]'],
                       [choice('{"reply":"已收到 fixture-'), choice('\\"account-secret"}'), '[DONE]']):
            with self.subTest(chunks=chunks):
                transport = FixtureTransport(b''.join(map(event, chunks)))
                with self.assertRaisesRegex(BoundaryError, 'MODEL_INVALID_RESPONSE'):
                    self.propose('chat_completions', 'https://api.openai.com', transport, key=key)
                self.assertEqual(self.usage, [])
                visible = ''.join(text for text, _ in self.deltas)
                self.assertNotIn('fixture-', visible)
                self.assertNotIn('private', visible)
