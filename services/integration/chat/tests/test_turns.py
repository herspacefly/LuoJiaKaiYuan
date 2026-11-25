"""Fault and boundary cases for the chat executor and provider protocol."""
import json
import unittest
from unittest.mock import Mock

from c03.app import BoundaryError
from chat.gitea import RepositoryClient, summarize_diff, valid_ref
from chat.model import Model, read_providers
from chat.store import StaleTurn
from chat.turns import TurnRunner, is_explicit_create, validate_plan, version_list
from luojia_gitea.client import GiteaError, Response

LOGIN = 'student'
USER = {'id': 5, 'login': LOGIN}
REPO = {'id': 19, 'owner': LOGIN, 'name': 'course-notes', 'private': True}
CREATE = {'type': 'create_repository', 'name': 'course-notes'}
ASSOCIATE = {'type': 'associate_attachments', 'repository': 'created'}
BASE = 'a' * 40
HEAD = 'b' * 40


class ExecutorTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.client.repository.side_effect = GiteaError('NOT_FOUND', 404)
        self.client.repo_info.return_value = REPO
        self.client.allowed_repo.return_value = REPO
        self.store = Mock()
        self.receipt = {'turn_id': 'turn', 'actions': []}
        self.runner = TurnRunner(self.store, USER, self.client, self.receipt, ['attachment'], None)

    def test_uncertain_create_skips_dependent_action_without_retry(self):
        self.client.request.side_effect = GiteaError('UPSTREAM_TIMEOUT')
        result = self.runner.run([CREATE, ASSOCIATE], explicit_name=REPO['name'])
        self.assertEqual(result['status'], 'unknown')
        self.assertEqual([item['status'] for item in result['actions']], ['unknown', 'skipped'])
        self.client.request.assert_called_once_with('POST', '/user/repos',
                                                    payload={'name': REPO['name'], 'private': True, 'auto_init': False})
        self.store.associate.assert_not_called()

    def test_uncertain_create_with_readback_reports_observed_state_without_association(self):
        self.client.request.side_effect = GiteaError('UPSTREAM_TIMEOUT')
        self.client.repo_by_id.return_value = REPO
        self.store.associate.return_value = []
        self.client.repository.side_effect = [
            GiteaError('NOT_FOUND', 404), {'owner': {'id': USER['id']}, 'empty': True},
        ]
        result = self.runner.run([CREATE, ASSOCIATE], explicit_name=REPO['name'])
        self.assertEqual(result['actions'][0]['verification'], 'observed')
        self.assertEqual(result['actions'][0]['repository'], REPO)
        self.assertEqual(result['status'], 'unknown')
        self.assertEqual(result['actions'][1]['status'], 'skipped')
        self.assertEqual(self.client.request.call_count, 1)
        self.store.associate.assert_not_called()

    def test_unknown_create_check_takes_priority_over_a_separate_clarification(self):
        self.client.request.side_effect = GiteaError('UPSTREAM_TIMEOUT')
        result = self.runner.run([CREATE, {'type': 'list_branches', 'repository': 'previous'}],
                                 explicit_name=REPO['name'])
        self.assertEqual(result['status'], 'unknown')
        self.assertEqual(result['next_step']['type'], 'check_repository')

    def test_no_write_when_confirmation_needed_or_name_exists(self):
        result = self.runner.run([CREATE, ASSOCIATE])
        self.assertEqual(result['status'], 'needs_confirmation')
        self.assertEqual(result['next_step']['name'], REPO['name'])
        self.client.request.assert_not_called()
        self.client.repository.side_effect = None
        self.client.repository.return_value = REPO
        result = self.runner.run([CREATE, ASSOCIATE], confirmed_name=REPO['name'])
        self.assertEqual(result['actions'][0]['code'], 'REPOSITORY_EXISTS')
        self.client.request.assert_not_called()

    def test_wrong_owner_or_unknown_private_state_never_allows_association(self):
        self.client.request.return_value = ({}, {})
        self.client.repository.side_effect = [
            GiteaError('NOT_FOUND', 404), {'owner': {'id': USER['id'] + 1}, 'empty': True},
        ]
        result = self.runner.run([CREATE, ASSOCIATE], explicit_name=REPO['name'])
        self.assertEqual(result['status'], 'unknown')
        self.store.associate.assert_not_called()

    def test_same_name_association_does_not_use_preexisting_repository(self):
        self.client.repository.side_effect = None
        self.client.repository.return_value = REPO
        result = self.runner.run([CREATE, {**ASSOCIATE, 'repository': 'Student/course-notes'}],
                                 explicit_name=REPO['name'])
        self.assertEqual([item['status'] for item in result['actions']], ['failed', 'skipped'])
        self.client.request.assert_not_called()
        self.store.associate.assert_not_called()

    def test_worker_without_lease_cannot_start_an_action(self):
        self.store.save_turn.side_effect = StaleTurn
        with self.assertRaises(StaleTurn):
            self.runner.run([CREATE], explicit_name=REPO['name'])
        self.client.repository.assert_not_called()

    def test_successful_association_requires_current_push_access(self):
        self.client.repository.side_effect = None
        self.client.allowed_repo.side_effect = BoundaryError('NOT_FOUND', 404)
        result = self.runner.run([{**ASSOCIATE, 'repository': LOGIN + '/course-notes'}])
        self.assertEqual(result['actions'][0]['code'], 'NOT_FOUND')
        self.client.allowed_repo.assert_called_once_with(self.client.repository.return_value, write=True)
        self.store.associate.assert_not_called()


class PlanTests(unittest.TestCase):
    def test_explicit_creation_targets_the_exact_name(self):
        self.assertTrue(is_explicit_create('创建私有仓库 course-notes', 'course-notes'))
        self.assertTrue(is_explicit_create('请创建私有仓库 course-notes，并关联这两个附件。', 'course-notes'))
        self.assertTrue(is_explicit_create('新建一个叫 course-notes 的私有仓库，把附件关联上。', 'course-notes'))
        self.assertFalse(is_explicit_create('不要创建私有仓库 course-notes', 'course-notes'))
        self.assertFalse(is_explicit_create('创建私有仓库 course-notes-archive', 'course-notes'))

    def test_ambiguous_create_suffixes_require_confirmation(self):
        messages = ('创建私有仓库 course-notes 吗？',
                    '创建私有仓库 course-notes 之前先问我',
                    '新建一个叫 course-notes 的私有仓库，先等我确认。',
                    'create a private repo course-notes if I confirm later')
        for message in messages:
            with self.subTest(message=message):
                self.assertFalse(is_explicit_create(message, REPO['name']))

    def test_invalid_plan_is_rejected_before_any_action(self):
        for actions in ([CREATE] * 2, [CREATE] * 5, [ASSOCIATE, CREATE],
                        [{'type': 'run_command'}], [{**CREATE, 'private': False}],
                        [{**ASSOCIATE, 'repository': 'previous', 'attachment_ids': ['other']}],
                        [{'type': 'compare_versions', 'repository': 'owner/repo', 'base': '../api', 'head': HEAD}]):
            with self.subTest(actions=actions), self.assertRaisesRegex(BoundaryError, 'MODEL_INVALID_RESPONSE'):
                validate_plan({'actions': actions}, {'owned'})

    def test_git_ref_validation_and_upstream_shape(self):
        self.assertTrue(valid_ref('refs/heads/项目/分支'))
        for ref in ('refs/../foo', 'a/@{b}', 'refs//heads/main', 'a%2Fb', 'branch.lock', 'branch?x'):
            self.assertFalse(valid_ref(ref), ref)
        with self.assertRaisesRegex(GiteaError, 'INVALID_VERSION_LIST'):
            version_list([{'name': 'main', 'commit': {'sha': HEAD}}], 'branches', 20)


class DiffTests(unittest.TestCase):
    def test_diff_reads_sha_pins_on_same_origin(self):
        transport = Mock(side_effect=[
            Response(200, {'Content-Type': 'application/json'}, json.dumps([{'sha': BASE}]).encode()),
            Response(200, {'Content-Type': 'text/plain; charset=utf-8'}, b''),
        ])
        client = RepositoryClient('https://git.example/api/v1', lambda: 'user-token', transport=transport)
        self.assertEqual(client.resolve(REPO, 'refs/heads/课'), BASE)
        self.assertEqual(client.diff(REPO, BASE, HEAD), b'')
        self.assertIn('/commits?sha=refs%2Fheads%2F%E8%AF%BE', transport.call_args_list[0].args[1])
        _, url, headers, *_ = transport.call_args.args
        self.assertEqual(url, f'https://git.example/api/v1/repos/{LOGIN}/course-notes/compare/{BASE}..{HEAD}?output=diff')
        self.assertEqual(headers['Authorization'], 'Bearer user-token')

    def test_exact_diff_counts_quoted_names_and_hunk_prefixes(self):
        raw = (
            b'diff --git a/notes b/notes\n--- a/notes\n+++ b/notes\n'
            b'@@ -1 +1,2 @@\n-old\n+++ apparent-header\n+new\n'
            b'diff --git a/old name b/new name\nsimilarity index 100%\n'
            b'rename from old name\nrename to new name\n'
            b'diff --git "a/\\344\\270\\255" "b/\\344\\270\\255"\nold mode 100644\nnew mode 100755\n'
        )
        diff = summarize_diff(raw)
        self.assertEqual([item['name'] for item in diff['files']], ['notes', 'new name', '中'])
        self.assertEqual((diff['additions'], diff['deletions']), (2, 1))
        with self.assertRaisesRegex(GiteaError, 'INCOMPLETE_DIFF'):
            summarize_diff(raw.split(b'+++ apparent-header')[0])


class ModelTests(unittest.TestCase):
    def test_only_deployment_https_endpoint_and_user_key_in_header(self):
        endpoint = 'https://model.example/v1/chat/completions'
        providers = read_providers(json.dumps({'fixture': {'label': 'Fixture', 'url': endpoint}}))
        key = 'test-user-model-key'
        payload = {'message': '查仓库', 'attachments': [{'id': 'staged', 'name': 'notes', 'size': 10}]}
        content = json.dumps({'actions': [{'type': 'list_repositories'}]})
        transport = Mock(return_value=Response(200, {}, json.dumps({'choices': [{'message': {'content': content}}]}).encode()))
        model = Model(providers, transport=transport)
        result = model.propose({'provider': 'fixture', 'model': 'chosen-model'}, key, [], payload)
        self.assertEqual(result['actions'][0]['type'], 'list_repositories')
        method, url, headers, body, *_ = transport.call_args.args
        self.assertEqual((method, url, headers['Authorization']), ('POST', endpoint, 'Bearer ' + key))
        self.assertNotIn(key.encode(), body)
        self.assertEqual(json.loads(json.loads(body)['messages'][-1]['content']), payload)

    def test_key_echo_redirect_and_unconfigured_endpoint_are_rejected(self):
        with self.assertRaises(ValueError):
            read_providers('{"fixture":{"label":"test","url":"http://example.test/chat/completions"}}')
        providers = {'fixture': {'url': 'https://model.example/chat/completions'}}
        key = 'test-user-model-key'
        body = json.dumps({'choices': [{'message': {'content': json.dumps({'reply': key})}}]}).encode()
        for status, expected in ((200, 'MODEL_INVALID_RESPONSE'), (302, 'MODEL_UNAVAILABLE')):
            model = Model(providers, transport=Mock(return_value=Response(status, {}, body)))
            with self.assertRaisesRegex(BoundaryError, expected):
                model.propose({'provider': 'fixture', 'model': 'chosen'}, key, [], {})


if __name__ == '__main__':
    unittest.main()
