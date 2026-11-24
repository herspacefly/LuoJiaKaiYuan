"""Disposable C08 ledger for the native candidate verifier.

The fixture supplies a temporary live Gitea read credential, PostgreSQL and an
isolated C04 worker listener with an ephemeral mTLS certificate authority.
"""
from contextlib import contextmanager
import json
from pathlib import Path
import secrets
import threading
import time

from cryptography.fernet import Fernet
import requests

from c03.app import BoundaryError, Grant, PREFIX, db, digest
from c04.app import channel_app, server
from c04.controller import RuntimeProof
from c04.ledger import Report, Task, Worker, sha
from certificates import certificates
from c08 import c04_observer, native
from c08.app import create_app
from c08.gitea_observer import verify_open
from c08.models import Permit


@contextmanager
def worker_channel(app, certs):
    tls = certs['server']
    listener = server(channel_app(app, 'worker'), 0, tls['cert'], tls['key'], certs['ca'])
    thread = threading.Thread(target=listener.serve_forever, daemon=True)
    thread.start()
    origin = f'https://127.0.0.1:{listener.server_port}/internal/v1/tasks'
    try:
        with requests.Session() as client:
            client.trust_env = False
            client.verify = certs['ca']
            try:
                client.post(origin + '/claim', json={}, timeout=10)
            except requests.exceptions.SSLError:
                pass
            else:
                raise ValueError('Uncertified connection reached the C04 worker channel')
        with requests.Session() as client:
            client.trust_env = False
            client.verify = certs['ca']
            client.cert = (certs['other']['cert'], certs['other']['key'])
            response = client.post(origin + '/claim', json={}, timeout=10)
            if response.status_code != 401 or response.json().get('error', {}).get('code') != 'WORKER_UNAUTHENTICATED':
                raise ValueError('An unregistered certificate was not refused')
        with requests.Session() as client:
            client.trust_env = False
            client.verify = certs['ca']
            client.cert = (certs['worker']['cert'], certs['worker']['key'])
            yield client, origin
    finally:
        listener.shutdown()
        listener.server_close()
        thread.join(timeout=10)


@contextmanager
def candidate_ledger(local, setup, plans, intelligence, db_uri):
    candidate = setup['candidate']
    repo, reviewer = candidate['repository_id'], setup['reviewer']
    public = 'https://c08-fixture.invalid'
    client_id = 'disposable-c08-review-experiment'
    policy = json.loads(Path(__file__).with_name('policy.example.json').read_bytes())
    policy.update(instance_id=candidate['instance_id'], repositories={str(repo): {
        'owner': setup['owner'], 'name': setup['name'], 'target_ref': 'refs/heads/main',
        'reviewers': {str(reviewer): {'person': 'disposable-reviewer', 'roles': ['code']}},
    }})
    policy['intelligence'] = {key: value['digest'] for key, value in intelligence.items()}
    for kind, plan in plans.items():
        profile = policy['profiles'][kind]
        profile.update({field: plan[field] for field in native.PROFILE_FIELDS}, max_age=1800)

    registry = {'instance_id': policy['instance_id'], 'repositories': {}, 'profiles': {}}
    app = create_app(dict(
        TESTING=True, SECRET_KEY=secrets.token_hex(32), C03_TOKEN_KEY=Fernet.generate_key(),
        SQLALCHEMY_DATABASE_URI=db_uri,
        C03_SESSION_DIR=str(local / 'approval-sessions'), C03_PUBLIC_ORIGIN=public,
        C03_GITEA_ORIGIN=setup['origin'], C03_ALLOW_HTTP_LOOPBACK=True,
        C03_CLIENT_ID=client_id, C03_CLIENT_SECRET=secrets.token_urlsafe(32),
        C04_REGISTRY=registry, C04_HOOK_KEYS=[], C04_EVENT_TOKEN=setup['event_token'], C08_POLICY=policy,
    ))
    service, ledger = app.extensions['c08'], app.extensions['c04']
    certs = certificates(local / 'c04-worker-tls')
    fingerprint = certs['worker']['fingerprint']
    try:
        for _ in range(2):
            if app.test_cli_runner().invoke(args=['init-c08-db']).exit_code != 0:
                raise ValueError('C08 database migration or integration role check failed')
        with app.app_context():
            binding = {
                **candidate, 'author_id': setup['author'], 'author_person': 'disposable-author',
                'head_ref': 'refs/heads/pr-success', 'target_ref': 'refs/heads/main',
                'parents': [candidate['base_sha']], 'policy_digest': sha(policy),
                'artifact_digest': sha(candidate), 'critical': False,
            }
            row = service.register(binding)
            verify_open(ledger.actor_client(None, repo), row.binding, policy)
            for kind, plan in plans.items():
                registry['profiles'][kind] = {
                    **plan, 'kind': kind,
                    'c08_assignment': {'version': 'c08-c04-v1', 'candidate': row.id,
                                       'producer': policy['profiles'][kind]['producer'],
                                       'worker_fingerprint': fingerprint,
                                       'intelligence': intelligence if kind == 'sca' else {}},
                }
            stamp, grant, csrf = int(time.time()), secrets.token_hex(32), secrets.token_hex(32)
            db.session.add_all([
                Worker(id='native-fixture-worker', fingerprint=fingerprint, profiles=list(plans)),
                Grant(id=grant, user_id=reviewer, instance_digest=digest(setup['origin'] + '|' + client_id),
                      token=app.extensions['c03_cipher'].encrypt(setup['token'].encode()), expires=stamp + 600),
            ])
            db.session.commit()
            candidate_id, version = row.id, row.version
        browser = app.test_client()
        with browser.session_transaction(base_url=public) as session:
            session.update(grant_id=grant, csrf=csrf)
        path = f'{PREFIX}/repositories/{repo}/pulls/{candidate["pr_number"]}/gate'
        response = browser.post(path + '/approvals', base_url=public,
                                headers={'Origin': public, 'X-CSRF-Token': csrf}, json={
                                    'expected_candidate': candidate_id, 'version': version,
                                    'reason': 'Approval path exercise for the fixed demo candidate',
                                    'expires': stamp + 300,
                                })
        if response.status_code != 202:
            error = (response.get_json(silent=True) or {}).get('error', {}).get('code')
            raise ValueError(f'Live fixture approval refused ({response.status_code}, {error})')
        with worker_channel(app, certs) as (worker, worker_origin):
            yield CandidateLedger(app, browser, path, public, candidate_id, setup, worker, worker_origin)
    finally:
        with app.app_context():
            db.session.remove()
            db.engine.dispose()


class CandidateLedger:
    def __init__(self, app, browser, path, public, candidate_id, setup, worker, worker_origin):
        self.app, self.browser, self.path, self.public = app, browser, path, public
        self.candidate_id, self.setup = candidate_id, setup
        self.worker, self.worker_origin = worker, worker_origin
        self.service, self.ledger = app.extensions['c08'], app.extensions['c04']

    def claim(self, kind):
        with self.app.app_context():
            task = native.dispatch(self.service, self.candidate_id, kind, kind)
            task_id, binding = task.id, task.binding
        response = self.worker.post(self.worker_origin + '/claim', json={}, timeout=15)
        if response.status_code != 200:
            raise ValueError('C04 refused the mTLS claim')
        claimed = response.json()
        if claimed['id'] != task_id or claimed['binding'] != binding:
            raise ValueError('Did not claim the exact assigned task')
        return RuntimeProof(self.ledger, task_id, claimed['lease'])

    def controller(self, parent, proof, *, supply=False):
        app = self.app

        class Observed(parent):
            def _recover_locked(self):
                for item in self._inventory():
                    if proof.observed is None or self._owned(self._inspect(item)) != proof.observed:
                        raise RuntimeError('Fixture cannot recover a foreign job')
                return super()._recover_locked()

            def _ready(self, record, profile):
                actual = super()._ready(record, profile)
                with app.app_context():
                    return proof.bind(self, record, actual)

            def _ready_scan(self, record, case):
                actual = super()._ready_scan(record, case)
                with app.app_context():
                    return proof.bind(self, record, actual)

            def _validate_envelope(self, raw, case):
                envelope = super()._validate_envelope(raw, case)
                if supply:
                    proof.d05_result_digest = envelope['report']['result_digest']
                return envelope

            def _destroy(self, record):
                try:
                    outcome = super()._destroy(record)
                    return proof.destroyed(self, record, outcome)
                except BaseException:
                    proof.failed_cleanup()
                    raise

        return Observed

    def collect(self, proof, convert, *, expect_gating=True):
        with self.app.app_context():
            task = db.session.get(Task, proof.task_id)
            body = convert(task, proof.receipt)
        endpoint = self.worker_origin + '/' + proof.task_id + '/results'
        wrong_fence = {**proof.lease, 'fence': proof.lease['fence'] + 1}
        denied = self.worker.post(endpoint, json={'lease': wrong_fence, 'report': body}, timeout=15)
        if denied.status_code != 409 or denied.json().get('error', {}).get('code') != 'LEASE_CONFLICT':
            raise ValueError('C04 did not reject the stale fence')
        response = self.worker.post(endpoint, json={'lease': proof.lease, 'report': body}, timeout=15)
        if response.status_code != 200 or response.json().get('duplicate') is not False:
            raise ValueError('C04 refused the initial mTLS result')
        report_id = response.json()['report_id']
        with self.app.app_context():
            stored = db.session.get(Report, report_id)
            if stored is None or stored.task_id != proof.task_id or stored.digest != sha(body):
                raise ValueError('Persisted report differs from the mTLS result')
            try:
                evidence = native.collect_assigned(self.service, self.candidate_id, stored.id, proof)
            except BoundaryError as exc:
                if expect_gating or exc.code not in ('CHECK_INCOMPLETE', 'NATIVE_REPORT_NOT_CLEAN'):
                    raise
                observation = c04_observer.collect(self.service, self.candidate_id, stored.id, proof)
                disposition = {'observation_id': observation.id, 'gate_rejection': exc.code}
            else:
                if not expect_gating:
                    raise ValueError('A non-gating report was unexpectedly admitted')
                disposition = {'evidence_digest': evidence.digest}
            return {'candidate_digest': self.candidate_id, 'task_id': proof.task_id, 'report_id': stored.id,
                    'report_digest': stored.digest, 'report': body, 'verdict': body['verdict'], **disposition,
                    'container_id': proof.receipt['container_id'], 'cleanup': body['cleanup']}

    def finalize(self, adapter, *, expect_merge, expect_unknown=False):
        self.app.config['C08_ATOMIC_ADAPTER'] = adapter
        response = self.browser.get(self.path, base_url=self.public)
        if response.status_code != 200:
            raise ValueError('Could not read approval back from C08')
        state = response.get_json()
        reviewer = self.setup['reviewer']
        if (state['candidate'] != self.candidate_id
                or [item['actor'] for item in state['approvals'] if item['active']] != [reviewer]
                or 'APPROVAL_REQUIRED' in state['reasons'] or state['merge_ready'] is not expect_merge):
            # Only deterministic gate diagnostics; never include a grant/token,
            # request payload, connection URI or upstream response body.
            raise ValueError('Unexpected approval binding or gate state: ' + json.dumps({
                'candidate_matches': state['candidate'] == self.candidate_id,
                'active_reviewers': [item['actor'] for item in state['approvals'] if item['active']],
                'expected_reviewer': reviewer, 'merge_ready': state['merge_ready'],
                'expected_merge_ready': expect_merge, 'reasons': state['reasons'],
            }, sort_keys=True))
        if not expect_merge and state['reasons'] != ['sast:MISSING', 'sca:MISSING']:
            raise ValueError('The same-candidate gate did not stop at the unapproved D05 reports')
        candidate = self.setup['candidate']
        result = {'status': 'PASS', 'candidate_digest': self.candidate_id, 'reviewer_id': reviewer,
                  'reauthorized_on_read': True, 'approval_mode': 'automated_disposable_account',
                  'login_mode': 'fixture_seeded_grant_with_real_read_credential',
                  'independent_human_review': 'NOT_RUN', 'gate_reasons': state['reasons'],
                  'sealed_writer_verified': True}
        with self.app.app_context():
            row = self.service.lock(self.candidate_id)
            adapter.verify_storage()
            adapter.writer.inspect(row.binding)
            request = self.service.request_merge(
                self.setup['author'], self.candidate_id, 'c08-fixture-request-' + secrets.token_hex(16),
                candidate['head_sha'], candidate['base_sha'],
            )
            try:
                nonce = self.service.issue(request.id)
            except BoundaryError as exc:
                if expect_merge or exc.code != 'GATE_CLOSED':
                    raise
                if db.session.query(Permit).count() or request.state != 'queued':
                    raise ValueError('Closed gate changed the authorization state')
                return {**result, 'issue_result': 'GATE_CLOSED', 'permits_issued': 0}
            if not expect_merge:
                raise ValueError('Incomplete evidence unexpectedly issued a permit')
            if expect_unknown:
                try:
                    self.service.execute(nonce)
                except BoundaryError as exc:
                    if exc.code != 'MERGE_NOT_CONFIRMED':
                        raise
                else:
                    raise ValueError('Unconfirmed Gitea merge was reported as successful')
                permit = db.session.get(Permit, sha(nonce))
                db.session.refresh(request)
                if (request.state != 'unknown' or request.error != 'EXECUTION_UNKNOWN'
                        or permit.state != 'burned'):
                    raise ValueError('Unknown external write did not retain the burned authorization')
                try:
                    self.service.execute(nonce)
                except BoundaryError as exc:
                    if exc.code != 'PERMIT_REPLAY':
                        raise
                else:
                    raise ValueError('Burned unknown-result permit was accepted again')
                return {**result, 'issue_result': 'PASS', 'permits_issued': 1,
                        'merge': {'request_state': 'unknown', 'error': request.error,
                                  'permit_state': permit.state, 'permit_replay_refused': True}}
            proof = self.service.execute(nonce)
            readback = proof['gitea_readback']
            if (readback['target_sha'] != candidate['candidate_oid'] or request.state != 'merged'
                    or db.session.get(Permit, sha(nonce)).state != 'consumed'):
                raise ValueError('The exact candidate was not confirmed as merged')
            try:
                self.service.execute(nonce)
            except BoundaryError as exc:
                if exc.code != 'PERMIT_REPLAY':
                    raise
            else:
                raise ValueError('Consumed permit was accepted again')
            return {**result, 'issue_result': 'PASS', 'permits_issued': 1,
                    'merge': {**readback, 'permit_replay_refused': True}}

    def verify_review_revoked(self):
        response = self.browser.get(self.path, base_url=self.public)
        if response.status_code != 404:
            raise ValueError('The former reviewer can still read the private candidate')
        with self.app.app_context():
            state = self.service.evaluate(self.candidate_id)
            if (state['reasons'] != ['sast:MISSING', 'sca:MISSING', 'APPROVAL_REQUIRED']
                    or state['merge_ready'] or db.session.query(Permit).count()):
                raise ValueError('Revoking reviewer access did not invalidate only the approval')
        return {'repository_read_denied': True, 'approval_invalidated': True, 'gate_reasons': state['reasons']}
