"""Optional localhost test with disposable Gitea and a native OAuth grant."""
import base64
from contextlib import ExitStack
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
import secrets
import tempfile
import unittest
from unittest.mock import Mock
from uuid import uuid4
from zipfile import ZipFile

from chat.account import perform_account_action, prepare_account_action, read_account_action
from chat.gitea import RepositoryClient
from chat.git_operations import perform_git_action, prepare_merge
from chat.repository_admin import perform_admin_action, prepare_admin_action
from chat.repository_file import perform_file_action, prepare_file_action
from chat.turns import TurnRunner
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
            config.write_text(config.read_text().replace(
                'DISABLE_SSH = true',
                'DISABLE_SSH = true\nLFS_START_SERVER = true\nLFS_JWT_SECRET = ' + secrets.token_urlsafe(32),
            ))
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
                                         'write:user write:repository write:organization', 'Disposable chat Git writes')
            fixture.api(web, origin, 'POST', '/user/repos', token=token, data={
                'name': 'chat-writes', 'private': True, 'auto_init': False,
            })
            client = RepositoryClient(origin + '/api/v1', lambda: grant, ca_file=str(ca), retries=0)
            repo = client.allowed_repo(client.repository(fixture.OWNER, 'chat-writes'), write=True)
            account = client.get('/user')
            self.assertFalse(account['is_admin'])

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
            merge_action = {'type': 'merge_pull_request', 'repository': 'workspace',
                            'number': pull['pull_request']['number']}
            expected = prepare_merge(client, repo, merge_action)
            merge = perform_git_action(client, repo, merge_action, expected=expected)
            self.assertEqual(merge['status'], 'succeeded', merge)
            self.assertTrue(merge['pull_request']['merged'])
            self.assertEqual(client.resolve(repo, 'main'), merge['commit_sha'])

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

            def archive_bytes(text):
                output = BytesIO()
                with ZipFile(output, 'w') as archive:
                    archive.writestr('sample.txt', text)
                return output.getvalue()

            def approve_attachment(kind, content, previous_sha=None):
                attachment_id = str(uuid4())
                action = {'type': kind, 'repository': f'{fixture.OWNER}/chat-writes',
                          'path': 'assets/archive.zip', 'branch': 'feature/chat', 'attachment_id': attachment_id}
                store = Mock()
                store.stop_requested.return_value = False
                store.download.return_value = ('archive.zip', content)
                receipt = {'turn_id': str(uuid4()), 'actions': [], 'tools': []}
                user = {'id': account['id'], 'login': account['login']}
                runner = TurnRunner(store, user, client, receipt, [attachment_id], None, agent_mode='full')
                preview = runner.run_in_mode([action])
                self.assertEqual(preview['status'], 'needs_confirmation', preview)
                details = preview['next_step']['action']['details']
                self.assertEqual(preview['next_step']['action']['repository'], repo)
                self.assertEqual(details['file']['path'], action['path'])
                self.assertEqual(details['file']['attachment']['size'], len(content))
                self.assertEqual(details['file']['attachment']['sha256'], sha256(content).hexdigest())
                if previous_sha is not None:
                    self.assertEqual(details['previous_sha'], previous_sha)
                pending = store.save_turn.call_args.args[2]
                self.assertIsNone(pending['workspace'])
                self.assertEqual(pending['agent_mode'], 'full')
                self.assertEqual(client.resolve(repo, action['branch']), details['expected_head'])

                runner = TurnRunner(store, user, client, receipt, pending['attachment_ids'], pending['previous'],
                                    workspace=pending['workspace'], agent_mode=pending['agent_mode'])
                approved = runner.run_in_mode([pending['action']], approved=pending)
                self.assertEqual(approved['status'], 'succeeded', approved)
                result = approved['actions'][0]
                store.download.assert_called_with(account['id'], attachment_id, authorize=runner.authorize_attachment_source)
                raw = web.get(rest + action['path'], params={'ref': result['commit_sha']},
                              headers={'Authorization': 'Bearer ' + grant}, timeout=5)
                self.assertEqual(raw.status_code, 200)
                blob = raw.json()
                self.assertEqual(base64.b64decode(blob['content'], validate=True), content)
                return blob['sha']

            # Exercise the large request path and the documented staged attachment limit.
            first = archive_bytes(b'First payload\x00' + bytes(range(256)) * 400)
            limit = 10 * 1024 * 1024
            replacement = b'Replacement\x00'
            next_archive = archive_bytes(replacement + bytes(limit - len(archive_bytes(replacement))))
            self.assertEqual(len(next_archive), limit)
            first_sha = approve_attachment('create_repository_file', first)
            next_sha = approve_attachment('update_repository_file', next_archive, first_sha)
            self.assertNotEqual(first_sha, next_sha)

            # The chat approval commits the nested attributes and LFS pointer
            # together. Read the ordinary user's original bytes through Gitea.
            identifier = str(uuid4())
            attachment = archive_bytes('Disposable LFS document')
            lfs_path = '课件/作业 & 反馈.docx'
            lfs_action = {'type': 'upload_lfs_attachment', 'repository': 'workspace',
                          'path': lfs_path, 'attachment_id': identifier}
            store = Mock()
            store.stop_requested.return_value = False
            store.download.return_value = ('upload.docx', attachment)
            receipt = {'turn_id': str(uuid4()), 'actions': [], 'tools': []}
            runner = TurnRunner(store, account, client, receipt, [identifier], None,
                                workspace=repo['id'], agent_mode='workspace')
            proposal = runner.run_in_mode([lfs_action])
            self.assertEqual(proposal['status'], 'needs_confirmation', proposal)
            details = proposal['next_step']['action']['details']
            self.assertTrue(details['opens_pull_request'])
            self.assertEqual(details['file']['attachment']['sha256'], sha256(attachment).hexdigest())
            upload_approval = store.save_turn.call_args.args[2]
            uploaded = runner.run_in_mode([lfs_action], approved=upload_approval)
            self.assertEqual(uploaded['status'], 'succeeded', uploaded)
            completed = uploaded['actions'][0]
            self.assertEqual(completed['pull_request']['base'], 'main')
            self.assertFalse(completed['pull_request']['merged'])
            self.assertEqual(client.resolve(repo, 'main'), details['expected_head'])
            with self.assertRaisesRegex(BoundaryError, 'NOT_FOUND'):
                client.read_repository(repo, 'main', lfs_path)
            from urllib.parse import quote
            file_url = f'{origin}/api/v1/repos/{fixture.OWNER}/chat-writes/media/{quote(lfs_path)}'
            media = web.get(file_url, params={'ref': completed['commit_sha']},
                            headers={'Authorization': 'Bearer ' + grant}, timeout=8)
            self.assertEqual(media.status_code, 200)
            self.assertEqual(media.content, attachment)
            document = runner.execute({'type': 'open_office_document', 'repository': 'workspace',
                                       'path': lfs_path, 'branch': completed['branch']})
            self.assertEqual(document['path'], lfs_path)
            self.assertEqual(document['branch'], completed['branch'])

            for change in ({'default_branch': 'feature/chat'}, {'archived': True}, {'archived': False},
                           {'name': 'chat-writes-renamed'}):
                action = {**settings, 'settings': change}
                preview = prepare_admin_action(client, repo, action)
                updated = perform_admin_action(client, repo, action, preview)
                self.assertEqual(updated['status'], 'succeeded', updated)
                raw = client.get('/repositories/' + str(repo['id']))
                self.assertEqual({key: raw[key] for key in change}, change)

            org = {'type': 'create_organization', 'name': 'chat-team-fixture'}
            created = perform_account_action(client, org, prepare_account_action(client, org, account['login']),
                                             account['login'])
            self.assertEqual(created['status'], 'succeeded', created)
            client.api_json('POST', '/orgs/chat-team-fixture/teams',
                            payload={'name': 'Students', 'permission': 'read', 'units_map': {'repo.code': 'read'}})
            teams = read_account_action(client, {'type': 'list_organization_teams',
                                                 'organization': 'chat-team-fixture'}, account['login'])['teams']
            team_id = next(team['id'] for team in teams if team['name'] == 'Students')
            for member in (True, False):
                action = {'type': 'set_team_membership', 'id': team_id, 'user': fixture.OUTSIDER, 'member': member}
                preview = prepare_account_action(client, action, account['login'])
                updated = perform_account_action(client, action, preview, account['login'])
                self.assertEqual(updated['status'], 'succeeded', updated)
                members = read_account_action(client, {'type': 'list_team_members', 'id': team_id},
                                              account['login'])['members']
                self.assertIs(any(user['login'] == fixture.OUTSIDER for user in members), member)
