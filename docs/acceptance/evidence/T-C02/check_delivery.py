#!/usr/bin/env python3
"""Offline C02 artifact, source binding, JSON Schema and evidence checks."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tomllib

import jsonschema

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = Path(__file__).resolve().parent


def check():
    handoff = json.loads((ROOT/'docs/planning/ai-handoffs/T-C02/handoff.json').read_text())
    schema = json.loads((ROOT/'docs/planning/ai-prompts/handoff.schema.json').read_text())
    jsonschema.Draft202012Validator(schema).validate(handoff)
    paths = {ROOT/a['path'] for a in handoff['artifacts']}
    paths.update((ROOT/'docs/planning/ai-handoffs/T-C02').glob('*'))
    paths.update((ROOT/'services/integration').rglob('*.py'))
    paths = {p for p in paths if '.local' not in p.parts and '__pycache__' not in p.parts}
    for p in paths:
        assert p.is_file(), 'missing artifact: '+str(p.relative_to(ROOT))
        raw = p.read_bytes(); text = raw.decode('utf-8')
        assert b'\r' not in raw and raw.endswith(b'\n'), 'encoding/newline: '+p.name
        if p.suffix in ('.md', '.py', '.json', '.toml'):
            assert all(line == line.rstrip() for line in text.splitlines()), 'trailing whitespace: '+p.name
        if p.suffix == '.py': ast.parse(text)
        if p.suffix == '.json': json.loads(text)
        if p.suffix == '.toml': tomllib.loads(text)
        if p.suffix == '.md':
            for target in re.findall(r'\[[^\]]*\]\(([^\s)]+)\)', text):
                if re.match(r'[a-zA-Z]+:', target) or target.startswith('#'): continue
                target = target.split('#')[0]
                assert (p.parent/target).resolve().exists(), 'broken link: '+target
    real = json.loads((EVIDENCE/'real-integration.json').read_text())
    assert real['result'] == real['baseline']['result'] == real['revoked']['result'] == real['faults']['result'] == real['cleanup']['result'] == 'PASS'
    assert real['source_commit'] == handoff['source_commit']
    assert real['revocation']['same_original_token_used'] is True
    assert all(c['result'] == 'PASS' for c in real['baseline']['cases'] + real['revoked']['cases'] + real['faults']['cases'] + real['checks'])
    for name, digest in real['tested_file_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == digest, 'changed tested file: '+name
        committed = subprocess.run(['git', '-C', str(ROOT), 'show', real['source_commit']+':'+name], capture_output=True, check=True).stdout
        assert hashlib.sha256(committed).hexdigest() == digest, 'source SHA mismatch: '+name
    assert 'OK' == (EVIDENCE/'protocol-tests.txt').read_text().splitlines()[-1]
    count = int(re.search(r'Ran (\d+) tests', (EVIDENCE/'protocol-tests.txt').read_text())[1])
    return {'result': 'PASS', 'source_commit': handoff['source_commit'], 'unit_protocol_tests': count,
            'real_integration': 'PASS', 'real_scope': real['scope'], 'artifacts_checked': len(paths),
            'checks': ['Python AST', 'JSON/TOML', 'UTF8/LF/format', 'relative links', 'full handoff schema',
                       'artifact existence', 'real reports all PASS', 'same revoked credential', 'tested source SHA and file hashes'],
            'sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in sorted(paths) if p.suffix == '.py' and 'services/integration' in str(p)}}


if __name__ == '__main__':
    result = check()
    (EVIDENCE/'verification.json').write_text(json.dumps(result, indent=2, ensure_ascii=False)+'\n')
    print('PASS:', result['unit_protocol_tests'], 'unit/protocol tests; real integration/source/artifacts verified')
