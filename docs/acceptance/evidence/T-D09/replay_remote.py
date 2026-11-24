"""D09 serial fixed-input checks on the previously handed-off team server only.

Launch from a new /tmp control directory. Reports are safe to export; raw logs,
source copies and check venv stay private until evidence has been verified.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

SOURCE = '2eb12894478f201c305037c9b7c1a2ba012648a0'
CONTROL = Path('/tmp/luojia-d09-' + SOURCE[:7])
BUNDLE = Path('/tmp/luojia-d09-source-' + SOURCE[:7] + '.bundle')
TREE = Path('/tmp/luojia-c08-native-d09-' + SOURCE[:7])
BASE_PYTHON = '/home/herspacefly/luojia-venv/bin/python'
POOL = ['docker', '-H', 'unix:///run/luojia-b04/docker.sock', 'ps', '-aq']
ENV = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'DOCKER_CONFIG': '/run/luojia-b04/client'}


def stamp():
    return datetime.now(timezone.utc).isoformat()


def save(name, value):
    path = CONTROL / name
    temporary = path.with_suffix('.new')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    temporary.chmod(0o600)
    temporary.replace(path)


def output(argv, **kwargs):
    return subprocess.check_output(argv, text=True, timeout=30, **kwargs).strip()


def active():
    result = []
    for path in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            scripts = [Path(os.fsdecode(v)).name for v in path.read_bytes().split(b'\0') if v.endswith(b'.py')]
        except (PermissionError, FileNotFoundError):
            continue
        if any(x in ('verify_platform_control.py', 'verify_native_candidate.py', 'verify_real.py',
                     'run_real.py', 'real_suite.py') for x in scripts):
            result.append(path.parent.name)
    return result


def environment():
    disk = os.statvfs('/var/lib/luojia-b04')
    return {'checked_at': stamp(), 'platform_containers': output(['docker', 'ps', '-q']).split(),
            'execution_containers': output(POOL).split(), 'active_verifiers': active(),
            'execution_free_bytes': disk.f_bavail * disk.f_frsize,
            'required_free_bytes': 256 * 1024**2}


def main():
    assert os.getuid() == 0 and not CONTROL.exists() and not TREE.exists()
    os.umask(0o077)
    CONTROL.mkdir(mode=0o700)
    before = environment()
    save('preflight.json', before)
    state = {'task_id': 'T-D09', 'source_commit': SOURCE, 'started_at': stamp(),
             'steps': [], 'scope': 'fixed-reviewed-single-server-disposable-only', 'result': 'RUNNING'}
    save('execution.json', state)

    def step(name, argv, budget):
        row = {'id': name, 'argv': argv, 'started_at': stamp()}
        state['steps'].append(row)
        save('execution.json', state)
        try:
            with (CONTROL / (name + '.private.txt')).open('xb') as log:
                done = subprocess.run(argv, cwd=TREE, env=ENV, stdout=log,
                                      stderr=subprocess.STDOUT, timeout=budget)
            row.update(exit_code=done.returncode, result='PASS' if done.returncode == 0 else 'FAIL')
        except Exception as exc:
            row.update(exit_code=None, result='FAIL', error_type=type(exc).__name__)
        row['finished_at'] = stamp()
        save('execution.json', state)
        return row['result'] == 'PASS'

    try:
        if before['active_verifiers'] or before['execution_containers']:
            raise RuntimeError('ANOTHER_VERIFIER_OR_EXECUTION_ACTIVE')
        subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(BUNDLE), str(TREE)], check=True)
        TREE.chmod(0o700)
        subprocess.run(['git', 'checkout', '--quiet', '--detach', SOURCE], cwd=TREE, check=True)
        assert output(['git', 'rev-parse', 'HEAD'], cwd=TREE) == SOURCE
        assert not output(['git', 'status', '--porcelain'], cwd=TREE)
        names = subprocess.check_output(['git', 'ls-files', '-z', '--', 'infra', 'services', 'tests'], cwd=TREE).decode().split('\0')[:-1]
        save('source-manifest.json', {'source_commit': SOURCE, 'source_sha256': {
            name: hashlib.sha256((TREE / name).read_bytes()).hexdigest() for name in names}})
        if not step('check-venv', [BASE_PYTHON, '-m', 'venv', str(CONTROL / '.venv')], 60):
            raise RuntimeError('CHECK_VENV_FAILED')
        python = str(CONTROL / '.venv/bin/python')
        if not step('locked-dependencies', [python, '-m', 'pip', 'install', '--only-binary=:all:',
                    '--require-hashes', '-r', str(TREE / 'services/integration/c08/requirements-real.lock'),
                    '-r', str(TREE / 'services/integration/c08/requirements-check.lock')], 300):
            raise RuntimeError('LOCKED_DEPENDENCIES_FAILED')
        script = str(TREE / 'tests/integration/security_bypass/run_real.py')
        if not step('moderation', [python, script, '--allow-disposable-write', '--suite', 'moderation',
                                  '--report', str(CONTROL / 'moderation.json')], 600):
            raise RuntimeError('MODERATION_FAILED')
        # Preserve handed-off official bytes and pins, without a network refresh.
        provenance_path = TREE / 'docs/acceptance/evidence/T-A07/intelligence-provenance.json'
        provenance = json.loads(provenance_path.read_bytes())
        official = CONTROL / 'official'
        official.mkdir(mode=0o700)
        for kind, snapshot in provenance['snapshots'].items():
            (official / (kind + '.json')).write_text(json.dumps(snapshot))
        pins = {'snapshot_pins': provenance['pins'], 'registered_at': stamp(),
                'source_checked_at': provenance['source_checked_at'],
                'source_path': str(provenance_path.relative_to(TREE)),
                'provenance_sha256': hashlib.sha256(provenance_path.read_bytes()).hexdigest()}
        save('snapshot-pins.json', pins)
        for suite in ('gate-confirmed', 'gate-unknown'):
            current = environment()
            if current['execution_free_bytes'] < current['required_free_bytes']:
                state['steps'].append({'id': suite, 'exit_code': None, 'result': 'NOT_RUN',
                    'reason': 'EXECUTION_DISK_HEADROOM', 'preflight': current, 'job_started': False})
                save('execution.json', state)
                continue
            if current['active_verifiers'] or current['execution_containers']:
                raise RuntimeError('EXECUTION_BUSY')
            gate_tree = TREE.with_name(TREE.name + '-' + suite)
            assert not gate_tree.exists()
            subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(BUNDLE), str(gate_tree)], check=True)
            subprocess.run(['git', 'checkout', '--quiet', '--detach', SOURCE], cwd=gate_tree, check=True)
            gate_tree.chmod(0o700)
            if not step(suite, [python, str(gate_tree / 'tests/integration/security_bypass/run_real.py'),
                     '--allow-disposable-write', '--suite', suite,
                     '--official', str(official), '--official-pins', str(CONTROL / 'snapshot-pins.json'),
                     '--report', str(CONTROL / (suite + '.json'))], 900):
                raise RuntimeError('GATE_FAILED')
        state['result'] = 'PASS' if all(r['result'] == 'PASS' for r in state['steps']) else 'BLOCKED'
    except Exception as exc:
        state.update(result='FAIL', error_type=type(exc).__name__, reason=str(exc) if type(exc) is RuntimeError else None)
    finally:
        after = environment()
        save('postflight.json', after)
        state['original_platform_preserved'] = set(before['platform_containers']) == set(after['platform_containers'])
        state['execution_pool_empty'] = not after['execution_containers']
        if not state['original_platform_preserved'] or not state['execution_pool_empty']:
            state['result'] = 'FAIL'
        state['finished_at'] = stamp()
        save('execution.json', state)
    return 0 if state['result'] in ('PASS', 'BLOCKED') else 1


if __name__ == '__main__':
    sys.exit(main())
