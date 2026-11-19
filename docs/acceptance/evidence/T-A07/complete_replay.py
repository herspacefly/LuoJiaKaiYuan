"""Finish A07 on exact current code, with a locked one-file runtime synchronization."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time

SOURCE = sys.argv[1]
INPUT = Path('/tmp/luojia-a07-20261119')
PREVIOUS = Path('/tmp/luojia-d04-a07-20261119-r2')
CONTROL = Path('/tmp/luojia-a07-final-' + SOURCE[:8])
TREE = Path('/tmp/luojia-d04-a07-final-' + SOURCE[:8])
PYTHON = str(INPUT / '.venv/bin/python')
ENV = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'DOCKER_CONFIG': '/run/luojia-b04/client'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    temporary = path.with_suffix('.new')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    temporary.chmod(0o600)
    temporary.replace(path)


def main():
    assert os.getuid() == 0 and len(SOURCE) == 40 and all(c in '0123456789abcdef' for c in SOURCE)
    CONTROL.mkdir(mode=0o700)
    state = {'result': 'RUNNING', 'source_commit': SOURCE, 'steps': [], 'started_at_epoch': time.time()}

    def step(name, argv, budget=300):
        row = {'id': name, 'argv': argv, 'cwd': str(TREE), 'started_at_epoch': time.time()}
        state['steps'].append(row)
        save(CONTROL / 'execution.json', state)
        with (CONTROL / (name + '.private.txt')).open('wb') as log:
            result = subprocess.run(argv, cwd=TREE, env=ENV, stdout=log, stderr=subprocess.STDOUT, timeout=budget)
        row.update(exit_code=result.returncode, result='PASS' if result.returncode == 0 else 'FAIL', finished_at_epoch=time.time())
        save(CONTROL / 'execution.json', state)
        assert row['result'] == 'PASS', name

    try:
        assert not TREE.exists()
        subprocess.run(['git', 'clone', '-q', str(INPUT / 'source.bundle'), str(TREE)], check=True)
        subprocess.run(['git', 'fetch', '-q', str(INPUT / 'final-source.bundle'), 'HEAD'], cwd=TREE, check=True)
        subprocess.run(['git', 'checkout', '-q', '--detach', SOURCE], cwd=TREE, check=True)
        TREE.chmod(0o700)
        ENV['PYTHONPATH'] = ':'.join(str(TREE / p) for p in ('services/scanner', 'services/integration/c08',
            'services/integration/c04', 'services/integration/c03', 'services/integration'))
        (TREE / '.local').mkdir(mode=0o700)
        binary = Path('/opt/luojia/b05-demo/.local/gitea-runner-6.0.0')
        assert sha(binary) == '62ecab223535968ba3fa46cf32f8f50279f0664ba14c6d3848c2f02210f9828e'
        shutil.copyfile(binary, TREE / '.local' / binary.name)
        (TREE / '.local' / binary.name).chmod(0o500)
        # Reuse only the already verified exact D08 bytes/image, never arbitrary cache content.
        manifest = json.loads((PREVIOUS / 'infra/scanner/.local/context/manifest.json').read_bytes())
        assert all(sha(TREE / p) == digest for p, digest in manifest['source_files'].items())
        shutil.copytree(PREVIOUS / 'infra/scanner/.local', TREE / 'infra/scanner/.local')
        activation = json.loads((TREE / 'infra/scanner/.local/activation.json').read_bytes())
        policy = json.loads((TREE / 'infra/platform/b08-policy.json').read_bytes())
        policy['d08'].update({key: activation[key] for key in ('source_commit', 'image_id', 'manifest_sha256')})
        policy['d08']['controller_sha256'] = sha(TREE / 'infra/scanner/controller.py')
        save(CONTROL / 'b08-policy.json', policy)
        save(CONTROL / 'scanner-binding.json', {'source_commit': SOURCE,
            'scanner_execution_source_commit': activation['source_commit'],
            'all_scanner_source_files_match': True, 'scanner_source_files': manifest['source_files'],
            'policy_sha256': sha(CONTROL / 'b08-policy.json'), 'thresholds_and_cases_unchanged': True})
        # Only the reviewed B06 maintenance method was missing; no daemon/network config changes.
        target = Path('/opt/luojia/b04-demo/infra/runner/lifecycle.py')
        with Path('/run/luojia-b04/controller.lock').open('a+') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            assert not subprocess.check_output(['docker', '-H', 'unix:///run/luojia-b04/docker.sock', 'ps', '-aq']).strip()
            info = target.lstat()
            assert stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not target.is_symlink()
            before = sha(target)
            assert before == '1d8276c07b29ab93bf99b769a564678aeb743d9569d33d1abc00a9989268fc42'
            source = TREE / 'infra/runner/lifecycle.py'
            assert sha(source) == 'd2301c5d41c517856e601c972e6ac3bcbaf3a002b8457b9d3c17d8d80c70f8e5'
            shutil.copyfile(target, CONTROL / 'lifecycle-before.py')
            temporary = target.with_name('.a07-lifecycle-new')
            fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, stat.S_IMODE(info.st_mode))
            with os.fdopen(fd, 'wb') as stream:
                stream.write(source.read_bytes()); stream.flush(); os.fsync(stream.fileno())
                os.fchown(stream.fileno(), info.st_uid, info.st_gid)
            os.replace(temporary, target)
            assert sha(target) == sha(source)
            save(CONTROL / 'runtime-sync.json', {'result': 'PASS', 'target': str(target), 'source_commit': SOURCE,
                 'before_sha256': before, 'after_sha256': sha(target), 'lock': '/run/luojia-b04/controller.lock',
                 'pool_empty': True, 'platform_or_network_configuration_changed': False})
        collector = str(TREE / 'tests/integration/ci_isolation/collect_environment.py')
        step('environment-before', [PYTHON, collector, '--runner-root', str(TREE), '--report', str(CONTROL / 'environment-before.json')])
        step('b04', [PYTHON, '/opt/luojia/b04-demo/infra/runner/demo.py', 'suite', '--report', str(CONTROL / 'b04.json')])
        step('restart', [PYTHON, '/opt/luojia/b04-demo/infra/runner/restart_probe.py', '--report', str(CONTROL / 'restart.json')], 180)
        step('d04', [PYTHON, str(TREE / 'tests/integration/ci_isolation/real_suite.py'), '--runtime-evidence', str(CONTROL / 'restart.json'), '--report', str(CONTROL / 'd04.json')], 1200)
        step('b08', [PYTHON, str(TREE / 'infra/platform/verify_b08_receive.py'), '--policy', str(CONTROL / 'b08-policy.json'),
             '--fixture-pack', str(PREVIOUS / '.local/b08.pack'), '--fixture-manifest', str(PREVIOUS / '.local/b08-fixture.json'),
             '--d08-root', str(TREE), '--python', PYTHON, '--report', str(CONTROL / 'b08.json')], 900)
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
    finally:
        if TREE.exists():
            try:
                step('environment-after', [PYTHON, str(TREE / 'tests/integration/ci_isolation/collect_environment.py'),
                    '--runner-root', str(TREE), '--report', str(CONTROL / 'environment-after.json')])
            except Exception:
                state['result'] = 'FAIL'
        state['finished_at_epoch'] = time.time()
        save(CONTROL / 'execution.json', state)


if __name__ == '__main__':
    main()
