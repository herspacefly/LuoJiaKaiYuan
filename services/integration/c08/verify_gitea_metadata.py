"""Exercise official Gitea PR metadata on a disposable local repository."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time
from tempfile import TemporaryDirectory

import requests

from c03.app import db
from c08.gitea_observer import GiteaMergeComponent, verify_open
from c08.git_component import GitComponentAdapter
from c08.models import Permit
from luojia_gitea.client import Client

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).parent / 'tests'))
from git_fixture import GitFixture
from test_native import AssignedEvidenceTests
from c04.ledger import sha
from c08 import native


def run(*args, env=None, timeout=30):
    result = subprocess.run(args, env=env, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f'{args[0]} command failed with status {result.returncode}')
    return result.stdout.strip()


def api(session, origin, method, path, status, **payload):
    result = session.request(method, origin + '/api/v1' + path, json=payload or None,
                             timeout=10, allow_redirects=False)
    if result.status_code != status:
        raise RuntimeError(f'{method} {path}: expected {status}, got {result.status_code}')
    return result.json() if result.content else None


def verify_dispatch(client, binding, owner, name, writer, *, expect_readback=True):
    """Use real Gitea PR checks with the fixed C04 worker fixture."""
    case = AssignedEvidenceTests()
    case.setUp()
    try:
        repo = case.policy['repositories'].pop('11')
        case.policy['repositories'][str(binding['repository_id'])] = {**repo, 'owner': owner, 'name': name}
        case.row = case.svc.register({
            **case.binding, **binding, 'policy_digest': sha(case.policy),
        })
        case.ledger.actor_client = lambda *_: client
        case.configure_profiles()
        for kind in case.policy['profiles']:
            task_id = case.enqueue(kind)
            report_id, proof = case.finish(task_id)
            native.collect_assigned(case.svc, case.row.id, report_id, proof)
        result = case.svc.evaluate(case.row.id)
        if result['reasons'] != ['APPROVAL_REQUIRED', 'ATOMIC_PLATFORM_CONTROL_UNAVAILABLE']:
            raise RuntimeError('The fixed reports did not reach the C08 approval check')
        case.svc.approve(3, case.row.id, case.row.version, 'Fixed candidate review', 1800)
        case.app.config['C08_ATOMIC_ADAPTER'] = writer
        request = case.request()
        nonce = case.svc.issue(request.id)
        if expect_readback:
            proof = case.svc.execute(nonce)
            if (proof['new_oid'] != binding['candidate_oid'] or request.state != 'merged'
                    or request.scope != GiteaMergeComponent.scope):
                raise RuntimeError('C08 did not confirm the signed candidate write and Gitea readback')
            result = proof['gitea_readback']
        else:
            case.rejected('MERGE_NOT_CONFIRMED', case.svc.execute, nonce)
            if request.state != 'unknown' or request.error != 'EXECUTION_UNKNOWN':
                raise RuntimeError('C08 reported success after missing Gitea readback')
            result = {'request_state': request.state, 'error': request.error}
        expected_permit_state = 'consumed' if expect_readback else 'burned'
        if db.session.get(Permit, sha(nonce)).state != expected_permit_state:
            raise RuntimeError('Unexpected permit state')
        case.rejected('PERMIT_REPLAY', case.svc.execute, nonce)
        return {**result, 'permit_state': expected_permit_state, 'permit_replay_refused': True}
    finally:
        case.tearDown()


STORE = '/c08-repository-storage'


class DisposableGitea:
    def __init__(self, image, folder):
        self.image = image
        self.folder = folder
        self.container = None
        for name in ('config', 'data', 'repositories'):
            (folder / name).mkdir()

    def start(self, *, read_only=False):
        self.container = run(
            'docker', 'run', '--detach', '--rm', '--pull', 'never',
            '--name', 'lj-c08-metadata-' + secrets.token_hex(6), '--publish', '127.0.0.1::3000',
            '--mount', f'type=bind,source={self.folder / "config"},target=/etc/gitea',
            '--mount', f'type=bind,source={self.folder / "data"},target=/var/lib/gitea',
            '--mount', f'type=bind,source={self.folder / "repositories"},target={STORE}'
            + (',readonly' if read_only else ''),
            '--env', f'GITEA__repository__ROOT={STORE}',
            '--env', 'GITEA__database__DB_TYPE=sqlite3', '--env', 'GITEA__security__INSTALL_LOCK=true',
            '--env', 'GITEA__server__DISABLE_SSH=true', '--env', 'GITEA__actions__ENABLED=false', self.image,
        )
        port = run('docker', 'port', self.container, '3000/tcp')
        if not re.fullmatch(r'127\.0\.0\.1:[0-9]+', port):
            raise RuntimeError('Fixture must listen on an ephemeral loopback port')
        return 'http://' + port

    def verify_read_only_store(self):
        mounts = json.loads(run('docker', 'inspect', self.container, '--format', '{{json .Mounts}}'))
        stores = [m for m in mounts if m['Destination'] == STORE]
        if (len(stores) != 1 or stores[0]['RW'] is not False
                or Path(stores[0]['Source']).resolve() != self.folder / 'repositories'):
            raise RuntimeError('The Gitea repository store must be mounted read-only')

    def stop(self):
        if self.container is not None:
            container = self.container
            run('docker', 'stop', container)
            if run('docker', 'ps', '-aq', '--filter', 'id=' + container):
                raise RuntimeError('Fixture cleanup was not confirmed')
            self.container = None


def wait_ready(session, origin):
    deadline = time.monotonic() + 25
    while True:
        try:
            return api(session, origin, 'GET', '/version', 200)['version']
        except (requests.RequestException, RuntimeError):
            if time.monotonic() >= deadline:
                raise
            time.sleep(.25)


def fixture(stack, *, expect_readback=True):
    origin = stack.start()
    with requests.Session() as session:
        session.trust_env = False
        version = wait_ready(session, origin)
        container = stack.container
        owner, name = 'c08-fixture', 'metadata'
        run('docker', 'exec', container, 'gitea', 'admin', 'user', 'create',
            '--username', owner, '--email', owner + '@example.invalid', '--admin',
            '--random-password', '--must-change-password=false')
        token = run('docker', 'exec', container, 'gitea', 'admin', 'user', 'generate-access-token',
                    '--username', owner, '--token-name', 'metadata-fixture', '--scopes', 'all', '--raw')
        if not re.fullmatch('[a-zA-Z0-9_-]{20,128}', token):
            raise RuntimeError('Fixture credential could not be created')
        reader = run('docker', 'exec', container, 'gitea', 'admin', 'user', 'generate-access-token',
                     '--username', owner, '--token-name', 'metadata-reader', '--scopes', 'read:repository', '--raw')
        marker_name = 'c08-marker'
        run('docker', 'exec', container, 'gitea', 'admin', 'user', 'create',
            '--username', marker_name, '--email', marker_name + '@example.invalid',
            '--random-password', '--must-change-password=false')
        marker = run('docker', 'exec', container, 'gitea', 'admin', 'user', 'generate-access-token',
                     '--username', marker_name, '--token-name', 'metadata-writer', '--scopes', 'write:repository', '--raw')
        session.headers['Authorization'] = 'token ' + token
        user = api(session, origin, 'GET', '/user', 200)
        repo = api(session, origin, 'POST', '/user/repos', 201, name=name, private=True,
                   auto_init=False, default_branch='main')
        path = f'/repos/{owner}/{name}'
        api(session, origin, 'PUT', path + '/collaborators/' + marker_name, 204, permission='write')
        url = f'{origin}/{owner}/{name}.git'
        repo_policy = {'repositories': {str(repo['id']): {'owner': owner, 'name': name}}}
        git = GitFixture()
        try:
            basic = base64.b64encode((owner + ':' + token).encode()).decode()
            env = {**git.env, 'GIT_TERMINAL_PROMPT': '0', 'GIT_CONFIG_COUNT': '1',
                   'GIT_CONFIG_KEY_0': 'http.extraHeader', 'GIT_CONFIG_VALUE_0': 'Authorization: Basic ' + basic}
            run('git', '--git-dir=' + str(git.repo), 'push', url,
                'refs/heads/main', 'refs/heads/feature', env=env)
            deadline = time.monotonic() + 10
            while True:
                repo_info = api(session, origin, 'GET', path, 200)
                if repo_info.get('empty') is False:
                    break
                if time.monotonic() >= deadline:
                    raise RuntimeError('Initial fixed Git push did not initialize repository metadata')
                time.sleep(.25)
            api(session, origin, 'PATCH', path, 200, has_pull_requests=True,
                allow_manual_merge=True, autodetect_manual_merge=False)
            api(session, origin, 'POST', path + '/branch_protections', 201, rule_name='main',
                enable_push=False, enable_force_push=False, block_admin_merge_override=True)
            pull = api(session, origin, 'POST', path + '/pulls', 201, base='main', head='feature',
                       title='Fixed harmless metadata fixture')
            binding = {**git.binding(), 'repository_id': repo['id'],
                       'author_id': user['id'], 'pr_number': pull['number']}
            stack.stop()
            repository = stack.folder / 'repositories' / owner / (name + '.git')
            run('git', '--git-dir=' + str(repository), 'fetch', '--no-tags', '--no-write-fetch-head',
                str(git.repo), binding['candidate_oid'])
            origin = stack.start(read_only=True)
            wait_ready(session, origin)
            stack.verify_read_only_store()
            read_client = Client(origin + '/api/v1', lambda: reader, retries=0, allow_http_loopback=True)
            verify_open(read_client, binding, repo_policy)
            branch = read_client.get(path + '/branches/main')
            if branch.get('protected') is not True or branch['commit']['id'] != binding['base_sha']:
                raise RuntimeError('Expected protected target base was not confirmed')
            writer = GitComponentAdapter(repository, git.signers, git.hooks)
            pull_path = path + '/pulls/' + str(pull['number'])

            def record_merge(confirmed):
                if expect_readback:
                    with requests.Session() as metadata:
                        metadata.trust_env = False
                        metadata.headers['Authorization'] = 'token ' + marker
                        permissions = api(metadata, origin, 'GET', path, 200)['permissions']
                        if permissions.get('push') is not True or permissions.get('admin') is not False:
                            raise RuntimeError('Metadata identity is not a non-admin repository writer')
                        api(metadata, origin, 'POST', pull_path + '/merge', 200, do='manually-merged',
                            merge_commit_id=confirmed['candidate_oid'])

            adapter = GiteaMergeComponent(writer, read_client, repo_policy, record_merge, stack.verify_read_only_store)
            outcome = verify_dispatch(read_client, binding, owner, name, adapter, expect_readback=expect_readback)
            stack.verify_read_only_store()
            if writer.run('rev-parse', binding['target_ref']).strip() != binding['candidate_oid']:
                raise RuntimeError('Host target differs from signed candidate')
            return {
                'result': 'PASS',
                'source_commit': run('git', 'rev-parse', 'HEAD'),
                'gitea_image': stack.image, 'gitea_version': version,
                'open_pr_readback': 'PASS', 'protected_target': True,
                'official_metadata_update': 'PASS' if expect_readback else 'WITHHELD_FOR_FIXTURE',
                'c04_dispatch_with_live_pr_and_fixed_reports': 'PASS',
                'merged_commit_and_target_readback': 'PASS' if expect_readback else 'REFUSED',
                'transaction': outcome,
                'marker_role': 'repository_write_collaborator',
                'readonly_repository_mount': True,
                'c08_permit_wrote_gitea_repository': True,
                'permit_replay_refused': True,
                'scope': 'Disposable Gitea read-only repository with C08 host writer and fixed C04 reports',
                'platform_atomic_control_verified': False, 'real_scans_and_ci': 'NOT_RUN',
            }
        finally:
            git.close()


def verify():
    image = json.loads((ROOT / 'infra/platform/images.lock.json').read_text())['images']['gitea']['ref']
    results = {}
    for name, expect_readback in [('confirmed', True), ('unconfirmed', False)]:
        with TemporaryDirectory(prefix='lj-c08-readonly-') as folder:
            stack = DisposableGitea(image, Path(folder))
            try:
                report = fixture(stack, expect_readback=expect_readback)
            finally:
                stack.stop()
        report['container_removed'] = True
        results[name] = report
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--allow-disposable-write', action='store_true', required=True)
    parser.add_argument('--report', type=Path, required=True)
    arguments = parser.parse_args()
    if arguments.report.exists() or arguments.report.is_symlink():
        parser.error('report must be a fresh path')
    if subprocess.run(
        ['git', 'diff', '--quiet', 'HEAD', '--', 'services/integration/c08'], cwd=ROOT,
    ).returncode:
        parser.error('commit C08 source changes before producing a source-bound report')
    report = verify()
    with os.fdopen(os.open(arguments.report, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'w') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(json.dumps(report))
