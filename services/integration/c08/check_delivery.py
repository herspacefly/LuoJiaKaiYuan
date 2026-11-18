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
    assert writer['source_commit'] == handoff['source_commit'] and writer['result'] == 'PASS'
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
    # The technical prerequisites are delivered; that does not prove this gate.
    assert len(handoff['dependencies'])==9 and all(d['satisfied'] for d in handoff['dependencies'])
    assert handoff['readiness']=={'implementation_ready':True,'integration_ready':False,'acceptance_ready':False}
    assert handoff['status'] == 'blocked' and handoff['reviews'][0]['decision']=='pending'
    print(json.dumps({'result':'PASS','kind':'artifact/source consistency only','platform_acceptance':'NOT_RUN','independent_review':'pending'}))

if __name__=='__main__':main()
