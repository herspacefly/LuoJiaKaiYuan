#!/usr/bin/env python3
"""T-A06 operator driver for existing disposable core probes.

`plan` never starts a service. `run` calls only the four reviewed, fixed probe
entry points. Each probe creates its OWN temporary Gitea stack; this is not a
single-instance core/CI integration test. No URL, token or uploaded code is an
input to this driver. Existing reports are never overwritten.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / 'docs/acceptance/evidence/T-A06'
SOURCE_ROOTS = ('.gitea', 'infra/platform', 'services/integration/luojia_gitea',
                'services/integration/c03', 'tests/integration/permissions',
                'tests/fixtures/permissions', 'docs/acceptance/evidence/T-A06/core_demo.py')
DEPENDENCIES = ('T-B03', 'T-B04', 'T-C02', 'T-C03', 'T-D02', 'T-C07')
SUITES = ('b03', 'c02', 'd02', 'c03')
TASK_IDS = dict(zip(SUITES, ('T-B03', 'T-C02', 'T-D02', 'T-C03')))
SHA = re.compile(r'[0-9a-f]{40}')
HASH = re.compile(r'[0-9a-f]{64}')
B03_REQUIRED = frozenset((
    'TB03-CONFIG', 'OPS-02-profile', 'SEC-signing-key-preflight', 'ORG-01/02',
    'AC-AUTH-api', 'ORG-02-admin-boundary', 'REP-02/06 AC-AUTH-git', 'REP-03/05',
    'REP-07', 'ISS-03/PR-06', 'ISS-01/02', 'REP-16/SEC-01/02', 'SC-06-core',
    'PR-01/02/03/04 SEC-02', 'ORG-01/AC-AUTH-revoke'))
B03_DEFERRED = frozenset(('AC-GATE-trusted-source-final-ref', 'AC-PUSH-global-entry-coverage'))
C02_BASELINE = frozenset((
    'reader_identity', 'writer_same_principal', 'reader_repository',
    'repositories_all_pages', 'pulls_all_pages', 'reader_write_denied',
    'writer_write_allowed', 'private_visibility_control', 'outsider_private_hidden',
    'anonymous_private_hidden', 'revocable_before'))
C03_REQUIRED = frozenset((
    'gitea-version', 'postgres-migrate', 'independent-least-privilege-db',
    'integration-cannot-connect-gitea-db', 'real-https-health', 'real-https-readiness',
    'native-user-login-c03-reader', 'native-oauth-consent-c03-reader',
    'real-code-exchange-c03-reader', 'callback-replay-c03-reader',
    'oauth-read-scope-cannot-write', 'reader-access', 'reader-no-write',
    'cross-user-private-hidden', 'anonymous-rejected', 'forged-identity',
    'same-session-acl-revocation', 'csrf-missing-denied', 'csrf-cross-origin-denied',
    'logout', 'logged-out-rejected', 'same-oauth-grant-revoked',
    'gitea-offline-fails-closed', 'gitea-offline-readiness', 'gitea-offline-logout',
    'gitea-offline-logged-out'))


class Refused(ValueError):
    """Fixed diagnostic identifiers only; never stringify upstream exceptions."""


def require(value, code):
    if not value:
        raise Refused(code)


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args, root=ROOT):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True)
    require(result.returncode == 0, 'GIT_QUERY_FAILED')
    return result.stdout.strip()


def repo_path(value, root=ROOT):
    require(isinstance(value, str) and value and '\\' not in value and ':' not in value,
            'INVALID_REPOSITORY_PATH')
    relative = PurePosixPath(value)
    require(not relative.is_absolute() and '..' not in relative.parts, 'INVALID_REPOSITORY_PATH')
    candidate = root / value
    require(candidate.resolve().is_relative_to(root.resolve()), 'PATH_ESCAPED_REPOSITORY')
    require(not any(p.is_symlink() for p in (candidate, *candidate.parents) if p.is_relative_to(root)),
            'SYMLINK_REFUSED')
    require(candidate.is_file(), 'RECORD_MISSING')
    return candidate


def dependency_receipts(root=ROOT):
    """Read accepted records, not a caller-provided satisfied boolean.

    These are bounded historical prerequisite receipts. Their dates are retained;
    they do not turn any current T-A06 NOT_RUN check green.
    """
    receipts = []
    for task in DEPENDENCIES:
        record = f'docs/planning/ai-handoffs/{task}/handoff.json'
        if task == 'T-B03' and not (root / record).exists():
            record = 'docs/acceptance/evidence/T-B03/closeout.json'
            data = json.loads(repo_path(record, root).read_text())
            require(data.get('task_id') == task and data.get('merged') is True and
                    data.get('cleanup') == 'PASS', 'B03_LEGACY_CLOSEOUT_NOT_ACCEPTED')
            require(SHA.fullmatch(data.get('merge_commit', '')) is not None, 'B03_MERGE_SHA_MISSING')
            git('merge-base', '--is-ancestor', data['merge_commit'], 'HEAD', root=root)
            paths = [record, 'docs/planning/ai-handoffs/T-B03/PROGRESS.md',
                     'docs/planning/ai-handoffs/T-B03/BLOCKED.md',
                     'docs/acceptance/evidence/T-B03/user-authorization.md',
                     'docs/acceptance/evidence/T-B03/collaboration.json']
            real = json.loads(repo_path(paths[-1], root).read_text())
            require(real.get('result') == 'PASS' and real.get('task_id') == task,
                    'DEPENDENCY_REAL_EVIDENCE_FAILED')
            require(cleanup_passed(real.get('cleanup')), 'DEPENDENCY_CLEANUP_FAILED')
        else:
            data = json.loads(repo_path(record, root).read_text())
            require(data.get('task_id') == task and data.get('status') == 'done',
                    'DEPENDENCY_NOT_DONE')
            require(all(data.get('readiness', {}).get(name) is True for name in
                        ('implementation_ready', 'integration_ready', 'acceptance_ready')),
                    'DEPENDENCY_NOT_READY')
            real_checks = [c for c in data.get('checks', []) if c.get('kind') == 'real_integration'
                           and c.get('result') == 'PASS' and c.get('exit_code') == 0]
            require(real_checks, 'DEPENDENCY_REAL_EVIDENCE_MISSING')
            approved = [r for r in data.get('reviews', []) if r.get('decision') == 'approved'
                        and r.get('source_commit') == data.get('source_commit')
                        and isinstance(r.get('record'), str) and not r['record'].startswith('http')]
            require(approved, 'DEPENDENCY_REVIEW_RECORD_MISSING')
            paths = [record, *[c['evidence_path'] for c in real_checks],
                     *[r['record'] for r in approved]]
            for check in real_checks:
                path = repo_path(check['evidence_path'], root)
                require(path.suffix == '.json', 'DEPENDENCY_REAL_REPORT_NOT_JSON')
                real = json.loads(path.read_text())
                if task == 'T-B04':
                    require(real.get('ok') is True, 'DEPENDENCY_REAL_EVIDENCE_FAILED')
                elif task == 'T-C07':
                    require(real.get('result') == 'CAPABILITY_EXPERIMENT_RECORDED' and
                            real.get('capability', {}).get('production_gate') == 'NO_GO' and
                            real.get('production_authorization') is False,
                            'C07_LIMITED_CAPABILITY_RECORD_MISMATCH')
                elif task == 'T-B03':
                    require(real.get('task_id') == task and real.get('result') == 'PASS' and
                            cleanup_passed(real.get('cleanup')), 'DEPENDENCY_REAL_EVIDENCE_FAILED')
                    closeout_path = 'docs/acceptance/evidence/T-B03/closeout.json'
                    closeout = json.loads(repo_path(closeout_path, root).read_text())
                    require(closeout.get('merged') is True and
                            closeout.get('source_commit') == data.get('source_commit'),
                            'B03_LEGACY_CLOSEOUT_NOT_ACCEPTED')
                    merged = closeout.get('merge_commit', '')
                    require(SHA.fullmatch(merged) is not None, 'B03_MERGE_SHA_MISSING')
                    git('merge-base', '--is-ancestor', merged, 'HEAD', root=root)
                    aliases = {'policy': 'infra/platform/collaboration-policy.json',
                               'script': 'infra/platform/verify_collaboration.py',
                               'base_manage': 'infra/platform/manage.py',
                               'base_compose': 'infra/platform/compose.yaml',
                               'base_app_ini': 'infra/platform/gitea.app.ini',
                               'gitea_pr_template': '.gitea/PULL_REQUEST_TEMPLATE.md'}
                    for alias, name in aliases.items():
                        require(real.get('input_sha256', {}).get(alias) == digest(repo_path(name, root)),
                                'B03_ACCEPTED_SOURCE_HASH_MISMATCH')
                        require(git('rev-parse', merged + ':' + name, root=root) ==
                                git('rev-parse', 'HEAD:' + name, root=root), 'B03_MERGED_SOURCE_MISMATCH')
                    paths.append(closeout_path)
                else:
                    require(real.get('task_id') == task and real.get('result') == 'PASS',
                            'DEPENDENCY_REAL_EVIDENCE_FAILED')
                    require(real.get('source_commit') == data.get('source_commit'),
                            'DEPENDENCY_EVIDENCE_SOURCE_MISMATCH')
        require(SHA.fullmatch(data.get('source_commit', '')) is not None,
                'DEPENDENCY_SOURCE_SHA_MISSING')
        receipts.append({'task_id': task, 'record_path': record,
                         'source_commit': data['source_commit'],
                         'record_sha256': {p: digest(repo_path(p, root)) for p in sorted(set(paths))},
                         'scope': 'accepted restricted prerequisite; not a current T-A06 execution'})
    return receipts


def source_snapshot(source_commit, root=ROOT):
    require(isinstance(source_commit, str) and SHA.fullmatch(source_commit), 'SOURCE_SHA_REQUIRED')
    require(git('rev-parse', 'HEAD', root=root) == source_commit, 'SOURCE_COMMIT_MISMATCH')
    require(not git('status', '--porcelain', '--untracked-files=all', '--', *SOURCE_ROOTS, root=root),
            'TESTED_SOURCE_DIRTY')
    files = git('ls-files', '--', *SOURCE_ROOTS, root=root).splitlines()
    require(files, 'TESTED_SOURCE_MISSING')
    return {name: digest(repo_path(name, root)) for name in files}


def commands(python, source_commit, output_dir, root=ROOT):
    return {
        'b03': [python, str(root / 'infra/platform/verify_collaboration.py'),
                '--report', str(output_dir / 'b03.json')],
        'c02': [python, '-m', 'luojia_gitea.verify_real', '--allow-disposable-write',
                '--source-commit', source_commit, '--report', str(output_dir / 'c02.json')],
        'd02': [python, str(root / 'tests/integration/permissions/run.py'),
                '--allow-disposable-write', '--report', str(output_dir / 'd02.json')],
        'c03': [python, str(root / 'services/integration/c03/verify_real.py'),
                '--allow-disposable-write', '--report', str(output_dir / 'c03.json')],
    }


def cleanup_passed(value):
    # B03's exact legacy success text is intentionally accepted; arbitrary
    # strings such as PASS_BUT_FAILED must never count as successful cleanup.
    return (value == 'PASS' or value == 'PASS: random task containers/networks/volumes and credential workspace removed'
            or isinstance(value, dict) and value.get('result') == 'PASS')


def pass_cases(items, key, required, minimum=0):
    require(isinstance(items, list) and len(items) >= minimum, 'REQUIRED_COVERAGE_MISSING')
    require(all(isinstance(c, dict) and c.get('result') == 'PASS' and
                isinstance(c.get(key), str) and c[key] for c in items), 'REAL_CASE_NOT_PASS')
    ids = [c[key] for c in items]
    require(len(set(ids)) == len(ids), 'DUPLICATE_CASE')
    require(set(required).issubset(ids), 'REQUIRED_COVERAGE_MISSING')
    return len(ids)


def d02_required_ids():
    roles = ('anonymous', 'nonmember', 'read', 'write', 'admin')
    ids = {f'{transport}-{visibility}-{role}-{operation}'
           for transport in ('api', 'web', 'https', 'ssh')
           for visibility in ('public', 'private') for role in roles
           for operation in ('read', 'write')}
    ids |= {f'{transport}-{visibility}-{role}-settings' for transport in ('api', 'web')
            for visibility in ('public', 'private') for role in roles}
    ids |= {f'merge-{visibility}-{role}' for visibility in ('public', 'private') for role in roles}
    ids |= {f'identity-{role}' for role in roles[1:]}
    ids |= {f'revoke-{role}-{visibility}-{operation}' for role in ('read', 'write', 'admin')
            for visibility in ('public', 'private')
            for operation in ('api', 'web', 'https', 'ssh', 'write', 'settings')}
    ids |= {f'protect-{operation}-{visibility}-{role}-{transport}'
            for operation in ('direct', 'force') for visibility in ('public', 'private')
            for role in ('write', 'admin') for transport in ('https', 'ssh')}
    ids |= {'writer-escalation-denied', 'admin-unassigned-private-denied',
            'unregistered-ssh-key-denied', 'upstream-unavailable', 'upstream-recovered',
            'token-revoked-api', 'token-revoked-https', 'token-revocation-does-not-revoke-ssh'}
    return frozenset(ids)


def validate_report(suite, report, source_commit, started_at):
    require(isinstance(report, dict) and report.get('task_id') == TASK_IDS[suite], 'WRONG_TASK_REPORT')
    require(report.get('result') == 'PASS', 'CHILD_REPORT_NOT_PASS')
    require(cleanup_passed(report.get('cleanup')), 'CHILD_CLEANUP_NOT_PASS')
    stamp = report.get('checked_at', report.get('checked_at_utc'))
    try:
        parsed = datetime.fromisoformat(stamp)
        require(parsed.tzinfo is not None, 'REPORT_TIMESTAMP_MISSING')
        checked = parsed.timestamp()
    except (TypeError, ValueError):
        raise Refused('REPORT_TIMESTAMP_MISSING') from None
    require(started_at - 2 <= checked <= time.time() + 5, 'STALE_OR_FUTURE_REPORT')
    if suite != 'b03':
        require(report.get('source_commit') == source_commit, 'REPORT_SOURCE_MISMATCH')
    if suite == 'b03':
        require(report.get('kind') == 'real_disposable_core_collaboration', 'SUBSTITUTE_REPORT_REFUSED')
        rows = report.get('checks')
        require(isinstance(rows, list), 'REQUIRED_COVERAGE_MISSING')
        required = [r for r in rows if r.get('id') not in B03_DEFERRED]
        count = pass_cases(required, 'id', B03_REQUIRED, len(B03_REQUIRED))
        deferred = [r for r in rows if r.get('id') in B03_DEFERRED]
        require({r['id'] for r in deferred} == B03_DEFERRED and
                len(deferred) == len(B03_DEFERRED) and
                all(r.get('result') == 'NOT_RUN' for r in deferred), 'B03_DEFERRED_SCOPE_CHANGED')
        require(SHA.fullmatch(report.get('verified_merge_sha', '')) is not None, 'MERGE_SHA_MISSING')
        require(all(r.get('category') in ('deployment', 'real_integration') for r in required),
                'SUBSTITUTE_REPORT_REFUSED')
        return {'pass_cases': count, 'not_run': sorted(B03_DEFERRED),
                'verified_merge_sha': report['verified_merge_sha']}
    if suite == 'c02':
        require(report.get('kind') == 'real_integration', 'SUBSTITUTE_REPORT_REFUSED')
        baseline, revoked = report.get('baseline', {}), report.get('revoked', {})
        for phase in (baseline, revoked):
            require(phase.get('result') == 'PASS' and phase.get('source_commit') == source_commit,
                    'C02_PHASE_NOT_PASS')
        count = pass_cases(baseline.get('cases'), 'case', C02_BASELINE, len(C02_BASELINE))
        count += pass_cases(revoked.get('cases'), 'case', {'revoked_after'}, 1)
        count += pass_cases(report.get('checks'), 'case', {'legal_repository_names', 'untrusted_ca_rejected'}, 2)
        faults = report.get('faults', {})
        require(faults.get('kind') == 'real_gitea_with_controlled_https_fault_proxy' and
                faults.get('result') == 'PASS', 'C02_FAULT_PROXY_NOT_RECORDED')
        proxy_count = pass_cases(faults.get('cases'), 'case',
                                {'rate', 'recover503', 'unavailable', 'disconnect', 'timeout', 'post_not_retried'}, 6)
        return {'pass_cases': count, 'controlled_fault_proxy_cases': proxy_count,
                'fault_proxy_is_platform_rate_limit_acceptance': False}
    if suite == 'd02':
        require(report.get('kind') == 'real_disposable_core_permissions', 'SUBSTITUTE_REPORT_REFUSED')
        require(report.get('source_dirty') is False, 'REPORT_SOURCE_DIRTY_OR_UNKNOWN')
        count = pass_cases(report.get('checks'), 'id', d02_required_ids(), 174)
        require(all(r.get('category') == 'real_integration' for r in report['checks']),
                'SUBSTITUTE_REPORT_REFUSED')
        return {'pass_cases': count, 'required_permission_cases': len(d02_required_ids())}
    require(report.get('original_containers_preserved') is True, 'ORIGINAL_CONTAINERS_CHANGED')
    require(report.get('scope', '').startswith('Real disposable Gitea OAuth and PostgreSQL'),
            'SUBSTITUTE_REPORT_REFUSED')
    return {'pass_cases': pass_cases(report.get('cases'), 'case', C03_REQUIRED, 53)}


def safe_new_directory(path, evidence=EVIDENCE):
    path = Path(os.path.abspath(path))
    require(path != evidence and path.is_relative_to(evidence), 'OUTPUT_MUST_BE_UNDER_A06')
    require(not any(p.is_symlink() for p in (path, *path.parents) if p.is_relative_to(evidence)),
            'OUTPUT_SYMLINK_REFUSED')
    require(not path.exists(), 'OUTPUT_ALREADY_EXISTS')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.mkdir(mode=0o700)
    return path


def save_json(path, value, exclusive=False):
    with path.open('x' if exclusive else 'w', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def invoke(command, env, timeout=1800):
    # The owned child entry points save their redacted JSON. Their terminal
    # output can contain upstream diagnostics; do not copy it into evidence.
    process = subprocess.Popen(command, cwd=ROOT, env=env,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        return process.wait(timeout=timeout)
    except (subprocess.TimeoutExpired, KeyboardInterrupt):
        process.send_signal(signal.SIGINT)
        try:
            process.wait(timeout=180)  # Give the child's finally cleanup a chance.
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        raise Refused('CHILD_INTERRUPTED_CLEANUP_MUST_BE_RECHECKED') from None


def local_engine():
    host = os.environ.get('DOCKER_HOST')
    require(host is None or host.startswith('unix:///'), 'REMOTE_DOCKER_ENDPOINT_REFUSED')
    result = subprocess.run(['docker', 'context', 'inspect'], capture_output=True, text=True)
    require(result.returncode == 0, 'DOCKER_CONTEXT_UNAVAILABLE')
    contexts = json.loads(result.stdout)
    require(len(contexts) == 1 and contexts[0].get('Endpoints', {}).get('docker', {}).get('Host', '').startswith('unix:///'),
            'REMOTE_DOCKER_ENDPOINT_REFUSED')


def run_suites(source_commit, output_dir, python, suites, allow_write, runner=invoke):
    require(allow_write, 'EXPLICIT_DISPOSABLE_WRITE_REQUIRED')
    sources = source_snapshot(source_commit)
    dependencies = dependency_receipts()
    local_engine()
    output_dir = safe_new_directory(output_dir)
    report = {'task_id': 'T-A06', 'kind': 'real_disposable_core_probe_collection',
              'source_commit': source_commit, 'checked_at': now(), 'finished_at': None,
              'result': 'FAIL', 'source_sha256': sources, 'dependencies': dependencies,
              'topology': 'separate fresh local stacks per suite; no shared core/CI instance',
              'scope': 'fixed harmless core/API/ACL demonstration only', 'suites': [],
              'not_claimed': ['complete AC-CORE/AC-AUTH/AC-CI', 'trusted merge AC-GATE',
                              'production or arbitrary untrusted-code safety']}
    summary_path = output_dir / 'core-results.json'
    save_json(summary_path, report, exclusive=True)
    env = os.environ.copy()
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    env['PYTHONPATH'] = os.pathsep.join(str(ROOT / name) for name in
                                      ('services/integration', 'services/integration/c03'))
    selected = commands(python, source_commit, output_dir)
    halted = False
    try:
        for suite in suites:
            item = {'suite': suite, 'result': 'NOT_RUN', 'exit_code': None,
                    'command': selected[suite], 'report_path': str((output_dir / (suite + '.json')).relative_to(ROOT)),
                    'cleanup': 'NOT_RUN'}
            report['suites'].append(item)
            if halted:
                item['reason'] = 'EARLIER_CLEANUP_UNKNOWN_OR_FAILED'
                continue
            child_path = output_dir / (suite + '.json')
            require(not child_path.exists(), 'CHILD_REPORT_ALREADY_EXISTS')
            started = time.time()
            try:
                item['exit_code'] = runner(selected[suite], env)
                require(child_path.is_file() and not child_path.is_symlink(), 'CHILD_REPORT_MISSING')
                child = json.loads(child_path.read_text())
                item['report_sha256'] = digest(child_path)
                item['cleanup'] = 'PASS' if cleanup_passed(child.get('cleanup')) else 'FAIL_OR_UNKNOWN'
                item['coverage'] = validate_report(suite, child, source_commit, started)
                require(item['exit_code'] == 0, 'CHILD_EXIT_NOT_ZERO')
                item['result'] = 'PASS'
            except (Exception, KeyboardInterrupt) as error:
                item['result'] = 'FAIL'
                item['reason'] = str(error) if isinstance(error, Refused) else type(error).__name__
                halted = item['cleanup'] != 'PASS'
            save_json(summary_path, report)
        require(source_snapshot(source_commit) == sources, 'TESTED_SOURCE_CHANGED_DURING_RUN')
        require(dependency_receipts() == dependencies, 'DEPENDENCY_RECORD_CHANGED_DURING_RUN')
        if all(item['result'] == 'PASS' for item in report['suites']):
            report['result'] = 'PASS'
    except (Exception, KeyboardInterrupt) as error:
        report['error_code'] = str(error) if isinstance(error, Refused) else type(error).__name__
    finally:
        report['finished_at'] = now()
        save_json(summary_path, report)
    return report


def plan(source_commit, python, output_dir, suites):
    selected = commands(python, source_commit, output_dir)
    return {'task_id': 'T-A06', 'kind': 'execution_plan', 'result': 'NOT_RUN',
            'source_commit': source_commit, 'services_started': False,
            'topology': 'separate fresh local stacks per suite; no shared core/CI instance',
            'required_dependencies': list(DEPENDENCIES),
            'suites': [{'suite': s, 'result': 'NOT_RUN', 'command': selected[s]} for s in suites],
            'run_gate': 'six accepted prerequisite receipts, exact clean HEAD, local Docker and explicit disposable write',
            'ci': 'NOT_RUN: use B04/B05 admitted CI procedure separately',
            'scan_and_ai': 'NOT_RUN unless separately connected and actually exercised'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('plan', 'run'))
    parser.add_argument('--source-commit')
    parser.add_argument('--python', default=sys.executable,
                        help='existing interpreter with C03 locked dependencies; no install is performed')
    parser.add_argument('--output-dir', type=Path, default=EVIDENCE / 'runs')
    parser.add_argument('--suite', action='append', choices=SUITES)
    parser.add_argument('--allow-disposable-write', action='store_true')
    parser.add_argument('--report', type=Path, help='optional new plan file; run summary is OUTPUT_DIR/core-results.json')
    args = parser.parse_args(argv)
    suites = tuple(args.suite or SUITES)
    try:
        require(len(set(suites)) == len(suites), 'DUPLICATE_SUITE')
        source = args.source_commit or git('rev-parse', 'HEAD')
        require(SHA.fullmatch(source) is not None, 'SOURCE_SHA_REQUIRED')
        if args.mode == 'plan':
            report = plan(source, args.python, args.output_dir, suites)
            if args.report:
                target = Path(os.path.abspath(args.report))
                require(target.is_relative_to(EVIDENCE) and target.suffix == '.json', 'PLAN_PATH_INVALID')
                require(not any(p.is_symlink() for p in (target, *target.parents) if p.is_relative_to(EVIDENCE)),
                        'OUTPUT_SYMLINK_REFUSED')
                target.parent.mkdir(parents=True, exist_ok=True)
                save_json(target, report, exclusive=True)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0
        require(args.report is None, 'RUN_REPORT_OPTION_NOT_SUPPORTED')
        report = run_suites(source, args.output_dir, args.python, suites, args.allow_disposable_write)
        print(json.dumps({'task_id': 'T-A06', 'result': report['result'],
                          'suites': [{k: s[k] for k in ('suite', 'result', 'cleanup', 'exit_code')}
                                     for s in report['suites']]}, ensure_ascii=False))
        return 0 if report['result'] == 'PASS' else 1
    except (Exception, KeyboardInterrupt) as error:
        print(json.dumps({'task_id': 'T-A06', 'result': 'BLOCKED',
                          'code': str(error) if isinstance(error, Refused) else type(error).__name__}))
        return 2


if __name__ == '__main__':
    sys.exit(main())
