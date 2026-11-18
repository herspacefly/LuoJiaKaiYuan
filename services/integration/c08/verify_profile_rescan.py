"""Rescan an unchanged retained candidate with the owner-approved D05 profile.

The former disposable Gitea no longer exists. This proves the exact old scan
input again; it does not revive its C04 tasks, approvals, or merge permission.
"""
import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from verify_native_candidate import (DEMO, ROOT, git, prepare_d05, verify_d05, write,
                                     digest, sha)
from luojia_scanner.supply.sast import profile


def verify_rescan(outcome, value, profile_digest):
    verify_d05(outcome, value)
    native = outcome['report']['report']
    if (native['d05_verdict'] != 'pass' or native['profile_digest'] != profile_digest
            or native['profile_approved'] is not True
            or any(native['checks'][key]['verdict'] != 'pass'
                   for key in ('sast', 'sca', 'malicious_package'))):
        raise ValueError('Rescan did not pass the approved bounded profile')


def verify(assignment_path, previous_path, pins_path, report):
    source = git(ROOT, 'rev-parse', 'HEAD').decode().strip()
    if git(ROOT, 'status', '--porcelain'):
        raise ValueError('Clean committed fixture source required')
    assignment = json.loads(assignment_path.read_bytes())
    previous_raw = previous_path.read_bytes()
    previous = json.loads(previous_raw)
    pins = json.loads(pins_path.read_bytes())['snapshot_pins']
    value = assignment['value']
    lock, profile_digest = profile()
    if (lock['state'] != 'APPROVED' or assignment['pins'] != pins
            or {kind: digest(item) for kind, item in assignment['snapshots'].items()} != pins):
        raise ValueError('Approved profile and independently pinned intelligence required')
    for kind in ('sast', 'sca'):
        old = previous['d05_jobs'][kind]['report']['report']
        if old['input_digest'] != digest(value) or old['binding_digest'] != digest(value['binding']):
            raise ValueError('Retained candidate differs from the previous scan input')
    if any(previous['candidate'][key] != value['binding'][key] for key in
           ('instance_id', 'repository_id', 'pr_number', 'head_sha', 'base_sha', 'candidate_tree_oid')):
        raise ValueError('Previous report identifies a different candidate')
    result = {
        'source_commit': source, 'result': 'RUNNING', 'candidate': previous['candidate'],
        'previous_report_sha256': sha(previous_raw),
        'previous_source_commit': previous['source_commit'],
        'previous_verdicts': {kind: previous['d05_jobs'][kind]['report']['report']['checks'][kind]['verdict']
                              for kind in ('sast', 'sca')},
        'input_digest': digest(value), 'binding_digest': digest(value['binding']),
        'profile_digest': profile_digest, 'rules_sha256': lock['rules_sha256'],
        'snapshot_pins': pins, 'profile_approval': lock['approval'], 'runs': {},
        'former_c04_c08_tasks_reused': False, 'final_merge': 'NOT_RUN',
    }
    write(report, result)
    try:
        with TemporaryDirectory(prefix='luojia-c08-profile-rescan-') as folder:
            _, _, approved, controller, args, options = prepare_d05(Path(folder), assignment, source)
            if approved is not True:
                raise ValueError('Profile was not approved in the built scanner')
            for kind in ('sast', 'sca'):
                outcome = controller(*args, **options).scan_case('c08-assigned')
                result['runs'][kind] = outcome
                write(report, result)
                verify_rescan(outcome, value, profile_digest)
        result['result'] = 'PASS'
    except BaseException:
        result['result'] = 'FAIL'
        raise
    finally:
        write(report, result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assignment', type=Path, required=True)
    parser.add_argument('--previous-report', type=Path, required=True)
    parser.add_argument('--official-pins', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if (os.getuid() != 0 or ROOT.parent != Path('/tmp') or not ROOT.name.startswith('luojia-c08-native-')
            or args.report.exists() or args.report.is_symlink() or (DEMO / '.local').exists()):
        parser.error('private clean disposable checkout and fresh report/context required')
    result = verify(args.assignment, args.previous_report, args.official_pins, args.report)
    print(json.dumps({'result': result['result'], 'candidate': result['candidate'],
                      'verdicts': {kind: run['report']['report']['checks'][kind]['verdict']
                                   for kind, run in result['runs'].items()}}))
