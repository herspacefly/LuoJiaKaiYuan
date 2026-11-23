"""Remove only finished D09 image IDs proven by private activation/manifest.

Never prune parents, build caches, tagged images or shared baseline images.
"""
from pathlib import Path
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
import stat
import subprocess
import sys

DOCKER = ['docker', '-H', 'unix:///run/luojia-b04/docker.sock']


def command(*args):
    return subprocess.check_output(DOCKER + list(args), text=True, timeout=30).strip()


def available():
    value = os.statvfs('/var/lib/luojia-b04')
    return value.f_bavail * value.f_frsize


def main():
    report, *roots = map(Path, sys.argv[1:])
    assert os.getuid() == 0 and roots and not report.exists()
    os.umask(0o077)
    fd = os.open('/run/luojia-b04/controller.lock', os.O_RDWR | os.O_NOFOLLOW)
    info = os.fstat(fd)
    assert stat.S_ISREG(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o077
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert not command('ps', '-aq')
    for path in Path('/proc').glob('[0-9]*/cmdline'):
        try:
            names = [Path(os.fsdecode(v)).name for v in path.read_bytes().split(b'\0') if v.endswith(b'.py')]
        except (FileNotFoundError, PermissionError):
            continue
        assert not set(names) & {'run_real.py', 'run_postgres.py', 'verify_native_candidate.py', 'verify_platform_control.py', 'verify_real.py'}
    before = set(command('image', 'ls', '-aq', '--no-trunc').split())
    result = {'task_id': 'T-D09', 'checked_at': datetime.now(timezone.utc).isoformat(),
              'available_before': available(), 'removed': [], 'shared_images_deleted': False}
    for root in roots:
        assert root.parent == Path('/tmp') and root.name.startswith('luojia-c08-native-d09-')
        assert not root.is_symlink() and root.stat().st_uid == 0 and root.stat().st_mode & 0o777 == 0o700
        source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
        for component, label in [('infra/scanner', 'd08'), ('services/scanner/demo', 'd05')]:
            local = root / component / '.local'
            activation = json.loads((local / 'activation.json').read_bytes())
            manifest = local / 'context/manifest.json'
            digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
            assert activation['source_commit'] == source and activation['manifest_sha256'] == digest
            image = activation['image_id']
            info = json.loads(command('image', 'inspect', image))[0]
            labels = info['Config']['Labels']
            assert info['Id'] == image and not info.get('RepoTags') and not info.get('RepoDigests')
            assert labels['org.luojia.' + label + '-source'] == source
            assert labels['org.luojia.' + label + '-manifest'] == digest
            assert not command('ps', '-aq', '--filter', 'ancestor=' + image)
            command('image', 'rm', '--no-prune', image)
            result['removed'].append({'image_id': image, 'source_commit': source,
                                      'manifest_sha256': digest, 'activation_path': str(local / 'activation.json')})
    after = set(command('image', 'ls', '-aq', '--no-trunc').split())
    assert before - {row['image_id'] for row in result['removed']} == after
    result.update(result='PASS', all_other_image_ids_preserved=True, available_after=available())
    report.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
