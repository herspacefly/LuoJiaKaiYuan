import fcntl,hashlib,json,os,shutil,stat,subprocess,time
from pathlib import Path
PLAN={'task_id': 'T-C06', 'authorization': 'Current owner request explicitly authorizes C06 merge and cleanup; no further confirmation required', 'targets': ['/tmp/luojia-c06-eb4e2860', '/tmp/luojia-c06-review-eb4e2860', '/tmp/luojia-c06-review-eb4e2860.bundle', '/tmp/luojia-c06-review-eb4e2860.py', '/tmp/luojia-c06-review-eb4e2860.private.txt', '/tmp/luojia-c06-dacdea8f', '/tmp/luojia-c06-review-dacdea8f', '/tmp/luojia-c06-review-dacdea8f.bundle', '/tmp/luojia-c06-review-dacdea8f.py', '/tmp/luojia-c06-review-dacdea8f.private.txt', '/tmp/luojia-c06-06d9a320', '/tmp/luojia-c06-review-06d9a320', '/tmp/luojia-c06-review-06d9a320.bundle', '/tmp/luojia-c06-review-06d9a320.py', '/tmp/luojia-c06-review-06d9a320.private.txt'], 'items': [{'source_commit': 'eb4e28607f5b91613387ca3d446f42fa72be6a58', 'tree': '/tmp/luojia-c06-eb4e2860', 'control': '/tmp/luojia-c06-review-eb4e2860', 'source_bundle': '/tmp/luojia-c06-review-eb4e2860.bundle', 'source_bundle_sha256': '2baa9d0a1d96538200e8b48afe8fd4b0fdb7c45c0360224492871bcc41939e8b', 'launcher': '/tmp/luojia-c06-review-eb4e2860.py', 'launcher_sha256': 'd21959617e90ff8ab14cd57bbc1106c42ec205f97b0698c0f8a3def8f5e5753b', 'report_sha256': {'execution.json': '996f819c09ef668cacc322f1b123ca21bcd4f31cc2f364342a0642d3d5f0dd53', 'postflight.json': 'f1fadd77b481387582773f24ac918f8029e94b346d9f6cb47823b3a65d51a2cf', 'environment-before.json': 'e8bba9eef0c258512cb0cfa3585ae125010915e878cfcbf52f69ac11435d8bac', 'api-native.json': 'b3a56294a628ed847909e4755ba296c07000cee7126a5e41cbcf38d6d1a2a4f0'}}, {'source_commit': 'dacdea8fab0ccee765fb007ec31f8edd42181a15', 'tree': '/tmp/luojia-c06-dacdea8f', 'control': '/tmp/luojia-c06-review-dacdea8f', 'source_bundle': '/tmp/luojia-c06-review-dacdea8f.bundle', 'source_bundle_sha256': '64f7b1a0072241b2048baad925ac354d8d55c028998c3eec35b8f816c04587fa', 'launcher': '/tmp/luojia-c06-review-dacdea8f.py', 'launcher_sha256': '3c2c68d78f139a77247a5d0e24f73c11eb80807be1ed9cd5cdd2b2b68cedfcbb', 'report_sha256': {'execution.json': '610e1ebab27292950f89bd89dcc4e46df4240fd8c38eca7d370d007f665dfef2', 'postflight.json': '70cfa1c0a0d34894f89c362b159b9d568dd13da7f4e1f9f24205b565ad0f9276', 'environment-before.json': 'e8bba9eef0c258512cb0cfa3585ae125010915e878cfcbf52f69ac11435d8bac', 'api-native.json': 'b6d909642a5b2544a357f6f5144bef6e31d7bd961e701265facea7c9e2bcbf37', 'auth-native.json': 'a6c243f0fa35684e41957386d30f828894718eb056c8ac175b15b8bc7cbbf932', 'abuse-native.json': '5960775c37a2df3088a54ebc208034109a8945bd6a16954a944a7ec1a53e496d'}}, {'source_commit': '06d9a32031ba810ba006d7a90598f56019731481', 'tree': '/tmp/luojia-c06-06d9a320', 'control': '/tmp/luojia-c06-review-06d9a320', 'source_bundle': '/tmp/luojia-c06-review-06d9a320.bundle', 'source_bundle_sha256': '7e487078b361615f080e118c829527042c112d1bc45b7fcb06ed3a10f7f0300a', 'launcher': '/tmp/luojia-c06-review-06d9a320.py', 'launcher_sha256': '2d06f1476ddc1a7f6b297882ca3f73d5707333292ba9560415cee96e9d92a48b', 'report_sha256': {'execution.json': '6e1c74b37a7614759ef6e82585f734c238ed52ba822850ab7fd065ef094200d4', 'postflight.json': '1a25d76132bb30feba0213be7b51bfca54c91380512529cc73d03a2a0f55cce1', 'environment-before.json': 'e8bba9eef0c258512cb0cfa3585ae125010915e878cfcbf52f69ac11435d8bac', 'api-native.json': 'ce0ed1e6120f64ca2eb1849c5106ba801b70d680dce9b86f71dc6846afc49f01', 'auth-native.json': '339a03566e9b5d71d6c7622483721a216963c0b97fe5e2208e9b4664c9d3338f', 'abuse-native.json': 'ee3094e6930fdac3bcfc45cfa951644b43931e67ea9a428e7cb143f7378b068d'}}], 'preserve': ['all committed evidence', 'MVP', 'A08 and D09 branches and directories', 'existing recovery and runtime state outside the exact targets']}
OUT=Path('/tmp/luojia-c06-cleanup-20261120.json')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def docker(*args):return subprocess.check_output(['docker','-H','unix:///var/run/docker.sock',*args],text=True).strip()
def containers():
 ids=docker('ps','-q').split()
 if not ids:return {}
 return {x['Id']:{'name':x['Name'],'running':x['State']['Running'],'health':x['State'].get('Health',{}).get('Status')} for x in json.loads(docker('inspect',*ids))}
def main():
 assert os.getuid()==0 and not OUT.exists()
 result={'task_id':'T-C06','result':'FAIL','deleted':[],'checked_at_epoch':time.time(),'long_term_deployments_modified':False}
 try:
  with open('/run/luojia-c06-regression.lock','a+') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   before=containers();projects=[]
   for item in PLAN['items']:
    tree=Path(item['tree']);control=Path(item['control'])
    for path in (tree,control):
     info=path.lstat();assert stat.S_ISDIR(info.st_mode) and info.st_uid==0 and info.st_mode & 0o077==0
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=tree,text=True).strip()==item['source_commit']
    assert subprocess.run(['git','diff','--quiet','HEAD'],cwd=tree).returncode==0
    for name,want in item['report_sha256'].items():assert sha(control/name)==want
    assert sha(item['source_bundle'])==item['source_bundle_sha256'] and sha(item['launcher'])==item['launcher_sha256']
    state=json.loads((control/'execution.json').read_text());assert state['result'] in ('PASS','FAIL') and 'finished_at_epoch' in state
    process=Path('/proc')/str(state['pid'])/'cmdline'
    assert not process.exists() or str(item['launcher']).encode() not in process.read_bytes()
    post=json.loads((control/'postflight.json').read_text());assert post['result']=='PASS' and post['original_containers_preserved'] and not post['own_fixture_containers']
    projects+=post['fixture_projects']
   own=[]
   for project in set(projects):own+=docker('ps','-aq','--filter','label=com.docker.compose.project='+project).split()
   assert not own
   for name in PLAN['targets']:
    path=Path(name);assert path.parent==Path('/tmp') and path.name.startswith('luojia-c06-')
    info=path.lstat();assert info.st_uid==0 and not stat.S_ISLNK(info.st_mode)
   # Preview and all hashes above are complete before the first deletion.
   result['preview']=PLAN['targets'];result['verified_reports']=len(PLAN['items'])
   for name in PLAN['targets']:
    path=Path(name)
    if path.is_dir():shutil.rmtree(path)
    else:path.unlink()
    result['deleted'].append(name)
   after=containers();result['original_containers_preserved']=all(after.get(k)==v for k,v in before.items())
   result['platform_containers']=after;result['own_fixture_containers']=[]
   result['dedicated_job_containers_observed']=subprocess.check_output(['docker','-H','unix:///run/luojia-b04/docker.sock','ps','-aq'],text=True).split()
   result['result']='PASS' if result['original_containers_preserved'] and all(not Path(p).exists() for p in PLAN['targets']) else 'FAIL'
 except Exception as exc:result['error_type']=type(exc).__name__
 fd=os.open(OUT,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'w') as out:json.dump(result,out,indent=2);out.write('\n')
 print(json.dumps({'result':result['result'],'deleted':len(result['deleted'])}),flush=True)
 return result['result']!='PASS'
if __name__=='__main__':raise SystemExit(main())
