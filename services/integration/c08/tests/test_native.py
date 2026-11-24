"""Real C04 ledger and C08 integration with fixed identity and daemon doubles."""

from c03.app import db
from c04.adapters import from_b05, from_d08, native_digest
from c04.controller import RuntimeProof
from c04.ledger import Revision, Task, Worker, sha
from c08 import gitea_observer, native
from c08.models import Evidence
from datetime import datetime, timezone

from git_fixture import GitFixture
from test_gate import Fixture


class FixedDaemon:
    def __init__(self, job_id):
        self.record = {'environment_id': 'fixed-environment', 'job_id': job_id, 'name': job_id}
        self.container = {
            'Id': sha(['synthetic-container', job_id]),
            'HostConfig': {'ReadonlyRootfs': True, 'Privileged': False, 'NetworkMode': 'none', 'Binds': []},
            'Config': {'User': '65532:65532'},
        }

    def _owned(self, _):
        return self.record

    def _inspect(self, _):
        return self.container

    def _inventory(self):
        return []


class AssignedEvidenceTests(Fixture):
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

    def get(self, path):
        self.assertEqual(path, '/repos/fixed/harmless/pulls/1')
        binding = self.row.binding
        return {
            'number': binding['pr_number'],
            'user': {'id': binding['author_id']},
            'state': self.pr_state,
            'draft': False,
            'merged': self.pr_state == 'closed',
            'merge_commit_sha': binding['candidate_oid'] if self.pr_state == 'closed' else None,
            'head': {'repo_id': 11, 'ref': binding['head_ref'].removeprefix('refs/heads/'), 'sha': binding['head_sha']},
            'base': {'repo_id': 11, 'ref': binding['target_ref'].removeprefix('refs/heads/'),
                     'sha': binding['candidate_oid'] if self.pr_state == 'closed' else binding['base_sha']},
        }

    def resolve_fixed_candidate(self, repo, grant_id=None, requested=None):
        candidate = self.row.binding
        binding = {field: candidate[field] for field in native.CANDIDATE_FIELDS}
        self.assertEqual(repo, binding['repository_id'])
        if requested is not None:
            self.assertEqual(requested, binding['head_sha'])
        return {**binding, 'policy_digest': 'sha256:' + sha(self.ledger.registry['profiles'])}

    def configure_profiles(self):
        self.ledger.registry['profiles'] = {
            'assigned-' + kind: {
                'kind': kind,
                'input_digest': 'e' * 64,
                **{field: profile[field] for field in native.PROFILE_FIELDS},
                'full_intelligence_verified': True,
                'c08_assignment': {
                    'version': 'c08-c04-v1',
                    'candidate': self.row.id,
                    'producer': profile['producer'],
                    'worker_fingerprint': self.fingerprint,
                    'intelligence': {
                        name: {'digest': digest, 'updated': 900, 'expires': 2000}
                        for name, digest in self.policy['intelligence'].items()
                    } if kind == 'sca' else {},
                },
            }
            for kind, profile in self.policy['profiles'].items()
        }

    def enqueue(self, kind, *, assign=True):
        if assign:
            return native.dispatch(self.svc, self.row.id, kind, 'assigned-' + kind).id
        task = self.ledger.enqueue(11, self.resolve_fixed_candidate(11), 'assigned-' + kind, kind)
        db.session.commit()
        return task.id

    def finish(self, task_id, *, complete=True, native_report=None, job_id=None):
        task = self.ledger.claim(self.fingerprint)
        self.assertEqual(task.id, task_id)
        lease = self.ledger.lease(task)
        proof = RuntimeProof(self.ledger, task_id, lease)
        daemon = FixedDaemon(job_id or 'fixed-' + task.id)
        proof.bind(daemon, daemon.record, daemon.container)
        proof.destroyed(daemon, daemon.record, {'status': 'clean', 'residue': False})
        if native_report is not None:
            content = native_report(task, proof)
            report, duplicate = self.ledger.result(self.fingerprint, task_id, lease, content)
            self.assertFalse(duplicate)
            return report.id, proof
        content = {
            'execution': 'succeeded',
            'cleanup': 'confirmed',
            'coverage': 'complete' if complete else 'partial',
            'verdict': 'pass' if complete else 'unknown',
            'binding': task.binding,
            'runtime': task.runtime,
            'input_digest': task.plan['input_digest'],
            'findings': [],
            'intelligence': [
                {
                    'kind': name,
                    'status': 'unavailable' if task.kind in ('ci', 'secret') else 'fresh',
                    'updated_at': 0 if task.kind in ('ci', 'secret') else 900,
                }
                for name in self.policy['intelligence']
            ],
        }
        self.ledger.attach_completion(task_id, lease, content)
        report, duplicate = self.ledger.result(self.fingerprint, task_id, lease, content)
        self.assertFalse(duplicate)
        return report.id, proof

    def approve_native(self):
        self.login(3)
        self.svc.approve(3, self.row.id, self.row.version, 'Reviewed exact candidate', 1800, grant_id='grant-3')

    def test_four_assigned_checks_cover_one_candidate_without_enabling_platform_merge(self):
        self.configure_profiles()
        self.approve_native()
        self.app.config['TESTING'] = False
        for kind in self.policy['profiles']:
            report_id, proof = self.finish(self.enqueue(kind))
            evidence = native.collect_assigned(self.svc, self.row.id, report_id, proof)
            duplicate = native.collect_assigned(self.svc, self.row.id, report_id, proof)
            self.assertEqual(evidence.id, duplicate.id)
        decision = self.svc.evaluate(self.row.id)
        self.assertTrue(decision['evidence_ready'])
        self.assertFalse(decision['merge_ready'])
        self.assertEqual(decision['reasons'], ['ATOMIC_PLATFORM_CONTROL_UNAVAILABLE'])

        worker = db.session.get(Worker, 'fixed-worker')
        worker.revoked = True
        db.session.commit()
        result = self.svc.evaluate(self.row.id)
        self.assertFalse(result['evidence_ready'])
        self.assertIn('ci:CONTROL_PLANE_PROOF_REQUIRED', result['reasons'])

    def test_assigned_reports_and_approval_feed_real_local_git_transaction(self):
        git = GitFixture()
        self.addCleanup(git.close)
        self.row = self.svc.register(self.binding | git.binding())
        self.configure_profiles()
        self.approve_native()
        for kind in self.policy['profiles']:
            report_id, proof = self.finish(self.enqueue(kind))
            native.collect_assigned(self.svc, self.row.id, report_id, proof)
        self.app.config['C08_ATOMIC_ADAPTER'] = git.adapter
        request = self.request()
        nonce = self.svc.issue(request.id)
        self.assertEqual(self.svc.execute(nonce)['new_oid'], git.candidate)
        self.assertEqual(git.git('rev-parse', 'refs/heads/main'), git.candidate)
        self.rejected('PERMIT_REPLAY', self.svc.execute, nonce)

    def test_partial_result_and_missing_assignment_stay_out_of_gate(self):
        self.configure_profiles()
        unassigned = self.enqueue('ci', assign=False)
        self.assertIsNone(self.ledger.claim(self.fingerprint))
        self.assertEqual(db.session.get(Task, unassigned).status, 'cancelled')
        report_id, proof = self.finish(self.enqueue('sast'), complete=False)
        self.rejected('CHECK_INCOMPLETE', native.collect_assigned, self.svc, self.row.id, report_id, proof)
        self.assertEqual(db.session.query(Evidence).count(), 0)

    def test_policy_and_candidate_changes_invalidate_existing_report(self):
        self.configure_profiles()
        report_id, proof = self.finish(self.enqueue('ci'))
        native.collect_assigned(self.svc, self.row.id, report_id, proof)
        self.row = self.svc.register(self.binding | {'artifact_digest': 'f' * 64})
        self.rejected('STALE_ASSIGNMENT', native.collect_assigned, self.svc, self.row.id, report_id, proof)
        self.assertIn('ci:MISSING', self.svc.evaluate(self.row.id)['reasons'])

    def test_assignment_rotation_rejects_previous_report(self):
        self.configure_profiles()
        task_id = self.enqueue('ci')
        report_id, proof = self.finish(task_id)
        native.collect_assigned(self.svc, self.row.id, report_id, proof)

        self.clock += 1
        profile = self.ledger.registry['profiles']['assigned-ci']
        self.ledger.registry['profiles']['assigned-ci'] = {**profile, 'input_digest': 'f' * 64}
        replacement = self.enqueue('ci')
        self.assertNotEqual(task_id, replacement)
        self.assertIn('ci:MISSING', self.svc.evaluate(self.row.id)['reasons'])
        self.rejected('STALE_ASSIGNMENT', native.collect_assigned, self.svc, self.row.id, report_id, proof)
        new_report_id, new_proof = self.finish(replacement)
        evidence = native.collect_assigned(self.svc, self.row.id, new_report_id, new_proof)
        self.assertEqual(evidence.task_id, replacement)

    def test_current_gitea_state_required_and_readback_checks_exact_commit(self):
        self.configure_profiles()
        report_id, proof = self.finish(self.enqueue('ci'))
        native.collect_assigned(self.svc, self.row.id, report_id, proof)
        self.pr_state = 'closed'
        self.assertIn('ci:STALE_CANDIDATE', self.svc.evaluate(self.row.id)['reasons'])
        gitea_observer.verify_merged(self, self.row.binding, self.policy)
        self.rejected('MERGE_NOT_CONFIRMED', gitea_observer.verify_merged, self,
                      self.row.binding | {'candidate_oid': 'f' * 40}, self.policy)

    def test_request_read_reports_merge_only_after_gitea_confirmation(self):
        self.seed()
        request = self.request()
        path = '/merge-requests/' + request.id
        self.assertFalse(self.http(path).json['platform_merged'])
        adapter = gitea_observer.GiteaMergeComponent(
            self.adapter, self, self.policy, lambda _: setattr(self, 'pr_state', 'closed'), lambda: None,
        )
        self.app.config['C08_ATOMIC_ADAPTER'] = adapter
        self.svc.execute(self.svc.issue(request.id))
        result = self.http(path).json
        self.assertEqual(result['state'], 'merged')
        self.assertEqual(result['scope'], gitea_observer.GiteaMergeComponent.scope)
        self.assertTrue(result['platform_merged'])

    def test_assigned_profile_is_private_and_pinned_to_a_single_worker(self):
        self.configure_profiles()
        self.rejected(
            'PRIVATE_ASSIGNMENT_REQUIRED', self.ledger.enqueue, 11,
            self.resolve_fixed_candidate(11), 'assigned-ci', 'ci', 'browser-grant', 2,
        )
        other = Worker(id='other-worker', fingerprint='e' * 64, profiles=['assigned-ci'])
        db.session.add(other)
        db.session.commit()
        task_id = self.enqueue('ci')
        self.assertIsNone(self.ledger.claim(other.fingerprint))
        self.assertEqual(self.ledger.claim(self.fingerprint).id, task_id)

    def test_dispatch_failure_rolls_back_the_new_task(self):
        self.configure_profiles()
        self.pr_state = 'closed'
        self.rejected('STALE_CANDIDATE', native.dispatch, self.svc, self.row.id, 'ci', 'assigned-ci')
        self.assertEqual(db.session.query(Task).count(), 0)

    def test_pr_state_is_rechecked_after_dispatch_before_claim(self):
        self.configure_profiles()
        task_id = self.enqueue('ci')
        self.pr_state = 'closed'
        self.assertIsNone(self.ledger.claim(self.fingerprint))
        self.assertEqual(db.session.get(Task, task_id).status, 'cancelled')

    def test_operator_command_dispatches_pinned_check(self):
        self.configure_profiles()
        result = self.app.test_cli_runner().invoke(args=['dispatch-c08', self.row.id, 'ci', 'assigned-ci'])
        self.assertEqual(result.exit_code, 0)
        task = self.ledger.claim(self.fingerprint)
        self.assertEqual(result.output.strip(), task.id)

    def test_b05_ci_checks_exact_signed_candidate_commit(self):
        self.configure_profiles()
        profile = self.ledger.registry['profiles']['assigned-ci']
        binding = {
            'repository': {'id': 11},
            'head_sha': self.row.binding['candidate_oid'],
            'fork': False,
            'workflow_sha256': profile['workflow_digest'],
            'lock_sha256': profile['config_digest'],
        }
        profile['b05_binding_digest'] = native_digest(binding)

        def native_report(task, proof):
            return from_b05(task, proof.receipt, {
                'version': 'tb05-actions-report-v1',
                'task_id': 123,
                'binding': binding,
                'environment_id': proof.observed['environment_id'],
                'execution': {'status': 'succeeded', 'exit_code': 0},
                'policy_status': 'pass',
            }, proof)

        report_id, proof = self.finish(self.enqueue('ci'), native_report=native_report, job_id='actions-123')
        self.assertEqual(native.collect_assigned(self.svc, self.row.id, report_id, proof).kind, 'ci')

    def test_d08_complete_native_result_includes_all_candidate_history_roots(self):
        self.configure_profiles()
        profile = self.ledger.registry['profiles']['assigned-secret']
        roots = sorted(self.row.binding[key] for key in ('head_sha', 'base_sha', 'candidate_oid'))
        for key in ('binding_digest', 'profile_digest', 'snapshot_digest', 'updates_digest'):
            profile['d08_' + key] = 'a' * 64
        profile['d08_roots'] = roots
        profile['d08_covered_objects'] = roots

        def native_report(task, proof):
            def utc(value):
                return datetime.fromtimestamp(value, timezone.utc).isoformat()
            report = {
                'version': 'd08-secret-report-v1', 'status': 'succeeded',
                'coverage': 'complete', 'scope': 'specified_refs_reachable_history_only',
                'verdict': 'pass', 'error_code': None, 'findings': [],
                'cleanup': 'NOT_VERIFIED_BY_ADAPTER', 'authorization': 'NOT_A_PERMIT',
                'roots': roots, 'covered_objects': roots,
                'created_at': utc(self.clock), 'expires_at': utc(self.clock + 3600),
                **{field: profile['d08_' + field] for field in
                   ('binding_digest', 'profile_digest', 'snapshot_digest', 'updates_digest')},
            }
            report['result_digest'] = native_digest(report)
            envelope = {'version': 'd08-worker-envelope-v1',
                        'packet_sha256': profile['input_digest'], 'report': report}
            outcome = {'report': envelope, 'environment_id': proof.observed['environment_id'],
                       'execution': {'status': 'succeeded', 'exit_code': 0}}
            return from_d08(task, proof.receipt, outcome, proof, self.clock)

        report_id, proof = self.finish(self.enqueue('secret'), native_report=native_report)
        self.assertEqual(native.collect_assigned(self.svc, self.row.id, report_id, proof).kind, 'secret')
