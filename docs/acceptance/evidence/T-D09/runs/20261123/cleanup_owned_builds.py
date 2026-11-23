"""Delete explicit, uncached D09 build steps only when no image depends on them.

No shared/tagged image, generic prune, parent pruning, force, or daemon restart.
Run only after the real verifiers exit, under the existing controller lock.
"""
from pathlib import Path
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
import re
import stat
import subprocess
import sys

DOCKER = ['docker', '-H', 'unix:///run/luojia-b04/docker.sock']


def command(*args):
    return subprocess.check_output(DOCKER + list(args), text=True, timeout=30).strip()


def images():
    ids = command('image', 'ls', '-aq', '--no-trunc').split()
    return {row['Id']: row for row in json.loads(command('image', 'inspect', *sorted(set(ids))))}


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
    before = images()
    result = {'task_id': 'T-D09', 'checked_at': datetime.now(timezone.utc).isoformat(),
              'available_before': available(), 'build_logs': [], 'removed': []}
    candidates = set()
    for root in roots:
        assert root.parent == Path('/tmp') and root.name.startswith('luojia-c08-native-d09-')
        assert not root.is_symlink() and root.stat().st_uid == 0 and root.stat().st_mode & 0o777 == 0o700
        source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
        assert root.name.startswith('luojia-c08-native-d09-' + source[:7] + '-')
        for component in ('infra/scanner', 'services/scanner/demo'):
            local = root / component / '.local'
            activation = json.loads((local / 'activation.json').read_bytes())
            manifest = local / 'context/manifest.json'
            assert activation['source_commit'] == source
            assert activation['manifest_sha256'] == hashlib.sha256(manifest.read_bytes()).hexdigest()
            log = local / 'image-build.txt'
            raw = log.read_text()
            assert 'Successfully built ' + activation['image_id'][7:19] in raw
            result['build_logs'].append({'path': str(log), 'source_commit': source,
                                         'sha256': hashlib.sha256(log.read_bytes()).hexdigest()})
            cached, eligible = False, False
            for line in raw.splitlines():
                if line.startswith('Step '):
                    cached = False
                    eligible = not re.search(r' : (ARG|FROM)\b', line)
                if line == ' ---> Using cache':
                    cached = True
                match = re.fullmatch(r' ---> ([0-9a-f]{12})', line)
                if match and eligible and not cached:
                    found = [key for key in before if key.startswith('sha256:' + match[1])]
                    assert len(found) <= 1
                    for key in found:
                        row = before[key]
                        assert not row.get('RepoTags') and not row.get('RepoDigests')
                        assert row['Created'] >= '2026-11-23T12:47:47'
                        candidates.add(key)
    current = dict(before)
    while True:
        parents = {row.get('Parent') for row in current.values()}
        leaves = sorted((candidates & current.keys()) - parents)
        if not leaves:
            break
        for image in leaves:
            assert not command('ps', '-aq', '--filter', 'ancestor=' + image)
            command('image', 'rm', '--no-prune', image)
            result['removed'].append(image)
            del current[image]
    after = images()
    assert set(before) - set(result['removed']) == set(after)
    result.update(result='PASS', available_after=available(), all_other_image_ids_preserved=True,
                  preserved_because_referenced=sorted(candidates & after.keys()), shared_images_deleted=False)
    report.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k not in ('build_logs', 'removed')}))


if __name__ == '__main__':
    main()
