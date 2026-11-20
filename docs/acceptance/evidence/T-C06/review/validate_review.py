import copy,hashlib,importlib.util,json,os,subprocess,sys,tempfile,time
from pathlib import Path
root=Path.cwd();folder=root/'docs/acceptance/evidence/T-C06/review';rows=[]
env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'}
spec=importlib.util.spec_from_file_location('current_c06_evidence',root/'services/integration/c06/evidence.py');evidence=importlib.util.module_from_spec(spec);spec.loader.exec_module(evidence)
def step(label,argv,cwd=root):
 start=time.time()
 with (folder/(label+'.txt')).open('wb') as out:r=subprocess.run(argv,cwd=cwd,env=env,stdout=out,stderr=subprocess.STDOUT)
 row={'id':label,'argv':[str(x) for x in argv],'cwd':str(cwd),'exit_code':r.returncode,'result':'PASS' if r.returncode==0 else 'FAIL','duration_seconds':round(time.time()-start,3)};rows.append(row);print(json.dumps(row),flush=True);assert r.returncode==0,label
try:
 for task in ('c06','c08','c09'):step(task+'-evidence',[sys.executable,'services/integration/'+task+'/check_delivery.py'])
 hpath=root/'docs/planning/ai-handoffs/T-C06/handoff.json';h=json.loads(hpath.read_text());mutations=[]
 def reject(label,path,changed):
  original=path.read_bytes()
  try:
   path.write_bytes(changed)
   try:evidence.verify_review(root)
   except AssertionError:mutations.append({'case':label,'result':'PASS','refusal':'AssertionError'})
   else:raise RuntimeError('Mutation was accepted: '+label)
  finally:path.write_bytes(original)
 for field,value in [('status','draft'),('readiness',{}),('reviews',[]),('source_commit',evidence.HISTORICAL_SOURCE)]:
  changed=copy.deepcopy(h);changed[field]=value;reject('current-handoff-'+field,hpath,json.dumps(changed).encode())
 cpath=folder/'closeout.json';closeout=json.loads(cpath.read_text())
 for field in ('source_sha256','runtime_delta','inherited_runtime_delta'):
  changed=copy.deepcopy(closeout);changed[field]={};reject('missing-'+field,cpath,json.dumps(changed).encode())
 code=root/'services/integration/c04/c04/ledger.py';reject('current-runtime-byte-drift',code,code.read_bytes()+b'\n# harmless refusal probe\n')
 for mode in ('api','auth','abuse'):
  path=folder/(mode+'-native.json');report=json.loads(path.read_text());changed=copy.deepcopy(report)
  if mode=='api':changed['native']['checks']=[]
  else:changed['native']['cases']=[]
  original=json.loads((root/'docs/acceptance/evidence/T-C06'/(mode+'-native.json')).read_text())
  try:evidence.verify_native(changed,mode,original,current=True)
  except AssertionError:mutations.append({'case':'missing-native-'+mode,'result':'PASS','refusal':'AssertionError'})
  else:raise RuntimeError('Empty native report accepted: '+mode)
 (folder/'refusal-mutations.json').write_text(json.dumps({'result':'PASS','cases':mutations},indent=2)+'\n');assert len(mutations)==11
 for name,want in closeout['history_sha256'].items():assert hashlib.sha256((folder/name).read_bytes()).hexdigest()==want,name
 for path in (folder/'history').glob('*/*-native.json'):
  d=json.loads(path.read_text());evidence.verify_source(d,root)
 for dep in h['dependencies']:
  d=json.loads((root/dep['record_path']).read_text());assert d['status']=='done' and d['readiness']['implementation_ready'] is True and d['readiness']['acceptance_ready'] is True,dep['task_id']
  if 'integrate' in dep['used_for']:assert d['readiness']['integration_ready'] is True,dep['task_id']
 subprocess.run(['git','diff','--check'],cwd=root,check=True)
 # Copy the exact staged delivery without ignored venvs/worktrees. The checker
 # reads every Markdown file, so third-party package docs do not belong here.
 with tempfile.TemporaryDirectory(prefix='luojia-c06-doc-check-') as temporary:
  subprocess.run(['git','checkout-index','--all','--prefix',temporary+'/'],cwd=root,check=True)
  step('document-check',[sys.executable,str(Path(temporary)/'docs/acceptance/evidence/T-A05/check.py')],Path(temporary))
 result='PASS'
except Exception as exc:
 result='FAIL';print(type(exc).__name__,str(exc),flush=True)
finally:
 (folder/'validation.json').write_text(json.dumps({'result':result,'source_commit':h['source_commit'] if 'h' in locals() else None,'steps':rows,'refusal_mutations':len(mutations) if 'mutations' in locals() else 0,'history_hashes':'PASS' if result=='PASS' else 'NOT_CONFIRMED','production_tests':'NOT_RUN'},indent=2)+'\n')
sys.exit(result!='PASS')
