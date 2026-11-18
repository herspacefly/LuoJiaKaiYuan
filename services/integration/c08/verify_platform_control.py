"""Run a complete native C08 staging gate, with all ordinary writers closed."""
import argparse
import hashlib
import json
import os
from pathlib import Path

import verify_native_candidate as native
from staging_control import StagingFixture, StagingSuite

REQUIRED = {f'W{index:02}' for index in range(1, 13)} | {f'F{index:02}' for index in range(1, 11)}


def summarize(confirmed, unknown):
    """Fail closed on missing families, wrong candidates, or cleanup uncertainty."""
    families = set()
    for case in (confirmed, unknown):
        if (case.get('result') != 'PASS' or case.get('platform_control', {}).get('result') != 'PASS'
                or case.get('platform_control', {}).get('scope') != 'fixed-candidate-staging-only'
                or case.get('fixture_cleanup') != {'container_removed': True, 'network_removed': True, 'residue': False}
                or case.get('staging_cleanup') != {'gateway_removed': True, 'client_network_removed': True}):
            raise ValueError('Staging execution or resource cleanup is incomplete')
        reports = case.get('admitted_reports', {})
        if set(reports) != {'ci', 'secret', 'sast', 'sca'} or case.get('non_gating_reports') != {}:
            raise ValueError('Staging lacks all four admitted native reports')
        for kind, row in reports.items():
            body = row['report']
            if (row['verdict'] != 'pass' or body['coverage'] != 'complete' or row['cleanup'] != 'confirmed'
                    or native.runtime_sha(body) != row['report_digest'] or not row.get('evidence_digest')
                    or row.get('candidate_digest') != case['approval']['candidate_digest']
                    or any(body['binding'][key] != case['candidate'][key] for key in
                           ('instance_id', 'repository_id', 'pr_number', 'head_sha', 'base_sha', 'candidate_tree_oid'))):
                raise ValueError('Staging report is incomplete or tampered')
        if len({row['container_id'] for row in reports.values()}) != 4:
            raise ValueError('Four checks did not use independent job containers')
        records = case.get('platform_checks', [])
        if not records:
            raise ValueError('No actual staging write-control evidence')
        for item in records:
            if (item.get('result') != 'PASS' or item.get('cleanup') != 'confirmed'
                    or item.get('candidate') != case['candidate'] or item.get('environment') != case['candidate']['instance_id'].removeprefix('c08-native-')
                    or item.get('gitea_version') != '28.3.0' or not item.get('time')
                    or 'refs_after' not in item or 'pr_after' not in item):
                raise ValueError('Staging check lacks exact environment/candidate/cleanup evidence')
            families.add(item['family'])
        actual = {(row['operation'], row['actor']) for row in records}
        route_labels = {row[1] for row in __import__('staging_control').write_cases('/api/v1/repos/b05-owner/reviewed-fixed',
                           case['candidate']['head_sha'], '0' * 40)}
        required = {(label, actor) for actor in ('writer', 'site-admin') for label in route_labels}
        required |= {(label, actor) for actor in ('writer', 'site-admin') for label in
                     ('push', 'force', 'branch-create', 'branch-delete', 'tag-create', 'tag-delete', 'multi-ref')}
        required |= {(operation, 'trusted-controller') for operation in (
            'ssh-and-shell-closed', 'repository-and-mirror-inventory', 'read-only-storage-and-exact-config',
            'metadata-credential-confined-to-private-control', 'backend-unreachable-from-client-network-initial',
            'backend-unreachable-from-client-network-restored', 'missing', 'unknown', 'expired', 'worker-revoked',
            'required-evidence-removed', 'policy-profile-changed', 'reviewer-live-acl-revoked', 'maintenance-state',
            'gateway-policy-drift', 'wrong-tree', 'wrong-parent', 'signer-policy-rotation', 'stale-pr-success',
            'stale-main', 'unsigned-commit', 'locked-main', 'locked-pr-success', 'concurrent-admin-metadata',
            'actual-hook-regenerate-resync-and-same-version-restart', 'offline-gitea-database-and-repository-restore',
            'independent-c08-database-not-restored')}
        if not required <= actual:
            raise ValueError('Missing staging operation/actor coverage: ' + str(sorted(required - actual)))
    if not REQUIRED <= families:
        raise ValueError('Unverified required staging families: ' + ','.join(sorted(REQUIRED - families)))
    if confirmed['source_commit'] != unknown['source_commit']:
        raise ValueError('Staging cases were run from different source versions')
    success = confirmed['final_merge']
    failed = unknown['final_merge']
    if (success.get('merged') is not True or success.get('state') != 'closed'
            or success.get('merge_commit_sha') != confirmed['candidate']['candidate_oid']
            or success.get('target_sha') != success['merge_commit_sha'] or success.get('permit_replay_refused') is not True
            or failed != {'request_state': 'unknown', 'error': 'EXECUTION_UNKNOWN',
                          'permit_state': 'burned', 'permit_replay_refused': True}):
        raise ValueError('Staging merge/replay/unknown behavior is unverified')
    return {'result': 'PASS', 'source_commit': confirmed['source_commit'],
            'platform_atomic_control_verified': True,
            'scope': 'fixed-candidate-staging-only', 'production_platform_modified': False,
            'production_atomic_control_verified': False, 'independent_human_acceptance': 'pending',
            'required_families': sorted(REQUIRED), 'verified_families': sorted(families),
            'checks_run': sum(len(case['platform_checks']) for case in (confirmed, unknown)),
            'candidates': {'confirmed': confirmed['candidate'], 'unknown': unknown['candidate']},
            'confirmed': success, 'unknown': failed, 'cleanup': 'confirmed'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-disposable-write', action='store_true', required=True)
    parser.add_argument('--case', choices=('confirmed', 'unknown'), required=True)
    parser.add_argument('--official', type=Path, required=True)
    parser.add_argument('--official-pins', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if (os.getuid() != 0 or native.ROOT.parent != Path('/tmp')
            or not native.ROOT.name.startswith('luojia-c08-native-')
            or args.report.exists() or args.report.is_symlink()
            or any((component / '.local').exists() for component in (native.DEMO, native.D08))):
        parser.error('Fresh private disposable root source, report, and scanner contexts required')
    result = native.verify(args.official, args.official_pins, args.report,
                           fixture_factory=StagingFixture, platform_suite=StagingSuite,
                           expect_unknown=args.case == 'unknown')
    print(json.dumps({'result': result['result'], 'candidate': result['candidate'],
                      'platform_control': result['platform_control'], 'final_merge': result['final_merge']}))
