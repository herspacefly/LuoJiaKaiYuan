#!/usr/bin/env python3
"""Read-only T-A06 syntax, evidence, source and handoff consistency checks."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

import jsonschema

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
HANDOFF = ROOT / 'docs/planning/ai-handoffs/T-A06'


def check():
    paths = [p for directory in (HERE, HANDOFF) for p in directory.rglob('*')
             if p.is_file() and '.local' not in p.parts and '__pycache__' not in p.parts]
    links = 0
    for path in paths:
        if path.suffix == '.pyc':
            continue
        raw = path.read_bytes()
        text = raw.decode('utf-8')
        assert raw.endswith(b'\n') and b'\r' not in raw, 'UTF8_LF: ' + path.name
        if path.suffix != '.patch':
            assert all(x == x.rstrip() for x in text.splitlines()), 'WHITESPACE: ' + path.name
        if path.suffix == '.py':
            ast.parse(text, str(path))
        if path.suffix == '.json':
            json.loads(text)
        if path.suffix == '.md':
            for target in re.findall(r'\[[^\]]*\]\(([^)\s]+)\)', text):
                if re.match(r'^[A-Za-z][A-Za-z0-9+.-]*:', target) or target.startswith('#'):
                    continue
                destination = (path.parent / unquote(target.split('#')[0])).resolve()
                assert destination.is_relative_to(ROOT) and destination.exists(), 'LINK: ' + target
                links += 1
    handoff = json.loads((HANDOFF / 'handoff.json').read_text())
    schema = json.loads((ROOT / 'docs/planning/ai-prompts/handoff.schema.json').read_text())
    jsonschema.Draft202012Validator(schema).validate(handoff)
    assert handoff['task_id'] == 'T-A06'
    for artifact in handoff['artifacts']:
        target = (ROOT / artifact['path']).resolve()
        assert target.is_relative_to(ROOT) and target.is_file(), 'MISSING_ARTIFACT'
    for item in handoff['checks']:
        if item['result'] in ('PASS', 'FAIL'):
            assert item['evidence_path'] and (ROOT / item['evidence_path']).is_file(), 'MISSING_EVIDENCE'
    review = (HERE / 'review.md').read_text()
    reviewed = re.findall(r'^\| `([^`]+)` \| `([0-9a-f]{64})` \|$', review, re.M)
    assert len(reviewed) == 9, 'REVIEW_BINDINGS'
    for name, expected in reviewed:
        assert hashlib.sha256((HERE / name).read_bytes()).hexdigest() == expected, 'REVIEWED_BYTES_CHANGED: ' + name
    # Known current failures must remain visible; this check cannot turn tests green.
    ci = json.loads((HERE / 'runs/ci-20261115/ci-suite.json').read_text())
    local = json.loads((HERE / 'runs/core-local-20261115/core-results.json').read_text())
    server = json.loads((HERE / 'runs/core-server-20261115/core-results.json').read_text())
    assert ci['result'] == 'FAIL' and local['result'] == 'FAIL' and server['result'] == 'FAIL'
    assert handoff['readiness']['acceptance_ready'] is False and handoff['status'] != 'done', 'FALSE_ACCEPTANCE'
    assert any(x['result'] == 'FAIL' for x in handoff['checks']), 'FAILURE_HIDDEN'
    result = subprocess.run(['git', 'apply', '--check', str(HERE / 'coordination.patch')], cwd=ROOT,
                            capture_output=True, text=True)
    assert result.returncode == 0, 'UNAPPLICABLE_COORDINATION_PATCH'
    return {'result': 'PASS', 'kind': 'document', 'files': len(paths), 'local_links': links,
            'reviewed_source_bindings': len(reviewed), 'real_integration': 'FAIL_SEE_RUN_REPORTS',
            'note': 'Checks delivery consistency only; does not pass CI, D02 or overall acceptance'}


if __name__ == '__main__':
    print(json.dumps(check(), ensure_ascii=False))
