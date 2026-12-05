"""Unit tests for the publish-review service (SQLite, no live Gitea)."""
from base64 import b64encode
import json
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from cryptography.fernet import Fernet
from flask import g

from c03.app import BoundaryError, Grant, db, digest, now
from chat.gitea import RepositoryClient
from luojia_gitea.client import GiteaError, Response
from review import ai_review, store
from review.app import API, create_app
from review.models import LEAGUE, PARTY
from review.models import PublishEvent, PublishRequest, ReviewStage, StaticReview, StaticReviewSettings


PRIVATE = {'id': 7, 'owner': {'login': 'student'}, 'name': 'course-lab',
           'description': '编译原理课程实验', 'private': True, 'default_branch': 'main',
           'permissions': {'pull': True, 'push': True, 'admin': True}}
PUBLIC = {'id': 8, 'owner': {'login': 'student'}, 'name': 'open-lab',
          'description': '公开的实验示例', 'private': False, 'default_branch': 'main',
          'permissions': {'pull': True, 'push': True, 'admin': True}}
UNNAMED = {'id': 10, 'owner': {'login': 'student'}, 'name': 'no-description',
           'description': '', 'private': True, 'default_branch': 'main',
           'permissions': {'pull': True, 'push': True, 'admin': True}}
READ_ONLY = {'id': 9, 'owner': {'login': 'other'}, 'name': 'readonly',
             'private': True, 'permissions': {'pull': True, 'push': False, 'admin': False}}
ORIGIN = 'https://platform.example'
STUDENT = 41
REVIEWER = 42
LEAGUE_USER = 44
PARTY_USER = 45
MAINTAINER = 46
HEAD = 'a' * 40
MODEL_SETTINGS = {'endpoint': 'https://api.example.com/v1', 'model': 'site-review',
                  'api_key': 'harmless-review-key', 'enabled': True}


class FakeClient:
    def __init__(self, repos):
        self.repos = {(repo['owner']['login'], repo['name']): dict(repo) for repo in repos}
        self.calls = []
        self.protections = {}
        self.fail_protection = False
        self.users = [
            {'id': user_id, 'login': login, 'is_admin': user_id == REVIEWER, 'type': 'User'}
            for user_id, login in ((STUDENT, 'student'), (REVIEWER, 'reviewer'), (43, 'another'),
                                   (LEAGUE_USER, 'league'), (PARTY_USER, 'party'), (MAINTAINER, 'maintainer'))
        ]

    def repository(self, owner, name):
        repo = self.repos.get((owner, name))
        if repo is None:
            raise GiteaError('not_found', 404)
        return repo

    def get(self, path, **params):
        if path == '/admin/users':
            return [row for row in self.users if row['is_admin']]
        if path.startswith('/repositories/'):
            repo_id = int(path.split('/')[-1])
            for repo in self.repos.values():
                if repo['id'] == repo_id:
                    return repo
            raise GiteaError('not_found', 404)
        if path == '/user':
            return {'id': STUDENT, 'is_admin': False}
        if path.startswith('/users/'):
            login = path.rsplit('/', 1)[-1]
            for row in self.users:
                if row['login'].lower() == login.lower():
                    return row
            raise GiteaError('not_found', 404)
        if path.endswith('/collaborators'):
            return [{'login': 'maintainer', 'permissions': {'push': True, 'admin': False}}]
        if path.endswith('/permission'):
            return {'permission': 'write'}
        if path.endswith('/branch_protections'):
            return self.protections.get(path, [])
        if path.endswith('/branches'):
            return [{'name': 'main', 'commit': {'id': HEAD}},
                    {'name': 'feature', 'commit': {'id': 'c' * 40}}]
        if '/branches/' in path:
            branch = path.rsplit('/branches/', 1)[-1]
            return {'name': branch, 'commit': {'id': 'c' * 40}}
        return list(self.repos.values())

    def request(self, method, path, *, params=None, payload=None):
        if path == '/users/search':
            # Use a smaller configured page size, as Gitea may clamp the requested limit.
            offset = (params['page'] - 1) * 3
            self.calls.append((method, path, params))
            return {'ok': True, 'data': self.users[offset:offset + 3]}, {'x-total-count': str(len(self.users))}
        if method == 'POST' and path.endswith('/branch_protections'):
            self.calls.append(('POST', path, payload))
            if self.fail_protection:
                raise GiteaError('HTTP_ERROR', 500)
            rule = dict(payload)
            rule.setdefault('rule_name', payload.get('branch_name'))
            self.protections.setdefault(path, []).append(rule)
            return rule, {}
        if method == 'POST' and path.endswith('/pulls'):
            self.calls.append(('POST', path, payload))
            return {'number': 1, 'state': 'open'}, {}
        if method == 'POST' and path.endswith('/pulls/1/merge'):
            self.calls.append(('POST', path, payload))
            return {'merged': True}, {}
        return self.get(path), {}

    def api_json(self, method, path, *, query):
        self.calls.append((method, path, query))
        return {'ok': True, 'data': [row for row in self.users if row['id'] == query['uid']]}, {}

    def resolve(self, repo, ref):
        return HEAD

    def repo_by_id(self, repo_id, *, write=False):
        repo = self.get('/repositories/' + str(repo_id))
        return {'id': repo_id, 'owner': repo['owner']['login'], 'name': repo['name'],
                'private': repo['private']}

    def set_repository_private(self, owner, repo, private):
        path = f'/repos/{owner}/{repo}'
        self.calls.append(('PATCH', path, {'private': private}))
        self.repos[(owner, repo)]['private'] = private
        return {}


class ReviewTests(TestCase):
    def setUp(self):
        sessions = self.enterContext(TemporaryDirectory())
        self.gitea = FakeClient([PRIVATE, PUBLIC, READ_ONLY, UNNAMED])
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
            store.assign_role('league', LEAGUE_USER, LEAGUE, 'reviewer')
            store.assign_role('party', PARTY_USER, PARTY, 'reviewer')
        self.http = self.app.test_client()
        with self.http.session_transaction() as session:
            session['csrf'] = 'csrf-token'
            session['grant_id'] = 'grant'

    def configure_ai(self, payload=None):
        self.as_user(REVIEWER, True)
        return self.http.put(ORIGIN + API + '/ai-review/settings', json=payload or MODEL_SETTINGS,
                             headers={'Origin': ORIGIN, 'X-CSRF-Token': 'csrf-token'})

    def opted_in(self):
        self.assertEqual(self.configure_ai().status_code, 200)
        preview = self.get(API + '/repositories/student/course-lab/submission-preview').get_json()
        self.assertEqual(preview['commit_sha'], HEAD)
        payload = {'owner': 'student', 'name': 'course-lab', 'summary': '复查安全访问',
                   'expected_commit_sha': HEAD, 'ai_review_consent': preview['ai_review']['consent_id']}
        response = self.post(API + '/requests', payload)
        self.assertEqual(response.status_code, 201, response.get_json())
        return response.get_json()['request']['id'], payload

    def _identity(self):
        user_id, admin = self.identity_mode
        login = {STUDENT: 'student', REVIEWER: 'reviewer', LEAGUE_USER: 'league',
                 PARTY_USER: 'party', MAINTAINER: 'maintainer'}.get(user_id, 'other')
        g.c03_user = {'id': user_id, 'login': login, 'is_admin': admin}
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

    def approve_stage(self, request_id, note='通过'):
        for user_id, admin in ((LEAGUE_USER, False), (PARTY_USER, False), (REVIEWER, True)):
            response = self.post(f'{API}/requests/{request_id}/decision',
                                 {'decision': 'approved', 'note': note,
                                  'version': self.version(request_id)},
                                 user_id=user_id, admin=admin)
            self.assertEqual(response.status_code, 200, response.get_json())
            payload = response.get_json()['request']
            if payload['status'] == 'approved':
                return payload
        self.fail('审核流程未到达通过状态')

    def test_publish_requires_repository_description(self):
        response = self.submit(owner='student', name='no-description')
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.get_json()['error']['code'], 'DESCRIPTION_REQUIRED')

    def test_publish_protects_default_branch_before_visibility(self):
        request_id = self.submit().get_json()['request']['id']
        payload = self.approve_stage(request_id)
        self.assertTrue(payload['published'])
        calls = self.gitea.calls
        protect = [i for i, call in enumerate(calls)
                   if call[0] == 'POST' and call[1].endswith('/branch_protections')]
        patch = [i for i, call in enumerate(calls) if call[0] == 'PATCH']
        self.assertEqual(len(protect), 1, calls)
        self.assertLess(protect[0], patch[0])
        rule = calls[protect[0]][2]
        self.assertFalse(rule['enable_push'])
        self.assertTrue(rule['enable_merge_whitelist'])
        self.assertEqual(rule['merge_whitelist_usernames'], ['reviewer'])

    def test_failed_publication_is_recorded_and_retryable(self):
        request_id = self.submit().get_json()['request']['id']
        for user_id, admin in ((LEAGUE_USER, False), (PARTY_USER, False)):
            response = self.post(f'{API}/requests/{request_id}/decision',
                                 {'decision': 'approved', 'note': '通过',
                                  'version': self.version(request_id)},
                                 user_id=user_id, admin=admin)
            self.assertEqual(response.status_code, 200, response.get_json())
        self.gitea.fail_protection = True
        failed = self.post(f'{API}/requests/{request_id}/decision',
                           {'decision': 'approved', 'note': '通过',
                            'version': self.version(request_id)},
                           user_id=REVIEWER, admin=True)
        self.assertEqual(failed.status_code, 503, failed.get_json())
        self.assertEqual(failed.get_json()['error']['code'], 'BRANCH_PROTECTION_FAILED')
        with self.app.app_context():
            row = db.session.get(PublishRequest, request_id)
            effect = store.effect_for(request_id)
            self.assertEqual(row.status, 'approved')
            self.assertFalse(row.published)
            self.assertEqual(effect.status, 'failed')
        self.assertTrue(self.gitea.repos[('student', 'course-lab')]['private'])
        self.gitea.fail_protection = False
        retried = self.post(f'{API}/requests/{request_id}/effect', {},
                            user_id=REVIEWER, admin=True)
        self.assertEqual(retried.status_code, 200, retried.get_json())
        self.assertTrue(retried.get_json()['request']['published'])
        with self.app.app_context():
            self.assertEqual(store.effect_for(request_id).status, 'applied')

    def test_effect_retry_requires_site_admin(self):
        request_id = self.submit().get_json()['request']['id']
        self.approve_stage(request_id)
        response = self.post(f'{API}/requests/{request_id}/effect', {},
                             user_id=LEAGUE_USER, admin=False)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()['error']['code'], 'REVIEWER_REQUIRED')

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
        self.assertEqual(response.get_json()['error']['code'], 'STAGE_REVIEWER_REQUIRED')

    def test_rejection_requires_reason(self):
        request_id = self.submit().get_json()['request']['id']
        response = self.post(f'{API}/requests/{request_id}/decision',
                             {'decision': 'rejected', 'version': self.version(request_id)},
                             user_id=LEAGUE_USER)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()['error']['code'], 'REASON_REQUIRED')

    def test_rejection_then_resubmit_keeps_history(self):
        request_id = self.submit().get_json()['request']['id']
        rejected = self.post(f'{API}/requests/{request_id}/decision',
                             {'decision': 'rejected', 'note': '请补充单元测试',
                              'version': self.version(request_id)},
                             user_id=LEAGUE_USER)
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(rejected.get_json()['request']['status'], 'rejected')
        replacement = 'b' * 40
        with patch.object(self.gitea, 'resolve', return_value=replacement):
            again = self.submit(summary='已补充单元测试')
        self.assertEqual(again.status_code, 201)
        payload = again.get_json()['request']
        self.assertNotEqual(payload['id'], request_id)
        self.assertEqual(payload['previous_request_id'], request_id)
        self.assertEqual(payload['attempts'], 2)
        self.assertEqual(payload['stage'], 'league')
        self.assertEqual(payload['commit_sha'], replacement)
        self.assertEqual([event['stage'] for event in payload['events']], ['resubmitted'])
        self.assertIsNone(payload['decision_note'])
        self.assertGreater(payload['updated_at'], rejected.get_json()['request']['updated_at'])
        previous = self.get(f'{API}/requests/{request_id}').get_json()
        self.assertEqual(previous['status'], 'rejected')
        self.assertEqual(previous['commit_sha'], HEAD)
        self.assertEqual(previous['decision_note'], '请补充单元测试')
        self.assertEqual([event['stage'] for event in previous['events']], ['submitted', 'rejected'])

    def test_only_submitter_can_withdraw_current_round_and_resubmit(self):
        row = self.submit().get_json()['request']
        route = f"{API}/requests/{row['id']}"
        self.assertEqual(self.post(route + '/withdraw', {'version': row['updated_at']},
                                   user_id=REVIEWER, admin=True).status_code, 404)
        progressed = self.post(route + '/decision', {'decision': 'approved', 'note': '初审通过',
                                                     'version': row['updated_at']}, user_id=LEAGUE_USER)
        self.assertEqual(progressed.status_code, 200)
        self.assertEqual(self.post(route + '/withdraw', {'version': row['updated_at']}).status_code, 409)
        version = progressed.get_json()['request']['updated_at']
        response = self.post(route + '/withdraw', {'version': version})
        self.assertEqual(response.status_code, 200)
        withdrawn = response.get_json()['request']
        self.assertEqual(withdrawn['status'], 'withdrawn')
        self.assertFalse(withdrawn['can_withdraw'])
        self.assertEqual(withdrawn['commit_sha'], HEAD)
        self.assertEqual(withdrawn['events'][1]['note'], '初审通过')
        self.assertEqual(withdrawn['events'][-1]['stage'], 'withdrawn')
        self.assertEqual(self.post(route + '/decision', {'version': withdrawn['updated_at'],
                         'decision': 'approved'}, user_id=PARTY_USER).status_code, 409)
        retried = self.submit().get_json()['request']
        self.assertEqual(retried['stage'], 'league')
        self.assertEqual(retried['previous_request_id'], row['id'])

    def test_withdraw_cancels_queued_analysis(self):
        request_id, _ = self.opted_in()
        withdrawn = self.post(f'{API}/requests/{request_id}/withdraw', {'version': self.version(request_id)})
        self.assertEqual(withdrawn.status_code, 200)
        state = self.get(f'{API}/requests/{request_id}/ai-review', user_id=REVIEWER, admin=True).get_json()
        self.assertEqual(state['status'], 'skipped')
        self.assertEqual(state['error'], 'REVIEW_REQUEST_WITHDRAWN')
        retry = self.post(f'{API}/requests/{request_id}/ai-review', {}, user_id=REVIEWER, admin=True)
        self.assertEqual(retry.status_code, 409)

    def test_candidate_content_uses_frozen_commit_and_current_repository_read_access(self):
        request_id = self.submit().get_json()['request']['id']
        route = f'{API}/requests/{request_id}/candidate?path=src%2Fmain.txt&offset=5'
        content = {'type': 'file', 'content': 'scoring fixture'}
        with patch.object(self.gitea, 'read_repository', create=True, return_value=content) as read:
            self.assertEqual(self.get(route, user_id=43).status_code, 404)
            self.assertEqual(self.get(route, user_id=PARTY_USER).status_code, 404)
            read.assert_not_called()
            self.assertEqual(self.get(route, user_id=LEAGUE_USER).get_json(), content)
            read.assert_called_once()
            self.assertEqual(read.call_args.kwargs,
                             {'ref': HEAD, 'path': 'src/main.txt', 'offset': 5})
            read.reset_mock()
            self.gitea.repos[('student', 'course-lab')]['permissions'] = {'pull': False}
            self.assertEqual(self.get(route, user_id=LEAGUE_USER).status_code, 404)
            read.assert_not_called()

    def test_legacy_pending_round_can_be_replaced_but_cannot_bypass_review_chain(self):
        row = self.submit().get_json()['request']
        route = f"{API}/requests/{row['id']}"
        with self.app.app_context():
            db.session.delete(db.session.get(ReviewStage, row['id']))
            db.session.commit()
        self.assertTrue(self.get(route).get_json()['needs_resubmit'])
        decision = self.post(route + '/decision', {'version': row['updated_at'], 'decision': 'approved'},
                             user_id=REVIEWER, admin=True)
        self.assertEqual(decision.get_json()['error']['code'], 'REVIEW_ROUND_NEEDS_RESUBMIT')
        self.assertEqual(self.gitea.calls, [])
        self.assertEqual(self.post(route + '/withdraw', {'version': row['updated_at']}).status_code, 200)
        self.assertEqual(self.submit().get_json()['request']['stage'], 'league')

    def test_another_contributor_gets_their_own_request(self):
        previous_request = self.submit().get_json()['request']
        previous_id = previous_request['id']
        self.post(f'{API}/requests/{previous_id}/decision',
                  {'decision': 'rejected', 'note': '旧申请的意见', 'version': self.version(previous_id)},
                  user_id=LEAGUE_USER)
        another = self.post(API + '/requests', {'owner': 'student', 'name': 'course-lab'}, user_id=43)
        request = another.get_json()['request']
        self.assertNotEqual(request['id'], previous_id)
        self.assertIsNone(request['decision_note'])
        self.assertEqual(self.get(f"{API}/requests/{request['id']}", user_id=43).status_code, 200)
        self.assertEqual(self.get(f'{API}/requests/{previous_id}', user_id=43).status_code, 404)

    def test_approval_publishes_repository_and_stales_versions(self):
        request_id = self.submit().get_json()['request']['id']
        request = self.approve_stage(request_id)
        self.assertTrue(request['published'])
        self.assertEqual([event['stage'] for event in request['events']],
                         ['submitted', 'league_approved', 'party_approved',
                          'campus_approved', 'published'])
        self.assertIn(('PATCH', '/repos/student/course-lab', {'private': False}),
                      self.gitea.calls)
        stale = self.post(f'{API}/requests/{request_id}/decision',
                          {'decision': 'approved', 'version': request['updated_at']},
                          user_id=REVIEWER, admin=True)
        self.assertEqual(stale.status_code, 409)

    def test_self_review_is_refused(self):
        request_id = self.submit().get_json()['request']['id']
        with self.app.app_context():
            store.assign_role('student', STUDENT, LEAGUE, 'reviewer')
        response = self.post(f'{API}/requests/{request_id}/decision',
                             {'decision': 'approved', 'version': self.version(request_id)},
                             user_id=STUDENT)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()['error']['code'], 'SELF_REVIEW_FORBIDDEN')

    def test_stale_pending_approval_causes_no_external_writes(self):
        request_id = self.submit().get_json()['request']['id']
        response = self.post(f'{API}/requests/{request_id}/decision',
                             {'decision': 'approved', 'version': self.version(request_id) - 1},
                             user_id=LEAGUE_USER)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.gitea.calls, [])

    def test_history_is_kept_per_repository(self):
        request_id = self.submit().get_json()['request']['id']
        self.post(f'{API}/requests/{request_id}/decision',
                  {'decision': 'rejected', 'note': '说明不足',
                   'version': self.version(request_id)},
                  user_id=LEAGUE_USER)
        history = self.get(f'{API}/repositories/student/course-lab/history')
        self.assertEqual(history.status_code, 200)
        rows = history.get_json()['requests']
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['status'], 'rejected')
        self.assertEqual(rows[0]['decision_note'], '说明不足')
        with self.app.app_context():
            self.assertEqual(db.session.query(PublishEvent).count(), 2)

    def test_history_and_repo_listing_keep_other_submitters_notes_private(self):
        self.submit(summary='private fixture')
        history = self.get(f'{API}/repositories/student/course-lab/history', user_id=43)
        self.assertEqual(history.get_json()['requests'], [])
        repos = self.get(API + '/repositories', user_id=43).get_json()['repositories']
        private_row = next(row for row in repos if row['id'] == PRIVATE['id'])
        self.assertNotIn('request_id', private_row['review'])
        self.assertNotIn('decision_note', private_row['review'])
        read_only = next(row for row in repos if row['id'] == READ_ONLY['id'])
        self.assertFalse(read_only['can_submit'])

    def test_ai_config_is_admin_only_encrypted_and_cannot_forward_key_to_new_destination(self):
        self.assertEqual(self.get(API + '/ai-review/settings').status_code, 403)
        payload = self.configure_ai().get_json()['settings']
        self.assertTrue(payload['has_key'])
        self.assertNotIn('api_key', payload)
        with self.app.app_context():
            row = db.session.get(StaticReviewSettings, 1)
            self.assertNotIn(MODEL_SETTINGS['api_key'].encode(), row.encrypted_key)
        changed = self.configure_ai({'endpoint': 'https://other.example.com/v1',
                                     'model': 'site-review', 'enabled': True})
        self.assertEqual(changed.get_json()['error']['code'], 'REVIEW_AI_KEY_REQUIRED')
        local = self.configure_ai({**MODEL_SETTINGS, 'endpoint': 'https://127.0.0.1/v1'})
        self.assertEqual(local.get_json()['error']['code'], 'INVALID_REVIEW_AI_ENDPOINT')

    def test_ai_consent_binds_model_destination_and_commit(self):
        _, payload = self.opted_in()
        self.assertEqual(self.post(API + '/requests', payload).status_code, 409)
        with self.app.app_context():
            self.assertEqual(db.session.query(StaticReview).count(), 1)
        moved = self.post(API + '/requests', {**payload, 'expected_commit_sha': 'b' * 40})
        self.assertEqual(moved.get_json()['error']['code'], 'REVIEW_REPOSITORY_CHANGED')
        self.assertEqual(self.configure_ai({**MODEL_SETTINGS, 'model': 'new-model'}).status_code, 200)
        changed = self.post(API + '/requests', payload)
        self.assertEqual(changed.get_json()['error']['code'], 'REVIEW_AI_CONSENT_CHANGED')

    def test_automatic_worker_filters_source_and_saves_admin_report_without_deciding(self):
        request_id, _ = self.opted_in()
        status = f'{API}/requests/{request_id}/ai-review'
        self.assertEqual(self.get(status).status_code, 403)
        self.assertEqual(self.get(status, user_id=REVIEWER, admin=True).get_json()['status'], 'queued')
        code = b'def work():\n    return 1\n'
        secret = b'API_KEY = "fixture-token-should-stay-local"\n'
        directory = [{'name': path, 'type': 'file', 'path': path, 'size': len(data)}
                     for path, data in (('good.py', code), ('.env', secret), ('photo.png', b'abc'))]
        file_data = {path: {'type': 'file', 'path': path, 'size': len(data), 'encoding': 'base64',
                            'content': b64encode(data).decode()}
                     for path, data in (('good.py', code),)}
        reads = []

        def git_read(client, repo, path, commit):
            self.assertEqual(commit, HEAD)
            reads.append(path)
            return file_data[path] if path else directory

        finding = {'file': 'F1', 'line': 2, 'severity': 'low', 'title': '完善返回值',
                   'recommendation': '补充函数说明。'}
        output = {'choices': [{'message': {'content': json.dumps({'findings': [finding]})}}]}
        transport = Mock(return_value=Response(200, {}, json.dumps(output).encode()))
        self.app.config['REVIEW_AI_TEST_TRANSPORT'] = transport
        with self.app.app_context():
            db.session.add(Grant(id='grant', user_id=STUDENT, instance_digest=digest(ORIGIN + '|review-client'),
                                 token=self.app.extensions['c03_cipher'].encrypt(b'fixture-token'),
                                 expires=now() + 60))
            db.session.commit()
            with patch.object(ai_review, 'upstream', return_value=self.gitea), \
                    patch.object(ai_review, 'read_contents', side_effect=git_read):
                self.assertTrue(ai_review.work_once())
                self.assertFalse(ai_review.work_once())
            row = db.session.get(StaticReview, (request_id, 1))
            self.assertIsNone(row.grant_id)
            self.assertNotIn(code.decode(), json.dumps(row.result))
        self.assertEqual(reads, ['', 'good.py'])
        transport.assert_called_once()
        method, destination, headers, batch, _, _ = transport.call_args.args
        self.assertEqual((method, destination), ('POST', 'https://api.example.com/v1/chat/completions'))
        self.assertEqual(headers['Authorization'], 'Bearer ' + MODEL_SETTINGS['api_key'])
        self.assertIn(b'def work()', batch)
        self.assertNotIn(b'fixture-token-should-stay-local', batch)
        self.assertNotIn(b'good.py', batch)
        report = self.get(status, user_id=REVIEWER, admin=True).get_json()
        self.assertEqual(report['status'], 'succeeded')
        self.assertEqual(report['result']['findings'][0]['path'], 'good.py')
        self.assertEqual(self.get(f'{API}/requests/{request_id}').get_json()['status'], 'pending')
        self.assertEqual(self.gitea.calls, [])

    def test_admin_review_reuses_each_supported_model_protocol(self):
        result = '{"findings":[]}'
        cases = (
            ('responses', '/v1/responses', 'Authorization', {'output': [
                {'type': 'message', 'content': [{'type': 'output_text', 'text': result}]},
            ]}),
            ('messages', '/v1/messages', 'x-api-key', {'content': [{'type': 'text', 'text': result}]}),
            ('gemini', '/v1', 'x-goog-api-key', {'candidates': [{'content': {'parts': [{'text': result}]}}]}),
        )
        for protocol, suffix, auth, output in cases:
            with self.subTest(protocol=protocol):
                endpoint = 'https://api.example.com' + suffix
                response = self.configure_ai({**MODEL_SETTINGS, 'protocol': protocol, 'endpoint': endpoint})
                self.assertEqual(response.status_code, 200)
                transport = Mock(return_value=Response(200, {}, json.dumps(output).encode()))
                self.app.config['REVIEW_AI_TEST_TRANSPORT'] = transport
                with self.app.app_context():
                    profile = ai_review.configured_profile()
                    self.assertEqual(profile.protocol, protocol)
                    self.assertEqual(ai_review.model_review(profile, [
                        ('hello.py', {'file': 'F1', 'line_start': 1, 'source': 'print(1)'}),
                    ]), [])
                _, destination, headers, body, _, _ = transport.call_args.args
                self.assertTrue(destination.startswith(endpoint))
                self.assertIn(auth, headers)
                self.assertIn(b'print(1)', body)
                self.assertNotIn(b'hello.py', body)

    def test_new_commit_invalidates_approved_candidate_before_publication(self):
        submitted = self.submit()
        self.assertEqual(submitted.status_code, 201)
        entry = submitted.get_json()['request']
        self.assertEqual(entry['commit_sha'], HEAD)
        self.assertEqual(self.post(f"{API}/requests/{entry['id']}/decision",
                                   {'decision': 'approved', 'version': self.version(entry['id'])},
                                   user_id=LEAGUE_USER).status_code, 200)
        self.assertEqual(self.post(f"{API}/requests/{entry['id']}/decision",
                                   {'decision': 'approved', 'version': self.version(entry['id'])},
                                   user_id=PARTY_USER).status_code, 200)
        with patch.object(self.gitea, 'resolve', return_value='b' * 40):
            rejected = self.post(f"{API}/requests/{entry['id']}/decision",
                                 {'decision': 'approved', 'version': self.version(entry['id'])},
                                 user_id=REVIEWER, admin=True)
        self.assertEqual(rejected.status_code, 409)
        self.assertEqual(rejected.get_json()['error']['code'], 'REVIEW_REPOSITORY_CHANGED')
        self.assertFalse(self.gitea.calls)

    def test_publish_walks_three_stages_in_order(self):
        request_id = self.submit().get_json()['request']['id']
        first = self.post(f'{API}/requests/{request_id}/decision',
                          {'decision': 'approved', 'version': self.version(request_id)},
                          user_id=LEAGUE_USER)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.get_json()['request']['stage'], 'party')
        second = self.post(f'{API}/requests/{request_id}/decision',
                           {'decision': 'approved', 'version': self.version(request_id)},
                           user_id=PARTY_USER)
        self.assertEqual(second.get_json()['request']['stage'], 'campus')
        final = self.post(f'{API}/requests/{request_id}/decision',
                          {'decision': 'approved', 'version': self.version(request_id)},
                          user_id=REVIEWER, admin=True)
        self.assertEqual(final.get_json()['request']['status'], 'approved')
        self.assertEqual([event['stage'] for event in final.get_json()['request']['events']],
                         ['submitted', 'league_approved', 'party_approved',
                          'campus_approved', 'published'])

    def test_stage_cannot_be_skipped_or_acted_by_wrong_role(self):
        request_id = self.submit().get_json()['request']['id']
        self.assertEqual(self.post(f'{API}/requests/{request_id}/decision',
                                   {'decision': 'approved', 'version': self.version(request_id)},
                                   user_id=PARTY_USER).get_json()['error']['code'],
                         'STAGE_REVIEWER_REQUIRED')
        self.assertEqual(self.post(f'{API}/requests/{request_id}/decision',
                                   {'decision': 'approved', 'version': self.version(request_id)},
                                   user_id=REVIEWER, admin=True).get_json()['error']['code'],
                         'STAGE_REVIEWER_REQUIRED')
        self.assertEqual(self.post(f'{API}/requests/{request_id}/decision',
                                   {'decision': 'approved', 'version': self.version(request_id)},
                                   user_id=LEAGUE_USER).status_code, 200)
        self.assertEqual(self.post(f'{API}/requests/{request_id}/decision',
                                   {'decision': 'approved', 'version': self.version(request_id)},
                                   user_id=LEAGUE_USER).get_json()['error']['code'],
                         'STAGE_REVIEWER_REQUIRED')

    def test_pending_list_marks_stage_and_actions(self):
        self.submit()
        league = self.get(API + '/pending', user_id=LEAGUE_USER).get_json()
        self.assertEqual(len(league['requests']), 1)
        self.assertTrue(league['requests'][0]['can_act'])
        self.assertEqual(league['requests'][0]['stage'], 'league')
        party = self.get(API + '/pending', user_id=PARTY_USER).get_json()
        self.assertEqual(party['requests'], [])
        campus = self.get(API + '/pending', user_id=REVIEWER, admin=True).get_json()
        self.assertFalse(campus['requests'][0]['can_act'])
        self.assertEqual(self.get(API + '/pending').status_code, 403)

    def test_branch_update_runs_originator_stage_and_merges(self):
        submitted = self.post(API + '/requests', {'owner': 'student', 'name': 'open-lab',
                                                  'kind': 'branch_update',
                                                  'branch': 'feature',
                                                  'summary': '合入调度实验'}, user_id=MAINTAINER)
        self.assertEqual(submitted.status_code, 201, submitted.get_json())
        request = submitted.get_json()['request']
        self.assertEqual(request['kind'], 'branch_update')
        self.assertEqual(request['stage'], 'league')
        self.assertEqual(request['originator'], 'student')
        request_id = request['id']
        self.assertEqual(self.post(f'{API}/requests/{request_id}/decision',
                                   {'decision': 'approved', 'version': self.version(request_id)},
                                   user_id=LEAGUE_USER).status_code, 200)
        self.assertEqual(self.post(f'{API}/requests/{request_id}/decision',
                                   {'decision': 'approved', 'version': self.version(request_id)},
                                   user_id=PARTY_USER).status_code, 200)
        blocked = self.post(f'{API}/requests/{request_id}/decision',
                            {'decision': 'approved', 'version': self.version(request_id)},
                            user_id=REVIEWER, admin=True)
        self.assertEqual(blocked.get_json()['error']['code'], 'STAGE_REVIEWER_REQUIRED')
        approved = self.post(f'{API}/requests/{request_id}/decision',
                             {'decision': 'approved', 'version': self.version(request_id)},
                             user_id=STUDENT)
        self.assertEqual(approved.get_json()['request']['stage'], 'campus')
        final = self.post(f'{API}/requests/{request_id}/decision',
                          {'decision': 'approved', 'version': self.version(request_id)},
                          user_id=REVIEWER, admin=True)
        self.assertEqual(final.get_json()['request']['status'], 'approved')
        self.assertIn(('POST', '/repos/student/open-lab/pulls',
                       {'head': 'feature', 'base': 'main', 'title': '审核通过：合入 feature',
                        'body': '分支更新审核通过后自动创建并合入。'}), self.gitea.calls)
        self.assertIn(('POST', '/repos/student/open-lab/pulls/1/merge',
                       {'Do': 'merge', 'head_commit_id': 'c' * 40,
                        'MergeMessage': '审核通过：合入 feature'}), self.gitea.calls)
        self.assertEqual([event['stage'] for event in final.get_json()['request']['events']],
                         ['submitted', 'league_approved', 'party_approved',
                          'originator_approved', 'campus_approved', 'merged'])

    def test_owner_update_records_confirmation_and_keeps_all_school_stages(self):
        response = self.post(API + '/requests', {'owner': 'student', 'name': 'open-lab',
                                                 'kind': 'branch_update', 'branch': 'feature'})
        self.assertEqual(response.status_code, 201)
        row = response.get_json()['request']
        self.assertEqual(row['originator'], 'student')
        approved = self.approve_stage(row['id'])
        self.assertEqual([event['stage'] for event in approved['events']],
                         ['submitted', 'league_approved', 'party_approved',
                          'originator_confirmed', 'campus_approved', 'merged'])
        self.assertEqual(approved['events'][3]['actor'], 'student')

    def test_branch_update_rejects_default_branch_and_private_repo(self):
        default = self.post(API + '/requests', {'owner': 'student', 'name': 'open-lab',
                                                'kind': 'branch_update', 'branch': 'main'})
        self.assertEqual(default.get_json()['error']['code'], 'INVALID_BRANCH')
        private = self.post(API + '/requests', {'owner': 'student', 'name': 'course-lab',
                                                'kind': 'branch_update', 'branch': 'feature'})
        self.assertEqual(private.get_json()['error']['code'], 'NOT_PUBLISHED')

    def test_roles_api_assigns_and_revokes(self):
        self.assertEqual(self.get(API + '/roles', user_id=LEAGUE_USER).status_code, 403)
        granted = self.post(API + '/roles', {'login': 'another', 'role': 'league'},
                            user_id=REVIEWER, admin=True)
        self.assertEqual(granted.status_code, 201, granted.get_json())
        rows = self.get(API + '/roles', user_id=REVIEWER, admin=True).get_json()['roles']
        self.assertIn(('another', 'league'), {(row['login'], row['role']) for row in rows})
        removed = self.http.delete(ORIGIN + API + '/roles/43',
                                   headers={'Origin': ORIGIN, 'X-CSRF-Token': 'csrf-token'})
        self.assertEqual(removed.status_code, 200)

    def test_identity_directory_uses_review_oauth_and_includes_each_role(self):
        self.assertEqual(self.get(API + '/roles/users', user_id=LEAGUE_USER).status_code, 403)
        response = self.get(API + '/roles/users', user_id=REVIEWER, admin=True)
        self.assertEqual(response.status_code, 200, response.get_json())
        rows = response.get_json()['users']
        self.assertEqual([(row['login'], row['role']) for row in rows],
                         [('league', 'league'), ('party', 'party'), ('another', 'student'),
                          ('maintainer', 'student'), ('student', 'student'), ('reviewer', 'campus')])
        self.assertEqual([params['page'] for _, path, params in self.gitea.calls if path == '/users/search'], [1, 2])

    def test_admin_reassigns_canonical_account_and_keeps_site_admin_role_fixed(self):
        self.gitea.users[2]['login'] = 'Another'
        for role in ('league', 'party'):
            response = self.post(API + '/roles', {'login': 'another', 'role': role},
                                 user_id=REVIEWER, admin=True)
            self.assertEqual(response.status_code, 201, response.get_json())
            self.assertEqual(response.get_json()['role']['login'], 'Another')
            self.assertEqual(self.get(API + '/self-role', user_id=43).get_json()['role'], role)
        response = self.post(API + '/roles', {'login': 'reviewer', 'role': 'party'},
                             user_id=REVIEWER, admin=True)
        self.assertEqual(response.get_json()['error']['code'], 'ROLE_LOCKED')

    def test_self_role_claims_once_and_then_locks(self):
        status = self.get(API + '/self-role').get_json()
        self.assertEqual(status['role'], 'student')
        self.assertTrue(status['editable'])
        claimed = self.post(API + '/self-role', {'role': 'league'})
        self.assertEqual(claimed.status_code, 200, claimed.get_json())
        status = self.get(API + '/self-role').get_json()
        self.assertEqual(status['role'], 'student')
        self.assertEqual(status['claimed_role'], 'league')
        self.assertTrue(status['pending_approval'])
        self.assertTrue(status['claimed'])
        self.assertFalse(status['editable'])
        changed = self.post(API + '/self-role', {'role': 'party'})
        self.assertEqual(changed.status_code, 409)
        self.assertEqual(changed.get_json()['error']['code'], 'ROLE_ALREADY_CLAIMED')

    def test_admin_can_approve_existing_signup_claim(self):
        with self.app.app_context():
            store.assign_role('student', STUDENT, 'league', 'self-signup')
            store.claim_role(STUDENT, 'student', 'league')
        student_session = self.get(API + '/session').get_json()
        self.assertIsNone(student_session['review_role'])
        self.assertFalse(student_session['user']['can_review'])
        self.assertTrue(self.get(API + '/self-role').get_json()['pending_approval'])
        listing = self.get(API + '/roles', user_id=REVIEWER, admin=True).get_json()
        self.assertEqual([entry['login'] for entry in listing['pending_claims']], ['student'])
        self.assertNotIn('student', {entry['login'] for entry in listing['roles']})
        approved = self.post(API + '/roles', {'login': 'student', 'role': 'league'},
                             user_id=REVIEWER, admin=True)
        self.assertEqual(approved.status_code, 201)
        self.assertEqual(self.get(API + '/session').get_json()['review_role'], 'league')
        self.assertFalse(self.get(API + '/self-role').get_json()['pending_approval'])
        listing = self.get(API + '/roles', user_id=REVIEWER, admin=True).get_json()
        self.assertEqual(listing['pending_claims'], [])
        with self.app.app_context():
            self.assertEqual(store.claim_for(STUDENT).role, 'league')

    def test_admin_grants_pending_claim_after_applicant_renames_account(self):
        self.assertEqual(self.post(API + '/self-role', {'role': 'league'}).status_code, 200)
        self.gitea.users[0]['login'] = 'RenamedStudent'
        claims = self.get(API + '/roles', user_id=REVIEWER, admin=True).get_json()['pending_claims']
        self.assertEqual([(row['login'], row['user_id']) for row in claims], [('student', STUDENT)])

        upstream = {'ok': True, 'data': [self.gitea.users[0]]}
        transport = Mock(return_value=Response(200, {'content-type': 'application/json'},
                                               json.dumps(upstream).encode()))
        client = RepositoryClient(ORIGIN + '/api/v1', lambda: 'fixture-token', transport=transport)
        with patch.object(self, 'gitea', client):
            response = self.post(API + '/roles', {'user_id': claims[0]['user_id'], 'role': 'party'},
                                 user_id=REVIEWER, admin=True)
        self.assertEqual(response.status_code, 201, response.get_json())
        assigned = response.get_json()['role']
        self.assertEqual((assigned['user_id'], assigned['login'], assigned['role']),
                         (STUDENT, 'RenamedStudent', 'party'))
        transport.assert_called_once()
        method, url, headers, request_body, _, _ = transport.call_args.args
        self.assertEqual((method, url), ('GET', f'{ORIGIN}/api/v1/users/search?uid={STUDENT}&limit=1'))
        self.assertEqual(headers['Authorization'], 'Bearer fixture-token')
        self.assertIsNone(request_body)
        self.assertEqual(self.get(API + '/self-role').get_json()['role'], 'party')
        self.assertEqual(self.get(API + '/roles', user_id=REVIEWER, admin=True).get_json()['pending_claims'], [])

    def test_role_grant_requires_a_single_valid_account_identifier(self):
        for target in ({}, {'login': 'student', 'user_id': STUDENT}, {'user_id': True},
                       {'user_id': '41'}, {'user_id': 0}, {'user_id': 2**63}):
            with self.subTest(target=target):
                response = self.post(API + '/roles', {**target, 'role': 'league'}, user_id=REVIEWER, admin=True)
                self.assertEqual(response.status_code, 400, response.get_json())
        missing = self.post(API + '/roles', {'user_id': 999, 'role': 'league'}, user_id=REVIEWER, admin=True)
        self.assertEqual(missing.get_json()['error']['code'], 'USER_NOT_FOUND')

    def test_self_role_cannot_override_admin_grant(self):
        granted = self.post(API + '/roles', {'login': 'another', 'role': 'league'},
                            user_id=REVIEWER, admin=True)
        self.assertEqual(granted.status_code, 201)
        blocked = self.post(API + '/self-role', {'role': 'party'}, user_id=43)
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.get_json()['error']['code'], 'ROLE_LOCKED')

    def test_role_page_renders_identity_choices(self):
        response = self.http.get(ORIGIN + '/review/role')
        self.assertEqual(response.status_code, 200)
        self.assertIn('选择你的身份', response.get_data(as_text=True))

    def test_settings_reject_api_key_in_public_model_metadata(self):
        for field, value in (('model', MODEL_SETTINGS['api_key']),
                             ('endpoint', 'https://api.example.com/' + MODEL_SETTINGS['api_key'])):
            with self.subTest(field=field):
                response = self.configure_ai({**MODEL_SETTINGS, field: value})
                self.assertEqual(response.status_code, 400)

    def test_sensitive_source_blocks_review_before_any_batch_leaves(self):
        request_id, _ = self.opted_in()
        public = b'usable = 1\n'
        sensitive = b'{"api_key": "fixture-secret-value"}'
        source = {'app.py': public, 'config.json': sensitive}

        def git_read(client, repo, path, commit):
            if path:
                data = source[path]
                return {'type': 'file', 'path': path, 'size': len(data), 'encoding': 'base64',
                        'content': b64encode(data).decode()}
            return [{'name': name, 'type': 'file', 'path': name, 'size': len(data)}
                    for name, data in source.items()]

        with self.app.app_context(), patch.object(ai_review, 'job_client', return_value=(self.gitea, PRIVATE)), \
                patch.object(ai_review, 'read_contents', side_effect=git_read), \
                patch.object(ai_review, 'model_review') as model:
            self.assertTrue(ai_review.work_once())
            model.assert_not_called()
        report = self.get(f'{API}/requests/{request_id}/ai-review', user_id=REVIEWER, admin=True).get_json()
        self.assertEqual(report['error'], 'REVIEW_AI_SENSITIVE_SOURCE')
        self.assertEqual(report['result']['coverage']['files'], 1)
        self.assertEqual(report['result']['coverage']['batches_completed'], 0)

    def test_large_source_is_batched_and_preserves_partial_coverage_on_provider_failure(self):
        request_id, _ = self.opted_in()
        source = [('app.py', 'py', ''.join(f'item = {i}\n' for i in range(3600)))]
        coverage = {'files': 1, 'excluded_entries': 0, 'directories_read': 1, 'coverage': 'eligible_source',
                    'batches_completed': 0, 'batches_total': 0}
        sequences = []

        def review_batch(profile, batch):
            sequences.append(batch)
            if len(sequences) == 2:
                raise BoundaryError('MODEL_UNAVAILABLE', 502)
            return []

        with self.app.app_context(), patch.object(ai_review, 'job_client', return_value=(self.gitea, PRIVATE)), \
                patch.object(ai_review, 'source_files', return_value=(source, coverage)), \
                patch.object(ai_review, 'model_review', side_effect=review_batch):
            self.assertTrue(ai_review.work_once())
        self.assertGreater(sequences[1][0][1]['line_start'], 1)
        report = self.get(f'{API}/requests/{request_id}/ai-review', user_id=REVIEWER, admin=True).get_json()
        self.assertEqual(report['status'], 'partial')
        self.assertEqual(report['result']['coverage']['batches_completed'], 1)
        self.assertGreater(report['result']['coverage']['batches_total'], 2)

    def test_expired_authorization_never_calls_model_and_admin_can_retry_once(self):
        request_id, _ = self.opted_in()
        status = f'{API}/requests/{request_id}/ai-review'
        with self.app.app_context(), patch.object(ai_review, 'model_review') as model:
            self.assertTrue(ai_review.work_once())
            model.assert_not_called()
        report = self.get(status, user_id=REVIEWER, admin=True).get_json()
        self.assertEqual(report['error'], 'REVIEW_AI_AUTH_EXPIRED')
        self.assertTrue(report['retryable'])
        self.assertEqual(self.post(status, {}, user_id=REVIEWER, admin=True).status_code, 202)
        with self.app.app_context():
            self.assertTrue(ai_review.work_once())
        self.assertFalse(self.get(status, user_id=REVIEWER, admin=True).get_json()['retryable'])
        self.assertEqual(self.post(status, {}, user_id=REVIEWER, admin=True).status_code, 409)

    def test_unauthenticated_api_returns_401(self):
        with patch('review.app.identity', side_effect=BoundaryError('UNAUTHENTICATED', 401)):
            response = self.http.get(ORIGIN + API + '/session')
        self.assertEqual(response.status_code, 401)
