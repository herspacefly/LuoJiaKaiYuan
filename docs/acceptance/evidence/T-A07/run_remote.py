"""Serial A07 replay of reviewed fixed fixtures; never installs platform configuration.

Run only from a fresh root-owned /tmp/luojia-a07-* control directory containing
the verified Git bundle and official metadata. Raw logs remain private. The
existing harnesses own and clean their exact temporary resources.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

BASE = 'feaad04bc9fd19b14686b9600a55e15b31041886'
CONTROL = Path(__file__).resolve().parent
PYTHON = '/home/herspacefly/luojia-venv/bin/python'
NATIVE_PYTHON = str(CONTROL / '.venv/bin/python')
ENV = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'DOCKER_CONFIG': '/run/luojia-b04/client'}


def save(path, value):
    tmp = path.with_suffix('.new')
    tmp.write_text(json.dumps(value, indent=2) + '\n')
    tmp.chmod(0o600)
    tmp.replace(path)


def main():
    assert os.getuid() == 0 and CONTROL.parent == Path('/tmp') and CONTROL.name.startswith('luojia-a07-')
    assert not (CONTROL / 'execution.json').exists()
    state = {'task_id': 'T-A07', 'source_commit': BASE, 'result': 'RUNNING',
             'started_at_epoch': time.time(), 'steps': [], 'production_configuration_modified': False}
    save(CONTROL / 'execution.json', state)

    def step(name, argv, cwd, budget=300):
        row = {'id': name, 'argv': argv, 'cwd': str(cwd), 'started_at_epoch': time.time()}
        state['steps'].append(row)
        save(CONTROL / 'execution.json', state)
        try:
            with (CONTROL / (name + '.private.txt')).open('wb') as log:
                result = subprocess.run(argv, cwd=cwd, env=ENV, stdout=log,
                                        stderr=subprocess.STDOUT, timeout=budget)
            row.update(exit_code=result.returncode, result='PASS' if result.returncode == 0 else 'FAIL')
        except Exception as exc:
            row.update(exit_code=None, result='FAIL', error_type=type(exc).__name__)
        row['finished_at_epoch'] = time.time()
        save(CONTROL / 'execution.json', state)
        return row['result'] == 'PASS'

    try:
        # Refuse low headroom and a concurrent job; never prune shared images.
        disk = os.statvfs('/var/lib/luojia-b04')
        assert disk.f_bavail * disk.f_frsize >= 256 * 1024**2
        assert not subprocess.check_output(['docker', '-H', 'unix:///run/luojia-b04/docker.sock', 'ps', '-aq']).strip()
        trees = {}
        for case in ('confirmed', 'unknown'):
            tree = Path('/tmp/luojia-c08-native-a07-' + case + '-' + str(os.getpid()))
            assert not tree.exists()
            subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(CONTROL / 'source.bundle'), str(tree)], check=True)
            subprocess.run(['git', 'checkout', '--quiet', '--detach', BASE], cwd=tree, check=True)
            tree.chmod(0o700)
            trees[case] = tree
        reference = trees['confirmed']
        if not step('create-check-environment', [PYTHON, '-m', 'venv', str(CONTROL / '.venv')], reference, 60):
            raise RuntimeError('CHECK_ENVIRONMENT_UNAVAILABLE')
        if not step('install-locked-check-dependencies', [NATIVE_PYTHON, '-m', 'pip', 'install',
                    '--only-binary=:all:', '--require-hashes',
                    '-r', str(reference / 'services/integration/c08/requirements-real.lock'),
                    '-r', str(reference / 'services/integration/c08/requirements-check.lock')], reference, 240):
            raise RuntimeError('LOCKED_DEPENDENCIES_UNAVAILABLE')
        ENV['PYTHONPATH'] = ':'.join(str(reference / p) for p in (
            'services/integration/c08', 'services/integration/c04', 'services/integration/c03',
            'services/integration', 'services/scanner'))
        # Exact bytes, including transitive Runner/scanner/control-plane inputs.
        paths = subprocess.check_output(['git', 'ls-files', '-z', 'infra', 'services', 'tests'], cwd=reference).decode().split('\0')[:-1]
        save(CONTROL / 'source-manifest.json', {'source_commit': BASE, 'source_sha256': {
            p: hashlib.sha256((reference / p).read_bytes()).hexdigest() for p in paths}})
        if not step('environment-before', [PYTHON, str(reference / 'tests/integration/ci_isolation/collect_environment.py'),
                                          '--report', str(CONTROL / 'environment-before.json')], reference, 45):
            raise RuntimeError('PRECHECK_FAILED')
        if not step('b04', [PYTHON, '/opt/luojia/b04-demo/infra/runner/demo.py', 'suite',
                           '--report', str(CONTROL / 'b04.json')], reference, 180):
            raise RuntimeError('B04_FOUNDATION_FAILED')
        for case, tree in trees.items():
            ENV['PYTHONPATH'] = ':'.join(str(tree / p) for p in (
                'services/integration/c08', 'services/integration/c04', 'services/integration/c03',
                'services/integration', 'services/scanner'))
            step(case, [NATIVE_PYTHON, str(tree / 'services/integration/c08/verify_platform_control.py'),
                        '--allow-disposable-write', '--case', case,
                        '--official', str(CONTROL / 'official'), '--official-pins', str(CONTROL / 'snapshot-pins.json'),
                        '--report', str(CONTROL / (case + '.json'))], tree, 900)
            # A failed cleanup stops further dynamic work, even if another case is independent.
            if subprocess.check_output(['docker', '-H', 'unix:///run/luojia-b04/docker.sock', 'ps', '-aq']).strip():
                raise RuntimeError('EXECUTION_POOL_NOT_EMPTY')
        step('environment-after', [PYTHON, str(reference / 'tests/integration/ci_isolation/collect_environment.py'),
                                  '--report', str(CONTROL / 'environment-after.json')], reference, 45)
        state['result'] = 'PASS' if all(x['result'] == 'PASS' for x in state['steps']) else 'FAIL'
        state['source_roots'] = {key: str(value) for key, value in trees.items()}
    except Exception as exc:
        state.update(result='FAIL', error_type=type(exc).__name__)
    state['finished_at_epoch'] = time.time()
    save(CONTROL / 'execution.json', state)
    return state['result'] != 'PASS'


if __name__ == '__main__':
    sys.exit(main())
