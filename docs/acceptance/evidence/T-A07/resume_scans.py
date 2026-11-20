"""Rebind fixed B08 demo pins to the verified current D08 export; finish scans."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

CONTROL = Path('/tmp/luojia-a07-r2-20261119')
TREE = Path('/tmp/luojia-d04-a07-20261119-r2')
PYTHON = '/tmp/luojia-a07-20261119/.venv/bin/python'
SOURCE = '984350b65f8ad968462025eb996284e2ca93b434'
ENV = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'DOCKER_CONFIG': '/run/luojia-b04/client',
       'PYTHONPATH': ':'.join(str(TREE / p) for p in ('services/scanner', 'services/integration/c08',
                      'services/integration/c04', 'services/integration/c03', 'services/integration'))}


def save(path, value):
    raw = json.dumps(value, indent=2) + '\n'
    path.write_text(raw)
    path.chmod(0o600)


def main():
    assert os.getuid() == 0 and not (CONTROL / 'resume.json').exists()
    old = json.loads((CONTROL / 'followup.json').read_text())
    assert old['source_commit'] == SOURCE
    assert all(next(x for x in old['steps'] if x['id'] == name)['result'] == 'PASS' for name in ('d04', 'd08'))
    assert json.loads((CONTROL / 'b08.json').read_text())['cleanup'] == 'PASS'
    assert not subprocess.check_output(['docker', '-H', 'unix:///run/luojia-b04/docker.sock', 'ps', '-aq']).strip()
    state = {'result': 'RUNNING', 'source_commit': SOURCE, 'steps': [], 'started_at_epoch': time.time()}

    def step(name, argv, budget=300):
        row = {'id': name, 'argv': argv, 'cwd': str(TREE), 'started_at_epoch': time.time()}
        state['steps'].append(row)
        save(CONTROL / 'resume.json', state)
        with (CONTROL / (name + '.private.txt')).open('wb') as log:
            result = subprocess.run(argv, cwd=TREE, env=ENV, stdout=log, stderr=subprocess.STDOUT, timeout=budget)
        row.update(exit_code=result.returncode, result='PASS' if result.returncode == 0 else 'FAIL', finished_at_epoch=time.time())
        save(CONTROL / 'resume.json', state)
        assert row['result'] == 'PASS', name

    try:
        policy = json.loads((TREE / 'infra/platform/b08-policy.json').read_text())
        activation = json.loads((TREE / 'infra/scanner/.local/activation.json').read_text())
        manifest_path = TREE / 'infra/scanner/.local/context/manifest.json'
        assert activation['source_commit'] == SOURCE
        assert hashlib.sha256(manifest_path.read_bytes()).hexdigest() == activation['manifest_sha256']
        previous = json.loads(json.dumps(policy))
        policy['d08'].update({key: activation[key] for key in ('source_commit', 'manifest_sha256', 'image_id')})
        policy['d08']['controller_sha256'] = hashlib.sha256((TREE / 'infra/scanner/controller.py').read_bytes()).hexdigest()
        # The controlled secret profile/rules did not change; no threshold or case is changed.
        assert policy['d08']['profile_digest'] == previous['d08']['profile_digest']
        assert {key: value for key, value in policy.items() if key != 'd08'} == {
            key: value for key, value in previous.items() if key != 'd08'}
        save(CONTROL / 'b08-current-policy.json', policy)
        save(CONTROL / 'policy-rebind.json', {'source_commit': SOURCE,
            'old_d08': previous['d08'], 'new_d08': policy['d08'], 'other_policy_fields_identical': True,
            'activation_sha256': hashlib.sha256((TREE / 'infra/scanner/.local/activation.json').read_bytes()).hexdigest(),
            'reason': 'Old D08 manifest/activation correctly refused a clean push; bind current verified export without loosening policy.'})
        step('b08-rebound', [PYTHON, str(TREE / 'infra/platform/verify_b08_receive.py'), '--policy', str(CONTROL / 'b08-current-policy.json'),
             '--fixture-pack', str(TREE / '.local/b08.pack'), '--fixture-manifest', str(TREE / '.local/b08-fixture.json'),
             '--d08-root', str(TREE / 'infra/scanner'), '--python', PYTHON, '--report', str(CONTROL / 'b08-rebound.json')], 900)
        step('b08-root-unit', [PYTHON, '-m', 'unittest', 'discover', '-s', 'infra/platform', '-p', 'test_b08_receive.py', '-v'])
        folder = TREE / 'services/scanner/demo/.local'
        folder.mkdir(mode=0o700)
        save(folder / 'self-review.json', {'source_commit': SOURCE, 'conclusion': 'PASS_FOR_FIXED_CANDIDATE_EXPERIMENT',
            'unresolved_findings': [], 'review_mode': 'candidate_author_review_not_acceptance'})
        step('d05-prepare', [PYTHON, '-c', 'from services.scanner.demo.prepare import prepare; '
             'prepare("services/scanner/demo/.local/context", "' + SOURCE + '", '
             'wheels="/opt/luojia/d05-f4ea092/services/scanner/demo/.local/context/wheels")'])
        step('d05-image', [PYTHON, str(TREE / 'services/scanner/demo/run.py'), 'prepare', '--report', str(CONTROL / 'd05-activation.json')])
        step('d05', [PYTHON, str(TREE / 'services/scanner/demo/run.py'), 'suite', '--report', str(CONTROL / 'd05.json')], 900)
        assert json.loads((CONTROL / 'd05.json').read_text())['ok'] is True
        state['result'] = 'PASS'
    except Exception as exc:
        state.update(result='FAIL', error_type=type(exc).__name__)
    state['finished_at_epoch'] = time.time()
    save(CONTROL / 'resume.json', state)


if __name__ == '__main__':
    main()
