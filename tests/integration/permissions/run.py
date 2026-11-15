#!/usr/bin/env python3
"""Run core ACL checks only against a fresh, loopback-only disposable instance."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'infra/platform'))
sys.path.insert(0, str(ROOT / 'services/integration'))
import verify_collaboration as b03
import provision


def input_hashes():
    inputs = list((ROOT / 'tests/integration/permissions').glob('*.py'))
    inputs += [ROOT / path for path in (
        'tests/fixtures/permissions/README.md',
        'infra/platform/verify_collaboration.py', 'infra/platform/manage.py',
        'infra/platform/compose.yaml', 'infra/platform/gitea.app.ini',
        'infra/platform/Caddyfile', 'infra/platform/images.lock.json',
        'infra/platform/postgres-init.sh', 'infra/platform/collaboration-policy.json',
        'services/integration/luojia_gitea/__init__.py',
        'services/integration/luojia_gitea/client.py',
    )]
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(inputs)}


def git_value(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args], text=True).strip()


def execute(report):
    import matrix
    folder = None
    stack = None
    try:
        report['phase'] = 'environment'
        report['environment'] = b03.require_engine_for_probe()
        # The reviewed image lock must already be cached; do not fetch arbitrary
        # containers or execute repository-supplied scripts during an ACL probe.
        report['images'] = b03.EXPECTED_IMAGE_REFS
        for image in b03.EXPECTED_IMAGE_REFS.values():
            checked = b03.manage.run(['docker', 'image', 'inspect', image])
            b03.require(checked.returncode == 0, 'D02_PINNED_IMAGE_NOT_CACHED')
        folder = Path(tempfile.mkdtemp(prefix='collaboration-probe-td02-', dir=b03.PROBE_PARENT))
        folder.chmod(0o700)
        report['phase'] = 'configuration'
        project = 'luojia-b03-collab-' + secrets.token_hex(6)
        report['project'] = project
        report['resource_profile'] = 'T-B03 tb03-collaboration-v1 (unchanged guard)'
        https_port, ssh_port = b03.find_free_port(), b03.find_free_port()
        while https_port == ssh_port:
            ssh_port = b03.find_free_port()
        values = b03.create_secret_material(folder)
        app = b03.render_app_ini(folder, values, https_port, ssh_port)
        caddy = b03.render_caddyfile(folder)
        b03.validate_rendered_settings(app, caddy, (folder / 'secrets/gitea_signing_key.pub').read_text().strip())
        model = b03.build_profile(folder, project, https_port, ssh_port)
        b03.guard_profile(model, folder, project, https_port, ssh_port)
        private_mounts = provision.prepare_private_mounts(folder)
        report['configuration'] = {
            'generated_app_ini_sha256': hashlib.sha256(app.encode()).hexdigest(),
            'generated_caddyfile_sha256': hashlib.sha256(caddy.encode()).hexdigest(),
            'loopback_only': True, 'actions_enabled': False,
            'hooks_enabled': False, 'external_code_execution': False,
            'private_mounts': private_mounts,
        }
        stack = b03.DisposableStack(folder, project, model, https_port, ssh_port)
        if hasattr(os, 'sync'):
            os.sync()
        report['phase'] = 'startup'
        stack.start()
        ca = stack.export_ca()
        api = b03.ApiClient(https_port, ca)
        _, version, _ = api.request('GET', '/api/v1/version')
        b03.require(version.get('version') == '28.3.0', 'D02_GITEA_VERSION_DRIFT')
        report['environment']['gitea_version'] = version['version']
        report['phase'] = 'accounts'
        actors = provision.accounts(stack, api, folder, ca)
        policy = b03.read_policy()
        seed = provision.seed_repository(folder)
        setup_audit = b03.Audit()
        report['phase'] = 'repositories'
        team_ids = b03.create_org_teams_repos(api, policy, actors, seed, https_port, setup_audit)
        known_hosts, fingerprint = b03.prepare_known_hosts(stack, folder)
        report['ssh_host_key_fingerprint'] = fingerprint
        report['data_ownership'] = {
            'organization': policy['organization']['name'],
            'repositories': [r['name'] for r in policy['repositories']] + ['d02-unassigned'],
            'owner': 'separate disposable bootstrap; actors are not site administrators or organization owners',
            'input': 'tests/fixtures/permissions/README.md; reviewed plain text only',
            'seed_sha': b03.require_git_success(b03.git_run(['-C', str(seed), 'rev-parse', 'HEAD']), 'D02_SEED_SHA'),
            'lifetime': 'one probe invocation; exact project resources destroyed in finally',
        }
        ctx = SimpleNamespace(folder=folder, stack=stack, api=api, accounts=actors,
                              organization=policy['organization']['name'], team_ids=team_ids,
                              known_hosts=known_hosts, seed=seed, policy=policy)
        report['phase'] = 'permission_checks'
        matrix.exercise(ctx, report)
        b03.require(report['checks'] and all(c['result'] == 'PASS' for c in report['checks']),
                    'D02_CHECKS_NOT_ALL_PASS')
        import check_delivery
        # Validate coverage independently before this command can exit green.
        # Source and handoff binding are checked offline after publication.
        check_delivery.validate_coverage(report['checks'])
        report['result'] = 'PASS'
    finally:
        if stack is not None:
            try:
                stack.cleanup()
            except BaseException:
                report['cleanup'] = 'FAIL'
                report['recovery_workspace'] = str(folder)
                report['result'] = 'FAIL'
                raise
        if folder is not None:
            shutil.rmtree(folder)
            report['cleanup'] = 'PASS'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-disposable-write', action='store_true', required=True,
                        help='acknowledge creation/deletion of NEW test resources only')
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args(argv)
    report = dict(task_id='T-D02', kind='real_disposable_core_permissions',
                  checked_at=datetime.now(timezone.utc).isoformat(), result='FAIL', checks=[],
                  cleanup='NOT_RUN', source_commit=git_value('rev-parse', 'HEAD'),
                  source_dirty=bool(git_value('status', '--porcelain', '--',
                    'tests/integration/permissions', 'tests/fixtures/permissions',
                    'infra/platform', 'services/integration/luojia_gitea/client.py')),
                  scope='single-server restricted demonstration; Gitea core ACL only',
                  not_claimed=['C03 sessions, C06 reports and D09 cross-service ACL',
                               'CI execution isolation, scanners or model connectivity',
                               'complete AC-AUTH, AC-GATE or production acceptance'])
    # Invalidate an older green report before configuration or Engine checks.
    b03.write_report(args.report, report)
    try:
        report['input_sha256'] = input_hashes()
        execute(report)
    except (Exception, KeyboardInterrupt) as error:
        report['result'] = 'FAIL'
        # Arbitrary exception text can contain URLs, bodies, commands or tokens.
        report['error_type'] = type(error).__name__
        import traceback
        frames = traceback.extract_tb(error.__traceback__)
        if frames:
            report['error_location'] = {'function': frames[-1].name, 'line': frames[-1].lineno}
        import urllib.error
        if isinstance(error, urllib.error.URLError):
            report['transport_error_type'] = type(error.reason).__name__
            number = getattr(error.reason, 'errno', None)
            if type(number) is int:
                report['transport_errno'] = number
        if isinstance(error, b03.manage.Refused):
            # Fixed identifiers only, never arbitrary helper diagnostic text.
            import re
            if re.fullmatch(r'D02_[A-Z0-9_]+', str(error)):
                report['error_code'] = str(error)
            if report.get('phase') == 'startup':
                category = re.search(r'^disposable collaboration stack startup failed; category=([a-z-]{1,50});', str(error))
                if category:
                    report['startup_category'] = category[1]
                states = re.search(r'; service states=(\[.*?\]); diagnostic=', str(error))
                if states:
                    entries = json.loads(states[1])
                    report['startup_service_states'] = [
                        {key: value for key, value in entry.items()
                         if key in ('Service', 'State', 'Health', 'ExitCode')
                         and (type(value) is int or isinstance(value, str)
                              and re.fullmatch(r'[A-Za-z0-9_-]{1,40}', value))}
                        for entry in entries if isinstance(entry, dict)]
    finally:
        report['finished_at'] = datetime.now(timezone.utc).isoformat()
        b03.write_report(args.report, report)
    print(json.dumps({'result': report['result'], 'checks': len(report['checks']),
                      'cleanup': report['cleanup'], 'error_type': report.get('error_type'),
                      'error_code': report.get('error_code')}, ensure_ascii=False))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
