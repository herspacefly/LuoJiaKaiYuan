"""Serial reviewed C06 fixtures. Run from an exact uploaded Git bundle."""
import hashlib,json,os,subprocess,sys,tarfile,time
from pathlib import Path
SOURCE='06d9a32031ba810ba006d7a90598f56019731481'
PREFIX='luojia-c06-review-'+SOURCE[:8]
CONTROL=Path('/tmp')/PREFIX
TREE=Path('/tmp')/('luojia-c06-'+SOURCE[:8])
BUNDLE=Path('/tmp')/(PREFIX+'.bundle')
BASE_PYTHON='/home/herspacefly/luojia-venv/bin/python'
ENV={k:v for k,v in os.environ.items() if not k.startswith(('DOCKER_','COMPOSE_'))}
ENV.update(PYTHONDONTWRITEBYTECODE='1',DOCKER_HOST='unix:///var/run/docker.sock')

def save(name,value):
 path=CONTROL/name;temp=path.with_suffix('.new');temp.write_text(json.dumps(value,indent=2)+'\n');temp.chmod(0o600);temp.replace(path)

def containers():
 raw=subprocess.check_output(['docker','-H','unix:///var/run/docker.sock','ps','-q'],env=ENV,text=True).split()
 if not raw:return {}
 data=json.loads(subprocess.check_output(['docker','-H','unix:///var/run/docker.sock','inspect',*raw],env=ENV,text=True))
 return {r['Id']:{'name':r['Name'],'running':r['State']['Running'],'health':r['State'].get('Health',{}).get('Status')} for r in data}

def main():
 assert os.getuid()==0 and not CONTROL.exists() and not TREE.exists()
 CONTROL.mkdir(mode=0o700);state={'source_commit':SOURCE,'result':'RUNNING','pid':os.getpid(),'started_at_epoch':time.time(),'steps':[]};save('execution.json',state)
 initial=containers();save('environment-before.json',initial)
 def step(label,argv,budget=600):
  row={'id':label,'argv':argv,'cwd':str(TREE),'started_at_epoch':time.time()};state['steps'].append(row);save('execution.json',state)
  with (CONTROL/(label+'.private.txt')).open('wb') as stream:
   r=subprocess.run(argv,cwd=TREE,env=ENV,stdout=stream,stderr=subprocess.STDOUT,timeout=budget)
  row.update(exit_code=r.returncode,result='PASS' if r.returncode==0 else 'FAIL',finished_at_epoch=time.time());save('execution.json',state)
  assert r.returncode==0,label
 try:
  subprocess.run(['git','clone','--quiet',str(BUNDLE),str(TREE)],check=True,env=ENV);TREE.chmod(0o700)
  subprocess.run(['git','checkout','--quiet','--detach',SOURCE],cwd=TREE,check=True,env=ENV)
  step('create-venv',[BASE_PYTHON,'-m','venv',str(TREE/'.venv')],60)
  python=str(TREE/'.venv/bin/python')
  step('install-locked',[python,'-m','pip','install','--only-binary=:all:','--require-hashes','-r','services/integration/c06/requirements.lock'],240)
  for mode in ('api','auth','abuse'):
   step(mode,[python,'services/integration/c06/verify_real.py','--mode',mode,'--allow-disposable-write','--report',str(CONTROL/(mode+'-native.json'))])
  state['result']='PASS'
 except Exception as exc:
  state.update(result='FAIL',error_type=type(exc).__name__)
 finally:
  after=containers();projects=[]
  for mode in ('api','auth','abuse'):
   p=CONTROL/(mode+'-native.json')
   if p.exists() and p.stat().st_size:
    d=json.loads(p.read_text());project=d.get('native',{}).get('project')
    if project:projects.append(project)
  own=[]
  for project in projects:
   own+=subprocess.check_output(['docker','-H','unix:///var/run/docker.sock','ps','-aq','--filter','label=com.docker.compose.project='+project],env=ENV,text=True).split()
  jobs=subprocess.check_output(['docker','-H','unix:///run/luojia-b04/docker.sock','ps','-aq'],env=ENV,text=True).split()
  preserved=all(after.get(k)==v for k,v in initial.items())
  post={'result':'PASS' if preserved and not own and not jobs else 'FAIL','original_containers_preserved':preserved,'platform_containers':after,'own_fixture_containers':own,'dedicated_job_containers':jobs,'fixture_projects':projects,'source_commit':SOURCE,'tracked_source_clean':subprocess.run(['git','diff','--quiet','HEAD'],cwd=TREE,env=ENV).returncode==0}
  save('postflight.json',post)
  if post['result']!='PASS':state['result']='FAIL'
  state['finished_at_epoch']=time.time();save('execution.json',state)
  with tarfile.open(CONTROL/'evidence.tar.gz','w:gz') as archive:
   for p in CONTROL.glob('*.json'):archive.add(p,arcname=p.name)
  save('transfer.json',{'result':state['result'],'archive_sha256':hashlib.sha256((CONTROL/'evidence.tar.gz').read_bytes()).hexdigest(),'sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in CONTROL.glob('*.json') if p.name!='transfer.json'}})
 print(json.dumps({'result':state['result'],'control':str(CONTROL)}),flush=True)
 return state['result']!='PASS'

if __name__=='__main__':sys.exit(main())
