"""Offline D09 evidence checks; never signs independent review or merge permission."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / 'docs/acceptance/evidence/T-D09'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sources(mapping, commit, *, compare_current=True):
    require(bool(mapping), 'Missing source manifest')
    for name, expected in mapping.items():
        path = Path(name)
        require(not path.is_absolute() and '..' not in path.parts, 'Invalid source path')
        if compare_current:
            raw = (ROOT / path).read_bytes()
            require(digest(raw) == expected, 'Current source changed: ' + name)
        committed = subprocess.check_output(['git', 'show', commit + ':' + name], cwd=ROOT)
        require(digest(committed) == expected, 'Recorded commit differs: ' + name)


def local_contract(report, expected):
    require(report['task_id'] == 'T-D09' and report['kind'] == 'protocol_double'
            and report['real_platform'] == 'NOT_RUN' and report['result'] == 'PASS', 'Invalid local classification')
    rows = report['cases']
    require(len(rows) == len(expected) and all(row['result'] == 'PASS' for row in rows), 'Incomplete local checks')
    require({row['test'].rsplit('.', 1)[-1] for row in rows} == expected, 'Case coverage mismatch')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    require(not args.report.exists() and not args.report.is_symlink(), 'New report required')
    result = {'task_id': 'T-D09', 'kind': 'document', 'result': 'FAIL',
              'acceptance_ready': False, 'independent_review': 'NOT_RUN', 'errors': []}
    try:
        cases = read(ROOT / 'tests/fixtures/security_bypass/cases.json')['cases']
        expected = {row['test'] for row in cases}
        require(len(cases) == len(expected) == 32, 'Invalid fixed case index')
        local = read(EVIDENCE / 'local-verified.json')
        local_contract(local, expected)
        sources(local['source_sha256'], local['source_commit'])
        if args.self_test:
            rejected = 0
            for mutation in ('skip', 'missing', 'duplicate', 'real-label'):
                fake = copy.deepcopy(local)
                if mutation == 'skip': fake['cases'][0]['result'] = 'NOT_RUN'
                elif mutation == 'missing': fake['cases'].pop()
                elif mutation == 'duplicate': fake['cases'][0] = fake['cases'][1]
                else: fake['kind'] = 'real_integration'
                try: local_contract(fake, expected)
                except ValueError: rejected += 1
            require(rejected == 4, 'Checker accepted corrupted evidence')
            result['negative_cases_rejected'] = rejected
        fixed = read(EVIDENCE / 'identity-fixed.json')
        require(fixed['result'] == 'PASS' and fixed['rejection'] == 'RUNTIME_IDENTITY_REUSED'
                and fixed['permit_issued'] is False and fixed['execution'] == 'NOT_RUN', 'Identity fix not verified')
        for row in read(EVIDENCE / 'dependencies.json')['dependencies']:
            require(digest((ROOT / row['record_path']).read_bytes()) == row['record_sha256'],
                    'Dependency handoff changed: ' + row['task_id'])
        remote = EVIDENCE / 'real'
        execution = read(remote / 'execution.json')
        manifest = read(remote / 'source-manifest.json')
        require(manifest['source_commit'] == execution['source_commit'], 'Replay source mismatch')
        # Full tree provenance remains tied to its real execution commit. Only
        # inputs consumed by moderation must also match the current checkout;
        # later local-test instrumentation is independent of that real run.
        sources(manifest['source_sha256'], manifest['source_commit'], compare_current=False)
        wrapper = {p: manifest['source_sha256'][p] for p in (
            'tests/integration/security_bypass/run_real.py', 'tests/integration/security_bypass/bootstrap.py')}
        sources(wrapper, manifest['source_commit'])
        moderation = read(remote / 'moderation.json')
        invocation = read(remote / 'moderation.invocation.json')
        require(invocation['task_id'] == 'T-D09' and invocation['kind'] == 'real_integration'
                and invocation['suite'] == 'moderation' and invocation['result'] == 'PASS'
                and invocation['report_sha256'] == digest((remote / 'moderation.json').read_bytes()),
                'Real invocation/report mismatch')
        require(moderation['source_commit'] == invocation['source_commit'] == manifest['source_commit'],
                'Moderation source mismatch')
        require(moderation['result'] == 'PASS' and moderation['cleanup'] == 'PASS'
                and moderation['original_containers_preserved'] is True
                and len(moderation['cases']) >= 136 and all(row['result'] == 'PASS' for row in moderation['cases']),
                'Real moderation or cleanup failed')
        sources(moderation['source_sha256'], moderation['source_commit'])
        require(execution['original_platform_preserved'] and execution['execution_pool_empty'], 'Postflight failed')
        steps = {row['id']: row for row in execution['steps']}
        require(steps['moderation']['exit_code'] == 0 and steps['moderation']['result'] == 'PASS', 'Real step failed')
        gates = {name: steps[name]['result'] for name in ('gate-confirmed', 'gate-unknown')}
        for name, state in gates.items():
            row = steps[name]
            if state == 'NOT_RUN':
                require(row['exit_code'] is None and row['job_started'] is False
                        and row['reason'] == 'EXECUTION_DISK_HEADROOM'
                        and row['preflight']['execution_free_bytes'] < row['preflight']['required_free_bytes'],
                        'Invalid gate blocker')
            else:
                # Gate PASS needs its own original report, not an execution label.
                report = read(remote / (name + '.json'))
                require(state == report['result'] == 'PASS' and report['fixture_cleanup']['residue'] is False,
                        'Gate report absent or failed')
        result.update(result='PASS', local_cases=len(cases), real_moderation_cases=len(moderation['cases']),
                      real_gates=gates, integration_ready=all(state == 'PASS' for state in gates.values()))
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        result['errors'].append(str(exc))
    args.report.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0 if result['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
