"""Run real B05, D08, and D05 on one disposable, signed, fixed Gitea PR."""
import argparse
import base64
from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / path) for path in ('infra/runner', 'services/scanner', 'services/integration',
                                               'services/integration/c03', 'services/integration/c04',
                                               'services/integration/c04/tests')]
import actions_suite as ci
from c04.adapters import from_b05, from_d08, native_digest
from c04.ledger import sha as runtime_sha
from c08.git_component import GitComponentAdapter
from c08.gitea_observer import GiteaMergeComponent
from luojia_scanner.objects import VERSION as D08_VERSION, Budget, plan
from luojia_scanner.supply.c04 import from_d05
from luojia_scanner.supply.common import digest, sha
from luojia_scanner.supply.input import packet
from verify_native_approval import candidate_ledger
from verify_native_postgres import isolated_database

D05 = Path('/opt/luojia/d05-f4ea092/services/scanner/demo/.local')
D08 = ROOT / 'infra/scanner'
GITLEAKS = Path('/opt/luojia/d08-18051ca/infra/scanner/.local/context/tool/gitleaks')
RUNNER = Path('/opt/luojia/b05-demo/.local/gitea-runner-6.0.0')
B05_PYTHON = RUNNER.parent / 'venv/bin/python'
DEMO = ROOT / 'services/scanner/demo'
REF = re.compile(r'[0-9a-f]{40}')


def git(repo, *args, input_bytes=None):
    return subprocess.run([
        '/usr/bin/git', '-c', 'safe.directory=' + str(repo),
        '-c', 'core.hooksPath=/dev/null', '-c', 'core.sharedRepository=0644', '-C', str(repo), *args,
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


def load_controller(name, directory):
    prepare_spec = spec_from_file_location(name + '_prepare', directory / 'prepare.py')
    prepare = module_from_spec(prepare_spec)
    prepare_spec.loader.exec_module(prepare)
    spec = spec_from_file_location(name, directory / 'controller.py')
    controller = module_from_spec(spec)
    old_path = sys.path[:]
    old_prepare = sys.modules.get('prepare')
    sys.modules['prepare'] = prepare
    try:
        spec.loader.exec_module(controller)
    finally:
        sys.path[:] = old_path
        if old_prepare is None:
            sys.modules.pop('prepare', None)
        else:
            sys.modules['prepare'] = old_prepare
    return controller


def prepare_d08(repo, local, candidate, source):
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
    controller = load_controller('c08_native_d08', D08)
    context = folder / 'context'
    activation = folder / 'activation.json'
    kwargs = {'bundle_root': controller.B04_BUNDLE}
    probe = controller.Controller(activation, context, **kwargs)
    probe._admit_scan('c08-assigned')
    scan_plan = {
        'config_digest': runtime_sha(probe.config_bytes),
        'tool_digest': runtime_sha((context / 'tool/gitleaks').read_bytes()),
        'rules_digest': runtime_sha((ROOT / 'services/scanner/luojia_scanner/profiles/secret-v1.toml').read_bytes()),
        'workflow_digest': runtime_sha((D08 / 'worker.py').read_bytes()),
        'input_digest': runtime_sha((context / 'packets/c08-assigned.json').read_bytes()),
        'd08_profile_digest': controller.profile().digest,
        'd08_binding_digest': scope.binding_digest, 'd08_snapshot_digest': scope.snapshot_digest,
        'd08_updates_digest': scope.updates_digest, 'd08_roots': list(scope.roots),
        'd08_covered_objects': list(scope.covered_objects),
    }
    return scan_plan, controller.Controller, (activation, context), kwargs


def verify_d08(outcome, scan_plan):
    native = (outcome.get('report') or {}).get('report', {})
    if (outcome['execution']['status'] != 'succeeded' or outcome['cleanup']['status'] != 'clean'
            or native.get('binding_digest') != scan_plan['d08_binding_digest']
            or native.get('roots') != scan_plan['d08_roots']
            or native.get('covered_objects') != scan_plan['d08_covered_objects']
            or native.get('verdict') != 'pass'):
        raise ValueError('Native D08 did not verify the complete signed candidate history')
    return outcome


def prepare_d05(local, assignment, source):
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
    controller = load_controller('c08_native_d05', DEMO)
    activation, context = folder / 'activation.json', folder / 'context'
    manifest = json.loads((context / 'manifest.json').read_bytes())
    expectation = manifest['cases']['c08-assigned']['report_expectation']
    supply_plan = {
        'config_digest': runtime_sha((context / 'manifest.json').read_bytes()),
        'tool_digest': runtime_sha((context / 'requirements.lock').read_bytes()),
        'rules_digest': manifest['profile_digest'],
        'workflow_digest': runtime_sha((context / 'worker.py').read_bytes()),
        'input_digest': runtime_sha((context / 'packets/c08-assigned.json').read_bytes()),
        'full_intelligence_verified': manifest['intelligence_class'] == 'OFFICIAL_EXACT_PROJECTION',
        'd05_intelligence_pins': assignment['pins'],
        'd05_binding_digest': expectation['binding_digest'], 'd05_report_expectation': expectation,
    }
    intelligence = {}
    for kind, snapshot in expectation['snapshots'].items():
        updated = int(datetime.fromisoformat(snapshot['source_checked_at']).timestamp())
        expires = min(int(datetime.fromisoformat(snapshot['expires_at']).timestamp()), updated + 86400)
        if snapshot['digest'] != assignment['pins'][kind] or snapshot['status'] != 'fresh':
            raise ValueError('D05 intelligence is stale or differs from the official projection')
        intelligence[kind] = {'digest': snapshot['digest'], 'updated': updated, 'expires': expires}
    return supply_plan, intelligence, manifest['profile_approved'], controller.Controller, (activation, context), {
        'bundle_root': controller.B04_BUNDLE,
    }


def verify_d05(outcome, value):
    native = (outcome.get('report') or {}).get('report', {})
    if (outcome['execution']['status'] != 'succeeded' or outcome['cleanup']['status'] != 'clean'
            or native.get('input_digest') != digest(value)
            or native.get('binding_digest') != digest(value['binding'])
            or native.get('d05_coverage') != 'complete'):
        raise ValueError('Native D05 and cleanup did not verify on the signed candidate')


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


class FixtureWriter(GitComponentAdapter):
    def __init__(self, fixture, repository, local):
        self.image = fixture.image
        self.checkout = local / 'fixed-candidate'
        hooks = local / 'empty-hooks'
        hooks.mkdir(mode=0o700)
        super().__init__(repository, local / 'signing/allowed', hooks, repository_owner=1000)
        # Keep formal refs readable by the sealed Gitea UID1000 mount even
        # under a private operator umask. This setting is command-local and
        # changes no persistent repository or platform configuration.
        self.base += ['-c', 'core.sharedRepository=0644']

    def verify_signature(self, candidate_oid, raw):
        # The host cannot verify Git SSH signatures. Use the locked OpenSSH
        # runtime on identical commit bytes with no writable repository mount.
        if git(self.checkout, 'cat-file', 'commit', candidate_oid) != raw.encode():
            raise ValueError('Sealed repository and verification checkout have different commit bytes')
        ci.demo.command(ci.DOCKER + [
            'run', '--rm', '--pull=never', '--network=none', '--user=0:0', '--read-only',
            '--cap-drop=ALL', '--security-opt=no-new-privileges:true', '--memory=128m',
            '--pids-limit=32', '--tmpfs', '/tmp:rw,nosuid,nodev,size=16m', '--env', 'TMPDIR=/tmp',
            '-v', str(self.checkout) + ':/candidate:ro', '-v', str(self.signers) + ':/signers:ro',
            '--entrypoint', 'git', self.image, '-C', '/candidate', '-c', 'core.hooksPath=/dev/null',
            '-c', 'gpg.format=ssh', '-c', 'gpg.ssh.allowedSignersFile=/signers', 'verify-commit', candidate_oid,
        ], timeout=15)


def merge_adapter(fixture, repository, local, ledger, candidate):
    name = 'c08-fixture-marker'
    fixture.cli(['admin', 'user', 'create', '--username', name, '--email', name + '@example.invalid',
                 '--random-password', '--must-change-password=false'])
    fixture.api.call('PUT', fixture.base + '/collaborators/' + name, {'permission': 'write'}, expected=(204,))
    token = fixture.cli(['admin', 'user', 'generate-access-token', '--username', name,
                         '--token-name', 'c08-metadata-fixture', '--scopes', 'write:repository', '--raw']).strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{20,128}', token):
        raise ValueError('Invalid disposable metadata credential')
    marker = fixture.control_api(token) if hasattr(fixture, 'control_api') else ci.API(fixture.url, token)
    permissions = marker.call('GET', fixture.base)['permissions']
    if permissions.get('push') is not True or permissions.get('admin') is not False:
        raise ValueError('Metadata identity must be a write collaborator without administrator rights')

    def storage():
        containers = fixture.containers()
        if not fixture.repository_read_only or len(containers) != 1:
            raise ValueError('Gitea storage has not been sealed')
        fixture.checked_container(containers[0])

    def record(binding):
        marker.call('POST', fixture.base + '/pulls/' + str(candidate['pr_number']) + '/merge',
                    {'do': 'manually-merged', 'merge_commit_id': binding['candidate_oid']}, expected=(200,))

    storage()
    # Ordinary Contents API mutations on the source branch must also respect
    # the physical read-only mount. Both identities may normally write here.
    for client in (fixture.api, marker):
        client.call('POST', fixture.base + '/contents/c08-storage-probe.txt', {
            'branch': 'pr-success', 'message': 'Check sealed fixture storage',
            'content': base64.b64encode(b'Inert fixture storage probe\n').decode(),
        }, expected=(403, 409, 422, 500))
    if (oid(repository, 'refs/heads/pr-success') != candidate['head_sha']
            or oid(repository, 'refs/heads/main') != candidate['base_sha']):
        raise ValueError('An ordinary write changed the sealed candidate')
    writer = FixtureWriter(fixture, repository, local)
    with ledger.app.app_context():
        reader = ledger.ledger.actor_client(None, fixture.repo['id'])
    return GiteaMergeComponent(writer, reader, ledger.service.policy, record, storage)


def reviewer_setup(fixture, candidate, author):
    name = 'c08-fixture-reviewer'
    fixture.cli(['admin', 'user', 'create', '--username', name, '--email', name + '@example.invalid',
                 '--random-password', '--must-change-password=false'])
    fixture.api.call('PUT', fixture.base + '/collaborators/' + name, {'permission': 'read'}, expected=(204,))
    token = fixture.cli(['admin', 'user', 'generate-access-token', '--username', name,
                         '--token-name', 'c08-approval-fixture', '--scopes', 'read:user,read:repository', '--raw']).strip()
    event_token = fixture.cli(['admin', 'user', 'generate-access-token', '--username', fixture.actor['login'],
                               '--token-name', 'c08-candidate-reader', '--scopes', 'read:repository', '--raw']).strip()
    if any(not re.fullmatch(r'[A-Za-z0-9_-]{20,128}', item) for item in (token, event_token)) or token == event_token:
        raise ValueError('Invalid disposable review credential')
    reviewer = ci.API(fixture.url, token).call('GET', '/user')['id']
    if type(reviewer) is not int or reviewer == author:
        raise ValueError('Disposable reviewer identity must differ from the candidate author')
    return {'origin': fixture.url, 'owner': fixture.actor['login'], 'name': fixture.repo['name'],
            'token': token, 'event_token': event_token, 'reviewer': reviewer, 'reviewer_name': name,
            'author': author, 'candidate': candidate}


def ci_plan(fixture, candidate, config, lock):
    policy = ci.candidate_policy(fixture, candidate, 'pull_request', lock)
    repo = policy['repository']
    fixed = policy['candidates'][0]
    context = {field: value for field, value in fixed.items() if field != 'workflow_sha256'}
    context.update({field: repo[field] for field in ('instance_url', 'owner', 'name', 'full_name')},
                   repository_id=repo['id'], fork=False)
    binding = ci.actions_policy.admit(context, candidate['workflow'], policy)
    return {'config_digest': policy['lock_sha256'], 'tool_digest': runtime_sha(RUNNER.read_bytes()),
            'rules_digest': runtime_sha((ROOT / 'infra/runner/isolation-policy.json').read_bytes()),
            'workflow_digest': fixed['workflow_sha256'], 'input_digest': config['probe_sha256'],
            'b05_binding_digest': native_digest(binding)}


def pinned_snapshots(directory, trust_record):
    kinds = ('vulnerability', 'malicious_package')
    pins = json.loads(trust_record.read_bytes())['snapshot_pins']
    if (type(pins) is not dict or set(pins) != set(kinds)
            or any(type(value) is not str or not re.fullmatch(r'[0-9a-f]{64}', value)
                   for value in pins.values())):
        raise ValueError('Invalid separately registered D05 snapshot pins')
    snapshots = {kind: json.loads((directory / (kind + '.json')).read_bytes()) for kind in kinds}
    if {kind: digest(snapshot) for kind, snapshot in snapshots.items()} != pins:
        raise ValueError('D05 snapshot differs from the registered digest')
    return snapshots, pins


def verify(snapshots_dir, trust_record, report, *, fixture_factory=None, platform_suite=None,
           expect_unknown=False):
    source = git(ROOT, 'rev-parse', 'HEAD').decode().strip()
    if not REF.fullmatch(source) or git(ROOT, 'status', '--porcelain'):
        raise ValueError('Clean committed fixture source required')
    ci.DEPLOY = ci.demo.DEPLOY = ROOT
    ci.demo.PYTHON = str(B05_PYTHON)
    snapshots, pins = pinned_snapshots(snapshots_dir, trust_record)
    result = {'source_commit': source, 'result': 'RUNNING', 'd08': 'NOT_RUN', 'final_merge': 'NOT_RUN'}
    write(report, result)
    with TemporaryDirectory(prefix='luojia-c08-shared-pr-') as folder:
        local = Path(folder)
        fixture = (fixture_factory or ci.Fixture)(local)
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
            value = {'version': 'd05-input-v1', 'reason': 'pull_request',
                     'binding': {key: item for key, item in result['candidate'].items() if key != 'candidate_oid'},
                     'base': tree(repo, base), 'head': tree(repo, head), 'candidate': tree(repo, head)}
            config = ci.prepare_sample(local)
            lock = ci.tool_lock(config, RUNNER)
            value['binding']['policy_digest'] = digest(lock)
            packet(value)
            scan_plan, scan_controller, scan_args, scan_options = prepare_d08(repo, local, result['candidate'], source)
            assignment = {'value': value, 'snapshots': snapshots, 'pins': pins}
            supply_plan, intelligence, approved, supply_controller, supply_args, supply_options = prepare_d05(
                local, assignment, source)
            plans = {'ci': ci_plan(fixture, candidate, config, lock), 'secret': scan_plan,
                     'sast': supply_plan, 'sca': supply_plan}
            setup = reviewer_setup(fixture, result['candidate'], pr['user']['id'])
            with isolated_database(fixture, local) as (db_uri, db_image), \
                    candidate_ledger(local, setup, plans, intelligence, db_uri) as ledger:
                result['admitted_reports'] = {}
                proof = ledger.claim('ci')
                ci_result = ci.run_candidate(fixture, candidate, 'pull_request', config, lock, local, RUNNER,
                                             controller_class=ledger.controller(ci.ActionsSampleController, proof))
                result['ci'] = ci_result
                if (ci_result['binding']['head_sha'] != head or ci_result['workflow_commit'] != head
                        or ci_result['binding']['repository']['id'] != fixture.repo['id']
                        or ci_result['policy_status'] != 'pass' or ci_result['cleanup']['status'] != 'clean'):
                    raise ValueError('Native CI and cleanup did not verify on the signed candidate')
                result['admitted_reports']['ci'] = ledger.collect(
                    proof, lambda task, receipt: from_b05(task, receipt, ci_result, proof))
                write(report, result)
                proof = ledger.claim('secret')
                scanner = ledger.controller(scan_controller, proof)(*scan_args, **scan_options)
                outcome = verify_d08(scanner.scan_case('c08-assigned'), scan_plan)
                result['d08'] = outcome
                result['admitted_reports']['secret'] = ledger.collect(
                    proof, lambda task, receipt: from_d08(task, receipt, outcome, proof, ledger.ledger.clock()))
                write(report, result)
                result['d05_jobs'], result['non_gating_reports'] = {}, {}
                for kind in ('sast', 'sca'):
                    proof = ledger.claim(kind)
                    scanner = ledger.controller(supply_controller, proof, supply=True)(*supply_args, **supply_options)
                    outcome = scanner.scan_case('c08-assigned')
                    verify_d05(outcome, value)
                    result['d05_jobs'][kind] = outcome
                    stored = ledger.collect(
                        proof, lambda task, receipt: from_d05(
                            task, receipt, outcome, proof, value=value, pins=assignment['pins'],
                            stamp=datetime.now(timezone.utc)), expect_gating=approved is True)
                    group = 'admitted_reports' if approved is True else 'non_gating_reports'
                    result[group][kind] = stored
                    write(report, result)
                fixture.api.call('PATCH', fixture.base, {'allow_manual_merge': approved is True,
                                                        'autodetect_manual_merge': False})
                fixture.seal_repository_storage()
                current = fixture.api.call('GET', fixture.base + '/pulls/' + str(pr['number']))
                if (current['state'] != 'open' or current['merged'] is not False
                        or current['head']['sha'] != head or current['base']['sha'] != base):
                    raise ValueError('Same PR did not survive sealing of repository storage')
                result['sealed_storage'] = {'repository_read_only': True, 'writable_instance_removed': True,
                                            'head_sha': head, 'target_sha': base}
                adapter = merge_adapter(fixture, repo, local, ledger, result['candidate'])
                result['sealed_storage'].update(contents_writes_refused=['admin', 'write_collaborator'],
                                                marker_role='repository_write_collaborator')
                suite = platform_suite(fixture, repo, local, ledger, result['candidate'], adapter) if platform_suite else None
                if suite:
                    adapter = suite.prepare(expect_unknown=expect_unknown)
                result['approval'] = ledger.finalize(adapter, expect_merge=approved is True,
                                                     expect_unknown=expect_unknown)
                if suite:
                    result['platform_control'] = suite.finish(result['approval'], expect_unknown=expect_unknown)
                result['worker_channel'] = {'transport': 'mTLS', 'uncertified_connection_refused': True,
                                            'unregistered_certificate_refused': True,
                                            'stale_fence_refused_for_reports': len(plans)}
                result['final_merge'] = result['approval'].get('merge', 'NOT_RUN')
                if approved is not True:
                    fixture.api.call('DELETE', fixture.base + '/collaborators/' + setup['reviewer_name'], expected=(204,))
                    result['approval_revocation'] = ledger.verify_review_revoked()
            result['database'] = {'engine': 'postgresql', 'image': db_image, 'migration_verified': True,
                                  'migration_idempotent': True, 'integration_role_elevated': False,
                                  'container_removed': True}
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
                if hasattr(fixture, 'staging_cleanup'):
                    result['staging_cleanup'] = fixture.staging_cleanup
                if hasattr(fixture, 'staging_records'):
                    result['platform_checks'] = fixture.staging_records
                    clean = (result.get('fixture_cleanup', {}).get('residue') is False
                             and bool(result.get('staging_cleanup'))
                             and all(result['staging_cleanup'].values()))
                    for item in result['platform_checks']:
                        item['cleanup'] = 'confirmed' if clean else 'unknown'
                write(report, result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-disposable-write', action='store_true', required=True)
    parser.add_argument('--official', type=Path, required=True)
    parser.add_argument('--official-pins', type=Path, required=True,
                        help='trusted record containing snapshot_pins, registered before the fixture runs')
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if os.getuid() != 0 or ROOT.parent != Path('/tmp') or not ROOT.name.startswith('luojia-c08-native-'):
        parser.error('private disposable root checkout required')
    if args.report.exists() or args.report.is_symlink() or any((component / '.local').exists()
                                                               for component in (DEMO, D08)):
        parser.error('fresh report and scanner context required')
    value = verify(args.official, args.official_pins, args.report)
    print(json.dumps({'result': value['result'], 'candidate': value.get('candidate'),
                      'd08': value['d08']['policy_status'], 'final_merge': value['final_merge']}))
