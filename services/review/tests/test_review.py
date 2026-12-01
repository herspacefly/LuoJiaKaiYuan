"""Unit tests for the publish-review service (SQLite, no live Gitea)."""
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptography.fernet import Fernet
from flask import g

from c03.app import BoundaryError, db
from luojia_gitea.client import GiteaError
from review.app import API, create_app
from review.models import PublishEvent, PublishRequest


PRIVATE = {'id': 7, 'owner': {'login': 'student'}, 'name': 'course-lab',
           'private': True, 'permissions': {'pull': True, 'push': True, 'admin': True}}
PUBLIC = {'id': 8, 'owner': {'login': 'student'}, 'name': 'open-lab',
          'private': False, 'permissions': {'pull': True, 'push': True, 'admin': True}}
READ_ONLY = {'id': 9, 'owner': {'login': 'other'}, 'name': 'readonly',
             'private': True, 'permissions': {'pull': True, 'push': False, 'admin': False}}
ORIGIN = 'https://platform.example'
STUDENT = 41
REVIEWER = 42


class FakeClient:
    def __init__(self, repos):
        self.repos = {(repo['owner']['login'], repo['name']): dict(repo) for repo in repos}
        self.calls = []

    def repository(self, owner, name):
        repo = self.repos.get((owner, name))
        if repo is None:
            raise GiteaError('not_found', 404)
        return repo

    def get(self, path, **params):
        return list(self.repos.values())

    def set_repository_private(self, owner, repo, private):
        path = f'/repos/{owner}/{repo}'
        self.calls.append(('PATCH', path, {'private': private}))
        self.repos[(owner, repo)]['private'] = private
        return {}


class ReviewTests(TestCase):
    def setUp(self):
        sessions = self.enterContext(TemporaryDirectory())
        self.gitea = FakeClient([PRIVATE, PUBLIC, READ_ONLY])
        self.identity_mode = (STUDENT, False)
        self.enterContext(patch('c03.app.identity', side_effect=self._identity))
        self.enterContext(patch('review.app.identity', side_effect=self._identity))
        self.app = create_app({
            'TESTING': True,
            'REVIEW_PUBLIC_ORIGIN': ORIGIN,
            'REVIEW_GITEA_ORIGIN': ORIGIN,
            'REVIEW_SECRET_KEY': 'review-session-signing-credential',
            'REVIEW_DATABASE_URL': 'sqlite://',
            'REVIEW_TOKEN_KEY': Fernet.generate_key(),
            'REVIEW_CLIENT_ID': 'review-client',
            'REVIEW_CLIENT_SECRET': 'review-secret',
            'REVIEW_CA_FILE': '',
            'REVIEW_SESSION_DIR': sessions,
        })
        self.app.config.update(SERVER_NAME='platform.example')
        with self.app.app_context():
            db.create_all()
        self.http = self.app.test_client()
        with self.http.session_transaction() as session:
            session['csrf'] = 'csrf-token'
            session['grant_id'] = 'grant'

    def _identity(self):
        user_id, admin = self.identity_mode
        g.c03_user = {'id': user_id, 'login': 'reviewer' if admin else 'student',
                      'is_admin': admin}
        return user_id, self.gitea

    def as_user(self, user_id=STUDENT, admin=False):
        self.identity_mode = (user_id, admin)

    def post(self, path, payload, user_id=STUDENT, admin=False):
        self.as_user(user_id, admin)
        return self.http.post(ORIGIN + path, json=payload,
                              headers={'Origin': ORIGIN, 'X-CSRF-Token': 'csrf-token'})

    def get(self, path, user_id=STUDENT, admin=False):
        self.as_user(user_id, admin)
        return self.http.get(ORIGIN + path)

    def submit(self, owner='student', name='course-lab', summary='首版发布'):
        return self.post(API + '/requests', {'owner': owner, 'name': name, 'summary': summary})

    def version(self, request_id):
        with self.app.app_context():
            return db.session.get(PublishRequest, request_id).updated_at

    def test_page_refreshes_identity_once_then_renders(self):
        first = self.http.get(ORIGIN + '/review/')
        self.assertEqual(first.status_code, 302)
        self.assertTrue(first.headers['Location'].endswith('/review/login'))
        self.assertIn('review_sync=1', first.headers.get('Set-Cookie', ''))
        second = self.http.get(ORIGIN + '/review/')
        self.assertEqual(second.status_code, 200)
        self.assertIn('发布审核', second.get_data(as_text=True))
        third = self.http.get(ORIGIN + '/review/')
        self.assertEqual(third.status_code, 302, 'each fresh entry re-verifies identity')

    def test_switch_account_leaves_site_session(self):
        response = self.http.get(ORIGIN + '/review/switch')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/user/logout?redirect_to=/review/', response.headers['Location'])

    def test_session_reports_role_and_csrf(self):
        payload = self.get(API + '/session', user_id=REVIEWER, admin=True).get_json()
        self.assertEqual(payload['user']['login'], 'reviewer')
        self.assertTrue(payload['user']['is_admin'])
        self.assertEqual(payload['csrf_token'], 'csrf-token')

    def test_submit_requires_write_permission(self):
        response = self.submit(owner='other', name='readonly')
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()['error']['code'], 'WRITE_PERMISSION_REQUIRED')

    def test_submit_refuses_public_repository(self):
        response = self.submit(name='open-lab')
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()['error']['code'], 'ALREADY_PUBLIC')

    def test_submit_records_pending_request_and_rejects_duplicate(self):
        response = self.submit()
        self.assertEqual(response.status_code, 201)
        request = response.get_json()['request']
        self.assertEqual(request['status'], 'pending')
        self.assertEqual([event['stage'] for event in request['events']], ['submitted'])
        duplicate = self.submit()
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(duplicate.get_json()['error']['code'], 'ALREADY_PENDING')

    def test_decision_requires_reviewer(self):
        request_id = self.submit().get_json()['request']['id']
        response = self.post(f'{API}/requests/{request_id}/decision',
                             {'decision': 'approved', 'version': self.version(request_id)})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()['error']['code'], 'REVIEWER_REQUIRED')

    def test_rejection_requires_reason(self):
        request_id = self.submit().get_json()['request']['id']
        response = self.post(f'{API}/requests/{request_id}/decision',
                             {'decision': 'rejected', 'version': self.version(request_id)},
                             user_id=REVIEWER, admin=True)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()['error']['code'], 'REASON_REQUIRED')

    def test_rejection_then_resubmit_keeps_history(self):
        request_id = self.submit().get_json()['request']['id']
        rejected = self.post(f'{API}/requests/{request_id}/decision',
                             {'decision': 'rejected', 'note': '请补充单元测试',
                              'version': self.version(request_id)},
                             user_id=REVIEWER, admin=True)
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(rejected.get_json()['request']['status'], 'rejected')
        again = self.submit(summary='已补充单元测试')
        self.assertEqual(again.status_code, 201)
        payload = again.get_json()['request']
        self.assertEqual(payload['id'], request_id)
        self.assertEqual(payload['attempts'], 2)
        self.assertEqual([event['stage'] for event in payload['events']],
                         ['submitted', 'rejected', 'resubmitted'])
        self.assertEqual(payload['events'][1]['note'], '请补充单元测试')

    def test_approval_publishes_repository_and_stales_versions(self):
        request_id = self.submit().get_json()['request']['id']
        version = self.version(request_id)
        approved = self.post(f'{API}/requests/{request_id}/decision',
                             {'decision': 'approved', 'note': '通过', 'version': version},
                             user_id=REVIEWER, admin=True)
        self.assertEqual(approved.status_code, 200)
        request = approved.get_json()['request']
        self.assertTrue(request['published'])
        self.assertEqual([event['stage'] for event in request['events']],
                         ['submitted', 'approved', 'published'])
        self.assertIn(('PATCH', '/repos/student/course-lab', {'private': False}),
                      self.gitea.calls)
        stale = self.post(f'{API}/requests/{request_id}/decision',
                          {'decision': 'approved', 'version': version},
                          user_id=REVIEWER, admin=True)
        self.assertEqual(stale.status_code, 409)

    def test_self_review_is_refused(self):
        request_id = self.submit().get_json()['request']['id']
        response = self.post(f'{API}/requests/{request_id}/decision',
                             {'decision': 'approved', 'version': self.version(request_id)},
                             user_id=STUDENT, admin=True)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()['error']['code'], 'SELF_REVIEW_FORBIDDEN')

    def test_history_is_kept_per_repository(self):
        request_id = self.submit().get_json()['request']['id']
        self.post(f'{API}/requests/{request_id}/decision',
                  {'decision': 'rejected', 'note': '说明不足',
                   'version': self.version(request_id)},
                  user_id=REVIEWER, admin=True)
        history = self.get(f'{API}/repositories/student/course-lab/history')
        self.assertEqual(history.status_code, 200)
        rows = history.get_json()['requests']
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['status'], 'rejected')
        self.assertEqual(rows[0]['decision_note'], '说明不足')
        with self.app.app_context():
            self.assertEqual(db.session.query(PublishEvent).count(), 2)

    def test_unauthenticated_api_returns_401(self):
        with patch('review.app.identity', side_effect=BoundaryError('UNAUTHENTICATED', 401)):
            response = self.http.get(ORIGIN + API + '/session')
        self.assertEqual(response.status_code, 401)
