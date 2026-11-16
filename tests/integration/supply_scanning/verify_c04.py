"""Opt-in D05/C04 real bridge on a NEW disposable C04 stack and fixed D03 data.

Consumes existing C04 OAuth/TLS/PostgreSQL fixture; does not modify C/B modules,
maintenance services or remote permissions. Only D03 fixed Git object data is
pushed to a new ref in the disposable repo. No input code/hooks are executed.
"""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[3]
D05 = None


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def exercise(app, reader, outsider, api, tokens, repo, old_head, folder, certs, hook_key, check):
    import requests
    from c03.app import db, PREFIX
    from c04.app import channel_app, server
    from c04.ledger import Task, sha
    from c04.controller import RuntimeProof
    from luojia_scanner.supply.c04 import from_d05
    from luojia_scanner.supply.sast import profile
    from luojia_scanner.supply.common import digest
    generator = load('d05_c04_fixed_generator', ROOT / 'tests/fixtures/luojia_safe/generate.py')
    fixed_dir = folder / 'd05-fixed'; manifest = generator.generate(fixed_dir)
    check('d05-reviewed-d03-manifest', manifest == json.loads((ROOT / 'tests/fixtures/luojia_safe/expected-manifest.json').read_text()))
    case = 'lj-py-sql-positive'
    # Keep source module identity distinct from C04's conventional filenames.
    sys.path.insert(0, str(D05 / 'services/scanner/demo'))
    fixed_prepare = load('d05_c04_prepare', D05 / 'services/scanner/demo/prepare.py')
    saved_prepare = sys.modules.get('prepare'); sys.modules['prepare'] = fixed_prepare
    try: ctl = load('d05_c04_controller', D05 / 'services/scanner/demo/controller.py')
    finally:
        if saved_prepare is None: sys.modules.pop('prepare', None)
        else: sys.modules['prepare'] = saved_prepare
        sys.path.remove(str(D05 / 'services/scanner/demo'))
    context = D05 / 'services/scanner/demo/.local/context'
    packet_bytes = (context / 'packets' / (case + '.json')).read_bytes(); fixed = json.loads(packet_bytes)
    native_binding = fixed['value']['binding']; head = native_binding['head_sha']
    check('d05-disposable-repo-identity', repo['id'] == native_binding['repository_id'])
    # New ref, normal push, no force/rewrite/delete; no credentials in argv/logs.
    import base64
    origin = app.config['C03_GITEA_ORIGIN']
    env = {'PATH': os.defpath, 'HOME': str(folder), 'GIT_TERMINAL_PROMPT': '0',
           'GIT_CONFIG_COUNT': '2', 'GIT_CONFIG_KEY_0': 'http.' + origin + '/.extraHeader',
           'GIT_CONFIG_VALUE_0': 'Authorization: Basic ' + base64.b64encode(('c03-owner:' + tokens['c03-owner']).encode()).decode(),
           'GIT_CONFIG_KEY_1': 'http.sslCAInfo', 'GIT_CONFIG_VALUE_1': str(folder / 'ca.crt')}
    pushed = subprocess.run(['git', '--git-dir', str(fixed_dir / 'fixtures.git'), 'push',
        origin + '/c03-owner/c03-private.git', head + ':refs/heads/d05-candidate'],
        env=env, capture_output=True, timeout=60)
    check('d05-fixed-new-ref-push', pushed.returncode == 0)
    commit = api.call('GET', '/repos/c03-owner/c03-private/git/commits/' + head, token=tokens['c03-owner'])
    check('d05-native-gitea-tree', commit['commit']['tree']['sha'] == native_binding['candidate_tree_oid'])
    activation = json.loads((D05 / 'services/scanner/demo/.local/activation.json').read_text())
    input_file = folder / 'd05-packet.json'; input_file.write_bytes(packet_bytes); input_file.chmod(0o600)
    ledger = app.extensions['c04']; registry = ledger.registry
    plan = {'kind': 'sast', 'input_file': str(input_file), 'input_digest': sha(packet_bytes),
        'config_digest': activation['manifest_sha256'],
        'tool_digest': sha((ROOT / 'services/scanner/requirements-supply-musl.lock').read_bytes()),
        'rules_digest': profile()[1], 'workflow_digest': sha((D05 / 'services/scanner/demo/worker.py').read_bytes()),
        'full_intelligence_verified': False, 'd05_intelligence_pins': fixed['pins'],
        'd05_binding_digest': digest(native_binding)}
    registry['instance_id'] = native_binding['instance_id']
    registry['repositories'][str(repo['id'])] = {'branch': 'd05-candidate', 'approved_commits': [head]}
    registry['profiles']['platform-default'] = plan
    registry['hook']['kind'] = 'sast'
    public = app.config['C03_PUBLIC_ORIGIN']
    def request(client, path, method='GET', body=None, headers=None):
        return client.request(method, public + PREFIX + path, json=body, headers=headers or {}, timeout=15, allow_redirects=False)
    csrf = request(reader, '/session').json()['csrf_token']
    headers = {'Origin': public, 'X-CSRF-Token': csrf, 'Idempotency-Key': 'd05-real-fixed-case-0001'}
    data = {'repository_id': repo['id'], 'commit_sha': head, 'kind': 'sast', 'tool_profile': 'platform-default'}
    check('d05-readonly-submit-denied', request(reader, '/scan/tasks', 'POST', data, headers).status_code == 404)
    api.call('PUT', '/repos/c03-owner/c03-private/collaborators/c03-reader', {'permission': 'write'}, token=tokens['c03-owner'], expected=(204,))
    listener = None; worker = None
    result = {'kind': 'real_C04_Gitea_PostgreSQL_TLS_and_B04_Semgrep_bridge_with_synthetic_intelligence', 'jobs': []}
    try:
        response = request(reader, '/scan/tasks', 'POST', data, headers)
        check('d05-real-task-created', response.status_code == 202); task_id = response.json()['id']
        check('d05-task-other-user-hidden', request(outsider, '/tasks/' + task_id).status_code == 404)
        listener = server(channel_app(app, 'worker'), 0, certs['server']['cert'], certs['server']['key'], certs['ca'])
        thread = threading.Thread(target=listener.serve_forever, daemon=True); thread.start()
        worker = requests.Session(); worker.trust_env = False; worker.verify = certs['ca']; worker.cert = (certs['worker']['cert'], certs['worker']['key'])
        wurl = 'https://127.0.0.1:' + str(listener.server_port) + '/internal/v1/tasks'
        def post(path, body): return worker.post(wurl + path, json=body, timeout=15)
        claim = post('/claim', {}); check('d05-mtls-claim', claim.status_code == 200)
        lease = claim.json()['lease']
        downloaded = post('/' + task_id + '/inputs', {'lease': lease})
        check('d05-assigned-input-bytes', downloaded.status_code == 200 and downloaded.content == packet_bytes)
        with app.app_context():
            proof = RuntimeProof(ledger, task_id, lease)
        class Observed(ctl.Controller):
            def _ready_scan(self, record, case_id):
                inspected = super()._ready_scan(record, case_id)
                with app.app_context(): proof.bind(self, record, inspected)
                return inspected
            def _destroy(self, record):
                try: outcome = super()._destroy(record)
                except BaseException:
                    proof.failed_cleanup(); raise
                with app.app_context(): proof.destroyed(self, record, outcome)
                return outcome
        controller = Observed(D05 / 'services/scanner/demo/.local/activation.json', context, bundle_root=ctl.B04_BUNDLE)
        outcome = controller.scan_case(case); result['jobs'].append(outcome)
        check('d05-actual-scan-execution', outcome['execution']['status'] == 'succeeded' and outcome['report'] is not None)
        check('d05-actual-daemon-cleanup', outcome['cleanup']['status'] == 'clean' and outcome['cleanup']['residue'] is False)
        recorded = outcome['report']['sast_proof']
        class RecordedProof:
            test_double = False
            def run(self, selected, *, timeout):
                if len(recorded) != 1 or recorded[0]['covered'] != sorted(selected): raise RuntimeError('D05_PROOF_GAP')
                rows = []
                for row in recorded[0]['findings']:
                    target = [n for n, f in selected.items() if f.path_digest == row['path_digest'] and f.oid == row['object_oid']]
                    if len(target) != 1: raise RuntimeError('D05_PROOF_GAP')
                    rows.append({'check_id': row['rule_id'], 'path': target[0], 'start': {'line': row['start_line']}, 'end': {'line': row['end_line']}})
                return {'version': profile()[0]['semgrep_version'], 'errors': [], 'paths': {'scanned': sorted(selected)}, 'results': rows}, 0
        with app.app_context():
            task = db.session.get(Task, task_id)
            report = from_d05(task, proof.receipt, outcome, proof, value=fixed['value'], snapshots=fixed['snapshots'],
                pins=fixed['pins'], engine=RecordedProof(), stamp=datetime.now(timezone.utc), test_mode=True,
                intelligence_now=datetime.fromisoformat(fixed['test_clock']))
        forged = deepcopy(report); forged['runtime']['job_id'] = 'forged-job'
        check('d05-cross-job-result-denied', post('/' + task_id + '/results', {'lease': lease, 'report': forged}).status_code == 409)
        old = dict(lease, fence=lease['fence'] + 1)
        check('d05-old-fence-denied', post('/' + task_id + '/results', {'lease': old, 'report': report}).status_code == 409)
        published = post('/' + task_id + '/results', {'lease': lease, 'report': report})
        check('d05-native-completion-persisted', published.status_code == 200); report_id = published.json()['report_id']
        check('d05-result-idempotent', post('/' + task_id + '/results', {'lease': lease, 'report': report}).json()['duplicate'])
        response = request(reader, '/security/reports/' + report_id)
        check('d05-report-current-acl', response.status_code == 200)
        check('d05-report-block-and-no-merge-permit', response.json()['verdict'] == 'block' and response.json()['gate_eligible'] is False)
        check('d05-report-other-user-hidden', request(outsider, '/security/reports/' + report_id).status_code == 404)
        api.call('DELETE', '/repos/c03-owner/c03-private/collaborators/c03-reader', token=tokens['c03-owner'], expected=(204,))
        check('d05-report-acl-revoked', request(reader, '/security/reports/' + report_id).status_code == 404)
        api.call('PUT', '/repos/c03-owner/c03-private/collaborators/c03-reader', {'permission': 'read'}, token=tokens['c03-owner'], expected=(204,))
        result.update(result='PASS', task_id=task_id, report_id=report_id, worker_id=lease['worker_id'], attempt=lease['attempt'], fence=lease['fence'])
        return result
    finally:
        if worker is not None: worker.close()
        if listener is not None:
            listener.shutdown(); listener.server_close(); thread.join(timeout=10)


def main():
    global D05
    parser = argparse.ArgumentParser(); parser.add_argument('--d05-root', type=Path, required=True)
    parser.add_argument('--allow-disposable-write', action='store_true'); parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if not args.allow_disposable_write or os.geteuid() != 0: parser.error('trusted disposable controller required')
    D05 = args.d05_root.resolve()
    if D05.parent != Path('/opt/luojia') or not re.fullmatch('d05-[0-9a-f]{7,40}', D05.name): parser.error('fixed D05 root required')
    context = D05 / 'services/scanner/demo/.local/context'
    activation = json.loads((D05 / 'services/scanner/demo/.local/activation.json').read_text())
    raw_manifest = (context / 'manifest.json').read_bytes()
    if hashlib.sha256(raw_manifest).hexdigest() != activation['manifest_sha256']: parser.error('D05 manifest drift')
    manifest = json.loads(raw_manifest)
    for prefix in ('cvss-', 'packaging-', 'semantic_version-'):
        wheels = list((context / 'wheels').glob(prefix + '*.whl'))
        if len(wheels) != 1: parser.error('controller dependency unavailable')
        if hashlib.sha256(wheels[0].read_bytes()).hexdigest() != manifest['files']['wheels/' + wheels[0].name]: parser.error('controller dependency drift')
        sys.path.insert(0, str(wheels[0]))
    sys.path[:0] = [str(ROOT / 'services/scanner'), str(ROOT / 'services/integration/c04'), str(ROOT / 'services/integration/c03'), str(ROOT / 'services/integration')]
    real = load('d05_existing_c04_fixture', ROOT / 'services/integration/c04/verify_real.py')
    real.exercise = exercise
    result = real.verify(); result['task_id'] = 'T-D05'
    result['scope'] = 'D05 fixed D03 native Semgrep plus C04 real persistent task/mTLS/ACL; synthetic intelligence; no gate permit'
    args.report.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ('result', 'cleanup', 'original_containers_preserved')}))
    raise SystemExit(0 if result['result'] == 'PASS' else 1)


if __name__ == '__main__': main()
