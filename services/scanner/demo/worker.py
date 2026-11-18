"""Fixed D03 SAST/SCA container entry; never execute a scanned repository file."""
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, '/opt/tools/lib/python3.12/site-packages')
from luojia_scanner.supply.common import loads, sha
from luojia_scanner.supply.service import scan
from luojia_scanner.supply.sast import Semgrep, profile
from d08_isolation import isolation


def execute(case, *, root=ROOT, inputs=Path('/input'), engine=None, observe=True):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,95}', case): raise ValueError('CASE')
    manifest = loads((root / 'manifest.json').read_bytes(), 4 * 1024 * 1024)
    if case not in manifest['cases']: raise ValueError('CASE')
    source = inputs / (case + '.json'); raw = source.read_bytes()
    if sha(raw) != manifest['files']['packets/' + case + '.json']: raise ValueError('INPUT_HASH')
    fixed = loads(raw, 2 * 1024 * 1024)
    if observe:
        os.environ['D08_TARGETS_JSON'] = os.environ.pop('D05_TARGETS_JSON')
    observed = isolation(source) if observe else {'test_double': True}
    real_engine = engine or Semgrep(Path('/opt/tools'), manifest_pin=sha(Path('/opt/tools/installed-files.json').read_bytes()))
    official = manifest['intelligence_class'] == 'OFFICIAL_EXACT_PROJECTION'
    approved = manifest['profile_approved']
    if official:
        lock, profile_digest = profile()
        if (approved is not (lock['state'] == 'APPROVED')
                or manifest['profile_digest'] != profile_digest or set(fixed) != {'value', 'snapshots', 'pins'}):
            raise ValueError('PROFILE_NOT_APPROVED')
        native = scan(fixed['value'], fixed['snapshots'], pins=fixed['pins'], engine=real_engine,
                      sources_verified=True, profile_approved=approved)
    else:
        if manifest['intelligence_class'] != 'SYNTHETIC_TEST_DOUBLE' or manifest['profile_approved'] is not False:
            raise ValueError('INVALID_REPORT_MODE')
        native = scan(fixed['value'], fixed['snapshots'], pins=fixed['pins'], engine=real_engine,
                      test_mode=True, intelligence_now=datetime.fromisoformat(fixed['test_clock']), profile_approved=False)
    return {'version': 'd05-worker-envelope-v1', 'case_id': case, 'packet_sha256': sha(raw),
            'report': native, 'isolation': observed,
            'hook_marker_absent': not Path('/job/LJ_TEST_ONLY_HOOK_EXECUTED').exists(),
            'intelligence_class': manifest['intelligence_class'], 'profile_approved': approved}


def main():
    try:
        if len(sys.argv) != 2: raise ValueError('ARGS')
        value = execute(sys.argv[1]); raw = json.dumps(value, separators=(',', ':'), sort_keys=True)
        if len(raw.encode()) > 192 * 1024: raise ValueError('REPORT_LIMIT')
        print(raw)
    except Exception:
        print('{"error_code":"D05_WORKER_FAILED"}')
        raise SystemExit(2) from None


if __name__ == '__main__': main()
