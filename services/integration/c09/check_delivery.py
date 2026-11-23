"""Validate truthful source/evidence correspondence; does not grant acceptance."""
import base64,hashlib,json,subprocess,tempfile
from contextlib import contextmanager
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]

@contextmanager
def source_repository(source):
    if subprocess.run(['git','cat-file','-e',source+'^{commit}'],cwd=ROOT,stderr=subprocess.DEVNULL).returncode==0:
        yield ROOT
        return
    # Squash merge and authorized branch cleanup must not destroy verification
    # provenance. Restore archived objects only in a disposable bare repository.
    evidence=ROOT/'docs/acceptance/evidence/T-C09'
    meta=json.loads((evidence/'source-history.json').read_text())
    assert meta['source_commit']==source
    raw=base64.b64decode((evidence/'source-history.bundle.base64').read_bytes())
    assert hashlib.sha256(raw).hexdigest()==meta['bundle_sha256']
    with tempfile.TemporaryDirectory(prefix='c09-source-check-') as folder:
        folder=Path(folder);bare=folder/'objects.git';bundle=folder/'source.bundle';bundle.write_bytes(raw)
        subprocess.run(['git','clone','--quiet','--bare','--shared',str(ROOT),str(bare)],check=True)
        subprocess.run(['git','bundle','verify',str(bundle)],cwd=bare,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        subprocess.run(['git','fetch','--quiet',str(bundle),'HEAD'],cwd=bare,check=True)
        assert subprocess.check_output(['git','rev-parse','FETCH_HEAD'],cwd=bare,text=True).strip()==source
        yield bare

def main():
    handoff=json.loads((ROOT/'docs/planning/ai-handoffs/T-C09/handoff.json').read_text())
    assert handoff['task_id']=='T-C09'
    for check in handoff['checks']:
        if check['evidence_path'] is not None:assert (ROOT/check['evidence_path']).is_file(),check['evidence_path']
    real=ROOT/handoff.get('integration_evidence','docs/acceptance/evidence/T-C09/real-integration.json')
    if handoff['readiness']['integration_ready']:
        assert real.is_file(),'Current integration evidence required'
    if real.exists():
        result=json.loads(real.read_text())
        assert result['source_commit']==handoff['source_commit']
        if any(hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=digest for path,digest in result['source_sha256'].items()):
            import importlib.util
            spec=importlib.util.spec_from_file_location('c06_evidence',ROOT/'services/integration/c06/evidence.py')
            successor=importlib.util.module_from_spec(spec);spec.loader.exec_module(successor)
            successor.verify_successor(ROOT,result['source_commit'],result['source_sha256'])
        with source_repository(handoff['source_commit']) as repository:
            for path,digest in result['source_sha256'].items():
                recorded=subprocess.check_output(['git','show',handoff['source_commit']+':'+path],cwd=repository)
                assert hashlib.sha256(recorded).hexdigest()==digest,path
        if handoff['readiness']['integration_ready']:
            assert result['result']=='PASS' and result['cleanup']=='PASS' and result['original_containers_preserved']
            assert all(item['result']=='PASS' for item in result['cases'])
            for observation in result['c09']['native_observations']:
                assert set(observation['entries'])==set(result['c09']['inventory']['enabled'])
                assert all(value['verified'] for value in observation['entries'].values())
    if handoff['readiness']['acceptance_ready']:
        assert handoff['reviews'] and all(r['decision']=='approved' and r.get('record') for r in handoff['reviews'])
    else:assert handoff['status']!='done'
    print('PASS: source/evidence/handoff correspondence; acceptance is separately recorded')

if __name__=='__main__':main()
