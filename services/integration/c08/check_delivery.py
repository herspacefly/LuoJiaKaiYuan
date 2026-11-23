"""Verify retained bytes/source and honest readiness; not an acceptance oracle."""
import hashlib,json,subprocess
from pathlib import Path
import jsonschema
ROOT=Path(__file__).resolve().parents[3]
EVIDENCE=ROOT/'docs/acceptance/evidence/T-C08'

def read(path):return json.loads(path.read_text())
def verify_source(report):
    commit=report['source_commit']
    subprocess.run(['git','cat-file','-e',commit+'^{commit}'],cwd=ROOT,check=True)
    for path,expected in report['source_sha256'].items():
        assert not Path(path).is_absolute() and '..' not in Path(path).parts
        data=subprocess.check_output(['git','show',commit+':'+path],cwd=ROOT)
        assert hashlib.sha256(data).hexdigest()==expected,(commit,path)

def verify_closeout(handoff):
    folder = EVIDENCE / 'final'
    result = read(folder / 'closeout.json')
    assert result['result'] == 'PASS' and result['scope'] == 'fixed-reviewed-single-server-demo'
    assert result['source_commit'] == handoff['source_commit']
    assert result['production_deployed'] is False
    assert result['review_mode'] == 'AI-agent-technical-review'
    assert set(result['security_cases']) == {f'SC-{n}' for n in range(18, 28)}
    for name, expected in result['raw_sha256'].items():
        assert Path(name).name == name
        assert hashlib.sha256((folder / name).read_bytes()).hexdigest() == expected, name
    if any(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=expected for name,expected in result['runtime_sha256'].items()):
        import importlib.util
        spec=importlib.util.spec_from_file_location('c06_evidence',ROOT/'services/integration/c06/evidence.py')
        successor=importlib.util.module_from_spec(spec);spec.loader.exec_module(successor)
        successor.verify_successor(ROOT,result['source_commit'],result['runtime_sha256'])
    for name, expected in result['runtime_sha256'].items():
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        recorded = subprocess.check_output(['git', 'show', result['source_commit'] + ':' + name], cwd=ROOT)
        assert hashlib.sha256(recorded).hexdigest() == expected, name
    for name in ('confirmed.json', 'unknown.json', 'oauth.json', 'c09.json'):
        report = read(folder / name)
        assert report['result'] == 'PASS' and report['source_commit'] == result['source_commit']
        if name in ('oauth.json', 'c09.json'):
            assert report['cleanup'] == 'PASS' and report['original_containers_preserved'] is True
            assert report['cases'] and all(row['result'] == 'PASS' for row in report['cases'])
        else:
            assert report['fixture_cleanup'] == {'container_removed': True, 'network_removed': True, 'residue': False}
            assert report['staging_cleanup'] == {'gateway_removed': True, 'client_network_removed': True}
            assert set(report['admitted_reports']) == {'ci', 'secret', 'sast', 'sca'}
            assert all(row['verdict'] == 'pass' and row['cleanup'] == 'confirmed'
                       for row in report['admitted_reports'].values())
            assert all(row['result'] == 'PASS' for row in report['platform_checks'])
    oauth = read(folder / 'oauth.json')
    required = {'c08-native-oauth-review-accepted', 'c08-native-oauth-acl-revokes-approval',
                'c08-oauth-ui-render-and-escape', 'c08-no-scans-no-permit',
                'c08-additive-migration-0', 'c08-additive-migration-1'}
    assert required <= {row['case'] for row in oauth['cases']}
    success = read(folder / 'confirmed.json')['final_merge']
    assert success['merged'] and success['permit_replay_refused']
    assert success['target_sha'] == success['merge_commit_sha']
    assert read(folder / 'unknown.json')['final_merge'] == {
        'request_state': 'unknown', 'error': 'EXECUTION_UNKNOWN',
        'permit_state': 'burned', 'permit_replay_refused': True}
    assert handoff['status'] == 'done' and all(handoff['readiness'].values())
    assert handoff['blockers'] == []
    assert handoff['reviews'] and all(review['decision'] == 'approved' and review['record']
                                     and review['source_commit'] == result['source_commit'] for review in handoff['reviews'])
    assert result['postflight']['result'] == 'PASS'
    return result


def main():
    handoff=read(ROOT/'docs/planning/ai-handoffs/T-C08/handoff.json')
    jsonschema.validate(handoff,read(ROOT/'docs/planning/ai-prompts/handoff.schema.json'))
    index=read(EVIDENCE/'index.json')
    for path,expected in index['sha256'].items():
        assert Path(path).name==path
        assert hashlib.sha256((EVIDENCE/path).read_bytes()).hexdigest()==expected,path
    for artifact in handoff['artifacts']:assert (ROOT/artifact['path']).is_file()
    for check in handoff['checks']:
        if check['evidence_path']:assert (ROOT/check['evidence_path']).is_file()
    for name in ['git-component.json','d05-native.json','b05-d08-native.json']:
        report=read(EVIDENCE/name);assert report['result']=='PASS';verify_source(report)
        assert report['platform_atomic_control_verified'] is False
    component=read(EVIDENCE/'git-component.json');assert component['tests_run']==10 and component['failures']==component['errors']==0
    for name,count in [('d05-native.json',1),('b05-d08-native.json',7)]:
        report=read(EVIDENCE/name);assert len(report['records'])==count
        assert report['full_candidate_pipeline']=='NOT_RUN' and report['merge_permits_issued']==0
        assert all(r['result']=='PASS' and r['gate_eligible'] is False for r in report['records'])
        assert report['upstream']['original_containers_preserved'] is True
    native=read(EVIDENCE/'b05-d08-native.json');assert native['upstream']['native_webhook_autodelivery']=='PASS'
    assert native['upstream']['fixture_cleanup']=={'container_removed':True,'network_removed':True,'residue':False}
    assert any(r['cleanup']=='failed' and r['collection']=='REJECTED' for r in native['records'])
    assert read(EVIDENCE/'b05-old-deployment-failure.json')['result']=='FAIL'
    cleanup=read(EVIDENCE/'cleanup.json');assert cleanup['result']=='PASS' and cleanup['long_term_deployments_modified'] is False
    for server,local in [('luojia-c08-b05-d08-r2.json','b05-d08-native.json'),('luojia-c08-d05-r1.json','d05-native.json')]:
        assert cleanup['retained_report_sha256'][server]==hashlib.sha256((EVIDENCE/local).read_bytes()).hexdigest()
    postflight=read(EVIDENCE/'postflight.json');assert not postflight['dedicated_job_containers'] and not postflight['own_fixture_containers']
    assert len(postflight['platform_containers'])==3 and all('(healthy)' in row['status'] for row in postflight['platform_containers'])
    for name,count in [('unit.txt',44),('c04-composition.txt',75),('c03-regression.txt',44)]:
        text=(EVIDENCE/name).read_text();assert f'Ran {count} tests in ' in text and text.rstrip().endswith('OK')
    followup = read(EVIDENCE/'git-component-followup.json')
    verify_source(followup)
    assert followup['result'] == 'PASS' and followup['tests_run'] == 12
    assert followup['failures'] == followup['errors'] == 0
    assert followup['platform_atomic_control_verified'] is False
    metadata = read(EVIDENCE/'gitea-metadata.json')
    assert metadata['source_commit'] == followup['source_commit'] and metadata['result'] == 'PASS'
    assert metadata['gitea_image'] == read(ROOT/'infra/platform/images.lock.json')['images']['gitea']['ref']
    assert metadata['container_removed'] and metadata['platform_atomic_control_verified'] is False
    assert metadata['real_scans_and_ci'] == 'NOT_RUN'
    for name, count in [('c08-followup.txt', 57), ('c04-followup.txt', 75), ('c03-followup.txt', 44)]:
        text = (EVIDENCE/name).read_text()
        assert f'Ran {count} tests in ' in text and text.rstrip().endswith('OK')
    dispatch = read(EVIDENCE/'dispatch-gitea.json')
    subprocess.run(['git', 'cat-file', '-e', handoff['source_commit'] + '^{commit}'], cwd=ROOT, check=True)
    assert dispatch['result'] == 'PASS'
    subprocess.run(['git', 'merge-base', '--is-ancestor', dispatch['source_commit'],
                    handoff['source_commit']], cwd=ROOT, check=True)
    assert dispatch['gitea_image'] == metadata['gitea_image']
    assert dispatch['c04_dispatch_with_live_pr_and_fixed_reports'] == 'PASS'
    assert dispatch['container_removed'] and dispatch['platform_atomic_control_verified'] is False
    assert dispatch['real_scans_and_ci'] == 'NOT_RUN'
    for name, count in [('dispatch-c08.txt', 62), ('dispatch-c04.txt', 75)]:
        text = (EVIDENCE/name).read_text()
        assert f'Ran {count} tests in ' in text and text.rstrip().endswith('OK')
    writer = read(EVIDENCE/'writer-gitea.json')
    assert writer['result'] == 'PASS'
    subprocess.run(['git', 'merge-base', '--is-ancestor', writer['source_commit'],
                    handoff['source_commit']], cwd=ROOT, check=True)
    assert writer['gitea_image'] == metadata['gitea_image']
    assert writer['readonly_repository_mount'] and writer['c08_permit_wrote_gitea_repository']
    assert writer['permit_replay_refused'] and writer['container_removed']
    assert writer['platform_atomic_control_verified'] is False and writer['real_scans_and_ci'] == 'NOT_RUN'
    for name, count in [('writer-c08.txt', 64), ('writer-c04.txt', 75)]:
        text = (EVIDENCE/name).read_text()
        assert f'Ran {count} tests in ' in text and text.rstrip().endswith('OK')
    native_pr = read(EVIDENCE/'native-protected-pr.json')
    subprocess.run(['git', 'cat-file', '-e', native_pr['source_commit'] + '^{commit}'], cwd=ROOT, check=True)
    subject = native_pr['candidate']
    assert subject['head_sha'] == subject['candidate_oid'] == native_pr['ci']['head_sha']
    assert native_pr['d08']['roots'] == sorted({subject['base_sha'], subject['head_sha']})
    assert native_pr['target_protection']['target_sha'] == subject['base_sha']
    assert native_pr['target_protection']['require_signed_commits'] is True
    assert native_pr['target_protection']['enable_push'] is False
    assert native_pr['approval']['status'] == 'PASS' and native_pr['approval']['issue_result'] == 'GATE_CLOSED'
    assert native_pr['approval']['permits_issued'] == 0 and native_pr['approval']['independent_human_review'] == 'NOT_RUN'
    assert native_pr['ci']['policy_status'] == native_pr['d08']['policy_status'] == 'pass'
    assert native_pr['d05']['policy_status'] == 'unknown' and native_pr['final_merge'] == 'NOT_RUN'
    assert native_pr['fixture_cleanup'] == {'container_removed': True, 'network_removed': True, 'residue': False}
    assigned = read(EVIDENCE/'native-assigned-reports.json')
    subprocess.run(['git', 'cat-file', '-e', assigned['source_commit'] + '^{commit}'], cwd=ROOT, check=True)
    accepted, observed = assigned['admitted_reports'], assigned['non_gating_reports']
    assert set(accepted) == {'ci', 'secret'} and set(observed) == {'sast', 'sca'}
    receipts = [*accepted.values(), *observed.values()]
    assert len({item['container_id'] for item in receipts}) == 4
    assert all(item['candidate_digest'] == assigned['approval']['candidate_digest']
               and item['cleanup'] == 'confirmed' for item in receipts)
    assert all(item['verdict'] == 'pass' and item['evidence_digest'] for item in accepted.values())
    assert all(item['verdict'] == 'unknown' and item['gate_rejection'] == 'CHECK_INCOMPLETE'
               and item['observation_id'] for item in observed.values())
    assert assigned['approval']['issue_result'] == 'GATE_CLOSED' and assigned['approval']['permits_issued'] == 0
    assert assigned['final_merge'] == 'NOT_RUN' and assigned['fixture_cleanup'] == native_pr['fixture_cleanup']
    readback = read(EVIDENCE/'permit-gitea-readback.json')
    assert set(readback) == {'confirmed', 'unconfirmed'}
    assert readback['confirmed']['source_commit'] == readback['unconfirmed']['source_commit']
    subprocess.run(['git', 'cat-file', '-e', readback['confirmed']['source_commit'] + '^{commit}'], cwd=ROOT, check=True)
    for case in readback.values():
        assert case['result'] == 'PASS' and case['protected_target'] and case['readonly_repository_mount']
        assert case['c08_permit_wrote_gitea_repository'] and case['container_removed']
        assert case['transaction']['permit_replay_refused'] and case['real_scans_and_ci'] == 'NOT_RUN'
    confirmed = readback['confirmed']['transaction']
    assert confirmed['merged'] and confirmed['state'] == 'closed' and confirmed['permit_state'] == 'consumed'
    assert confirmed['target_sha'] == confirmed['merge_commit_sha']
    assert readback['unconfirmed']['transaction']['request_state'] == 'unknown'
    assert readback['unconfirmed']['transaction']['permit_state'] == 'burned'
    sealed = read(EVIDENCE/'native-sealed-repository.json')
    subprocess.run(['git', 'cat-file', '-e', sealed['source_commit'] + '^{commit}'], cwd=ROOT, check=True)
    assert sealed['sealed_storage'] == {
        'repository_read_only': True, 'writable_instance_removed': True,
        'head_sha': sealed['candidate']['head_sha'], 'target_sha': sealed['candidate']['base_sha'],
    }
    assert set(sealed['report_digests']) == set(accepted) | set(observed)
    assert sealed['snapshot_pins'] == read(EVIDENCE/'d05-official-runtime-index.json')['snapshot_pins']
    assert sealed['approval']['issue_result'] == 'GATE_CLOSED' and sealed['approval']['permits_issued'] == 0
    assert sealed['final_merge'] == 'NOT_RUN' and sealed['fixture_cleanup'] == native_pr['fixture_cleanup']
    final_gate = read(EVIDENCE/'native-writer-and-review-revocation.json')
    subprocess.run(['git', 'cat-file', '-e', final_gate['source_commit'] + '^{commit}'], cwd=ROOT, check=True)
    approval = final_gate['approval']
    assert approval['sealed_writer_verified'] and approval['issue_result'] == 'GATE_CLOSED'
    assert approval['gate_reasons'] == ['sast:MISSING', 'sca:MISSING'] and approval['permits_issued'] == 0
    assert final_gate['approval_revocation'] == {
        'repository_read_denied': True, 'approval_invalidated': True,
        'gate_reasons': approval['gate_reasons'] + ['APPROVAL_REQUIRED'],
    }
    assert final_gate['final_merge'] == 'NOT_RUN' and final_gate['fixture_cleanup'] == native_pr['fixture_cleanup']
    marker = read(EVIDENCE/'native-marker-isolation.json')
    subprocess.run(['git', 'cat-file', '-e', marker['source_commit'] + '^{commit}'], cwd=ROOT, check=True)
    assert marker['sealed_storage']['contents_writes_refused'] == ['admin', 'write_collaborator']
    assert marker['sealed_storage']['head_sha'] == marker['candidate']['head_sha']
    assert marker['sealed_storage']['target_sha'] == marker['candidate']['base_sha']
    marker_confirmed = marker['metadata_permissions_fixture']['confirmed']
    assert marker_confirmed['source_commit'] == marker['source_commit']
    assert marker_confirmed['marker_role'] == marker['sealed_storage']['marker_role'] == 'repository_write_collaborator'
    assert marker_confirmed['transaction']['target_sha'] == marker_confirmed['transaction']['merge_commit_sha']
    assert marker['approval']['issue_result'] == 'GATE_CLOSED' and marker['final_merge'] == 'NOT_RUN'
    current = read(EVIDENCE/'profile-approved-index.json')
    verify_source(current)
    assert current['result'] == 'PASS' and current['verdicts'] == {'sast': 'pass', 'sca': 'pass'}
    for name, expected in current['raw_sha256'].items():
        assert Path(name).name == name
        assert hashlib.sha256((EVIDENCE/name).read_bytes()).hexdigest() == expected
    lock = json.loads(subprocess.check_output(['git', 'show', current['source_commit'] +
                      ':services/scanner/luojia_scanner/supply/profiles/profile.lock.json'], cwd=ROOT))
    canonical = lambda item, ascii=False: hashlib.sha256(json.dumps(item, sort_keys=True, separators=(',', ':'),
                                                                    ensure_ascii=ascii).encode()).hexdigest()
    assert lock['state'] == 'APPROVED' and lock['approval']['authority'] == 'project_owner'
    assert lock['approval']['rules_sha256'] == lock['rules_sha256'] == current['rules_sha256']
    assert canonical(lock, True) == current['profile_digest']
    before = read(EVIDENCE/'native-before-profile-approval.json')
    rescan = read(EVIDENCE/'profile-approved-exact-rescan.json')
    assert rescan['result'] == 'PASS' and rescan['candidate'] == before['candidate']
    assert rescan['previous_report_sha256'] == current['raw_sha256']['native-before-profile-approval.json']
    assert rescan['previous_verdicts'] == {'sast': 'unknown', 'sca': 'unknown'}
    assert rescan['profile_digest'] == current['profile_digest']
    assert set(rescan['runs']) == {'sast', 'sca'}
    assert rescan['snapshot_pins'] == read(EVIDENCE/'d05-official-runtime-index.json')['snapshot_pins']
    assert rescan['former_c04_c08_tasks_reused'] is False and rescan['final_merge'] == 'NOT_RUN'
    for kind, run in rescan['runs'].items():
        native = run['report']['report']
        old = before['d05_jobs'][kind]['report']['report']
        assert native['input_digest'] == old['input_digest'] == rescan['input_digest']
        assert native['binding_digest'] == old['binding_digest'] == rescan['binding_digest']
        assert native['profile_approved'] and native['d05_verdict'] == 'pass'
        assert all(native['checks'][key]['verdict'] == 'pass' for key in ('sast', 'sca', 'malicious_package'))
        assert run['execution']['status'] == 'succeeded' and run['cleanup']['status'] == 'clean'
    pipeline = read(EVIDENCE/'native-approved-profile.json')
    assert pipeline['source_commit'] == rescan['source_commit'] == current['source_commit']
    subprocess.run(['git', 'merge-base', '--is-ancestor', current['source_commit'], handoff['source_commit']],
                   cwd=ROOT, check=True)
    assert pipeline['result'] == 'PASS' and pipeline['non_gating_reports'] == {}
    reports = pipeline['admitted_reports']
    assert set(reports) == {'ci', 'secret', 'sast', 'sca'}
    assert len({item['container_id'] for item in reports.values()}) == 4
    for item in reports.values():
        body = item['report']
        assert canonical(body) == item['report_digest']
        assert item['candidate_digest'] == pipeline['approval']['candidate_digest']
        assert body['verdict'] == item['verdict'] == 'pass' and body['coverage'] == 'complete'
        assert body['cleanup'] == item['cleanup'] == 'confirmed' and item['evidence_digest']
        assert all(body['binding'][key] == pipeline['candidate'][key] for key in
                   ('instance_id', 'repository_id', 'pr_number', 'head_sha', 'base_sha', 'candidate_tree_oid'))
    assert pipeline['worker_channel'] == {'transport': 'mTLS', 'uncertified_connection_refused': True,
        'unregistered_certificate_refused': True, 'stale_fence_refused_for_reports': 4}
    assert pipeline['database']['engine'] == 'postgresql' and pipeline['database']['container_removed']
    assert pipeline['database']['migration_verified'] and pipeline['database']['migration_idempotent']
    assert pipeline['database']['integration_role_elevated'] is False
    assert pipeline['approval']['gate_reasons'] == [] and pipeline['approval']['permits_issued'] == 1
    assert pipeline['approval']['independent_human_review'] == 'NOT_RUN'
    merged = pipeline['final_merge']
    assert merged['merged'] and merged['state'] == 'closed' and merged['permit_replay_refused']
    assert merged['target_sha'] == merged['merge_commit_sha'] == pipeline['candidate']['candidate_oid']
    assert pipeline['candidate']['candidate_oid'] == pipeline['candidate']['head_sha']
    assert pipeline['fixture_cleanup'] == native_pr['fixture_cleanup']
    c04 = read(ROOT/'docs/acceptance/evidence/T-C04/c08-approved-profile.json')
    assert c04['source_commit'] == current['source_commit'] and c04['candidate'] == pipeline['candidate']
    assert c04['profile_digest'] == current['profile_digest']
    receipts = {kind: {key: value for key, value in item.items() if key != 'report'}
                for kind, item in reports.items()}
    assert c04['verdicts'] == current['verdicts'] and c04['reports'] == receipts
    assert current['c04_c08_reports'] == receipts
    assert c04['raw_report_sha256'] == current['raw_sha256']['native-approved-profile.json']
    for name, count in [('profile-approved-c08.txt', 67), ('profile-approved-c04.txt', 75),
                        ('profile-approved-scanner.txt', 124)]:
        text = (EVIDENCE/name).read_text()
        assert f'Ran {count} tests in ' in text and text.rstrip().endswith('OK')
    platform = read(EVIDENCE/'platform-control-index.json')
    verify_source(platform)
    assert platform['result'] == 'PASS' and platform['platform_atomic_control_verified'] is True
    subprocess.run(['git', 'merge-base', '--is-ancestor', platform['source_commit'], handoff['source_commit']], cwd=ROOT, check=True)
    assert platform['scope'] == 'fixed-candidate-staging-only'
    assert platform['production_platform_modified'] is False and platform['production_atomic_control_verified'] is False
    assert platform['checks_run'] == 305 and len(platform['required_families']) == 22
    assert platform['required_families'] == platform['verified_families']
    for name, expected in platform['raw_sha256'].items():
        assert Path(name).name == name
        assert hashlib.sha256((EVIDENCE/name).read_bytes()).hexdigest() == expected
    seen = set()
    for label in ('confirmed', 'unknown'):
        case = read(EVIDENCE/f'platform-control-{label}.json')
        assert case['result'] == 'PASS' and case['source_commit'] == platform['source_commit']
        assert case['candidate'] == platform['candidates'][label]
        assert case['fixture_cleanup'] == {'container_removed': True, 'network_removed': True, 'residue': False}
        assert case['staging_cleanup'] == {'gateway_removed': True, 'client_network_removed': True}
        assert set(case['admitted_reports']) == {'ci', 'secret', 'sast', 'sca'}
        assert all(row['verdict'] == 'pass' and row['cleanup'] == 'confirmed' for row in case['admitted_reports'].values())
        assert len(case['platform_checks']) == (152 if label == 'confirmed' else 153)
        for row in case['platform_checks']:
            assert row['result'] == 'PASS' and row['cleanup'] == 'confirmed' and row['candidate'] == case['candidate']
            assert row['gitea_version'] == '28.3.0' and row['refs_after'] and row['time'] and row['pr_after']
            seen.add(row['family'])
        assert case['final_merge'] == platform[label]
        assert any(row['family'] == 'F08' and row.get('no_old_authorization_revived') is True
                   for row in case['platform_checks'])
    assert seen == set(platform['required_families'])
    assert platform['confirmed']['merged'] and platform['confirmed']['permit_replay_refused']
    assert platform['unknown'] == {'request_state': 'unknown', 'error': 'EXECUTION_UNKNOWN',
                                   'permit_state': 'burned', 'permit_replay_refused': True}
    post = read(EVIDENCE/'platform-control-postflight.json')
    assert post['result'] == 'PASS' and post['dedicated_jobs'] == [] and post['staging_containers'] == []
    assert len(post['running_platform']) == 3 and all('(healthy)' in row for row in post['running_platform'])
    assert read(EVIDENCE/'platform-control-initial-failure.json')['result'] == 'FAIL'
    for name, count in [('platform-control-c08.txt', 71), ('platform-control-c04.txt', 75), ('platform-control-b08.txt', 21)]:
        text = (EVIDENCE/name).read_text()
        assert f'Ran {count} tests in ' in text and text.rstrip().endswith('OK')
    assert index['platform_atomic_control_verified'] is True
    assert index['platform_atomic_control_scope'] == platform['scope']
    # The technical prerequisites are delivered; that does not prove this gate.
    assert len(handoff['dependencies'])==9 and all(d['satisfied'] for d in handoff['dependencies'])
    final = verify_closeout(handoff)
    print(json.dumps({'result':'PASS','kind':'retained evidence and current runtime source consistency',
                      'acceptance_scope':final['scope'],'review_mode':final['review_mode']}))

if __name__=='__main__':main()
