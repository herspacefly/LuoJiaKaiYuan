"""Temporary ordinary-account acceptance fixtures; never run repository code.

Run only inside the isolated worker image, with a dedicated 0600 receipt. All
new repositories belong to that generated account. No existing user refs change.
"""
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request

sys.path.insert(0, '/app')
from services.repository_import import import_repository


def main():
    receipt = json.loads(Path('/tmp/deployment-receipt.json').read_text())
    actor, token, origin, source = [receipt[k] for k in ('username', 'platform_token', 'origin', 'source_url')]
    if not re.fullmatch(r'deploy-sync-20261128-[0-9a-f]{6}', actor):
        raise RuntimeError('Dedicated acceptance account required')
    context = ssl.create_default_context(cafile='/tmp/luojia-ca.pem')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPSHandler(context=context))
    checks = []
    setup_token = receipt['setup_token']  # Only native account/repository setup, never the sync worker credential.

    def api(method, path, body=None):
        request = urllib.request.Request(origin + '/api/v1' + path,
            data=None if body is None else json.dumps(body).encode(), method=method,
            headers={'Authorization': 'token ' + setup_token, 'Content-Type': 'application/json'})
        with opener.open(request, timeout=300) as response:
            return json.load(response)

    def check(name, condition):
        checks.append({'id': name, 'result': 'PASS' if condition else 'FAIL'})
        Path('/tmp/deployment-seed-progress.json').write_text(json.dumps(checks))
        if not condition:
            raise RuntimeError('acceptance check failed: ' + name)

    profile = api('GET', '/user')
    check('dedicated-ordinary-user', profile['login'] == actor and not profile['is_admin'])
    created = api('POST', '/user/repos', {'name': 'import-core-check', 'private': True, 'auto_init': False})
    result = import_repository(source, 'public-source-no-auth-needed', actor + '/import-core-check',
        platform_url=origin, target_username=actor, target_token=token,
        ca_file='/tmp/luojia-ca.pem', work_root='/var/lib/luojia-sync/work', timeout=300)
    check('pr47-real-github-public-import', result['ok'])

    with tempfile.TemporaryDirectory(prefix='deployment-fixture-', dir='/var/lib/luojia-sync/work') as directory:
        root = Path(directory)
        home = root / 'home'; home.mkdir(mode=0o700)
        mirror = root / 'source.git'
        environment = {'PATH': os.defpath, 'HOME': str(home), 'LC_ALL': 'C',
            'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_TERMINAL_PROMPT': '0',
            'GIT_ASKPASS': '/app/services/repository_import/askpass.py'}
        flags = ['-c', 'credential.helper=', '-c', 'core.hooksPath=/dev/null',
                 '-c', 'protocol.allow=never', '-c', 'protocol.https.allow=always',
                 '-c', 'http.followRedirects=false', '-c', 'http.sslVerify=true',
                 '-c', 'http.sslCAInfo=/tmp/luojia-ca.pem', '-c', 'fetch.fsckObjects=true',
                 '-c', 'user.name=Deployment acceptance', '-c', 'user.email=acceptance@example.invalid']

        def git(args, *, auth=False, data=None, local=True):
            env = dict(environment, LJ_GIT_USERNAME=actor if auth else '', LJ_GIT_TOKEN=token if auth else '')
            command = ['git', *flags, *(['--git-dir=' + str(mirror)] if local else []), *args]
            process = subprocess.run(command, input=data, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
            if process.returncode:
                raise RuntimeError('acceptance Git command failed')
            return process.stdout.decode().strip()

        git(['clone', '--bare', '--quiet', '--single-branch', '--no-tags', '--', source, str(mirror)], local=False)
        git(['fsck', '--full', '--strict'])
        latest = git(['rev-parse', 'HEAD'])
        older = git(['rev-parse', 'HEAD^'])
        changed_paths = git(['diff-tree', '--no-commit-id', '--name-only', '-r', '-z', older, latest]).split('\x00')
        conflict_path = next(path for path in changed_paths if path and
            '\n' not in path and git(['ls-tree', latest, '--', path]).startswith(('100644 blob ', '100755 blob ')))
        fixtures = {}
        for kind in ['clean', 'conflict']:
            name = 'sync-' + kind + '-check'
            repo = api('POST', '/repos/migrate', {'clone_addr': source, 'repo_name': name,
                'repo_owner': actor, 'private': True, 'service': 'git', 'mirror': False, 'lfs': False})
            check('native-migration-provenance-' + kind, repo.get('original_url', '').removesuffix('.git') == source.removesuffix('.git'))
            target = origin + '/' + actor + '/' + name + '.git'
            branch = 'acceptance-sync'
            git(['read-tree', older])
            blob = git(['hash-object', '-w', '--stdin'], data=b'deployment acceptance platform change\n')
            path = 'deployment-local.txt' if kind == 'clean' else conflict_path
            git(['update-index', '--add', '--cacheinfo', '100644,' + blob + ',' + path])
            tree = git(['write-tree'])
            commit = git(['commit-tree', tree, '-p', older], data=b'Isolated deployment acceptance\n')
            git(['push', '--porcelain', '--force-with-lease=refs/heads/' + branch + ':', target, commit + ':refs/heads/' + branch], auth=True)
            api('PATCH', '/repos/' + actor + '/' + name, {'default_branch': branch})
            actual = api('GET', '/repos/' + actor + '/' + name)
            check('target-branch-ready-' + kind, actual['default_branch'] == branch and not actual['empty'])
            fixtures[kind] = {'id': repo['id'], 'name': name, 'branch': branch, 'before': commit}
        receipt['fixtures'] = fixtures
        receipt['source_head'] = latest
        Path('/tmp/deployment-receipt.json').write_text(json.dumps(receipt))
    check('temporary-mirrors-cleaned', not root.exists())
    print(json.dumps({'result': 'PASS', 'checks': checks, 'source_head': latest,
        'fixtures': fixtures, 'scope': 'real GitHub public source, native API and installed PR47; not private PAT validation'}))


if __name__ == '__main__':
    main()
