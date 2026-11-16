import pathlib,json,hashlib,io,tarfile,gzip,base64,os,stat,time
base=pathlib.Path('/opt/luojia/d04-review-20261116-final')
assert json.loads((base/'execution.json').read_text())['result']=='PASS'
mapping={}
for name in ['environment-before.json','b04-suite.json','b04-restart.json','real-results.json','environment-after.json','real-exit.json','postflight.json','deployment.json','execution.json','default-bridge-control.json','runtime-configuration.json']:
 mapping[name]=base/name
mapping['source-manifest.json']=base/'deploy-manifest.json'
mapping['source-rollback-plan.json']=base/'source-rollback-plan.json'
mapping['session-followup/commands/rollback-source.py']=base/'rollback-source-fc6ac80.py'
mapping['session-followup/history-python-preflight.json']=base/'history-python-preflight/deployment.json'
for name in ['environment-before.json','b04-suite.json','b04-restart.json','real-results.json','environment-after.json','real-exit.json','postflight.json','deployment.json','execution.json','default-bridge-control.json','runtime-configuration.json','deploy-manifest.json']:
 mapping['history/local-b7d93cb/'+name]=base/'history-b7d93cb'/name
old=pathlib.Path('/opt/luojia/d04-review-20261116')
for name in ['environment-before.json','b04-suite.json','b04-restart.json','real-results.json','environment-after.json','real-exit.json','deployment.json','execution.json','deploy-manifest.json']:
 mapping['history/local-95b36ad/'+name]=old/name
for name in ['environment-before.json','real-results.json','execution.json','real-exit.json']:
 mapping['history/local-95b36ad/missing-images-lock/'+name]=old/'history-missing-images-lock'/name
previous=pathlib.Path('/opt/luojia/d04-review-20261115')
for folder,names in [
 ('runtime-fix-20261116',['failed-install-result.json','failed-bridge-receipt.json','partial-rescue.json','offline-state.json','runtime_install.py','install-manifest.json']),
 ('runtime-fix-20261116-attempt2',['install-result.json','install-manifest.json','install-exit.json','platform-bridge.json','default-bridge-control.json','bridge-idle-observation.json','runtime_install.py'])]:
 for name in names: mapping['history/runtime-operations/'+folder+'/'+name]=previous/folder/name
records={};data={}
for name,path in mapping.items():
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
 try:
  st=os.fstat(fd)
  assert stat.S_ISREG(st.st_mode) and st.st_uid==0 and st.st_nlink==1 and not st.st_mode&0o022 and st.st_size<16*1024**2
  raw=os.read(fd,16*1024**2)
 finally: os.close(fd)
 if path.suffix=='.json':
  value=json.loads(raw)
  def check(v):
   if isinstance(v,dict):
    for k,x in v.items():
     assert not (k.lower() in {'token','password','api_key','access_token','registration_token','uuid'} and isinstance(x,str) and len(x)>8), 'credential-like value refused'
     check(x)
   elif isinstance(v,list):
    for x in v:check(x)
  check(value)
 data[name]=raw;records[name]={'server_path':str(path),'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
collection={'kind':'whitelisted_raw_evidence_export','source_commit':json.loads((base/'deploy-manifest.json').read_text())['source_commit'],'collected_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'records':records}
data['collection.json']=(json.dumps(collection,indent=2)+'\n').encode()
archive=io.BytesIO()
with tarfile.open(fileobj=archive,mode='w') as tf:
 for name,raw in data.items():
  info=tarfile.TarInfo(name);info.mode=0o600;info.size=len(raw);tf.addfile(info,io.BytesIO(raw))
print(base64.b64encode(gzip.compress(archive.getvalue(),mtime=0)).decode())
