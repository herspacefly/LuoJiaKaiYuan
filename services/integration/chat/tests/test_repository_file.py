"""Focused regression tests for creating a named repository text file."""

import unittest
from unittest.mock import Mock, patch

from c03.app import BoundaryError

from chat.repository_file import perform_file_action, prepare_file_action

TURN = '7f528901-2345-4321-8321-0123456789ab'
BASE = 'a' * 40
COMMIT = 'b' * 40
REPO = {'id': 17, 'owner': 'owner', 'name': 'notes', 'private': True}
CREATE = {'type': 'create_repository_file', 'repository': 'workspace', 'path': 'README.md',
          'content': 'HELLO WORLD!'}


class RepositoryFileTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.client.allowed_repo.return_value = REPO
        self.client.repository.return_value = {'default_branch': 'main', 'empty': False,
                                               'archived': False, 'mirror': False}

    @patch('chat.repository_file.perform_git_action')
    def test_empty_repository_commits_exact_contents_once_on_initial_branch(self, perform):
        self.client.repository.return_value['empty'] = True
        state = prepare_file_action(self.client, REPO, CREATE, TURN)
        self.assertFalse(state['opens_pull_request'])
        perform.return_value = {'type': 'commit_files', 'status': 'succeeded', 'commit_sha': COMMIT}
        result = perform_file_action(self.client, REPO, CREATE, state)
        self.assertEqual((result['status'], result['branch'], result['commit_sha']), ('succeeded', 'main', COMMIT))
        perform.assert_called_once_with(self.client, REPO, {
            'type': 'commit_files', 'repository': 'workspace', 'branch': 'main',
            'expected_head': None, 'message': 'Create README.md',
            'files': [{'operation': 'create', 'path': 'README.md', 'content': 'HELLO WORLD!'}],
        })

    @patch('chat.repository_file.git_json')
    @patch('chat.repository_file.branch_state', return_value=(BASE, True))
    def test_existing_readme_stops_before_any_write(self, branch, read):
        read.return_value = {'type': 'file', 'path': 'README.md'}
        with self.assertRaisesRegex(BoundaryError, 'GIT_FILE_ALREADY_EXISTS'):
            prepare_file_action(self.client, REPO, CREATE, TURN)
        self.client.request.assert_not_called()
        self.assertEqual(read.call_args.kwargs['query'], {'ref': BASE})

    @patch('chat.repository_file.perform_git_action')
    @patch('chat.repository_file.check_ref')
    @patch('chat.repository_file.git_json', side_effect=BoundaryError('NOT_FOUND', 404))
    @patch('chat.repository_file.branch_state', return_value=(BASE, True))
    def test_default_branch_uses_feature_branch_commit_and_pull_request(self, branch, read, check, perform):
        state = prepare_file_action(self.client, REPO, CREATE, TURN)
        self.assertEqual(state['branch'], 'chat/create-file-7f5289012345')
        perform.side_effect = [
            {'type': 'create_branch', 'status': 'succeeded'},
            {'type': 'commit_files', 'status': 'succeeded', 'commit_sha': COMMIT},
            {'type': 'create_pull_request', 'status': 'succeeded', 'pull_request': {'number': 4}},
        ]
        result = perform_file_action(self.client, REPO, CREATE, state)
        self.assertEqual((result['status'], result['commit_sha'], result['pull_request']['number']),
                         ('succeeded', COMMIT, 4))
        actions = [call.args[-1] for call in perform.call_args_list]
        self.assertEqual(actions[0]['base_sha'], BASE)
        self.assertEqual(actions[1]['expected_head'], BASE)
        self.assertEqual(actions[1]['branch'], actions[0]['branch'])
        self.assertEqual(actions[2]['base'], 'main')

        perform.side_effect = [
            {'type': 'create_branch', 'status': 'succeeded'},
            {'type': 'commit_files', 'status': 'succeeded', 'commit_sha': COMMIT},
            BoundaryError('GIT_WRITE_REJECTED', 403),
        ]
        result = perform_file_action(self.client, REPO, CREATE, state)
        self.assertEqual((result['status'], result['commit_sha'], result['code']),
                         ('partial', COMMIT, 'GIT_WRITE_REJECTED'))
