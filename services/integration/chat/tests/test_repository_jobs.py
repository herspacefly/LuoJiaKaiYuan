"""Boundaries for observing commit status without claiming execution or merge eligibility."""
import unittest
from unittest.mock import Mock

from c03.app import BoundaryError
from chat.gitea import RepositoryClient
from chat.repository_jobs import MAX_CHECKS, MAX_FINDINGS, repository_check_status, repository_diff_check
from luojia_gitea.client import GiteaError

COMMIT = 'a' * 40
REPOSITORY = dict(id=19, owner='workspace-owner', name='private-repo', private=True)
API_REPOSITORY = {**REPOSITORY, 'owner': {'login': REPOSITORY['owner']}}
CHECK = {'context': 'lint\t/unit', 'status': 'success', 'description': 'private-output',
         'target_url': 'https://localhost/unsafe', 'creator': {'login': 'another-user'}}


def fixture(rows=None, *, reported=0, total=None, state='pending'):
    client = Mock()
    client.repo_by_id.return_value = REPOSITORY
    client.resolve.return_value = COMMIT
    client.repo_info.side_effect = RepositoryClient.repo_info
    client.request.return_value = ({'sha': COMMIT, 'repository': API_REPOSITORY,
                                    'statuses': rows, 'total_count': reported, 'state': state},
                                   {'x-total-count': str(reported if total is None else total)})
    return client


class RepositoryCheckStatusTests(unittest.TestCase):
    def test_read_pins_ref_and_strips_actor_description_and_target_from_checks(self):
        client = fixture([CHECK], reported=1, state='success')
        result = repository_check_status(client, REPOSITORY, 'topic/branch')
        client.repo_by_id.assert_called_once_with(19)
        client.resolve.assert_called_once_with(REPOSITORY, 'topic/branch')
        client.request.assert_called_once_with(
            'GET', '/repos/workspace-owner/private-repo/commits/' + COMMIT + '/status',
            params={'page': 1, 'limit': MAX_CHECKS},
        )
        self.assertEqual(result, {'commit': COMMIT, 'state': 'success', 'total_count': 1,
                                  'checks': [{'context': 'lint /unit', 'state': 'success'}],
                                  'truncated': False, 'gate_eligible': False})

    def test_empty_native_pending_status_represents_absence_of_checks(self):
        result = repository_check_status(fixture(), REPOSITORY)
        self.assertEqual(result, {'commit': COMMIT, 'state': 'unreported', 'total_count': 0,
                                  'checks': [], 'truncated': False, 'gate_eligible': False})

    def test_partial_native_success_does_not_claim_global_success(self):
        row = {**CHECK, 'context': 'tests/ghp_' + 'a' * 34}
        result = repository_check_status(fixture([row], reported=1, total=17, state='success'), REPOSITORY)
        self.assertEqual(result['checks'], [{'context': '受保护的检查名称', 'state': 'success'}])
        self.assertTrue(result['truncated'])
        self.assertEqual((result['state'], result['total_count']), ('unknown', 17))

    def test_invalid_ref_or_revoked_acl_precedes_status_request(self):
        client = fixture()
        with self.assertRaisesRegex(BoundaryError, '^INVALID_REF$'):
            repository_check_status(client, REPOSITORY, 'main:README.md')
        client.repo_by_id.assert_not_called()
        client.repo_by_id.side_effect = BoundaryError('NOT_FOUND', 404)
        with self.assertRaisesRegex(BoundaryError, '^NOT_FOUND$'):
            repository_check_status(client, REPOSITORY)
        client.resolve.assert_not_called()
        client.request.assert_not_called()

    def test_status_must_match_repo_and_commit_and_have_consistent_count(self):
        params = (
            {'sha': 'b' * 40},
            {'repository': {**API_REPOSITORY, 'id': 20}},
            {'statuses': [], 'total_count': 1},
            {'statuses': [{**CHECK, 'status': 'executed'}], 'total_count': 1},
        )
        for changes in params:
            client = fixture([CHECK], reported=1, state='success')
            payload, headers = client.request.return_value
            client.request.return_value = ({**payload, **changes}, headers)
            with self.subTest(changes=changes), self.assertRaisesRegex(GiteaError, '^INVALID_REPOSITORY_CHECK_STATUS$'):
                repository_check_status(client, REPOSITORY)

    def test_requested_full_commit_must_match_resolution(self):
        client = fixture()
        with self.assertRaisesRegex(GiteaError, '^INVALID_COMMIT$'):
            repository_check_status(client, REPOSITORY, 'b' * 40)
        client.request.assert_not_called()


class RepositoryDiffCheckTests(unittest.TestCase):
    def diff_fixture(self, patch):
        client = fixture()
        client.resolve.side_effect = [COMMIT, 'b' * 40]
        client.diff.return_value = patch
        return client

    def test_detects_only_introduced_findings_and_excludes_content_from_receipt(self):
        patch = (b'diff --git a/folder/file with spaces b/folder/file with spaces\n'
                 b'--- a/folder/file with spaces\t\n+++ b/folder/file with spaces\t\n'
                 b'@@ -5,3 +5,4 @@ Section\n context-old  \n-previous  \n+complete-new  \n'
                 b'+ \t<<<<<<< private-repo-content\n+=======\n-removed\n'
                 b'\\ No newline at end of file\n')
        client = self.diff_fixture(patch)
        result = repository_diff_check(client, REPOSITORY, 'main', 'branch')
        client.repo_by_id.assert_called_once_with(19)
        client.diff.assert_called_once_with(REPOSITORY, COMMIT, 'b' * 40)
        self.assertEqual(result['state'], 'issues')
        self.assertFalse(result['gate_eligible'])
        self.assertEqual(result['added_lines_checked'], 3)
        self.assertEqual(result['findings'], [
            {'file': 1, 'path': 'folder/file with spaces', 'line': 6, 'code': 'trailing_whitespace'},
            {'file': 1, 'path': 'folder/file with spaces', 'line': 7, 'code': 'space_before_tab'},
            {'file': 1, 'path': 'folder/file with spaces', 'line': 8, 'code': 'conflict_marker'},
        ])
        self.assertNotIn('private-repo-content', str(result))

    def test_hides_sensitive_paths_handles_crlf_and_counts_binary_skips(self):
        patch = (b'diff --git a/asset.bin b/asset.bin\nBinary files a/asset.bin and b/asset.bin differ\n'
                 b'diff --git a/.env b/.env\n--- a/.env\n+++ b/.env\n@@ -1 +1,2 @@\n'
                 b'-old\n+new\r\n+>>>>>>> conflict\r\n')
        result = repository_diff_check(self.diff_fixture(patch), REPOSITORY, 'main', 'branch')
        self.assertEqual(result['binary_files_skipped'], 1)
        self.assertEqual(result['findings'], [{'file': 2, 'path': '', 'line': 2, 'code': 'conflict_marker'}])

    def test_bounds_findings_without_omitting_count(self):
        patch = (b'diff --git a/new b/new\n--- /dev/null\n+++ b/new\n@@ -0,0 +1,26 @@\n' + b'+trailing \n' * 26)
        result = repository_diff_check(self.diff_fixture(patch), REPOSITORY, 'main', 'branch')
        self.assertTrue(result['truncated'])
        self.assertEqual((result['total_findings'], len(result['findings'])), (26, MAX_FINDINGS))

    def test_rejects_malformed_or_partial_diff(self):
        incomplete = b'diff --git a/new b/new\n--- /dev/null\n+++ b/new\n@@ -0,0 +1,2 @@\n+one\n'
        for source in (b'HTML error', incomplete, incomplete.replace(b'+one\n', b'+one'), {'error': True}):
            with self.subTest(source=source), self.assertRaisesRegex(GiteaError, '^REPOSITORY_DIFF_INVALID$'):
                repository_diff_check(self.diff_fixture(source), REPOSITORY, 'main', 'branch')

    def test_handles_empty_changes_and_quoted_non_ascii_paths(self):
        client = fixture()
        result = repository_diff_check(client, REPOSITORY, COMMIT, 'HEAD')
        self.assertEqual((result['state'], result['added_lines_checked']), ('clean', 0))
        client.diff.assert_not_called()
        patch = (b'diff --git a/repo b/repo\n--- a/repo\n+++ "b/\345\272\223.py"\n'
                 b'@@ -1 +1 @@\n-old\n+new \n')
        result = repository_diff_check(self.diff_fixture(patch), REPOSITORY, 'main', 'branch')
        self.assertEqual(result['findings'][0]['path'], '库.py')
