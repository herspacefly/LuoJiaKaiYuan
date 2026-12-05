#!/usr/bin/env python3
"""Read service-owned Docker secrets, then permanently drop to uid/gid 1000."""
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote


def read_secret(environment, variable, file_variable):
    path = environment.get(file_variable, '')
    try:
        value = Path(path).read_text().strip()
    except (OSError, UnicodeError):
        raise SystemExit(f'missing required secret file: {file_variable}') from None
    if not value:
        raise SystemExit(f'empty required secret file: {file_variable}')
    environment[variable] = value


def main():
    os.umask(0o077)
    environment = os.environ.copy()
    for variable, file_variable in (
        ('OFFICE_SECRET_KEY', 'OFFICE_SECRET_KEY_FILE'),
        ('OFFICE_TOKEN_KEY', 'OFFICE_TOKEN_KEY_FILE'),
        ('OFFICE_DOCUMENT_JWT_SECRET', 'OFFICE_DOCUMENT_JWT_SECRET_FILE'),
        ('OFFICE_CLIENT_SECRET', 'OFFICE_CLIENT_SECRET_FILE'),
        ('OFFICE_DATABASE_PASSWORD', 'OFFICE_DATABASE_PASSWORD_FILE'),
    ):
        read_secret(environment, variable, file_variable)
    password = quote(environment.pop('OFFICE_DATABASE_PASSWORD'), safe='')
    environment['OFFICE_DATABASE_URL'] = (
        f'postgresql+psycopg://integration:{password}@postgres:5432/integration')

    if os.geteuid() == 0:
        os.setgroups([])
        os.setgid(1000)
        os.setuid(1000)
    session_dir = Path(environment['OFFICE_SESSION_DIR'])
    session_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    session_dir.chmod(0o700)

    if sys.argv[1:] == ['purge-expired']:
        command = [sys.executable, '-m', 'flask', '--app', 'office.app:create_app',
                   'purge-expired']
        os.execvpe(command[0], command, environment)
    if sys.argv[1:]:
        raise SystemExit('unsupported Office maintenance command')
    subprocess.run([sys.executable, '-m', 'flask', '--app', 'office.app:create_app',
                    'init-db'], env=environment, check=True)
    command = [sys.executable, '-m', 'gunicorn', '--bind', '0.0.0.0:8094',
               '--workers', '2', '--timeout', '180', '--access-logfile', '/dev/null',
               '--error-logfile', '-', 'office.app:create_app()']
    os.execvpe(command[0], command, environment)


if __name__ == '__main__':
    main()
