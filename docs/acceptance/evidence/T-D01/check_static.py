#!/usr/bin/env python3
"""Validate design data only. Does not implement or exercise a production security gate."""
import argparse
import copy
import datetime as dt
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
from urllib.parse import unquote
from zoneinfo import ZoneInfo

try:
    from jsonschema import Draft202012Validator, FormatChecker, ValidationError
except ImportError:
    sys.exit('FAIL: existing jsonschema required; no dependency installed or check skipped')

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
HANDOFF = ROOT / 'docs/planning/ai-handoffs/T-D01/handoff.json'
COMPONENTS = {'gitleaks': 'secret', 'semgrep-ce': 'sast', 'osv-scanner': 'sca',
              'malicious-packages': 'malicious-intelligence'}
RULES = {'LJ-PY-SQL', 'LJ-PY-SHELL', 'LJ-PY-PATH', 'LJ-JS-SQL', 'LJ-JS-SHELL', 'LJ-JS-PATH', 'LJ-JS-XSS'}
CAPABILITIES = {'secret', 'sast', 'sca', 'coverage', 'intelligence', 'binding', 'failure', 'isolation', 'authorization', 'ai'}
FORMAT = FormatChecker()

@FORMAT.checks('date', raises=(ValueError, TypeError))
def date(value):
    if not isinstance(value, str):
        return True
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        return False
    dt.date.fromisoformat(value)
    return True


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text())


def safe_file(path):
    require(isinstance(path, str) and path and not path.startswith('/') and '\\' not in path
            and '..' not in Path(path).parts and not re.match(r'^[A-Za-z]:', path), 'unsafe artifact path')
    full = (ROOT / path).resolve()
    require(full.is_relative_to(ROOT) and full.is_file(), 'missing/outside artifact: ' + path)
    return full


def schema_check(data, schema):
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FORMAT).validate(data)


def validate_plan(plan, schema, sources):
    schema_check(plan, schema)
    require(len(plan['components']) == len(COMPONENTS) and
            {c['id']: c['capability'] for c in plan['components']} == COMPONENTS, 'capability missing/duplicate/mislabelled')
    metadata = {c['id']: c for c in sources['components']}
    require(len(metadata) == 4, 'source component missing')
    for comp in plan['components']:
        actual = metadata[comp['id']]
        require((comp['version'], comp['source_commit']) == (actual['ref'], actual['commit']), 'tool pin disagrees with source')
        require(re.fullmatch(r'[0-9a-f]{64}', actual['license_sha256']), 'missing license digest')
    require(set(plan['rule_policy']['sast_rule_ids']) == RULES, 'SAST rule missing')
    require(set(plan['rule_policy']['secret_upstream_ids']) == set(sources['gitleaks_config']['selected_ids_verified']), 'unverified secret rule')
    require(plan['intelligence']['refresh_hours'] < plan['intelligence']['max_age_hours'], 'refresh must precede expiry')
    d = dt.date.fromisoformat(plan['checked_on'])
    require(d <= dt.datetime.now(ZoneInfo('Asia/Shanghai')).date(), 'future document date')
    require(dt.date.fromisoformat(plan['ai']['prices_verified_on']) == d, 'unreviewed price date')
    require(sources['evidence_kind'] == 'official_metadata_only', 'source evidence misclassified')
    require(all(sources[k] == 'NOT_RUN' for k in ('binary_verification', 'scanner_execution', 'model_calls')), 'fake runtime source evidence')
    require(len(sources['sources']) == 15 and len({s['id'] for s in sources['sources']}) == 15, 'source coverage missing')
    for source in sources['sources']:
        require(source['status'] == 'FETCHED' and source['http'] == 200, 'unavailable source needs manual reconciliation')
        age = d - dt.date.fromisoformat(source['reviewed_on'])
        require(dt.timedelta() <= age < dt.timedelta(days=7), 'source date stale/future for design')
        require(re.fullmatch(r'[0-9a-f]{64}', source['content_sha256']), 'missing source checksum')
    for component in sources['components']:
        for field in ('published_at', 'committed_at'):
            if field in component:
                require(re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z', component[field]), 'invalid UTC metadata')
                require(dt.datetime.fromisoformat(component[field][:-1] + '+00:00').date() <= d, 'future upstream version')
    # Conservative published-price examples; no provider request is made.
    ai = plan['ai']
    costs = [(8000 * 0.40 + 2000 * 1.60) / 1_000_000, (8000 * 1 + 2000 * 5) / 1_000_000]
    require(all(c * ai['max_attempts'] <= ai['task_usd_cap'] for c in costs), 'candidate cap below worst-case example')


def git_oid(kind, body):
    return hashlib.sha1(kind.encode() + b' ' + str(len(body)).encode() + b'\0' + body).hexdigest()


def validate_fixtures(data, plan):
    require(data['kind'] == 'design_data_only' and data['materialization'] == data['scanner_execution'] == 'NOT_RUN', 'fixture design is not runtime evidence')
    fixtures = data['fixtures']
    require(len(fixtures) == 20 and len({f['id'] for f in fixtures}) == 20, 'missing/duplicate fixture')
    expected_rules = RULES | {'LJ-SECRET-MARKER', 'LJ-SCA-VULN', 'LJ-SCA-MALWARE'}
    require({f['rule_id'] for f in fixtures} == expected_rules, 'fixture rule coverage missing')
    for rid in expected_rules:
        group = [f for f in fixtures if f['rule_id'] == rid]
        require(len(group) == 2 and {f['polarity'] for f in group} == {'positive', 'negative'}, 'positive/negative pair missing')
        require(len({f['content'] for f in group}) == 2, 'pair must differ')
    for fixture in fixtures:
        require(fixture['result'] == 'NOT_RUN', 'fake scan result')
        require(fixture['expected'] == ('block' if fixture['polarity'] == 'positive' else 'no_finding_for_rule'), 'bad fixture expectation')
        require(fixture['capability'] == ('sast' if fixture['rule_id'] in RULES else 'sca' if fixture['rule_id'].startswith('LJ-SCA') else 'secret'), 'fixture capability conflated')
        require(fixture['blob_oid'] == git_oid('blob', fixture['content'].encode()), 'fixture blob digest mismatch')
        require('..' not in Path(fixture['path']).parts and not fixture['path'].startswith('/'), 'unsafe fixture path')
    recipes = data['native_secret_recipes']
    require(len(recipes) == 7 and {r['rule_id'] for r in recipes} == set(plan['rule_policy']['secret_upstream_ids']), 'native secret design missing')
    require(all(r['result'] == 'NOT_RUN' and r['positive_design'] and r['negative_design'] for r in recipes), 'native rule not actually run')
    chain = data['history']
    require(len(chain) == 3, 'history design missing intermediate commit')
    for i, commit in enumerate(chain):
        blob = git_oid('blob', commit['content'].encode())
        tree = git_oid('tree', b'100644 secrets.txt\0' + bytes.fromhex(blob))
        body = (f'tree {tree}\n' + (f'parent {chain[i-1]["commit_oid"]}\n' if i else '') +
                'author Luojia Fixture <fixture@example.invalid> 0 +0000\ncommitter Luojia Fixture <fixture@example.invalid> 0 +0000\n\nW1 design fixture ' + str(i) + '\n')
        require((commit['blob_oid'], commit['tree_oid'], commit['commit_body'], commit['commit_oid']) ==
                (blob, tree, body, git_oid('commit', body.encode())), 'history object binding mismatch')
    require(chain[0]['tree_oid'] == chain[2]['tree_oid'] != chain[1]['tree_oid'], 'deleted-secret history lost')
    require('LJ_TEST_ONLY' in chain[1]['content'] and 'LJ_TEST_ONLY' not in chain[2]['content'], 'history marker absent')
    require(data['refs'] == {'refs/heads/clean': chain[0]['commit_oid'], 'refs/heads/intermediate-removed': chain[2]['commit_oid'], 'refs/tags/secret-history': chain[1]['commit_oid']}, 'multi-ref design mismatch')
    advisories = data['synthetic_advisories']
    require(len(advisories) == 2 and {a['kind'] for a in advisories} == {'vulnerability', 'malicious'}, 'synthetic intelligence kinds conflated')
    require(all(a['id'].startswith('LJ-TEST-') and a['package'] == 'luojia-fixture' for a in advisories), 'fixture intelligence must be synthetic')


def validate_cases(cases):
    require(len(cases) == 22 and {c['id'] for c in cases} == {f'D01-{i:02}' for i in range(1, 23)}, 'case coverage missing/duplicate')
    require({c['capability'] for c in cases} == CAPABILITIES, 'capability scenario missing')
    sc = set(re.findall(r'SC-\d{2}', (ROOT / 'docs/acceptance/security-cases.md').read_text()))
    tasks = set(re.findall(r'T-[ABCD]\d{2}', (ROOT / 'docs/planning/backlog.md').read_text()))
    for case in cases:
        require(case['result'] == 'NOT_RUN' and case['actual_result'] is None and case['evidence_kind'] == 'future_real_acceptance', 'future case is not real evidence')
        require(case['security_cases'] and set(case['security_cases']) <= sc, 'unknown security case')
        require(case['owner_task'] in tasks and case['prerequisites'] and set(case['prerequisites']) <= tasks, 'unknown future task')
        require(all(len(case[k]) >= 15 for k in ('input', 'expected')), 'empty scenario design')
    names = {c['name'] for c in cases}
    require({'failure', 'unsupported', 'status-forgery', 'acl', 'ai-budget', 'stale', 'sast-pairs', 'sca-pairs', 'secret-pairs'} <= names, 'negative/security case missing')


def validate_handoff(handoff, confirmation=None):
    schema_check(handoff, read(ROOT / 'docs/planning/ai-prompts/handoff.schema.json'))
    require(handoff['task_id'] == 'T-D01' and handoff['stage'] == 'W1', 'wrong handoff stage')
    done = handoff['status'] == 'done'
    require(handoff['status'] in ('draft', 'in_review', 'done'), 'unexpected W1 status')
    require(handoff['readiness'] == dict(implementation_ready=True, integration_ready=False,
                                        acceptance_ready=done), 'W1 completion cannot grant integration readiness')
    confirmation_role = '负责人确认：T-D01 W1评审通过并要求Done；不代签领域采用'
    confirmations = [r for r in handoff['reviews'] if r['role'] == confirmation_role]
    domain = [r for r in handoff['reviews'] if r['role'] != confirmation_role]
    require(len(domain) == 3 and {r['reviewer'] for r in domain} == {'herspacefly', 'qwqwq397', 'PYbCu'}
            and all(r['decision'] == 'pending' for r in domain), 'domain decisions cannot be impersonated')
    if done:
        require(len(confirmations) == 1, 'Done requires the explicit user confirmation')
        accepted = confirmations[0]
        require(accepted['reviewer'] == '用户（本会话）' and accepted['decision'] == 'approved'
                and accepted['record'] == 'docs/acceptance/evidence/T-D01/user-confirmation.md',
                'unexpected completion authority/record')
        text = safe_file(accepted['record']).read_text() if confirmation is None else confirmation
        require('评审认为D01没有问题，请直接标注为done，并帮我清理D01的临时文件以及分支。' in text
                and 'W1' in text and accepted['source_commit'] and accepted['source_commit'] in text
                and 'NOT_RUN' in text, 'confirmation lacks scope/source or runtime limitation')
        require(not handoff['blockers'], 'W1 Done still has current task blockers')
    else:
        require(not confirmations, 'draft must not carry a completion decision')
    for key in ('base_commit', 'source_commit'):
        if handoff[key]:
            require(subprocess.run(['git', 'cat-file', '-t', handoff[key]], cwd=ROOT, capture_output=True, text=True).stdout.strip() == 'commit', 'unknown handoff commit')
    for artifact in handoff['artifacts']:
        safe_file(artifact['path'])
    for check in handoff['checks']:
        if check['kind'] in ('real_integration', 'deployment', 'manual', 'protocol_double'):
            require(check['result'] == 'NOT_RUN' and check['exit_code'] is None, 'runtime/double/review not run')
        if check['result'] == 'PASS':
            require(check['exit_code'] == 0 and check['evidence_path'], 'PASS without evidence')
        if check['result'] == 'NOT_RUN':
            require(check['exit_code'] is None, 'NOT_RUN with exit code')
        if check['evidence_path']:
            safe_file(check['evidence_path'])


def check_links():
    paths = [ROOT / 'services/scanner/README.md', ROOT / 'services/ai/README.md']
    paths += list(HERE.glob('*.md')) + list(HANDOFF.parent.glob('*.md'))
    paths += [ROOT / p for p in ('README.md', 'docs/README.md', 'docs/planning/backlog.md',
              'docs/planning/task-execution.md', 'docs/planning/ai-prompts/README.md',
              'docs/planning/ai-prompts/d.md', 'docs/governance/member-onboarding-guide.md')]
    n = 0
    for path in paths:
        for link in re.findall(r'\[[^\]]*\]\(([^\s)]+)\)', re.sub(r'```.*?```', '', path.read_text(), flags=re.S)):
            if re.match(r'[a-zA-Z]+:', link):
                continue
            name, _, fragment = unquote(link).partition('#')
            target = (path.parent / name).resolve() if name else path
            require(target.is_relative_to(ROOT) and target.exists(), f'broken local link {path.name}: {link}')
            require(not fragment or target.is_file(), f'anchor target must be a file: {path.name}: {link}')
            if fragment:
                slugs = set()
                for title in re.findall(r'^#{1,6}\s+(.+)$', target.read_text(), re.M):
                    title = re.sub(r'[`*_]', '', title).lower()
                    slugs.add(re.sub(r'\s', '-', ''.join(c for c in title if not unicodedata.category(c).startswith('P') or c in '-_')))
                require(fragment in slugs, 'missing local anchor')
            n += 1
    return n


def self_test(plan, schema, sources, fixtures, cases, handoff):
    passed = []
    def reject(name, fn):
        try:
            fn()
        except (ValueError, ValidationError):
            passed.append(name)
        else:
            raise ValueError('fault was not rejected: ' + name)
    mutations = [
        ('missing_tool', lambda p: p['components'].pop()),
        ('conflated_capability', lambda p: p['components'][0].update(capability='sast')),
        ('wrong_source_pin', lambda p: p['components'][0].update(source_commit='a'*40)),
        ('fake_digest', lambda p: p['components'][0].update(binary_digest='sha256:'+'a'*64)),
        ('fake_scan_PASS', lambda p: p['real_results'].update(sca='PASS')),
        ('repository_ignore', lambda p: p['rule_policy'].update(repository_ignores_allowed=True)),
        ('registry_rules', lambda p: p['rule_policy'].update(registry_rules_allowed=True)),
        ('missing_rule', lambda p: p['rule_policy']['sast_rule_ids'].pop()),
        ('stale_permitted', lambda p: p['intelligence'].update(max_age_hours=49)),
        ('malware_conflated', lambda p: p['intelligence'].update(separate_malware_snapshot=False)),
        ('public_query', lambda p: p['intelligence'].update(public_package_queries_allowed=True)),
        ('looser_receive', lambda p: p['budget'].update(receive_seconds=11)),
        ('zero_budget', lambda p: p['budget'].update(scan_memory_mib=0)),
        ('ai_enabled', lambda p: p['ai'].update(enabled=True)),
        ('ai_tools', lambda p: p['ai'].update(tools_allowed=True)),
        ('private_code', lambda p: p['ai'].update(private_code_allowed=True)),
        ('unbounded_retry', lambda p: p['ai'].update(max_attempts=3)),
        ('invalid_calendar', lambda p: p.update(checked_on='2026-02-30')),
        ('future_date', lambda p: p.update(checked_on='2099-01-01')),
        ('unexpected_approval', lambda p: p.update(approved=True)),
    ]
    for name, mutation in mutations:
        bad = copy.deepcopy(plan); mutation(bad)
        reject(name, lambda: validate_plan(bad, schema, sources))
    for name, fn, original, mutation in [
        ('stale_source', lambda v: validate_plan(plan, schema, v), sources, lambda v: v['sources'][0].update(reviewed_on='2020-01-01')),
        ('missing_pair', lambda v: validate_fixtures(v, plan), fixtures, lambda v: v['fixtures'].pop()),
        ('tampered_blob', lambda v: validate_fixtures(v, plan), fixtures, lambda v: v['fixtures'][0].update(content='changed')),
        ('tampered_history', lambda v: validate_fixtures(v, plan), fixtures, lambda v: v['history'][1].update(commit_oid='a'*40)),
        ('fake_materialization', lambda v: validate_fixtures(v, plan), fixtures, lambda v: v.update(materialization='PASS')),
        ('missing_case', validate_cases, cases, lambda v: v.pop()),
        ('fake_case_PASS', validate_cases, cases, lambda v: v[0].update(result='PASS')),
        ('unknown_SC', validate_cases, cases, lambda v: v[0].update(security_cases=['SC-99'])),
        ('fake_Done_without_confirmation', validate_handoff, handoff, lambda v: v.update(status='done', reviews=v['reviews'][:3], readiness=dict(implementation_ready=True, integration_ready=False, acceptance_ready=True))),
        ('fake_review', validate_handoff, handoff, lambda v: v['reviews'][0].update(decision='approved')),
    ]:
        bad = copy.deepcopy(original); mutation(bad)
        reject(name, lambda: fn(bad))
    reject('artifact_traversal', lambda: safe_file('../AGENTS.md'))
    if handoff['status'] == 'done':
        reject('confirmation_without_source', lambda: validate_handoff(handoff, confirmation='W1 NOT_RUN'))
        for name, mutation in [
            ('completion_grants_integration', lambda v: v['readiness'].update(integration_ready=True)),
            ('wrong_confirmation_record', lambda v: v['reviews'][-1].update(record='AGENTS.md')),
            ('completion_fakes_runtime', lambda v: v['checks'][1].update(result='PASS', exit_code=0)),
        ]:
            bad = copy.deepcopy(handoff); mutation(bad)
            reject(name, lambda: validate_handoff(bad))
        draft = copy.deepcopy(handoff)
        draft.update(status='draft', reviews=draft['reviews'][:3])
        draft['readiness']['acceptance_ready'] = False
        validate_handoff(draft)  # Original draft workflow remains supported.

    # Independent Git executable checks the object encoding. --stdin without -w writes nothing.
    for item in fixtures['history']:
        p = subprocess.run(['git', 'hash-object', '-t', 'commit', '--stdin'], input=item['commit_body'],
                           text=True, capture_output=True, check=True, cwd=ROOT)
        require(p.stdout.strip() == item['commit_oid'], 'Git and blueprint commit OID disagree')
    return passed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--report', default=str(HERE / 'static-report.json'))
    args = parser.parse_args()
    report_path = Path(args.report).resolve()
    require(report_path == HERE / 'static-report.json', 'report must stay in T-D01 evidence')
    report = dict(result='RUNNING', kind='document_static_only', generated_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                  source_commit=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                  working_tree='see input_sha256; may include uncommitted task files',
                  python=sys.version.split()[0], jsonschema=importlib.metadata.version('jsonschema'),
                  runtime_results={k:'NOT_RUN' for k in ('scanner', 'model', 'platform', 'ci', 'protocol_double', 'independent_review')})
    report_path.write_text(json.dumps(report, indent=2)+'\n')
    code = 0
    try:
        plan, schema, sources, fixtures, cases, handoff = [read(p) for p in
            (HERE/'design.example.json', HERE/'design.schema.json', HERE/'sources.json', HERE/'fixtures.json', HERE/'cases.json', HANDOFF)]
        validate_plan(plan, schema, sources)
        validate_fixtures(fixtures, plan)
        validate_cases(cases)
        validate_handoff(handoff)
        tests = self_test(plan, schema, sources, fixtures, cases, handoff) if args.self_test else []
        links = check_links()
        inputs = [p for p in HERE.iterdir() if p.is_file() and p != report_path]
        inputs += list(HANDOFF.parent.glob('*')) + [ROOT/'services/scanner/README.md', ROOT/'services/ai/README.md']
        inputs += [ROOT / p for p in ('README.md', 'docs/README.md', 'docs/planning/backlog.md',
                   'docs/planning/task-execution.md', 'docs/planning/ai-prompts/README.md',
                   'docs/planning/ai-prompts/d.md', 'docs/governance/member-onboarding-guide.md')]
        report.update(result='PASS', w1_completion=dict(status=handoff['status'],
                      basis='explicit_user_confirmation_only' if handoff['status'] == 'done' else 'pending',
                      domain_adoption_signoffs='pending'),
                      components=4, fixture_texts=20, native_secret_designs=7, history_commits=3,
                      future_cases=22, local_links=links, rejecting_self_tests=tests,
                      input_sha256={str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(inputs) if p.is_file()})
    except (ValueError, ValidationError, KeyError, OSError, subprocess.SubprocessError) as exc:
        report.update(result='FAIL', error=str(exc)); code = 1
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('input_sha256', 'rejecting_self_tests')}, ensure_ascii=False))
    print('rejecting_self_tests=' + str(len(report.get('rejecting_self_tests', []))))
    return code

if __name__ == '__main__':
    sys.exit(main())
