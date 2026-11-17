"""Validate truthful source/evidence correspondence; does not grant acceptance."""
import hashlib,json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]

def main():
    handoff=json.loads((ROOT/'docs/planning/ai-handoffs/T-C09/handoff.json').read_text())
    assert handoff['task_id']=='T-C09'
    for check in handoff['checks']:
        if check['evidence_path'] is not None:assert (ROOT/check['evidence_path']).is_file(),check['evidence_path']
    real=ROOT/'docs/acceptance/evidence/T-C09/real-integration.json'
    if real.exists():
        result=json.loads(real.read_text())
        assert result['source_commit']==handoff['source_commit']
        for path,digest in result['source_sha256'].items():
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
            recorded=subprocess.check_output(['git','show',handoff['source_commit']+':'+path],cwd=ROOT)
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
