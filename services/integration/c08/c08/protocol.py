"""C08 immutable candidate and trusted observation validation.

C04 reports are not merge permits. Fixture observations are accepted only by an
explicit TESTING application and retain their synthetic provenance in storage.
"""
import re
from dataclasses import dataclass
from c04.ledger import sha,require

KINDS=('secret','sast','sca','ci')
BINDING={'instance_id','repository_id','pr_number','author_id','author_person','target_ref','head_ref','head_sha','base_sha','candidate_oid','candidate_tree_oid','parents','policy_digest','artifact_digest','critical','generation'}
HEX64=re.compile('[0-9a-f]{64}')
OID=re.compile('[0-9a-f]{40}')

def hex64(value):return type(value) is str and HEX64.fullmatch(value) is not None

def oid(value):return type(value) is str and OID.fullmatch(value) is not None and value!='0'*40

def ref(value):
    return type(value) is str and re.fullmatch(r'refs/heads/[A-Za-z0-9_][A-Za-z0-9_./-]{0,150}',value) and not any(x in value for x in ['..','//','@{']) and not value.endswith(('/','.','.lock'))

def policy(value):
    require(type(value) is dict and set(value)=={'instance_id','repositories','profiles','report_max_age','permit_seconds','intelligence'},'NOT_CONFIGURED',503)
    require(type(value['instance_id']) is str and 1<=len(value['instance_id'])<=100,'NOT_CONFIGURED',503)
    require(type(value['repositories']) is dict and len(value['repositories'])<=100,'NOT_CONFIGURED',503)
    require(type(value['profiles']) is dict and set(value['profiles'])==set(KINDS),'NOT_CONFIGURED',503)
    require(type(value['intelligence']) is dict and set(value['intelligence'])=={'vulnerability','malicious_package'} and all(hex64(v) for v in value['intelligence'].values()),'NOT_CONFIGURED',503)
    for kind,row in value['profiles'].items():
        require(type(row) is dict and set(row)=={'producer','config_digest','tool_digest','rules_digest','workflow_digest','max_age'},'NOT_CONFIGURED',503)
        require(type(row['producer']) is str and 0<len(row['producer'])<=100 and all(hex64(row[k]) for k in ['config_digest','tool_digest','rules_digest','workflow_digest']),'NOT_CONFIGURED',503)
        require(type(row['max_age']) is int and 1<=row['max_age']<=86400,'NOT_CONFIGURED',503)
    for raw,row in value['repositories'].items():
        require(type(raw) is str and raw.isascii() and raw.isdigit() and str(int(raw))==raw and 0<int(raw)<2**63,'NOT_CONFIGURED',503)
        require(type(row) is dict and set(row)=={'owner','name','target_ref','reviewers'},'NOT_CONFIGURED',503)
        from luojia_gitea.client import segment,repository_segment
        try:segment(row['owner']);repository_segment(row['name'])
        except Exception:require(False,'NOT_CONFIGURED',503)
        require(ref(row['target_ref']) and type(row['reviewers']) is dict,'NOT_CONFIGURED',503)
        for actor,reviewer in row['reviewers'].items():
            require(type(actor) is str and actor.isascii() and actor.isdigit() and str(int(actor))==actor and 0<int(actor)<2**63,'NOT_CONFIGURED',503)
            require(type(reviewer) is dict and set(reviewer)=={'person','roles'} and type(reviewer['person']) is str and 1<=len(reviewer['person'])<=100,'NOT_CONFIGURED',503)
            require(type(reviewer['roles']) is list and reviewer['roles'] and all(type(r) is str and r in ['code','security','governance'] for r in reviewer['roles']),'NOT_CONFIGURED',503)
    require(type(value['report_max_age']) is int and 1<=value['report_max_age']<=86400,'NOT_CONFIGURED',503)
    require(type(value['permit_seconds']) is int and 1<=value['permit_seconds']<=60,'NOT_CONFIGURED',503)
    return value

def binding(value,config):
    require(type(value) is dict and set(value)==BINDING,'INVALID_CANDIDATE',422)
    require(value['instance_id']==config['instance_id'] and value['policy_digest']==sha(config),'STALE_POLICY',409)
    for field in ['repository_id','pr_number','author_id','generation']:require(type(value[field]) is int and 0<value[field]<2**63,'INVALID_CANDIDATE',422)
    require(type(value['author_person']) is str and 1<=len(value['author_person'])<=100,'INVALID_CANDIDATE',422)
    repo=config['repositories'].get(str(value['repository_id']));require(repo is not None,'NOT_FOUND',404)
    require(ref(value['target_ref']) and value['target_ref']==repo['target_ref'] and ref(value['head_ref']) and value['head_ref']!=value['target_ref'],'INVALID_CANDIDATE',422)
    require(all(oid(value[k]) for k in ['head_sha','base_sha','candidate_oid','candidate_tree_oid']),'INVALID_CANDIDATE',422)
    require(value['parents']==[value['base_sha']] and type(value['critical']) is bool and hex64(value['artifact_digest']),'INVALID_CANDIDATE',422)
    return value

@dataclass(frozen=True)
class Observation:
    value:dict
    provenance:str


def validate_observation(observation,candidate,config,stamp,*,testing=False):
    require(type(observation) is Observation,'CONTROL_PLANE_PROOF_REQUIRED',503)
    data=observation.value
    # The C04 bridge stores native observations separately. Until it can verify
    # a complete C08 assignment, a provenance string cannot confer eligibility.
    require(testing and observation.provenance == 'synthetic-component-fixture', 'UNTRUSTED_PRODUCER', 403)
    require(type(data) is dict and set(data)=={'kind','binding_digest','producer','task_id','runtime','execution','cleanup','coverage','verdict','created','expires','profile','intelligence','findings','native_digest'},'INVALID_REPORT',422)
    require(type(data['kind']) is str and data['kind'] in KINDS and data['binding_digest']==sha(candidate),'BINDING_MISMATCH',409)
    expected=config['profiles'][data['kind']]
    require(data['producer']==expected['producer'] and data['profile']=={k:expected[k] for k in ['config_digest','tool_digest','rules_digest','workflow_digest']},'STALE_PROFILE',409)
    require(type(data['task_id']) is str and 1<=len(data['task_id'])<=100 and hex64(data['native_digest']),'INVALID_REPORT',422)
    runtime=data['runtime']
    require(type(runtime) is dict and set(runtime)=={'job_id','container_id','binding_digest'} and type(runtime['job_id']) is str and 0<len(runtime['job_id'])<=100 and hex64(runtime['container_id']) and runtime['binding_digest']==sha(candidate),'BINDING_MISMATCH',409)
    require(type(data['created']) is int and type(data['expires']) is int and data['created']<=stamp<data['expires']<=data['created']+min(config['report_max_age'],expected['max_age']),'STALE_REPORT',409)
    require(data['execution'] in ['succeeded','failed','cancelled','timed_out','pending','skipped','unknown'] and data['cleanup'] in ['confirmed','failed','unknown'],'INVALID_REPORT',422)
    require(data['coverage'] in ['complete','partial','unsupported'] and data['verdict'] in ['pass','block','review','unknown'],'INVALID_REPORT',422)
    require(type(data['intelligence']) is list and type(data['findings']) is list and len(data['findings'])<=1000,'INVALID_REPORT',422)
    for finding in data['findings']:
        require(type(finding) is dict and set(finding)=={'kind','rule_id','fingerprint','severity','blocking','confirmed'},'INVALID_REPORT',422)
        require(finding['kind'] in ['secret','sast','vulnerability','malicious_package'] and type(finding['rule_id']) is str and re.fullmatch('[A-Za-z0-9_.:-]{1,100}',finding['rule_id']) and hex64(finding['fingerprint']),'INVALID_REPORT',422)
        require(finding['severity'] in ['info','low','medium','high','critical'] and type(finding['blocking']) is bool and type(finding['confirmed']) is bool,'INVALID_REPORT',422)
    if data['kind']=='sca':
        require(len(data['intelligence'])==2 and {i.get('kind') for i in data['intelligence'] if type(i) is dict}=={'vulnerability','malicious_package'},'INTELLIGENCE_UNAVAILABLE',503)
        for intel in data['intelligence']:
            require(set(intel)=={'kind','digest','updated','expires','status'} and hex64(intel['digest']) and intel['digest']==config['intelligence'][intel['kind']],'INVALID_REPORT',422)
            require(intel['status']=='fresh' and type(intel['updated']) is int and type(intel['expires']) is int and intel['updated']<=stamp<intel['expires']<=intel['updated']+86400,'STALE_INTELLIGENCE',409)
    else:require(data['intelligence']==[],'INVALID_REPORT',422)
    return data
