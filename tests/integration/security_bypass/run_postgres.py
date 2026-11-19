"""C08 identity checks on disposable real PostgreSQL, with explicit runtime doubles.

No Gitea, CI, scanner or gate job runs. Only the locked database image starts on
its own internal network; no caller-provided URL or credential is accepted.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from bootstrap import ROOT


CASES = (
    'test_D09_01_positive_assignment_uses_four_distinct_identities',
    'test_D09_16_reused_container_identity_cannot_satisfy_four_checks',
    'test_D09_30_reuse_discovered_after_issue_burns_permit',
)


def check_root(root):
    if (os.getuid() != 0 or root.parent != Path('/tmp')
            or not root.name.startswith('luojia-c08-native-')
            or root.is_symlink() or root.stat().st_uid != 0 or root.stat().st_mode & 0o077):
        raise ValueError('Fresh root-private source checkout required')
    if subprocess.check_output(['git', 'status', '--porcelain'], cwd=root).strip():
        raise ValueError('Clean committed source required')


def command(*args):
    return subprocess.check_output(['docker', '--host', 'unix:///var/run/docker.sock', *args], text=True, timeout=45).strip()


def verify(report_path):
    check_root(ROOT)
    import test_chain as chain
    import test_gate as gate
    from c03.app import db
    from sqlalchemy import event, text
    from verify_native_postgres import isolated_database
    from run_local import Result

    source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    names = subprocess.check_output(['git', 'ls-files', '-z', '--', 'services/integration', 'infra/platform',
                                    'infra/runner', 'tests/integration/security_bypass'], cwd=ROOT).decode().split('\0')[:-1]
    result = {'task_id': 'T-D09', 'kind': 'real_database_component', 'source_commit': source,
              'checked_at': datetime.now(timezone.utc).isoformat(), 'result': 'FAIL',
              'scope': 'Real PostgreSQL; synthetic identities/runtime/reports only; no real platform merge',
              'real_gate': 'NOT_RUN', 'cleanup': 'NOT_RUN', 'cases': [], 'query_executions': 0,
              'source_sha256': {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in names}}
    initial = command('ps', '-q').split()
    label = 'luojia-d09-pg-' + secrets.token_hex(6)
    network_id = None
    try:
        lock = json.loads((ROOT / 'infra/platform/images.lock.json').read_bytes())
        image = lock['images']['postgres']['ref']
        command('image', 'inspect', image)  # Cached official digest only; never pull.
        network_id = command('network', 'create', '--internal', '--label', 'org.luojia.d09.database=' + label, label)
        with tempfile.TemporaryDirectory(prefix='luojia-d09-pg-', dir='/tmp') as folder:
            with isolated_database(SimpleNamespace(name=label, network_id=network_id), Path(folder)) as (uri, pinned):
                original = gate.create_app
                create = lambda config: original({**config, 'SQLALCHEMY_DATABASE_URI': uri})

                class PostgresChecks(chain.ChainTests):
                    def setUp(self):
                        super().setUp()
                        def observed(conn, cursor, statement, parameters, context, many):
                            # JSON field names are bound parameters on PostgreSQL.
                            if 'c04_tasks.runtime' in statement and 'c04_tasks.id !=' in statement:
                                result['query_executions'] += 1
                                result['query_sha256'] = hashlib.sha256(statement.encode()).hexdigest()
                        event.listen(db.engine, 'before_cursor_execute', observed)
                        with db.engine.connect() as conn:
                            result['database'] = {'version': conn.execute(text('SHOW server_version')).scalar(),
                                'image': pinned, 'role': conn.execute(text('SELECT current_user')).scalar(),
                                'superuser': conn.execute(text('SELECT rolsuper FROM pg_roles WHERE rolname=current_user')).scalar()}

                    def tearDown(self):
                        try:
                            db.session.remove()
                            db.drop_all()  # Sole newly created integration DB, no external target accepted.
                        finally:
                            super().tearDown()

                with patch.object(gate, 'create_app', create):
                    suite = unittest.TestSuite(PostgresChecks(name) for name in CASES)
                    tested = unittest.TextTestRunner(stream=io.StringIO(), resultclass=Result).run(suite)
                result['cases'] = tested.rows
                result['result'] = 'PASS' if (tested.wasSuccessful() and not tested.skipped
                    and result['query_executions'] > 0 and result['database']['superuser'] is False) else 'FAIL'
        result['database_removed'] = True
    except Exception as error:
        # Connection strings and DB exception text can contain generated passwords.
        result.update(result='FAIL', error_type=type(error).__name__)
    finally:
        try:
            if network_id is not None:
                actual = json.loads(command('network', 'inspect', network_id))[0]
                if (actual['Name'] != label or actual['Labels'].get('org.luojia.d09.database') != label
                        or actual['Containers']):
                    raise ValueError('Unrecognized network or database residue')
                command('network', 'rm', network_id)
            result['original_containers_preserved'] = sorted(initial) == sorted(command('ps', '-q').split())
            residue = command('ps', '-aq', '--filter', 'label=org.luojia.c08.database=' + label)
            result['cleanup'] = 'PASS' if not residue and result['original_containers_preserved'] else 'FAIL'
        except Exception as error:
            result.update(cleanup='FAIL', cleanup_error_type=type(error).__name__)
        if result['cleanup'] != 'PASS':
            result['result'] = 'FAIL'
        with report_path.open('x') as stream:
            json.dump(result, stream, indent=2)
            stream.write('\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-disposable-write', required=True, action='store_true')
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    if args.report.exists() or args.report.is_symlink():
        parser.error('New report required')
    result = verify(args.report)
    print(json.dumps({k: result.get(k) for k in ('result', 'cleanup', 'query_executions', 'error_type')}))
    return 0 if result['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
