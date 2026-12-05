import io
import json
from pathlib import Path
import re
import secrets
import tempfile
import time
import unittest
from urllib.parse import parse_qs, quote, urlsplit

from cryptography.fernet import Fernet
from sqlalchemy import select

from luojia_gitea.client import Response
from office.app import Draft, Edit, Grant, PREFIX, create_app, db, digest
from office.core import sign_jwt


class FakeGitea:
    def __init__(self):
        self.repo = {'id': 7, 'name': 'course', 'owner': {'login': 'alice'},
                     'permissions': {'pull': True, 'push': True, 'admin': False}}
        self.meta = {'type': 'file', 'path': '课件/答辩.pptx', 'sha': 'a' * 40,
                     'size': 128, 'lfs_size': 1000, 'last_commit_sha': 'c' * 40}
        self.updated = []
        self.created = []
        self.downloads = []

    def repository(self, repository_id):
        return self.repo

    def repository_by_name(self, owner, repository):
        return self.repo

    def file_metadata(self, repository, branch, path):
        return self.meta

    def download_file(self, repository, ref, path):
        self.downloads.append((ref, path))
        return b'original-office-file'

    def update_lfs_file(self, repository, branch, path, content, *, expected_blob_sha, message):
        self.updated.append((content, expected_blob_sha, message))
        self.meta = {**self.meta, 'sha': 'b' * 40}
        return {'sha': 'b' * 40}

    def create_lfs_file(self, repository, branch, path, content, *, message):
        self.created.append((branch, path, content, message))
        return {'sha': 'b' * 40}


class FakeDocumentServer:
    def __init__(self):
        self.requests = []
        self.has_changes = True

    def force_save(self, key, request_id, jwt_secret):
        self.requests.append((key, request_id))
        return self.has_changes

    def download_edited(self, url):
        return b'edited-office-file'


class OfficeAppTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.origin = 'https://code.example.edu'
        self.document_origin = 'https://office.example.edu'
        self.storage_origin = 'http://caddy:8081'
        self.jwt_secret = 'j' * 32
        self.token_key = Fernet.generate_key()
        self.gitea = FakeGitea()
        self.document_server = FakeDocumentServer()

        def identity_transport(method, url, headers, body, timeout, max_bytes):
            return Response(200, {'Content-Type': 'application/json'},
                            '{"id":9,"login":"student","full_name":"珞珈同学"}'.encode())

        self.config = dict(TESTING=True, SECRET_KEY=secrets.token_hex(32),
            SQLALCHEMY_DATABASE_URI='sqlite:///' + self.temp.name + '/office.db',
            OFFICE_TOKEN_KEY=self.token_key, OFFICE_PUBLIC_ORIGIN=self.origin,
            OFFICE_GITEA_ORIGIN=self.origin,
            OFFICE_DOCUMENT_SERVER_ORIGIN=self.document_origin,
            OFFICE_DOCUMENT_STORAGE_ORIGIN=self.storage_origin,
            OFFICE_DOCUMENT_JWT_SECRET=self.jwt_secret,
            OFFICE_CLIENT_ID='office-client', OFFICE_CLIENT_SECRET='office-secret',
            OFFICE_MAX_FILE_BYTES=1024,
            OFFICE_SESSION_DIR=self.temp.name + '/sessions', OFFICE_CA_FILE=None,
            OFFICE_DOCUMENT_CA_FILE=None, OFFICE_IDENTITY_TRANSPORT=identity_transport,
            OFFICE_GITEA_ADAPTER_FACTORY=lambda token: self.gitea,
            OFFICE_DOCUMENT_ADAPTER_FACTORY=lambda: self.document_server)
        self.app = create_app(self.config)
        result = self.app.test_cli_runner().invoke(args=['init-db'])
        self.assertEqual(result.exit_code, 0, result.output)
        self.client = self.app.test_client()
        self.access = 't' * 40
        with self.app.app_context():
            grant = Grant(id='grant', user_id=9, user_name='珞珈同学',
                instance_digest=digest(self.origin + '|office-client'),
                token=self.app.extensions['office_cipher'].encrypt(self.access.encode()),
                expires=int(time.time()) + 1200)
            db.session.add(grant); db.session.commit()
        with self.client.session_transaction(base_url=self.origin) as state:
            state['grant_id'] = 'grant'
            state['csrf'] = 'csrf'

    def tearDown(self):
        with self.app.app_context():
            db.session.remove(); db.engine.dispose()
        self.temp.cleanup()

    def get(self, path, **kwargs):
        return self.client.get(path, base_url=self.origin, **kwargs)

    def editor(self, *, embedded=True):
        path = '/platform/office/editor?repository_id=7&branch=main&path=%E8%AF%BE%E4%BB%B6/%E7%AD%94%E8%BE%A9.pptx'
        return self.get(path + ('&embed=1' if embedded else ''))

    def post(self, path, payload):
        return self.client.post(path, base_url=self.origin, json=payload,
            headers={'Origin': self.origin, 'X-CSRF-Token': 'csrf'})

    def send_callback(self, session_id, payload):
        token = sign_jwt({'payload': payload, 'operation': 'callback'}, self.jwt_secret.encode())
        return self.client.post(PREFIX + '/callback/' + session_id, base_url=self.origin,
                                json={'token': token})

    def start_draft(self):
        self.assertEqual(self.editor().status_code, 200)
        with self.app.app_context():
            edit = db.session.scalar(select(Edit))
            return edit.id, edit.document_key

    def test_editor_creates_short_session_and_signed_config(self):
        response = self.editor()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn(self.document_origin + '/web-apps/apps/api/documents/api.js', response.text)
        self.assertIn(self.storage_origin + '/platform/api/v1/office/file/', response.text)
        self.assertIn(self.storage_origin + '/platform/api/v1/office/callback/', response.text)
        self.assertIn('编辑器暂时没有加载成功', response.text)
        self.assertIn('source.onerror', response.text)
        self.assertIn('new DocsAPI.DocEditor', response.text)
        self.assertIn('正在连接在线编辑器', response.text)
        self.assertIn('id="editor"></div>', response.text)
        self.assertIn('onAppReady', response.text)
        self.assertIn('onDocumentReady', response.text)
        self.assertIn('onError: showFailure', response.text)
        self.assertIn("type: 'luojia-office-status'", response.text)
        self.assertIn('notifyParent("ready", draftAccess)', response.text)
        self.assertIn('id="retry"', response.text)
        self.assertNotIn('lj-office-layout', response.text)
        self.assertNotIn('返回仓库文件', response.text)
        self.assertIn('"height":"100%"', response.text)
        self.assertIn('"width":"100%"', response.text)
        self.assertNotIn(self.access, response.text)
        self.assertIn("script-src 'nonce-", response.headers['Content-Security-Policy'])
        self.assertIn("frame-src 'self' " + self.document_origin, response.headers['Content-Security-Policy'])
        self.assertNotIn('/assets/js/luojia-assistant.js', response.text)
        with self.app.app_context():
            edit = db.session.scalar(select(Edit))
            self.assertEqual(edit.repository_id, 7)
            self.assertEqual(edit.opened_blob_sha, 'a' * 40)
            self.assertTrue(edit.editable)

    def test_editor_notifies_parent_of_readonly_mode(self):
        self.gitea.repo['permissions']['push'] = False
        response = self.editor()
        self.assertEqual(response.status_code, 200)
        self.assertIn('notifyParent("readonly", draftAccess)', response.text)

    def test_embedded_editor_matches_word_excel_powerpoint_and_pdf_modes(self):
        cases = (
            ('报告.docx', '"documentType":"word"'),
            ('数据.xlsx', '"documentType":"cell"'),
            ('答辩.pptx', '"documentType":"slide"'),
            ('论文.pdf', '"documentType":"pdf"'),
        )
        for filename, document_type in cases:
            with self.subTest(filename=filename):
                self.gitea.meta = {**self.gitea.meta, 'path': '课件/' + filename}
                response = self.get('/platform/office/editor?repository_id=7&branch=main&path='
                                    + quote('课件/' + filename, safe='') + '&embed=1')
                self.assertEqual(response.status_code, 200, response.text)
                self.assertIn(filename, response.text)
                self.assertIn(document_type, response.text)

    def test_editor_resolves_repository_name_on_the_server(self):
        response = self.get('/platform/office/editor?owner=alice&repo=course&branch=main&path='
                            '%E8%AF%BE%E4%BB%B6/%E7%AD%94%E8%BE%A9.pptx')
        self.assertEqual(response.status_code, 200, response.text)
        with self.app.app_context():
            edit = db.session.scalar(select(Edit))
            self.assertEqual(edit.repository_id, 7)

    def test_editor_rejects_mismatched_repository_name_response(self):
        self.gitea.repo = {**self.gitea.repo, 'name': 'other'}
        response = self.get('/platform/office/editor?owner=alice&repo=course&branch=main&path='
                            '%E8%AF%BE%E4%BB%B6/%E7%AD%94%E8%BE%A9.pptx')
        self.assertEqual(response.status_code, 404)

    def test_document_server_download_requires_signed_exact_url(self):
        response = self.editor()
        match = re.search(r'"url":"([^"]+/platform/api/v1/office/file/[^"]+)"', response.text)
        self.assertIsNotNone(match, response.text)
        url = match.group(1).replace('\\u0026', '&')
        token = sign_jwt({'payload': {'url': url}, 'operation': 'download'},
                         self.jwt_secret.encode())
        path = urlsplit(url).path + '?' + urlsplit(url).query
        downloaded = self.get(path, headers={'Authorization': 'Bearer ' + token})
        self.assertEqual(downloaded.status_code, 200, downloaded.text)
        self.assertEqual(downloaded.data, b'original-office-file')
        self.assertEqual(self.gitea.downloads, [('c' * 40, '课件/答辩.pptx')])
        self.assertEqual(self.get(path).status_code, 400)

    def test_document_download_rejects_version_changed_after_editor_open(self):
        response = self.editor()
        url = re.search(r'"url":"([^"]+/platform/api/v1/office/file/[^"]+)"',
                        response.text).group(1).replace('\\u0026', '&')
        token = sign_jwt({'payload': {'url': url}, 'operation': 'download'},
                         self.jwt_secret.encode())
        self.gitea.meta = {**self.gitea.meta, 'sha': 'b' * 40,
                            'last_commit_sha': 'd' * 40}
        path = urlsplit(url).path + '?' + urlsplit(url).query
        rejected = self.get(path, headers={'Authorization': 'Bearer ' + token})
        self.assertEqual(rejected.status_code, 404)
        self.assertEqual(self.gitea.downloads, [])

    def test_callback_saves_once_with_blob_precondition(self):
        self.editor(embedded=False)
        with self.app.app_context():
            edit = db.session.scalar(select(Edit)); session_id, key = edit.id, edit.document_key
        body = {'key': key, 'status': 2,
                'url': self.document_origin + '/cache/edited.pptx'}
        body['token'] = sign_jwt({**body, 'operation': 'callback'}, self.jwt_secret.encode())
        path = PREFIX + '/callback/' + session_id
        saved = self.client.post(path, base_url=self.origin, json=body)
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.json, {'error': 0})
        self.assertEqual(self.gitea.updated[0][0], b'edited-office-file')
        self.assertEqual(self.gitea.updated[0][1], 'a' * 40)
        replay = self.client.post(path, base_url=self.origin, json=body)
        self.assertEqual(replay.json, {'error': 0})
        self.assertEqual(len(self.gitea.updated), 1)
        with self.app.app_context():
            edit = db.session.get(Edit, session_id)
            self.assertEqual(edit.current_blob_sha, 'b' * 40)
            self.assertTrue(edit.closed)

    def test_force_save_accepts_document_server_metadata_and_keeps_session_open(self):
        self.editor(embedded=False)
        with self.app.app_context():
            edit = db.session.scalar(select(Edit)); session_id, key = edit.id, edit.document_key
        payload = {'key': key, 'status': 6,
                   'url': self.document_origin + '/cache/edited.pptx',
                   'encrypted': False, 'filetype': 'pptx', 'forcesavetype': 1,
                   'lastsave': '2026-11-27T03:11:29.000Z',
                   'notmodified': False, 'users': ['9']}
        claims = {'payload': payload, 'operation': 'callback'}
        response = self.client.post(PREFIX + '/callback/' + session_id,
            base_url=self.origin, json={**payload, 'token': sign_jwt(
                claims, self.jwt_secret.encode())})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'error': 0})
        self.assertEqual(self.gitea.updated[0][0], b'edited-office-file')
        with self.app.app_context():
            edit = db.session.get(Edit, session_id)
            self.assertEqual(edit.current_blob_sha, 'b' * 40)
            self.assertFalse(edit.closed)

    def test_conflict_returns_only_onlyoffice_error_contract(self):
        self.editor(embedded=False)
        with self.app.app_context():
            edit = db.session.scalar(select(Edit)); session_id, key = edit.id, edit.document_key
        self.gitea.meta = {**self.gitea.meta, 'sha': 'c' * 40}
        payload = {'key': key, 'status': 2,
                   'url': self.document_origin + '/cache/edited.pptx'}
        payload['token'] = sign_jwt({**payload, 'operation': 'callback'}, self.jwt_secret.encode())
        response = self.client.post(PREFIX + '/callback/' + session_id,
                                    base_url=self.origin, json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'error': 1})
        self.assertEqual(self.gitea.updated, [])

    def test_embedded_save_draft_then_commit_once(self):
        session_id, key = self.start_draft()
        draft_path = PREFIX + '/draft/' + session_id
        commit_path = PREFIX + '/commit/' + session_id
        self.assertEqual(self.client.post(draft_path, base_url=self.origin).status_code, 403)
        request_id = secrets.token_urlsafe(32)
        save = self.post(draft_path, {'id': request_id})
        self.assertEqual(save.status_code, 202, save.text)
        snapshot = save.json['id']
        self.assertEqual(self.document_server.requests, [(key, snapshot)])
        self.assertEqual(self.post(draft_path, {'id': request_id}).json, save.json)
        concurrent = self.post(draft_path, {'id': secrets.token_urlsafe(32)})
        self.assertEqual(concurrent.json['error']['code'], 'DRAFT_IN_PROGRESS')
        payload = {'id': snapshot, 'summary': '更新汇报', 'description': '校对第三页。'}
        self.assertEqual(self.post(commit_path, payload).status_code, 409)
        edit_callback = {'key': key, 'status': 6, 'forcesavetype': 0, 'filetype': 'pptx',
                         'url': self.document_origin + '/cache/edited.pptx'}
        ignored = self.send_callback(session_id, {**edit_callback, 'userdata': 'wrong-id'})
        self.assertEqual(ignored.json, {'error': 1})
        self.assertEqual(self.get(draft_path + '/' + snapshot).status_code, 202)
        accepted = self.send_callback(session_id, {**edit_callback, 'userdata': snapshot})
        self.assertEqual(accepted.json, {'error': 0})
        self.assertEqual(self.get(draft_path + '/' + snapshot).json,
                         {'status': 'saved', 'id': snapshot})
        self.assertEqual(self.gitea.updated, [])
        final = self.send_callback(session_id, {'key': key, 'status': 2, 'url': edit_callback['url']})
        self.assertEqual(final.json, {'error': 0})
        self.assertEqual(self.gitea.updated, [])

        self.gitea.meta['sha'] = 'c' * 40
        conflict = self.post(commit_path, payload)
        self.assertEqual(conflict.json['error']['code'], 'VERSION_CONFLICT')
        self.assertEqual(self.gitea.updated, [])
        self.gitea.meta['sha'] = 'a' * 40
        response = self.post(commit_path, payload)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json, {'blob_sha': 'b' * 40})
        self.assertEqual(self.post(commit_path, payload).json, response.json)
        self.assertEqual(self.gitea.updated, [(b'edited-office-file', 'a' * 40, '更新汇报\n\n校对第三页。')])

    def test_unmodified_session_has_no_commit_draft(self):
        session_id, _ = self.start_draft()
        self.document_server.has_changes = False
        save = self.post(PREFIX + '/draft/' + session_id, {'id': secrets.token_urlsafe(32)})
        self.assertEqual(save.status_code, 409)
        self.assertEqual(save.json['error']['code'], 'DRAFT_NOT_READY')
        self.assertEqual(self.gitea.updated, [])

    def test_late_matching_draft_callback_is_retained(self):
        session_id, key = self.start_draft()
        path = PREFIX + '/draft/' + session_id
        request_id = secrets.token_urlsafe(32)
        self.assertEqual(self.post(path, {'id': request_id}).status_code, 202)
        with self.app.app_context():
            db.session.get(Draft, session_id).pending_until = 0
            db.session.commit()
        callback = {'key': key, 'status': 6, 'forcesavetype': 0, 'filetype': 'pptx',
                    'userdata': request_id, 'url': self.document_origin + '/cache/edited.pptx'}
        self.assertEqual(self.send_callback(session_id, callback).json, {'error': 0})
        self.assertEqual(self.post(path, {'id': request_id}).json,
                         {'status': 'saved', 'id': request_id})
        self.assertEqual(self.gitea.updated, [])

    def test_disconnected_manual_session_can_save_after_reconnect(self):
        session_id, key = self.start_draft()
        self.assertEqual(self.send_callback(session_id, {'key': key, 'status': 4}).json,
                         {'error': 0})
        self.assertEqual(self.send_callback(session_id, {'key': key, 'status': 1}).json,
                         {'error': 0})
        response = self.post(PREFIX + '/draft/' + session_id,
                             {'id': secrets.token_urlsafe(32)})
        self.assertEqual(response.status_code, 202)

    def test_readonly_editor_cannot_request_draft(self):
        self.gitea.repo['permissions']['push'] = False
        session_id, _ = self.start_draft()
        self.assertEqual(self.post(PREFIX + '/draft/' + session_id, {}).status_code, 404)
        self.assertEqual(self.document_server.requests, [])

    def test_anonymous_editor_preserves_only_internal_target(self):
        other = self.app.test_client()
        response = other.get('/platform/office/editor?repository_id=7&branch=main&path=notes.docx&embed=1',
                             base_url=self.origin)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, self.origin + PREFIX + '/auth/login')
        with other.session_transaction(base_url=self.origin) as state:
            self.assertEqual(state['pending'],
                {'repository_id': 7, 'branch': 'main', 'path': 'notes.docx'})
            self.assertTrue(state['pending_embed'])
        rejected = other.get('/platform/office/editor?repository_id=7&branch=main&path=notes.docx&next=https://attacker.invalid',
                             base_url=self.origin)
        self.assertEqual(rejected.status_code, 400)
        invalid_embed = other.get('/platform/office/editor?repository_id=7&branch=main&path=notes.docx&embed=0',
                                   base_url=self.origin)
        self.assertEqual(invalid_embed.status_code, 400)

    def test_login_requests_exact_write_scope_pkce_and_fixed_callback(self):
        other = self.app.test_client()
        other.get('/platform/office/editor?repository_id=7&branch=main&path=notes.docx',
                  base_url=self.origin)
        response = other.get(PREFIX + '/auth/login', base_url=self.origin)
        self.assertEqual(response.status_code, 302)
        query = parse_qs(urlsplit(response.location).query)
        self.assertEqual(query['scope'], ['read:user write:repository'])
        self.assertEqual(query['code_challenge_method'], ['S256'])
        self.assertEqual(query['redirect_uri'],
                         [self.origin + PREFIX + '/auth/callback'])
        self.assertNotIn('notes.docx', response.location)

    def test_oauth_callback_rejects_duplicate_or_oversized_parameters(self):
        other = self.app.test_client()
        login = other.get(PREFIX + '/auth/login', base_url=self.origin)
        state = parse_qs(urlsplit(login.location).query)['state'][0]
        duplicate = other.get(
            PREFIX + '/auth/callback?state=' + state + '&state=' + state + '&code=x',
            base_url=self.origin)
        self.assertEqual(duplicate.status_code, 400)
        oversized = other.get(
            PREFIX + '/auth/callback?state=' + ('x' * 4097) + '&code=x',
            base_url=self.origin)
        self.assertEqual(oversized.status_code, 400)

    def test_malformed_callback_uses_onlyoffice_error_contract(self):
        self.editor()
        with self.app.app_context():
            session_id = db.session.scalar(select(Edit)).id
        response = self.client.post(PREFIX + '/callback/' + session_id,
            base_url=self.origin, data=b'{not-json',
            content_type='application/json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'error': 1})

    def test_token_only_closed_callback_closes_standalone_session(self):
        self.editor(embedded=False)
        with self.app.app_context():
            edit = db.session.scalar(select(Edit))
            session_id, key = edit.id, edit.document_key
        claims = {'payload': {'key': key, 'status': 4}, 'operation': 'callback'}
        response = self.client.post(PREFIX + '/callback/' + session_id,
            base_url=self.origin, json={'token': sign_jwt(claims, self.jwt_secret.encode())})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {'error': 0})
        with self.app.app_context():
            self.assertTrue(db.session.get(Edit, session_id).closed)

    def test_forged_identity_headers_and_wrong_host_are_rejected(self):
        self.assertEqual(self.get(PREFIX + '/session',
            headers={'X-User-ID': '9'}).status_code, 400)
        self.assertEqual(self.client.get(PREFIX + '/health',
            base_url='https://attacker.example').status_code, 400)

    def test_proxy_headers_are_trusted_only_in_explicit_isolated_mode(self):
        forwarded = {'X-Forwarded-Proto': 'https',
                     'X-Forwarded-Host': 'code.example.edu'}
        direct = self.client.get(PREFIX + '/health', base_url='http://office:8094',
                                 headers=forwarded)
        self.assertEqual(direct.status_code, 400)
        proxy_app = create_app({**self.config, 'OFFICE_TRUSTED_PROXY': True,
            'OFFICE_SESSION_DIR': self.temp.name + '/proxy-sessions'})
        proxied = proxy_app.test_client().get(
            PREFIX + '/health', base_url='http://office:8094', headers=forwarded)
        self.assertEqual(proxied.status_code, 200)
        self.assertEqual(proxied.json, {'status': 'alive'})

    def test_logout_requires_same_origin_csrf_and_removes_grant(self):
        path = PREFIX + '/auth/logout'
        self.assertEqual(self.client.post(path, base_url=self.origin).status_code, 403)
        response = self.client.post(path, base_url=self.origin,
            headers={'Origin': self.origin, 'X-CSRF-Token': 'csrf'})
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.get(PREFIX + '/session').status_code, 401)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Grant, 'grant'))

    def test_lfs_upload_page_commits_document_file_and_redirects(self):
        query = ('/platform/lfs/upload?owner=alice&repo=course&branch=main'
                 '&directory=%E8%AF%BE%E4%BB%B6')
        page = self.get(query)
        self.assertEqual(page.status_code, 200, page.text)
        self.assertIn('最大 100 MB', page.text)
        self.assertIn('accept=".docx,.xlsx,.pptx,.pdf"', page.text)
        self.assertIn('data-luojia-assistant data-assistant-repository-id="7"', page.text)
        self.assertIn("frame-src 'self'", page.headers['Content-Security-Policy'])
        self.assertEqual(page.headers['Referrer-Policy'], 'same-origin')
        missing_origin = self.client.post(query, base_url=self.origin,
            data={'_csrf': 'csrf', 'message': 'docs: 不应提交',
                  'file': (io.BytesIO(b'valid-office-fixture'), '拒绝.docx')},
            content_type='multipart/form-data')
        self.assertEqual(missing_origin.status_code, 403)
        response = self.client.post(query, base_url=self.origin,
            data={'_csrf': 'csrf', 'message': 'docs: 上传论文',
                  'file': (io.BytesIO(b'valid-pdf-fixture'), '论文.pdf')},
            headers={'Origin': self.origin}, content_type='multipart/form-data')
        self.assertEqual(response.status_code, 303, response.text)
        self.assertEqual(self.gitea.created[0],
            ('main', '课件/论文.pdf', b'valid-pdf-fixture', 'docs: 上传论文'))
        self.assertTrue(response.location.endswith(
            '/alice/course/src/branch/main/%E8%AF%BE%E4%BB%B6/%E8%AE%BA%E6%96%87.pdf'))

    def test_lfs_upload_page_rejects_read_only_user_before_receiving_file(self):
        self.gitea.repo = {**self.gitea.repo,
            'permissions': {**self.gitea.repo['permissions'], 'push': False}}
        query = '/platform/lfs/upload?owner=alice&repo=course&branch=main&directory='
        page = self.get(query)
        self.assertEqual(page.status_code, 404)
        self.assertEqual(self.gitea.created, [])

    def test_lfs_upload_rejects_unsupported_and_oversized_files(self):
        query = '/platform/lfs/upload?owner=alice&repo=course&branch=main&directory='
        duplicate = self.get(query + '&owner=mallory')
        self.assertEqual(duplicate.status_code, 400)
        unsupported = self.client.post(query, base_url=self.origin,
            data={'_csrf': 'csrf', 'message': 'docs: upload',
                  'file': (io.BytesIO(b'text'), 'notes.txt')},
            headers={'Origin': self.origin}, content_type='multipart/form-data')
        self.assertEqual(unsupported.status_code, 400)
        oversized = self.client.post(query, base_url=self.origin,
            data={'_csrf': 'csrf', 'message': 'docs: upload',
                  'file': (io.BytesIO(b'x' * 1025), 'notes.docx')},
            headers={'Origin': self.origin}, content_type='multipart/form-data')
        self.assertEqual(oversized.status_code, 413)


if __name__ == '__main__':
    unittest.main()
