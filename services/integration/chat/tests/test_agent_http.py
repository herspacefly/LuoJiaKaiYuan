"""Exercise the HTTP workbench, agent, and provider protocol together."""
from copy import deepcopy
import json
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import ANY, Mock, patch
from uuid import uuid4

from cryptography.fernet import Fernet
from flask import g

from c03.app import BoundaryError
from chat.app import API, create_app
from chat.store import PRESERVE_SEARCH_KEY
from chat.webtools import FETCH_URL, SEARCH_URL
from luojia_gitea.client import Response

ORIGIN = 'https://platform.example'
CUSTOM_URL = 'https://model.example/v1/chat/completions'
PRESET_URL = 'https://api.deepseek.com/chat/completions'
MODEL_KEY = 'fixture-private-model-key'
SEARCH_KEY = 'fixture-private-search-key'
USER_ID = 17
CSRF = 'fixture-session-csrf'
PAGE_URL = 'https://example.com/academic-calendar'
QUERY = '武汉大学校历'
FILE_CONTENT = '这份私人附件只用于核对日期。'
PAGE_CONTENT = '网页正文辨识串'
SEARCH_EXCERPT = '搜索结果详细节选辨识串'


def response(value):
    return Response(200, {'Content-Type': 'application/json'}, json.dumps(value, ensure_ascii=False).encode())


def model_response(plan):
    return response({'choices': [{'message': {'content': json.dumps(plan, ensure_ascii=False)}}]})


class AgentHttpTests(TestCase):
    def setUp(self):
        sessions = self.enterContext(TemporaryDirectory())
        self.store = self.enterContext(patch('chat.app.Store')).return_value
        self.store.injected_memories.return_value = []
        self.enterContext(patch('chat.app.identity', side_effect=self.identity))
        self.enterContext(patch('c03.app.identity', side_effect=self.identity))
        self.custom = Mock()
        self.preset = Mock()
        self.web = Mock()
        self.saved = []
        self.store.model.return_value = None
        self.store.put_model.side_effect = self.save_config
        self.store.claim.return_value = (None, True)
        self.store.save_turn.side_effect = lambda user, receipt, pending: self.saved.append(deepcopy(receipt))
        self.store.get_turn.side_effect = lambda user, identifier: {'receipt': self.saved[-1]}
        self.attachment = {'id': str(uuid4()), 'name': 'notes.txt', 'size': len(FILE_CONTENT.encode()),
                           'expires_at': '2026-11-26T10:00:00+00:00'}
        self.store.attachments.return_value = [self.attachment]
        self.store.visible_attachments.return_value = [self.attachment]
        self.store.download.return_value = ('notes.txt', FILE_CONTENT.encode())
        self.client = create_app({
            'TESTING': True,
            'CHAT_PUBLIC_ORIGIN': ORIGIN,
            'CHAT_GITEA_ORIGIN': ORIGIN,
            'CHAT_SECRET_KEY': 'fixture-only-session-signing-credential',
            'CHAT_DATABASE_URL': 'postgresql+psycopg://integration:fixture@127.0.0.1/integration',
            'CHAT_TOKEN_KEY': Fernet.generate_key(),
            'CHAT_MODEL_KEY': Fernet.generate_key(),
            'CHAT_CLIENT_ID': 'fixture-client',
            'CHAT_CLIENT_SECRET': 'fixture-client-secret',
            'CHAT_SESSION_DIR': sessions,
            'CHAT_PROVIDERS': json.dumps({'deepseek': {'label': 'DeepSeek', 'url': PRESET_URL}}),
            'CHAT_CUSTOM_MODEL_TRANSPORT': self.custom,
            'CHAT_MODEL_TRANSPORT': self.preset,
            'CHAT_WEB_TRANSPORT': self.web,
        }).test_client()
        with self.client.session_transaction(base_url=ORIGIN) as session:
            session['csrf'] = CSRF
        self.headers = {'Origin': ORIGIN, 'X-CSRF-Token': CSRF}

    @staticmethod
    def identity():
        g.c03_user = {'login': 'student'}
        return USER_ID, Mock()

    def save_config(self, user, provider, name, ciphertext, *, endpoint, search_ciphertext, settings,
                    expected_ciphertext):
        self.assertEqual(user, USER_ID)
        prior = self.store.model.return_value
        if search_ciphertext is PRESERVE_SEARCH_KEY:
            search_ciphertext = (prior['search_ciphertext'] if prior and
                                 prior['settings']['search_provider'] == settings['search_provider'] else None)
        self.store.model.return_value = {'provider': provider, 'model': name, 'endpoint': endpoint,
                                         'ciphertext': ciphertext, 'search_ciphertext': search_ciphertext,
                                         'settings': settings}
        return {'provider': provider, 'model': name, 'endpoint': endpoint,
                'has_search_key': search_ciphertext is not None, 'settings': settings}

    def configure(self, *, provider='custom', **extras):
        config = {'provider': provider, 'model': 'fixture-model', 'api_key': MODEL_KEY, **extras}
        if provider == 'custom':
            config['endpoint'] = 'https://MODEL.example/v1/'
        reply = self.client.put(API + '/model', json=config, headers=self.headers, base_url=ORIGIN)
        self.assertEqual(reply.status_code, 200, reply.json)
        for key in (MODEL_KEY, SEARCH_KEY):
            self.assertNotIn(key, reply.text)
        return reply.json['model']

    def send_turn(self, message, *, attachments=(), **extras):
        payload = {'request_id': str(uuid4()), 'message': message, 'attachment_ids': list(attachments), **extras}
        reply = self.client.post(API + '/turns', json=payload, headers=self.headers, base_url=ORIGIN)
        self.assertEqual(reply.status_code, 200, reply.json)
        return reply.json

    @staticmethod
    def model_payload(call):
        return json.loads(json.loads(call.args[3])['messages'][-1]['content'])

    def test_planning_reaches_the_model_and_rejects_a_write_proposal(self):
        self.configure()
        self.custom.return_value = model_response({
            'actions': [{'type': 'create_repository', 'name': 'planned-repository'}],
        })
        receipt = self.send_turn('执行：请创建私有仓库 planned-repository。', agent_mode='full', plan=True)
        self.assertTrue(receipt['plan_mode'])
        self.assertEqual(receipt['agent_mode'], 'read_only')
        self.assertEqual(receipt['actions'][0]['code'], 'AGENT_PERMISSION_DENIED')
        self.assertNotEqual(receipt['next_step']['type'], 'approve_action')
        self.assertIn('PLAN_ONLY', self.model_payload(self.custom.call_args)['plan_mode'])

    def test_explicit_execution_command_applies_only_to_its_turn(self):
        self.configure()
        self.custom.return_value = model_response({
            'actions': [{'type': 'create_repository', 'name': 'command-repository'}],
        })
        prompt = '请创建私有仓库 command-repository。'
        receipt = self.send_turn('执行：' + prompt, agent_mode='read_only')
        self.assertEqual(receipt['agent_mode'], 'full')
        self.assertEqual(receipt['status'], 'needs_confirmation')
        self.assertEqual(receipt['next_step']['action']['type'], 'create_repository')
        self.assertEqual(self.model_payload(self.custom.call_args)['message'], prompt)
        self.assertEqual(self.send_turn(prompt, agent_mode='read_only')['actions'][0]['code'],
                         'AGENT_PERMISSION_DENIED')

    def test_compacted_context_rechecks_old_repository_access_before_model_call(self):
        self.configure()
        self.custom.return_value = model_response({'reply': '继续。'})
        conversation_id = str(uuid4())
        self.store.claim.return_value = ({'workspace_id': None}, True)
        self.store.compaction.return_value = {'turn_count': 2, 'digest': '旧版未经授权的摘要'}
        earlier = [
            {'message': '请整理课程安排。', 'receipt': {'actions': [], 'reply': '周三开会。'}},
            {'message': '请读另一项目。', 'receipt': {'actions': [], 'status': 'succeeded', 'reply': '私有项目内容',
                                                       '_source_repositories': [61]}},
        ]
        recent = [{'message': '继续。', 'receipt': {'actions': []}}] * 4
        self.store.get_conversation.return_value = {'turns': earlier + recent}
        repository = Mock()
        repository.repo_by_id.side_effect = BoundaryError('NOT_FOUND', 404)

        def identity():
            g.c03_user = {'login': 'student'}
            return USER_ID, repository

        with patch('chat.app.identity', side_effect=identity):
            self.send_turn('请继续。', conversation_id=conversation_id, agent_mode='read_only')

        self.assertEqual(repository.repo_by_id.call_args.args, (61,))
        sent = json.loads(self.custom.call_args.args[3])['messages']
        summary, = [row['content'] for row in sent if row['content'].startswith('此前对话摘要')]
        self.assertIn('周三开会。', summary)
        self.assertNotIn('私有项目内容', summary)
        self.assertNotIn('旧版未经授权的摘要', summary)

    def test_custom_model_uses_separate_search_key_and_redacts_persisted_tool_result(self):
        model = self.configure(search_api_key=SEARCH_KEY)
        self.assertEqual((model['endpoint'], model['has_search_key']), (CUSTOM_URL, True))
        attachment_id = self.attachment['id']
        self.custom.side_effect = [
            model_response({'tool': {'type': 'web_search', 'query': QUERY}}),
            model_response({'tool': {'type': 'web_fetch', 'url': PAGE_URL}}),
            model_response({'tool': {'type': 'read_attachment', 'attachment_id': attachment_id}}),
            model_response({'reply': '已结合材料和校历核对。'}),
        ]
        self.web.side_effect = [
            response({'results': [{'title': '公开校历', 'url': PAGE_URL, 'snippet': '简介', 'summary': SEARCH_EXCERPT}]}),
            response({'title': '公开校历', 'content': PAGE_CONTENT}),
        ]
        receipt = self.send_turn(f'请用{QUERY}核对附件。', web_search='auto', attachment_content=True,
                                 attachments=(attachment_id,))
        self.assertEqual(receipt['status'], 'succeeded')
        self.assertEqual([entry['type'] for entry in receipt['tools']], ['web_search', 'web_fetch', 'read_attachment'])
        self.assertEqual([entry['status'] for entry in receipt['tools']], ['succeeded'] * 3)
        self.assertEqual(receipt['tools'][0]['sources'][0]['url'], PAGE_URL)
        self.assertTrue(receipt['attachments'][0]['content_shared'])
        self.store.download.assert_called_once_with(USER_ID, attachment_id, authorize=ANY)

        self.preset.assert_not_called()
        self.assertEqual(self.custom.call_count, 4)
        for call in self.custom.call_args_list:
            method, url, headers, body, *_ = call.args
            self.assertEqual((method, url, headers['Authorization']), ('POST', CUSTOM_URL, 'Bearer ' + MODEL_KEY))
            self.assertNotIn(SEARCH_KEY.encode(), body)
        observed = self.model_payload(self.custom.call_args_list[-1])['observations']
        self.assertEqual(observed[0]['sources'][0]['excerpt'], SEARCH_EXCERPT)
        self.assertEqual(observed[1]['content'], PAGE_CONTENT)
        self.assertEqual(observed[2]['content'], FILE_CONTENT)

        self.assertEqual(self.web.call_count, 2)
        for call, endpoint, payload in zip(self.web.call_args_list, (SEARCH_URL, FETCH_URL),
                                          ({'query': QUERY, 'count': 5, 'need_content': False}, {'url': PAGE_URL}),
                                          strict=True):
            method, url, headers, body, *_ = call.args
            self.assertEqual((method, url, headers['Authorization']), ('POST', endpoint, 'Bearer ' + SEARCH_KEY))
            self.assertEqual(json.loads(body), payload)

        restored = self.client.get(API + '/turns/' + receipt['turn_id'], base_url=ORIGIN)
        self.assertEqual(restored.status_code, 200)
        self.store.get_turn.assert_called_once_with(USER_ID, receipt['turn_id'])
        self.assertEqual(restored.json['tools'], receipt['tools'])
        durable = json.dumps((self.saved, restored.json, receipt), ensure_ascii=False)
        for private in (FILE_CONTENT, PAGE_CONTENT, SEARCH_EXCERPT, MODEL_KEY, SEARCH_KEY):
            self.assertNotIn(private, durable)

    def test_missing_attachment_consent_never_downloads_the_file(self):
        self.configure()
        attachment_id = self.attachment['id']
        self.custom.return_value = model_response({'tool': {'type': 'read_attachment', 'attachment_id': attachment_id}})
        receipt = self.send_turn('帮我看看附件。', attachments=(attachment_id,), web_search='off')
        self.assertEqual(receipt['status'], 'failed')
        data = self.model_payload(self.custom.call_args)
        self.assertNotIn('read_attachment', data['available_tools'])
        self.assertEqual(data['readable_attachment_ids'], [])
        self.assertNotIn('content_shared', receipt['attachments'][0])
        self.store.download.assert_not_called()
        self.web.assert_not_called()

    def test_only_official_preset_can_act_as_default_search_credential(self):
        proposal = model_response({'tool': {'type': 'web_search', 'query': QUERY}})
        answer = model_response({'reply': '本轮查询结束。'})
        self.configure()
        self.custom.side_effect = [proposal, answer]
        receipt = self.send_turn(QUERY, web_search='auto')
        self.assertEqual(receipt['tools'][0]['code'], 'WEB_KEY_REQUIRED')
        self.web.assert_not_called()
        self.configure(provider='deepseek')
        self.preset.side_effect = [proposal, answer]
        self.web.return_value = response({'results': []})
        receipt = self.send_turn(QUERY, web_search='auto')
        self.assertEqual(receipt['status'], 'succeeded')
        self.assertEqual(receipt['tools'][0]['status'], 'succeeded')
        _, endpoint, headers, *_ = self.web.call_args.args
        self.assertEqual((endpoint, headers['Authorization']), (SEARCH_URL, 'Bearer ' + MODEL_KEY))

    def test_legacy_turn_without_search_setting_does_not_call_search(self):
        self.configure(provider='deepseek')
        self.preset.return_value = model_response({'reply': '回答。'})
        receipt = self.send_turn(QUERY)
        self.assertEqual(receipt['tools'], [])
        self.assertNotIn('web_search', self.model_payload(self.preset.call_args)['available_tools'])
        self.web.assert_not_called()

    def test_discovery_reuses_only_same_destination_without_saving(self):
        self.configure(provider='custom')
        self.store.put_model.reset_mock()
        self.custom.return_value = response({'data': [{'id': 'sample-model'}]})
        params = {'provider': 'custom', 'endpoint': 'https://model.example/v1', 'protocol': 'chat_completions'}
        routes = (('/models/discover', params, 200),
                  ('/models/discover', {**params, 'endpoint': 'https://other.example/v1'}, 400),
                  ('/models/discover', {**params, 'protocol': 'responses'}, 400))
        for path, payload, expected in routes:
            result = self.client.post(API + path, json=payload, headers=self.headers, base_url=ORIGIN)
            self.assertEqual(result.status_code, expected, result.json)
            if expected == 200:
                self.assertEqual(result.json, {'models': [{'id': 'sample-model', 'label': 'sample-model'}]})
        self.custom.assert_called_once()
        method, endpoint, headers, *_ = self.custom.call_args.args
        self.assertEqual((method, endpoint, headers['Authorization']),
                         ('GET', 'https://model.example/v1/models', 'Bearer ' + MODEL_KEY))
        self.store.put_model.assert_not_called()

    def test_json_generation_options_reach_model_and_cannot_override_agent_controls(self):
        model = self.configure(request_options={'temperature': 0.3, 'top_p': 0.8})
        self.assertEqual(model['request_options'], {'temperature': 0.3, 'top_p': 0.8})
        self.custom.return_value = model_response({'reply': '回答。'})
        self.send_turn('试用模型。')
        upstream = json.loads(self.custom.call_args.args[3])
        self.assertEqual((upstream['temperature'], upstream['top_p']), (0.3, 0.8))
        for options in ({'tools': []}, {'temperature': True}, {'stop': MODEL_KEY}):
            reply = self.client.put(API + '/model', json={'provider': 'custom', 'model': 'fixture-model',
                                                          'endpoint': CUSTOM_URL, 'request_options': options},
                                    headers=self.headers, base_url=ORIGIN)
            self.assertEqual(reply.status_code, 400, reply.json)
            self.assertNotIn(MODEL_KEY, reply.text)

    def test_model_name_change_preserves_both_keys_and_json_options(self):
        self.configure(search_provider='tavily', search_api_key=SEARCH_KEY, request_options={'temperature': 0.3})
        prior = self.store.model.return_value
        result = self.client.put(API + '/model', json={'provider': 'custom', 'endpoint': CUSTOM_URL,
                                                       'model': 'next-model'}, headers=self.headers, base_url=ORIGIN)
        self.assertEqual(result.status_code, 200, result.json)
        self.assertTrue(result.json['model']['has_search_key'])
        self.assertEqual(result.json['model']['request_options'], {'temperature': 0.3})
        self.assertEqual(self.store.model.return_value['ciphertext'], prior['ciphertext'])
        self.assertEqual(self.store.model.return_value['search_ciphertext'], prior['search_ciphertext'])

    def test_openai_native_search_reuses_key_without_sending_model_context(self):
        self.configure(provider='openai')
        self.custom.return_value = response({'output': [{'type': 'message', 'content': [
            {'type': 'output_text', 'text': '{"reply":"已检查"}'}]}]})
        self.web.return_value = response({'output': [
            {'type': 'web_search_call', 'status': 'completed', 'action': {'sources': []}},
            {'type': 'message', 'content': [{'type': 'output_text', 'text': '公开搜索结果'}]},
        ]})
        self.send_turn(QUERY, web_search='on', attachments=(self.attachment['id'],), attachment_content=True)
        method, endpoint, headers, body, *_ = self.web.call_args.args
        self.assertEqual((method, endpoint, headers['Authorization']),
                         ('POST', 'https://api.openai.com/v1/responses', 'Bearer ' + MODEL_KEY))
        self.assertNotIn(self.attachment['id'], body.decode())
        self.assertNotIn(FILE_CONTENT, body.decode())
        self.store.record_usage.assert_called_once_with(USER_ID, 'openai', 'fixture-model', None)
