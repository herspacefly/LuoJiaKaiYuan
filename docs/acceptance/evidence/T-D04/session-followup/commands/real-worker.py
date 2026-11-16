import subprocess,pathlib,json,time,os,sys
os.umask(0o077)
task=pathlib.Path('/opt/luojia/d04-review-20261116-final')
python='/home/herspacefly/luojia-venv/bin/python'
ci_python=str(task/'b05/.local/venv/bin/python')
b04='/opt/luojia/b04-demo/infra/runner'
control_code="import sys,json,pathlib,time;sys.path.insert(0,'"+b04+"');import restart_probe as r;p=pathlib.Path('"+str(task/"default-bridge-control.json")+"');assert not p.exists();x={'result':'PASS','source_sha256':r.deployed_source_sha256(),'control':r.verify_default_bridge_control(),'finished_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())};p.write_text(json.dumps(x,indent=2)+'\\n');p.chmod(0o600);print(json.dumps({'result':x['result']}))"
steps=[
 ('environment-before',[ci_python,str(task/'tests/integration/ci_isolation/collect_environment.py'),'--report',str(task/'environment-before.json')],30),
 ('default-bridge-control',[python,'-c',control_code],40),
 ('b04-suite',[python,b04+'/demo.py','suite','--report',str(task/'b04-suite.json')],120),
 ('b04-restart',[python,b04+'/restart_probe.py','--report',str(task/'b04-restart.json')],150),
 ('d04-real',[ci_python,str(task/'tests/integration/ci_isolation/real_suite.py'),'--runtime-evidence',str(task/'b04-restart.json'),'--report',str(task/'real-results.json')],1200),
 ('environment-after',[ci_python,str(task/'tests/integration/ci_isolation/collect_environment.py'),'--report',str(task/'environment-after.json')],30)]
state={'source_commit':'fc6ac8028e6a8f4eb7b638d325b597742505a450','result':'RUNNING','started_at_epoch':time.time(),'steps':[]}
def save(): (task/'execution.json').write_text(json.dumps(state,indent=2)+'\n')
save()
for name,argv,timeout in steps:
 item={'step':name,'argv':argv,'timeout_seconds':timeout,'started_at_epoch':time.time(),'result':'RUNNING'}
 state['steps'].append(item);save()
 try:
  r=subprocess.run(argv,capture_output=True,text=True,timeout=timeout,env={'PATH':'/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin','HOME':'/root','DOCKER_CONFIG':'/run/luojia-b04/client'})
  (task/(name+'.private.log')).write_text(r.stdout+'\n'+r.stderr)
  item.update(exit_code=r.returncode,result='PASS' if r.returncode==0 else 'FAIL',finished_at_epoch=time.time())
 except Exception as e:
  item.update(result='FAIL',error_class=type(e).__name__,finished_at_epoch=time.time())
 save()
 if item['result']!='PASS':
  state['result']='FAIL';break
else: state['result']='PASS'
state['finished_at_epoch']=time.time();save()
(task/'real-exit.json').write_text(json.dumps({'exit_code':0 if state['result']=='PASS' else 1,'result':state['result'],'source_commit':state['source_commit']})+'\n')
