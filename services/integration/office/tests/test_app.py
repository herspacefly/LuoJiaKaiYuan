import json
from pathlib import Path
import re
import secrets
import tempfile
import time
import unittest
from urllib.parse import parse_qs, urlsplit

from cryptography.fernet import Fernet
from sqlalchemy import select

from luojia_gitea.client import Response
from office.app import Edit, Grant, PREFIX, create_app, db, digest
from office.core import sign_jwt


class FakeGitea:
    def __init__(self):
        self.repo = {'id': 7, 'name': 'course', 'owner': {'login': 'alice'},
                     'permissions': {'pull': True, 'push': True, 'admin': False}}
        self.meta = {'type': 'file', 'path': '课件/答辩.pptx', 'sha': 'a' * 40,
                     'size': 128, 'lfs_size': 1000}
        self.updated = []

    def repository(self, repository_id):
        return self.repo

    def file_metadata(self, repository, branch, path):
        return self.meta

    def download_file(self, repository, ref, path):
        return b'original-office-file'

    def update_file(self, repository, branch, path, content, *, expected_blob_sha, message):
        self.updated.append((content, expected_blob_sha, message))
        self.meta = {**self.meta, 'sha': 'b' * 40}
        return {'sha': 'b' * 40}


class FakeDocumentServer:
    def download_edited(self, url):
        return b'edited-office-file'


class OfficeAppTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.origin = 'https://code.example.edu'
        self.document_origin = 'https://office.example.edu'
        self.jwt_secret = 'j' * 32
        self.token_key = Fernet.generate_key()
        self.gitea = FakeGitea()

        def identity_transport(method, url, headers, body, timeout, max_bytes):
            return Response(200, {'Content-Type': 'application/json'},
                            '{"id":9,"login":"student","full_name":"珞珈同学"}'.encode())

        self.config = dict(TESTING=True, SECRET_KEY=secrets.token_hex(32),
            SQLALCHEMY_DATABASE_URI='sqlite:///' + self.temp.name + '/office.db',
            OFFICE_TOKEN_KEY=self.token_key, OFFICE_PUBLIC_ORIGIN=self.origin,
            OFFICE_GITEA_ORIGIN=self.origin,
            OFFICE_DOCUMENT_SERVER_ORIGIN=self.document_origin,
            OFFICE_DOCUMENT_JWT_SECRET=self.jwt_secret,
            OFFICE_CLIENT_ID='office-client', OFFICE_CLIENT_SECRET='office-secret',
            OFFICE_SESSION_DIR=self.temp.name + '/sessions', OFFICE_CA_FILE=None,
            OFFICE_DOCUMENT_CA_FILE=None, OFFICE_IDENTITY_TRANSPORT=identity_transport,
            OFFICE_GITEA_ADAPTER_FACTORY=lambda token: self.gitea,
            OFFICE_DOCUMENT_ADAPTER_FACTORY=lambda: FakeDocumentServer())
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

    def editor(self):
        return self.get('/platform/office/editor?repository_id=7&branch=main&path=%E8%AF%BE%E4%BB%B6/%E7%AD%94%E8%BE%A9.pptx')

    def test_editor_creates_short_session_and_signed_config(self):
        response = self.editor()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertIn(self.document_origin + '/web-apps/apps/api/documents/api.js', response.text)
        self.assertIn('new DocsAPI.DocEditor', response.text)
        self.assertNotIn(self.access, response.text)
        self.assertIn("script-src 'nonce-", response.headers['Content-Security-Policy'])
        with self.app.app_context():
            edit = db.session.scalar(select(Edit))
            self.assertEqual(edit.repository_id, 7)
            self.assertEqual(edit.opened_blob_sha, 'a' * 40)
            self.assertTrue(edit.editable)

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
        self.assertEqual(self.get(path).status_code, 400)

    def test_callback_saves_once_with_blob_precondition(self):
        self.editor()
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

    def test_conflict_returns_only_onlyoffice_error_contract(self):
        self.editor()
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

    def test_anonymous_editor_preserves_only_internal_target(self):
        other = self.app.test_client()
        response = other.get('/platform/office/editor?repository_id=7&branch=main&path=notes.docx',
                             base_url=self.origin)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, self.origin + PREFIX + '/auth/login')
        with other.session_transaction(base_url=self.origin) as state:
            self.assertEqual(state['pending'],
                {'repository_id': 7, 'branch': 'main', 'path': 'notes.docx'})
        rejected = other.get('/platform/office/editor?repository_id=7&branch=main&path=notes.docx&next=https://attacker.invalid',
                             base_url=self.origin)
        self.assertEqual(rejected.status_code, 400)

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

    def test_token_only_closed_callback_closes_session(self):
        self.editor()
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

    def test_logout_requires_same_origin_csrf_and_removes_grant(self):
        path = PREFIX + '/auth/logout'
        self.assertEqual(self.client.post(path, base_url=self.origin).status_code, 403)
        response = self.client.post(path, base_url=self.origin,
            headers={'Origin': self.origin, 'X-CSRF-Token': 'csrf'})
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.get(PREFIX + '/session').status_code, 401)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Grant, 'grant'))


if __name__ == '__main__':
    unittest.main()
