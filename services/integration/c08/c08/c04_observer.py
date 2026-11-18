"""Private C04 bridge: preserve native bindings and never invent an assignment."""
from sqlalchemy import select,func
from c03.app import db
from c04.ledger import Task,Report,Completion,Worker,require,sha
from c04.controller import RuntimeProof
from .models import UpstreamObservation


def persisted(service, report_id):
    report = db.session.get(Report, report_id, populate_existing=True)
    require(report is not None and report.content is not None, 'NOT_FOUND', 404)
    task = db.session.get(Task, report.task_id, populate_existing=True)
    require(task is not None and task.runtime is not None and task.report_id == report.id
            and task.repository_id == report.repository_id and task.worker == report.worker,
            'BINDING_MISMATCH', 409)
    worker = db.session.get(Worker, report.worker, populate_existing=True)
    require(worker is not None and not worker.revoked and not worker.paused, 'CONTROL_PLANE_PROOF_REQUIRED', 503)
    require(report.expires > service.clock() and report.digest == sha(report.content), 'STALE_REPORT', 409)
    completion = db.session.get(Completion, task.id, populate_existing=True)
    require(completion is not None and completion.report_digest == report.digest
            and completion.lease == report.lease, 'CONTROL_PLANE_PROOF_REQUIRED', 503)
    require(report.content['binding'] == task.binding and report.content['runtime'] == task.runtime
            and task.runtime.get('binding_digest') == sha(task.binding)
            and report.content['input_digest'] == task.plan['input_digest'], 'BINDING_MISMATCH', 409)
    return task, report


def verified(service, report_id, proof):
    require(type(proof) is RuntimeProof and proof.ledger is service.app.extensions['c04'],
            'CONTROL_PLANE_PROOF_REQUIRED', 503)
    task, report = persisted(service, report_id)
    require(type(proof.observed) is dict and hasattr(proof, 'controller')
            and proof.observed.get('job_id') == task.runtime['job_id'] and proof.lease == report.lease,
            'CONTROL_PLANE_PROOF_REQUIRED', 503)
    cleanup=proof.verify(task,task.runtime)
    try:
        for identifier in proof.controller._inventory():
            actual=proof.controller._inspect(identifier)
            require(actual.get('Id')!=task.runtime['container_id'] and actual.get('Name')!='/'+proof.observed['name'],'CLEANUP_UNCONFIRMED',503)
    except Exception:require(False,'CLEANUP_UNCONFIRMED',503)
    require(cleanup.get('status')=='clean' and cleanup.get('residue') is False,'CLEANUP_UNCONFIRMED',503)
    return task,report


def collect_unassigned(service,report_id,proof):
    """No PR/base/generation is guessed for an existing fixed upstream job."""
    task,report=verified(service,report_id,proof);key=sha(['unassigned',report.id]);old=db.session.get(UpstreamObservation,key)
    if old:require(old.report_digest==report.digest,'REPORT_CONFLICT',409);return old
    require(db.session.scalar(select(func.count()).select_from(UpstreamObservation))<10000,'CAPACITY_EXCEEDED',503)
    row=UpstreamObservation(id=key,candidate=None,repository_id=task.repository_id,report_id=report.id,task_id=task.id,binding=task.binding,runtime=task.runtime,report_digest=report.digest,reason='NO_C08_ASSIGNMENT_PARTIAL_NOT_MERGE_EVIDENCE')
    db.session.add(row);db.session.commit();return row


def collect(service,candidate_id,report_id,proof):
    task,report=verified(service,report_id,proof);candidate=service.lock(candidate_id)
    require(task.repository_id==candidate.binding['repository_id'] and task.binding['head_sha']==candidate.binding['head_sha'] and task.binding['candidate_tree_oid']==candidate.binding['candidate_tree_oid'],'BINDING_MISMATCH',409)
    key=sha([candidate.id,report.id]);old=db.session.get(UpstreamObservation,key)
    if old:require(old.report_digest==report.digest,'REPORT_CONFLICT',409);return old
    row=UpstreamObservation(id=key,candidate=candidate.id,repository_id=task.repository_id,report_id=report.id,task_id=task.id,binding=task.binding,runtime=task.runtime,report_digest=report.digest,reason='C04_PARTIAL_NOT_FULL_C08_CANDIDATE_EVIDENCE')
    db.session.add(row);service.touch(candidate,candidate.version);service.audit(candidate,'controller','c04-observed-not-eligible',{'report_digest':report.digest,'task_id':task.id});db.session.commit();return row
