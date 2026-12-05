"""Verify account-scoped repository selection, conversation search and turn context."""

import json
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import ANY, Mock, patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from cryptography.fernet import Fernet
from flask import g

from chat.app import API, create_app
from chat.gitea import RepositoryClient
from luojia_gitea.client import Response


ORIGIN = 'https://platform.example'
USER = 17
WORKSPACE = {'id': 29, 'owner': 'classroom', 'name': 'project', 'private': True}
RAW_REPOSITORY = {**WORKSPACE, 'owner': {'login': WORKSPACE['owner']}, 'permissions': {'pull': True}}


def upstream(payload=None, *, status=200, headers=None):
    return Response(status, {'Content-Type': 'application/json', **(headers or {})}, json.dumps(payload).encode())


class WorkspaceRoutes(TestCase):
    def setUp(self):
        sessions = self.enterContext(TemporaryDirectory())
        self.store = self.enterContext(patch('chat.app.Store')).return_value
        self.store.injected_memories.return_value = []
        self.transport = Mock()
        self.gitea = RepositoryClient(ORIGIN + '/api/v1', lambda: 'repository-test-token', transport=self.transport)
        self.enterContext(patch('chat.app.identity', side_effect=self.identity))
        self.enterContext(patch('c03.app.identity', side_effect=self.identity))
        self.model = self.enterContext(patch('chat.app.Model.propose'))
        key = Fernet.generate_key()
        self.store.model.return_value = {
            'provider': 'deepseek', 'model': 'fixture-model', 'ciphertext': Fernet(key).encrypt(b'fixture-key'),
            'endpoint': None, 'search_ciphertext': None, 'settings': {},
        }
        self.client = create_app({
            'TESTING': True, 'CHAT_PUBLIC_ORIGIN': ORIGIN, 'CHAT_GITEA_ORIGIN': ORIGIN,
            'CHAT_SECRET_KEY': Fernet.generate_key().decode(),
            'CHAT_DATABASE_URL': 'postgresql+psycopg://integration:fixture@127.0.0.1/integration',
            'CHAT_TOKEN_KEY': Fernet.generate_key(), 'CHAT_MODEL_KEY': key,
            'CHAT_CLIENT_ID': 'fixture-client', 'CHAT_CLIENT_SECRET': 'fixture-client-secret',
            'CHAT_SESSION_DIR': sessions,
        }).test_client()
        with self.client.session_transaction(base_url=ORIGIN) as session:
            session['csrf'] = 'fixture-csrf'
        self.headers = {'Origin': ORIGIN, 'X-CSRF-Token': 'fixture-csrf'}

    def identity(self):
        g.c03_user = {'login': 'student'}
        return USER, self.gitea

    def test_workspaces_only_list_current_pull_permission_and_paging(self):
        denied = {**RAW_REPOSITORY, 'id': 30, 'permissions': {'pull': False}}
        self.transport.return_value = upstream([RAW_REPOSITORY, denied], headers={'X-Total-Count': '101'})
        result = self.client.get(API + '/workspaces', query_string={'page': '2'}, base_url=ORIGIN)
        self.assertEqual(result.json, {'workspaces': [WORKSPACE], 'has_more': True})
        _, url, headers, *_ = self.transport.call_args.args
        self.assertEqual(urlsplit(url).path, '/api/v1/user/repos')
        self.assertEqual(parse_qs(urlsplit(url).query), {'page': ['2'], 'limit': ['50']})
        self.assertEqual(headers['Authorization'], 'token repository-test-token')
        for query in ('?page=0', '?page=10001', '?page=1&page=2', '?page=1&owner=student'):
            with self.subTest(query=query):
                self.assertEqual(self.client.get(API + '/workspaces' + query, base_url=ORIGIN).status_code, 400)

    def test_workspace_validation_before_writing_conversation(self):
        def create(workspace_id):
            return self.client.post(API + '/conversations', json={'workspace_id': workspace_id},
                                    headers=self.headers, base_url=ORIGIN)

        for invalid in (True, -1, '29', 2**53):
            self.assertEqual(create(invalid).status_code, 400)
        self.transport.assert_not_called()
        self.transport.return_value = upstream(status=403)
        self.assertEqual(create(WORKSPACE['id']).status_code, 404)
        self.store.create_conversation.assert_not_called()
        self.transport.return_value = upstream(RAW_REPOSITORY)
        self.store.create_conversation.return_value = {'workspace_id': WORKSPACE['id']}
        self.assertEqual(create(WORKSPACE['id']).status_code, 201)
        self.store.create_conversation.assert_called_once_with(
            USER, None, fork_from=None, before_turn_id=None, workspace_id=WORKSPACE['id'],
        )

    def test_search_and_workspace_detail_only_expose_account_scoped_information(self):
        conversation = str(uuid4())
        self.store.get_conversation.return_value = {'id': conversation, 'workspace_id': WORKSPACE['id'], 'turns': []}
        self.transport.return_value = upstream(status=404)
        detail = self.client.get(f'{API}/conversations/{conversation}', base_url=ORIGIN)
        self.assertEqual((detail.status_code, detail.json['workspace']), (200, None))
        self.store.get_conversation.assert_called_once_with(USER, conversation)
        self.store.conversations.return_value = [{'id': conversation, 'workspace_id': WORKSPACE['id']}]
        self.transport.return_value = upstream([RAW_REPOSITORY], headers={'X-Total-Count': '1'})
        grouped = self.client.get(API + '/conversations', base_url=ORIGIN)
        self.assertEqual(grouped.json['conversations'][0]['workspace'], WORKSPACE)
        self.store.search_conversations.return_value = [{'id': conversation}]
        result = self.client.get(API + '/conversations/search', query_string={'q': '  测试_%  '}, base_url=ORIGIN)
        self.assertEqual(result.json, {'conversations': [{'id': conversation}]})
        self.store.search_conversations.assert_called_once_with(USER, '测试_%')

    def test_conversation_list_resolves_repository_beyond_the_first_page_once(self):
        self.store.conversations.return_value = [
            {'id': str(uuid4()), 'workspace_id': WORKSPACE['id']},
            {'id': str(uuid4()), 'workspace_id': WORKSPACE['id']},
        ]
        self.transport.side_effect = [
            upstream([], headers={'X-Total-Count': '101'}),
            upstream(RAW_REPOSITORY),
        ]
        result = self.client.get(API + '/conversations', base_url=ORIGIN)
        self.assertEqual(result.status_code, 200)
        self.assertEqual([row['workspace'] for row in result.json['conversations']],
                         [WORKSPACE, WORKSPACE])
        self.assertEqual(self.transport.call_count, 2)
        self.assertEqual(urlsplit(self.transport.call_args.args[1]).path,
                         f"/api/v1/repositories/{WORKSPACE['id']}")

    def test_missing_repository_from_later_page_remains_unavailable(self):
        self.store.conversations.return_value = [
            {'id': str(uuid4()), 'workspace_id': WORKSPACE['id']},
        ]
        self.transport.side_effect = [upstream([], headers={'X-Total-Count': '101'}),
                                      upstream(status=404)]
        result = self.client.get(API + '/conversations', base_url=ORIGIN)
        self.assertEqual(result.status_code, 200)
        self.assertIsNone(result.json['conversations'][0]['workspace'])

    def test_search_redacts_repository_reply_when_access_is_revoked(self):
        conversation, turn = str(uuid4()), str(uuid4())
        item = {'id': conversation, 'turn_id': turn, 'excerpt': '当前项目的内部摘要', 'role': 'assistant'}

        def search(allowed, title_matched=False):
            self.transport.return_value = upstream(RAW_REPOSITORY) if allowed else upstream(status=404)
            self.store.search_conversations.return_value = [dict(item, _source_repositories=[WORKSPACE['id']],
                                                               _title_matched=title_matched)]
            result = self.client.get(API + '/conversations/search?q=项目', base_url=ORIGIN)
            return result.json['conversations']

        self.assertEqual(search(True), [item])
        self.assertEqual(search(False), [])
        self.assertEqual(search(False, title_matched=True), [dict(item, turn_id=None, excerpt=None, role=None)])

    def test_workspace_metadata_does_not_authorize_contents_and_access_is_rechecked(self):
        self.store.claim.return_value = ({'workspace_id': WORKSPACE['id']}, True)
        self.transport.return_value = upstream(RAW_REPOSITORY)
        self.model.return_value = {'tool': {'type': 'read_repository', 'repository': 'workspace', 'path': 'notes.txt'}}
        payload = {'request_id': str(uuid4()), 'message': '读这份项目的说明', 'attachment_ids': [],
                   'conversation_id': str(uuid4())}
        result = self.client.post(API + '/turns', json=payload, headers=self.headers, base_url=ORIGIN)
        self.assertEqual(result.json['next_step']['code'], 'MODEL_INVALID_RESPONSE')
        model_input = self.model.call_args.args[3]
        self.assertEqual(model_input['workspace'], {'repository': 'classroom/project'})
        self.assertNotIn('read_repository', model_input['available_tools'])
        self.assertEqual(self.transport.call_count, 1)
        self.model.reset_mock()
        self.transport.return_value = upstream(status=404)
        result = self.client.post(API + '/turns', json=payload, headers=self.headers, base_url=ORIGIN)
        self.assertEqual(result.json['next_step']['code'], 'WORKSPACE_UNAVAILABLE')
        self.model.assert_not_called()

    def test_workspace_read_uses_selected_project_and_requires_fresh_repo_access(self):
        self.store.claim.return_value = ({'workspace_id': WORKSPACE['id']}, True)
        self.transport.return_value = upstream(RAW_REPOSITORY)
        self.model.side_effect = [{'tool': {'type': 'read_repository', 'repository': 'workspace', 'path': 'notes.txt'}},
                                  {'reply': '已检查所选仓库。'}]
        payload = {'request_id': str(uuid4()), 'message': '读所选项目的说明', 'attachment_ids': [],
                   'conversation_id': str(uuid4()), 'repository_content': True}
        with patch.object(self.gitea, 'read_repository', return_value={'content': '本次仓库测试数据'}) as read:
            result = self.client.post(API + '/turns', json=payload, headers=self.headers, base_url=ORIGIN)
        self.assertEqual((result.status_code, result.json['status']), (200, 'succeeded'))
        read.assert_called_once_with(WORKSPACE, 'HEAD', 'notes.txt', 0)
        self.assertEqual(self.transport.call_count, 2)
        self.assertNotIn('content', result.json['tools'][0])
        self.assertEqual(self.model.call_args.args[3]['observations'][0]['result']['content'], '本次仓库测试数据')

    def test_explicit_readme_creates_exact_approval_without_asking_the_model(self):
        action = {'type': 'create_repository_file', 'repository': 'workspace', 'path': 'README.md',
                  'content': 'HELLO WORLD!'}
        self.store.claim.return_value = ({'workspace_id': WORKSPACE['id']}, True)
        self.transport.return_value = upstream({**RAW_REPOSITORY, 'permissions': {'pull': True, 'push': True}})

        def submit(mode):
            return self.client.post(API + '/turns', base_url=ORIGIN, headers=self.headers, json={
                'request_id': str(uuid4()), 'conversation_id': str(uuid4()), 'attachment_ids': [], 'agent_mode': mode,
                'message': '“请帮我在我的仓库中创建一个内容为HELLO WORLD!的README.md文件“',
            })

        denied = submit('read_only').json
        self.assertEqual(denied['actions'][0]['code'], 'AGENT_PERMISSION_DENIED')
        self.assertEqual(denied['next_step']['type'], 'agent_permission')
        preview = {'branch': 'main', 'expected_head': None, 'file': {'path': 'README.md', 'content': 'HELLO WORLD!'}}
        with patch('chat.turns.prepare_file_action', return_value=preview) as prepare:
            approved = submit('workspace').json
        self.assertEqual(approved['status'], 'needs_confirmation')
        self.assertEqual(approved['next_step']['action']['details'], preview)
        prepare.assert_called_once_with(self.gitea, WORKSPACE, action, approved['turn_id'])
        self.model.assert_not_called()

    def test_full_mode_edits_a_named_file_without_a_workspace(self):
        self.store.claim.return_value = ({}, True)
        self.transport.return_value = upstream({**RAW_REPOSITORY, 'permissions': {'pull': True, 'push': True}})
        request = {'request_id': str(uuid4()), 'attachment_ids': [], 'agent_mode': 'full',
                   'message': '请在 classroom/project 中把 `config file.yaml` 改为 `answer: 42`'}
        expected = {'file': {'path': 'config file.yaml', 'content': 'answer: 42'}, 'previous_sha': 'b' * 40}
        with patch('chat.turns.prepare_file_action', return_value=expected) as prepare:
            response = self.client.post(API + '/turns', base_url=ORIGIN, headers=self.headers, json=request)
        self.assertEqual(response.json['status'], 'needs_confirmation')
        preview = response.json['next_step']['action']
        self.assertEqual((preview['type'], preview['repository'], preview['details']),
                         ('update_repository_file', WORKSPACE, expected))
        prepare.assert_called_once_with(self.gitea, WORKSPACE, {
            'type': 'update_repository_file', 'repository': 'classroom/project',
            'path': 'config file.yaml', 'content': 'answer: 42',
        }, response.json['turn_id'])
        self.model.assert_not_called()

    def test_full_mode_can_use_single_selected_attachment_as_binary_replacement(self):
        self.store.claim.return_value = ({}, True)
        asset_id = str(uuid4())
        self.store.attachments.return_value = [{'id': asset_id, 'name': '上传文件.zip'}]
        source = ('上传文件.zip', b'PK\x03\x04\xff\x00')
        self.store.download.return_value = source
        self.transport.return_value = upstream({**RAW_REPOSITORY, 'permissions': {'pull': True, 'push': True}})
        request = {'request_id': str(uuid4()), 'attachment_ids': [asset_id], 'agent_mode': 'full',
                   'message': '请在 classroom/project 中用附件替换 `dist/docs package.zip`'}
        with patch('chat.turns.prepare_file_action', return_value={'file': {'attachment': {'id': asset_id}}}) as prepare:
            response = self.client.post(API + '/turns', base_url=ORIGIN, headers=self.headers, json=request)
        self.assertEqual(response.json['status'], 'needs_confirmation')
        self.assertEqual(response.json['next_step']['action']['type'], 'update_repository_file')
        self.store.download.assert_called_once_with(USER, asset_id, authorize=ANY)
        prepare.assert_called_once_with(self.gitea, WORKSPACE, {
            'type': 'update_repository_file', 'repository': 'classroom/project',
            'path': 'dist/docs package.zip', 'attachment_id': asset_id,
        }, response.json['turn_id'], attachment=source)
        self.model.assert_not_called()
