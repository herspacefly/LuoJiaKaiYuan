"""Serial real gates from two independent private, committed source copies."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile

SOURCE = '24e95c40d953e7b233df902696e4ed74a2eb7cab'
CONTROL = Path('/tmp/luojia-d09-real-' + SOURCE[:7])
CACHE = Path('/tmp/luojia-c08-native-d09-af44b16-gate-confirmed')
PYTHON = '/tmp/luojia-d09-2eb1289/.venv/bin/python'
ENV = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'DOCKER_CONFIG': '/run/luojia-b04/client'}


def stamp():
    return datetime.now(timezone.utc).isoformat()


def out(argv, **kwargs):
    return subprocess.check_output(argv, text=True, timeout=30, **kwargs).strip()


def save(name, value):
    temporary = CONTROL / (name + '.new')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    temporary.replace(CONTROL / name)


def environment():
    disk = os.statvfs('/var/lib/luojia-b04')
    active = []
    for path in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            scripts = [Path(os.fsdecode(v)).name for v in path.read_bytes().split(b'\0') if v.endswith(b'.py')]
        except (FileNotFoundError, PermissionError):
            continue
        if any(n in ('run_real.py', 'run_postgres.py', 'verify_native_candidate.py', 'verify_platform_control.py', 'verify_real.py') for n in scripts):
            active.append(path.parent.name)
    return {'checked_at': stamp(), 'execution_free_bytes': disk.f_bavail * disk.f_frsize,
            'required_free_bytes': 256 * 1024**2, 'active_verifiers': active,
            'execution_containers': out(['docker', '-H', 'unix:///run/luojia-b04/docker.sock', 'ps', '-aq']).split(),
            'platform_containers': out(['docker', 'ps', '--format', '{{.ID}} {{.Status}}']).splitlines()}


def main():
    assert os.getuid() == 0 and not CONTROL.exists()
    os.umask(0o077)
    CONTROL.mkdir(mode=0o700)
    with tarfile.open('/tmp/luojia-d09-official-24e95c4.tar.gz') as archive:
        assert {m.name for m in archive.getmembers()} == {
            'official', 'official/vulnerability.json', 'official/malicious_package.json',
            'official/provenance.json', 'snapshot-pins.json'}
        assert all(m.isdir() or m.isfile() for m in archive.getmembers())
        archive.extractall(CONTROL, filter='data')
    pins = json.loads((CONTROL / 'snapshot-pins.json').read_bytes())
    assert pins['source_commit'] == SOURCE
    assert hashlib.sha256((CONTROL / 'official/provenance.json').read_bytes()).hexdigest() == pins['provenance_sha256']
    state = {'task_id': 'T-D09', 'source_commit': SOURCE, 'started_at': stamp(),
             'official_pins': pins, 'steps': [], 'result': 'RUNNING'}
    save('execution.json', state)
    before = environment()
    save('preflight.json', before)
    assert not before['active_verifiers'] and not before['execution_containers']
    for suite in ('gate-confirmed', 'gate-unknown', 'postgres', 'moderation'):
        current = environment()
        assert not current['active_verifiers'] and not current['execution_containers']
        if suite.startswith('gate-') and current['execution_free_bytes'] < current['required_free_bytes']:
            state['steps'].append({'suite': suite, 'result': 'NOT_RUN', 'job_started': False,
                                   'reason': 'EXECUTION_DISK_HEADROOM', 'preflight': current, 'exit_code': None})
            save('execution.json', state)
            continue
        tree = Path('/tmp/luojia-c08-native-d09-' + SOURCE[:7] + '-' + suite)
        assert not tree.exists()
        tree.mkdir(mode=0o700)
        previous_mask = os.umask(0o022)
        try:
            subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(CACHE), str(tree)], check=True)
        finally:
            os.umask(previous_mask)
        subprocess.run(['git', 'fetch', '--quiet', '/tmp/luojia-d09-source-24e95c4.delta.bundle', 'HEAD'], cwd=tree, check=True)
        subprocess.run(['git', 'checkout', '--quiet', '--detach', SOURCE], cwd=tree, check=True)
        assert out(['git', 'rev-parse', 'HEAD'], cwd=tree) == SOURCE
        assert not out(['git', 'status', '--porcelain'], cwd=tree)
        for lock in ('requirements-real.lock', 'requirements-check.lock', 'requirements.lock'):
            relative = Path('services/integration/c08') / lock
            assert (tree / relative).read_bytes() == (CACHE / relative).read_bytes()
        command = [PYTHON, str(tree / 'tests/integration/security_bypass' / ('run_postgres.py' if suite == 'postgres' else 'run_real.py')),
                   '--allow-disposable-write', '--report', str(CONTROL / (suite + '.json'))]
        if suite != 'postgres':
            command += ['--suite', suite, '--official', str(CONTROL / 'official'),
                        '--official-pins', str(CONTROL / 'snapshot-pins.json')]
        row = {'suite': suite, 'source_commit': SOURCE, 'source_private_mode': oct(tree.stat().st_mode & 0o777),
               'source_clean': True, 'command': command, 'preflight': current, 'started_at': stamp(), 'result': 'RUNNING'}
        state['steps'].append(row)
        save('execution.json', state)
        try:
            with (CONTROL / (suite + '.private.txt')).open('x') as log:
                completed = subprocess.run(command, cwd=tree, env=ENV, stdout=log, stderr=subprocess.STDOUT, timeout=1500)
            row.update(exit_code=completed.returncode, result='PASS' if completed.returncode == 0 else 'FAIL')
        except Exception as exc:
            row.update(exit_code=None, result='FAIL', error_type=type(exc).__name__)
        row['finished_at'] = stamp()
        report = CONTROL / (suite + '.json')
        if report.exists():
            row['report_sha256'] = hashlib.sha256(report.read_bytes()).hexdigest()
        if suite != 'postgres' and all((tree / c / '.local/activation.json').exists() for c in ('infra/scanner', 'services/scanner/demo')):
            cleaned = subprocess.run(['/home/herspacefly/luojia-venv/bin/python', '/tmp/luojia-d09-cleanup-owned-images.py',
                                      str(CONTROL / (suite + '-image-cleanup.json')), str(tree)], capture_output=True, timeout=60)
            row['image_cleanup_exit_code'] = cleaned.returncode
            if cleaned.returncode == 0:
                builds = subprocess.run(['/home/herspacefly/luojia-venv/bin/python', '/tmp/luojia-d09-cleanup-owned-builds.py',
                                         str(CONTROL / (suite + '-build-cleanup.json')), str(tree)], capture_output=True, timeout=90)
                row['build_cleanup_exit_code'] = builds.returncode
                if builds.returncode:
                    row['result'] = 'FAIL'
            if cleaned.returncode:
                row['result'] = 'FAIL'
        row['postflight'] = environment()
        save('execution.json', state)
        # An unresolved first-gate defect must be repaired before the second job.
        if row['result'] != 'PASS':
            break
    state.update(finished_at=stamp(), result='PASS' if len(state['steps']) == 4 and all(r['result'] == 'PASS' for r in state['steps']) else 'INCOMPLETE')
    save('execution.json', state)
    save('postflight.json', environment())


if __name__ == '__main__':
    main()
