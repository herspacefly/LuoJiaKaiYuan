import json
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError

from chat.office_actions import commit_lfs_file, office_page, prepare_lfs_upload
from chat.turns import TurnRunner, validate_plan


REPO = {'id': 42, 'owner': 'owner', 'name': 'course', 'private': True}
HEAD = 'a' * 40
BLOB = 'b' * 40
PATH = '课程资料/作业 & 反馈.docx'


class OfficeActionTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.raw = {'id': 42, 'owner': {'login': 'owner'}, 'name': 'course', 'private': True,
                    'archived': False, 'mirror': False, 'empty': False, 'default_branch': 'feature/office'}
        self.client.repository.return_value = self.raw
        self.client.allowed_repo.return_value = REPO
        self.client.repo_by_id.return_value = REPO
        self.branch = {'commit': {'id': HEAD}, 'name': 'feature/office', 'protected': False}
        self.blob = {'type': 'file', 'mode': '100644', 'path': PATH, 'size': 140, 'sha': BLOB,
                     'lfs_oid': 'c' * 64, 'lfs_size': 1000}
        self.open_action = {'type': 'open_office_document', 'repository': 'workspace', 'path': PATH}
        self.upload_page = {'type': 'open_lfs_upload', 'repository': 'workspace', 'directory': '课程资料'}

    def test_current_document_checks_read_access_and_reads_metadata_only(self):
        self.client._git_read.side_effect = [json.dumps(self.branch), json.dumps({'file_contents': self.blob})]
        runner = TurnRunner(Mock(), {'id': 8, 'login': 'student'}, self.client, {'turn_id': 'fixture', 'actions': []},
                            [], None, workspace=REPO['id'], agent_mode='read_only')

        result = runner.execute(self.open_action)

        self.assertEqual(result['status'], 'succeeded')
        self.assertEqual(result['path'], PATH)
        self.assertEqual(result['branch'], 'feature/office')
        self.client.repo_by_id.assert_called_once_with(REPO['id'], write=False)
        self.client.allowed_repo.assert_called_once_with(self.raw, write=False)
        metadata_call = self.client._git_read.call_args_list[-1]
        self.assertEqual(metadata_call.args[0], '/repos/owner/course/contents-ext')
        self.assertEqual(metadata_call.kwargs['query'], {'ref': HEAD, 'includes': 'lfs_metadata'})
        self.assertNotIn('sha', result)

    def test_lfs_form_requires_live_push_without_writes(self):
        self.client._git_read.return_value = json.dumps(self.branch)
        result = office_page(self.client, REPO, self.upload_page)
        self.assertEqual(result, {'branch': 'feature/office', 'directory': '课程资料'})
        self.client.allowed_repo.assert_called_once_with(self.raw, write=True)
        self.client.post_file_changes.assert_not_called()

        self.client.allowed_repo.side_effect = BoundaryError('NOT_FOUND', 404)
        with self.assertRaisesRegex(BoundaryError, 'NOT_FOUND'):
            office_page(self.client, REPO, self.upload_page)
        self.client._git_read.assert_called_once()

    def test_document_admission_uses_original_lfs_size_and_rejects_symlinks(self):
        for metadata, expected in (({**self.blob, 'lfs_size': 100_000_001}, 'OFFICE_FILE_TOO_LARGE'),
                                   ({**self.blob, 'mode': '120000'}, 'REPOSITORY_CONTENT_UNSUPPORTED')):
            with self.subTest(expected=expected):
                self.client._git_read.side_effect = [json.dumps(self.branch), json.dumps({'file_contents': metadata})]
                with self.assertRaisesRegex(BoundaryError, expected):
                    office_page(self.client, REPO, self.open_action)

    def test_user_input_cannot_supply_a_url_or_escape_path(self):
        invalid = (
            {**self.open_action, 'path': '../private.docx'},
            {**self.open_action, 'path': 'https://elsewhere.example/report.docx'},
            {**self.open_action, 'url': 'https://elsewhere.example'},
            {**self.upload_page, 'directory': '.ssh'},
            {**self.upload_page, 'branch': 'refs/tags/main'},
        )
        for action in invalid:
            with self.subTest(action=action), self.assertRaisesRegex(BoundaryError, 'MODEL_INVALID_RESPONSE'):
                validate_plan({'actions': [action]}, set())
        with self.assertRaisesRegex(BoundaryError, 'OFFICE_UNSUPPORTED_FILE_TYPE'):
            validate_plan({'actions': [{**self.open_action, 'path': 'report.pdf'}]}, set())

    def test_lfs_upload_rejects_unselected_input_and_disabled_storage(self):
        attachment = str(uuid4())
        action = {'type': 'upload_lfs_attachment', 'repository': 'workspace',
                  'path': PATH, 'attachment_id': attachment}
        with self.assertRaisesRegex(BoundaryError, 'MODEL_INVALID_RESPONSE'):
            validate_plan({'actions': [action]}, set())
        self.assertEqual(validate_plan({'actions': [action]}, {attachment}), {'actions': [action]})
        self.client.get.return_value = {'lfs_disabled': True}
        with self.assertRaisesRegex(BoundaryError, 'LFS_UNAVAILABLE'):
            prepare_lfs_upload(self.client, REPO, action, str(uuid4()), attachment=('notes.docx', b'fixture'))
        self.client.get.assert_called_once_with('/settings/repository')
        self.client.post_file_changes.assert_not_called()

    def test_post_write_read_failure_retains_unknown_result(self):
        self.client.get.return_value = {'lfs_disabled': False}
        self.client.post_file_changes.return_value = {'commit': {'sha': HEAD, 'parents': []}}
        action = {'type': 'upload_lfs_attachment', 'path': PATH}
        attributes = PATH.rpartition('/')[0] + '/.gitattributes'
        expected = {'branch': 'main', 'expected_head': None, 'message': 'Upload', 'lfs_attributes': attributes}
        with patch('chat.office_actions.branch_state', side_effect=GiteaError('READ_THROTTLED', 429)):
            result = commit_lfs_file(self.client, REPO, action, expected, b'fixture')
        self.assertEqual(result['status'], 'unknown')
        self.assertEqual(result['code'], 'LFS_COMMIT_UNVERIFIED')
        self.client.post_file_changes.assert_called_once()
