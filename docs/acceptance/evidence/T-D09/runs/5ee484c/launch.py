from pathlib import Path
from datetime import datetime, timezone
import hashlib,json,os,subprocess
SOURCE='5ee484cac4582f8c2b517ab26d4b4df6b6311f58'
CONTROL=Path('/tmp/luojia-d09-'+SOURCE[:7])
TREE=Path('/tmp/luojia-c08-native-d09-'+SOURCE[:7]+'-postgres')
PYTHON='/tmp/luojia-d09-2eb1289/.venv/bin/python'
assert os.getuid()==0 and not CONTROL.exists() and not TREE.exists()
os.umask(0o077)
CONTROL.mkdir(mode=0o700)

def save(name,value):
 (CONTROL/name).write_text(json.dumps(value,indent=2)+'\n')

def inspect():
 disk=os.statvfs('/var/lib/luojia-b04')
 active=[]
 for p in Path('/proc').glob('[0-9]*/cmdline'):
  try: args=p.read_bytes().split(b'\0')
  except (FileNotFoundError,PermissionError):continue
  scripts=[Path(os.fsdecode(x)).name for x in args if x.endswith(b'.py')]
  if any(x in ('verify_native_candidate.py','verify_platform_control.py','verify_real.py','run_real.py','run_postgres.py','real_suite.py') for x in scripts):active.append(p.parent.name)
 return {'source_commit':SOURCE,'checked_at':datetime.now(timezone.utc).isoformat(),'execution_free_bytes':disk.f_bavail*disk.f_frsize,'required_free_bytes':256*1024**2,'active_verifiers':active,'execution_containers':subprocess.check_output(['docker','-H','unix:///run/luojia-b04/docker.sock','ps','-aq'],text=True).split(),'platform_containers':subprocess.check_output(['docker','--host','unix:///var/run/docker.sock','ps','-q'],text=True).split()}

before=inspect()
save('preflight.json',before)
assert not before['active_verifiers'] and not before['execution_containers']
assert before['execution_free_bytes']<before['required_free_bytes'], 'Execution capacity changed; reassess gate readiness'
TREE.mkdir(mode=0o700)
previous_mask=os.umask(0o022)
try:
 subprocess.run(['git','clone','--quiet','--no-hardlinks','/tmp/luojia-c08-native-d09-622ebb1-postgres',str(TREE)],check=True)
finally:os.umask(previous_mask)
subprocess.run(['git','fetch','--quiet','/tmp/luojia-d09-source-'+SOURCE[:7]+'.delta.bundle','HEAD'],cwd=TREE,check=True)
TREE.chmod(0o700)
subprocess.run(['git','checkout','--quiet','--detach',SOURCE],cwd=TREE,check=True)
assert not subprocess.check_output(['git','status','--porcelain'],cwd=TREE).strip()
# Reuse the root-private venv installed from exactly these unchanged locks.
for relative in ('services/integration/c08/requirements-real.lock','services/integration/c08/requirements-check.lock','services/integration/c08/requirements.lock'):
 assert (TREE/relative).read_bytes()==(Path('/tmp/luojia-c08-native-d09-622ebb1-postgres')/relative).read_bytes()
argv=[PYTHON,str(TREE/'tests/integration/security_bypass/run_postgres.py'),'--allow-disposable-write','--report',str(CONTROL/'postgres.json')]
record={'task_id':'T-D09','kind':'real_database_component','source_commit':SOURCE,'command':argv,'started_at':datetime.now(timezone.utc).isoformat(),'gate_suites':{k:{'result':'NOT_RUN','exit_code':None,'reason':'EXECUTION_DISK_HEADROOM','job_started':False} for k in ('gate-confirmed','gate-unknown')}}
save('independent-invocation.json',record)
with (CONTROL/'postgres.private.txt').open('x') as log:
 try:
  completed=subprocess.run(argv,cwd=TREE,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','DOCKER_CONFIG':'/run/luojia-b04/client'},stdout=log,stderr=subprocess.STDOUT,timeout=180)
  record['exit_code']=completed.returncode
 except Exception as error:
  record.update(exit_code=None,error_type=type(error).__name__)
record['finished_at']=datetime.now(timezone.utc).isoformat()
if (CONTROL/'postgres.json').exists():record['report_sha256']=hashlib.sha256((CONTROL/'postgres.json').read_bytes()).hexdigest()
record['result']='PASS' if record.get('exit_code')==0 else 'FAIL'
save('independent-invocation.json',record)
save('postflight.json',inspect())
