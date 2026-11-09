#!/usr/bin/env python3
"""Re-run independent T-B02 checks; does not start the Compose platform."""
from datetime import datetime, timezone
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = Path(__file__).resolve().parent
COMMANDS = [
    ('compose_static', ['python3', 'infra/platform/manage.py', 'check']),
    ('unit_and_protocol_doubles', ['python3', '-m', 'unittest', 'discover', '-s', 'infra/platform', '-p', 'test_*.py', '-v']),
    ('db_init_shell_syntax', ['bash', '-n', 'infra/platform/postgres-init.sh']),
    ('diff_whitespace', ['git', 'diff', '--check']),
    ('staged_diff_whitespace', ['git', 'diff', '--cached', '--check']),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--standalone-compose', action='store_true', help='Use the locked local Compose tool for static validation only')
    args = parser.parse_args()
    checks = []
    for name, command in COMMANDS:
        if name == 'compose_static' and args.standalone_compose:
            command = command + ['--standalone-compose']
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=60)
        # Commands are deliberately chosen never to echo local credential values.
        checks.append({'name': name, 'command': command, 'exit_code': result.returncode,
                       'result': 'PASS' if result.returncode == 0 else 'FAIL',
                       'stdout': result.stdout, 'stderr': result.stderr})
    inputs = sorted(p for p in (ROOT / 'infra/platform').iterdir() if p.is_file())
    inputs.append(ROOT / 'docs/onboarding/development.md')
    report = {'task_id': 'T-B02', 'kind': 'static_unit_protocol_double',
              'checked_at': datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z'),
              'result': 'PASS' if all(c['result'] == 'PASS' for c in checks) else 'FAIL',
              'checks': checks,
              'input_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs},
              'limits': ['These static/unit commands do not start platform services',
                         'Real Gitea/PG/HTTPS/persistence evidence is separate in runtime.json',
                         'No SSH/scanner/CI/isolation/recovery/model acceptance or human independent review']}
    (EVIDENCE / 'checks.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({'result': report['result'], 'checks': len(checks)}, ensure_ascii=False))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
