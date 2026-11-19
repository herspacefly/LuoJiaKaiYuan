"""A07 current-source D04, D08, B08 and D05 replay on owned disposable data."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

CONTROL = Path('/tmp/luojia-a07-r2-20261119')
INPUT = Path('/tmp/luojia-a07-20261119')
SOURCE = '984350b65f8ad968462025eb996284e2ca93b434'
TREE = Path('/tmp/luojia-d04-a07-20261119-r2')
PYTHON = str(INPUT / '.venv/bin/python')
ENV = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'DOCKER_CONFIG': '/run/luojia-b04/client'}


def save(path, value):
    temporary = path.with_suffix('.new')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    temporary.chmod(0o600)
    temporary.replace(path)


def main():
    assert os.getuid() == 0 and not TREE.exists()
    CONTROL.mkdir(mode=0o700)
    prior = json.loads((INPUT / 'execution.json').read_text())
    assert prior['result'] == 'PASS'
    for name in ('confirmed', 'unknown'):
        receipt = json.loads((INPUT / (name + '.json')).read_text())
        assert receipt['fixture_cleanup'] == {'container_removed': True, 'network_removed': True, 'residue': False}
        assert receipt['staging_cleanup'] == {'gateway_removed': True, 'client_network_removed': True}
    assert not subprocess.check_output(['docker', '-H', 'unix:///run/luojia-b04/docker.sock', 'ps', '-aq']).strip()
    state = {'source_commit': SOURCE, 'result': 'RUNNING', 'steps': [], 'started_at_epoch': time.time()}
    assert not (CONTROL / 'followup.json').exists()

    def step(name, argv, budget=300):
        row = {'id': name, 'argv': argv, 'cwd': str(TREE), 'started_at_epoch': time.time()}
        state['steps'].append(row)
        save(CONTROL / 'followup.json', state)
        try:
            with (CONTROL / (name + '.private.txt')).open('wb') as log:
                result = subprocess.run(argv, cwd=TREE, env=ENV, stdout=log,
                                        stderr=subprocess.STDOUT, timeout=budget)
            row.update(exit_code=result.returncode, result='PASS' if result.returncode == 0 else 'FAIL')
        except Exception as exc:
            row.update(exit_code=None, result='FAIL', error_type=type(exc).__name__)
        row['finished_at_epoch'] = time.time()
        save(CONTROL / 'followup.json', state)
        if row['result'] != 'PASS':
            raise RuntimeError(name + '_FAILED')

    try:
        subprocess.run(['git', 'clone', '-q', str(INPUT / 'source.bundle'), str(TREE)], check=True)
        subprocess.run(['git', 'fetch', '-q', str(INPUT / 'source-fixed-r2.bundle'), 'HEAD'], cwd=TREE, check=True)
        subprocess.run(['git', 'checkout', '-q', '--detach', SOURCE], cwd=TREE, check=True)
        TREE.chmod(0o700)
        ENV['PYTHONPATH'] = ':'.join(str(TREE / p) for p in ('services/scanner', 'infra/scanner',
            'services/integration/c08', 'services/integration/c04', 'services/integration/c03', 'services/integration'))
        local = TREE / '.local'
        local.mkdir(mode=0o700)
        binary = Path('/opt/luojia/b05-demo/.local/gitea-runner-6.0.0')
        assert hashlib.sha256(binary.read_bytes()).hexdigest() == '62ecab223535968ba3fa46cf32f8f50279f0664ba14c6d3848c2f02210f9828e'
        shutil.copyfile(binary, local / binary.name)
        (local / binary.name).chmod(0o500)
        collector = str(TREE / 'tests/integration/ci_isolation/collect_environment.py')
        step('current-environment-before', [PYTHON, collector, '--runner-root', str(TREE), '--report', str(CONTROL / 'current-before.json')])
        step('runtime-restart', [PYTHON, '/opt/luojia/b04-demo/infra/runner/restart_probe.py', '--report', str(CONTROL / 'runtime-restart.json')], 180)
        step('d04', [PYTHON, str(TREE / 'tests/integration/ci_isolation/real_suite.py'),
                     '--runtime-evidence', str(CONTROL / 'runtime-restart.json'), '--report', str(CONTROL / 'd04.json')], 1200)
        d08 = TREE / 'infra/scanner/.local'
        d08.mkdir(mode=0o700)
        save(d08 / 'self-review.json', {'source_commit': SOURCE, 'conclusion': 'PASS_FOR_FIXED_DEMO',
            'unresolved_findings': [], 'review_mode': 'author_self_check_user_authorized'})
        step('d08-prepare', [PYTHON, '-c',
            'from pathlib import Path; from infra.scanner.prepare import prepare; '
            'prepare(Path("infra/scanner/.local/context"), "' + SOURCE + '", '
            'tool=Path("/opt/luojia/d08-18051ca/infra/scanner/.local/context/tool/gitleaks"))'])
        step('d08-image', [PYTHON, str(TREE / 'infra/scanner/demo.py'), 'prepare', '--report', str(CONTROL / 'd08-activation.json')])
        step('d08', [PYTHON, str(TREE / 'infra/scanner/demo.py'), 'suite', '--report', str(CONTROL / 'd08.json')], 900)
        step('b08-pack', [PYTHON, str(TREE / 'infra/platform/b08_fixture.py'), '--pack', str(local / 'b08.pack'), '--manifest', str(local / 'b08-fixture.json')])
        step('b08', [PYTHON, str(TREE / 'infra/platform/verify_b08_receive.py'), '--policy', str(TREE / 'infra/platform/b08-policy.json'),
            '--fixture-pack', str(local / 'b08.pack'), '--fixture-manifest', str(local / 'b08-fixture.json'),
            '--d08-root', str(TREE / 'infra/scanner'), '--python', PYTHON, '--report', str(CONTROL / 'b08.json')], 900)
        d05 = TREE / 'services/scanner/demo/.local'
        d05.mkdir(mode=0o700)
        save(d05 / 'self-review.json', {'source_commit': SOURCE, 'conclusion': 'PASS_FOR_FIXED_CANDIDATE_EXPERIMENT',
            'unresolved_findings': [], 'review_mode': 'candidate_author_review_not_acceptance'})
        step('d05-prepare', [PYTHON, '-c',
            'from services.scanner.demo.prepare import prepare; '
            'prepare("services/scanner/demo/.local/context", "' + SOURCE + '", '
            'wheels="/opt/luojia/d05-f4ea092/services/scanner/demo/.local/context/wheels")'])
        step('d05-image', [PYTHON, str(TREE / 'services/scanner/demo/run.py'), 'prepare', '--report', str(CONTROL / 'd05-activation.json')])
        step('d05', [PYTHON, str(TREE / 'services/scanner/demo/run.py'), 'suite', '--report', str(CONTROL / 'd05.json')], 900)
        state['result'] = 'PASS'
    except Exception as exc:
        state.update(result='FAIL', error_type=type(exc).__name__)
    finally:
        # Whichever stage failed, still collect bounded source/runtime state.
        if TREE.exists():
            try:
                step('current-environment-after', [PYTHON, str(TREE / 'tests/integration/ci_isolation/collect_environment.py'),
                    '--runner-root', str(TREE), '--report', str(CONTROL / 'current-after.json')])
            except Exception:
                state['result'] = 'FAIL'
        state['finished_at_epoch'] = time.time()
        save(CONTROL / 'followup.json', state)


if __name__ == '__main__':
    main()
