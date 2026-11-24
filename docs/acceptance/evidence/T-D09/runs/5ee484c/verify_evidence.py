from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,subprocess,re,argparse
parser=argparse.ArgumentParser();parser.add_argument('--report',type=Path,required=True);args=parser.parse_args()
ROOT=Path.cwd();SOURCE='5ee484cac4582f8c2b517ab26d4b4df6b6311f58';FOLDER=ROOT/'docs/acceptance/evidence/T-D09/runs/5ee484c'
def read(name):return json.loads((FOLDER/name).read_bytes())
def sha(raw):return hashlib.sha256(raw).hexdigest()
def sources(mapping):
 assert mapping
 for name,digest in mapping.items():
  assert not Path(name).is_absolute() and '..' not in Path(name).parts
  assert sha((ROOT/name).read_bytes())==digest,name
  assert sha(subprocess.check_output(['git','show',SOURCE+':'+name]))==digest,name
local=read('local.json');pg=read('postgres.json');inv=read('independent-invocation.json');before=read('preflight.json');after=read('postflight.json');intel=read('intelligence-check.json')
for report in (local,pg,inv,before,after,intel):assert report['source_commit']==SOURCE
expected={c['test'] for c in json.loads((ROOT/'tests/fixtures/security_bypass/cases.json').read_text())['cases']}
assert len(local['cases'])==len(expected)==32
assert {c['test'].rsplit('.',1)[-1] for c in local['cases']}==expected
assert all(c['result']=='PASS' for c in local['cases']) and local['result']=='PASS'
assert pg['result']=='PASS' and pg['kind']=='real_database_component' and pg['real_gate']=='NOT_RUN'
assert len(pg['cases'])==3 and all(c['result']=='PASS' for c in pg['cases'])
assert pg['query_executions']>0 and re.fullmatch('[0-9a-f]{64}',pg['query_sha256'])
assert pg['database']['role']=='integration' and pg['database']['superuser'] is False
lock=json.loads((ROOT/'infra/platform/images.lock.json').read_text());assert pg['database']['image']==lock['images']['postgres']['ref']
assert inv['report_sha256']==sha((FOLDER/'postgres.json').read_bytes()) and inv['result']=='PASS' and inv['exit_code']==0
assert pg['cleanup']=='PASS' and pg['database_removed'] is True and pg['original_containers_preserved'] is True
assert before['platform_containers']==after['platform_containers'] and not after['execution_containers'] and not after['active_verifiers']
assert before['execution_free_bytes']<before['required_free_bytes']
for gate in ('gate-confirmed','gate-unknown'):
 row=inv['gate_suites'][gate];assert row['result']=='NOT_RUN' and row['job_started'] is False and row['exit_code'] is None
assert intel['result']=='PASS' and intel['network_requests']==0 and not intel['upstream_time_modified']
sources(local['source_sha256']);sources(pg['source_sha256'])
for name,count in (('c08.txt',71),('postgres-guards.txt',4),('unknown-guards.txt',2),('unknown-semantics.txt',3)):
 log=(FOLDER/name).read_text();assert f'Ran {count} tests' in log and log.endswith('OK\n') and 'skipped=' not in log
artifacts={str(p.relative_to(FOLDER)):sha(p.read_bytes()) for p in FOLDER.iterdir() if p.is_file()}
result={'task_id':'T-D09','kind':'document','source_commit':SOURCE,'checked_at':datetime.now(timezone.utc).isoformat(),'result':'PASS','local_cases':32,'c08_cases':71,'guard_cases':4,'prewrite_unknown_local_cases':5,'real_postgres_component_cases':3,'actual_identity_query_executions':pg['query_executions'],'source_manifest_matches_current_and_commit':True,'report_sha256_verified':True,'cleanup':'PASS','real_gates':{'gate-confirmed':'NOT_RUN','gate-unknown':'NOT_RUN'},'integration_ready':False,'acceptance_ready':False,'independent_review':'PENDING','artifact_sha256':artifacts}
with args.report.open('x') as out:json.dump(result,out,indent=2);out.write('\n')
print(json.dumps({k:v for k,v in result.items() if k!='artifact_sha256'},indent=2))
