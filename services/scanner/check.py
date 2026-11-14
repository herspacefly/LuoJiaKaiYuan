"""D08 local delivery checker; no tool process or external service calls."""
import hashlib
import json
from pathlib import Path
import sys

from jsonschema import Draft202012Validator

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE))
from luojia_scanner.engine import profile


def main():
    handoff=json.loads((ROOT/'docs/planning/ai-handoffs/T-D08/handoff.json').read_bytes())
    schema=json.loads((ROOT/'docs/planning/ai-prompts/handoff.schema.json').read_bytes())
    Draft202012Validator(schema).validate(handoff)
    approved=profile()
    for item in handoff['artifacts']:
        if not (ROOT/item['path']).exists():raise ValueError('MISSING_ARTIFACT')
    for dependency in handoff['dependencies']:
        record=json.loads((ROOT/dependency['record_path']).read_bytes())
        if record['source_commit']!=dependency['source_commit']:raise ValueError('DEPENDENCY_DRIFT')
    if handoff['readiness']['acceptance_ready']:
        if handoff['blockers'] or not any(r['decision']=='approved' for r in handoff['reviews']):
            raise ValueError('INVALID_ACCEPTANCE_CLAIM')
        if any(c['result'] in ('FAIL','BLOCKED','NOT_RUN') for c in handoff['checks']):
            raise ValueError('MISSING_REQUIRED_CHECK')
    files=list(HERE.rglob('*.py'))+list((HERE/'luojia_scanner/profiles').iterdir())
    files+=list((ROOT/'tests/regression/secret_scanning').glob('*.py'))
    files+=[HERE/'luojia_scanner/protocol.schema.json']
    sources={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)
             if '.local' not in p.parts and '__pycache__' not in p.parts}
    report={'task_id':'T-D08','kind':'document_static_only','result':'PASS',
            'profile_digest':approved.digest,'source_sha256':sources,
            'handoff_schema':'PASS','dependencies':'SOURCE_RECORD_MATCH',
            'real_scan':('PASS' if any(c['kind']=='real_integration' and c['result']=='PASS' for c in handoff['checks']) else 'NOT_RUN'),
            'independent_review':('USER_ACCEPTED_AUTHOR_SELF_CHECK' if any('作者' in r['role'] and r['decision']=='approved' for r in handoff['reviews']) else 'NOT_RUN')}
    print(json.dumps(report,indent=2,ensure_ascii=False))


if __name__=='__main__':main()
