import pathlib,hashlib,tarfile,io,gzip,json,os,stat,sys,fcntl,time,shutil,subprocess
task=pathlib.Path('/opt/luojia/d04-review-20261116-final')
b=b''.join((task/('transfer-%02d.part'%i)).read_bytes() for i in range(19))
assert hashlib.sha256(b).hexdigest()=='357920680e859fb723ffe0989e2b9c3c21dc3f515ff3b662f36237ded50a4a3a'
with tarfile.open(fileobj=io.BytesIO(gzip.decompress(b)),mode='r:') as tf:
 assert {m.name for m in tf.getmembers()}=={'source.tar','deploy-manifest.json'} and all(m.isfile() and not (task/m.name).exists() for m in tf.getmembers())
 tf.extractall(task,filter='data')
m=json.loads((task/'deploy-manifest.json').read_text())
assert hashlib.sha256((task/'source.tar').read_bytes()).hexdigest()==m['archive_sha256']
with tarfile.open(task/'source.tar') as tf:
 for a in tf.getmembers():
  p=pathlib.PurePosixPath(a.name)
  assert not p.is_absolute() and '..' not in p.parts and (a.isdir() or a.isfile() and a.name in m['source_sha256'])
 tf.extractall(task,filter='data')
assert all(hashlib.sha256((task/f).read_bytes()).hexdigest()==h for f,h in m['source_sha256'].items())
sys.path.insert(0,str(task/'infra/runner'))
import restart_probe as observer
r={'result':'FAIL','source_commit':m['source_commit'],'source_sha256':m['source_sha256'],'started_at_epoch':time.time(),'scope':'new private export; only compatible B04 observer update'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(a):
 p=subprocess.run(a,capture_output=True,text=True,timeout=25,env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','LANG':'C'})
 r.setdefault('commands',[]).append({'argv':a,'returncode':p.returncode})
 assert p.returncode==0, a[0]+' failed'
 return p.stdout.strip()
protected=[pathlib.Path(x) for x in ['/opt/luojia/d04-review-20261115/b05/infra/runner/actions_suite.py','/opt/luojia/d04-review-20261115/b05/infra/runner/restart_probe.py','/opt/luojia/d04-review-20261115/tests/integration/ci_isolation/real_suite.py','/opt/luojia/b05-demo/infra/runner/actions_suite.py','/opt/luojia/d04-review-20261116/b05/infra/runner/actions_suite.py','/opt/luojia/d04-review-20261116/tests/integration/ci_isolation/real_suite.py']]
r['protected_before']={str(p):sha(p) for p in protected}
fd=os.open('/run/luojia-b04/controller.lock',os.O_RDWR|os.O_NOFOLLOW)
try:
 st=os.fstat(fd);assert stat.S_ISREG(st.st_mode) and st.st_uid==0 and not st.st_mode&0o077
 fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert run(['docker','--host','unix:///run/luojia-b04/docker.sock','ps','-aq'])==''
 info=json.loads(run(['docker','--host','unix:///run/luojia-b04/docker.sock','info','--format','{{json .}}']))
 assert info['ID']=='8c298ed1-2c1c-4681-80df-0564c5a3e3ad' and info['DockerRootDir']=='/var/lib/luojia-b04'
 bridge=json.loads(run(['docker','--host','unix:///var/run/docker.sock','network','inspect','bridge']))[0];assert bridge['Containers']=={}
 r['network_before']=observer.collect_network_snapshot()
 root=pathlib.Path('/opt/luojia/b04-demo/infra/runner');before=observer.deployed_source_sha256(root)
 for name,h in before.items():
  assert h==(m['b04_restart_previous_sha256'] if name=='restart_probe.py' else m['source_sha256']['infra/runner/'+name]), 'parallel B04 source '+name
 target=root/'restart_probe.py';st=target.lstat();assert st.st_uid==0 and stat.S_ISREG(st.st_mode) and not st.st_mode&0o022
 shutil.copyfile(target,task/'b04-restart.before.py');(task/'b04-restart.before.py').chmod(0o600)
 assert sha(target)==m['b04_restart_previous_sha256']
 temp=target.with_name('restart_probe.py.d04-compatible')
 with open(temp,'xb') as stream:stream.write((task/'infra/runner/restart_probe.py').read_bytes())
 temp.chmod(0o644);os.replace(temp,target)
 r['b04_source_before']=before;r['b04_source_after']=observer.deployed_source_sha256(root)
 assert all(h==m['source_sha256']['infra/runner/'+name] for name,h in r['b04_source_after'].items())
 private=task/'b05';private.mkdir(mode=0o700);(private/'infra').mkdir(mode=0o700)
 (private/'infra/platform').mkdir(mode=0o700)
 shutil.copyfile(task/'infra/platform/images.lock.json',private/'infra/platform/images.lock.json')
 shutil.copytree(task/'infra/runner',private/'infra/runner')
 local=private/'.local';local.mkdir(mode=0o700)
 old=pathlib.Path('/opt/luojia/d04-review-20261116/b05/.local')
 for name,expected in [('PyYAML.whl','ba1cc08a7ccde2d2ec775841541641e4548226580ab850948cbfda66a1befcdc'),('gitea-runner-6.0.0','62ecab223535968ba3fa46cf32f8f50279f0664ba14c6d3848c2f02210f9828e')]:
  assert sha(old/name)==expected
  shutil.copyfile(old/name,local/name);(local/name).chmod(0o755 if name.startswith('gitea-runner') else 0o600)
  assert sha(local/name)==expected;r.setdefault('tool_sha256',{})[name]=expected
 run(['/home/herspacefly/luojia-venv/bin/python','-m','venv','--without-pip',str(local/'venv')])
 installer=task/'install-controller.py'
 code="""import hashlib,json,os,pathlib,stat,sys,sysconfig,zipfile
deployment=pathlib.Path('/opt/luojia/d04-review-20261116-final/b05')
assert os.geteuid()==0 and sys.version_info[:2]==(3,12) and pathlib.Path(sys.prefix)==deployment/'.local/venv'
lock=json.loads((deployment/'infra/runner/controller-dependency.lock.json').read_text())
wheel=deployment/'.local/PyYAML.whl'
assert hashlib.sha256(wheel.read_bytes()).hexdigest()==lock['sha256']
with zipfile.ZipFile(wheel) as archive:
 entries=archive.infolist();assert sum(x.file_size for x in entries)<=8*1024**2
 for entry in entries:
  path=pathlib.Path(entry.filename)
  assert not path.is_absolute() and '..' not in path.parts and not stat.S_ISLNK(entry.external_attr>>16)
  assert path.parts and path.parts[0] in {'yaml','_yaml','pyyaml-6.0.3.dist-info'}
 archive.extractall(pathlib.Path(sysconfig.get_path('purelib')))
import yaml
assert yaml.__version__=='6.0.3'
print(json.dumps({'version':yaml.__version__,'sha256':lock['sha256']}))
"""
 installer.write_text(code);installer.chmod(0o600)
 r['controller_install']=json.loads(run([str(local/'venv/bin/python'),str(installer)]))
 r['network_after']=observer.collect_network_snapshot();r['differences']=observer.network_diff(r['network_before'],r['network_after']);assert not r['differences']
 r['protected_after']={str(p):sha(p) for p in protected};assert r['protected_before']==r['protected_after']
 r['result']='PASS'
except Exception as e:
 r['error']=type(e).__name__+': '+str(e)
 raise
finally:
 os.close(fd);r['finished_at_epoch']=time.time();p=task/'deployment.json';p.write_text(json.dumps(r,indent=2)+'\n');p.chmod(0o600)
print(json.dumps({'result':r['result'],'source_commit':r['source_commit'],'differences':r.get('differences'),'protected_unchanged':r.get('protected_before')==r.get('protected_after'),'tools':r.get('tool_sha256')}))
