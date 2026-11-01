#!/usr/bin/env python3
"""Read-only W1 document/Schema/design checks. Never a production policy gate."""
import argparse
import copy
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys
from datetime import datetime, timezone

try:
    from jsonschema import Draft202012Validator, FormatChecker
except ImportError:
    sys.exit('FAIL: existing jsonschema is required; nothing installed or skipped')

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / 'docs/acceptance/evidence/T-A10'
PLAN = ROOT / 'docs/security/code-security-plan.md'
CRITERIA = ROOT / 'docs/acceptance/criteria.md'
CASES = ROOT / 'docs/acceptance/security-cases.md'
BACKLOG = ROOT / 'docs/planning/backlog.md'
HANDOFF = ROOT / 'docs/planning/ai-handoffs/T-A10/handoff.json'
VERSION = 'a10-policy-v0.1-draft'
FORMAT = FormatChecker()


@FORMAT.checks('date-time', raises=(ValueError, TypeError))
def utc_datetime(value):
    # jsonschema's optional RFC3339 extra is absent here. Do not silently skip dates.
    if not isinstance(value, str):
        return True  # the Schema's type constraint handles this
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z', value):
        return False
    datetime.fromisoformat(value[:-1] + '+00:00')
    return True



def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text())


def expand_ids(cell):
    """Read the numeric user-item cells, including en-dash ranges."""
    ids = set()
    for match in re.finditer(r'(\d{2})(?:[–-](\d{2}))?', cell):
        a, b = match.groups()
        ids.update(range(int(a), int(b or a) + 1))
    return ids


def mapping_check(plan, case_text):
    tasks = set(re.findall(r'T-[ABCD]\d{2}', BACKLOG.read_text()))
    criteria = set(re.findall(r'^## (AC-[A-Z]+)', CRITERIA.read_text(), re.M))
    special = {}
    for line in case_text.splitlines():
        cells = [v.strip() for v in line.strip('|').split('|')]
        if cells and re.fullmatch(r'SC-\d{2}', cells[0]):
            require(cells[0] not in special, 'duplicate special case')
            special[cells[0]] = expand_ids(cells[1])
    require(len(special) >= 43, 'missing original security cases')
    rows = []
    for line in plan.splitlines():
        cells = [v.strip() for v in line.strip('|').split('|')]
        if not cells or not re.fullmatch(r'\d{2}', cells[0]):
            continue
        require(len(cells) == 7, '24-item row must include SC mapping')
        item = int(cells[0])
        ts = re.findall(r'T-[ABCD]\d{2}', cells[4])
        ac = re.findall(r'AC-[A-Z]+', cells[5])
        sc = re.findall(r'SC-\d{2}', cells[6])
        require(ts and set(ts) <= tasks, f'item {item}: unknown or empty task')
        require(ac and set(ac) <= criteria, f'item {item}: unknown or empty AC')
        require(sc and set(sc) <= special.keys(), f'item {item}: unknown or empty SC')
        require(all(item in special[c] for c in sc), f'item {item}: wrong SC user-item coverage')
        rows.append(dict(item=f'{item:02}', tasks=ts, acceptance=ac, security_cases=sc))
    require([r['item'] for r in rows] == [f'{n:02}' for n in range(1, 25)], '01-24 order/uniqueness/coverage')
    return rows


def validate(schema, record):
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FORMAT).validate(record)


def schema_checks(schema, example):
    validate(schema, example)
    require(example['state'] == 'pending_review', 'example must not pretend actual approval')
    approved = dict(example, state='approved', approved_by='example-A', reviewed_by='example-D',
                    approved_at='2026-11-01T00:00:00Z')
    validate(schema, approved)
    mutations = [
        ('wildcard_repo', {'repository_id': '*'}),
        ('wildcard_rule', {'rule_or_advisory': 'all-*'}),
        ('missing_head', {'head_sha': None}),
        ('missing_candidate', {'candidate_tree_oid': None}),
        ('missing_policy', {'policy_digest': None}),
        ('missing_review', {'reviewed_by': None}),
        ('missing_approver', {'approved_by': None}),
        ('real_secret_classification', {'classification': 'real_secret'}),
        ('known_malicious_classification', {'classification': 'known_malicious'}),
        ('not_single_use', {'single_use': False}),
        ('receive_without_refs', {'phase': 'receive'}),
        ('bad_datetime', {'expires_at': '2026-02-30T00:00:00Z'}),
        ('unknown_field', {'skip_all': True}),
    ]
    for name, changes in mutations:
        bad = dict(approved, **changes)
        require(not Draft202012Validator(schema, format_checker=FORMAT).is_valid(bad),
                f'Schema accepted negative example: {name}')
    return dict(valid_synthetic_examples=2, rejected_negative_examples=len(mutations))


def design_verdict(v):
    """Reference interpretation of stated design guards; no service or IO actions."""
    reasons = []
    for key in ('trusted_source', 'binding_matches', 'coverage_complete', 'timing_known',
                'independent_reviews', 'authorized_actor', 'isolation_ready',
                'all_distribution_paths_verified'):
        if not v[key]:
            reasons.append(key)
    if v['required_result'] != 'success':
        reasons.append('required_result')
    for key, limit in [('report_age_seconds', 86400), ('intel_age_seconds', 172800),
                       ('permit_age_seconds', 60)]:
        if not 0 <= v[key] < limit:
            reasons.append(key)
    if v['unresolved_items'] or v['acl_expands']:
        reasons.append('unresolved_items_or_acl_expansion')
    if v['finding'] in ('real_secret', 'known_malicious', 'unclassified_secret', 'new_high_sca', 'high_sast'):
        reasons.append('non_waivable_finding')
    if v['finding'] == 'false_positive':
        valid = (v['exception'] == 'approved_exact' and v['exception_binding']
                 and v['exception_identity_verified'] and not v['exception_consumed']
                 and not v['exception_revoked'] and 0 <= v['exception_age_seconds'] < 86400)
        if not valid:
            reasons.append('invalid_exception')
    return ('BLOCK' if reasons else 'CONTINUE'), reasons


def design_checks(table):
    require(table['version'] == VERSION and table['kind'] == 'static_design_truth_table_only', 'design type/version')
    baseline = table['baseline']
    baseline_properties = {}
    for key, value in baseline.items():
        baseline_properties[key] = {'type': 'boolean' if type(value) is bool else 'integer' if type(value) is int else 'string'}
    baseline_properties['finding']['enum'] = ['none', 'low_signal', 'false_positive', 'real_secret', 'known_malicious', 'unclassified_secret', 'new_high_sca', 'high_sast']
    baseline_properties['required_result']['enum'] = ['success', 'missing', 'pending', 'failure', 'cancelled', 'timed_out', 'skipped', 'unknown']
    baseline_properties['exception']['enum'] = ['absent', 'pending_review', 'approved_exact']
    input_schema = dict(type='object', additionalProperties=False, properties=baseline_properties, required=list(baseline_properties))
    ids, results = set(), []
    for case in table['cases']:
        require(case['id'] not in ids, 'duplicate design case')
        ids.add(case['id'])
        require(case['actual_platform_result'] == 'NOT_RUN', 'design must not claim actual platform PASS')
        require(case['security_cases'] and all(re.search(r'^\| '+re.escape(sc)+r' \|', CASES.read_text(), re.M) for sc in case['security_cases']), 'unknown design SC')
        v = dict(baseline, **case['changes'])
        validate(input_schema, v)
        verdict, reasons = design_verdict(v)
        require(verdict == case['expected'], f'design conclusion mismatch: {case["id"]}')
        results.append(dict(id=case['id'], static_verdict=verdict, guards=reasons, actual_platform_result='NOT_RUN'))
    required = {'clean_candidate', 'exact_false_positive', 'result_failure', 'result_unknown',
                'intel_expiry_boundary', 'report_expiry_boundary', 'real_secret_generic_exception',
                'known_malicious_generic_exception', 'exception_expired', 'exception_replayed',
                'uploaded_approval_json', 'unauthorized_restore', 'partial_restriction'}
    require(required <= ids, 'missing required design counterexample')
    return results


def handoff_check(record):
    validate(load(ROOT/'docs/planning/ai-prompts/handoff.schema.json'), record)
    require(record['task_id'] == 'T-A10' and record['stage'] == 'W1', 'wrong task/stage')
    domain_reviews = [r for r in record['reviews'] if r['role'] in ('B', 'C', 'D')]
    require(len(domain_reviews) == 3 and {r['role'] for r in domain_reviews} == {'B', 'C', 'D'}, 'B/C/D review slots')
    require(all(r['decision'] == 'pending' for r in domain_reviews), 'author cannot fake independent approval')
    if record['status'] == 'done' or record['readiness']['acceptance_ready']:
        confirmation = 'docs/acceptance/evidence/T-A10/user-confirmation.md'
        owners = [r for r in record['reviews'] if r['role'] == 'project_owner' and r['reviewer'] == '张宇翔 / herspacefly'
                  and r['decision'] == 'approved' and r['record'] == confirmation
                  and r['source_commit'] == record['source_commit']]
        require(len(owners) == 1, 'W1 done requires explicit owner acceptance; no fabricated domain approval')
        require('直接把A10标为done吧' in (ROOT / confirmation).read_text(), 'missing actual user confirmation record')
        require(record['status'] == 'done' and record['readiness']['acceptance_ready'], 'inconsistent completion status')
    for artifact in record['artifacts']:
        path = (ROOT / artifact['path']).resolve()
        require(path.is_relative_to(ROOT) and path.is_file(), 'missing/out-of-repo artifact')
    require(all(c['result'] == 'NOT_RUN' for c in record['checks'] if c['kind'] in ('real_integration','deployment')), 'W1 real result must be NOT_RUN')
    require(all(c['result'] == 'NOT_RUN' or (c['result'] == 'PASS' and c['evidence_path'] == 'docs/acceptance/evidence/T-A10/user-confirmation.md') for c in record['checks'] if c['kind'] == 'manual'), 'only explicit owner acceptance may be recorded as manual PASS')


def link_check(paths):
    checked = 0
    for path in paths:
        for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)', path.read_text()):
            if re.match(r'^[a-zA-Z]+://', target) or target.startswith('#'):
                continue
            local = target.split('#')[0]
            require((path.parent / local).is_file(), f'missing relative link {path.relative_to(ROOT)} -> {local}')
            checked += 1
    return checked


def self_test(plan, cases, schema, example, table, handoff):
    tests = []
    tests.append(('missing_item', lambda: mapping_check(plan.replace('| 24 |', '| 25 |'), cases)))
    tests.append(('unknown_task', lambda: mapping_check(plan.replace('T-B03', 'T-Z99'), cases)))
    tests.append(('wrong_SC', lambda: mapping_check(plan.replace('SC-01 |', 'SC-43 |', 1), cases)))
    weakened = copy.deepcopy(schema)
    weakened['properties']['classification'] = {'type': 'string'}
    tests.append(('weakened_exception_schema', lambda: schema_checks(weakened, example)))
    wrong = copy.deepcopy(table)
    next(c for c in wrong['cases'] if c['id'] == 'real_secret_generic_exception')['expected'] = 'CONTINUE'
    tests.append(('false_green_truth_table', lambda: design_checks(wrong)))
    missing = copy.deepcopy(table)
    missing['cases'] = [c for c in missing['cases'] if c['id'] != 'result_unknown']
    tests.append(('missing_unknown_case', lambda: design_checks(missing)))
    done = copy.deepcopy(handoff)
    done['status'] = 'done'
    done['reviews'] = [r for r in done['reviews'] if r['role'] != 'project_owner']
    tests.append(('unreviewed_done', lambda: handoff_check(done)))
    for name, call in tests:
        try:
            call()
        except Exception:
            continue
        raise ValueError('self-test failed to detect '+name)
    return [name for name, _ in tests]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    plan, cases = PLAN.read_text(), CASES.read_text()
    schema, example, table, handoff = [load(p) for p in [EVIDENCE/'exception.schema.json', EVIDENCE/'exception.example.json', EVIDENCE/'design-cases.json', HANDOFF]]
    rows = mapping_check(plan, cases)
    shapes = schema_checks(schema, example)
    designs = design_checks(table)
    handoff_check(handoff)
    md = [PLAN, ROOT/'docs/governance/security-response.md', ROOT/'docs/decisions/0002-code-security-baseline.md', EVIDENCE/'README.md', EVIDENCE/'verification.md']
    links = link_check(md)
    matrix_ids = set(re.findall(r'^\| ([A-Z]+-\d{2}) \|', (ROOT/'docs/research/github-feature-matrix.md').read_text(), re.M))
    task_ids = set(re.findall(r'T-[ABCD]\d{2}', BACKLOG.read_text()))
    require(len(matrix_ids) >= 115 and len(task_ids) >= 37, 'original matrix/tasks missing')
    mutations = self_test(plan, cases, schema, example, table, handoff) if args.self_test else []
    files = [*md, BACKLOG, CRITERIA, CASES, ROOT/'docs/planning/ai-prompts/handoff.schema.json', EVIDENCE/'exception.schema.json', EVIDENCE/'exception.example.json', EVIDENCE/'design-cases.json', Path(__file__).resolve()]
    report = dict(task_id='T-A10', type='document_static_only', result='PASS',
                  source_commit=subprocess.check_output(['git','rev-parse','HEAD'], cwd=ROOT, text=True).strip(),
                  checked_at_utc=datetime.now(timezone.utc).isoformat(), source_state='HEAD plus scoped file hashes; working-tree edits may be present', python=sys.version.split()[0],
                  jsonschema=importlib.metadata.version('jsonschema'), policy_version=VERSION,
                  mapping=rows, schema=shapes, design_cases=designs, self_test_detected=mutations,
                  local_links_checked=links, task_count=len(task_ids), matrix_count=len(matrix_ids),
                  file_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
                  actual_security_cases={f'SC-{n:02}':'NOT_RUN' for n in range(1,44)},
                  independent_reviews='pending', task_acceptance=handoff['status'])
    if args.report:
        output = args.report.resolve()
        require(output.parent == EVIDENCE, 'report output restricted to T-A10 evidence directory')
        require(output.name == 'static-report.json', 'report output must be static-report.json')
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(dict(result='PASS', scope='document_static_only', mapped_items=len(rows),
                          schema=shapes, design_cases=len(designs), local_links=links,
                          self_tests=len(mutations), actual_platform='NOT_RUN'), ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        sys.exit(f'FAIL: {exc}')
