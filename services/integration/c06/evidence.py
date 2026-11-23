"""Exact C06 evidence checks and a narrow successor for historical C08/C09 bytes.

This validates recorded material; it never authenticates a reviewer or issues a
platform permit. The human owner's authorization is recorded in review.md.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[3]
HISTORICAL_SOURCE = 'a3c55c20e196ba74d506e753ba0e21d91c9190ba'
PREDECESSOR = '3e7de510d84d1b8cbb03be3653045ad9293b05d8'
REVIEW_BASE = 'aaa99622d97f1ca233e2ec068f9939653983cc32'
BASELINE_DELTA = {'infra/platform/test_b08_receive.py', 'infra/platform/verify_b08_receive.py'}
RUNTIME_DELTA = {
    'services/integration/c04/c04/ledger.py',
    'services/integration/c04/c04/app.py',
    'services/integration/c09/c09/app.py',
    'services/integration/luojia_gitea/client.py',
    'services/integration/luojia_gitea/verify_real.py',
}
NEW_ABUSE_CASES = {
    'c06-real-nul-text-400', 'c06-real-nul-text-safe-error',
    'c06-real-form-nul-400', 'c06-real-form-huge-number-400',
    'c06-real-form-bigint-overflow-400', 'c06-real-valid-form-303',
    'c06-real-valid-form-status-200', 'c06-real-valid-form-persisted',
}


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tracked(root, commit, legacy=False):
    names = subprocess.check_output(['git', 'ls-tree', '-rz', '--name-only', commit,
        '--', 'services/integration', 'infra/platform'], cwd=root, text=True).split('\0')[:-1]
    if legacy:
        return {p for p in names if not p.endswith('README.md') and not p.endswith('check_delivery.py')}
    return {p for p in names if not p.endswith('.md')}


def verify_source(report, root=ROOT, *, legacy=False, current=False):
    commit = report['source_commit']
    assert re.fullmatch('[0-9a-f]{40}', commit), 'invalid source commit'
    manifest = report['source_sha256']
    assert set(manifest) == tracked(root, commit, legacy), 'missing or extra source binding'
    for name, expected in manifest.items():
        data = subprocess.check_output(['git', 'show', commit + ':' + name], cwd=root)
        assert hashlib.sha256(data).hexdigest() == expected, name
        if current:
            assert sha(root / name) == expected, 'current source drift: ' + name


def cases(rows, required):
    assert rows and required, 'missing required cases'
    names = [row['case'] for row in rows]
    assert len(set(names)) == len(names), 'duplicate cases'
    assert set(names) == set(required), 'missing or unexpected cases'
    assert all(row['result'] == 'PASS' for row in rows), 'failed case'


def verify_native(report, mode, historical, *, current=False):
    assert report['result'] == 'PASS' and report['mode'] == mode
    native = report['native']
    assert native['result'] == 'PASS' and native['source_commit'] == report['source_commit']
    if current:
        assert report['original_containers_preserved'] is True
    if mode == 'api':
        assert native['cleanup']['result'] == 'PASS'
        assert native['revocation']['same_original_token_used'] is True
        cases(native['checks'], {row['case'] for row in historical['native']['checks']})
        for key in ('baseline', 'revoked', 'faults'):
            assert native[key]['result'] == 'PASS'
            required = {row['case'] for row in historical['native'][key]['cases']}
            cases(native[key]['cases'], required)
            if key != 'faults':
                assert native[key]['source_commit'] == report['source_commit']
    else:
        assert native['cleanup'] == 'PASS' and native['original_containers_preserved'] is True
        required = {row['case'] for row in historical['native']['cases']}
        if current and mode == 'abuse':
            required |= NEW_ABUSE_CASES
        cases(native['cases'], required)


def verify_review(root=ROOT):
    evidence = root / 'docs/acceptance/evidence/T-C06'
    folder = evidence / 'review'
    closeout = read(folder / 'closeout.json')
    assert closeout['result'] == 'PASS'
    assert closeout['scope'] == 'fixed-reviewed-single-server-demo'
    assert closeout['production_deployed'] is False
    assert closeout['review_mode'] == 'AI-technical-review-owner-authorized'
    assert closeout['review_record'] == 'review.md'
    handoff=read(root/'docs/planning/ai-handoffs/T-C06/handoff.json')
    assert handoff['task_id']=='T-C06' and handoff['status']=='done' and handoff['blockers']==[]
    assert handoff['source_commit']==closeout['source_commit']
    assert set(handoff['readiness'])=={'implementation_ready','integration_ready','acceptance_ready'} and all(v is True for v in handoff['readiness'].values())
    assert any(row['decision']=='approved' and row['source_commit']==closeout['source_commit'] and
               row['record']=='docs/acceptance/evidence/T-C06/review/review.md' for row in handoff['reviews'])
    assert closeout['predecessor_source'] == PREDECESSOR
    assert set(closeout['runtime_delta']) == RUNTIME_DELTA
    assert closeout['integration_base'] == REVIEW_BASE
    assert set(closeout['inherited_runtime_delta']) == BASELINE_DELTA
    subprocess.run(['git','merge-base','--is-ancestor',REVIEW_BASE,closeout['source_commit']],cwd=root,check=True)
    for name, expected in closeout['raw_sha256'].items():
        assert Path(name).name == name and sha(folder / name) == expected, name
    required = {'api-native.json', 'auth-native.json', 'abuse-native.json',
                'unit.txt', 'client.txt', 'c03.txt', 'c04.txt', 'c08.txt', 'c09.txt',
                'review.md', 'postflight.json'}
    assert required <= set(closeout['raw_sha256']), 'missing review material'
    verify_source(closeout, root, current=True)
    for mode in ('api', 'auth', 'abuse'):
        report = read(folder / (mode + '-native.json'))
        assert report['source_commit'] == closeout['source_commit']
        assert report['source_sha256'] == closeout['source_sha256']
        verify_native(report, mode, read(evidence / (mode + '-native.json')), current=True)
    for name, count in closeout['test_counts'].items():
        assert name in closeout['raw_sha256'] and count > 0
        log = (folder / name).read_text()
        assert f'Ran {count} tests in ' in log and log.rstrip().endswith('OK'), name
    assert set(closeout['test_counts']) == {'unit.txt', 'client.txt', 'c03.txt', 'c04.txt', 'c08.txt', 'c09.txt'}
    post = read(folder / 'postflight.json')
    assert post['result'] == 'PASS' and post['original_containers_preserved'] is True
    assert post['own_fixture_containers'] == [] and post['dedicated_job_containers'] == []
    for name, delta in closeout['runtime_delta'].items():
        before = subprocess.check_output(['git', 'show', PREDECESSOR + ':' + name], cwd=root)
        assert hashlib.sha256(before).hexdigest() == delta['before_sha256'], name
        assert sha(root / name) == delta['after_sha256'], name
    # A07 already reviewed these two B08 fixture changes in the integration
    # baseline. Bind both old/new bytes to their actual commits; C06 does not
    # claim to have rerun or delivered that earlier work.
    for name, delta in closeout['inherited_runtime_delta'].items():
        before=subprocess.check_output(['git','show',PREDECESSOR+':'+name],cwd=root)
        after=subprocess.check_output(['git','show',REVIEW_BASE+':'+name],cwd=root)
        assert delta=={'before_sha256':hashlib.sha256(before).hexdigest(),'after_sha256':hashlib.sha256(after).hexdigest()},name
        assert sha(root/name)==delta['after_sha256'],name
    return closeout


def verify_successor(root, historical_source, runtime_manifest):
    """Accept only this reviewed parsing delta, preserving all old source hashes."""
    assert historical_source == PREDECESSOR, 'unsupported predecessor'
    closeout = verify_review(root)
    for name, expected in runtime_manifest.items():
        actual = sha(root / name)
        if actual == expected:
            continue
        assert name in RUNTIME_DELTA|BASELINE_DELTA, 'unreviewed runtime drift: ' + name
        delta = {**closeout['runtime_delta'],**closeout['inherited_runtime_delta']}[name]
        assert delta == {'before_sha256': expected, 'after_sha256': actual}, name
    return closeout
