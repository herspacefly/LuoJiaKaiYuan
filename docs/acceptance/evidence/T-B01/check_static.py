#!/usr/bin/env python3
"""Validate W1 design evidence. This does not implement or exercise a runtime gate."""
import argparse
import copy
import datetime as dt
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import unicodedata
from zoneinfo import ZoneInfo

from jsonschema import Draft202012Validator, FormatChecker, ValidationError

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
HANDOFF = ROOT / 'docs/planning/ai-handoffs/T-B01'
REQUIRED_PATHS = {
    'http_push', 'ssh_push', 'push_to_create', 'repository_seed', 'web_editor',
    'web_upload', 'api_contents', 'api_git_objects', 'api_diffpatch', 'merge_squash',
    'merge_other', 'import', 'mirror', 'fork', 'template', 'wiki', 'lfs',
    'attachments', 'release_assets', 'packages', 'restore',
}
REQUIRED_EXPERIMENTS = {f'E{i:02}' for i in range(1, 16)}
COMPONENTS = {'gitea', 'postgresql', 'proxy', 'engine', 'compose', 'runner'}


def read(path):
    return json.loads(path.read_text())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def safe_file(path):
    require(isinstance(path, str) and path and not path.startswith('/')
            and '\\' not in path and not re.match(r'^[A-Za-z]:', path)
            and '..' not in pathlib.PurePosixPath(path).parts, f'unsafe path: {path}')
    target = (ROOT / path).resolve()
    require(target.is_relative_to(ROOT) and target.is_file(), f'missing/outside file: {path}')
    return target


def schema_validate(data, schema):
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(data)


def validate_plan(plan, schema, sources):
    schema_validate(plan, schema)
    # Explicit calendar validation: installed format checkers alone are not the evidence boundary.
    checked_on = dt.date.fromisoformat(plan['checked_on'])
    require(checked_on <= dt.datetime.now(ZoneInfo('Asia/Shanghai')).date(), 'future evidence date')
    require({c['name'] for c in plan['components']} == COMPONENTS, 'component missing/duplicated')
    require({p['name'] for p in plan['write_paths']} == REQUIRED_PATHS, 'write path missing/duplicated')
    require({r['zone'] for r in plan['resources']} == {'platform', 'execution', 'backup'}, 'zone missing/duplicated')
    expected_resources = {'platform': (4, 8192, 160), 'execution': (8, 16384, 160), 'backup': (0, 0, 500)}
    for resource in plan['resources']:
        require(tuple(resource[k] for k in ('vcpu', 'memory_mib', 'disk_gib')) == expected_resources[resource['zone']],
                'resource table and example disagree; re-review design before changing budget')
    source_ids = {s['id'] for s in sources}
    require(len(source_ids) == len(sources), 'duplicate source')
    for source in sources:
        reviewed_on = dt.date.fromisoformat(source['reviewed_on'])
        require(dt.timedelta() <= checked_on - reviewed_on < dt.timedelta(days=7), 'source stale/future for draft date')
    for component in plan['components']:
        require(set(component['sources']) <= source_ids, 'unknown source reference')
        require(component['digest'] is None, 'W1 has no registry verification; invented digest forbidden')
        if component['image']:
            require(component['image'].endswith(':' + component['version']) or
                    component['image'].endswith(':' + component['version'] + '-rootless') or
                    component['image'].endswith(':' + component['version'] + '-bookworm'), 'image/version mismatch')
    safe_file(plan['experiments_path'])


def validate_experiments(experiments, schema):
    experiment_schema = {'$schema': schema['$schema'], **schema['$defs']['experiment']}
    require(isinstance(experiments, list), 'experiments must be array')
    require(len(experiments) == 15 and {e['id'] for e in experiments} == REQUIRED_EXPERIMENTS,
            'experiment coverage missing/duplicated')
    case_ids = set(re.findall(r'SC-\d{2}', (ROOT / 'docs/acceptance/security-cases.md').read_text()))
    tasks = set(re.findall(r'T-[ABCD]\d{2}', (ROOT / 'docs/planning/backlog.md').read_text()))
    for experiment in experiments:
        schema_validate(experiment, experiment_schema)
        require(set(experiment['security_cases']) <= case_ids, 'unknown security case')
        require(set(experiment['prerequisites']) <= tasks, 'unknown prerequisite')
        require(all(len(step.strip()) >= 15 for step in experiment['positive'] + experiment['negative']),
                'experiment step is empty or not reviewable')


def validate_handoff(handoff):
    schema_validate(handoff, read(ROOT / 'docs/planning/ai-prompts/handoff.schema.json'))
    require(handoff['task_id'] == 'T-B01' and handoff['stage'] == 'W1', 'wrong task/stage')
    require(handoff['status'] in ('draft', 'in_review', 'done'), 'unexpected W1 status')
    owner_role = '负责人：接受T-B01 W1文档交付并授权合并PR #5；非领域评审'
    owner_record = 'docs/acceptance/evidence/T-B01/user-confirmation.md'
    confirmations = [r for r in handoff['reviews'] if r['role'] == owner_role]
    independent = [r for r in handoff['reviews'] if r['role'] != owner_role]
    require(len(independent) >= 3 and all(r['decision'] == 'pending' for r in independent),
            'independent decisions remain pending; owner acceptance cannot impersonate them')
    done = handoff['status'] == 'done'
    require(handoff['readiness'] == dict(implementation_ready=True, integration_ready=False, acceptance_ready=done),
            'W1 acceptance does not grant integration readiness')
    if done:
        require(len(confirmations) == 1, 'Done requires the explicit owner confirmation')
        confirmation = confirmations[0]
        require(confirmation['reviewer'] == '本会话用户 / 项目负责人'
                and confirmation['decision'] == 'approved'
                and confirmation['record'] == owner_record
                and confirmation['source_commit'] == handoff['source_commit'], 'owner confirmation binding mismatch')
        record = safe_file(owner_record).read_text()
        require('B01顺利无阻地完成后你可以直接merge你的PR' in record
                and '仅将 T-B01 的 W1' in record, 'missing scoped user authorization')
        require(not any(b['scope'] in ('develop', 'accept') for b in handoff['blockers']),
                'W1 Done cannot have unresolved development/acceptance blockers')
        required_checks = {
            'python3 docs/acceptance/evidence/T-B01/collect_environment.py --engine',
            'python3 docs/acceptance/evidence/T-B01/collect_sources.py --ids B01-S09 B01-S23',
            'python3 docs/acceptance/evidence/T-B01/check_static.py --self-test',
        }
        passed = {c['command_or_step'] for c in handoff['checks'] if c['result'] == 'PASS' and c['exit_code'] == 0}
        require(required_checks <= passed, 'Done requires the current document checks')
    for artifact in handoff['artifacts']:
        safe_file(artifact['path'])
    for check in handoff['checks']:
        if check['result'] == 'NOT_RUN':
            require(check['exit_code'] is None, 'unrun check has exit code')
        if check['result'] == 'PASS':
            require(check['exit_code'] == 0, 'PASS without zero exit')
            require(check['evidence_path'] is not None, 'PASS without evidence')
        if check['evidence_path']:
            safe_file(check['evidence_path'])
        if check['kind'] in ('deployment', 'real_integration', 'manual'):
            require(check['result'] == 'NOT_RUN', 'runtime/review not performed in W1')
    for key in ('base_commit', 'source_commit'):
        if handoff[key]:
            p = subprocess.run(['git', 'cat-file', '-t', handoff[key]], cwd=ROOT, capture_output=True, text=True)
            require(p.returncode == 0 and p.stdout.strip() == 'commit', f'unknown {key}')


def anchors(text):
    result, counts = set(), {}
    text = re.sub(r'```.*?```', '', text, flags=re.S)
    for title in re.findall(r'^#{1,6}\s+(.+?)\s*#*$', text, flags=re.M):
        title = re.sub(r'[`*_]', '', title).lower()
        slug = ''.join(c for c in title if not unicodedata.category(c).startswith('P') or c in '-_')
        slug = re.sub(r'\s', '-', slug)
        n = counts.get(slug, 0)
        result.add(slug + (f'-{n}' if n else ''))
        counts[slug] = n + 1
    return result


def check_links(paths):
    count = 0
    for path in paths:
        text = re.sub(r'```.*?```', '', path.read_text(), flags=re.S)
        for link in re.findall(r'\[[^\]]*\]\(([^\s)]+)\)', text):
            if re.match(r'^[a-zA-Z]+:', link):
                continue
            filename, _, fragment = link.partition('#')
            target = (path.parent / filename).resolve() if filename else path
            require(target.is_relative_to(ROOT) and target.exists(), f'{path.name}: broken link {link}')
            if fragment and target.is_file() and target.suffix == '.md':
                require(fragment in anchors(target.read_text()), f'{path.name}: broken anchor {link}')
            count += 1
    return count


def self_test(plan, schema, sources, experiments, handoff):
    cases = []
    def reject(name, fn):
        try:
            fn()
        except (ValueError, ValidationError):
            cases.append(name)
        else:
            raise ValueError('negative case unexpectedly accepted: ' + name)
    mutations = [
        ('missing_component', lambda p: p['components'].pop()),
        ('duplicate_component', lambda p: p['components'].__setitem__(1, copy.deepcopy(p['components'][0]))),
        ('missing_write_path', lambda p: p['write_paths'].pop()),
        ('duplicate_write_path', lambda p: p['write_paths'].__setitem__(1, copy.deepcopy(p['write_paths'][0]))),
        ('unverified_open_entry', lambda p: p['write_paths'][0].update(state='enabled')),
        ('runtime_fake_pass', lambda p: p['runtime_results'].update(receive='PASS')),
        ('platform_socket', lambda p: p['isolation'].update(platform_socket=True)),
        ('job_daemon_proxy', lambda p: p['isolation'].update(job_socket=True)),
        ('privileged', lambda p: p['isolation'].update(privileged_jobs=True)),
        ('shared_execution_host', lambda p: p['isolation'].update(separate_execution_node=False)),
        ('shared_database', lambda p: p['isolation'].update(platform_db_reachable=True)),
        ('backup_without_quiesce', lambda p: p['backup'].update(quiesce_all_writers=False)),
        ('backup_fake_restore', lambda p: p['backup'].update(restore_result='PASS')),
        ('backup_looser_rpo', lambda p: p['backup'].update(rpo_hours=48)),
        ('relaxed_blob_budget', lambda p: p['receive_budget'].update(max_blob_bytes=209715200)),
        ('zero_cpu_budget', lambda p: p['resources'][0].update(vcpu=0)),
        ('duplicate_zone', lambda p: p['resources'][1].update(zone='platform')),
        ('image_latest', lambda p: p['components'][0].update(image='docker.gitea.com/gitea:latest')),
        ('invented_digest', lambda p: p['components'][0].update(digest='sha256:'+'a'*64)),
        ('unknown_source', lambda p: p['components'][0]['sources'].append('B01-S99')),
        ('invalid_calendar', lambda p: p.update(checked_on='2026-02-30')),
        ('future_evidence', lambda p: p.update(checked_on='2099-01-01')),
        ('path_traversal', lambda p: p.update(experiments_path='../AGENTS.md')),
        ('unexpected_key', lambda p: p.update(approved=True)),
    ]
    for name, mutation in mutations:
        bad = copy.deepcopy(plan)
        mutation(bad)
        reject(name, lambda: validate_plan(bad, schema, sources))
    old_sources = copy.deepcopy(sources)
    old_sources[0]['reviewed_on'] = '2020-01-01'
    reject('stale_source_for_draft', lambda: validate_plan(plan, schema, old_sources))
    for name, mutation in [
        ('missing_experiment', lambda e: e.pop()),
        ('fake_experiment_pass', lambda e: e[0].update(result='PASS')),
        ('missing_negative', lambda e: e[0].update(negative=[])),
        ('fake_actual_result', lambda e: e[0].update(actual_result='success')),
        ('unknown_sc', lambda e: e[0]['security_cases'].append('SC-99')),
        ('unknown_task', lambda e: e[0]['prerequisites'].append('T-B99')),
    ]:
        bad = copy.deepcopy(experiments)
        mutation(bad)
        reject(name, lambda: validate_experiments(bad, schema))
    for name, mutation in [
        ('fake_done', lambda h: (h.update(status='done'), h.update(reviews=[r for r in h['reviews'] if r['decision'] != 'approved']))),
        ('fake_integration_ready', lambda h: h['readiness'].update(integration_ready=True)),
        ('fake_review_approval', lambda h: h['reviews'][0].update(decision='approved')),
        ('artifact_outside_repo', lambda h: h['artifacts'][0].update(path='../outside')),
    ]:
        bad = copy.deepcopy(handoff)
        mutation(bad)
        reject(name, lambda: validate_handoff(bad))
    if handoff['status'] == 'done':
        for name, mutation in [
            ('owner_confirmation_wrong_commit', lambda h: h['reviews'][-1].update(source_commit='0'*40)),
            ('owner_confirmation_without_record', lambda h: h['reviews'][-1].update(record=None)),
            ('owner_confirmation_wrong_role', lambda h: h['reviews'][-1].update(role='C independent reviewer')),
            ('done_without_w1_acceptance', lambda h: h['readiness'].update(acceptance_ready=False)),
            ('done_with_failed_source_check', lambda h: h['checks'][1].update(result='FAIL', exit_code=1)),
            ('runtime_fake_deployment', lambda h: h['checks'][4].update(result='PASS', exit_code=0)),
        ]:
            bad = copy.deepcopy(handoff)
            mutation(bad)
            reject(name, lambda: validate_handoff(bad))
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    report = dict(checked_at=dt.datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
                  scope='W1 static only; synthetic rejection tests are not runtime or protocol-double acceptance',
                  result='FAIL', failures=[])
    try:
        schema, plan, sources = (read(HERE / n) for n in
                                 ('deployment-plan.schema.json', 'deployment-plan.example.json', 'sources.json'))
        experiments, handoff = read(HERE / 'experiments.json'), read(HANDOFF / 'handoff.json')
        validate_plan(plan, schema, sources)
        validate_experiments(experiments, schema)
        validate_handoff(handoff)
        fetched = read(HERE / 'source-checks.json')
        require({r['id'] for r in fetched} == {r['id'] for r in sources} and len(fetched) == len(sources),
                'source snapshot coverage mismatch')
        for record in fetched:
            source = next(s for s in sources if s['id'] == record['id'])
            require(record['url'] == source['url'], 'stale source URL snapshot')
            require(record['fetch_result'] in ('FETCHED', 'UNAVAILABLE'), 'unknown source fetch status')
            if record['fetch_result'] == 'FETCHED':
                require(record['http_status'] == 200 and re.fullmatch(r'[0-9a-f]{64}', record['response_sha256']),
                        'invalid source metadata')
        report['source_availability'] = dict(fetched=sum(r['fetch_result'] == 'FETCHED' for r in fetched),
                                           total=len(fetched),
                                           unresolved=[r['id'] for r in fetched if r['fetch_result'] != 'FETCHED'])
        report['source_availability']['scope'] = 'availability only; unresolved license blocks deployment lock, not W1 draft structure'
        paths = [ROOT / 'docs/architecture/system.md', ROOT / 'docs/onboarding/development.md',
                 ROOT / 'docs/planning/backlog.md', ROOT / 'docs/planning/task-execution.md',
                 *sorted(HERE.glob('*.md')), *sorted(HANDOFF.glob('*.md'))]
        report['relative_links'] = check_links(paths)
        report['negative_cases'] = self_test(plan, schema, sources, experiments, handoff) if args.self_test else []
        report['positive_cases'] = ['schema-valid draft', 'complete 21-entry route list',
                                    '15 experiments with positive and negative cases', 'truthful W1 handoff']
        inputs = [*paths, *sorted(HERE.glob('*.json')), *sorted(HERE.glob('*.py')), HANDOFF / 'handoff.json']
        report['input_sha256'] = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                                  for p in inputs if p.name != 'static-report.json'}
        report['result'] = 'PASS'
    except (ValueError, OSError, KeyError, ValidationError) as exc:
        report['failures'].append(str(exc))
    (HERE / 'static-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'input_sha256'}, ensure_ascii=False, indent=2))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
