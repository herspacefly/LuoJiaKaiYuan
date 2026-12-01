import time
import unittest

from office.core import CallbackAction, MAX_FILE_BYTES, OfficeBoundaryError
from office.workflow import open_document, save_document


class FakeGitea:
    def __init__(self, *, push=True, lfs_size=30):
        self.repo = {'id': 7, 'name': 'course', 'owner': {'login': 'alice'},
                     'permissions': {'pull': True, 'push': push, 'admin': False}}
        self.meta = {'type': 'file', 'path': '课件/答辩.pptx', 'sha': 'a' * 40,
                     'size': 128, 'lfs_size': lfs_size}
        self.updates = []

    def repository(self, repository_id):
        return self.repo

    def file_metadata(self, repository, branch, path):
        return self.meta

    def update_lfs_file(self, repository, branch, path, content, *, expected_blob_sha, message):
        self.updates.append((branch, path, content, expected_blob_sha, message))
        self.meta = {**self.meta, 'sha': 'b' * 40}
        return {'sha': self.meta['sha']}


class OfficeWorkflowTests(unittest.TestCase):
    def open(self, adapter):
        return open_document(adapter, repository_id=7, branch='main', path='课件/答辩.pptx',
            user_id=9, user_name='同学', session_id='A' * 32, read_capability='B' * 32,
            public_origin='https://code.example.edu', jwt_secret=b's' * 32,
            expires=int(time.time()) + 600)

    def test_open_uses_lfs_size_and_grants_edit_only_with_push(self):
        session, config = self.open(FakeGitea(push=True, lfs_size=MAX_FILE_BYTES))
        self.assertTrue(session.editable)
        self.assertTrue(config['document']['permissions']['edit'])
        session, config = self.open(FakeGitea(push=False))
        self.assertFalse(session.editable)
        self.assertEqual(config['editorConfig']['mode'], 'view')

    def test_open_rejects_oversized_lfs_content_even_if_pointer_is_small(self):
        with self.assertRaisesRegex(OfficeBoundaryError, 'FILE_TOO_LARGE'):
            self.open(FakeGitea(lfs_size=MAX_FILE_BYTES + 1))

    def test_save_rechecks_permission_version_and_sends_sha_precondition(self):
        adapter = FakeGitea()
        session, _ = self.open(adapter)
        saved = save_document(adapter, session, b'edited office file', CallbackAction.SAVE_FINAL)
        self.assertEqual(saved.current_blob_sha, 'b' * 40)
        self.assertEqual(adapter.updates[0][3], 'a' * 40)
        self.assertIn('答辩.pptx', adapter.updates[0][4])

    def test_save_refuses_permission_revocation_and_version_conflict(self):
        adapter = FakeGitea()
        session, _ = self.open(adapter)
        adapter.repo['permissions']['push'] = False
        with self.assertRaisesRegex(OfficeBoundaryError, 'REPOSITORY_NOT_FOUND'):
            save_document(adapter, session, b'changed', CallbackAction.SAVE_FINAL)
        adapter.repo['permissions']['push'] = True
        adapter.meta['sha'] = 'c' * 40
        with self.assertRaisesRegex(OfficeBoundaryError, 'VERSION_CONFLICT'):
            save_document(adapter, session, b'changed', CallbackAction.SAVE_FINAL)

    def test_read_only_and_oversized_save_fail_closed(self):
        read_only = FakeGitea(push=False)
        session, _ = self.open(read_only)
        with self.assertRaisesRegex(OfficeBoundaryError, 'READ_ONLY_SESSION'):
            save_document(read_only, session, b'changed', CallbackAction.SAVE_FINAL)
        writable = FakeGitea()
        session, _ = self.open(writable)
        with self.assertRaisesRegex(OfficeBoundaryError, 'FILE_TOO_LARGE'):
            save_document(writable, session, b'x' * (MAX_FILE_BYTES + 1), CallbackAction.SAVE_FINAL)


if __name__ == '__main__':
    unittest.main()
