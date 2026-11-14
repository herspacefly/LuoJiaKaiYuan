"""Read-only C03 delivery verifier. Does not run Docker or change reports."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[3]
EVIDENCE=ROOT/'docs/acceptance/evidence/T-C03'


def check():
    handoff=json.loads((ROOT/'docs/planning/ai-handoffs/T-C03/handoff.json').read_text())
    assert handoff['task_id']=='T-C03'
    approved=[r for r in handoff['reviews'] if r['decision']=='approved' and r['source_commit']==handoff['source_commit'] and r['record']]
    if handoff['readiness']['acceptance_ready'] or handoff['status']=='done':
        assert approved, 'Independent review of this exact source is required'
    for item in handoff['artifacts']:
        path=ROOT/item['path']
        assert path.is_file(),item['path']
        raw=path.read_bytes()
        assert b'\r' not in raw and raw.endswith(b'\n'),item['path']
        text=raw.decode()
        assert all(line==line.rstrip() for line in text.splitlines()),item['path']
        if path.suffix=='.py': ast.parse(text)
        if path.suffix=='.json': json.loads(text)
    tests=(EVIDENCE/'local-tests.txt').read_text()
    count=int(re.search(r'Ran (\d+) tests',tests)[1])
    assert count>=37 and tests.rstrip().endswith('OK')
    report_path=EVIDENCE/'real-integration.json'
    if report_path.exists():
        real=json.loads(report_path.read_text())
        assert real['result']==real['cleanup']=='PASS'
        assert real['original_containers_preserved'] is True
        assert real['cases'] and all(c['result']=='PASS' for c in real['cases'])
        for name,value in real['source_sha256'].items():
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==value,'Changed real-tested artifact: '+name
            raw=subprocess.check_output(['git','show',real['source_commit']+':'+name],cwd=ROOT)
            assert hashlib.sha256(raw).hexdigest()==value,'Source commit mismatch: '+name
        assert handoff['source_commit']==real['source_commit']
        real_result='PASS'
    else:
        real_result='NOT_RUN'
        assert not handoff['readiness']['integration_ready']
    return {'result':'PASS','local_tests':count,'real_integration':real_result,
            'acceptance':'PENDING_NON_AUTHOR_REVIEW','artifacts':len(handoff['artifacts'])}


if __name__=='__main__': print(json.dumps(check(),indent=2))
