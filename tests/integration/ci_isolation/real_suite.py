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
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import stat
import sys
import threading
import time
from types import SimpleNamespace
from datetime import datetime, timezone
from session_receipt import SessionReceipt, bind_receipt
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
DEPLOY = HERE.parents[2]
sys.path.insert(0, str(DEPLOY / 'infra/runner'))
import actions_suite as b05
import actions_demo as demo
import demo as b04
from actions_samples import ActionsSampleController

# Use the exact task-owned export rather than overwrite a concurrent B05 copy.
demo.DEPLOY = DEPLOY
demo.PYTHON = sys.executable
demo.ROOT = b05.ROOT
b05.DEPLOY = DEPLOY

VERSION = 'd04-real-isolation-v1'
ACTIVE = {}
OBSERVATIONS = []
TOKEN_PROBES = []
FAULTS = []
B04_ROOT = Path('/opt/luojia/b04-demo/infra/runner')


def source_identity(root=DEPLOY):
    """Refuse stale imports and dirty/unowned exports before any dynamic work."""
    demo.require(os.geteuid() == 0 and root.parent == Path('/tmp')
                 and re.fullmatch(r'luojia-d04-[A-Za-z0-9_-]+', root.name)
                 and not (root / '.git').is_symlink()
                 and root.stat().st_uid == 0 and root.stat().st_mode & 0o077 == 0,
                 'fresh private reviewed D04 source export required')
    source = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True, timeout=10).strip()
    dirty = subprocess.check_output(['git', 'status', '--porcelain'], cwd=root, text=True, timeout=10)
    demo.require(len(source) == 40 and all(c in '0123456789abcdef' for c in source) and not dirty,
                 'clean committed D04 source required')
    for module in (b05, demo, b04):
        demo.require(Path(module.__file__).resolve().parent == root / 'infra/runner',
                     'D04 imported a different Runner source')
    return {'source_commit': source, 'runner_source_root': str(root / 'infra/runner'),
            'python': sys.executable}


def load_runtime_guard(source_root=B04_ROOT):
    spec = importlib.util.spec_from_file_location('d04_deployed_runtime_guard', source_root / 'restart_probe.py')
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    return guard


def validate_host_network(receipt, guard):
    demo.require(type(receipt) is dict and receipt.get('unchanged') is True and receipt.get('differences') == [],
                 'runtime host network missing or changed')
    before, after = receipt['before'], receipt['after']
    required = {'version', 'platform', 'links', 'addresses', 'routes', 'ipv6_routes',
                'routing_rules', 'ipv6_routing_rules', 'networks', 'firewall'}
    for snapshot in (before, after):
        demo.require(type(snapshot) is dict and required <= set(snapshot)
            and snapshot['version'] == 'b04-host-network-snapshot-v1' and snapshot['links'] and snapshot['networks']
            and set(snapshot['platform']) == {'gitea', 'postgres', 'caddy'}
            and all(x.get('healthy') is True and x.get('id') for x in snapshot['platform'].values()),
            'runtime host network snapshot coverage incomplete')
    demo.require(guard.network_diff(before, after) == [], 'runtime host network comparison contradicts unchanged claim')
    controls = receipt['default_bridge_control']
    for phase in ('before', 'after'):
        control = controls[phase]
        demo.require(control.get('result') == 'PASS' and control.get('connected') is True
            and control.get('container_removed') is True and control.get('residue') is False
            and control.get('canary_listener_closed') is True
            and any(link.get('ifname') == control.get('interface') for link in receipt[phase]['links']),
            'runtime platform default bridge positive control incomplete')


def validate_runtime_evidence(path, *, source_root=B04_ROOT, guard=None, now=None):
    """Accept only a current, root-controlled restart proof bound to live files."""
    guard = load_runtime_guard(source_root) if guard is None else guard
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        metadata = os.fstat(fd)
        demo.require(stat.S_ISREG(metadata.st_mode) and metadata.st_uid == os.geteuid()
            and metadata.st_mode & 0o022 == 0 and metadata.st_nlink == 1 and metadata.st_size <= 8 * 1024**2,
            'runtime evidence must be bounded owned regular nonwritable material')
        raw = os.read(fd, 8 * 1024**2 + 1)
    finally:
        os.close(fd)
    demo.require(len(raw) <= 8 * 1024**2, 'runtime evidence exceeds bound')
    def unique(pairs):
        value = {}
        for key, item in pairs:
            demo.require(key not in value, 'duplicate runtime evidence key')
            value[key] = item
        return value
    report = json.loads(raw, object_pairs_hook=unique,
                        parse_constant=lambda value: (_ for _ in ()).throw(ValueError('nonfinite runtime evidence')))
    demo.require(type(report) is dict and report.get('ok') is True
        and report.get('daemon_restarted') == 'luojia-b04-docker.service'
        and report.get('source_unchanged') is True, 'successful dedicated runtime restart proof required')
    sources = guard.deployed_source_sha256(source_root)
    demo.require(report.get('source_sha256') == sources, 'runtime restart proof source/config/unit drift')
    observed = datetime.fromisoformat(report['finished_at_utc'].replace('Z', '+00:00'))
    age = ((now or datetime.now(timezone.utc)) - observed).total_seconds()
    demo.require(0 <= age < 86400, 'runtime restart proof is future or stale')
    demo.require(report.get('platform_unchanged_and_healthy') is True and report.get('remaining_owned_containers') == 0,
                 'runtime restart proof health/cleanup failed')
    validate_host_network(report['host_network'], guard)
    return {'sha256': hashlib.sha256(raw).hexdigest(), 'source_sha256': sources,
            'finished_at_utc': report['finished_at_utc'], 'result': 'PASS', 'host_network_unchanged': True}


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


def token_probe_complete(probe):
    """An HTTP failure/unknown response cannot establish token permissions."""
    denied = {401, 403, 404}
    codes = probe.get('http_status')
    return (probe.get('location') == 'trusted_control_plane_only' and type(codes) is dict
            and set(codes) == {'cross_repository_read', 'write_status', 'write_refs', 'settings'}
            and all(type(code) is int for code in codes.values())
            and codes['cross_repository_read'] in denied and codes['settings'] in denied
            and codes['write_status'] in denied | {201} and codes['write_refs'] in denied | {201}
            and probe.get('all_denied') is all(code in denied for code in codes.values()))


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
    def __init__(self):
        super().__init__()
        self.trusted_cancel_signals = self.failed_closed_signals = self.non_adapter_signals_blocked = 0

    def set(self):
        caller = sys._getframe(1)
        adapter = caller.f_locals.get('self')
        if (caller.f_code is demo.NativeCancellation._refresh.__code__
                and isinstance(adapter, demo.NativeCancellation) and adapter.event is self):
            if adapter.cancelled:
                self.trusted_cancel_signals += 1
            if adapter.failed:
                self.failed_closed_signals += 1
            return super().set()
        self.non_adapter_signals_blocked += 1
        if caller.f_code.co_name == 'run_candidate':
            ACTIVE['synthetic_cancel_suppressed'] = True

    def receipt(self):
        return {'version': 'd04-native-cancel-source-v1', 'installed': True,
                'trusted_cancel_signals': self.trusted_cancel_signals,
                'failed_closed_signals': self.failed_closed_signals,
                'non_adapter_signals_blocked': self.non_adapter_signals_blocked}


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
            self.cancel_events[task['id']] = ACTIVE['native_cancel_event'] = NoSyntheticCancel()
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
    ACTIVE.pop('session_cleanup_receipt', None)
    ACTIVE.pop('native_cancel_event', None)
    wait_queued(fixture, candidate, event)
    ACTIVE.update(token_observed=False, native_cancel_only=options.pop('native_cancel_only', False),
                  synthetic_cancel_suppressed=False)
    with SessionReceipt(local / 'session-cleanup.json') as receipt:
        try:
            result = b05.run_candidate(fixture, candidate, event, config, lock, local, runner, **options)
        finally:
            # Run even after the expected native Runner interruption. Missing,
            # stale or failed final cleanup cannot become that expected exit.
            ACTIVE['session_cleanup_receipt'] = receipt.collect()
    bind_receipt(result, ACTIVE['session_cleanup_receipt'])
    if ACTIVE['native_cancel_only']:
        result['synthetic_cancel_suppressed'] = ACTIVE['synthetic_cancel_suppressed']
        result['synthetic_cancel_guard_installed'] = True
        result['native_cancel_guard'] = ACTIVE['native_cancel_event'].receipt()
        proof = result['native_cancel_guard']
        result['native_cancel_linkage'] = 'PASS' if (result['execution']['status'] == 'cancelled'
            and proof['trusted_cancel_signals'] > 0 and proof['failed_closed_signals'] == 0
            and result.get('native_cancellation') == {'source': 'trusted_exact_native_run', 'result': 'CANCELLED'}) else 'FAIL'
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
            bind_receipt(report, ACTIVE.get('session_cleanup_receipt', {}))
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

def suite(report_path, runtime_evidence):
    identity = source_identity()
    root = DEPLOY
    local = root / '.local' / ('d04-run-' + secrets.token_hex(5))
    local.mkdir(mode=0o700, parents=True)
    before = None
    guard = None
    network_before = None
    operations_ok = False
    fixture_started = False
    fixture = b05.Fixture(local, network_mode='bridge')
    result = {'version': VERSION, **identity, 'result': 'FAIL', 'cases': [], 'observations': OBSERVATIONS,
              'control_plane_token_probes': TOKEN_PROBES, 'faults': FAULTS,
              'known_runtime_network_defect': None, 'operation_failures': [],
              'scope': 'single-host reviewed harmless samples; not a merge permit'}
    original_gate, original_controller = demo.TaskGate, b05.ActionsSampleController
    try:
        guard = load_runtime_guard()
        result['runtime_evidence'] = validate_runtime_evidence(runtime_evidence, guard=guard)
        result['runtime_evidence_sha256'] = result['runtime_evidence']['sha256']
        bridge_before = guard.verify_default_bridge_control()
        network_before = guard.collect_settled_network_snapshot()
        result['host_network'] = {'before': network_before, 'after': None, 'unchanged': False,
            'differences': None, 'default_bridge_control': {'before': bridge_before, 'after': None}}
        _, before = b04.platform_snapshot()
        config = b05.prepare_sample(local)
        runner = DEPLOY / '.local/gitea-runner-6.0.0'
        lock = b05.tool_lock(config, runner)
        result['tool_lock'] = lock
        fixture_started = True
        fixture.start()
        item = json.loads(demo.command(b05.DOCKER + ['inspect', fixture.container_id]))[0]
        demo.require(set(item['NetworkSettings']['Networks']) == {'bridge'},
                     'temporary Gitea must use the real platform default bridge')
        result['fixture_network'] = {'mode': 'bridge', 'network_names': ['bridge'],
            'network_id': item['NetworkSettings']['Networks']['bridge']['NetworkID'],
            'container_id': fixture.container_id, 'daemon': 'platform'}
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
        operations_ok = not (result['operation_failures']
                                    or result.get('runner_restart', {}).get('result') != 'PASS'
                                    or any(c.get('native_cancel_linkage') == 'FAIL' for c in result['cases'])
                                    or not TOKEN_PROBES or not all(token_probe_complete(p) for p in TOKEN_PROBES))
        result['native_token_least_privilege'] = bool(TOKEN_PROBES) and all(p['all_denied'] for p in TOKEN_PROBES)
        result['native_token_constraint'] = 'CONTROL_PLANE_ONLY; NEVER_INJECT_INTO_JOB'
    except Exception as exc:
        result['error'] = {'class': type(exc).__name__, 'reason': str(exc) if isinstance(exc, demo.Refused) else 'required check raised an exception'}
        raise
    finally:
        demo.TaskGate, b05.ActionsSampleController = original_gate, original_controller
        result['cleanup_errors'] = []
        if fixture_started:
            try:
                result['fixture_cleanup'] = fixture.close()
            except Exception as exc:
                result['cleanup_errors'].append({'stage': 'fixture', 'class': type(exc).__name__})
        if network_before is not None:
            try:
                # Snapshot only after the real default-bridge fixture is gone.
                bridge_after = guard.verify_default_bridge_control()
                network_after = guard.collect_settled_network_snapshot()
                result['host_network']['after'] = network_after
                differences = guard.network_diff(network_before, network_after)
                result['host_network'].update(differences=differences, unchanged=not differences)
                result['host_network']['default_bridge_control']['after'] = bridge_after
                validate_host_network(result['host_network'], guard)
                current_proof = validate_runtime_evidence(runtime_evidence, guard=guard)
                demo.require(current_proof == result['runtime_evidence'], 'runtime proof changed during D04 suite')
                result['known_runtime_network_defect'] = not (result['host_network']['unchanged'] is True
                                                             and current_proof['result'] == 'PASS')
            except Exception as exc:
                result['known_runtime_network_defect'] = True
                result['cleanup_errors'].append({'stage': 'host_network', 'class': type(exc).__name__})
        if before is not None:
            try:
                _, after = b04.platform_snapshot()
                result['platform_unchanged_and_healthy'] = before == after
                result['runtime_remaining'] = demo.command(b05.PRIVATE + ['ps', '-aq']).split()
                demo.require(before == after and not result['runtime_remaining'], 'platform health or runtime residue failed')
            except Exception as exc:
                result['cleanup_errors'].append({'stage': 'final_snapshot', 'class': type(exc).__name__})
        result['result'] = ('PASS' if operations_ok and 'error' not in result and not result['cleanup_errors']
                            and result['known_runtime_network_defect'] is False else 'FAIL')
        result['finished_at_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        result['observer_sha256'] = hashlib.sha256((HERE / 'job_probe.py').read_bytes()).hexdigest()
        result['harness_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        result['session_receipt_sha256'] = hashlib.sha256((HERE / 'session_receipt.py').read_bytes()).hexdigest()
        result['helper_sha256'] = hashlib.sha256((b05.ROOT / 'demo.py').read_bytes()).hexdigest()
        if ACTIVE.get('observation_failure'):
            result['observation_failure'] = ACTIVE['observation_failure']
        demo.private_json(report_path, result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True, type=Path)
    parser.add_argument('--runtime-evidence', required=True, type=Path)
    args = parser.parse_args()
    try:
        output = suite(args.report, args.runtime_evidence)
        print(json.dumps({'result': output['result'], 'cases': len(output['cases'])}))
        raise SystemExit(0 if output['result'] == 'PASS' else 1)
    except Exception as exc:
        print(json.dumps({'result': 'FAIL', 'error_class': type(exc).__name__}))
        raise SystemExit(2)
