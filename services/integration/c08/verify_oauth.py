"""Real C08 app startup/migration and browser OAuth on a disposable B02 stack.

Reuses the C04 fixture's real HTTPS, native OAuth code exchange and mTLS checks.
Candidate/review UI operations use a real temporary PR; this suite does not
claim successful CI/scanner execution or a production merge adapter.
"""
import argparse
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / p) for p in (
    'services/integration/c08', 'services/integration/c04',
    'services/integration/c03', 'services/integration')]
from c03.app import PREFIX, db
from c04.ledger import sha
from c08.app import create_app


def verify():
    spec = importlib.util.spec_from_file_location('c08_oauth_fixture', ROOT / 'services/integration/c04/verify_real.py')
    fixture = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture)
    original_exercise = fixture.exercise

    def factory(config):
        policy = json.loads((ROOT / 'services/integration/c08/policy.example.json').read_text())
        policy['instance_id'] = config['C04_REGISTRY']['instance_id']
        repo_id = next(iter(config['C04_REGISTRY']['repositories']))
        policy['repositories'] = {repo_id: {'owner': 'c03-owner', 'name': 'c03-private',
            'target_ref': 'refs/heads/main', 'reviewers': {}}}
        return create_app({**config, 'C08_POLICY': policy})

    def exercise(app, reader, outsider, api, tokens, repo, head, folder, certs, hook_key, check):
        result = original_exercise(app, reader, outsider, api, tokens, repo, head, folder, certs, hook_key, check)
        public = app.config['C03_PUBLIC_ORIGIN']
        def get(client, path):
            return client.get(public + PREFIX + path, timeout=10, allow_redirects=False)
        reader_id = api.call('GET', '/user', token=tokens['c03-reader'])['id']
        author_id = api.call('GET', '/user', token=tokens['c03-owner'])['id']
        repository = app.config['C08_POLICY']['repositories'][str(repo['id'])]
        repository['reviewers'] = {str(reader_id): {'person': 'independent-agent-reviewer', 'roles': ['code']}}
        api.call('POST', '/repos/c03-owner/c03-private/branches',
                 {'new_branch_name': 'c08-review', 'old_branch_name': 'main'}, token=tokens['c03-owner'])
        created = api.call('POST', '/repos/c03-owner/c03-private/contents/c08-review.txt',
                 {'branch': 'c08-review', 'message': 'C08 fixed harmless OAuth review',
                  'content': base64.b64encode(b'C08 harmless review\n').decode()}, token=tokens['c03-owner'])
        feature = created['commit']['sha']
        pull = api.call('POST', '/repos/c03-owner/c03-private/pulls',
                        {'base': 'main', 'head': 'c08-review', 'title': 'C08 OAuth review fixture'}, token=tokens['c03-owner'])
        with app.app_context():
            check('c08-composed-app-not-testing', app.testing is False)
            for index in range(2):
                migrated = app.test_cli_runner().invoke(args=['init-c08-db'])
                check('c08-additive-migration-' + str(index), migrated.exit_code == 0)
            svc = app.extensions['c08']
            binding = dict(instance_id=app.config['C08_POLICY']['instance_id'], repository_id=repo['id'],
                pr_number=pull['number'], head_sha=feature, base_sha=head, candidate_oid=feature,
                candidate_tree_oid=pull['head']['sha'], head_ref='refs/heads/c08-review', target_ref='refs/heads/main',
                parents=[head], policy_digest=sha(app.config['C08_POLICY']), artifact_digest=sha(pull['number']),
                author_id=author_id, author_person='fixture-author', critical=False)
            # Get the actual native commit tree, not the head SHA or a fabricated OID.
            commit = api.call('GET', f'/repos/c03-owner/c03-private/git/commits/{feature}', token=tokens['c03-owner'])
            binding['candidate_tree_oid'] = commit['tree']['sha']
            row = svc.register(binding)
            cid = row.id
            svc.open_item(author_id, cid, row.version, '<script>fixture only</script>')
        path = f'/repositories/{repo["id"]}/pulls/{pull["number"]}/gate'
        response = get(reader, path)
        check('c08-oauth-session-can-read-candidate', response.status_code == 200 and response.json()['candidate'] == cid)
        check('c08-oauth-private-candidate-hidden', get(outsider, path).status_code == 404)
        ui = get(reader, f'/gate/ui/{repo["id"]}/{pull["number"]}')
        check('c08-oauth-ui-render-and-escape', ui.status_code == 200 and '&lt;script&gt;' in ui.text and '<script>fixture only' not in ui.text)
        csrf = get(reader, '/session').json()['csrf_token']
        data = dict(expected_candidate=cid, version=response.json()['version'], reason='Independent agent review fixture', expires=int(time.time()) + 300)
        def post(payload, headers):
            return reader.post(public + PREFIX + path + '/approvals', json=payload, headers=headers, timeout=10, allow_redirects=False)
        check('c08-oauth-approval-csrf-required', post(data, {'Origin': public}).status_code == 403)
        check('c08-oauth-approval-origin-required', post(data, {'Origin': 'https://invalid.example', 'X-CSRF-Token': csrf}).status_code == 403)
        headers = {'Origin': public, 'X-CSRF-Token': csrf}
        check('c08-oauth-stale-candidate-rejected', post({**data, 'expected_candidate': 'f' * 64}, headers).status_code == 409)
        approved = post(data, headers)
        check('c08-native-oauth-review-accepted', approved.status_code == 202)
        with app.app_context():
            state = app.extensions['c08'].evaluate(cid)
            check('c08-no-scans-no-permit', not state['merge_ready'] and all(k + ':MISSING' in state['reasons'] for k in ('ci', 'secret', 'sast', 'sca')))
            check('c08-approval-native-grant-valid', 'APPROVAL_REQUIRED' not in state['reasons'])
            db.session.rollback()
        api.call('DELETE', '/repos/c03-owner/c03-private/collaborators/c03-reader', token=tokens['c03-owner'], expected=(204,))
        check('c08-native-oauth-acl-revocation-hides-candidate', get(reader, path).status_code == 404)
        with app.app_context():
            state = app.extensions['c08'].evaluate(cid)
            check('c08-native-oauth-acl-revokes-approval', 'APPROVAL_REQUIRED' in state['reasons'])
            db.session.rollback()
        api.call('PUT', '/repos/c03-owner/c03-private/collaborators/c03-reader', {'permission': 'read'}, token=tokens['c03-owner'], expected=(204,))
        return result

    fixture.create_app = factory
    fixture.exercise = exercise
    report = fixture.verify()
    report.update(task_id='T-C08', suite='real-oauth-composed-startup', scope='Disposable actual OAuth/HTTPS/PG/mTLS and C08 review UI; no successful native merge claimed')
    tracked = subprocess.check_output(['git', 'ls-files', 'services/integration/c08', 'infra/platform/b08_hooks.py'], cwd=ROOT, text=True).splitlines()
    report['c08_source_sha256'] = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in tracked if name.endswith('.py')}
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-disposable-write', action='store_true', required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists() or args.report.is_symlink():
        parser.error('A new report is required')
    result = verify()
    fd = os.open(args.report, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({k: result[k] for k in ('result', 'cleanup', 'original_containers_preserved')}))
    raise SystemExit(0 if result['result'] == 'PASS' else 1)
