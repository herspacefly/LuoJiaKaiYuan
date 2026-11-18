"""Controller-only B05/D08 adapters; these never create gate/merge permits."""
import hashlib
import json
from datetime import datetime,timezone
from .ledger import require, sha


def native_digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()


def from_b05_d08(*args,**kwargs):
    # A CI cleanup receipt cannot attest a different scanner container.
    require(False,'CONTROL_PLANE_PROOF_REQUIRED',503)


def _base_report(task,receipt,execution,cleanup,findings):
    status=execution.get('status')
    if status not in ['succeeded','failed','cancelled','timed_out']:status='failed'
    if status=='succeeded' and (type(execution.get('exit_code')) is not int or execution['exit_code']!=0):status='failed'
    clean='confirmed' if cleanup.get('status')=='clean' and cleanup.get('residue') is False else 'failed' if cleanup.get('status')=='failed' else 'unknown'
    return {'binding':task.binding,'runtime':receipt,'execution':status,'cleanup':clean,
            'coverage':'partial','verdict':'block' if findings else 'unknown',
            'intelligence':[{'kind':k,'status':'unavailable','updated_at':0} for k in ['vulnerability','malicious_package']],
            'input_digest':task.plan['input_digest'],'findings':findings}


def _candidate(proof, task, kind):
    candidate = proof.ledger.gate_candidate(task)
    if candidate is not None:
        require(task.kind == kind, 'BINDING_MISMATCH', 409)
    return candidate


def from_b05(task,receipt,ci,proof):
    cleanup=proof.verify(task,receipt)
    require(type(ci) is dict and ci.get('version')=='tb05-actions-report-v1','INVALID_REPORT',422)
    binding=ci.get('binding')
    require(type(ci.get('task_id')) is int and ci['task_id']>0 and receipt['job_id']=='actions-'+str(ci['task_id']),'BINDING_MISMATCH',409)
    require(type(binding) is dict and task.plan.get('b05_binding_digest') is not None and native_digest(binding)==task.plan['b05_binding_digest'],'BINDING_MISMATCH',409)
    candidate = _candidate(proof, task, 'ci')
    expected_commit = candidate['candidate_oid'] if candidate is not None else task.binding['head_sha']
    require(binding.get('repository',{}).get('id')==task.repository_id and binding.get('head_sha')==expected_commit
            and binding.get('fork') is False and binding.get('workflow_sha256')==task.plan['workflow_digest']
            and binding.get('lock_sha256')==task.plan['config_digest'],'BINDING_MISMATCH',409)
    require(ci.get('environment_id')==proof.observed['environment_id'],'BINDING_MISMATCH',409)
    # CI text cannot override daemon-observed cleanup or the separate D08 job.
    report=_base_report(task,receipt,ci.get('execution',{}),cleanup,[])
    if (candidate is not None and ci.get('policy_status') == 'pass'
            and report['execution'] == 'succeeded' and report['cleanup'] == 'confirmed'):
        report.update(coverage='complete', verdict='pass')
    proof.ledger.attach_completion(task.id,proof.lease,report)
    return report


def from_d08(task,receipt,outcome,proof,stamp):
    cleanup=proof.verify(task,receipt)
    require(outcome.get('environment_id')==proof.observed['environment_id'],'BINDING_MISMATCH',409)
    envelope=outcome.get('report')
    if envelope is None:
        require(outcome.get('execution',{}).get('status') in ['failed','cancelled','timed_out'],'INVALID_REPORT',422)
        report=_base_report(task,receipt,outcome['execution'],cleanup,[])
        proof.ledger.attach_completion(task.id,proof.lease,report)
        return report
    require(type(envelope) is dict and envelope.get('version')=='d08-worker-envelope-v1','INVALID_REPORT',422)
    require(envelope.get('packet_sha256')==task.plan['input_digest'],'BINDING_MISMATCH',409)
    secret=envelope.get('report');require(type(secret) is dict and secret.get('version')=='d08-secret-report-v1','INVALID_REPORT',422)
    candidate = _candidate(proof, task, 'secret')
    require(secret.get('result_digest')==native_digest({k:v for k,v in secret.items() if k!='result_digest'}),'INVALID_REPORT',422)
    for field in ['binding_digest','profile_digest','snapshot_digest','updates_digest']:
        require(task.plan.get('d08_'+field) is not None and secret.get(field)==task.plan['d08_'+field],'BINDING_MISMATCH',409)
    require(secret.get('roots')==task.plan.get('d08_roots') and task.binding['head_sha'] in secret['roots']
            and secret.get('covered_objects')==task.plan.get('d08_covered_objects'),'BINDING_MISMATCH',409)
    require(secret.get('cleanup')=='NOT_VERIFIED_BY_ADAPTER' and secret.get('authorization')=='NOT_A_PERMIT','INVALID_REPORT',422)
    if candidate is not None:
        roots = {candidate[field] for field in ('head_sha', 'base_sha', 'candidate_oid')}
        objects = secret['covered_objects']
        require(type(secret['roots']) is list and set(secret['roots']) == roots
                and type(objects) is list and roots.issubset(objects)
                and secret.get('scope') == 'specified_refs_reachable_history_only',
                'CANDIDATE_HISTORY_INCOMPLETE', 409)
    try:
        created=datetime.fromisoformat(secret['created_at']);expires=datetime.fromisoformat(secret['expires_at'])
        require(created.utcoffset() is not None and expires.utcoffset() is not None and created.timestamp()<=stamp<expires.timestamp()<=created.timestamp()+86400,'STALE_REPORT',409)
    except (KeyError,ValueError,TypeError):require(False,'INVALID_REPORT',422)
    rows=secret.get('findings');require(type(rows) is list and len(rows)<=1000,'INVALID_REPORT',422)
    findings=[]
    for row in rows:
        require(type(row) is dict and row.get('object_oid') in secret['covered_objects']
                and row.get('fingerprint')==native_digest({k:v for k,v in row.items() if k!='fingerprint'}),'INVALID_REPORT',422)
        findings.append({'rule_id':row['rule_id'],'path_digest':sha(row['path_sha256']),'fingerprint':row['fingerprint'],'severity':row['severity']})
    execution=outcome.get('execution',{})
    if secret.get('status')!='succeeded':execution={'status':'failed'}
    report=_base_report(task,receipt,execution,cleanup,findings)
    if (candidate is not None and secret.get('coverage') == 'complete'
            and secret.get('verdict') == 'pass' and secret.get('error_code') is None
            and report['execution'] == 'succeeded' and report['cleanup'] == 'confirmed' and not findings):
        # C08 starts its validity window at task creation. Do not extend a
        # producer's shorter source-authority window.
        policy = proof.ledger.app.extensions['c08'].policy
        expires_at = task.created + min(policy['report_max_age'], policy['profiles']['secret']['max_age'])
        require(expires_at <= expires.timestamp(), 'STALE_REPORT', 409)
        report.update(coverage='complete', verdict='pass')
    proof.ledger.attach_completion(task.id,proof.lease,report)
    return report
