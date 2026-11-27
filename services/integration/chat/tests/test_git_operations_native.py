"""Optional localhost test with disposable Gitea and a native OAuth grant."""
from contextlib import ExitStack
import os
from pathlib import Path
import re
import tempfile
import unittest
from uuid import uuid4

from chat.gitea import RepositoryClient
from chat.git_operations import perform_git_action
from chat.repository_admin import perform_admin_action, prepare_admin_action
from chat.repository_file import perform_file_action, prepare_file_action
from c03.app import BoundaryError

GITEA = os.environ.get('CHAT_GITEA_TEST_BIN')
CADDY = os.environ.get('CHAT_CADDY_TEST_BIN')


@unittest.skipUnless(GITEA and CADDY, 'set CHAT_GITEA_TEST_BIN and CHAT_CADDY_TEST_BIN for the native fixture')
class TestNativeGitOperations(unittest.TestCase):
    def test_current_user_push_and_review(self):
        from deploy import verify_real as fixture

        with tempfile.TemporaryDirectory(prefix='luojia-chat-git-') as work, ExitStack() as resources:
            folder = Path(work)
            (folder / 'gitea').mkdir()
            main, health, upstream = fixture.free_ports(3)
            origin = f'https://localhost:{main}'
            config = fixture.gitea_config(folder, upstream, origin)
            command = [Path(GITEA).resolve(), '--work-path', folder / 'gitea', '--custom-path',
                       fixture.PLATFORM / 'gitea-custom', '--config', config]
            gitea = fixture.start(resources, folder, 'gitea', [*command, 'web'])
            plain = fixture.client(resources)
            fixture.wait_until('gitea-ready', gitea, lambda: plain.get(
                f'http://127.0.0.1:{upstream}/api/healthz', timeout=2).ok)
            passwords = {}
            for name in ('bootstrap', fixture.OWNER, fixture.OUTSIDER):
                output = fixture.run([*command, 'admin', 'user', 'create', '--username', name,
                                      '--email', name + '@example.invalid', '--random-password',
                                      '--random-password-length', '40', '--must-change-password=false',
                                      *(['--admin'] if name == 'bootstrap' else [])])
                passwords[name] = re.search(r"generated random password is '(.*)'", output)[1]
            caddy_config = fixture.caddy_config(folder, main, health, upstream, None)
            caddy = fixture.start(resources, folder, 'caddy', [Path(CADDY).resolve(), 'run', '--config', caddy_config],
                                  {**os.environ, 'XDG_DATA_HOME': str(folder / 'tls'),
                                   'XDG_CONFIG_HOME': str(folder / 'caddy')})
            ca = folder / 'tls/caddy/pki/authorities/local/root.crt'
            web = fixture.client(resources, ca)
            fixture.wait_until('caddy-ready', caddy,
                               lambda: ca.is_file() and web.get(origin + '/api/healthz', timeout=2).ok)
            password = passwords[fixture.OWNER]
            token = fixture.api(web, origin, 'POST', f'/users/{fixture.OWNER}/tokens',
                                auth=(fixture.OWNER, password), data={
                                    'name': 'Disposable setup', 'scopes': ['write:user', 'write:repository'],
                                })['sha1']
            grant = fixture.scoped_token(resources, web, ca, origin, token, password,
                                         'write:user write:repository', 'Disposable chat Git writes')
            fixture.api(web, origin, 'POST', '/user/repos', token=token, data={
                'name': 'chat-writes', 'private': True, 'auto_init': False,
            })
            client = RepositoryClient(origin + '/api/v1', lambda: grant, ca_file=str(ca), retries=0)
            repo = client.allowed_repo(client.repository(fixture.OWNER, 'chat-writes'), write=True)
            self.assertFalse(client.get('/user')['is_admin'])

            def execute(kind, **parameters):
                result = perform_git_action(client, repo, {'type': kind, 'repository': 'workspace', **parameters})
                self.assertEqual(result['repository'], repo)
                return result

            path = 'docs/hello world.txt'
            initial = execute('commit_files', branch='main', expected_head=None, message='Initial notes', files=[
                {'operation': 'create', 'path': path, 'content': 'hello\n'},
                {'operation': 'create', 'path': 'delete.txt', 'content': 'remove me\n'},
            ])
            self.assertEqual(initial['status'], 'succeeded', initial)
            branch = execute('create_branch', branch='feature/chat', base='main', base_sha=initial['commit_sha'])
            self.assertEqual(branch['status'], 'succeeded', branch)
            rest = origin + f'/api/v1/repos/{fixture.OWNER}/chat-writes/contents/'
            response = web.get(rest + 'docs/hello%20world.txt', headers={'Authorization': 'Bearer ' + grant}, timeout=5)
            self.assertEqual(response.status_code, 200)
            blob = response.json()['sha']
            response = web.get(rest + 'delete.txt', headers={'Authorization': 'Bearer ' + grant}, timeout=5)
            self.assertEqual(response.status_code, 200)
            removed = response.json()['sha']
            files = [{'operation': 'update', 'path': path, 'content': 'hello updated\n', 'sha': blob},
                     {'operation': 'create', 'path': 'readme.md', 'content': 'Test repository\n'},
                     {'operation': 'delete', 'path': 'delete.txt', 'sha': removed}]
            with self.assertRaisesRegex(BoundaryError, 'GIT_BRANCH_PROTECTED'):
                execute('commit_files', branch='main', expected_head=initial['commit_sha'], message='Edit main', files=files)
            commit = execute('commit_files', branch=branch['branch'], expected_head=initial['commit_sha'],
                             message='Update notes', files=files)
            self.assertEqual(commit['status'], 'succeeded', commit)
            self.assertEqual(client.read_repository(repo, 'feature/chat', path)['content'], 'hello updated\n')
            self.assertEqual(client.read_repository(repo, 'main', path)['content'], 'hello\n')
            with self.assertRaisesRegex(BoundaryError, 'GIT_BRANCH_CHANGED'):
                execute('commit_files', branch=branch['branch'], expected_head=initial['commit_sha'],
                        message='Stale edit', files=files)
            pull = execute('create_pull_request', head=branch['branch'], base='main', title='Review notes')
            self.assertEqual(pull['status'], 'succeeded', pull)
            merge = execute('merge_pull_request', number=pull['pull_request']['number'])
            self.assertEqual(merge['code'], 'MERGE_GATE_UNAVAILABLE')
            self.assertFalse(merge['pull_request']['merged'])
            self.assertEqual(client.resolve(repo, 'main'), initial['commit_sha'])

            settings = {'type': 'update_repository_settings', 'repository': 'workspace',
                        'settings': {'description': 'Disposable description', 'website': 'https://example.org/'}}
            before = prepare_admin_action(client, repo, settings)
            updated = perform_admin_action(client, repo, settings, before)
            self.assertEqual(updated['status'], 'succeeded', updated)
            self.assertEqual(client.repository(fixture.OWNER, 'chat-writes')['description'], 'Disposable description')
            with self.assertRaisesRegex(BoundaryError, 'REPOSITORY_APPROVAL_STALE'):
                perform_admin_action(client, repo, settings, before)
            share = {'type': 'set_repository_collaborator', 'repository': 'workspace', 'user': fixture.OUTSIDER,
                     'permission': 'read'}
            updated = perform_admin_action(client, repo, share, prepare_admin_action(client, repo, share))
            self.assertEqual(updated['status'], 'succeeded', updated)
            self.assertEqual(updated['effective_permission'], 'read')
            share['permission'] = 'remove'
            updated = perform_admin_action(client, repo, share, prepare_admin_action(client, repo, share))
            self.assertEqual(updated['status'], 'succeeded', updated)
            self.assertFalse(updated['direct_access'])

            readme = {'type': 'create_repository_file', 'repository': 'workspace', 'path': 'README.md',
                      'content': 'HELLO WORLD!'}
            proposal = prepare_file_action(client, repo, readme, str(uuid4()))
            result = perform_file_action(client, repo, readme, proposal)
            self.assertEqual(result['status'], 'succeeded', result)
            self.assertFalse(result['pull_request']['merged'])
            self.assertEqual(client.read_repository(repo, result['branch'], 'README.md')['content'], 'HELLO WORLD!')
