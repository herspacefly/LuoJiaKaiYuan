"""Operator refresh: approved public coordinates, existing gh authentication.

The connector cannot supply the exact HTTP status/raw bytes needed by the
updater receipts. gh supplies these without reading or exposing its credential.
No repository package, archive or script is downloaded or executed.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT / 'services/scanner'))
from luojia_scanner.supply.common import digest, loads, require, sha
from luojia_scanner.supply.updater import OfficialHTTP, GITHUB, OSV, update


class Transport(OfficialHTTP):
    def __call__(self, url, payload=None):
        if url == OSV:
            return super().__call__(url, payload)
        directory = re.fullmatch(re.escape(GITHUB) + r'contents/osv/(?:malicious|withdrawn|unmergable)/(?:npm|pypi)/[A-Za-z0-9._%-]+\?ref=[0-9a-f]{40}', url)
        require(payload is None and (directory or re.fullmatch(re.escape(GITHUB) + r'(?:commits/main|git/blobs/[0-9a-f]{40})', url)), 'UNAPPROVED_ORIGIN')
        left = self.deadline - time.monotonic()
        require(left > 0 and len(self.responses) < 96, 'UPDATER_LIMIT')
        response = subprocess.run(['gh', 'api', '--include', '--method', 'GET', url],
                                  capture_output=True, timeout=min(25, left))
        headers, separator, raw = response.stdout.replace(b'\r\n', b'\n').partition(b'\n\n')
        require(separator and len(raw) <= 32 * 1024**2, 'UPSTREAM_HTTP')
        status = int(headers.splitlines()[0].split()[1])
        if directory and status == 404:
            raw = b'null'
        else:
            require(status == 200 and response.returncode == 0, 'UPSTREAM_HTTP')
        value = loads(raw, 32 * 1024**2)
        self.received_bytes += len(raw)
        require(self.received_bytes <= 64 * 1024**2, 'UPDATER_LIMIT')
        receipt = {'url': url, 'request_digest': digest(payload), 'sha256': sha(raw),
                   'body_digest': digest(value), 'checked_at': datetime.now(timezone.utc).isoformat(),
                   'bytes': len(raw), 'status': status, 'transport': 'authenticated-official-gh-api'}
        self.responses.append({'receipt': receipt, 'body': value})
        return value, receipt


if __name__ == '__main__':
    destination = Path(sys.argv[1]).resolve()
    require(not destination.exists(), 'DESTINATION_EXISTS')
    public = loads((ROOT / 'services/scanner/demo/public-packages.json').read_bytes())
    policy = loads((ROOT / 'services/scanner/demo/public-classifications.json').read_bytes())
    transport = Transport(use_operator_proxy=True)
    result = update(public, transport, classifications=policy)
    result.update(upstream_responses=transport.responses, classification_policy=policy,
                  https_transport='OSV operator proxy; OpenSSF authenticated gh API',
                  data_licenses={
                      'GHSA': {'license': 'CC-BY-4.0', 'attribution': 'GitHub Advisory Database', 'source': 'https://github.com/github/advisory-database'},
                      'PYSEC': {'license': 'CC-BY-4.0', 'attribution': 'PyPA Advisory Database', 'source': 'https://github.com/pypa/advisory-database'},
                      'MAL': {'license': 'Apache-2.0', 'attribution': 'OpenSSF Malicious Packages contributors', 'source': 'https://github.com/ossf/malicious-packages'}})
    for row in transport.responses:
        body = row['body']
        for advisory in body.get('vulns', []) if isinstance(body, dict) else []:
            require(advisory['id'].split('-')[0] in result['data_licenses'], 'UNREVIEWED_DATA_LICENSE')
    stage = Path(tempfile.mkdtemp(prefix='.d09-official-', dir=destination.parent))
    for kind, value in result['snapshots'].items():
        (stage / (kind + '.json')).write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')
    (stage / 'provenance.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
    stage.rename(destination)
    print(json.dumps({'result': 'PASS', 'pins': result['pins'], 'openssf_commit': result['openssf_commit']}))
