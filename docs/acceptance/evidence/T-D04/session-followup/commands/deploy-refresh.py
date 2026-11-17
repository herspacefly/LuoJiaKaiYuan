import pathlib,hashlib,gzip,json,base64,os,fcntl,stat,sys,subprocess,time
task=pathlib.Path('/opt/luojia/d04-review-20261116-final')
transfer=task/'.refresh-fc6ac80'
compressed=b''.join((transfer/('part-%02d'%i)).read_bytes() for i in range(6))
assert hashlib.sha256(compressed).hexdigest()=='edd3c5d043857ede586034734399dd9dc55be5db75651fec995680c4b546ae22'
payload=json.loads(gzip.decompress(compressed))
prior=json.loads((task/'deploy-manifest.json').read_text())
assert prior['source_commit']=='b7d93cbf1f908db34f9ef99152b8aa699c67688a'
assert json.loads((task/'execution.json').read_text())['result']=='PASS'
manifest=payload['manifest']
report={'result':'FAIL','source_commit':manifest['source_commit'],'source_sha256':manifest['source_sha256'],'started_at_epoch':time.time(),'operation':'four exact-owned D04 observer/audit files; no runtime configuration change','commands':[]}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(argv):
 p=subprocess.run(argv,capture_output=True,text=True,timeout=15,env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin'})
 report['commands'].append({'argv':argv,'exit_code':p.returncode})
 assert p.returncode==0,'trusted preflight command failed'
 return p.stdout.strip()
fd=os.open('/run/luojia-b04/controller.lock',os.O_RDWR|os.O_NOFOLLOW)
archive=task/'history-b7d93cb'
try:
 info=os.fstat(fd);assert info.st_uid==0 and stat.S_ISREG(info.st_mode) and not info.st_mode&0o077
 fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
 assert run(['docker','--host','unix:///run/luojia-b04/docker.sock','ps','-aq'])==''
 assert all(sha(task/name)==expected for name,expected in prior['source_sha256'].items()),'private export changed'
 assert set(payload['updates'])=={str(pathlib.PurePosixPath('tests/integration/ci_isolation')/x) for x in ['real_suite.py','check_delivery.py','test_cancel_guard.py','test_evidence.py']}
 sys.path.insert(0,str(task/'infra/runner'));import restart_probe as guard
 report['network_before']=guard.collect_settled_network_snapshot()
 report['protected_before']={path:sha(pathlib.Path(path)) for path in json.loads((task/'deployment.json').read_text())['protected_after']}
 archive.mkdir(mode=0o700)
 for name in ['environment-before.json','b04-suite.json','b04-restart.json','real-results.json','environment-after.json','real-exit.json','postflight.json','deployment.json','execution.json','default-bridge-control.json','runtime-configuration.json','deploy-manifest.json']:
  os.rename(task/name,archive/name)
 report['previous_manifest_sha256']=sha(archive/'deploy-manifest.json')
 for name,encoded in payload['updates'].items():
  target=task/name;raw=base64.b64decode(encoded)
  assert hashlib.sha256(raw).hexdigest()==manifest['source_sha256'][name]
  backup=archive/'source'/name;backup.parent.mkdir(parents=True,mode=0o700,exist_ok=True);backup.write_bytes(target.read_bytes());backup.chmod(0o600)
  assert sha(target)==prior['source_sha256'][name]
  temporary=target.with_name(target.name+'.fc6ac80')
  with open(temporary,'xb') as stream:stream.write(raw)
  temporary.chmod(0o600);os.replace(temporary,target)
 assert all(sha(task/name)==expected for name,expected in manifest['source_sha256'].items()),'updated source differs from exact new manifest'
 (task/'deploy-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');(task/'deploy-manifest.json').chmod(0o600)
 report['network_after']=guard.collect_settled_network_snapshot()
 report['differences']=guard.network_diff(report['network_before'],report['network_after']);assert not report['differences']
 report['protected_after']={path:sha(pathlib.Path(path)) for path in report['protected_before']};assert report['protected_after']==report['protected_before']
 report['rollback']='Only while idle under controller lock, verify current per-file hashes, atomically restore the four source backups and original manifest from history-b7d93cb. Preserve new evidence separately; do not restart or modify any network.'
 report['result']='PASS'
finally:
 os.close(fd);report['finished_at_epoch']=time.time()
 target=task/'deployment.json';target.write_text(json.dumps(report,indent=2)+'\n');target.chmod(0o600)
print(json.dumps({'result':report['result'],'source_commit':report['source_commit'],'differences':report.get('differences'),'protected_unchanged':report.get('protected_before')==report.get('protected_after')}))
