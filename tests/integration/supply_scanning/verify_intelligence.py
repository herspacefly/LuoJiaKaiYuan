"""Replay official metadata provenance/matching; no repository parser/tool call.

Requires a fresh output directory from the explicitly authorized updater CLI.
Does not attest worker isolation or any real repository's dependency graph.
"""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from luojia_scanner.objects import Rejected
from luojia_scanner.supply.common import digest, require
from luojia_scanner.supply.dependencies import Inventory
from luojia_scanner.supply.intelligence import identity, match, snapshot


def verify(folder):
    provenance = json.loads((folder / 'provenance.json').read_bytes())
    stamp = datetime.now(timezone.utc)
    for response in provenance['upstream_responses']:
        require(digest(response['body']) == response['receipt']['body_digest'], 'PROVENANCE_DRIFT')
    deps = [identity(d) for d in provenance['public_dependencies']]
    checks, snapshots = [], {}
    for kind, value in provenance['snapshots'].items():
        require(value == json.loads((folder / (kind + '.json')).read_bytes()), 'INTELLIGENCE_INTEGRITY')
        snapshots[kind] = snapshot(value, kind, trusted_pin=provenance['pins'][kind], source_verified=True, now=stamp)
        # No timestamp copying or refreshed file mtime can extend the 48h window.
        try:
            snapshot(value, kind, trusted_pin=provenance['pins'][kind], source_verified=True,
                     now=datetime.fromisoformat(value['source_checked_at']) + timedelta(hours=48))
        except Rejected: pass
        else: raise AssertionError('stale official snapshot accepted')
    for dep in deps:
        inv = Inventory((dep,), (), (), ())
        found = {k: match(inv, snap) for k, snap in snapshots.items()}
        if dep.name == 'minimist' and dep.version == '0.0.8':
            require(any(x['disposition'] == 'block' for x in found['vulnerability']), 'EXPECTED_VULNERABILITY_MISSING')
        elif dep.name == 'flatmap-stream':
            require(any(x['disposition'] == 'block' for x in found['malicious_package']), 'EXPECTED_MALICIOUS_RECORD_MISSING')
        else:
            require(not any(found.values()), 'EXPECTED_NEGATIVE_CHANGED_REQUIRES_REVIEW')
        checks.append({'dependency': dep.as_dict(), 'findings': found})
    return {'task_id': 'T-D05', 'kind': 'live_official_metadata_and_offline_exact_match', 'result': 'PASS',
            'checked_at': stamp.isoformat(), 'pins': provenance['pins'],
            'openssf_commit': provenance['openssf_commit'], 'public_coordinates': checks,
            'stale_at_48h': 'REJECTED', 'repository_parser': 'NOT_INVOKED',
            'scope': 'four approved public coordinates only; source authenticity via HTTPS, no publisher signature claim',
            'authorization': 'NOT_A_PERMIT'}


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('folder', type=Path); p.add_argument('--report', type=Path, required=True)
    args = p.parse_args()
    value = verify(args.folder)
    args.report.write_text(json.dumps(value, indent=2) + '\n')
    print('T-D05 official metadata and exact matching: ' + value['result'])
