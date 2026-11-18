"""A tmpfs-backed, independently bootstrapped C08 integration database."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import secrets

import psycopg

from actions_suite import DOCKER, demo, wait_for

ROOT = Path(__file__).resolve().parents[3]


@contextmanager
def isolated_database(fixture, local):
    image = json.loads((ROOT / 'infra/platform/images.lock.json').read_bytes())['images']['postgres']['ref']
    name = fixture.name + '-postgres'
    port = demo.free_port()
    secret_dir = local / 'postgres-secrets'
    secret_dir.mkdir(mode=0o700)
    credentials = {key: secrets.token_hex(32) for key in
                   ('postgres_admin_password', 'integration_db_password', 'gitea_db_password')}
    mounts = []
    for key, value in credentials.items():
        path = secret_dir / key
        path.write_text(value)
        path.chmod(0o400)
        os.chown(path, 1000, 1000)
        mounts.extend(['-v', str(path) + ':/run/secrets/' + key + ':ro'])
    bootstrap = ROOT / 'infra/platform/postgres-init.sh'
    container = demo.command(DOCKER + [
        'create', '--name', name, '--label', 'org.luojia.c08.database=' + name,
        '--network', fixture.network_id, '-p', f'127.0.0.1:{port}:5432',
        '--user=1000:1000', '--read-only', '--cap-drop=ALL', '--security-opt=no-new-privileges:true',
        '--memory=512m', '--memory-swap=512m', '--pids-limit=96', '--restart=no',
        '--tmpfs', '/tmp:rw,nosuid,nodev,size=32m',
        '--tmpfs', '/var/run/postgresql:rw,nosuid,nodev,uid=1000,gid=1000,mode=0755,size=1m',
        '--tmpfs', '/var/lib/postgresql/data:rw,nosuid,nodev,uid=1000,gid=1000,mode=0700,size=128m',
        '--env', 'POSTGRES_USER=postgres', '--env', 'POSTGRES_DB=postgres',
        '--env', 'POSTGRES_PASSWORD_FILE=/run/secrets/postgres_admin_password',
        '--env', 'PGDATA=/var/lib/postgresql/data/pgdata',
        '-v', str(bootstrap) + ':/docker-entrypoint-initdb.d/10-roles.sh:ro', *mounts, image,
    ]).strip()
    if not re.fullmatch(r'[a-f0-9]{64}', container):
        raise ValueError('Invalid temporary database identity')
    password = credentials['integration_db_password']
    try:
        demo.command(DOCKER + ['start', container])

        def ready():
            try:
                with psycopg.connect(host='127.0.0.1', port=port, user='integration',
                                     password=password, dbname='integration', connect_timeout=2):
                    return True
            except psycopg.OperationalError:
                return False

        wait_for(ready, timeout=45)
        uri = f'postgresql+psycopg://integration:{password}@127.0.0.1:{port}/integration'
        yield uri, image
    finally:
        actual = json.loads(demo.command(DOCKER + ['inspect', container]))[0]
        if (actual['Id'] != container or actual['Name'] != '/' + name
                or actual['Config']['Labels'].get('org.luojia.c08.database') != name):
            raise ValueError('Unrecognized C08 database on cleanup')
        demo.command(DOCKER + ['rm', '-f', '-v', container])
        if demo.command(DOCKER + ['ps', '-aq', '--filter', 'id=' + container]).strip():
            raise ValueError('Temporary PostgreSQL container residue')
