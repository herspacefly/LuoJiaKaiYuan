"""Run real B05, D08, and D05 on one disposable, signed, fixed Gitea PR."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / 'infra/runner'), str(ROOT / 'services/scanner')]
import actions_suite as ci
from luojia_scanner.objects import VERSION as D08_VERSION, Budget, plan
from luojia_scanner.supply.common import digest, sha
from luojia_scanner.supply.input import packet

D05 = Path('/opt/luojia/d05-f4ea092/services/scanner/demo/.local')
C04_PYTHON = D05 / 'c04-venv/bin/python'
D08 = ROOT / 'infra/scanner'
GITLEAKS = Path('/opt/luojia/d08-18051ca/infra/scanner/.local/context/tool/gitleaks')
RUNNER = Path('/opt/luojia/b05-demo/.local/gitea-runner-6.0.0')
DEMO = ROOT / 'services/scanner/demo'
REF = re.compile(r'[0-9a-f]{40}')


def git(repo, *args, input_bytes=None):
    return subprocess.run([
        '/usr/bin/git', '-c', 'safe.directory=' + str(repo),
        '-c', 'core.hooksPath=/dev/null', '-C', str(repo), *args,
    ], input=input_bytes, stdin=subprocess.DEVNULL if input_bytes is None else None,
        stdout=subprocess.PIPE, check=True, timeout=15).stdout


def oid(repo, ref):
    value = git(repo, 'rev-parse', '--verify', ref).decode().strip()
    if not REF.fullmatch(value):
        raise ValueError('Invalid fixed fixture object identifier')
    return value


def copy_objects(source, destination, revision_set):
    pack = git(source, 'pack-objects', '--stdout', '--revs',
               input_bytes=('\n'.join(revision_set) + '\n').encode('ascii'))
    if len(pack) > 1024 * 1024:
        raise ValueError('Fixed fixture pack exceeds the copy budget')
    git(destination, 'unpack-objects', '-q', input_bytes=pack)


def tree(repo, commit):
    rows = []
    declarations = {}
    for record in git(repo, 'ls-tree', '-rz', commit).split(b'\0')[:-1]:
        fields, raw_path = record.split(b'\t', 1)
        mode, kind, blob = fields.decode().split()
        name = raw_path.decode('utf-8')
        if kind != 'blob' or mode not in ('100644', '100755') or not REF.fullmatch(blob):
            raise ValueError('Unexpected fixed fixture file type')
        size = int(git(repo, 'cat-file', '-s', blob))
        if size > 1024 * 1024:
            raise ValueError('Fixed fixture file exceeds scanner budget')
        raw = git(repo, 'cat-file', 'blob', blob)
        rows.append({'path': name, 'mode': mode, 'oid': blob, 'data': base64.b64encode(raw).decode()})
        if name == 'requirements.txt':
            if raw != b'packaging==25.0\n':
                raise ValueError('Unexpected public fixture lockfile')
            declarations[name] = {'complete': True, 'source': 'https://pypi.org', 'environment': 'linux-cp312',
                                  'manifest_sha256': sha(raw), 'direct': ['packaging']}
    return {'tree_oid': oid(repo, commit + '^{tree}'), 'files': rows, 'declarations': declarations}


def signed_head(fixture, repo, local, base):
    checkout = local / 'fixed-candidate'
    checkout.mkdir(mode=0o700)
    git(checkout, 'init', '-q')
    copy_objects(repo, checkout, [base])
    git(checkout, 'checkout', '--detach', '--quiet', base)
    (checkout / 'requirements.txt').write_bytes(b'packaging==25.0\n')
    (checkout / 'pr-data.txt').write_bytes(b'C08 reviewed harmless candidate\n')
    git(checkout, 'add', '--', 'requirements.txt', 'pr-data.txt')
    signing = local / 'signing'
    signing.mkdir(mode=0o700)
    # Use the locked Gitea image's OpenSSH implementation. The host's
    # OpenSSH 8.0 cannot create or verify Git SSH signatures.
    ci.demo.command(ci.DOCKER + [
        'run', '--rm', '--pull=never', '--network=none', '--user=0:0', '--read-only',
        '--cap-drop=ALL', '--security-opt=no-new-privileges:true', '--memory=128m',
        '--memory-swap=128m', '--pids-limit=32', '--tmpfs', '/tmp:rw,nosuid,nodev,size=16m',
        '--env', 'TMPDIR=/tmp',
        '-v', str(checkout) + ':/candidate', '-v', str(signing) + ':/signing', '-w', '/candidate',
        '--entrypoint', '/bin/sh', fixture.image, '-ec', """
umask 077
ssh-keygen -q -t ed25519 -N '' -f /signing/key
{ printf 'c08-fixed-fixture '; cat /signing/key.pub; } > /signing/allowed
git -c core.hooksPath=/dev/null -c 'user.name=C08 fixed fixture' -c user.email=c08@example.invalid \
    -c gpg.format=ssh -c user.signingkey=/signing/key commit -qS -m 'C08 signed harmless candidate'
git -c gpg.format=ssh -c gpg.ssh.allowedSignersFile=/signing/allowed verify-commit HEAD
""",
    ], timeout=30)
    head = oid(checkout, 'HEAD')
    # Transfer only the immutable objects. Let Gitea create the branch and PR
    # normally so that the native Actions event comes from the platform.
    copy_objects(checkout, repo, [head, '^' + base])
    for folder in (repo / 'objects').iterdir():
        if folder.is_dir() and re.fullmatch('[a-f0-9]{2}', folder.name):
            os.chown(folder, 1000, 1000)
            for blob in folder.iterdir():
                os.chown(blob, 1000, 1000)
    fixture.api.call('POST', fixture.base + '/branches',
                     {'new_branch_name': 'pr-success', 'old_ref_name': head})
    return head


def write(path, value):
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
        staged = Path(stream.name)
        try:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
            stream.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def d08_scan(repo, local, candidate, source):
    refs = {'refs/heads/main': candidate['base_sha'], 'refs/heads/pr-success': candidate['head_sha']}
    oids = git(repo, 'rev-list', '--objects', '--no-object-names', *refs.values()).decode().splitlines()
    budget = Budget()
    if len(oids) > budget.objects or any(not REF.fullmatch(item) for item in oids):
        raise ValueError('Unexpected D08 fixture object list')
    objects = {}
    for item in oids:
        kind = git(repo, 'cat-file', '-t', item).decode().strip()
        if kind not in ('commit', 'tree', 'blob') or int(git(repo, 'cat-file', '-s', item)) > 1024 * 1024:
            raise ValueError('Unexpected D08 fixture object')
        objects[item] = {'type': kind, 'data': base64.b64encode(git(repo, 'cat-file', kind, item)).decode()}
    snapshot = {'version': D08_VERSION, 'instance_id': candidate['instance_id'],
                'repository_id': str(candidate['repository_id']), 'refs': refs, 'objects': objects}
    scope = plan(snapshot)
    input_path = local / 'd08-snapshot.json'
    write(input_path, snapshot)
    folder = D08 / '.local'
    folder.mkdir(mode=0o700)
    write(folder / 'self-review.json', {
        'source_commit': source, 'conclusion': 'PASS_FOR_FIXED_DEMO', 'unresolved_findings': [],
        'review_mode': 'author_self_check_user_authorized',
    })
    subprocess.run([sys.executable, '-c',
                    'from pathlib import Path; import json, sys; import demo; '
                    'demo.prepare.prepare(demo.CONTEXT, sys.argv[1], '
                    'assigned_snapshot=json.loads(Path(sys.argv[2]).read_bytes()), tool=Path(sys.argv[3])); '
                    'demo.prepare_runtime()',
                    source, str(input_path), str(GITLEAKS)], cwd=D08, check=True, timeout=180)
    raw = subprocess.check_output([sys.executable, str(D08 / 'controller.py'), 'run', '--case', 'c08-assigned'],
                                  cwd=D08, timeout=145)
    outcome = json.loads(raw)
    native = (outcome.get('report') or {}).get('report', {})
    if (outcome['execution']['status'] != 'succeeded' or outcome['cleanup']['status'] != 'clean'
            or native.get('binding_digest') != scope.binding_digest
            or native.get('roots') != list(scope.roots) or native.get('covered_objects') != list(scope.covered_objects)
            or native.get('verdict') != 'pass'):
        raise ValueError('Native D08 did not verify the complete signed candidate history')
    return outcome


def d05_scan(local, assignment, source):
    folder = DEMO / '.local'
    folder.mkdir(mode=0o700)
    write(folder / 'self-review.json', {
        'source_commit': source, 'conclusion': 'PASS_FOR_FIXED_CANDIDATE_EXPERIMENT',
        'unresolved_findings': [], 'review_mode': 'candidate_author_review_not_acceptance',
    })
    py = str(D05 / 'controller-venv/bin/python')
    input_path = local / 'assigned.json'
    write(input_path, assignment)
    env = {**os.environ, 'PYTHONPATH': str(ROOT / 'services/scanner'), 'PYTHONDONTWRITEBYTECODE': '1'}
    subprocess.run([py, '-c',
                    'from pathlib import Path; import sys; from services.scanner.demo.prepare import prepare; '
                    'prepare(sys.argv[1],sys.argv[2],wheels=sys.argv[3],assignment=Path(sys.argv[4]))',
                    str(folder / 'context'), source, str(D05 / 'context/wheels'), str(input_path)],
                   cwd=ROOT, env=env, check=True, timeout=30)
    subprocess.run([py, str(DEMO / 'run.py'), 'prepare', '--report', str(local / 'activation.json')],
                   cwd=ROOT, env=env, check=True, timeout=300)
    raw = subprocess.check_output([py, str(DEMO / 'controller.py'), 'run', '--case', 'c08-assigned'],
                                  cwd=ROOT, env=env, timeout=155)
    return json.loads(raw)


def protect_target(fixture, base):
    endpoint = fixture.base + '/branch_protections'
    rule = {'rule_name': 'main', 'enable_push': False, 'enable_force_push': False,
            'block_admin_merge_override': True, 'require_signed_commits': True}
    fixture.api.call('POST', endpoint, rule, expected=(201,))
    active = fixture.api.call('GET', endpoint + '/main')
    target = fixture.api.call('GET', fixture.base + '/branches/main')
    if (active.get('rule_name', active.get('branch_name')) != 'main'
            or any(active.get(key) is not value for key, value in rule.items() if key != 'rule_name')
            or target.get('protected') is not True or target['commit']['id'] != base):
        raise ValueError('Gitea branch protection did not bind the expected target')
    return {**rule, 'target_sha': base}


def verify_approval(fixture, local, candidate, author):
    name = 'c08-fixture-reviewer'
    fixture.cli(['admin', 'user', 'create', '--username', name, '--email', name + '@example.invalid',
                 '--random-password', '--must-change-password=false'])
    fixture.api.call('PUT', fixture.base + '/collaborators/' + name, {'permission': 'read'}, expected=(204,))
    token = fixture.cli(['admin', 'user', 'generate-access-token', '--username', name,
                         '--token-name', 'c08-approval-fixture', '--scopes', 'read:user,read:repository', '--raw']).strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{20,128}', token):
        raise ValueError('Invalid disposable review credential')
    reviewer = ci.API(fixture.url, token).call('GET', '/user')['id']
    if type(reviewer) is not int or reviewer == author:
        raise ValueError('Disposable reviewer identity must differ from the candidate author')
    setup = {'origin': fixture.url, 'owner': fixture.actor['login'], 'name': fixture.repo['name'],
             'token': token, 'reviewer': reviewer, 'author': author, 'candidate': candidate}
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1',
           'PYTHONPATH': os.pathsep.join(str(ROOT / path) for path in
                                        ('services/integration', 'services/integration/c03',
                                         'services/integration/c04', 'services/integration/c08'))}
    raw = subprocess.check_output([str(C04_PYTHON), str(Path(__file__).with_name('verify_native_approval.py')), str(local)],
                                  input=json.dumps(setup).encode(), env=env, timeout=60)
    return json.loads(raw)


def verify(snapshots_dir, report):
    source = git(ROOT, 'rev-parse', 'HEAD').decode().strip()
    if not REF.fullmatch(source) or git(ROOT, 'status', '--porcelain'):
        raise ValueError('Clean committed fixture source required')
    ci.DEPLOY = ci.demo.DEPLOY = ROOT
    ci.demo.PYTHON = sys.executable
    snapshots = {key: json.loads((snapshots_dir / (key + '.json')).read_bytes())
                 for key in ('vulnerability', 'malicious_package')}
    result = {'source_commit': source, 'result': 'RUNNING', 'd08': 'NOT_RUN', 'final_merge': 'NOT_RUN'}
    write(report, result)
    with TemporaryDirectory(prefix='luojia-c08-shared-pr-') as folder:
        local = Path(folder)
        fixture = ci.Fixture(local)
        try:
            fixture.start()
            repo = local / 'gitea-data/git/repositories/b05-owner/reviewed-fixed.git'
            candidate = ci.new_pr_candidate(fixture, prepare_head=lambda base: signed_head(fixture, repo, local, base))
            pr = fixture.api.call('GET', fixture.base + '/pulls/' + str(candidate['pr_id']))
            head, base = pr['head']['sha'], pr['base']['sha']
            if (head != candidate['head'] or base != candidate['workflow_commit'][0]
                    or pr['head']['repo_id'] != fixture.repo['id'] or pr['base']['repo_id'] != fixture.repo['id']):
                raise ValueError('Gitea changed the signed fixture PR')
            result['candidate'] = {
                'instance_id': 'c08-native-' + fixture.name,
                'repository_id': fixture.repo['id'], 'pr_number': pr['number'],
                'head_sha': head, 'base_sha': base, 'candidate_oid': head, 'candidate_tree_oid': oid(repo, head + '^{tree}'),
            }
            result['target_protection'] = protect_target(fixture, base)
            result['approval'] = verify_approval(fixture, local, result['candidate'], pr['user']['id'])
            write(report, result)
            value = {'version': 'd05-input-v1', 'reason': 'pull_request',
                     'binding': {key: item for key, item in result['candidate'].items() if key != 'candidate_oid'},
                     'base': tree(repo, base), 'head': tree(repo, head), 'candidate': tree(repo, head)}
            config = ci.prepare_sample(local)
            lock = ci.tool_lock(config, RUNNER)
            value['binding']['policy_digest'] = digest(lock)
            packet(value)
            ci_result = ci.run_candidate(fixture, candidate, 'pull_request', config, lock, local, RUNNER)
            result['ci'] = ci_result
            if (ci_result['binding']['head_sha'] != head or ci_result['workflow_commit'] != head
                    or ci_result['binding']['repository']['id'] != fixture.repo['id']
                    or ci_result['policy_status'] != 'pass'
                    or ci_result['cleanup']['status'] != 'clean'):
                raise ValueError('Native CI and cleanup did not verify on the signed candidate')
            write(report, result)
            result['d08'] = d08_scan(repo, local, result['candidate'], source)
            write(report, result)
            assignment = {'value': value, 'snapshots': snapshots,
                          'pins': {key: digest(item) for key, item in snapshots.items()}}
            d05 = d05_scan(local, assignment, source)
            result['d05'] = d05
            native = d05.get('report', {}).get('report', {})
            if (d05['execution']['status'] != 'succeeded' or d05['cleanup']['status'] != 'clean'
                    or native.get('input_digest') != digest(value)
                    or native.get('binding_digest') != digest(value['binding'])
                    or native.get('d05_coverage') != 'complete'):
                raise ValueError('Native D05 and cleanup did not verify on the signed candidate')
        except BaseException:
            result['result'] = 'FAIL'
            raise
        finally:
            try:
                result['fixture_cleanup'] = fixture.close()
                if (result['fixture_cleanup']['container_removed'] is not True
                        or result['fixture_cleanup']['network_removed'] is not True
                        or result['fixture_cleanup']['residue'] is not False):
                    raise ValueError('Gitea fixture cleanup was not confirmed')
            except BaseException:
                result.update(result='FAIL', fixture_cleanup={'status': 'unknown'})
                raise
            else:
                if result['result'] == 'RUNNING':
                    result['result'] = 'PASS'
            finally:
                write(report, result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-disposable-write', action='store_true', required=True)
    parser.add_argument('--official', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if os.getuid() != 0 or ROOT.parent != Path('/tmp') or not ROOT.name.startswith('luojia-c08-native-'):
        parser.error('private disposable root checkout required')
    if args.report.exists() or args.report.is_symlink() or any((component / '.local').exists()
                                                               for component in (DEMO, D08)):
        parser.error('fresh report and scanner context required')
    value = verify(args.official, args.report)
    print(json.dumps({'result': value['result'], 'candidate': value.get('candidate'),
                      'd08': value['d08']['policy_status'], 'final_merge': value['final_merge']}))
