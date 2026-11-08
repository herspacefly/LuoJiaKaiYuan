"""T-A05 文档检查；从仓库根运行 python3 docs/acceptance/evidence/T-A05/check.py。
只读本地文档，退出 0 通过、1 失败；不安装依赖、不访问服务。
"""
import json
import re
import sys
from pathlib import Path
from collections import defaultdict
ROOT = Path(__file__).resolve().parents[4]
def rows(path, pattern):
    return [[c.strip() for c in l.strip().strip('|').split('|')] for l in (ROOT/path).read_text().splitlines() if re.match(pattern,l)]
def graph_check(graph):
    active, done = set(), set()
    def visit(k):
        assert k in graph, f'unknown dependency {k}'
        assert k not in active, f'cycle {k}'
        if k in done: return
        active.add(k)
        for d in graph[k]: visit(d)
        active.remove(k); done.add(k)
    for k in graph: visit(k)
def validate(value, schema):
    types = {'object':dict,'array':list,'string':str,'boolean':bool,'integer':int,'null':type(None)}
    ts = schema.get('type',list(types)); ts = [ts] if isinstance(ts,str) else ts
    assert any(type(value) is types[t] for t in ts), 'type'
    if 'enum' in schema: assert value in schema['enum'], 'enum'
    if isinstance(value,dict):
        assert set(schema.get('required',[])) <= value.keys(), 'required'
        if schema.get('additionalProperties') is False: assert value.keys() <= schema.get('properties',{}).keys(), 'extra'
        for k,v in value.items():
            if k in schema.get('properties',{}): validate(v,schema['properties'][k])
    if isinstance(value,list):
        assert len(value)>=schema.get('minItems',0), 'minItems'
        if schema.get('uniqueItems'): assert len({json.dumps(x,sort_keys=True) for x in value})==len(value),'unique'
        for v in value: validate(v,schema.get('items',{}))
    if isinstance(value,str):
        assert len(value)>=schema.get('minLength',0),'minLength'
        if 'pattern' in schema: assert re.search(schema['pattern'],value),'pattern'
def main():
    tasks=rows('docs/planning/backlog.md',r'^\| \[[ x]\] T-')
    graph={re.search(r'T-[ABCD]\d{2}',r[0])[0]:set(re.findall(r'T-[ABCD]\d{2}',r[2])) for r in tasks}
    assert len(graph)==len(tasks)==37
    assert all(len(r)==6 and all(r) for r in tasks)
    graph_check(graph)
    totals=defaultdict(float); p1=defaultdict(float)
    for r in tasks:
        m=re.fullmatch(r'([ABCD]) / ([\d.]+)',r[1])
        if m:
            totals[m[1]]+=float(m[2])
            if 'P1' in r[0]: p1[m[1]]+=float(m[2])
    matrix=rows('docs/research/github-feature-matrix.md',r'^\| [A-Z]+-\d{2} \|')
    ids=[r[0] for r in matrix]; assert len(ids)==len(set(ids))==123
    source=(ROOT/'docs/research/sources.md').read_text()+(ROOT/'docs/research/security-sources.md').read_text()
    for r in matrix:
        assert len(r)==9 and all(r),r[0]
        assert r[7] in ('未部署','未开发','暂缓'),r[0]
        for s in re.findall(r'(?:GH|GT|S)\d{2}',r[8]): assert s in source,s
    execution=rows('docs/planning/task-execution.md',r'^\| \[T-')
    assert {re.search(r'T-[ABCD]\d{2}',r[0])[0] for r in execution}==set(graph)
    assert all(len(r)==5 and all(r) for r in execution)
    for path in ROOT.rglob('*.md'):
        raw=path.read_bytes()
        assert b'\r' not in raw and raw.endswith(b'\n'),f'format {path}'
        assert all(l==l.rstrip() for l in raw.decode().splitlines()),f'trailing whitespace {path}'
    for path in (ROOT/'.github/ISSUE_TEMPLATE').glob('*.md'):
        text=path.read_text(); assert text.startswith('---\n') and '\n---\n' in text[4:]
        for key in ['name:','about:','title:','labels:','assignees:']: assert key in text,key
    links=0
    for path in ROOT.rglob('*.md'):
        if '.git' in path.parts: continue
        content=path.read_text()
        for dest in re.findall(r'(?<!!)\[[^\]\n]+\]\(([^\s)]+)\)',content):
            if re.match(r'^[a-zA-Z]+:',dest) or dest.startswith('#'): continue
            target=dest.split('#')[0]
            assert (path.parent/target).exists(),f'broken link {path.relative_to(ROOT)}: {dest}'
            links+=1
    for name in ['ISSUE_TEMPLATE/bug_report.md','ISSUE_TEMPLATE/feature_request.md','ISSUE_TEMPLATE/task.md','PULL_REQUEST_TEMPLATE.md']:
        assert (ROOT/'.github'/name).read_bytes()==(ROOT/'.gitea'/name).read_bytes(),name
    security=rows('docs/security/code-security-plan.md',r'^\| \d{2} \|')
    assert [r[0] for r in security]==[f'{i:02}' for i in range(1,25)]
    criteria=(ROOT/'docs/acceptance/criteria.md').read_text()
    for r in security:
        for t in re.findall(r'T-[ABCD]\d{2}',r[4]): assert t in graph,t
        for ac in re.findall(r'AC-[A-Z]+',r[5]): assert f'## {ac}' in criteria,ac
    schema=json.loads((ROOT/'docs/planning/ai-prompts/handoff.schema.json').read_text())
    handoff=ROOT/'docs/planning/ai-handoffs/T-A05/handoff.json'
    if handoff.exists(): validate(json.loads(handoff.read_text()),schema)
    for bad in [{'a':{'b'},'b':{'a'}},{'a':{'missing'}}]:
        try: graph_check(bad)
        except AssertionError: pass
        else: raise AssertionError('negative graph accepted')
    for bad in [{'task_id':'T-A05'}, {'readiness':{'acceptance_ready':'yes'}}]:
        try: validate(bad,schema)
        except AssertionError: pass
        else: raise AssertionError('invalid handoff accepted')
    print(json.dumps({'result':'PASS','tasks':len(tasks),'matrix':len(matrix),'relative_file_links':links,'security_mappings':len(security),'person_days':dict(totals),'p1_days':dict(p1),'negative_cases_rejected':4,'limitations':'File targets only; anchors/rendering/UI/member confirmations require separate review.'},ensure_ascii=False,indent=2))
if __name__=='__main__':
    try: main()
    except (AssertionError,ValueError) as e:
        print('FAIL:',e);sys.exit(1)
