"""Explicit operator command for approved PUBLIC metadata; no scanned input."""
import argparse
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile

from luojia_scanner.supply.common import loads, require
from luojia_scanner.supply.updater import OfficialHTTP, update


def operator_file(path):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
            and not info.st_mode & 0o022, 'UNPROTECTED_OPERATOR_ALLOWLIST')
    return loads(path.read_bytes())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--public-allowlist', type=Path, required=True)
    p.add_argument('--classifications', type=Path)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--allow-public-metadata-egress', action='store_true')
    p.add_argument('--use-operator-proxy', action='store_true')
    args = p.parse_args()
    if not args.allow_public_metadata_egress: p.error('explicit public metadata egress required')
    require(not args.output.exists(), 'DESTINATION_EXISTS')
    public = operator_file(args.public_allowlist)
    policy = operator_file(args.classifications) if args.classifications else {}
    require(type(policy) is dict and all(type(k) is str and k.startswith('MAL-')
            and v in ('malicious', 'research', 'unclassified') for k, v in policy.items()), 'INVALID_CLASSIFICATION_POLICY')
    transport = OfficialHTTP(use_operator_proxy=args.use_operator_proxy)
    result = update(public, transport, classifications=policy)
    result['upstream_responses'] = transport.responses
    result['https_transport'] = transport.proxy_mode
    result['classification_policy'] = policy
    # Keep source-specific licenses/attribution, never relabel OSV as Apache-2.0.
    result['data_licenses'] = {
        'GHSA': {'license': 'CC-BY-4.0', 'attribution': 'GitHub Advisory Database',
                 'source': 'https://github.com/github/advisory-database'},
        'PYSEC': {'license': 'CC-BY-4.0', 'attribution': 'PyPA Advisory Database',
                  'source': 'https://github.com/pypa/advisory-database'},
        'MAL': {'license': 'Apache-2.0', 'attribution': 'OpenSSF Malicious Packages contributors',
                'source': 'https://github.com/ossf/malicious-packages'}}
    for row in transport.responses:
        body = row['body']
        for advisory in body.get('vulns', []) if type(body) is dict else []:
            require(advisory['id'].split('-')[0] in result['data_licenses'], 'UNREVIEWED_DATA_LICENSE')
    stage = Path(tempfile.mkdtemp(prefix='.d05-intelligence-', dir=args.output.parent))
    try:
        for kind, value in result['snapshots'].items():
            (stage / (kind + '.json')).write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')
        (stage / 'provenance.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
        stage.rename(args.output)
    finally:
        if stage.exists(): shutil.rmtree(stage)
    print(json.dumps({'result': 'PASS', 'public_coordinates': len(public),
                      'pins': result['pins'], 'openssf_commit': result['openssf_commit']}))


if __name__ == '__main__': main()
