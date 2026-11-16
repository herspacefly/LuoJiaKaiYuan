import pathlib,json,hashlib,subprocess,sys,os,time
task=pathlib.Path('/opt/luojia/d04-review-20261116-final')
manifest=json.loads((task/'deploy-manifest.json').read_text())
report={'result':'FAIL','source_commit':manifest['source_commit'],'observed_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'commands':[]}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(argv):
 p=subprocess.run(argv,capture_output=True,text=True,timeout=15,env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','LANG':'C'})
 report['commands'].append({'argv':argv,'exit_code':p.returncode})
 assert p.returncode==0,'bounded runtime read failed'
 return p.stdout.strip()
try:
 root=pathlib.Path('/opt/luojia/b04-demo/infra/runner')
 report['units']={}
 units=['luojia-b04-docker.service','luojia-b04-containerd.service','luojia-b04-recover.service','luojia-b04.slice',r'var-lib-luojia\x2db04.mount']
 for unit in units:
  values=dict(line.split('=',1) for line in run(['systemctl','show',unit,'--property=FragmentPath','--property=DropInPaths','--property=NeedDaemonReload']).splitlines())
  assert values['FragmentPath']=='/etc/systemd/system/'+unit and values['DropInPaths']=='' and values['NeedDaemonReload']=='no','loaded unit configuration drift'
  digest=sha(pathlib.Path(values['FragmentPath']))
  assert digest==manifest['source_sha256']['infra/runner/runtime/'+unit],'installed unit byte drift'
  report['units'][unit]={**values,'sha256':digest}
 daemon=root/'runtime/daemon.json'
 assert sha(daemon)==manifest['source_sha256']['infra/runner/runtime/daemon.json']
 config=json.loads(daemon.read_text())
 assert config['bridge']=='lj-b04-ci' and config['default-address-pools']==[] and all(config[x] is False for x in ['iptables','ip6tables','ip-forward','ip-masq'])
 report['daemon_config']={'path':str(daemon),'sha256':sha(daemon),'value':config}
 report['processes']={}
 for unit,expected in [('luojia-b04-docker.service',['/usr/bin/dockerd','--config-file='+str(daemon),'--containerd-plugins-namespace=luojia-b04-plugins']),('luojia-b04-containerd.service',['/usr/bin/containerd','--config','/opt/luojia/b04-demo/infra/runner/runtime/containerd.toml'])]:
  pid=run(['systemctl','show',unit,'--property=MainPID','--value'])
  assert pid.isdigit() and int(pid)>1
  argv=pathlib.Path('/proc',pid,'cmdline').read_bytes().rstrip(b'\x00').decode().split('\x00')
  assert argv==expected,'runtime live command differs from reviewed unit'
  report['processes'][unit]={'pid':int(pid),'argv':argv}
 report['bridge_check']=json.loads(run(['/home/herspacefly/luojia-venv/bin/python',str(root/'runtime_network.py'),'check']))
 report['result']='PASS'
except Exception as error:
 report['error']={'class':type(error).__name__,'message':str(error) if isinstance(error,AssertionError) else 'bounded runtime audit failed'}
finally:
 p=task/'runtime-configuration.json';assert not p.exists();p.write_text(json.dumps(report,indent=2)+'\n');p.chmod(0o600)
print(json.dumps({'result':report['result'],'units':len(report.get('units',{})),'error':report.get('error')}))
