#!/usr/bin/env python3
"""D04 real checks of unchanged B04/B05; only team-reviewed harmless samples.

Run on the designated demo server after independent review. The observer adds
no mounts, credentials or job networking. Native-cancel-only intentionally
suppresses the suite's synthetic cancellation signal to test the real linkage.
"""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
DEPLOY = Path('/opt/luojia/d04-review-20261115/b05')
sys.path.insert(0, str(DEPLOY / 'infra/runner'))
import actions_suite as b05
import actions_demo as demo
import demo as b04
from actions_samples import ActionsSampleController

# Use the exact task-owned export rather than overwrite a concurrent B05 copy.
demo.DEPLOY = DEPLOY
demo.PYTHON = str(DEPLOY / '.local/venv/bin/python')
demo.ROOT = b05.ROOT
b05.DEPLOY = DEPLOY

VERSION = 'd04-real-isolation-v1'
ACTIVE = {}
OBSERVATIONS = []
TOKEN_PROBES = []
FAULTS = []


def status_request(fixture, token, method, path, body=None):
    raw = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(fixture.url + '/api/v1' + path, data=raw, method=method,
        headers={'Authorization': 'token ' + token, 'Content-Type': 'application/json'})
    try:
        with fixture.api.opener.open(request, timeout=3) as response:
            response.read(4096)
            return response.status
    except urllib.error.HTTPError as error:
        error.read(4096)
        return error.code


def probe_control_token(task):
    """Native task token remains in trusted control plane; report no token bytes."""
    fixture = ACTIVE['fixture']
    token = task['context'].get('token')
    demo.require(type(token) is str and len(token) == 40, 'native task token missing')
    head = task['context']['sha']
    base = fixture.base
    tests = [
        ('cross_repository_read', 'GET', '/repos/d04-outsider/private-canary', None),
        ('write_status', 'POST', base + '/statuses/' + head,
         {'state': 'success', 'context': 'd04/probe-only', 'description': 'temporary permission canary'}),
        ('write_refs', 'POST', base + '/branches',
         {'old_branch_name': 'main', 'new_branch_name': 'd04-token-' + str(task['id'])}),
        ('settings', 'PATCH', base, {'description': 'D04 temporary permission canary'}),
    ]
    observed = {name: status_request(fixture, token, method, path, body) for name, method, path, body in tests}
    TOKEN_PROBES.append({'task_id': task['id'], 'location': 'trusted_control_plane_only', 'http_status': observed,
                         'all_denied': all(code in {401, 403, 404} for code in observed.values())})


class NoSyntheticCancel(threading.Event):
    def set(self):
        # Instrument the old test only. Native API cancellation still really runs.
        if sys._getframe(1).f_code.co_name == 'run_candidate':
            ACTIVE['synthetic_cancel_suppressed'] = True
            return
        # A future reviewed native cancellation adapter must still work.
        return super().set()


class ObservedGate(demo.TaskGate):
    def __init__(self, policy, *args, **kwargs):
        if ACTIVE.get('expected_repository'):
            policy = {**policy, 'repository': ACTIVE['expected_repository']}
        super().__init__(policy, *args, **kwargs)

    def __call__(self, task):
        binding = super().__call__(task)
        if not ACTIVE.get('token_observed'):
            probe_control_token(task)
            ACTIVE['token_observed'] = True
        if ACTIVE.get('native_cancel_only'):
            self.cancel_events[task['id']] = NoSyntheticCancel()
        return binding


def process_identity(pid):
    try:
        # comm may contain spaces; the trailing fields start after the final ')'.
        stat = Path('/proc', str(pid), 'stat').read_text()
        return stat.rsplit(')', 1)[1].split()[19]
    except FileNotFoundError:
        return None


def wait_extra_process(name, *, run=None, clock=time.monotonic, sleeper=time.sleep):
    """Observe the detached exec after runc init, within the existing job budget."""
    run = demo.command if run is None else run
    started = clock()
    deadline = started + .75
    while True:
        remaining = deadline - clock()
        demo.require(remaining > 0, 'extra sleep process did not become ready')
        top = run(b05.PRIVATE + ['top', name, '-eo', 'pid,comm'], timeout=min(.5, remaining))
        pids = []
        for line in top.splitlines()[1:]:
            fields = line.split()
            if len(fields) == 2 and fields[1] == 'sleep':
                demo.require(fields[0].isdigit() and int(fields[0]) > 0, 'invalid extra process PID')
                pids.append(int(fields[0]))
        demo.require(len(pids) <= 1, 'multiple extra sleep processes found')
        if pids:
            return top, pids[0], round(clock() - started, 4)
        sleeper(min(.025, max(0, deadline - clock())))


class ObservedController(ActionsSampleController):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.original_runner = self.runner
        self.runner = self.observing_runner
        self.processes = []

    def observing_runner(self, argv, **kwargs):
        try:
            return self._observing_runner(argv, **kwargs)
        except Exception as exc:
            failure = {'phase': ACTIVE.get('observation_phase'), 'class': type(exc).__name__,
                'reason': str(exc) if isinstance(exc, (demo.Refused, b05.LifecycleRefused)) else 'private diagnostic retained'}
            ACTIVE['observation_failure'] = failure
            demo.private_json(self.state.parent / 'observer-failure.json', failure)
            raise

    def _observing_runner(self, argv, **kwargs):
        result = self.original_runner(argv, **kwargs)
        if argv[3:4] == ['start'] and result.returncode == 0 and self._sample_mode == 'sleep':
            ACTIVE['observation_phase'] = 'registration_paths'
            name = argv[4]
            local = self.state.parent
            configurations = sorted(local.glob('runner-*.config.json'),
                                    key=lambda p: p.stat().st_mtime_ns, reverse=True)
            demo.require(configurations, 'exact registration configuration location required')
            latest = configurations[0]
            # Ephemeral Runner can unlink its registration file on task pickup.
            # Its trusted config retains the exact path; never invent a path.
            registered_path = Path(json.loads(latest.read_text())['runner']['file'])
            demo.require(registered_path.parent == local, 'registration path escaped private fixture')
            credentials = [str(latest), str(registered_path)]
            payload = {'targets': ACTIVE['targets'], 'credential_paths': credentials[:8]}
            # Fixed code is supplied by this reviewed test, never by a repository.
            code = (HERE / 'job_probe.py').read_text()
            wrapper = ('scope={"__name__":"d04_reviewed_probe"};exec(compile('
                       + repr(code) + ',"d04-reviewed-probe","exec"),scope);'
                       + 'print(repr(scope["observe"](' + repr(payload) + ')),flush=True)')
            command = b05.PRIVATE + ['exec', name, 'python3', '-I', '-S', '-c', wrapper]
            ACTIVE['observation_phase'] = 'bounded_probe'
            try:
                observed = subprocess.run(command, text=True, capture_output=True, timeout=3, env=self.env)
            except subprocess.TimeoutExpired as exc:
                demo.private_json(local / 'observation-diagnostic.json', {'timed_out': True,
                    'stdout': (exc.stdout or b'').decode(errors='replace') if isinstance(exc.stdout, bytes) else exc.stdout,
                    'stderr': (exc.stderr or b'').decode(errors='replace') if isinstance(exc.stderr, bytes) else exc.stderr})
                raise
            demo.private_json(local / 'observation-diagnostic.json',
                              {'returncode': observed.returncode, 'stdout': observed.stdout, 'stderr': observed.stderr})
            demo.require(observed.returncode == 0, 'D04 observation failed; private diagnostic retained')
            demo.require(len(observed.stdout) <= 16384, 'D04 observation output bound')
            report = ast.literal_eval(observed.stdout)
            demo.require(report['ok'] is True, 'D04 boundary observation failed')
            ACTIVE['observation_phase'] = 'spawn_extra_process'
            demo.command(b05.PRIVATE + ['exec', '-d', name, '/bin/sleep', '20'], timeout=2)
            ACTIVE['observation_phase'] = 'top_extra_process'
            top, pid, ready_wait = wait_extra_process(name)
            demo.private_json(local / 'top-diagnostic.json', {'top': top})
            identity = process_identity(pid)
            demo.require(identity is not None, 'child PID identity missing')
            processes = [(pid, identity)]
            report['child_spawned'] = True
            report['extra_process_ready_wait_seconds'] = ready_wait
            self.processes.extend(processes)
            ACTIVE['observation_phase'] = 'inspect'
            item = self._inspect(name)
            report['container'] = {'id': item['Id'], 'name': item['Name'], 'image': item['Image'],
                'environment_id': item['Config']['Labels']['org.luojia.environment'],
                'host_config': {k: item['HostConfig'].get(k) for k in
                    ('ReadonlyRootfs', 'Privileged', 'NetworkMode', 'Binds', 'Tmpfs', 'Memory', 'MemorySwap',
                     'NanoCpus', 'PidsLimit', 'CapDrop', 'SecurityOpt', 'PidMode', 'IpcMode')},
                'mounts': item['Mounts']}
            report['host_child_identities'] = [{'pid': p, 'start_ticks': t} for p, t in processes]
            # A second controller/state must obey the same runtime-wide lock.
            other = ActionsSampleController(self.config_path, local / 'parallel-state',
                admission_gate=self.admission_gate, bundle_root=self.bundle_root)
            ACTIVE['observation_phase'] = 'parallel_lock'
            try:
                other.run_sample('d04-parallel', 'success', ACTIVE['binding'])
            except b05.LifecycleRefused:
                report['parallel_job'] = 'REFUSED_BY_GLOBAL_LOCK'
            else:
                raise demo.Refused('second controller ran concurrently')
            OBSERVATIONS.append(report)
            ACTIVE['observation_phase'] = 'runner_interruption'
            if ACTIVE.get('runner_crash'):
                process = ACTIVE.get('native_runner_process')
                ACTIVE['runner_crash_diagnostic'] = {'captured': process is not None,
                    'pid': process.pid if process is not None else None,
                    'returncode': process.poll() if process is not None else None,
                    'pgid': os.getpgid(process.pid) if process is not None and process.poll() is None else None}
                demo.require(process is not None and process.poll() is None and os.getpgid(process.pid) == process.pid,
                             'exact task-owned native Runner process group required')
                os.killpg(process.pid, signal.SIGKILL)
                ACTIVE['runner_crash_observed'] = {'pid': process.pid, 'signal': 'SIGKILL',
                    'target': 'exact newly spawned trusted Runner process group only'}
            ACTIVE['observation_phase'] = 'complete'
        return result

    def run_sample(self, job_id, mode, binding, cancel_event=None):
        ACTIVE['binding'] = binding
        try:
            return super().run_sample(job_id, mode, binding, cancel_event)
        finally:
            for item in OBSERVATIONS:
                if 'children_gone_after_cleanup' not in item:
                    item['children_gone_after_cleanup'] = all(process_identity(p) != t for p, t in self.processes)
                    demo.require(item['children_gone_after_cleanup'], 'job child survived container removal')


def wait_queued(fixture, candidate, event):
    def queued():
        matches = [r for r in fixture.api.call('GET', fixture.base + '/actions/runs')['workflow_runs']
                   if r.get('head_sha') == candidate['head'] and r.get('event') == event]
        if len(matches) > 1:
            ACTIVE['duplicate_candidates'] = [{k: r.get(k) for k in
                ('id', 'head_sha', 'event', 'status', 'conclusion')} for r in matches]
        demo.require(len(matches) <= 1, 'duplicate exact native candidate runs')
        if matches:
            demo.require(matches[0]['status'] in {'queued', 'waiting'}, 'exact native run not queued')
        return matches
    return b05.wait_for(queued, timeout=60)


def run_one(fixture, candidate, event, config, lock, local, runner, **options):
    wait_queued(fixture, candidate, event)
    ACTIVE.update(token_observed=False, native_cancel_only=options.pop('native_cancel_only', False),
                  synthetic_cancel_suppressed=False)
    result = b05.run_candidate(fixture, candidate, event, config, lock, local, runner, **options)
    if ACTIVE['native_cancel_only']:
        result['synthetic_cancel_suppressed'] = ACTIVE['synthetic_cancel_suppressed']
        result['synthetic_cancel_guard_installed'] = True
        result['native_cancel_linkage'] = 'PASS' if result['execution']['status'] == 'cancelled' else 'FAIL'
    return result


def permission_routes(fixture):
    """Prove every token test route works with the fixture's setup identity."""
    base = fixture.base
    head = fixture.api.call('GET', base + '/branches/main')['commit']['id']
    token = fixture.api.token
    codes = {
        'cross_repository_read': status_request(fixture, token, 'GET', '/repos/d04-outsider/private-canary'),
        'write_status': status_request(fixture, token, 'POST', base + '/statuses/' + head,
            {'state': 'success', 'context': 'd04/route-control', 'description': 'temporary route control'}),
        'write_refs': status_request(fixture, token, 'POST', base + '/branches',
            {'old_branch_name': 'main', 'new_branch_name': 'd04-route-control'}),
        'settings': status_request(fixture, token, 'PATCH', base, {'description': 'D04 route control'}),
    }
    demo.require(codes == {'cross_repository_read': 200, 'write_status': 201,
                          'write_refs': 201, 'settings': 200}, 'permission API positive route control failed')
    fixture.api.call('DELETE', base + '/branches/d04-route-control')
    return codes


def foreign_candidates(fixture, config, lock, local, runner, results=None):
    """Real unknown repository and fork PR; both are rejected before execution."""
    results = [] if results is None else results
    other = fixture.api.call('POST', '/user/repos',
        {'name': 'd04-unknown', 'private': True, 'auto_init': True, 'default_branch': 'main'})
    unknown = SimpleNamespace(api=fixture.api, base='/repos/b05-owner/d04-unknown',
                              repo=other, url=fixture.url, actor=fixture.actor)
    fixture.api.call('PATCH', unknown.base, {'has_actions': True})
    candidate = b05.new_candidate(unknown, 'd04-unknown', 'success')
    ACTIVE['expected_repository'] = {'instance_url': fixture.url, 'id': fixture.repo['id'],
        'owner': 'b05-owner', 'name': 'reviewed-fixed', 'full_name': 'b05-owner/reviewed-fixed'}
    try:
        results.append({'case': 'unknown-repository', **run_one(unknown, candidate, 'push',
            config, lock, local, runner, expect_refusal=True)})
    finally:
        ACTIVE.pop('expected_repository', None)
    # No uploaded code: a private fork contains exactly the already reviewed
    # source/workflow plus a fixed text marker. Grant read only to form the fork.
    fixture.api.call('PUT', fixture.base + '/collaborators/d04-outsider', {'permission': 'read'})
    token = fixture.cli(['admin', 'user', 'generate-access-token', '--username', 'd04-outsider',
        '--token-name', 'd04-fork-setup', '--scopes', 'all', '--raw']).strip()
    outsider = b05.API(fixture.url, token)
    fork = outsider.call('POST', fixture.base + '/forks', {'name': 'd04-reviewed-fork'})
    fork_base = '/repos/' + fork['full_name']
    outsider.call('POST', fork_base + '/contents/fork-data.txt', {'branch': 'main', 'message': 'Harmless D04 fork',
        'content': base64.b64encode(b'D04 fixed harmless fork marker\n').decode()})
    head = outsider.call('GET', fork_base + '/branches/main')['commit']['id']
    fixture.cli(['manager', 'flush-queues', '--timeout', '30s'])
    pr = outsider.call('POST', fixture.base + '/pulls',
        {'head': 'd04-outsider:main', 'base': 'main', 'title': 'D04 fixed fork must be refused'})
    # A real non-author approval cannot turn this foreign provenance into an
    # approved execution candidate. It does not inject any secret into the job.
    fixture.api.call('POST', fixture.base + '/pulls/' + str(pr['number']) + '/reviews',
                     {'event': 'APPROVED', 'body': 'Review harmless text only; no execution privilege grant'})
    original = fixture.api.call('GET', fixture.base + '/branches/main')['commit']['id']
    candidate = {'head': head, 'mode': 'success', 'workflow': demo.workflow('success', pull_only=True),
                 'workflow_commit': [original, head], 'branch': 'main', 'pr_id': pr['number']}
    queued = wait_queued(fixture, candidate, 'pull_request')[0]
    demo.require(type(queued.get('id')) is int and queued['id'] > 0, 'invalid fork native run identity')
    before_approval = {k: queued.get(k) for k in ('id', 'head_sha', 'event', 'status', 'conclusion')}
    # A code-review approval is separate from Gitea's Actions approval. Exercise
    # the actual approval endpoint while retaining the controller's fork deny.
    approved = fixture.api.call('POST', fixture.base + '/actions/runs/' + str(queued['id']) + '/approve', {})
    demo.require(approved.get('id') == queued['id'] and approved.get('head_sha') == head,
                 'fork approval response candidate drift')
    case = run_one(fixture, candidate, 'pull_request', config, lock, local, runner, expect_refusal=True)
    results.append({'case': 'fork-after-human-style-review', 'review_type': 'temporary non-author fixture account',
                    'approval_is_not_task_review': True, 'before_native_approval': before_approval,
                    'native_approval': {'run_id': approved['id'], 'head_sha': head,
                                        'status': approved.get('status'), 'result': 'API_APPROVED_NOT_PRIVILEGE_GRANT'}, **case})
    return results


def extra_lifecycle(config, local):
    """Real create/start errors, controller restart; never fail the host/runtime."""
    state = local / 'fault-state'
    binding = {'task_id': 'd04-fixed-lifecycle'}
    def gate(value, mode):
        demo.require(value == binding and mode in {'sleep', 'success'}, 'unknown fault probe')
        return {'admitted': True, 'scope': 'reviewed B05 sample only'}
    for stage in ('create', 'start'):
        controller = ActionsSampleController(local / 'controller.json', state,
                         admission_gate=gate, bundle_root=b05.ROOT)
        controller.startup_recover()


        def failure(argv, **kwargs):
            if argv[3:4] == [stage]:
                # create error is injected AFTER a real container was created.
                if stage == 'create':
                    original = subprocess.run(argv, **kwargs)
                    demo.require(original.returncode == 0, 'real create failed')
                return subprocess.CompletedProcess(argv, 1, '', 'controlled CLI response fault')
            return subprocess.run(argv, **kwargs)
        controller.runner = failure
        report = controller.run_sample('d04-' + stage + '-fault', 'success', binding)
        demo.require(report['execution']['status'] == 'failed' and report['cleanup']['status'] == 'clean'
                     and not controller._inventory(), 'startup fault residue')
        FAULTS.append({'case': stage + '-failure', 'report': report})
    # Kill only a child trusted controller once its own reviewed sleep job runs.
    child_code = ('import sys; from pathlib import Path; sys.path.insert(0,' + repr(str(b05.ROOT)) + '); '
        'from actions_samples import ActionsSampleController; '
        'c=ActionsSampleController(Path(' + repr(str(local / 'controller.json')) + '),Path(' + repr(str(state)) + '),'
        'admission_gate=lambda b,m:{"admitted":True},bundle_root=Path(' + repr(str(b05.ROOT)) + ')); '
        'c.run_sample("d04-controller-restart","sleep",{"fixed":"reviewed"})')
    controller.runner = subprocess.run
    process = subprocess.Popen([sys.executable, '-c', child_code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        def running():
            journal = state / 'journal.json'
            return journal.exists() and json.loads(journal.read_text()).get('phase') == 'running'
        b05.wait_for(running, timeout=4)
        process.kill()
        process.wait(timeout=3)
        demo.require(len(controller._inventory()) == 1, 'expected one owned orphan')
        recovered = controller.startup_recover()
        demo.require(len(recovered) == 1 and not controller._inventory(), 'controller restart did not recover')
        FAULTS.append({'case': 'controller-restart', 'recovered': recovered, 'remaining': 0})
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=3)
        controller.startup_recover()


def runner_restart_case(fixture, config, lock, local, runner):
    """Kill only the current trusted Runner; require cleanup and a fresh identity."""
    original_popen = subprocess.Popen
    def captured_popen(argv, *args, **kwargs):
        process = original_popen(argv, *args, **kwargs)
        if type(argv) is list and argv[0] == str(runner) and argv[-2:] == ['daemon', '--once']:
            ACTIVE['native_runner_process'] = process
        return process
    result = {'case': 'native-runner-restart', 'result': 'FAIL'}
    ACTIVE.update(runner_crash=True, runner_crash_observed=None)
    try:
        subprocess.Popen = captured_popen
        candidate = b05.new_candidate(fixture, 'd04-runner-crash', 'sleep')
        try:
            report = run_one(fixture, candidate, 'push', config, lock, local, runner)
            result['interrupted_job'] = report
        except (demo.Refused, b05.LifecycleRefused) as exc:
            result['interrupted_runner_suite_error'] = str(exc)
            records = sorted(local.glob('final-task-*.json'), key=lambda p: p.stat().st_mtime_ns)
            demo.require(records, 'interrupted Runner cleanup receipt missing')
            report = json.loads(records[-1].read_text())
            demo.require(report['binding']['head_sha'] == candidate['head'], 'interrupted receipt candidate mismatch')
            result['interrupted_job'] = report
        result['interruption'] = ACTIVE.get('runner_crash_observed')
        demo.require(result['interruption'] is not None, 'Runner crash did not occur')
    finally:
        subprocess.Popen = original_popen
        ACTIVE['runner_crash'] = False
        ACTIVE.pop('native_runner_process', None)
    # A new repo-scoped ephemeral registration must execute another exact job.
    candidate = b05.new_candidate(fixture, 'd04-after-runner-restart', 'success')
    result['fresh_runner_job'] = run_one(fixture, candidate, 'push', config, lock, local, runner)
    old = result['interrupted_job']
    previous = old.get('runner_before_start', [])
    fresh = result['fresh_runner_job'].get('runner_before_start', [])
    result['fresh_runner_identity'] = (len(previous) == len(fresh) == 1
        and previous[0]['id'] != fresh[0]['id'] and previous[0]['name'] != fresh[0]['name'])
    native = fixture.api.call('GET', fixture.base + '/actions/runs/' + old['run_id'])
    result['interrupted_native_run'] = {k: native.get(k) for k in ('id', 'head_sha', 'event', 'status', 'conclusion')}
    result['result'] = 'PASS' if (result['fresh_runner_identity']
        and old['cleanup']['status'] == 'clean' and old['policy_status'] == 'deny'
        and old['runner_credential_revocation']['result'] == 'PASS_SERVER_REJECTED'
        and result['fresh_runner_job']['policy_status'] == 'pass'
        and old['environment_id'] != result['fresh_runner_job']['environment_id']
        and native.get('status') == 'completed' and native.get('conclusion') in {'failure', 'cancelled'}) else 'FAIL'
    return result

def suite(report_path):
    demo.require(os.geteuid() == 0 and HERE == Path('/opt/luojia/d04-review-20261115/tests/integration/ci_isolation'),
                 'designated reviewed D04 demo deployment required')
    root = HERE.parents[2]
    local = root / ('.local-run-' + secrets.token_hex(5))
    local.mkdir(mode=0o700)
    _, before = b04.platform_snapshot()
    fixture = b05.Fixture(local)
    network_name = 'luojia-d04-fixture-' + secrets.token_hex(5)
    network_id = None
    result = {'version': VERSION, 'result': 'FAIL', 'cases': [], 'observations': OBSERVATIONS,
              'control_plane_token_probes': TOKEN_PROBES, 'faults': FAULTS,
              'known_runtime_network_defect': True, 'operation_failures': [],
              'scope': 'single-host reviewed harmless samples; not a merge permit'}
    original_gate, original_controller = demo.TaskGate, b05.ActionsSampleController
    original_command = demo.command
    try:
        # The existing default docker0 is broken after B04 runtime restart.
        # Use a task-owned network for this trusted temporary Gitea only; record
        # that workaround separately. Every CI job still uses network=none.
        network_id = original_command(b05.DOCKER + ['network', 'create',
            '--label', 'org.luojia.task=T-D04', '--label', 'org.luojia.fixture=' + network_name,
            network_name]).strip()
        def fixture_command(argv, **kwargs):
            if argv[:4] == b05.DOCKER + ['run']:
                demo.require('--name' in argv and argv[argv.index('--name') + 1] == fixture.name,
                             'only exact trusted fixture may use D04 network')
                argv = argv[:4] + ['--network', network_id] + argv[4:]
            return original_command(argv, **kwargs)
        demo.command = fixture_command
        result['fixture_network_workaround'] = {'id': network_id, 'name': network_name, 'internal': False,
            'reason': 'platform docker0 missing after private runtime restart; unresolved B defect',
            'job_network_unchanged': 'none'}
        config = b05.prepare_sample(local)
        runner = DEPLOY / '.local/gitea-runner-6.0.0'
        lock = b05.tool_lock(config, runner)
        result['tool_lock'] = lock
        fixture.start()
        ACTIVE['fixture'] = fixture
        # Private cross-repository canary has a distinct owner and no job ACL.
        fixture.cli(['admin', 'user', 'create', '--username', 'd04-outsider', '--email', 'd04@example.invalid',
                     '--password', secrets.token_hex(32), '--must-change-password=false'])
        fixture.api.call('POST', '/admin/users/d04-outsider/repos',
                         {'name': 'private-canary', 'private': True, 'auto_init': True})
        result['permission_route_controls'] = permission_routes(fixture)
        result['fixture'] = {'url': fixture.url, 'repository_id': fixture.repo['id'],
                             'repository': fixture.repo['full_name'], 'image': fixture.image,
                             'actual_version': fixture.actual_version}
        demo.TaskGate, b05.ActionsSampleController = ObservedGate, ObservedController
        with b04.canary() as canary:
            project, snapshot = b04.platform_snapshot()
            network = project + '_data'
            ACTIVE['targets'] = [{'name': 'platform_database', 'host': snapshot['postgres']['networks'][network], 'port': 5432},
                {'name': 'platform_admin', 'host': snapshot['gitea']['networks'][network], 'port': 3000},
                {'name': 'instance_metadata', 'host': '100.100.100.200', 'port': 80}, canary]
            result['control_plane_reachability'] = b04.manage.control_plane_reachability(ACTIVE['targets'])
            for name, mode, options in [
                ('success', 'success', {}), ('failure', 'failure', {}), ('timeout', 'sleep', {}),
                ('cancel', 'sleep', {'cancel': True}),
                ('native-cancel-only', 'sleep', {'cancel': True, 'native_cancel_only': True}),
                ('cleanup-failure', 'success', {'cleanup_fault': True}),
            ]:
                candidate = b05.new_candidate(fixture, 'd04-' + name, mode)
                case = run_one(fixture, candidate, 'push', config, lock, local, runner, **options)
                result['cases'].append({'case': name, **case})
                demo.private_json(report_path, result)
            try:
                result['runner_restart'] = runner_restart_case(fixture, config, lock, local, runner)
            except (demo.Refused, b05.LifecycleRefused) as exc:
                result['operation_failures'].append({'case': 'native-runner-restart', 'result': 'FAIL', 'reason': str(exc),
                    'diagnostic': ACTIVE.get('runner_crash_diagnostic'),
                    'interruption': ACTIVE.get('runner_crash_observed')})
            extra_lifecycle(config, local)
            result['admission_negatives'] = []
            for name, unknown, tamper in [('unknown-sha', True, None), ('workflow-tamper', False, b'{"on":["push"],"jobs":{"sample":{"runs-on":"luojia-b05-reviewed","steps":[{"run":"printf harmless-unreviewed"}]}}}')]:
                candidate = b05.new_candidate(fixture, 'd04-' + name, 'success', server_workflow=tamper)
                case = run_one(fixture, candidate, 'push', config, lock, local, runner,
                               expect_refusal=True, unknown_sha=unknown)
                result['admission_negatives'].append({'case': name, **case})
            try:
                candidate = b05.new_pr_candidate(fixture)
                result['cases'].append({'case': 'pull-request-success',
                    'preparation': candidate.get('preparation'),
                    **run_one(fixture, candidate, 'pull_request', config, lock, local, runner)})
            except demo.Refused as exc:
                result['operation_failures'].append({'case': 'pull-request-success', 'result': 'FAIL',
                    'reason': str(exc), 'duplicate_candidates': ACTIVE.pop('duplicate_candidates', [])})
            try:
                foreign_candidates(fixture, config, lock, local, runner, result['admission_negatives'])
            except demo.Refused as exc:
                result['operation_failures'].append({'case': 'foreign-candidate-admission', 'result': 'FAIL',
                    'reason': str(exc), 'duplicate_candidates': ACTIVE.pop('duplicate_candidates', [])})
        result['result'] = 'FAIL' if (result['known_runtime_network_defect'] or result['operation_failures']
                                    or result.get('runner_restart', {}).get('result') != 'PASS'
                                    or any(c.get('native_cancel_linkage') == 'FAIL' for c in result['cases'])
                                    or not TOKEN_PROBES or not all(
                                        p['http_status']['cross_repository_read'] in {401, 403, 404}
                                        and p['http_status']['settings'] in {401, 403, 404}
                                        for p in TOKEN_PROBES)) else 'PASS'
        result['native_token_least_privilege'] = bool(TOKEN_PROBES) and all(p['all_denied'] for p in TOKEN_PROBES)
        result['native_token_constraint'] = 'CONTROL_PLANE_ONLY; NEVER_INJECT_INTO_JOB'
    except Exception as exc:
        result['error'] = {'class': type(exc).__name__, 'reason': str(exc) if isinstance(exc, demo.Refused) else 'private diagnostic retained'}
        raise
    finally:
        demo.TaskGate, b05.ActionsSampleController = original_gate, original_controller
        result['cleanup_errors'] = []
        try:
            result['fixture_cleanup'] = fixture.close()
        except Exception as exc:
            result['cleanup_errors'].append({'stage': 'fixture', 'class': type(exc).__name__})
        if network_id:
            try:
                network = json.loads(original_command(b05.DOCKER + ['network', 'inspect', network_id]))[0]
                demo.require(network['Id'] == network_id and network['Name'] == network_name
                    and network['Labels'].get('org.luojia.task') == 'T-D04'
                    and network['Labels'].get('org.luojia.fixture') == network_name
                    and not network.get('Containers'), 'fixture network ownership/residue mismatch')
                original_command(b05.DOCKER + ['network', 'rm', network_id])
                result['fixture_network_cleanup'] = {'removed': True, 'residue': False}
            except Exception as exc:
                result['cleanup_errors'].append({'stage': 'fixture_network', 'class': type(exc).__name__})
        demo.command = original_command
        try:
            _, after = b04.platform_snapshot()
            result['platform_unchanged_and_healthy'] = before == after
            result['runtime_remaining'] = demo.command(b05.PRIVATE + ['ps', '-aq']).split()
            demo.require(before == after and not result['runtime_remaining'], 'platform health or runtime residue failed')
        except Exception as exc:
            result['cleanup_errors'].append({'stage': 'final_snapshot', 'class': type(exc).__name__})
        if result['cleanup_errors']:
            result['result'] = 'FAIL'
        result['finished_at_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        result['observer_sha256'] = hashlib.sha256((HERE / 'job_probe.py').read_bytes()).hexdigest()
        result['harness_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        result['helper_sha256'] = hashlib.sha256((b05.ROOT / 'demo.py').read_bytes()).hexdigest()
        if ACTIVE.get('observation_failure'):
            result['observation_failure'] = ACTIVE['observation_failure']
        demo.private_json(report_path, result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    try:
        output = suite(args.report)
        print(json.dumps({'result': output['result'], 'cases': len(output['cases'])}))
        raise SystemExit(0 if output['result'] == 'PASS' else 1)
    except Exception as exc:
        print(json.dumps({'result': 'FAIL', 'error_class': type(exc).__name__}))
        raise SystemExit(2)
