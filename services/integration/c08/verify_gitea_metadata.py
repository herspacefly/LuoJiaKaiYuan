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

import requests

from c08.gitea_observer import verify_merged, verify_open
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


def verify_dispatch(client, binding, owner, name):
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
    finally:
        case.tearDown()


def fixture(container, image):
    port = run('docker', 'port', container, '3000/tcp')
    if not re.fullmatch(r'127\.0\.0\.1:[0-9]+', port):
        raise RuntimeError('Fixture must listen on an ephemeral loopback port')
    origin = 'http://' + port
    with requests.Session() as session:
        session.trust_env = False
        deadline = time.monotonic() + 25
        while True:
            try:
                version = api(session, origin, 'GET', '/version', 200)['version']
                break
            except (requests.RequestException, RuntimeError):
                if time.monotonic() >= deadline:
                    raise
                time.sleep(.25)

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
        session.headers['Authorization'] = 'token ' + token
        user = api(session, origin, 'GET', '/user', 200)
        repo = api(session, origin, 'POST', '/user/repos', 201, name=name, private=True,
                   auto_init=False, default_branch='main')
        path = f'/repos/{owner}/{name}'
        url = f'{origin}/{owner}/{name}.git'
        repo_policy = {'repositories': {str(repo['id']): {'owner': owner, 'name': name}}}
        read_client = Client(origin + '/api/v1', lambda: reader, retries=0, allow_http_loopback=True)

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
            pull = api(session, origin, 'POST', path + '/pulls', 201, base='main', head='feature',
                       title='Fixed harmless metadata fixture')
            binding = {**git.binding(), 'repository_id': repo['id'],
                       'author_id': user['id'], 'pr_number': pull['number']}
            verify_open(read_client, binding, repo_policy)
            verify_dispatch(read_client, binding, owner, name)

            git.adapter.commit(binding, lambda: None)
            run('git', '--git-dir=' + str(git.repo), 'push', url, 'refs/heads/main', env=env)
            pull_path = path + '/pulls/' + str(pull['number'])
            api(session, origin, 'POST', pull_path + '/merge', 200,
                do='manually-merged', merge_commit_id=binding['candidate_oid'])
            verify_merged(read_client, binding, repo_policy)
            return {
                'result': 'PASS',
                'source_commit': run('git', 'rev-parse', 'HEAD'),
                'gitea_image': image, 'gitea_version': version,
                'open_pr_readback': 'PASS', 'official_metadata_update': 'PASS',
                'c04_dispatch_with_live_pr_and_fixed_reports': 'PASS',
                'merged_commit_and_target_readback': 'PASS',
                'scope': 'Disposable Gitea PR with C04 fixture worker and reports, plus signed Git metadata readback',
                'platform_atomic_control_verified': False, 'real_scans_and_ci': 'NOT_RUN',
            }
        finally:
            git.close()


def verify():
    image = json.loads((ROOT / 'infra/platform/images.lock.json').read_text())['images']['gitea']['ref']
    container = run(
        'docker', 'run', '--detach', '--rm', '--pull', 'never',
        '--name', 'lj-c08-metadata-' + secrets.token_hex(6), '--publish', '127.0.0.1::3000',
        '--env', 'GITEA__database__DB_TYPE=sqlite3', '--env', 'GITEA__security__INSTALL_LOCK=true',
        '--env', 'GITEA__server__DISABLE_SSH=true', '--env', 'GITEA__actions__ENABLED=false', image,
    )
    try:
        report = fixture(container, image)
    finally:
        run('docker', 'stop', container)
    report['container_removed'] = not run('docker', 'ps', '-aq', '--filter', 'id=' + container)
    if not report['container_removed']:
        raise RuntimeError('Fixture cleanup was not confirmed')
    return report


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
