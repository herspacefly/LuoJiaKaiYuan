"""D09 composed C04/C08 regressions. Identity/daemon/CI outputs are doubles.

GitFixture uses actual Git ref transactions over locally generated README data.
No scanner, container, repository workflow, or external endpoint runs here.
"""
import copy
import unittest

import bootstrap
import test_gate as gate
import test_native as assigned
from observations import ObservedChecks
from c03.app import db
from c04.controller import RuntimeProof
from c04.ledger import Completion, Report, Revision, Task, Worker, sha
from c08 import native
from c08.models import Evidence, Permit
from git_fixture import GitFixture


class NativeFixture(ObservedChecks, gate.Fixture):
    def setUp(self):
        super().setUp()
        self.ledger = self.app.extensions['c04']
        self.ledger.clock = lambda: self.clock
        self.fingerprint = 'd' * 64
        self.ledger.actor_client = lambda *_: self
        self.pr_state = 'open'
        db.session.add(Revision(id=1))
        db.session.add(Worker(id='fixed-worker', fingerprint=self.fingerprint,
                             profiles=['assigned-' + kind for kind in self.policy['profiles']]))
        db.session.commit()
    get = assigned.AssignedEvidenceTests.get
    configure_profiles = assigned.AssignedEvidenceTests.configure_profiles
    resolve_fixed_candidate = assigned.AssignedEvidenceTests.resolve_fixed_candidate
    enqueue = assigned.AssignedEvidenceTests.enqueue
    finish = assigned.AssignedEvidenceTests.finish
    approve_native = assigned.AssignedEvidenceTests.approve_native

    def request(self):
        return self.svc.request_merge(2, self.row.id, 'd09-request-' + self.row.id,
                                     self.row.binding['head_sha'], self.row.binding['base_sha'])

    def complete(self):
        self.configure_profiles()
        self.approve_native()
        self.reports = {}
        for index, kind in enumerate(native.p.KINDS):
            task_id = self.enqueue(kind)
            # All baseline jobs have distinct synthetic container identities.
            original = assigned.FixedDaemon
            class Daemon(original):
                def __init__(self, job_id):
                    super().__init__(job_id)
                    self.container['Id'] = sha(['d09-container', index])
            from unittest.mock import patch
            with patch.object(assigned, 'FixedDaemon', Daemon):
                report_id, proof = self.finish(task_id)
            native.collect_assigned(self.svc, self.row.id, report_id, proof)
            self.reports[kind] = (report_id, proof)
        self.app.config['C08_ATOMIC_ADAPTER'] = self.adapter
        self.assertTrue(self.svc.evaluate(self.row.id)['merge_ready'])

    def assert_closed(self):
        decision = self.svc.evaluate(self.row.id)
        self.observe(control='merge', merge_ready=decision['merge_ready'], reasons=decision['reasons'])
        self.assertFalse(decision['merge_ready'])
        self.rejected('GATE_CLOSED', self.svc.issue, self.request().id)
        self.assertEqual(self.adapter.calls, 0)


class ChainTests(NativeFixture):
    def test_D09_29_native_non_success_states_close_the_gate(self):
        self.complete()
        task = db.session.get(Task, self.reports['ci'][1].task_id)
        for state in ('queued', 'running', 'failed', 'cancelled', 'timed_out', 'skipped', 'unknown'):
            with self.subTest(state=state):
                task.status = state
                db.session.commit()
                self.assert_closed()
        task.status = 'succeeded'
        db.session.commit()
        self.assertTrue(self.svc.evaluate(self.row.id)['merge_ready'])

    def test_D09_30_reuse_discovered_after_issue_burns_permit(self):
        self.complete()
        nonce = self.svc.issue(self.request().id)
        ci_task = db.session.get(Task, self.reports['ci'][1].task_id)
        # A later unrelated task collides; the four accepted reports stay intact.
        other = Task(id='synthetic-later-task', semantic=sha('synthetic-later-task'),
                     repository_id=12, binding={}, plan={}, kind='ci', profile='synthetic',
                     status='failed', runtime=copy.deepcopy(ci_task.runtime),
                     created=self.clock, deadline=self.clock + 60, available=self.clock)
        db.session.add(other)
        db.session.commit()
        self.assert_closed()
        self.rejected('MERGE_NOT_CONFIRMED', self.svc.execute, nonce)
        other.runtime = {**other.runtime, 'container_id': '0' * 64}
        db.session.commit()
        self.rejected('PERMIT_REPLAY', self.svc.execute, nonce)
        self.assertEqual(self.adapter.calls, 0)

    def test_D09_31_two_real_git_candidates_compete_for_same_base(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        git = GitFixture()
        self.addCleanup(git.close)
        other = git.commit(git.head_tree, [git.base], True, 'D09 inert competing candidate')
        start = Barrier(2)
        def attempt(binding):
            start.wait(timeout=5)
            try:
                git.adapter.commit(binding, lambda: None)
                return 'accepted'
            except gate.BoundaryError:
                return 'rejected'
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(attempt, [git.binding(), git.binding() | {'candidate_oid': other}]))
        self.observe(control='concurrent_git', outcomes=outcomes, target=git.git('rev-parse', 'refs/heads/main'),
                     candidates=[git.candidate, other], lock_residue=len(list(git.repo.rglob('*.lock'))))
        self.assertCountEqual(outcomes, ['accepted', 'rejected'])
        self.assertIn(git.git('rev-parse', 'refs/heads/main'), (git.candidate, other))
        self.assertEqual(list(git.repo.rglob('*.lock')), [])

    def test_D09_01_positive_assignment_uses_four_distinct_identities(self):
        self.complete()
        ids = [proof.receipt['container_id'] for _, proof in self.reports.values()]
        self.assertEqual(len(set(ids)), 4)
        nonce = self.svc.issue(self.request().id)
        self.assertEqual(self.svc.execute(nonce)['new_oid'], self.binding['candidate_oid'])
        self.rejected('PERMIT_REPLAY', self.svc.execute, nonce)

    def test_D09_02_same_name_status_cannot_replace_assigned_report(self):
        self.complete()
        self.rejected('CONTROL_PLANE_PROOF_REQUIRED', self.svc.observe, self.row.id,
                      {'context': 'luojia/security', 'state': 'success'})
        self.row.active_evidence = {k: v for k, v in self.row.active_evidence.items() if k != 'sast'}
        db.session.commit()
        self.assert_closed()

    def test_D09_03_deleted_workflow_invalidates_persisted_success(self):
        self.complete()
        self.ledger.registry['profiles']['assigned-ci']['workflow_digest'] = '0' * 64
        self.assert_closed()

    def test_D09_04_repository_rule_override_does_not_replace_platform_policy(self):
        self.complete()
        self.policy['profiles']['sast']['rules_digest'] = '0' * 64
        self.rejected('STALE_POLICY', self.svc.evaluate, self.row.id)
        self.assertEqual(self.adapter.calls, 0)

    def test_D09_05_head_base_artifact_and_return_to_old_sha_do_not_revive(self):
        self.complete()
        old = copy.deepcopy(self.binding)
        old_id = self.row.id
        nonce = self.svc.issue(self.request().id)
        for mutation in ({'head_sha': 'e' * 40}, {'base_sha': 'f' * 40, 'parents': ['f' * 40]},
                         {'artifact_digest': '0' * 64}, {}):
            self.row = self.svc.register(old | mutation)
            self.assertNotEqual(self.row.id, old_id)
            self.assert_closed()
        self.rejected('STALE_CANDIDATE', self.svc.execute, nonce)

    def test_D09_06_old_proof_cannot_authorize_a_new_assignment(self):
        self.complete()
        old_report, old_proof = self.reports['ci']
        self.clock += 1
        self.ledger.registry['profiles']['assigned-ci']['input_digest'] = '0' * 64
        task_id = self.enqueue('ci')
        report, _ = self.finish(task_id)
        self.rejected('CONTROL_PLANE_PROOF_REQUIRED', native.collect_assigned,
                      self.svc, self.row.id, report, old_proof)
        self.rejected('STALE_ASSIGNMENT', native.collect_assigned,
                      self.svc, self.row.id, old_report, old_proof)
        self.assert_closed()

    def test_D09_07_cleanup_failure_cannot_be_laundered_by_later_success(self):
        self.complete()
        report, proof = self.reports['ci']
        proof.failed_cleanup()
        proof.destroyed(proof.controller, proof.observed, {'status': 'clean', 'residue': False})
        self.rejected('CLEANUP_UNCONFIRMED', native.collect_assigned,
                      self.svc, self.row.id, report, proof)
        self.assertTrue(proof.cleanup_failed)

    def test_D09_08_residue_after_cleanup_receipt_refuses_reimport(self):
        self.complete()
        report, proof = self.reports['ci']
        proof.controller.container['Name'] = '/' + proof.observed['name']
        proof.controller._inventory = lambda: ['synthetic-residue']
        self.rejected('CLEANUP_UNCONFIRMED', native.collect_assigned,
                      self.svc, self.row.id, report, proof)

    def test_D09_09_worker_revocation_burns_outstanding_permit(self):
        self.complete()
        nonce = self.svc.issue(self.request().id)
        db.session.get(Worker, 'fixed-worker').revoked = True
        db.session.commit()
        self.rejected('MERGE_NOT_CONFIRMED', self.svc.execute, nonce)
        db.session.get(Worker, 'fixed-worker').revoked = False
        db.session.commit()
        self.rejected('PERMIT_REPLAY', self.svc.execute, nonce)
        self.assertEqual(self.adapter.calls, 0)

    def test_D09_10_cross_repository_report_rejected_even_with_self_consistent_digest(self):
        self.complete()
        report = db.session.get(Report, self.reports['ci'][0])
        report.repository_id = 12
        db.session.commit()
        self.assert_closed()

    def test_D09_11_tampered_cache_report_and_completion_do_not_authorize(self):
        self.complete()
        report = db.session.get(Report, self.reports['ci'][0])
        report.content = {**report.content, 'input_digest': '0' * 64}
        report.digest = sha(report.content)
        db.session.get(Completion, report.task_id).report_digest = report.digest
        db.session.commit()
        self.assert_closed()

    def test_D09_12_expired_report_no_dependencies_is_still_closed(self):
        self.complete()
        db.session.get(Report, self.reports['sca'][0]).expires = self.clock
        db.session.commit()
        self.assert_closed()

    def test_D09_13_site_admin_has_no_implicit_review_or_report_intake(self):
        self.complete()
        self.login(7)
        payload = {'expected_candidate': self.row.id, 'version': self.row.version,
                   'reason': 'Synthetic admin bypass attempt', 'expires': self.clock + 100}
        response = self.http('/repositories/11/pulls/1/gate/approvals', 'POST', payload)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json['error']['code'], 'FORBIDDEN')
        for endpoint in ('/gate/evidence', '/gate/permits', '/gate/execute'):
            self.assertEqual(self.http(endpoint, 'POST', {}).status_code, 404)

    def test_D09_14_real_git_old_base_race_burns_both_stale_permits(self):
        git = GitFixture()
        self.addCleanup(git.close)
        self.binding.update(git.binding())
        self.row = self.svc.register(self.binding)
        self.complete()
        self.app.config['C08_ATOMIC_ADAPTER'] = git.adapter
        nonce = self.svc.issue(self.request().id)
        other = git.commit(git.base_tree, [git.base], True, 'D09 harmless concurrent base')
        git.git('update-ref', 'refs/heads/main', other, git.base)
        self.rejected('MERGE_NOT_CONFIRMED', self.svc.execute, nonce)
        self.observe(control='git_ref', expected=other, actual=git.git('rev-parse', 'refs/heads/main'))
        self.assertEqual(git.git('rev-parse', 'refs/heads/main'), other)
        git.git('update-ref', 'refs/heads/main', git.base, other)
        self.rejected('PERMIT_REPLAY', self.svc.execute, nonce)
        self.assertEqual(git.git('rev-parse', 'refs/heads/main'), git.base)

    def test_D09_15_reviewer_revoke_after_issue_cannot_be_cured_by_regrant(self):
        self.complete()
        nonce = self.svc.issue(self.request().id)
        self.revoked.add(3)
        self.rejected('MERGE_NOT_CONFIRMED', self.svc.execute, nonce)
        self.revoked.clear()
        self.rejected('PERMIT_REPLAY', self.svc.execute, nonce)
        self.assertEqual(self.adapter.calls, 0)

    def test_D09_16_reused_container_identity_cannot_satisfy_four_checks(self):
        self.configure_profiles()
        self.approve_native()
        # Deliberately repeat an old container identity with new job/lease IDs.
        # Four distinct leases/report hashes must not conceal identity reuse.
        original = assigned.FixedDaemon
        class ReusedDaemon(original):
            def __init__(self, job_id):
                super().__init__(job_id)
                self.container['Id'] = 'f' * 64
        from unittest.mock import patch
        with patch.object(assigned, 'FixedDaemon', ReusedDaemon):
            for kind in native.p.KINDS:
                report, proof = self.finish(self.enqueue(kind))
                try:
                    native.collect_assigned(self.svc, self.row.id, report, proof)
                except gate.BoundaryError as error:
                    self.assertEqual(error.code, 'RUNTIME_IDENTITY_REUSED')
                    db.session.rollback()
                    break
        self.app.config['C08_ATOMIC_ADAPTER'] = self.adapter
        self.assert_closed()
