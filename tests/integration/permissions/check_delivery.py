#!/usr/bin/env python3
"""Offline T-D02 delivery checks; a green schema never substitutes for real ACL.

The fixed coverage below is independent of a report's summary counters. Evidence
must bind both the current files and the blobs in its recorded Git source.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import itertools
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
ROLES = ('anonymous', 'nonmember', 'read', 'write', 'admin')
TRANSPORTS = ('api', 'web', 'https', 'ssh')
VISIBILITIES = ('public', 'private')
CORE_CELLS = frozenset(itertools.product(ROLES, TRANSPORTS, VISIBILITIES, ('read', 'write')))
SPECIAL_CELLS = frozenset().union(
    itertools.product(ROLES, ('web', 'api'), VISIBILITIES, ('settings',)),
    itertools.product(ROLES, ('api',), VISIBILITIES, ('merge',)),
    itertools.product(ROLES[1:], ('api',), ('private',), ('identity',)),
    itertools.product(('read', 'write', 'admin'), TRANSPORTS, VISIBILITIES, ('revoke-read',)),
    itertools.product(('read', 'write', 'admin'), ('api',), VISIBILITIES, ('revoke-write', 'revoke-settings')),
    itertools.product(('write', 'admin'), ('https', 'ssh'), VISIBILITIES, ('protect-direct', 'protect-force')),
    {
        ('write', 'api', 'private', 'escalation'),
        ('admin', 'api', 'private', 'unassigned'),
        ('anonymous', 'ssh', 'public', 'wrong-key'),
        ('read', 'api', 'private', 'unavailable'),
        ('read', 'api', 'private', 'recover'),
        ('write', 'api', 'private', 'revoke-token-api'),
        ('write', 'https', 'private', 'revoke-token-https'),
        ('write', 'ssh', 'private', 'ssh-token-independent'),
    },
)
REQUIRED_CELLS = CORE_CELLS | SPECIAL_CELLS
# These are implemented/reused source files, not evidence or arbitrary user files.
REQUIRED_SOURCES = frozenset({
    'tests/integration/permissions/run.py',
    'tests/integration/permissions/provision.py',
    'tests/integration/permissions/matrix.py',
    'tests/fixtures/permissions/README.md',
    'infra/platform/verify_collaboration.py',
    'infra/platform/collaboration-policy.json',
    'infra/platform/manage.py',
    'infra/platform/compose.yaml',
    'infra/platform/gitea.app.ini',
    'infra/platform/Caddyfile',
    'infra/platform/images.lock.json',
    'infra/platform/postgres-init.sh',
    'services/integration/luojia_gitea/client.py',
    'services/integration/luojia_gitea/__init__.py',
})
SHA = re.compile(r'[0-9a-f]{40}')
DIGEST = re.compile(r'[0-9a-f]{64}')


class DeliveryError(ValueError):
    """Fixed, safe diagnostics; never include raw upstream responses."""


def require(condition, message):
    if not condition:
        raise DeliveryError(message)


def local_path(root, value):
    require(isinstance(value, str) and value and '\\' not in value,
            'invalid repository-relative path')
    path = PurePosixPath(value)
    require(not path.is_absolute() and '..' not in path.parts and ':' not in value,
            'invalid repository-relative path')
    resolved = (root / value).resolve()
    require(resolved.is_relative_to(root.resolve()), 'path escaped repository')
    return resolved


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(root, args):
    result = subprocess.run(['git', '-C', str(root), *args], capture_output=True, check=False)
    require(result.returncode == 0, 'source Git object or ancestry unavailable')
    return result.stdout


def validate_sources(report, root=ROOT, required_sources=None):
    if required_sources is None:
        helpers = {str(p.relative_to(root)) for p in (root / 'tests/integration/permissions').glob('*.py')}
        required_sources = REQUIRED_SOURCES | helpers
    source = report.get('source_commit')
    require(isinstance(source, str) and SHA.fullmatch(source), 'missing or invalid source commit')
    require(report.get('source_dirty') is False, 'tested source was dirty or unknown')
    hashes = report.get('input_sha256')
    require(isinstance(hashes, dict) and hashes, 'missing source file hashes')
    require(required_sources.issubset(hashes), 'required source file hash omitted')
    git(root, ['merge-base', '--is-ancestor', source, 'HEAD'])
    for name, expected in hashes.items():
        path = local_path(root, name)
        require(isinstance(expected, str) and DIGEST.fullmatch(expected), 'invalid source digest')
        require(path.is_file(), 'tested source file missing')
        require(digest(path.read_bytes()) == expected, 'current source hash mismatch')
        committed = git(root, ['show', source + ':' + name])
        require(digest(committed) == expected, 'recorded source commit hash mismatch')
    return len(hashes)


def validate_coverage(checks):
    """Require every independent ACL cell before the runner can turn green."""
    require(isinstance(checks, list) and checks, 'missing real ACL checks')
    ids, cells = set(), set()
    for item in checks:
        require(isinstance(item, dict), 'invalid real check')
        check_id = item.get('id')
        require(isinstance(check_id, str) and check_id and check_id not in ids, 'missing or duplicate check id')
        ids.add(check_id)
        # Deferred extension work belongs in handoff next/dependencies, not as a
        # falsely green core report or a silently ignored failed required case.
        require(item.get('result') == 'PASS', 'real report contains failed or unrun checks')
        require(item.get('category') in ('real_integration', 'deployment'), 'substitute check in real report')
        cell = tuple(item.get(key) for key in ('role', 'transport', 'visibility', 'operation'))
        if cell in REQUIRED_CELLS:
            require(item.get('category') == 'real_integration', 'core ACL lacks real integration category')
            require(cell not in cells, 'duplicate core coverage cell')
            cells.add(cell)
    require(cells == REQUIRED_CELLS, 'required five-role public/private transport or security coverage missing')
    return {'real_checks': len(checks), 'core_cells': len(cells & CORE_CELLS),
            'special_cells': len(cells & SPECIAL_CELLS), 'required_cells': len(cells)}


def validate_report(report, root=ROOT, required_sources=None):
    require(isinstance(report, dict), 'real report is not an object')
    require(report.get('task_id') == 'T-D02', 'wrong task evidence')
    require(report.get('kind') == 'real_disposable_core_permissions', 'substitute is not real ACL evidence')
    require(report.get('result') == 'PASS', 'real ACL run did not pass')
    require(report.get('cleanup') == 'PASS', 'real environment cleanup did not pass')
    source_files = validate_sources(report, root, required_sources)
    coverage = validate_coverage(report.get('checks'))
    return {'source_commit': report['source_commit'], 'source_files': source_files,
            **coverage, 'real_integration': 'PASS'}


def validate_handoff(handoff, root=ROOT, real_report=None, real_path=None):
    # Real ACL execution uses validate_coverage, which needs only the standard
    # library. Require the schema dependency only for this offline handoff check.
    import jsonschema

    schema = json.loads((root / 'docs/planning/ai-prompts/handoff.schema.json').read_text())
    try:
        jsonschema.Draft202012Validator(schema).validate(handoff)
    except jsonschema.ValidationError as error:
        raise DeliveryError('handoff schema failed at ' + '/'.join(str(p) for p in error.absolute_path)) from None
    require(handoff['task_id'] == 'T-D02', 'wrong handoff task')
    for item in handoff['artifacts']:
        require(local_path(root, item['path']).is_file(), 'handoff artifact missing')
    require(handoff['artifacts'], 'handoff has no artifacts')
    for name in ('PROGRESS.md', 'BLOCKED.md', 'handoff.json'):
        require((root / 'docs/planning/ai-handoffs/T-D02' / name).is_file(), 'required handoff file missing')
    dependencies = {item['task_id']: item for item in handoff['dependencies']}
    require(len(dependencies) == len(handoff['dependencies']), 'duplicate dependency')
    for task in ('T-A05', 'T-C01', 'T-B03', 'T-C02'):
        require(task in dependencies and dependencies[task]['satisfied'] is True, 'required dependency not satisfied')
        item = dependencies[task]
        require(item['record_path'] is not None, 'dependency has no record')
        record = json.loads(local_path(root, item['record_path']).read_text())
        require(record.get('task_id') == task and record.get('status') == 'done', 'dependency record not done')
        require(record.get('source_commit') == item['source_commit'], 'dependency source mismatch')
        needed = {'develop'} if task in ('T-A05', 'T-C01') else {'integrate', 'accept'}
        require(needed.issubset(item['used_for']), 'dependency layer omitted')
    if real_report is not None:
        require(handoff['source_commit'] == real_report.get('source_commit'), 'handoff source differs from tested source')
        if handoff['readiness']['integration_ready'] or handoff['readiness']['acceptance_ready']:
            require(real_report.get('result') == 'PASS', 'integration ready without passing real evidence')
        if real_path is not None:
            records = [item for item in handoff['checks'] if item['kind'] == 'real_integration'
                       and item['evidence_path'] == real_path]
            require(records, 'handoff omits real evidence reference')
            require(all(item['result'] == real_report.get('result') for item in records), 'handoff real result mismatch')
            require(all(item['exit_code'] == 0 for item in records) if real_report.get('result') == 'PASS' else True,
                    'passing handoff evidence lacks successful command')
    elif handoff['readiness']['integration_ready'] or handoff['readiness']['acceptance_ready']:
        raise DeliveryError('readiness claimed without real evidence')
    if handoff['readiness']['acceptance_ready'] or handoff['status'] == 'done':
        approved = [item for item in handoff['reviews'] if item['decision'] == 'approved'
                    and item['source_commit'] == handoff['source_commit'] and item['record']]
        require(approved, 'acceptance lacks source-bound review')
        for item in approved:
            if not item['record'].startswith('https://'):
                require(local_path(root, item['record']).is_file(), 'review record missing')
        require(not handoff['blockers'], 'acceptance claimed with unresolved blockers')
    return {'handoff_schema': 'PASS', 'dependencies': len(dependencies)}


def check(root=ROOT, real_path='docs/acceptance/evidence/T-D02/real-permissions.json'):
    handoff = json.loads((root / 'docs/planning/ai-handoffs/T-D02/handoff.json').read_text())
    path = local_path(root, real_path)
    require(path.is_file(), 'real permissions report missing; NOT_RUN')
    real = json.loads(path.read_text())
    result = validate_report(real, root)
    result.update(validate_handoff(handoff, root, real, real_path))
    return {'task_id': 'T-D02', 'kind': 'offline_delivery_validation', 'result': 'PASS', **result,
            'checked_at': datetime.now(timezone.utc).isoformat(),
            'limitations': 'Offline source/coverage checks do not independently prove request outcomes or human approval.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--real-report', default='docs/acceptance/evidence/T-D02/real-permissions.json')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args(argv)
    try:
        result = check(real_path=args.real_report)
    except (DeliveryError, OSError, ValueError) as error:
        result = {'task_id': 'T-D02', 'kind': 'offline_delivery_validation', 'result': 'FAIL',
                  'error': str(error) if isinstance(error, DeliveryError) else type(error).__name__,
                  'checked_at': datetime.now(timezone.utc).isoformat()}
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result['result'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
