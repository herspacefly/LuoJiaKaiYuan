"""Staged workflow API tests with a simulated Gitea and isolated SQLite."""
import json
from tempfile import TemporaryDirectory
from secrets import token_hex
from unittest import TestCase
from unittest.mock import Mock, patch

from cryptography.fernet import Fernet
from flask import g

from c03.app import db
from review.app import API, create_app
from review.models import PublishRequest
from review.workflow import PARTY, YOUTH, author, assignments, round_for
from .test_review import FakeClient, HEAD, ORIGIN, PRIVATE, PUBLIC

PRIVATE_SOURCE = {**PRIVATE, 'id': 10, 'name': 'candidate', 'owner': {'login': 'student'}}
BASE = 'b' * 40
REVIEWERS = {'branch_youth': 42, 'branch_party': 43, 'campus_final': 44}


class StagedReviewTests(TestCase):
    def setUp(self):
        sessions = self.enterContext(TemporaryDirectory())
        self.user = 41
        self.client = FakeClient([PRIVATE, PUBLIC, PRIVATE_SOURCE])
        self.client.resolve = Mock(side_effect=lambda repo, ref:
                                   ref if len(ref) == 40 else BASE if repo['id'] == 8 else HEAD)
        self.client.read_repository = Mock(return_value={'type': 'file', 'commit': HEAD,
                                                         'path': 'README.md', 'content': 'sample'})
        self.client.diff = Mock(return_value=b'+ revised sample')
        self.enterContext(patch('c03.app.identity', side_effect=self.identity))
        self.enterContext(patch('review.app.identity', side_effect=self.identity))
        self.app = create_app({
            'TESTING': True, 'REVIEW_PUBLIC_ORIGIN': ORIGIN, 'REVIEW_GITEA_ORIGIN': ORIGIN,
            'REVIEW_SECRET_KEY': token_hex(32), 'REVIEW_DATABASE_URL': 'sqlite://',
            'REVIEW_TOKEN_KEY': Fernet.generate_key(), 'REVIEW_CLIENT_ID': 'review-client',
            'REVIEW_CLIENT_SECRET': 'review-secret', 'REVIEW_CA_FILE': '',
            'REVIEW_SESSION_DIR': sessions,
            'REVIEW_STAGE_ASSIGNMENTS': json.dumps({'7': REVIEWERS, '8': REVIEWERS}),
        })
        self.app.config['SERVER_NAME'] = 'platform.example'
        with self.app.app_context():
            db.create_all()
        self.http = self.app.test_client()
        with self.http.session_transaction() as session:
            session['csrf'] = 'csrf-token'
        self.headers = {'Origin': ORIGIN, 'X-CSRF-Token': 'csrf-token'}

    def identity(self):
        g.c03_user = {'id': self.user, 'login': 'student' if self.user == 41 else f'user-{self.user}',
                      'is_admin': self.user == 99}
        return self.user, self.client

    def get(self, path, user):
        self.user = user
        return self.http.get(ORIGIN + API + path)

    def post(self, path, payload, user):
        self.user = user
        return self.http.post(ORIGIN + API + path, json=payload, headers=self.headers)

    def submit(self, *, user=41, update=False):
        data = {'owner': 'student', 'name': 'open-lab' if update else 'course-lab',
                'summary': 'sample release', 'expected_commit_sha': HEAD,
                'expected_base_sha': BASE if update else None}
        if update:
            data.update(source_owner='student', source_name='candidate')
        response = self.post('/requests', data, user)
        self.assertEqual(response.status_code, 201, response.get_json())
        return response.get_json()['request']

    def decide(self, row, user, decision='approved', note=''):
        return self.post(f"/requests/{row['id']}/decision",
                         {'decision': decision, 'note': note, 'version': row['updated_at']}, user)

    def advance(self, row, user, phase):
        response = self.decide(row, user)
        self.assertEqual(response.status_code, 200, response.get_json())
        updated = response.get_json()['request']
        self.assertEqual(updated['phase'], phase)
        return updated

    def nominate(self, user_id=45):
        original_get = self.client.get
        self.client.get = lambda path, **kw: ({'id': user_id, 'login': f'user-{user_id}'}
                                               if path.startswith('/users/') else original_get(path, **kw))
        target = '/repositories/student/open-lab/author'
        response = self.post(target, {'login': f'user-{user_id}'}, 41)
        self.assertEqual(response.status_code, 200)
        payload = {'version': response.get_json()['author']['version']}
        self.assertEqual(self.post(target + '/confirm', payload, 46).status_code, 404)
        self.assertEqual(self.post(target + '/confirm', payload, user_id).status_code, 200)
        with self.app.app_context():
            self.assertIsNotNone(author(8).confirmed_at)

    def test_first_release_holds_at_trusted_publication_boundary(self):
        item = self.submit()
        self.assertEqual(item['phase'], YOUTH)
        self.assertEqual(self.get('/pending', 43).get_json()['requests'], [])
        self.assertEqual(self.get('/pending', 42).get_json()['requests'][0]['id'], item['id'])
        self.assertEqual(self.get('/session', 42).get_json()['can_review'], True)
        self.assertEqual(self.decide(item, 99).status_code, 403)
        self.assertEqual(self.decide(item, 43).status_code, 403)
        self.assertEqual(self.get('/requests/' + item['id'] + '/candidate', 43).status_code, 404)
        self.assertEqual(self.get('/requests/' + item['id'] + '/candidate?path=README.md', 42).status_code, 200)
        second = self.advance(item, 42, PARTY)
        self.assertEqual(self.decide(item, 42).status_code, 409)
        third = self.advance(second, 43, 'campus_final')
        done = self.advance(third, 44, 'awaiting_publication')
        self.assertEqual(done['status'], 'awaiting_publication')
        self.assertEqual(done['commit_sha'], HEAD)
        self.assertFalse(done['published'])
        self.assertEqual(self.client.calls, [])
        self.assertTrue(self.client.repository('student', 'course-lab')['private'])
        self.assertEqual(self.decide(done, 44).status_code, 403)

    def test_update_rejection_and_independent_round_leave_public_head_unchanged(self):
        self.nominate()
        first = self.submit(update=True)
        second = self.advance(first, 42, PARTY)
        third = self.advance(second, 43, 'original_author')
        self.assertEqual(self.get('/session', 45).get_json()['can_review'], True)
        self.assertEqual(self.get('/requests/' + first['id'] + '/candidate?view=diff', 45).get_json()['diff'],
                         '+ revised sample')
        self.assertEqual(self.decide(third, 45, 'rejected').status_code, 400)
        self.assertEqual(self.decide(third, 45, 'rejected', 'Fix README').status_code, 200)
        new = self.submit(update=True)
        self.assertEqual(new['phase'], YOUTH)
        self.assertEqual(new['previous_request_id'], first['id'])
        history = '/repositories/student/open-lab/history'
        self.assertEqual(self.get(history, 45).get_json()['requests'][0]['id'], first['id'])
        self.assertEqual(self.get(history, 46).get_json()['requests'], [])
        old = self.get('/requests/' + first['id'], 41).get_json()
        self.assertEqual(old['status'], 'rejected')
        self.assertEqual(old['events'][-1]['note'], 'Fix README')
        self.assertEqual(self.client.resolve({'id': 8}, 'HEAD'), BASE)

    def test_author_submission_skips_duplicate_confirmation_and_can_withdraw(self):
        self.nominate(45)
        first = self.submit(user=45, update=True)
        second = self.advance(first, 42, PARTY)
        third = self.advance(second, 43, 'campus_final')
        self.assertEqual(third['events'][-1]['stage'], 'author_submission')
        path = '/requests/' + first['id'] + '/withdraw'
        data = {'version': third['updated_at']}
        self.assertEqual(self.post(path, data, 46).status_code, 404)
        self.assertEqual(self.post(path, data, 45).get_json()['request']['status'], 'withdrawn')

    def test_legacy_queue_cannot_complete_through_staged_api(self):
        with self.app.app_context():
            self.app.config['REVIEW_STAGE_ASSIGNMENTS'] = {}
        legacy = self.post('/requests', {'owner': 'student', 'name': 'course-lab'}, 41).get_json()['request']
        with self.app.app_context():
            self.app.config['REVIEW_STAGE_ASSIGNMENTS'] = {7: REVIEWERS}
        self.assertEqual(self.decide(legacy, 99).status_code, 409)
        self.assertEqual(self.get('/requests/' + legacy['id'], 41).get_json()['status'], 'needs_resubmit')
        fresh = self.submit()
        with self.app.app_context():
            self.assertEqual(db.session.get(PublishRequest, legacy['id']).status, 'needs_resubmit')
            self.assertEqual(round_for(fresh['id']).previous_request_id, legacy['id'])
            self.app.config['REVIEW_STAGE_ASSIGNMENTS'] = {}
        self.assertEqual(self.decide(fresh, 99).status_code, 409)

    def test_changed_source_tip_and_stale_target_are_distinct(self):
        self.nominate()
        first = self.submit(update=True)
        self.client.resolve.side_effect = lambda repo, ref: (
            ref if len(ref) == 40 else BASE if repo['id'] == 8 else 'c' * 40)
        second = self.advance(first, 42, PARTY)
        self.client.resolve.side_effect = lambda repo, ref: ref if len(ref) == 40 else 'c' * 40
        self.assertEqual(self.decide(second, 43).get_json()['error']['code'], 'REVIEW_TARGET_CHANGED')

    def test_configuration_requires_distinct_roles(self):
        with self.assertRaises(ValueError):
            assignments(json.dumps({'7': {**REVIEWERS, 'campus_final': 42}}))
