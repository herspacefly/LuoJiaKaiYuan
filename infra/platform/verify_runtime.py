#!/usr/bin/env python3
"""Opt-in controlled deployment probe; synthetic data only, no uploaded code."""
import json
import argparse
import secrets
import sys
from pathlib import Path
# Load the operator from this file location, independent of the working directory.
import importlib.util
spec = importlib.util.spec_from_file_location('b02_operator', Path(__file__).with_name('manage.py'))
operator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(operator)


def db(sql, role='postgres', database='postgres', expect=True):
    if role not in ('postgres', 'gitea', 'integration') or database not in ('postgres', 'gitea', 'integration'):
        raise operator.Refused('invalid fixed probe database/role')
    if role == 'postgres':
        command = ['exec', '-T', 'postgres', 'psql', '-U', role, '-d', database, '-XAt', '-v', 'ON_ERROR_STOP=1']
    else:
        # Fixed operator-authored shell, never interpolate content from a repository.
        script = 'export PGPASSWORD="$(cat /run/secrets/' + role + '_db_password)"; exec psql -h 127.0.0.1 -U ' + role + ' -d ' + database + ' -XAt -v ON_ERROR_STOP=1'
        command = ['exec', '-T', 'postgres', 'sh', '-ec', script]
    result = operator.compose(command, input=sql, timeout=30)
    if (result.returncode == 0) != expect:
        raise operator.Refused('DB probe outcome mismatch (SQL/credentials/output withheld)')
    return result.stdout.strip()


def main(report_path=None):
    report = {'kind': 'deployment', 'result': 'BLOCKED', 'checks': [], 'limitations': [
        'SSH intentionally disabled; authenticated Git SSH success NOT_RUN',
        'No scanner/CI/isolation/recovery acceptance or human independent review',
        'Tests only own synthetic rows/files; not a B06 backup/blank restore test']}
    marker = 'b02_' + secrets.token_hex(12)
    created_db = False
    created_file = False
    try:
        operator.require_engine()
        operator.verify()
        report['checks'].append('HTTPS version/health, certificate and closed ingress')
        roles = db("SELECT rolname || ':' || rolsuper || ':' || rolcreatedb || ':' || rolcreaterole FROM pg_roles WHERE rolname IN ('gitea','integration') ORDER BY rolname;")
        if roles.splitlines() != ['gitea:false:false:false', 'integration:false:false:false']:
            raise operator.Refused('service roles have incorrect privileges')
        for role in ('gitea', 'integration'):
            if db('SELECT current_user;', role, role) != role:
                raise operator.Refused('service DB authentication failed')
        db('SELECT 1;', 'gitea', 'integration', expect=False)
        db('SELECT 1;', 'integration', 'gitea', expect=False)
        bad = operator.compose(['exec', '-T', 'postgres', 'sh', '-ec',
                                'PGPASSWORD=deliberately_wrong psql -h 127.0.0.1 -U gitea -d gitea -c "SELECT 1"'], timeout=30)
        if bad.returncode == 0:
            raise operator.Refused('bad DB password accepted')
        report['checks'].append('independent least-privilege DB identities, cross-DB and wrong-password rejection')
        # Unique table prevents collisions with C migrations or user records.
        created_db = True
        db('BEGIN; CREATE TABLE ' + marker + '(value text NOT NULL); INSERT INTO ' + marker + " VALUES ('" + marker + "'); COMMIT;", 'integration', 'integration')
        created_file = True
        result = operator.compose(['exec', '-T', 'gitea', 'sh', '-ec',
                                  'umask 077; printf %s ' + marker + ' > /var/lib/gitea/' + marker])
        if result.returncode:
            raise operator.Refused('Gitea volume synthetic marker write failed')
        operator.successful(['down', '--timeout', '30'])
        operator.successful(['up', '-d', '--wait', '--wait-timeout', '180'], timeout=240)
        operator.verify()
        if db('SELECT value FROM ' + marker + ';', 'integration', 'integration') != marker:
            raise operator.Refused('DB marker lost across down/up')
        result = operator.compose(['exec', '-T', 'gitea', 'cat', '/var/lib/gitea/' + marker])
        if result.returncode or result.stdout != marker:
            raise operator.Refused('Gitea marker lost across down/up')
        report['checks'].append('own synthetic DB row and Gitea volume marker preserved across down/up')
        report['result'] = 'PASS'
    except (operator.Refused, ValueError, OSError, operator.configparser.Error) as e:
        report['reason'] = str(e) if isinstance(e, operator.Refused) else type(e).__name__
    finally:
        if created_db:
            try:
                db('DROP TABLE IF EXISTS ' + marker + ';', 'integration', 'integration')
            except (operator.Refused, OSError, ValueError, operator.configparser.Error):
                report['result'] = 'FAIL'
                report['cleanup'] = 'own synthetic DB table retained: ' + marker
        if created_file:
            try:
                result = operator.compose(['exec', '-T', 'gitea', 'rm', '-f', '/var/lib/gitea/' + marker])
                if result.returncode:
                    raise operator.Refused('marker cleanup failed')
            except (operator.Refused, OSError, ValueError, operator.configparser.Error):
                report['result'] = 'FAIL'
                report['cleanup_file'] = '/var/lib/gitea/' + marker
    if report_path:
        Path(report_path).write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    sys.exit(main(parser.parse_args().report))
