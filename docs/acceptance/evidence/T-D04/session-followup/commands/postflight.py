import json,pathlib,sys,time,ssl,urllib.request,hashlib,os
task=pathlib.Path('/opt/luojia/d04-review-20261116-final')
sys.path.insert(0,str(task/'infra/runner'))
import demo,restart_probe as r
assert json.loads((task/'execution.json').read_text())['result']=='PASS'
result={'result':'FAIL','source_commit':'fc6ac8028e6a8f4eb7b638d325b597742505a450','commands':[]}
def run(argv):
 result['commands'].append(argv)
 return demo.run(argv,timeout=12)
project,platform=demo.platform_snapshot()
previous=json.loads((task/'real-results.json').read_text())
current=r.collect_settled_network_snapshot()
result['network_differences']=r.network_diff(previous['host_network']['after'],current)
assert result['network_differences']==[]
ca=task/'platform-public-ca-fc6ac80.crt'
assert not ca.exists()
pem=run(['docker','--host','unix:///var/run/docker.sock','exec',platform['caddy']['id'],'cat','/data/caddy/pki/authorities/local/root.crt'])
assert pem.startswith('-----BEGIN CERTIFICATE-----') and 'PRIVATE KEY' not in pem
ca.write_text(pem+'\n');ca.chmod(0o600)
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=str(ca))))
with opener.open('https://localhost:8443/api/healthz',timeout=8) as response:
 result['https_health']={'url':'https://localhost:8443/api/healthz','status':response.status,'ca_sha256':hashlib.sha256(ca.read_bytes()).hexdigest(),'body':json.loads(response.read(65536))}
 assert response.status==200
result['platform']=platform
result['services']={name:run(['systemctl','is-active',name]).strip() for name in ['docker','luojia-b04-docker','luojia-b04-containerd']}
result['runtime_remaining']=run(['docker','--host','unix:///run/luojia-b04/docker.sock','ps','-aq']).split()
result['b04_paused']=pathlib.Path('/var/lib/luojia-b04-controller/paused.json').exists()
result['private_bridge_phase']=json.loads(pathlib.Path('/var/lib/luojia-b04-network/bridge.json').read_text())['phase']
result['finished_at_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
assert not result['runtime_remaining'] and not result['b04_paused'] and result['private_bridge_phase']=='active' and all(v=='active' for v in result['services'].values())
result['result']='PASS'
p=task/'postflight.json';assert not p.exists();p.write_text(json.dumps(result,indent=2)+'\n');p.chmod(0o600)
print(json.dumps({'result':result['result'],'network_differences':result['network_differences'],'runtime_remaining':result['runtime_remaining'],'health_status':result['https_health']['status']}))
