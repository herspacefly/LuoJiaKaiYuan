#!/usr/bin/env python3
"""Read official image manifests and reject drift; never modify the image lock."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
LOCK = ROOT / 'images.lock.json'
EXPECTED_TAGS = {
    'gitea': 'docker.gitea.com/gitea:28.3.0-rootless',
    'postgres': 'docker.io/library/postgres:17.11-bookworm',
    'caddy': 'docker.io/library/caddy:2.11.9',
}


def inspect(item):
    service, locked = item
    tag = locked['tag']
    command = ['docker', 'buildx', 'imagetools', 'inspect', tag,
               '--format', '{{json .Manifest}}']
    result = {'service': service, 'tag': tag, 'command': command,
              'exit_code': None, 'result': 'FAIL'}
    if tag != EXPECTED_TAGS.get(service):
        result['reason'] = 'Image is outside the reviewed official candidate tags'
        return result
    try:
        completed = subprocess.run(command, capture_output=True, text=True,
                                   timeout=120, check=False)
        result['exit_code'] = completed.returncode
        if completed.returncode:
            # Docker credential-helper output may contain local details. Do not
            # copy stderr to a tracked report or the terminal.
            result['reason'] = 'Official registry query failed; raw output withheld'
            return result
        manifest = json.loads(completed.stdout)
        candidates = [m for m in manifest['manifests']
                      if m.get('platform', {}).get('os') == 'linux'
                      and m.get('platform', {}).get('architecture') == 'amd64']
        if len(candidates) != 1:
            result['reason'] = 'Expected exactly one linux/amd64 image descriptor'
            return result
        result['observed_index_digest'] = manifest['digest']
        result['observed_platform_digest'] = candidates[0]['digest']
        result['expected_index_digest'] = locked['index_digest']
        result['expected_platform_digest'] = locked['platform_digest']
        if manifest['digest'] != locked['index_digest']:
            result['reason'] = 'Index digest drift; explicit review required, lock unchanged'
        elif candidates[0]['digest'] != locked['platform_digest']:
            result['reason'] = 'Platform digest drift; explicit review required, lock unchanged'
        else:
            result['result'] = 'PASS'
            result['reason'] = 'Official tag index and linux/amd64 descriptor match the lock'
    except FileNotFoundError:
        result['exit_code'] = 127
        result['reason'] = 'Docker command unavailable'
    except subprocess.TimeoutExpired:
        result['reason'] = 'Official registry query timed out after 120 seconds'
    except (KeyError, ValueError, TypeError):
        result['reason'] = 'Invalid registry response or image lock metadata'
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, help='Write sanitized JSON evidence')
    args = parser.parse_args()
    lock_bytes = LOCK.read_bytes()
    lock = json.loads(lock_bytes)
    if set(lock['images']) != set(EXPECTED_TAGS):
        parser.error('Unexpected image set; review the candidate lock')
    with ThreadPoolExecutor(max_workers=3) as executor:
        checks = list(executor.map(inspect, lock['images'].items()))
    report = {
        'task_id': 'T-B02',
        'kind': 'official_registry_manifest',
        'checked_at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
        'lock_sha256': hashlib.sha256(lock_bytes).hexdigest(),
        'platform': 'linux/amd64',
        'result': 'PASS' if all(c['result'] == 'PASS' for c in checks) else 'FAIL',
        'checks': checks,
        'limits': ['Manifest retrieval does not establish signature trust, SBOM review, '
                   'absence of vulnerabilities, runtime compatibility or deployment acceptance'],
    }
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    for check in checks:
        print(f"{check['service']}: {check['result']} - {check['reason']}")
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
