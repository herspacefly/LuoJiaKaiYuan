"""D05 static handoff/profile/source checks. Does not execute a scanner."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'services/scanner'))
from luojia_scanner.supply.sast import profile
from jsonschema import Draft202012Validator


def run():
    handoff = json.loads((ROOT / 'docs/planning/ai-handoffs/T-D05/handoff.json').read_text())
    Draft202012Validator(json.loads((ROOT / 'docs/planning/ai-prompts/handoff.schema.json').read_text())).validate(handoff)
    lock, pin = profile()
    for item in handoff['artifacts']:
        assert (ROOT / item['path']).exists(), 'missing artifact'
    for dep in handoff['dependencies']:
        record = json.loads((ROOT / dep['record_path']).read_text())
        assert record['source_commit'] == dep['source_commit'], 'dependency source drift'
    names = subprocess.check_output(['git', 'ls-files', '--cached', '--others', '--exclude-standard'], cwd=ROOT, text=True).splitlines()
    selected = [n for n in names if (n.startswith('services/scanner/') or n.startswith('docs/acceptance/evidence/T-D05/') or n.startswith('docs/planning/ai-handoffs/T-D05/'))]
    for name in selected:
        path = ROOT / name
        if path.suffix == '.md':
            for target in re.findall(r'\]\(([^)]+)\)', path.read_text()):
                if '://' not in target and not target.startswith('#'):
                    assert (path.parent / target.split('#')[0]).exists(), 'broken markdown link: ' + name
    return {'task_id': 'T-D05', 'kind': 'document_static_only', 'result': 'PASS',
            'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
            'profile_digest': pin, 'profile_state': lock['state'],
            'source_sha256': {n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest() for n in sorted(set(selected)) if (ROOT / n).is_file()},
            'real_scan': 'NOT_ATTESTED_BY_STATIC_CHECK', 'independent_review': 'NOT_ATTESTED_BY_AUTHOR'}


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--report', required=True); args = p.parse_args()
    result = run(); Path(args.report).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print('T-D05 static: PASS; real scan/review are independent evidence')
