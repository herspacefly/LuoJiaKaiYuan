"""Controller-only B05/D08 adapters; these never create gate/merge permits."""
import hashlib
import json
from datetime import datetime,timezone
from .ledger import require, sha


def native_digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()


def from_b05_d08(task,receipt,ci,secret,stamp):
    require(type(ci) is dict and ci.get('version')=='tb05-actions-report-v1','INVALID_REPORT',422)
    require(receipt==task.runtime and receipt.get('binding_digest')==sha(task.binding),'BINDING_MISMATCH',409)
    require(type(ci.get('task_id')) is int and ci['task_id']>0 and receipt['job_id']=='actions-'+str(ci['task_id']),'BINDING_MISMATCH',409)
    binding=ci.get('binding')
    require(task.plan.get('b05_binding_digest') is not None and native_digest(binding)==task.plan['b05_binding_digest'],'BINDING_MISMATCH',409)
    require(type(binding) is dict and binding.get('repository',{}).get('id')==task.repository_id
            and binding.get('head_sha')==task.binding['head_sha'] and binding.get('fork') is False
            and binding.get('workflow_sha256')==task.plan['workflow_digest']
            and binding.get('lock_sha256')==task.plan['config_digest'],'BINDING_MISMATCH',409)
    require(type(secret) is dict and secret.get('version')=='d08-secret-report-v1','INVALID_REPORT',422)
    require(secret.get('result_digest')==native_digest({k:v for k,v in secret.items() if k!='result_digest'}),'INVALID_REPORT',422)
    require(secret.get('binding_digest')==task.plan.get('d08_binding_digest') and task.plan.get('d08_binding_digest') is not None
            and secret.get('profile_digest')==task.plan.get('d08_profile_digest'),'BINDING_MISMATCH',409)
    try:
        created=datetime.fromisoformat(secret['created_at']);expires=datetime.fromisoformat(secret['expires_at'])
        require(created.utcoffset() is not None and expires.utcoffset() is not None and created.timestamp()<=stamp<expires.timestamp()<=created.timestamp()+86400,'STALE_REPORT',409)
    except (KeyError,ValueError,TypeError):
        require(False,'INVALID_REPORT',422)
    require(secret.get('snapshot_digest')==task.plan.get('d08_snapshot_digest') and task.plan.get('d08_snapshot_digest') is not None,'BINDING_MISMATCH',409)
    execution=ci.get('execution',{});cleanup=ci.get('cleanup',{})
    succeeded=execution.get('status')=='succeeded' and type(execution.get('exit_code')) is int and execution['exit_code']==0
    clean=cleanup.get('status')=='clean' and cleanup.get('residue') is False
    rows=secret.get('findings',[])
    require(type(rows) is list and len(rows)<=1000,'INVALID_REPORT',422)
    findings=[{'rule_id':r['rule_id'],'path_digest':sha(r.get('path_sha256',[])),
               'fingerprint':r['fingerprint'],'severity':r['severity']} for r in rows]
    return {'binding':task.binding,'runtime':receipt,
            'execution':'succeeded' if succeeded and secret.get('status')=='succeeded' else 'failed',
            'cleanup':'confirmed' if clean else 'failed' if cleanup.get('status')=='failed' else 'unknown',
            'coverage':'partial','verdict':'block' if findings else 'unknown',
            'intelligence':[{'kind':k,'status':'unavailable','updated_at':0} for k in ['vulnerability','malicious_package']],
            'input_digest':task.plan['input_digest'],'findings':findings}
