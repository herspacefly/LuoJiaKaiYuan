"""Offline verification of original reports; starts no job and grants no approval."""
from datetime import datetime, timezone
import copy
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
SOURCE = '24e95c40d953e7b233df902696e4ed74a2eb7cab'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return sha(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode())


def read(name):
    return json.loads((HERE / name).read_bytes())


def gate(value, *, unknown):
    assert value['result'] == 'PASS' and value['source_commit'] == SOURCE
    assert value['fixture_cleanup'] == {'container_removed': True, 'network_removed': True, 'residue': False}
    assert value['staging_cleanup'] == {'gateway_removed': True, 'client_network_removed': True}
    assert value['platform_control']['result'] == 'PASS'
    assert value['database']['engine'] == 'postgresql' and value['database']['integration_role_elevated'] is False
    reports = value['admitted_reports']
    assert set(reports) == {'ci', 'secret', 'sast', 'sca'} and value['non_gating_reports'] == {}
    assert len({r['container_id'] for r in reports.values()}) == 4
    assert len({r['candidate_digest'] for r in reports.values()}) == 1
    for row in reports.values():
        body = row['report']
        assert row['report_digest'] == digest(body) and row['evidence_digest']
        assert row['verdict'] == body['verdict'] == 'pass' and body['coverage'] == 'complete'
        assert body['execution'] == 'succeeded' and body['cleanup'] == row['cleanup'] == 'confirmed'
        assert all(body['binding'][k] == value['candidate'][k] for k in
                   ('instance_id', 'repository_id', 'pr_number', 'head_sha', 'base_sha', 'candidate_tree_oid'))
    rows = value['platform_checks']
    assert len(rows) == (156 if unknown else 158)
    for row in rows:
        assert row['result'] == 'PASS' and row['cleanup'] == 'confirmed' and row['candidate'] == value['candidate']
    operations = {r['operation'] for r in rows}
    assert {'delete-workflow', 'weaken-rules', 'same-name-luojia/security', 'same-name-luojia/ci',
            'stale-main', 'stale-pr-success', 'expired', 'worker-revoked', 'policy-profile-changed',
            'required-evidence-removed', 'reviewer-live-acl-revoked'} <= operations
    for row in rows:
        if row['family'] == 'D09' and row.get('http_status') is not None:
            assert row['http_status'] == 403 and row['refs_before'] == row['refs_after'] and row['pr_after']['merged'] is False
        if row['operation'] in ('stale-main', 'stale-pr-success'):
            assert row['error'] == 'REF_TRANSACTION_REJECTED'
            assert row['refs_before'] == row['refs_after'] != row['refs_during_rejection']
    result = value['final_merge']
    if unknown:
        assert value['platform_control']['prewrite_refusal_verified'] is True
        assert result['request_state'] == 'rejected' and result['permit_state'] == 'burned'
        assert result['permit_replay_refused'] and result['target_unchanged']
        assert result['refs_before'] == result['refs_after'] and result['pull_before'] == result['pull_after']
        assert {r['operation'] for r in result['negative_checks']} == {'d09-unknown-before-write', 'd09-incomplete-before-write'}
        for row in result['negative_checks']:
            assert row['request_state'] == 'rejected' and row['permit_state'] == 'burned' and row['replay_refused']
            assert row['refs_before'] == row['refs_after'] == result['refs_before']
    else:
        assert result['merged'] is True and result['state'] == 'closed' and result['permit_replay_refused']
        assert result['target_sha'] == result['merge_commit_sha'] == value['candidate']['candidate_oid']
        before, after = rows[0]['refs_before'], rows[-1]['refs_after']
        assert {k for k in set(before) | set(after) if before.get(k) != after.get(k)} == {'refs/heads/main'}
        assert before['refs/heads/main'] == value['candidate']['base_sha'] and after['refs/heads/main'] == result['target_sha']
        assert rows[-1]['permit_state'] == 'consumed' and rows[-1]['request_state'] == 'merged'


def main():
    execution = read('current/execution.json')
    assert execution['source_commit'] == SOURCE and execution['result'] == 'PASS'
    steps = execution['steps']
    assert [s['suite'] for s in steps] == ['gate-confirmed', 'gate-unknown', 'postgres', 'moderation']
    for i, row in enumerate(steps):
        assert row['result'] == 'PASS' and row['exit_code'] == 0
        assert row['source_commit'] == SOURCE and row['source_clean'] and row['source_private_mode'] == '0o700'
        name = row['suite']
        assert row['report_sha256'] == sha((HERE / 'current' / (name + '.json')).read_bytes())
        if i:
            assert steps[i - 1]['finished_at'] <= row['started_at']
        if name.startswith('gate-'):
            assert row['preflight']['execution_free_bytes'] >= 268435456
            invocation = read('current/' + name + '.invocation.json')
            assert invocation['source_commit'] == SOURCE and invocation['result'] == 'PASS'
            assert invocation['report_sha256'] == row['report_sha256']
            for kind in ('image', 'build'):
                cleanup = read('current/' + name + '-' + kind + '-cleanup.json')
                assert cleanup['result'] == 'PASS' and cleanup['all_other_image_ids_preserved'] and not cleanup['shared_images_deleted']
    confirmed, unknown = read('current/gate-confirmed.json'), read('current/gate-unknown.json')
    gate(confirmed, unknown=False)
    gate(unknown, unknown=True)
    pins = read('current/snapshot-pins.json')
    assert pins['registered_at'] <= execution['started_at'] and execution['official_pins'] == pins
    provenance_path = HERE.parents[1] / 'ce8e483/official/provenance.json'
    provenance = json.loads(provenance_path.read_bytes())
    assert sha(provenance_path.read_bytes()) == pins['provenance_sha256']
    for kind, value in provenance['snapshots'].items():
        assert digest(value) == pins['snapshot_pins'][kind]
        assert value['source_checked_at'] <= execution['started_at'] < execution['finished_at'] < value['expires_at']
    pg, moderation = read('current/postgres.json'), read('current/moderation.json')
    assert pg['source_commit'] == moderation['source_commit'] == SOURCE
    assert pg['result'] == pg['cleanup'] == moderation['result'] == moderation['cleanup'] == 'PASS'
    assert len(pg['cases']) == 3 and all(c['result'] == 'PASS' for c in pg['cases']) and pg['query_executions'] == 48
    assert pg['database']['role'] == 'integration' and pg['database']['superuser'] is False
    assert len(moderation['cases']) == 136 and all(c['result'] == 'PASS' for c in moderation['cases'])
    current = read('current/postflight-20261124.json')
    before = read('current/preflight.json')
    assert not current['active_verifiers'] and not current['execution_containers']
    assert {x.split()[0] for x in before['platform_containers']} == {x.split()[0] for x in current['platform_containers']}
    assert all('(healthy)' in x for x in current['platform_containers'])
    capacity = json.loads((HERE.parents[1] / '20261123/capacity.json').read_bytes())
    assert current['runtime_configuration_sha256'] == capacity['runtime_configuration_sha256']
    local = json.loads((HERE.parent / 'checkpoint-check.json').read_bytes())
    for name, expected in local['source_sha256'].items():
        assert sha((ROOT / name).read_bytes()) == expected
        assert sha(subprocess.check_output(['git', 'show', SOURCE + ':' + name], cwd=ROOT)) == expected
    rejected = 0
    for mutate in (lambda v: v['admitted_reports'].pop('ci'),
                   lambda v: v['admitted_reports']['ci'].update(container_id=v['admitted_reports']['secret']['container_id']),
                   lambda v: v['final_merge']['refs_after'].update({'refs/heads/main': '0' * 40}),
                   lambda v: v['final_merge'].update(permit_state='issued')):
        value = copy.deepcopy(unknown)
        mutate(value)
        try:
            gate(value, unknown=True)
        except AssertionError:
            rejected += 1
    assert rejected == 4
    result = {'task_id': 'T-D09', 'kind': 'offline_original_evidence_verification', 'source_commit': SOURCE,
              'checked_at': datetime.now(timezone.utc).isoformat(), 'result': 'PASS', 'local_tests': 239,
              'confirmed_checks': 158, 'unknown_checks': 156, 'postgres_cases': 3, 'identity_queries': 48,
              'moderation_cases': 136, 'corrupted_evidence_rejected': rejected, 'new_jobs_started': False,
              'integration_ready': True, 'acceptance_ready': False, 'independent_review': 'PENDING',
              'artifacts': {str(p.relative_to(HERE)): sha(p.read_bytes()) for p in (HERE / 'current').glob('*.json')}}
    with (HERE / 'verification.json').open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'artifacts'}, indent=2))


if __name__ == '__main__':
    main()
