"""Exercise C08's approval endpoint using a real disposable Gitea reviewer ACL.

The fixture seeds the login grant from a temporary repository-read credential.
The resulting approval is a functional test, not an independent human review.
"""
import json
from pathlib import Path
import secrets
import sys
import time

from cryptography.fernet import Fernet

from c03.app import BoundaryError, Grant, PREFIX, db, digest
from c04.ledger import sha
from c08.app import create_app
from c08.gitea_observer import verify_open
from c08.models import Permit


def verify(local, setup):
    origin = setup['origin']
    public = 'https://c08-fixture.invalid'
    client_id = 'disposable-c08-review-experiment'
    repo, reviewer = setup['candidate']['repository_id'], setup['reviewer']
    policy = json.loads(Path(__file__).with_name('policy.example.json').read_bytes())
    policy.update(instance_id=setup['candidate']['instance_id'], repositories={str(repo): {
        'owner': setup['owner'], 'name': setup['name'], 'target_ref': 'refs/heads/main',
        'reviewers': {str(reviewer): {'person': 'disposable-reviewer', 'roles': ['code']}},
    }})
    app = create_app(dict(
        TESTING=True, SECRET_KEY=secrets.token_hex(32), C03_TOKEN_KEY=Fernet.generate_key(),
        SQLALCHEMY_DATABASE_URI='sqlite:///' + str(local / 'approval.sqlite'),
        C03_SESSION_DIR=str(local / 'approval-sessions'), C03_PUBLIC_ORIGIN=public,
        C03_GITEA_ORIGIN=origin, C03_ALLOW_HTTP_LOOPBACK=True,
        C03_CLIENT_ID=client_id, C03_CLIENT_SECRET=secrets.token_urlsafe(32),
        C04_REGISTRY={'instance_id': policy['instance_id'], 'repositories': {}, 'profiles': {}},
        C04_HOOK_KEYS=[], C04_EVENT_TOKEN=setup['token'], C08_POLICY=policy,
    ))
    with app.app_context():
        db.create_all()
        try:
            service = app.extensions['c08']
            candidate = setup['candidate']
            binding = {
                **candidate, 'author_id': setup['author'], 'author_person': 'disposable-author',
                'head_ref': 'refs/heads/pr-success', 'target_ref': 'refs/heads/main',
                'parents': [candidate['base_sha']], 'policy_digest': sha(policy),
                'artifact_digest': sha(candidate), 'critical': False,
            }
            row = service.register(binding)
            ledger = app.extensions['c04']
            verify_open(ledger.actor_client(None, repo), row.binding, policy)
            stamp, grant, csrf = int(time.time()), secrets.token_hex(32), secrets.token_hex(32)
            db.session.add(Grant(
                id=grant, user_id=reviewer, instance_digest=digest(origin + '|' + client_id),
                token=app.extensions['c03_cipher'].encrypt(setup['token'].encode()), expires=stamp + 600,
            ))
            db.session.commit()
            browser = app.test_client()
            with browser.session_transaction(base_url=public) as session:
                session.update(grant_id=grant, csrf=csrf)
            path = f'{PREFIX}/repositories/{repo}/pulls/{candidate["pr_number"]}/gate'
            response = browser.post(path + '/approvals', base_url=public,
                                    headers={'Origin': public, 'X-CSRF-Token': csrf}, json={
                                        'expected_candidate': row.id, 'version': row.version,
                                        'reason': 'Authorization path exercise for the fixed demo candidate',
                                        'expires': stamp + 300,
                                    })
            if response.status_code != 202:
                error = (response.get_json(silent=True) or {}).get('error', {}).get('code')
                raise ValueError(f'Live fixture approval refused ({response.status_code}, {error})')
            response = browser.get(path, base_url=public)
            if response.status_code != 200:
                raise ValueError('Could not read approval back from C08')
            state = response.get_json()
            if (state['candidate'] != row.id or [item['actor'] for item in state['approvals'] if item['active']] != [reviewer]
                    or 'APPROVAL_REQUIRED' in state['reasons'] or state['merge_ready']
                    or db.session.query(Permit).count()):
                raise ValueError('Unexpected approval binding or permit state')
            request = service.request_merge(setup['author'], row.id, 'c08-fixture-request-' + secrets.token_hex(16),
                                            candidate['head_sha'], candidate['base_sha'])
            try:
                service.issue(request.id)
            except BoundaryError as exc:
                if exc.code != 'GATE_CLOSED':
                    raise
            else:
                raise ValueError('Approval alone unexpectedly issued a permit')
            if db.session.query(Permit).count() or request.state != 'queued':
                raise ValueError('Closed gate changed the authorization state')
            return {'status': 'PASS', 'candidate_digest': row.id, 'reviewer_id': reviewer,
                    'reauthorized_on_read': True, 'approval_mode': 'automated_disposable_account',
                    'login_mode': 'fixture_seeded_grant_with_real_read_credential',
                    'independent_human_review': 'NOT_RUN', 'issue_result': 'GATE_CLOSED', 'permits_issued': 0}
        finally:
            db.session.remove()
            db.engine.dispose()


if __name__ == '__main__':
    print(json.dumps(verify(Path(sys.argv[1]), json.load(sys.stdin))))
