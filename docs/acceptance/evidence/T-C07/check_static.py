"""Reproducible C07 document checks; no platform requests or fixture execution."""
import ast
import hashlib
import json
from pathlib import Path
import re
import sys
import tomllib
from urllib.parse import unquote

import jsonschema

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / 'docs/acceptance/evidence/T-C07/shared-demo/static.json'
SCOPES = ('services/integration/c07', 'docs/contracts/c07-experiment',
          'docs/acceptance/evidence/T-C07', 'docs/planning/ai-handoffs/T-C07')


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def check():
    paths = sorted(p for scope in SCOPES for p in (ROOT / scope).rglob('*')
                   if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc')
    hashes = {}
    for p in paths:
        raw = p.read_bytes()
        text = raw.decode('utf-8')
        assert b'\r' not in raw and raw.endswith(b'\n'), f'UTF8_LF: {p.relative_to(ROOT)}'
        assert all(line == line.rstrip() for line in text.splitlines()), f'WHITESPACE: {p.relative_to(ROOT)}'
        if p.suffix == '.py':
            ast.parse(text, filename=str(p.relative_to(ROOT)))
            if 'services' in p.parts:
                hashes[str(p.relative_to(ROOT))] = hashlib.sha256(raw).hexdigest()
        elif p.suffix == '.json':
            load(p)
        elif p.suffix == '.toml':
            tomllib.loads(text)
            hashes[str(p.relative_to(ROOT))] = hashlib.sha256(raw).hexdigest()
        if p.suffix == '.md':
            for dest in re.findall(r'\[[^\]]*\]\(([^)\s]+)\)', text):
                if re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', dest) or dest.startswith('#'):
                    continue
                target = (p.parent / unquote(dest.split('#')[0])).resolve()
                assert target.is_relative_to(ROOT) and (target.exists() or target == OUT), f'LOCAL_LINK: {p.relative_to(ROOT)}'
    contract = ROOT / 'docs/contracts/c07-experiment'
    for name in ('manifest', 'observation'):
        schema = load(contract / f'{name}.schema.json')
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.Draft202012Validator(schema).validate(load(contract / f'{name}.example.json'))
    handoff = load(ROOT / 'docs/planning/ai-handoffs/T-C07/handoff.json')
    jsonschema.Draft202012Validator(load(ROOT / 'docs/planning/ai-prompts/handoff.schema.json')).validate(handoff)
    for artifact in handoff['artifacts']:
        p = ROOT / artifact['path']
        assert p.is_file() or p == OUT, 'ARTIFACT_MISSING'
    for dep in handoff['dependencies']:
        if dep['satisfied']:
            record = load(ROOT / dep['record_path'])
            assert record['source_commit'] == dep['source_commit'] and record['status'] == 'done', 'DEPENDENCY_MISMATCH'
    catalog = load(contract / 'cases.json')
    cases, entries = catalog['cases'], catalog['entries']
    assert len(cases) == 37 and len(entries) == len(set(entries)) == 21, 'CATALOG_COUNT'
    assert len({c['id'] for c in cases}) == 37, 'DUPLICATE_CASE'
    assert set(entries) <= {c['entry'] for c in cases}, 'UNCOVERED_ENTRY'
    security = (ROOT / 'docs/acceptance/security-cases.md').read_text()
    for c in cases:
        assert c['entry'] in entries and set(c['requires']) == {'T-B02', 'T-B04', 'T-C01', 'T-D03'}, 'CASE_DEPENDENCIES'
        for item in c['scenarios']:
            if item.startswith('SC-'):
                assert item in security, 'UNKNOWN_SECURITY_CASE'
    manifest = load(contract / 'manifest.example.json')
    assert manifest['confirmed_test_target'] is False and manifest['dependencies']['T-B04'] is None, 'EXAMPLE_ARMED'
    native = ROOT / manifest['inventory']['path']
    assert hashlib.sha256(native.read_bytes()).hexdigest() == manifest['inventory']['sha256'], 'NATIVE_INVENTORY_DIGEST'
    test_log = (ROOT / 'docs/acceptance/evidence/T-C07/shared-demo/unit-tests.txt').read_text()
    match = re.search(r'Ran ([0-9]+) tests in [0-9.]+s\s+OK\s*$', test_log)
    assert match and int(match.group(1)) >= 50, 'TEST_EVIDENCE'
    live = ROOT / 'docs/acceptance/evidence/T-C07/shared-demo'
    experiment = load(live / 'experiment.json')
    assert experiment['result'] == 'CAPABILITY_EXPERIMENT_RECORDED', 'EXPERIMENT_INCOMPLETE'
    assert experiment['production_authorization'] is False and experiment['cleanup']['containers_remaining'] == 0, 'UNSAFE_LIVE_CLAIM'
    script = ROOT / 'services/integration/c07/server_experiment.py'
    assert experiment['admission']['source_sha256'] == hashlib.sha256(script.read_bytes()).hexdigest(), 'LIVE_SOURCE_DRIFT'
    for name in ('closed-entries.json', 'closed-after.json'):
        closed = load(live / name)
        assert closed['result'] == 'PASS_CLOSED_BOUNDARY_ONLY' and closed['production_authorization'] is False, 'CLOSED_BOUNDARY_FAILED'
        assert closed['platform_before'] == closed['platform_after'] and len(closed['observations']) == 21, 'PLATFORM_OR_INVENTORY_DRIFT'
    inventory = load(live / 'entry-inventory.json')
    assert {c['case_id'] for c in inventory['cases']} == {c['id'] for c in cases}, 'CASE_INVENTORY_MISMATCH'
    assert {c['entry'] for c in inventory['entries']} == set(entries), 'ENTRY_INVENTORY_MISMATCH'
    return {'result': 'PASS', 'base_commit': handoff['base_commit'], 'tests': int(match.group(1)),
            'cases': 37, 'entries': 21, 'checks': ['AST/JSON/TOML/UTF8/LF/whitespace',
            'relative links', 'manifest/observation/handoff full Schema',
            'artifact paths and accepted dependency SHAs', 'catalog/SC mappings',
            'unarmed example and D03 native inventory hash', 'current service test log'],
            'real_integration': 'SEE_SHARED_DEMO_REPORTS', 'sha256': hashes}


if __name__ == '__main__':
    try:
        result = check()
    except (AssertionError, ValueError, OSError, SyntaxError, jsonschema.ValidationError) as exc:
        result = {'result': 'FAIL', 'check': type(exc).__name__, 'real_integration': 'NOT_RUN'}
        OUT.write_text(json.dumps(result, indent=2) + '\n')
        print('FAIL', type(exc).__name__, file=sys.stderr)
        sys.exit(1)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print('PASS: C07 static checks; real integration recorded separately')
