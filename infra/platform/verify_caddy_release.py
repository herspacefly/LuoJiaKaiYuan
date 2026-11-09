#!/usr/bin/env python3
"""Verify public Caddy release signing identity and match the deployed binary."""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import urllib.request

import manage

IDENTITY = 'https://github.com/caddyserver/caddy/.github/workflows/release.yml@refs/tags/v2.11.9'
ISSUER = 'https://token.actions.githubusercontent.com'
BASE = 'https://github.com/caddyserver/caddy/releases/download/v2.11.9/'


def verify_args(tool, bundle, artifact, identity=IDENTITY):
    return [str(tool), 'verify-blob', '--timeout', '45s', '--bundle', str(bundle),
            '--certificate-identity', identity, '--certificate-oidc-issuer', ISSUER, str(artifact)]


def require_rejection(result, kind):
    text = result.stderr.lower()
    expected = ('failed to verify certificate identity' in text and 'no matching certificateidentity' in text
                if kind == 'identity' else 'invalid signature' in text)
    if result.returncode == 0 or not expected:
        raise manage.Refused('expected signature-policy rejection not established; transport/tool errors cannot count as rejection')


def verify(install_tool=False):
    manage.settings()
    work = manage.LOCAL / 'caddy-signature'
    if work.exists() or work.is_symlink():
        manage.secure_path(work, True)
    else:
        work.mkdir(mode=0o700)
    lock = json.loads((manage.ROOT / 'tools.lock.json').read_text())
    tool = manage.LOCAL / 'tools/cosign'
    expected = lock['cosign']['binary_sha256']
    if not tool.exists() and install_tool:
        url = 'https://github.com/sigstore/cosign/releases/download/v3.1.4/cosign-linux-amd64'
        if lock['cosign']['asset_url'] != url or tool.parent.is_symlink():
            raise manage.Refused('unreviewed Cosign tool source/directory')
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read(160 * 1024**2 + 1)
        if len(data) > 160 * 1024**2 or hashlib.sha256(data).hexdigest() != expected:
            raise manage.Refused('Cosign release asset hash/size mismatch')
        fd = os.open(tool, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o700)
        with os.fdopen(fd, 'wb') as output:
            output.write(data)
    if tool.is_symlink() or hashlib.sha256(tool.read_bytes()).hexdigest() != expected:
        raise manage.Refused('Cosign tool differs from reviewed asset digest')
    names = ['caddy_2.11.9_linux_amd64.tar.gz', 'caddy_2.11.9_linux_amd64.tar.gz.sig', 'caddy_2.11.9_linux_amd64.pem']
    materials = []
    for name in names:
        path = work / name
        if path.is_symlink():
            raise manage.Refused('release material cannot be symlink')
        if not path.exists():
            with urllib.request.urlopen(BASE + name, timeout=45) as response:
                content = response.read(64 * 1024**2 + 1)
            if len(content) > 64 * 1024**2:
                raise manage.Refused('public release material exceeds bounded size')
            manage.private_file(path, '')
            path.write_bytes(content)
        materials.append({'url': BASE + name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    archive, signature, certificate = [work / name for name in names]
    archive_bytes = archive.read_bytes()
    if hashlib.sha512(archive_bytes).hexdigest() != lock['caddy_native']['archive_sha512']:
        raise manage.Refused('Caddy archive differs from reviewed official release checksum')
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode='r:gz') as bundle_archive:
        member = bundle_archive.getmember('caddy')
        if not member.isfile() or member.size > 100 * 1024**2:
            raise manage.Refused('unexpected release binary archive member')
        release_binary_hash = hashlib.sha256(bundle_archive.extractfile(member).read()).hexdigest()
    deployed = work / 'deployed-caddy'
    result = manage.compose(['cp', 'caddy:/usr/bin/caddy', str(deployed)])
    if result.returncode or hashlib.sha256(deployed.read_bytes()).hexdigest() != release_binary_hash:
        raise manage.Refused('deployed Caddy binary does not match release archive')
    bundle = work / 'release.sigstore.json'
    create_command = [str(tool), 'bundle', 'create', '--timeout', '45s', '--artifact', str(archive),
                      '--certificate', str(certificate), '--signature', str(signature), '--out', str(bundle)]
    created = manage.run(create_command, timeout=60)
    if created.returncode:
        (work / 'bundle-create-diagnostic.txt').write_text(created.stderr)
        raise manage.Refused('cannot obtain transparency-log-backed release bundle; diagnostic retained locally')
    command = verify_args(tool, bundle, archive)
    verified = manage.run(command, timeout=60)
    if verified.returncode:
        (work / 'verify-diagnostic.txt').write_text(verified.stderr)
        raise manage.Refused('Caddy publisher identity/issuer/log verification failed; no insecure bypass')
    wrong_identity = manage.run(verify_args(tool, bundle, archive, IDENTITY.replace('caddyserver/caddy/', 'unrelated/publisher/')), timeout=60)
    require_rejection(wrong_identity, 'identity')
    tampered = work / 'tampered.bin'
    manage.private_file(tampered, 'deliberately changed public artifact')
    tampered_result = manage.run(verify_args(tool, bundle, tampered), timeout=60)
    tampered.unlink()
    require_rejection(tampered_result, 'signature')
    return {'kind': 'caddy_release_binary_signature', 'checked_at': datetime.now(timezone.utc).isoformat(),
            'result': 'PASS', 'expected_identity': IDENTITY, 'expected_oidc_issuer': ISSUER,
            'input_sha256': {name: hashlib.sha256((manage.ROOT / name).read_bytes()).hexdigest()
                              for name in ('tools.lock.json', 'verify_caddy_release.py')},
            'release_binary_sha256': release_binary_hash, 'deployed_binary_matches': True,
            'materials': materials, 'checks': ['verified publisher identity/issuer with transparency-log inclusion',
                'wrong publisher identity rejected', 'tampered archive rejected'],
            'limits': ['Only Caddy application binary is covered, not the whole OCI image or its OS layers',
                       'No private signing key used, no new log entry or release published',
                       'Official image publisher signatures and independent adoption review remain separate']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--install-tool', action='store_true')
    args = parser.parse_args()
    try:
        report = verify(args.install_tool)
    except (manage.Refused, OSError, ValueError, KeyError, tarfile.TarError) as error:
        report = {'kind': 'caddy_release_binary_signature', 'result': 'BLOCKED',
                  'reason': str(error) if isinstance(error, manage.Refused) else type(error).__name__}
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
