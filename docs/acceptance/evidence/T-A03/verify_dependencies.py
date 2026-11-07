#!/usr/bin/env python3
"""Re-run reviewed, tracked W1 static functions; write reports only into T-A03."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def main():
    report = dict(kind='reviewed_dependency_document_checks_only', checked_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), result='FAIL', tasks={}, runtime='NOT_RUN')
    try:
        for task in ('T-B01', 'T-C01', 'T-D01'):
            folder = ROOT / 'docs/acceptance/evidence' / task
            script = folder / 'check_static.py'
            # Reviewed imports/bodies: no network, service or repository sample execution.
            # run_path loads definitions without each script's __main__ and report writes.
            functions = runpy.run_path(str(script), run_name='a03_static_dependency')
            handoff = json.loads((ROOT/'docs/planning/ai-handoffs'/task/'handoff.json').read_text())
            read = lambda name: json.loads((folder/name).read_text())
            if task == 'T-C01':
                result = functions['main'](True)
                count = result['counts']
                extra_inputs = [ROOT / name for name in result['artifacts_sha256']]
            else:
                schema = read('deployment-plan.schema.json' if task == 'T-B01' else 'design.schema.json')
                plan = read('deployment-plan.example.json' if task == 'T-B01' else 'design.example.json')
                sources = read('sources.json')
                functions['validate_plan'](plan, schema, sources)
                if task == 'T-B01':
                    experiments = read('experiments.json')
                    functions['validate_experiments'](experiments, schema)
                    functions['validate_handoff'](handoff)
                    cases = functions['self_test'](plan, schema, sources, experiments, handoff)
                    links = functions['check_links']([ROOT/'docs/architecture/system.md', ROOT/'docs/onboarding/development.md', ROOT/'docs/planning/backlog.md', ROOT/'docs/planning/task-execution.md', *folder.glob('*.md'), *(ROOT/'docs/planning/ai-handoffs'/task).glob('*.md')])
                    extra_inputs = [ROOT/'docs/architecture/system.md', ROOT/'docs/onboarding/development.md']
                else:
                    fixtures, cases = read('fixtures.json'), read('cases.json')
                    functions['validate_fixtures'](fixtures, plan)
                    functions['validate_cases'](cases)
                    functions['validate_handoff'](handoff)
                    cases = functions['self_test'](plan, schema, sources, fixtures, cases, handoff)
                    links = functions['check_links']()
                    extra_inputs = [ROOT/'services/scanner/README.md', ROOT/'services/ai/README.md']
                count = dict(rejecting_self_tests=len(cases), local_links=links)
            inputs = sorted(set([*folder.glob('*.json'), *folder.glob('*.md'), script,
                *(ROOT/'docs/planning/ai-handoffs'/task).glob('*'), *extra_inputs,
                ROOT/'docs/planning/ai-prompts/handoff.schema.json',
                *[ROOT/p for p in ('README.md','docs/README.md','docs/planning/backlog.md',
                    'docs/planning/task-execution.md','docs/planning/ai-prompts/README.md',
                    'docs/planning/ai-prompts/d.md','docs/governance/member-onboarding-guide.md')]]))
            report['tasks'][task] = dict(result='PASS', counts=count, source_commit=handoff['source_commit'], input_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs})
        report['result'] = 'PASS'
    except Exception as error:
        report['error'] = str(error)
    report['checkout_commit'] = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    (HERE/'dependency-static-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k != 'tasks'},ensure_ascii=False))
    for task, result in report['tasks'].items(): print(task, result['result'], result['counts'])
    return report['result'] != 'PASS'


if __name__ == '__main__':
    raise SystemExit(main())
