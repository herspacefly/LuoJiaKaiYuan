"""Private C04 assignment and evidence import. Browser and worker APIs cannot call it."""
from sqlalchemy import select

from c03.app import db
from c04.ledger import Ledger, Task, Worker, require, sha

from . import gitea_observer, protocol as p
from .c04_observer import persisted, verified
from .models import Candidate, NativeAssignment, Slot

PROVENANCE = 'c04-assigned'
PROFILE_FIELDS = ('config_digest', 'tool_digest', 'rules_digest', 'workflow_digest')
CANDIDATE_FIELDS = ('instance_id', 'repository_id', 'pr_number', 'head_sha', 'base_sha', 'candidate_tree_oid')


def _assignment_id(candidate_id, kind):
    return sha([candidate_id, kind])


def _c04_binding(ledger, row):
    require(row.binding['instance_id'] == ledger.registry['instance_id'], 'BINDING_MISMATCH', 409)
    binding = {field: row.binding[field] for field in CANDIDATE_FIELDS}
    binding['policy_digest'] = 'sha256:' + sha(ledger.registry['profiles'])
    return binding


class AssignedLedger(Ledger):
    """Use the private PR binding throughout the ordinary C04 worker lifecycle."""

    def enqueue(self, repo, binding, profile, kind, grant_id=None, actor_id=None):
        plan = self.profile(profile, kind)
        if 'c08_assignment' in plan:
            require(grant_id is None and actor_id is None and binding.get('pr_number') is not None,
                    'PRIVATE_ASSIGNMENT_REQUIRED', 403)
        return super().enqueue(repo, binding, profile, kind, grant_id, actor_id)

    def can_claim(self, worker, task):
        manifest = task.plan.get('c08_assignment')
        return super().can_claim(worker, task) and (
            'c08_assignment' not in task.plan
            or (type(manifest) is dict and manifest.get('worker_fingerprint') == worker.fingerprint)
        )

    def current_binding(self, task):
        if 'c08_assignment' not in task.plan:
            return super().current_binding(task)
        self.gate_candidate(task)

    def gate_candidate(self, task):
        if 'c08_assignment' not in task.plan:
            return None

        service = self.app.extensions['c08']
        assignment = db.session.scalar(
            select(NativeAssignment).where(NativeAssignment.task_id == task.id)
            .execution_options(populate_existing=True)
        )
        require(assignment is not None and assignment.plan_digest == sha(task.plan)
                and task.grant_id is None and task.actor_id is None, 'STALE_ASSIGNMENT', 409)
        row = db.session.get(Candidate, assignment.candidate, populate_existing=True)
        require(row is not None, 'STALE_ASSIGNMENT', 409)
        # C04 already locks the Task on claim. Use read-only candidate lookups to
        # avoid reversing the lock order used by assignment (slot, then Task).
        slot = db.session.get(Slot, service.slot_key(row.binding), populate_existing=True)
        require(slot is not None and slot.current == row.id, 'STALE_CANDIDATE', 409)
        policy = service.policy
        p.binding(row.binding, policy)
        manifest = _task_manifest(service, row, task, policy)
        if task.worker is not None:
            worker = db.session.get(Worker, task.worker, populate_existing=True)
            require(worker is not None and not worker.revoked and not worker.paused
                    and worker.fingerprint == manifest['worker_fingerprint']
                    and task.profile in worker.profiles, 'CONTROL_PLANE_PROOF_REQUIRED', 403)
        verify_current_pull(service, row, policy)
        return row.binding

    def validate_clean_sources(self, task, report):
        if task.kind in ('ci', 'secret') and self.gate_candidate(task) is not None:
            # These checks do not query vulnerability or malicious-package feeds.
            # C08 still requires both snapshots on the distinct SCA task.
            require(all(i['status'] == 'unavailable' and i['updated_at'] == 0
                        for i in report['intelligence']), 'INVALID_REPORT', 422)
            return
        super().validate_clean_sources(task, report)


def dispatch(service, candidate_id, kind, profile):
    """Queue and assign one operator-pinned check without exposing an intake route."""
    try:
        row = service.lock(candidate_id)
        ledger = service.app.extensions['c04']
        task = ledger.enqueue(row.binding['repository_id'], _c04_binding(ledger, row), profile, kind)
        assign(service, row.id, task.id)
        return task
    except Exception:
        db.session.rollback()
        raise


def _task_manifest(service, row, task, policy):
    kind = task.kind
    require(kind in p.KINDS, 'INVALID_ASSIGNMENT', 422)
    ledger = service.app.extensions['c04']
    require(task.plan == ledger.profile(task.profile, kind), 'STALE_PROFILE', 409)
    require(task.repository_id == row.binding['repository_id']
            and sha(task.binding) == sha(_c04_binding(ledger, row)),
            'BINDING_MISMATCH', 409)
    manifest = task.plan.get('c08_assignment')
    expected_fields = {'version', 'candidate', 'producer', 'worker_fingerprint', 'intelligence'}
    require(type(manifest) is dict and set(manifest) == expected_fields
            and manifest['version'] == 'c08-c04-v1', 'INVALID_ASSIGNMENT', 422)
    profile = policy['profiles'][kind]
    require(manifest['candidate'] == row.id and manifest['producer'] == profile['producer']
            and p.hex64(manifest['worker_fingerprint']), 'BINDING_MISMATCH', 409)
    require(all(task.plan.get(field) == profile[field] for field in PROFILE_FIELDS), 'STALE_PROFILE', 409)
    snapshots = manifest['intelligence']
    require(type(snapshots) is dict and set(snapshots) == (set(policy['intelligence']) if kind == 'sca' else set()),
            'INVALID_ASSIGNMENT', 422)
    for name, snapshot in snapshots.items():
        require(type(snapshot) is dict and set(snapshot) == {'digest', 'updated', 'expires'}
                and snapshot['digest'] == policy['intelligence'][name]
                and type(snapshot['updated']) is int and type(snapshot['expires']) is int
                and 0 <= snapshot['updated'] <= task.created < snapshot['expires'] <= snapshot['updated'] + 86400,
                'STALE_INTELLIGENCE', 409)
    return manifest


def verify_current_pull(service, row, policy):
    ledger = service.app.extensions['c04']
    client = ledger.actor_client(None, row.binding['repository_id'])
    gitea_observer.verify_open(client, row.binding, policy)


def assign(service, candidate_id, task_id):
    """Persist the trusted task binding before dispatch. Rotation invalidates old results."""
    try:
        row = service.lock(candidate_id)
        policy = service.policy
        p.binding(row.binding, policy)
        service.verify_audit(row)
        verify_current_pull(service, row, policy)
        task = db.session.scalar(
            select(Task).where(Task.id == task_id).with_for_update().execution_options(populate_existing=True)
        )
        require(task is not None, 'NOT_FOUND', 404)
        _task_manifest(service, row, task, policy)
        identifier = _assignment_id(row.id, task.kind)
        assignment = db.session.get(NativeAssignment, identifier)
        plan_digest = sha(task.plan)
        if assignment is not None and assignment.task_id == task.id:
            require(assignment.plan_digest == plan_digest, 'STALE_PROFILE', 409)
            db.session.commit()
            return assignment
        require(task.status == 'queued' and task.worker is None and task.runtime is None
                and task.deadline > service.clock(), 'TASK_ALREADY_DISPATCHED', 409)
        if assignment is None:
            assignment = NativeAssignment(id=identifier, candidate=row.id, kind=task.kind)
            db.session.add(assignment)
        else:
            require(task.created > assignment.task_created, 'STALE_ASSIGNMENT', 409)
        assignment.task_id = task.id
        assignment.task_created = task.created
        assignment.plan_digest = plan_digest
        service.touch(row, row.version)
        row.active_evidence = {kind: key for kind, key in row.active_evidence.items() if kind != task.kind}
        service.audit(row, 'controller', 'native-task-assigned', {
            'kind': task.kind, 'task_id': task.id, 'plan_digest': plan_digest,
        })
        db.session.commit()
        return assignment
    except Exception:
        db.session.rollback()
        raise


def _normalized(service, row, task, report, policy):
    assignment = db.session.get(NativeAssignment, _assignment_id(row.id, task.kind), populate_existing=True)
    require(assignment is not None and assignment.task_id == task.id
            and assignment.plan_digest == sha(task.plan), 'STALE_ASSIGNMENT', 409)
    manifest = _task_manifest(service, row, task, policy)
    worker = db.session.get(Worker, report.worker, populate_existing=True)
    require(worker is not None and not worker.revoked and not worker.paused
            and worker.fingerprint == manifest['worker_fingerprint'] and task.profile in worker.profiles,
            'CONTROL_PLANE_PROOF_REQUIRED', 503)
    require(all(task.runtime.get(field) == task.plan[field] for field in PROFILE_FIELDS),
            'BINDING_MISMATCH', 409)
    # A new assignment must use a fresh container even when bindings and all
    # report hashes are valid. Recheck at use time as well as on admission.
    reused = db.session.scalar(select(Task.id).where(
        Task.id != task.id,
        Task.runtime['container_id'].as_string() == task.runtime['container_id'],
    ).limit(1))
    require(reused is None, 'RUNTIME_IDENTITY_REUSED', 409)
    content = report.content
    require(task.status == 'succeeded' and content['execution'] == 'succeeded'
            and content['cleanup'] == 'confirmed' and content['coverage'] == 'complete',
            'CHECK_INCOMPLETE', 403)
    require(content['verdict'] == 'pass' and content['findings'] == [], 'NATIVE_REPORT_NOT_CLEAN', 403)
    profile = policy['profiles'][task.kind]
    intelligence = []
    if task.kind == 'sca':
        actual = {item['kind']: item for item in content['intelligence']}
        for kind, snapshot in sorted(manifest['intelligence'].items()):
            require(actual.get(kind) == {'kind': kind, 'status': 'fresh', 'updated_at': snapshot['updated']},
                    'INTELLIGENCE_UNAVAILABLE', 503)
            intelligence.append({'kind': kind, **snapshot, 'status': 'fresh'})
    return {
        'kind': task.kind,
        'binding_digest': row.id,
        'producer': manifest['producer'],
        'task_id': task.id,
        'runtime': {'job_id': task.runtime['job_id'], 'container_id': task.runtime['container_id'],
                    'binding_digest': row.id},
        'execution': content['execution'],
        'cleanup': content['cleanup'],
        'coverage': content['coverage'],
        'verdict': content['verdict'],
        'created': task.created,
        'expires': min(report.expires, task.created + min(policy['report_max_age'], profile['max_age'])),
        'profile': {field: task.plan[field] for field in PROFILE_FIELDS},
        'intelligence': intelligence,
        'findings': [],
        'native_digest': report.digest,
    }


def collect_assigned(service, candidate_id, report_id, proof):
    """Require original controller cleanup proof before admission to the evidence ledger."""
    try:
        row = service.lock(candidate_id)
        policy = service.policy
        p.binding(row.binding, policy)
        verify_current_pull(service, row, policy)
        task, report = verified(service, report_id, proof)
        data = _normalized(service, row, task, report, policy)
        return service._record_observation(row, p.Observation(data, PROVENANCE), policy)
    except Exception:
        db.session.rollback()
        raise


def revalidate(service, row, entry, policy):
    """Validate the original persisted report and its still-current assignment at use time."""
    task = db.session.get(Task, entry.task_id, populate_existing=True)
    require(task is not None and task.report_id is not None, 'NOT_FOUND', 404)
    report_task, report = persisted(service, task.report_id)
    require(report_task.id == task.id and _normalized(service, row, task, report, policy) == entry.content,
            'REPORT_INTEGRITY', 503)
