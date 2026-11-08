"""Check T-D03 docs, C01 double schema and handoff. No platform/security verdicts."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import sys
import tempfile

from generate import HERE, ROOT, generate, json_bytes


def catalog(manifest, output):
    lines = ['# T-D03 逐例预期清单', '',
             '由固定 manifest 生成；下列均为预期，真实扫描/平台行为全部 `NOT_RUN`。',
             '完整 blob OID、SHA-256、字节数和 ref 见 [expected-manifest.json](expected-manifest.json)。', '',
             '| ID | 类型 / 规则 | 预期 | 固定 commit SHA | 场景 |',
             '| --- | --- | --- | --- | --- |']
    for row in manifest['cases']:
        lines.append('| ' + ' | '.join([row['id'], row['category'] + ' / ' + row.get('rule_id', '—'),
                                       row['expected'], row['commit_sha'], ', '.join(row['security_cases'])]) + ' |')
    for filename, title in [('transactions.json', '接收事务'), ('reports-double.json', '报告与情报替身'),
                            ('path-probes.json', '路径字符串探针')]:
        data = json.loads((output / filename).read_bytes())
        rows = data if isinstance(data, list) else data['cases']
        lines += ['', '## ' + title, '', '| ID / 路径 | 预期 |', '| --- | --- |']
        for i, row in enumerate(rows):
            label = row.get('id', json.dumps(row.get('path', str(i)), ensure_ascii=False))
            lines.append('| ' + label.replace('|', '\\|') + ' | ' + row['expected'] + ' |')
    return ('\n'.join(lines) + '\n').encode()


def run():
    from jsonschema import Draft202012Validator, FormatChecker, RefResolver
    handoff_path = ROOT / 'docs/planning/ai-handoffs/T-D03/handoff.json'
    schema = json.loads((ROOT / 'docs/planning/ai-prompts/handoff.schema.json').read_bytes())
    handoff = json.loads(handoff_path.read_bytes())
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(handoff)
    assert handoff['task_id'] == 'T-D03' and not handoff['readiness']['acceptance_ready']
    assert handoff['status'] != 'done' and all(r['decision'] == 'pending' for r in handoff['reviews'])
    for item in handoff['artifacts']:
        path = (ROOT / item['path']).resolve()
        assert path.is_relative_to(ROOT) and path.is_file(), item['path']
    for dependency in handoff['dependencies']:
        record = json.loads((ROOT / dependency['record_path']).read_bytes())
        assert record['task_id'] == dependency['task_id'] and record['status'] == 'done'
        assert dependency['source_commit'] == record['source_commit'] and dependency['satisfied']
    links = 0
    markdown = list(HERE.glob('*.md')) + list(handoff_path.parent.glob('*.md'))
    for path in markdown:
        raw = path.read_bytes()
        assert raw.endswith(b'\n') and b'\r' not in raw
        assert all(line == line.rstrip() for line in raw.decode().splitlines()), str(path)
        for target in re.findall(r'\[[^\]\n]+\]\(([^\s)]+)\)', raw.decode()):
            if re.match(r'^[a-zA-Z]+:', target) or target.startswith('#'):
                continue
            assert (path.parent / target.split('#')[0]).exists(), target
            links += 1
    protocol = json.loads((ROOT / 'docs/contracts/v1-draft/protocol.schema.json').read_bytes())
    report_validator = Draft202012Validator({'$ref': '#/$defs/Report'},
                                           resolver=RefResolver.from_schema(protocol),
                                           format_checker=FormatChecker())
    report_cases = []
    with tempfile.TemporaryDirectory(prefix='luojia-d03-static-') as temp:
        output = Path(temp) / 'fixture'
        manifest = generate(output)
        assert json_bytes(manifest) == (HERE / 'expected-manifest.json').read_bytes()
        assert catalog(manifest, output) == (HERE / 'CATALOG.md').read_bytes()
        for row in json.loads((output / 'reports-double.json').read_bytes())['cases']:
            if 'report' in row:
                valid = not list(report_validator.iter_errors(row['report']))
                assert valid == (row['schema_expected'] == 'valid'), row['id']
                report_cases.append({'id': row['id'], 'schema_valid': valid,
                                     'expected': row['schema_expected'], 'result': 'PASS'})
    inputs = sorted(list(HERE.glob('*.py')) + list(HERE.glob('*.json')) +
                    list(HERE.glob('*.md')) + list(HERE.glob('*.lock')))
    return {'result': 'PASS', 'kind': 'document_and_schema_only', 'links_checked': links,
            'report_schema_cases': report_cases, 'handoff_schema': 'PASS',
            'jsonschema_version': importlib.metadata.version('jsonschema'),
            'inputs_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
            'real_scan': 'NOT_RUN', 'platform': 'NOT_RUN', 'dynamic_probes': 'NOT_RUN',
            'independent_review': 'NOT_RUN'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    try:
        result = run()
    except Exception as error:
        result = {'result': 'FAIL', 'error_type': type(error).__name__, 'detail': str(error)}
    args.report.write_bytes(json_bytes(result))
    print('T-D03 document/schema check: ' + result['result'])
    return 0 if result['result'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
