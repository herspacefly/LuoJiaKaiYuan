#!/usr/bin/env python3
"""Offline validation of T-A03 design evidence. Not a runtime authorization gate."""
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

from jsonschema import Draft202012Validator, FormatChecker, ValidationError

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
HANDOFF = ROOT/'docs/planning/ai-handoffs/T-A03/handoff.json'
ADR = ROOT/'docs/decisions/0001-platform-baseline.md'
FORMAT = FormatChecker()


def require(value, message):
    if not value:
        raise ValueError(message)


def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, 'duplicate JSON key')
        result[key] = value
    return result


def parse(text):
    return json.loads(text, object_pairs_hook=pairs, parse_constant=lambda x: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def read(path):
    return parse(path.read_text())


def safe_file(value):
    require(isinstance(value,str) and value and not value.startswith('/') and '\\' not in value and not re.match(r'^[A-Za-z]:',value) and '..' not in Path(value).parts, 'unsafe file path')
    path = (ROOT/value).resolve()
    require(path.is_relative_to(ROOT) and path.is_file(), 'missing/outside file: '+value)
    return path


def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()


def schema_check(value, schema):
    Draft202012Validator.check_schema(schema)
    # Local schemas only, no external reference resolution/network.
    require('"$ref"' not in json.dumps(schema), 'unexpected schema reference')
    Draft202012Validator(schema,format_checker=FORMAT).validate(value)


def validate_plan(plan, schema, sources):
    schema_check(plan,schema)
    date = dt.date.fromisoformat(plan['checked_on'])
    require(date <= dt.datetime.now(ZoneInfo('Asia/Shanghai')).date(), 'future design date')
    b = read(ROOT/'docs/acceptance/evidence/T-B01/deployment-plan.example.json')
    d = read(ROOT/'docs/acceptance/evidence/T-D01/design.example.json')
    expected = {c['name']:(c['version'],'T-B01') for c in b['components']}
    expected.update({c['id']:(c['version'],'T-D01') for c in d['components']})
    proposed = {'python':('3.12.16',9),'fastapi':('0.162.0',10),'uvicorn':('0.54.0',11),'authlib':('1.9.5',12),'psycopg':('3.3.8',13)}
    expected.update({name:(v,'T-A03-proposal') for name,(v,_) in proposed.items()})
    actual = {c['id']:(c['version'],c['origin']) for c in plan['components']}
    require(len(actual)==len(plan['components']) and actual==expected, 'missing/duplicate component or drifted source version')
    require(len(sources['sources'])==23 and {r['id'] for r in sources['sources']}=={f'A03-S{i:02}' for i in range(1,24)}, 'source coverage')
    rows = {r['id']:r for r in sources['sources']}
    for row in rows.values():
        require(row['result']=='FETCHED' and row['http_status']==200 and re.fullmatch('[0-9a-f]{64}',row['response_sha256']), 'unavailable source or missing metadata digest')
        stamp = dt.datetime.strptime(row['checked_at_utc'],'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc)
        age = date-stamp.astimezone(ZoneInfo('Asia/Shanghai')).date()
        require(dt.timedelta()<=age<dt.timedelta(days=7), 'source stale/future for proposal date')
    for name,(version,sid) in proposed.items():
        require(version in ADR.read_text(), 'proposed version absent in ADR')
        if name!='python':
            info=rows[f'A03-S{sid:02}']['metadata']
            require(info['version']==version and info['requires_python']=='>=3.10', 'published runtime requirement mismatch')
            # Empty advisory list is merely metadata, never a clean security verdict.
    for comp in plan['components']:
        require(set(comp['source_ids'])<=set(rows)|{'T-D01:sources.json'}, 'unknown component source')
        require(comp['version'] in ADR.read_text(), 'component version absent in ADR')
    expected_resources=[{k:r[k] for k in ('zone','vcpu','memory_mib','disk_gib')} for r in b['resources']]
    require(plan['resources']==expected_resources, 'resource proposal drift')
    require(len({r['zone'] for r in plan['resources']})==3, 'zone duplicated/missing')
    require({v['id'] for v in plan['decisions']}=={f'DEC-{i:02}' for i in range(1,7)}, 'missing/duplicate decision')
    require(next(x for x in plan['decisions'] if x['id']=='DEC-06')['blocking_scope']=='P1_only', 'model configuration blocks P0')


def validate_gaps(gaps):
    rows=gaps['gaps']
    require(gaps['state']=='proposed_only_no_cross_module_edit', 'gap proposal presented as applied')
    require(len(rows)==6 and {r['id'] for r in rows}=={f'GAP-{i:02}' for i in range(1,7)}, 'missing/duplicate gap')
    for row in rows:
        require(row['state']=='pending' and len(row['proposal'])>40 and row['observed'] and row['unblock'], 'gap falsely closed or empty')
        require(row['priority']==('P1_only' if row['id']=='GAP-02' else 'P0'), 'gap scope downgraded')
        for path in row['target_files']: safe_file(path)
        require(row['id'] in ADR.read_text(), 'gap absent in ADR')
    # Validate the reported gap against the actual machine contract, not just prose.
    defs=read(ROOT/'docs/contracts/v1-draft/protocol.schema.json')['$defs']
    require('kind' not in defs['Report']['properties'] and defs['Report']['properties']['intelligence']['minItems']==2, 'GAP-03 changed; re-evaluate instead of carrying stale claim')
    require('updated_at' in defs['Intelligence']['properties'] and 'fetched_at' not in defs['Intelligence']['properties'], 'GAP-04 changed; re-evaluate')
    require({'lease_id','attempt','fence'}<=set(defs['Lease']['required']), 'GAP-05 changed; re-evaluate')
    require('300s' in (ROOT/'docs/contracts/v1-draft/README.md').read_text(), 'C deadline changed')


def tasks(text):
    result={}
    for line in text.splitlines():
        match=re.match(r'^\| \[([ x])\] (T-[ABCD]\d{2})\b',line)
        if match:
            cells=[c.strip() for c in line.strip('|').split('|')]
            require(match[2] not in result,'duplicate task')
            result[match[2]]=dict(cells=cells,done=match[1]=='x',dependencies=set(re.findall(r'T-[ABCD]\d{2}',cells[2])))
    return result


def validate_tasks(text):
    current=tasks(text)
    baseline=tasks(git('show','bdb3ba6efe06460266606587cec625a975ba7822:docs/planning/backlog.md'))
    require(len(current)==37 and set(current)==set(baseline), 'task removed/renumbered')
    totals=dict.fromkeys('ABCD',0.0); p1=dict.fromkeys('ABCD',0.0); done=dict.fromkeys('ABCD',0.0)
    for tid,row in current.items():
        require(row['cells'][1:3]==baseline[tid]['cells'][1:3], 'role/estimate/dependency drift')
        if tid!='T-A03': require(row['cells']==baseline[tid]['cells'], 'other task modified')
        require(row['dependencies']<=set(current), 'unknown dependency')
        if tid=='T-A09': continue  # Full-team calendar buffer, not A single-role effort.
        amount=float(re.search(r'/ (\d+(?:\.\d+)?)$',row['cells'][1])[1])
        role=tid[2];totals[role]+=amount
        if '（P1）' in row['cells'][0]:p1[role]+=amount
        if row['done']:done[role]+=amount
    require(totals==dict(A=6.5,B=12.5,C=14.5,D=16.5), 'effort totals')
    require(p1==dict(A=0,B=0,C=1,D=2.5), 'P1 incorrectly counted')
    completed=read(HANDOFF)['status']=='done'
    require(done==dict(A=4.0 if completed else 3.5,B=1.5,C=1.5,D=1.5), 'W1 done estimate changed')
    visiting=set();visited=set()
    def visit(tid):
        require(tid not in visiting,'dependency cycle')
        if tid in visited:return
        visiting.add(tid)
        for parent in current[tid]['dependencies']:visit(parent)
        visiting.remove(tid);visited.add(tid)
    for tid in current:visit(tid)
    require(current['T-A03']['done']==completed and ('Done' if completed else 'Draft') in current['T-A03']['cells'][-1], 'A03 status disagrees with handoff')
    for tid in ('T-A10','T-B08','T-C03','T-C04','T-C07','T-C08','T-C09','T-D03','T-D05','T-D08','T-D09'):
        require(tid in current,'P0 missing')
    return dict(tasks=37,totals=totals,P1=p1,completed_estimate=done,total=50,P1_deferred_total=46.5,remaining_without_P1=38.0 if completed else 38.5,A09='full-team two-day buffer separately; not included in single-role total')


def validate_handoff(h):
    schema=read(ROOT/'docs/planning/ai-prompts/handoff.schema.json')
    Draft202012Validator(schema,format_checker=FORMAT).validate(h)
    require(h['task_id']=='T-A03' and h['stage']=='W1' and h['status'] in ('draft','done'), 'unexpected W1 state')
    completed=h['status']=='done'
    require(h['readiness']==dict(implementation_ready=True,integration_ready=False,acceptance_ready=completed),'false readiness')
    scoped=[r for r in h['reviews'] if r['role']=='owner_scope_confirmation']
    domain=[r for r in h['reviews'] if r['role']!='owner_scope_confirmation']
    require(len(domain)==4 and all(r['decision']=='pending' and r['record'] is None for r in domain),'invented domain approval')
    require({r['reviewer'] for r in domain}=={'herspacefly','qwqwq397','PYbCu','JJLR7'},'review routing')
    if completed:
        require(len(scoped)==1 and scoped[0]['decision']=='approved' and scoped[0]['reviewer']=='用户/项目负责人','missing scoped owner confirmation')
        require(scoped[0]['record']=='docs/acceptance/evidence/T-A03/user-confirmation.md' and scoped[0]['source_commit']==h['source_commit'],'confirmation source binding')
        record=safe_file(scoped[0]['record']).read_text()
        require('我现在授权你可以自批自合，所以请直接结束A03这一步，我要准备开始A05了' in record and h['source_commit'] in record and '仅 W1' in record and 'NOT_RUN' in record,'confirmation scope missing')
        require(not h['blockers'],'W1 Done has unresolved task blockers')
    else:
        require(not scoped and any(b['scope']=='accept' for b in h['blockers']),'draft must retain acceptance blocker')
    for artifact in h['artifacts']:safe_file(artifact['path'])
    for check in h['checks']:
        owner_check=completed and check['kind']=='manual' and check['evidence_path']=='docs/acceptance/evidence/T-A03/user-confirmation.md'
        if check['kind'] in ('real_integration','deployment','manual') and not owner_check:require(check['result']=='NOT_RUN' and check['exit_code'] is None,'fake runtime/manual result')
        if owner_check:require(check['result']=='PASS' and check['exit_code'] is None,'invalid manual owner confirmation')
        if check['result']=='NOT_RUN':require(check['exit_code'] is None,'NOT_RUN exit code')
        if check['result']=='PASS' and not owner_check:require(check['exit_code']==0 and check['evidence_path'],'PASS without evidence')
        if check['evidence_path']:safe_file(check['evidence_path'])
    for key in ('base_commit','source_commit'):
        if h[key]:require(git('cat-file','-t',h[key])=='commit','unknown source commit')
    facts=read(HERE/'dependency-facts.json')
    require(facts['default_branch']=='ZhiXieYunShu(Zhang)' and facts['repository']=='herspacefly/LuoJiaKaiYuan','wrong remote target')
    require(len(h['dependencies'])==3 and {r['task_id'] for r in h['dependencies']}=={'T-B01','T-C01','T-D01'}, 'missing dependency')
    for dep in h['dependencies']:
        actual=read(safe_file(dep['record_path']))
        fact=next(x for x in facts['dependencies'] if x['task_id']==dep['task_id'])
        require(actual['status']=='done' and dep['satisfied'] and dep['source_commit']==actual['source_commit']==fact['source_commit'],'W1 dependency claim mismatch')
        require(set(dep['used_for'])=={'integrate','accept'},'A03 has no development prerequisites')
        require(fact['merged'] and fact['base']==facts['default_branch'],'dependency unmerged/wrong base')
        subprocess.run(['git','merge-base','--is-ancestor',fact['merge_commit'],facts['base_commit']],cwd=ROOT,check=True,capture_output=True)
        require(git('cat-file','-t',dep['source_commit'])=='commit','dependency source not available')
        safe_file('docs/acceptance/evidence/'+dep['task_id']+'/user-confirmation.md')
    return facts


def validate_experiments(rows):
    require(len(rows)==8 and {r['id'] for r in rows}=={f'EXP-{i:02}' for i in range(1,9)},'missing experiment')
    known=set(tasks((ROOT/'docs/planning/backlog.md').read_text()))
    b01={r['id'] for r in read(ROOT/'docs/acceptance/evidence/T-B01/experiments.json')}
    sc=set(re.findall(r'SC-\d{2}',(ROOT/'docs/acceptance/security-cases.md').read_text()))
    for row in rows:
        require(row['actual']=='NOT_RUN' and len(row['positive'])>60 and len(row['negative'])>60,'fake or empty experiment result')
        require(set(row['prerequisites'])<=known and row['prerequisites'],'unknown experiment task')
        require(set(row['b01_experiments'])<=b01,'unknown B01 experiment reference')
        require(set(row['security_cases'])<=sc,'unknown SC reference')
    for index in (2,3):require({'T-B02','T-B04','T-C01','T-D03'}<=set(rows[index]['prerequisites']),'C07 isolation/input prerequisite removed')
    foundation=rows[1]
    require(set(foundation['prerequisites'])=={'T-A05','T-B02'},'B04 foundation experiment must not require B04 completion')
    require(foundation.get('phase')=='foundation_only' and set(foundation['security_cases'])=={'SC-28','SC-29'},'foundation evidence cannot claim full job isolation')
    followup=foundation.get('followup',{})
    require(followup.get('owner_task')=='T-D04' and followup.get('prerequisites')==['T-B05'] and followup.get('actual')=='NOT_RUN','full job isolation remains D04 after B05')
    require('T-A07' in rows[-1]['prerequisites'],'P1 unlocked early')


def anchors(text):
    values=set(); counts={}
    for heading in re.findall(r'^#{1,6}\s+(.+?)\s*#*$',re.sub(r'```.*?```','',text,flags=re.S),re.M):
        slug=''.join(c for c in re.sub(r'[`*_]','',heading).lower() if not unicodedata.category(c).startswith('P') or c in '-_')
        slug=re.sub(r'\s','-',slug); n=counts.get(slug,0);values.add(slug+(f'-{n}' if n else ''));counts[slug]=n+1
    return values


def check_links(files):
    count=0
    for path in files:
        for link in re.findall(r'\[[^\]]*\]\(([^\s)]+)\)',re.sub(r'```.*?```','',path.read_text(),flags=re.S)):
            if re.match(r'^[a-zA-Z]+:',link):continue
            name,_,fragment=unquote(link).partition('#')
            target=(path.parent/name).resolve() if name else path
            require(target.is_relative_to(ROOT) and target.exists(),'broken relative link: '+link)
            if fragment:require(target.is_file() and fragment in anchors(target.read_text()),'broken anchor: '+link)
            count+=1
    return count


def self_test(plan,schema,sources,h,gaps,experiments):
    passed=[]
    def reject(name,fn):
        try:fn()
        except (ValueError,ValidationError):passed.append(name)
        else:raise ValueError('fault was accepted: '+name)
    mutations=[('missing_component',lambda p:p['components'].pop()),('duplicate_component',lambda p:p['components'].__setitem__(1,copy.deepcopy(p['components'][0]))),('wrong_version',lambda p:p['components'][0].update(version='1.25')),('fake_digest',lambda p:p['components'][0].update(binary_digest='sha256:'+'a'*64)),('fake_runtime',lambda p:p['components'][0].update(runtime_result='PASS')),('fake_adoption',lambda p:p.update(adoption='approved',decision_record='AI says yes')),('open_uncovered',lambda p:p['policy'].update(uncovered_write_paths='enabled')),('fail_open',lambda p:p['policy'].update(fail_closed=False)),('loosen_receive',lambda p:p['policy'].update(receive_seconds=11)),('loosen_scan',lambda p:p['policy'].update(scan_attempt_seconds=300)),('no_malicious_intel',lambda p:p['policy'].update(separate_malicious_intelligence=False)),('repo_ignore',lambda p:p['policy'].update(repository_ignores_allowed=True)),('registry_rules',lambda p:p['policy'].update(registry_rules_allowed=True)),('ai_enabled',lambda p:p['ai'].update(enabled=True)),('ai_budget',lambda p:p['ai'].update(approved_budget_usd=1)),('model_blocks_P0',lambda p:p['decisions'][-1].update(blocking_scope='accept')),('bad_date',lambda p:p.update(checked_on='2026-02-30')),('future_date',lambda p:p.update(checked_on='2099-01-01')),('unknown_source',lambda p:p['components'][0].update(source_ids=['unknown'])),('resource_drift',lambda p:p['resources'][0].update(memory_mib=1024))]
    for name,mutate in mutations:
        bad=copy.deepcopy(plan);mutate(bad);reject(name,lambda:validate_plan(bad,schema,sources))
    for name,mutate in [('fake_Done',lambda v:v.update(status='done',reviews=v['reviews'][:4])),('fake_review',lambda v:v['reviews'][1].update(decision='approved',record='AGENTS.md')),('fake_ready',lambda v:v['readiness'].update(acceptance_ready=not v['readiness']['acceptance_ready'])),('fake_integrate',lambda v:v['readiness'].update(integration_ready=True)),('unsatisfied_dependency',lambda v:v['dependencies'][0].update(satisfied=False)),('wrong_dependency_SHA',lambda v:v['dependencies'][0].update(source_commit='a'*40))]:
        bad=copy.deepcopy(h);mutate(bad);reject(name,lambda:validate_handoff(bad))
    bad=copy.deepcopy(experiments);bad[0]['actual']='PASS';reject('fake_experiment',lambda:validate_experiments(bad))
    bad=copy.deepcopy(experiments);bad[2]['prerequisites'].remove('T-B04');reject('no_isolation_prereq',lambda:validate_experiments(bad))
    bad=copy.deepcopy(experiments);bad[1]['prerequisites'].append('T-B04');reject('foundation_self_dependency',lambda:validate_experiments(bad))
    bad=copy.deepcopy(experiments);bad[1]['security_cases'].append('SC-30');reject('foundation_claims_job_token_coverage',lambda:validate_experiments(bad))
    bad=copy.deepcopy(gaps);bad['gaps'].pop();reject('missing_gap',lambda:validate_gaps(bad))
    bad=copy.deepcopy(sources);bad['sources'][0]['checked_at_utc']='2020-01-01T00:00:00Z';reject('stale_source',lambda:validate_plan(plan,schema,bad))
    text=(ROOT/'docs/planning/backlog.md').read_text();reject('P0_removed',lambda:validate_tasks('\n'.join(l for l in text.splitlines() if not l.startswith('| [ ] T-C08'))))
    reject('traversal',lambda:safe_file('../AGENTS.md'));reject('duplicate_json',lambda:parse('{"x":1,"x":2}'));reject('nonfinite_json',lambda:parse('{"x":NaN}'))
    if h['status']=='done':
        bad=copy.deepcopy(h);bad['reviews'][-1]['source_commit']='a'*40;reject('wrong_owner_confirmation_SHA',lambda:validate_handoff(bad))
        bad=copy.deepcopy(h);bad['checks'][5].update(result='PASS',exit_code=0);reject('owner_confirmation_fakes_deployment',lambda:validate_handoff(bad))
    return passed


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test',action='store_true')
    parser.add_argument('--report',type=Path,default=HERE/'static-report.json')
    args=parser.parse_args();report_path=args.report.resolve()
    require(report_path==HERE/'static-report.json','report must stay within T-A03 evidence')
    report=dict(result='FAIL',kind='W1_document_and_synthetic_rejection_only',source_commit=git('rev-parse','HEAD'),working_tree='input_sha256 identifies checked bytes including uncommitted task files',checked_at_utc=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),python=sys.version.split()[0],jsonschema=importlib.metadata.version('jsonschema'),runtime=dict.fromkeys(['deployment','platform','scanner','ci','isolation','final_ref','recovery','model','independent_review'],'NOT_RUN'))
    report_path.write_text(json.dumps(report)+'\n')
    try:
        plan,schema,sources,h,gaps,experiments=[read(p) for p in (HERE/'baseline.example.json',HERE/'baseline.schema.json',HERE/'sources.json',HANDOFF,HERE/'reconciliation.json',HERE/'experiments.json')]
        validate_plan(plan,schema,sources);validate_gaps(gaps);validate_handoff(h);validate_experiments(experiments)
        capacity=validate_tasks((ROOT/'docs/planning/backlog.md').read_text())
        deps=read(HERE/'dependency-static-report.json');require(deps['result']=='PASS' and len(deps['tasks'])==3,'dependency static check missing/failed')
        for task,result in deps['tasks'].items():
            require(result['result']=='PASS','dependency failed')
            for name,digest in result['input_sha256'].items():require(hashlib.sha256(safe_file(name).read_bytes()).hexdigest()==digest,'dependency input changed since current static check')
        subprocess.run(['git','apply','--check',str(HERE/'coordination.patch')],cwd=ROOT,check=True,capture_output=True)
        files=[ADR,ROOT/'docs/planning/milestones.md',ROOT/'docs/planning/backlog.md',*HERE.glob('*.md'),*HANDOFF.parent.glob('*.md')]
        links=check_links(files)
        cases=self_test(plan,schema,sources,h,gaps,experiments) if args.self_test else []
        inputs=sorted(set(files+list(HERE.glob('*.json'))+list(HERE.glob('*.py'))+[HERE/'coordination.patch',HANDOFF,ROOT/'docs/planning/ai-prompts/handoff.schema.json',ROOT/'docs/contracts/v1-draft/protocol.schema.json',ROOT/'docs/contracts/v1-draft/README.md',ROOT/'docs/acceptance/evidence/T-B01/deployment-plan.example.json',ROOT/'docs/acceptance/evidence/T-D01/design.example.json']))
        report.update(result='PASS',components=len(plan['components']),decisions=6,gaps=6,experiments_not_run=8,official_sources=23,relative_links=links,capacity=capacity,rejecting_self_tests=cases,input_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs if p!=report_path})
    except (ValueError,ValidationError,KeyError,OSError,subprocess.SubprocessError) as error:
        report['error']=str(error)
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('input_sha256','rejecting_self_tests')},ensure_ascii=False))
    print('rejecting_self_tests='+str(len(report.get('rejecting_self_tests',[]))))
    return report['result']!='PASS'


if __name__=='__main__':
    raise SystemExit(main())
