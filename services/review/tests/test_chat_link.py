"""Exercise the private Chat route with real review auth and a Gitea protocol stub."""
import json
from tempfile import TemporaryDirectory
from secrets import token_hex
from time import time
from unittest import TestCase

from cryptography.fernet import Fernet

from c03.app import db
from luojia_gitea.client import Response
from review.app import create_app
from review.chat_link import PREFIX

ORIGIN = 'https://platform.example'
LINK_KEY = 'a' * 64


def transport(method, url, headers, body, timeout, limit):
    token = headers.get('Authorization')
    data = {
        'Bearer ordinary': {'id': 21, 'login': 'student', 'is_admin': False},
        'Bearer moderator': {'id': 22, 'login': 'reviewer', 'is_admin': True},
    }.get(token)
    if method == 'GET' and url == ORIGIN + '/api/v1/user' and data:
        return Response(200, {'Content-Type': 'application/json'}, json.dumps(data).encode())
    return Response(401, {'Content-Type': 'application/json'}, b'{}')


class ChatLinkTests(TestCase):
    def setUp(self):
        path = self.enterContext(TemporaryDirectory())
        self.app = create_app({
            'TESTING': True,
            'REVIEW_SECRET_KEY': token_hex(32),
            'REVIEW_DATABASE_URL': 'sqlite://',
            'REVIEW_TOKEN_KEY': Fernet.generate_key(),
            'REVIEW_PUBLIC_ORIGIN': ORIGIN,
            'REVIEW_GITEA_ORIGIN': ORIGIN,
            'REVIEW_CLIENT_ID': 'review-fixture-id',
            'REVIEW_CLIENT_SECRET': 'review-fixture-secret',
            'REVIEW_CA_FILE': '',
            'REVIEW_SESSION_DIR': path,
            'REVIEW_LINK_KEY': LINK_KEY,
            'REVIEW_GITEA_TRANSPORT': transport,
        })
        with self.app.app_context():
            db.create_all()
        self.http = self.app.test_client()

    def headers(self, credential='ordinary', expires=None):
        return {'X-Review-Link': LINK_KEY, 'Authorization': 'Bearer ' + credential,
                'X-Review-Grant-Expires': str(expires if expires is not None else int(time()) + 90)}

    def test_requires_mutual_secret_with_current_gitea_role(self):
        url = ORIGIN + PREFIX + '/pending'
        self.assertEqual(self.http.get(url).status_code, 404)
        self.assertEqual(self.http.get(url, headers=self.headers(expires=int(time()) - 1)).status_code, 401)
        self.assertEqual(self.http.get(url, headers=self.headers('unknown')).status_code, 401)
        denied = self.http.get(url, headers=self.headers())
        self.assertEqual(denied.get_json()['error']['code'], 'REVIEWER_REQUIRED')
        allowed = self.http.get(url, headers=self.headers('moderator'))
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.get_json()['reviewer'], 'reviewer')
        self.assertNotIn('Set-Cookie', allowed.headers)

    def test_delegation_does_not_unlock_public_routes_or_admin_settings(self):
        headers = self.headers('moderator')
        public = self.http.get(ORIGIN + '/platform/api/v1/review/pending', headers=headers)
        self.assertEqual(public.status_code, 401)
        internal = self.http.get(ORIGIN + PREFIX + '/ai-review/settings', headers=headers)
        self.assertEqual(internal.status_code, 404)
