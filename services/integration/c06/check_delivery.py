"""Artifact and source consistency only; never manufacture release acceptance."""
import hashlib,json,subprocess
from pathlib import Path
import jsonschema
ROOT=Path(__file__).resolve().parents[3];E=ROOT/'docs/acceptance/evidence/T-C06'
def read(p):return json.loads(p.read_text())
def verify_source(report):
    commit=report['source_commit'];subprocess.run(['git','cat-file','-e',commit+'^{commit}'],cwd=ROOT,check=True)
    for name,want in report['source_sha256'].items():
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        assert hashlib.sha256(subprocess.check_output(['git','show',commit+':'+name],cwd=ROOT)).hexdigest()==want,name

def main():
    h=read(ROOT/'docs/planning/ai-handoffs/T-C06/handoff.json');jsonschema.validate(h,read(ROOT/'docs/planning/ai-prompts/handoff.schema.json'))
    for name,want in read(E/'index.json')['sha256'].items():
        assert Path(name).name==name
        assert hashlib.sha256((E/name).read_bytes()).hexdigest()==want,name
    for name,count in [('unit.txt',35),('client-regression.txt',44),('c03-regression.txt',44),('c04-regression.txt',75),('c08-regression.txt',71),('c09-regression.txt',49)]:
        s=(E/name).read_text();assert f'Ran {count} tests in ' in s and s.rstrip().endswith('OK'),name
    for mode in ['api','auth','abuse']:
        d=read(E/(mode+'-native.json'));assert d['result']=='PASS' and d['source_commit']==h['source_commit'];verify_source(d);n=d['native'];assert n['result']=='PASS'
        if mode=='api':assert n['baseline']['result']==n['revoked']['result']=='PASS' and n['cleanup']['result']=='PASS' and n['faults']['result']=='PASS'
        else:assert n['cleanup']=='PASS' and n['original_containers_preserved'] is True and all(x['result']=='PASS' for x in n['cases'])
    for name in ['api-first-failure.json','api-second-failure.json']:
        d=read(E/name);assert d['result']=='FAIL' and d['native']['cleanup']['result']=='PASS';verify_source(d)
    cleanup=read(E/'cleanup.json');assert cleanup['result']=='PASS' and cleanup['long_term_deployments_modified'] is False
    for mode in ['api','auth','abuse']:assert cleanup['raw_report_sha256']['c06-'+mode+'-r3.json']==hashlib.sha256((E/(mode+'-native.json')).read_bytes()).hexdigest()
    post=read(E/'postflight.json');assert not post['dedicated_jobs'] and not post['own_tracked_diff']
    assert len(post['platform_containers'])==3 and all('(healthy)' in x['status'] for x in post['platform_containers'])
    for name in ['services/integration/luojia_gitea/client.py','services/integration/c04/c04/ledger.py','services/integration/c06/verify_real.py']:
        want=subprocess.check_output(['git','show',h['source_commit']+':'+name],cwd=ROOT);assert (ROOT/name).read_bytes()==want,name
    assert len(h['dependencies'])==5 and all(d['satisfied'] for d in h['dependencies'])
    assert 'AssertionError: services/integration/c04/c04/ledger.py' in (E/'historical-byte-refusal.txt').read_text()
    # A historical closeout does not grant acceptance to different runtime bytes.
    if not any(r['decision']=='approved' and r['source_commit']==h['source_commit'] for r in h['reviews']):
        assert h['readiness']['acceptance_ready'] is False and h['status']!='done'
    for artifact in h['artifacts']:assert (ROOT/artifact['path']).is_file()
    for check in h['checks']:
        if check['evidence_path']:assert (ROOT/check['evidence_path']).is_file()
    print(json.dumps({'result':'PASS','kind':'C06 artifact/source consistency','acceptance_ready':h['readiness']['acceptance_ready'],'historical_C08_runtime_acceptance':'NOT_REUSED'}))
if __name__=='__main__':main()
