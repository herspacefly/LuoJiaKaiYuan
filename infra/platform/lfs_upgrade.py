#!/usr/bin/env python3
"""Prepare, but never deploy, a minimal Gitea LFS configuration upgrade.

The source app.ini is read-only.  The command creates a new private directory
containing the original configuration, the rendered candidate and one new LFS
JWT secret.  It does not contact Docker, Gitea or the production server.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import secrets

from repository_onboarding import private_read, render


SETTINGS = {
    'server': {
        'LFS_START_SERVER': 'true',
        'LFS_ALLOW_PURE_SSH': 'false',
        'LFS_JWT_SECRET_URI': 'file:/run/secrets/lfs_jwt_secret',
        'LFS_MAX_FILE_SIZE': '100000000',
    },
    'lfs': {
        'STORAGE_TYPE': 'local',
        'PATH': '/var/lib/gitea/data/lfs',
    },
    'repository.upload': {
        'ENABLED': 'true',
        'FILE_MAX_SIZE': '100',
        'MAX_FILES': '1',
    },
}


def private_write(path, contents):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    mode = 'wb' if isinstance(contents, bytes) else 'w'
    with os.fdopen(fd, mode) as stream:
        stream.write(contents)


def prepare(source, output):
    original = private_read(source)
    candidate = render(original, SETTINGS)
    output.mkdir(mode=0o700)
    private_write(output / 'app.ini.before', original)
    private_write(output / 'app.ini', candidate)
    secret = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b'=') + b'\n'
    private_write(output / 'lfs_jwt_secret', secret)
    receipt = {
        'status': 'PREPARED_NOT_DEPLOYED',
        'source_unchanged': True,
        'configuration': str(output / 'app.ini'),
        'backup': str(output / 'app.ini.before'),
        'secret_file': str(output / 'lfs_jwt_secret'),
        'lfs_path': '/var/lib/gitea/data/lfs',
        'max_file_bytes': 100_000_000,
    }
    private_write(output / 'receipt.json', json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True,
                        help='existing private app.ini; must be owned by current user or root and mode 0600')
    parser.add_argument('--output', type=Path, required=True,
                        help='new private directory; must not already exist')
    args = parser.parse_args(argv)
    try:
        receipt = prepare(args.config.resolve(), args.output.resolve())
    except (OSError, ValueError) as error:
        print(json.dumps({'status': 'REFUSED', 'reason': type(error).__name__}))
        return 2
    print(json.dumps(receipt, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
