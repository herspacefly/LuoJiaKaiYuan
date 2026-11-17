"""Explicit maintenance rollback for the two exact D04 source-only changes.

Default is a read-only plan. NOT_RUN with --apply: retained for recovery, not
part of the acceptance PASS. Does not restart a daemon or change any network.
After rollback all current source-bound evidence becomes stale; rerun checks.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

TASK = Path('/opt/luojia/d04-review-20261116-final')
CURRENT = 'fc6ac8028e6a8f4eb7b638d325b597742505a450'


def raw(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        assert stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_nlink == 1
        assert not info.st_mode & 0o022 and info.st_size < 2 * 1024**2
        return os.read(fd, 2 * 1024**2)
    finally:
        os.close(fd)


def digest(value):
    return hashlib.sha256(value).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=('refresh', 'observer'))
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    assert os.geteuid() == 0 and TASK.is_dir() and not TASK.is_symlink()
    lock = os.open('/run/luojia-b04/controller.lock', os.O_RDWR | os.O_NOFOLLOW)
    try:
        info = os.fstat(lock)
        assert stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o077
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = subprocess.run(['docker', '--host', 'unix:///run/luojia-b04/docker.sock', 'ps', '-aq'],
                                capture_output=True, text=True, timeout=10)
        assert result.returncode == 0 and not result.stdout.strip(), 'runtime must be idle'
        manifest = json.loads(raw(TASK / 'deploy-manifest.json'))
        assert manifest['source_commit'] == CURRENT
        replacements = []
        if args.target == 'refresh':
            history = TASK / 'history-b7d93cb'
            previous_bytes = raw(history / 'deploy-manifest.json')
            previous = json.loads(previous_bytes)
            assert previous['source_commit'] == 'b7d93cbf1f908db34f9ef99152b8aa699c67688a'
            for name in ('real_suite.py', 'check_delivery.py', 'test_cancel_guard.py', 'test_evidence.py'):
                relative = 'tests/integration/ci_isolation/' + name
                target = TASK / relative
                assert digest(raw(target)) == manifest['source_sha256'][relative]
                backup = raw(history / 'source' / relative)
                assert digest(backup) == previous['source_sha256'][relative]
                replacements.append((target, backup, 0o600))
            replacements.append((TASK / 'deploy-manifest.json', previous_bytes, 0o600))
        else:
            target = Path('/opt/luojia/b04-demo/infra/runner/restart_probe.py')
            assert digest(raw(target)) == manifest['source_sha256']['infra/runner/restart_probe.py']
            backup = raw(TASK / 'b04-restart.before.py')
            assert digest(backup) == 'fa4eaf5868f9710b0b56ae4585e4e18ba166f6e08bfa7f7d9d326b5ea5decc0a'
            replacements.append((target, backup, 0o644))
        sys.path.insert(0, str(TASK / 'infra/runner'))
        import restart_probe as guard
        before = guard.collect_settled_network_snapshot()
        report = {'mode': 'APPLY' if args.apply else 'PLAN', 'target': args.target,
                  'network_before': before,
                  'files': [{'path': str(p), 'before_sha256': digest(raw(p)),
                             'restore_sha256': digest(b)} for p, b, _ in replacements]}
        if args.apply:
            receipt = TASK / ('rollback-' + args.target + '.json')
            assert not receipt.exists()
            # Write the plan before any replacement; retain it on partial error.
            with open(receipt, 'xb') as stream:
                os.fchmod(stream.fileno(), 0o600)
                stream.write((json.dumps(report, indent=2) + '\n').encode())
            for target, value, mode in replacements:
                temporary = target.with_name(target.name + '.d04-rollback')
                with open(temporary, 'xb') as stream:
                    os.fchmod(stream.fileno(), mode)
                    stream.write(value)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, target)
                report.setdefault('restored', []).append(str(target))
                receipt.write_text(json.dumps(report, indent=2) + '\n')
            after = guard.collect_settled_network_snapshot()
            report.update(network_after=after, differences=guard.network_diff(before, after))
            receipt.write_text(json.dumps(report, indent=2) + '\n')
            assert report['differences'] == [], 'unexpected change; preserve scene'
        print(json.dumps({'mode': report['mode'], 'files': report['files']}))
    finally:
        os.close(lock)


if __name__ == '__main__':
    main()
