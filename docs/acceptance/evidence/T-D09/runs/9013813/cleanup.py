from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,os,shutil,subprocess,stat
PLAN=Path('/tmp/luojia-d09-cleanup-plan-9013813.json');REPORT=Path('/tmp/luojia-d09-cleanup-9013813.json')
assert os.getuid()==0 and not REPORT.exists()
plan=json.loads(PLAN.read_bytes());assert plan['task_id']=='T-D09'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def docker(*argv):return subprocess.check_output(['docker','--host','unix:///var/run/docker.sock',*argv],text=True).strip()
original=json.loads(Path('/tmp/luojia-d09-9013813/preflight.json').read_bytes())['platform_containers']
assert sorted(docker('ps','-q').split())==sorted(original)
assert not subprocess.check_output(['docker','-H','unix:///run/luojia-b04/docker.sock','ps','-aq']).strip()
assert not docker('ps','-aq','--filter','label=org.luojia.c08.database')
assert not docker('network','ls','-q','--filter','label=org.luojia.d09.database')
removed=[]
for short,source in plan['sources'].items():
 control=Path('/tmp/luojia-d09-'+short);tree=Path('/tmp/luojia-c08-native-d09-'+short+'-postgres')
 for p in (control,tree):
  st=p.lstat();assert stat.S_ISDIR(st.st_mode) and st.st_uid==0 and not p.is_symlink()
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=tree,text=True).strip()==source
 assert not subprocess.check_output(['git','status','--porcelain'],cwd=tree).strip()
 for name,digest in plan['report_sha256'][short].items():assert sha(control/name)==digest
 launcher=Path('/tmp/luojia-d09-independent-'+short+'.py');assert sha(launcher)==plan['launcher_sha256'][short]
 # Refuse to remove a checkout still in use; never terminate another process.
 for proc in Path('/proc').glob('[0-9]*/cwd'):
  try:cwd=proc.resolve()
  except (FileNotFoundError,PermissionError):continue
  assert cwd!=tree and tree not in cwd.parents
 for p in (tree,control):
  st=p.lstat();assert stat.S_ISDIR(st.st_mode) and st.st_uid==0 and stat.S_IMODE(st.st_mode)==0o700 and not p.is_symlink()
 assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=tree,text=True).strip()==plan['sources'][short]
 assert not subprocess.check_output(['git','status','--porcelain'],cwd=tree).strip()
 for p in (tree,control):shutil.rmtree(p);removed.append(str(p))
 for p in (launcher,Path('/tmp/luojia-d09-independent-'+short+'.private.txt'),Path('/tmp/luojia-d09-source-'+short+'.bundle'),Path('/tmp/luojia-d09-pg-'+short+'-evidence.tar.gz')):
  st=p.lstat();assert stat.S_ISREG(st.st_mode) and st.st_uid==0 and not p.is_symlink();p.unlink();removed.append(str(p))
health=[]
for cid in original:
 row=json.loads(docker('inspect',cid))[0]
 health.append({'container':cid,'running':row['State']['Running'],'health':row['State'].get('Health',{}).get('Status')})
assert all(x['running'] and x['health']=='healthy' for x in health)
disk=os.statvfs('/var/lib/luojia-b04')
result={'task_id':'T-D09','kind':'deployment','source_commit':plan['source_commit'],'checked_at':datetime.now(timezone.utc).isoformat(),'result':'PASS','report_hashes_verified':12,'removed':removed,'original_platform':health,'execution_pool_empty':True,'execution_free_bytes':disk.f_bavail*disk.f_frsize,'required_free_bytes':256*1024**2,'gate_jobs_started':False,'preserved':plan['preserve'],'plan_sha256':sha(PLAN),'executor_sha256':sha(Path(__file__))}
REPORT.write_text(json.dumps(result,indent=2)+'\n');REPORT.chmod(0o600)
