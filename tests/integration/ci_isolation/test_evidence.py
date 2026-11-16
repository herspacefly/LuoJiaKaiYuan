"""Synthetic audit mutations only; these data are never integration evidence."""
import copy
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('d04_delivery_audit', Path(__file__).with_name('check_delivery.py'))
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)
NOW = datetime(2026, 11, 15, 6, tzinfo=timezone.utc)
STAMP = '2026-11-15T05:00:00Z'


def synthetic():
    hashes = {name: {f: 'a' * 64 for f in files} for name, files in
              (('b04-demo', audit.B04_FILES), ('b05-demo', audit.B05_FILES),
               ('d04', ('real_suite.py', 'job_probe.py', 'collect_environment.py')))}
    hashes['b04_driver_sha256'] = 'a' * 64
    runtime = {'platform': {'ID': 'synthetic-platform'}, 'execution': {'ID': 'synthetic-execution',
        'DockerRootDir': '/var/lib/luojia-b04', 'Containerd': {'Address': '/run/luojia-b04/containerd.sock',
        'Namespaces': {'Containers': 'luojia-b04', 'Plugins': 'luojia-b04-plugins'}}}}
    env = {'version': 'd04-environment-v1', 'observed_at_utc': STAMP, 'runtime': runtime,
        'source_sha256': {'b04-demo': hashes['b04-demo'], 'b05-demo': hashes['b05-demo']}, 'runtime_remaining': [],
        'runner_sha256': audit.RUNNER_SHA, 'memory_available_bytes': 2 * 1024**3,
        'execution_disk': {'total_bytes': 2 * 1024**3, 'available_bytes': 1024**3},
        'execution_slice_cgroup': {'memory/memory.limit_in_bytes': '1073741824',
            'cpu/cpu.cfs_quota_us': '75000', 'cpu/cpu.cfs_period_us': '100000', 'pids/pids.max': '256'},
        'collector_sha256': 'a' * 64}
    network = [{'name': n, 'denied': True, 'reachable': True} for n in sorted(audit.DENIALS)]
    clean = {'status': 'clean', 'residue': False, 'container_removed': True}
    probe = {'denial_targets': network, 'identity': {'uid': 65532, 'gid': 65532}, 'ok': True,
        'marker': {'existed_before': False, 'written_and_read_back': True},
        'forbidden_paths_present': {p: False for p in audit.FORBIDDEN}}
    runs = [{'environment_id': str(i) * 32, 'execution': {'status': status}, 'cleanup': clean,
             'report': copy.deepcopy(probe)} for i, status in enumerate(
             ['succeeded', 'succeeded', 'succeeded', 'timed_out', 'cancelled'], 1)]
    runs[2]['report'] = {'checks': {n: {'enforced': True} for n in ('cpu', 'memory', 'pids', 'disk')}}
    b04 = {'ok': True, 'platform_unchanged_and_healthy': True, 'canary_listener_closed': True,
           'remaining_owned_containers': 0, 'control_plane_targets': network, 'runs': runs}
    restart = {'ok': True, 'orphan_count_before_restart': 1, 'controller_killed_only': True,
        'remaining_owned_containers': 0, 'platform_unchanged_and_healthy': True,
        'automatic_recovery': {'recovered': [{'cleanup': clean}]},
        'automatic_recovery_unit': {'Result': 'success'}}
    host = {'version': 'b04-host-network-snapshot-v1',
        'platform': {name: {'id': 'synthetic-' + name, 'healthy': True} for name in ('gitea', 'postgres', 'caddy')},
        'links': [{'ifindex': 7, 'ifname': 'docker0', 'address': '02:00:00:00:00:07', 'mtu': 1500,
                   'flags': ['BROADCAST', 'MULTICAST', 'UP'], 'operstate': 'DOWN'}],
        'addresses': [], 'routes': [], 'ipv6_routes': [],
        'routing_rules': [], 'ipv6_routing_rules': [], 'networks': [{'Name': 'bridge', 'Id': 'c' * 64,
            'Driver': 'bridge', 'Scope': 'local', 'Containers': {}, 'EnableIPv6': False,
            'Options': {'com.docker.network.bridge.name': 'docker0'},
            'IPAM': {'Driver': 'default', 'Options': None, 'Config': [{'Subnet': '172.17.0.0/16', 'Gateway': '172.17.0.1'}]}}], 'firewall': {}}
    bridge_control = {'result': 'PASS', 'interface': 'docker0', 'connected': True,
                      'container_removed': True, 'residue': False, 'canary_listener_closed': True}
    ipv4_routes = [
        {'dst': '172.17.0.0/16', 'dev': 'docker0', 'protocol': 'kernel', 'scope': 'link', 'prefsrc': '172.17.0.1', 'flags': ['linkdown']},
        {'type': 'broadcast', 'dst': '172.17.0.0', 'dev': 'docker0', 'table': 'local', 'protocol': 'kernel', 'scope': 'link', 'prefsrc': '172.17.0.1', 'flags': ['linkdown']},
        {'type': 'local', 'dst': '172.17.0.1', 'dev': 'docker0', 'table': 'local', 'protocol': 'kernel', 'scope': 'host', 'prefsrc': '172.17.0.1', 'flags': []},
        {'type': 'broadcast', 'dst': '172.17.255.255', 'dev': 'docker0', 'table': 'local', 'protocol': 'kernel', 'scope': 'link', 'prefsrc': '172.17.0.1', 'flags': ['linkdown']}]
    idle = {'result': 'PASS', 'timeout_seconds': 5, 'network_id': 'c' * 64,
        'expected_network': copy.deepcopy(host['networks'][0]), 'expected_link': copy.deepcopy(host['links'][0]),
        'elapsed_seconds': .1, 'observations': [{'elapsed_seconds': .1, 'network': copy.deepcopy(host['networks']),
            'link': copy.deepcopy(host['links']), 'ports': [], 'ipv4_routes': ipv4_routes, 'ipv6_routes': [],
            'ipv4_routes_all': copy.deepcopy(ipv4_routes), 'ipv6_routes_all': [], 'idle': True}]}
    bridge_control.update(idle_before=copy.deepcopy(idle), idle_after=copy.deepcopy(idle))
    network_receipt = {'before': host, 'after': copy.deepcopy(host), 'unchanged': True, 'differences': [],
                      'default_bridge_control': {'before': bridge_control, 'after': copy.deepcopy(bridge_control)}}
    restart.update(daemon_restarted='luojia-b04-docker.service', source_unchanged=True,
        source_sha256=hashes['b04-demo'], finished_at_utc=STAMP, host_network=copy.deepcopy(network_receipt))
    runtime_sha = audit.hashlib.sha256(json.dumps(restart, sort_keys=True).encode()).hexdigest()
    cases = []
    for i, (name, expected) in enumerate(audit.CASES.items(), 1):
        conclusion = ('cancelled' if name in {'cancel', 'native-cancel-only'} else
                      'success' if name in {'success', 'pull-request-success'} else 'failure')
        native = {'id': i, 'head_sha': '1' * 40, 'event': 'push', 'status': 'completed', 'conclusion': conclusion}
        case = {'case': name, 'execution': {'status': expected}, 'cleanup': clean,
            'environment_id': str(i) * 32, 'binding': {'head_sha': '1' * 40, 'event': 'push'},
            'run_id': str(i), 'task_id': i,
            'native_run': native, 'native_job': {**native, 'run_id': i}, 'sample_source_sha256': 'a' * 64,
            'policy_status': 'pass' if expected == 'succeeded' else 'deny',
            'sample_log': json.dumps({'identity': {'uid': 65532, 'gid': 65532},
                'marker': {'existed_before': False, 'written_and_read_back': True},
                'forbidden_environment_present': [], 'forbidden_paths_present': {p: False for p in audit.FORBIDDEN}}),
            'runner_ephemeral': True, 'native_workspace_cleanup': {'residue': False},
            'runner_credential_revocation': {'result': 'PASS_SERVER_REJECTED'},
            'native_log': {'contains_head_sha': True, 'contains_environment_id': True},
            'queue_before_start': {'head_sha': '1' * 40, 'status': 'queued'},
            'runner_before_start': [{'status': 'offline'}], 'trusted_luojia_ci': 'NOT_ISSUED'}
        if name == 'cleanup-failure':
            case.update(cleanup={'status': 'failed', 'residue': True}, policy_status='deny',
                paused_after_fault=True, new_job_while_paused='REFUSED', recovery=[{'cleanup': clean}])
        if name == 'native-cancel-only':
            case.update(synthetic_cancel_suppressed=True, native_cancel_linkage='PASS')
        if name in {'cancel', 'native-cancel-only'}:
            case['native_cancellation'] = {'source': 'trusted_exact_native_run', 'result': 'CANCELLED'}
        if name == 'pull-request-success':
            case['preparation'] = {'head_sha': '1' * 40, 'stage': 'head_push_queues_flushed_before_pr_creation',
                                   'timeout': '30s', 'blocking': True, 'result': 'COMPLETED'}
        cases.append(case)
    observation = {'network': network, 'ok': True, 'identity': {'uid': 65532, 'gid': 65532},
        'children_gone_after_cleanup': True, 'child_spawned': True, 'previous_child_marker': False,
        'credential_paths_checked': 2, 'readable_forbidden_paths': [], 'sensitive_environment_names': [],
        'limits_match_profile': True, 'parallel_job': 'REFUSED_BY_GLOBAL_LOCK',
        'cgroup': {'memory.max': '67108864', 'pids.max': '16', 'cpu.max': '25000 100000'},
        'container': {'host_config': {'ReadonlyRootfs': True, 'Privileged': False, 'NetworkMode': 'none', 'Binds': None,
            'Memory': 67108864, 'MemorySwap': 67108864, 'NanoCpus': 250000000, 'PidsLimit': 16,
            'CapDrop': ['ALL'], 'SecurityOpt': ['no-new-privileges:true'],
            'Tmpfs': {p: 'rw,noexec,nosuid,nodev,uid=65532,gid=65532,mode=0700,size=4194304' for p in ('/job', '/tmp')}},
            'image': 'sha256:' + 'a' * 64, 'mounts': []},
        'host_child_identities': [{'pid': 700, 'start_ticks': '100'}]}
    observations = []
    for index in (2, 3, 4):
        item = copy.deepcopy(observation)
        item['container']['environment_id'] = cases[index]['environment_id']
        observations.append(item)
    token = {'location': 'trusted_control_plane_only', 'all_denied': False,
        'http_status': {'cross_repository_read': 404, 'write_status': 201, 'write_refs': 201, 'settings': 403}}
    lock_files = set(audit.B05_FILES) - {'probe.py', 'restart_probe.py', 'admission-policy.json',
                                       'Dockerfile.probe', 'base-image.lock.json'}
    interrupted, fresh_runner = copy.deepcopy(cases[2]), copy.deepcopy(cases[0])
    interrupted['runner_before_start'] = [{'id': 801, 'name': 'synthetic-old-runner', 'status': 'offline'}]
    interrupted['runner_credential_revocation'].update(http_status=500, code='unknown')
    interrupted['run_id'] = '3'
    interrupted['binding']['event'] = 'push'
    interrupted['runner_native_recovery'] = {'version': 'tb05-interrupted-native-recovery-v1',
        'result': 'PASS', 'method': 'force-cancel', 'run_id': '3', 'head_sha': '1' * 40, 'event': 'push',
        'runner_exit_code': -9, 'cancel_wait_seconds': 2, 'force_wait_seconds': 2, 'api_timeout_seconds': .5,
        'original_error_class': 'Refused',
        'before': {'id': 3, 'head_sha': '1' * 40, 'event': 'push', 'status': 'in_progress', 'conclusion': None},
        'after': {'id': 3, 'head_sha': '1' * 40, 'event': 'push', 'status': 'completed', 'conclusion': 'cancelled'}}
    fresh_runner['runner_before_start'] = [{'id': 802, 'name': 'synthetic-fresh-runner', 'status': 'offline'}]
    real = {'result': 'PASS', 'known_runtime_network_defect': False, 'operation_failures': [],
        'cleanup_errors': [], 'runtime_remaining': [], 'platform_unchanged_and_healthy': True,
        'fixture_cleanup': {'container_removed': True, 'residue': False, 'partial_create_recovered': False}, 'finished_at_utc': STAMP,
        'harness_sha256': 'a' * 64, 'observer_sha256': 'a' * 64, 'helper_sha256': 'a' * 64,
        'runtime_evidence_sha256': runtime_sha,
        'runtime_evidence': {'sha256': runtime_sha, 'source_sha256': hashes['b04-demo'],
            'finished_at_utc': STAMP, 'result': 'PASS', 'host_network_unchanged': True},
        'host_network': copy.deepcopy(network_receipt),
        'fixture_network': {'mode': 'bridge', 'network_names': ['bridge'], 'network_id': 'c' * 64, 'daemon': 'platform'},
        'tool_lock': {'files': {f: 'a' * 64 for f in lock_files}, 'sample_image': 'sha256:' + 'a' * 64}, 'cases': cases,
        'admission_negatives': [{'case': n, 'result': 'PASS_REFUSED_BEFORE_EXECUTION',
            'containers_created': 0, 'runner_report_accepted': False} for n in sorted(audit.NEGATIVES)],
        'faults': [{'case': n, 'report': {'execution': {'status': 'failed'}, 'cleanup': clean}}
            for n in ('create-failure', 'start-failure')] +
            [{'case': 'controller-restart', 'recovered': [{'cleanup': clean}], 'remaining': 0}],
        'observations': observations, 'control_plane_reachability': network,
        'control_plane_token_probes': [copy.deepcopy(token) for _ in range(7)],
        'runner_restart': {'result': 'PASS', 'fresh_runner_identity': True,
            'interrupted_job': interrupted, 'fresh_runner_job': fresh_runner,
            'interrupted_native_run': copy.deepcopy(interrupted['runner_native_recovery']['after'])},
        'permission_route_controls': {'cross_repository_read': 200, 'write_status': 201, 'write_refs': 201, 'settings': 200}}
    fork = next(n for n in real['admission_negatives'] if n['case'] == 'fork-after-human-style-review')
    fork.update(native_run_id=301, head_sha='1' * 40, approval_is_not_task_review=True,
        review_type='temporary non-author fixture account',
        before_native_approval={'id': 301, 'head_sha': '1' * 40, 'event': 'pull_request', 'status': 'waiting', 'conclusion': None},
        native_approval={'run_id': 301, 'head_sha': '1' * 40, 'status': 'queued', 'result': 'API_APPROVED_NOT_PRIVILEGE_GRANT'})
    evidence = {'environment-before.json': env, 'environment-after.json': copy.deepcopy(env),
        'b04-suite.json': b04, 'b04-restart.json': restart, 'real-results.json': real,
        'real-first.json': {'result': 'FAIL'}}
    evidence['environment-after.json']['source_sha256']['b05-demo'] = copy.deepcopy(hashes['b05-demo'])
    evidence['environment-after.json']['source_roots'] = {
        'b04-demo': '/opt/luojia/b04-demo/infra/runner',
        'b05-demo': '/opt/luojia/d04-review-20261116/b05/infra/runner'}
    handoff = {'task_id': 'T-D04', 'stage': 'W3', 'branch': 'synthetic', 'base_commit': '1' * 40,
        'source_commit': '2' * 40, 'pr_url': None, 'pr_mode': 'none', 'status': 'in_progress',
        'artifacts': [], 'dependencies': [], 'readiness': {'implementation_ready': True,
        'integration_ready': True, 'acceptance_ready': False}, 'checks': [], 'reviews': [],
        'blockers': [], 'collaboration': [], 'next': []}
    return evidence, hashes, handoff


class EvidenceAuditTests(unittest.TestCase):
    def setUp(self):
        self.evidence, self.hashes, self.handoff = synthetic()
        self.schema = audit.load(audit.ROOT / 'docs/planning/ai-prompts/handoff.schema.json')

    def check(self, review=None):
        return audit.inspect(self.evidence, self.hashes, handoff=self.handoff,
                             schema=self.schema, review=review, now=NOW,
                             evidence_sha256={name: audit.hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
                                              for name, value in self.evidence.items()}, local_test_log='\n'.join([
            'test_native_token_aliases_stop_at_control_plane_binding',
            'test_fork_and_manual_approval_do_not_grant_an_execution_binding',
            'test_high_privilege_trigger_and_unreviewed_cache_artifact_action_image_are_refused', 'OK']))

    def test_full_synthetic_coverage_never_invents_human_approval_or_token_denial(self):
        result = self.check()
        self.assertEqual(result['result'], 'PASS', result['errors'])
        self.assertTrue(result['technical_ready'])
        self.assertTrue(result['job_no_credential_boundary'])
        self.assertFalse(result['native_token_least_privilege'])
        self.assertFalse(result['acceptance_ready'])
        self.assertEqual(result['human_review'], 'PENDING')
        self.assertEqual(result['source_results']['real-first.json'], 'FAIL')

    def test_only_explicit_non_author_human_record_can_complete_review(self):
        review = {'kind': 'human', 'independent': True, 'decision': 'approved', 'reviewer': 'B reviewer',
                  'source_commit': '2' * 40, 'record': 'synthetic-review-record'}
        self.assertTrue(self.check(review)['acceptance_ready'])
        for change in ({'kind': 'ai'}, {'reviewer': 'AI final_audit'}, {'decision': 'pending'},
                       {'source_commit': '3' * 40}, {'independent': False}, {'record': None}):
            with self.subTest(change=change):
                self.assertFalse(self.check({**review, **change})['acceptance_ready'])

    def test_missing_latest_report_stale_future_or_failed_report_cannot_pass(self):
        original = copy.deepcopy(self.evidence)
        for change in ('missing', 'FAIL', 'stale', 'future'):
            self.evidence = copy.deepcopy(original)
            if change == 'missing':
                del self.evidence['real-results.json']
            elif change == 'FAIL':
                self.evidence['real-results.json']['result'] = 'FAIL'
            else:
                self.evidence['real-results.json']['finished_at_utc'] = (
                    '2026-11-13T05:00:00Z' if change == 'stale' else '2026-11-16T05:00:00Z')
            with self.subTest(change=change):
                self.assertEqual(self.check()['result'], 'FAIL')

    def test_source_and_policy_provenance_drift_cannot_pass(self):
        original = copy.deepcopy(self.evidence)
        for where in ('before', 'after', 'harness', 'observer', 'lock', 'collector'):
            self.evidence = copy.deepcopy(original)
            if where in {'before', 'after'}:
                self.evidence[f'environment-{where}.json']['source_sha256']['b05-demo']['actions_rpc.py'] = 'b' * 64
            elif where == 'collector':
                self.evidence['environment-after.json']['collector_sha256'] = 'b' * 64
            elif where == 'lock':
                self.evidence['real-results.json']['tool_lock']['files'].pop('actions_rpc.py')
            else:
                self.evidence['real-results.json'][where + '_sha256'] = 'b' * 64
            with self.subTest(where=where):
                self.assertEqual(self.check()['result'], 'FAIL')

    def test_before_collector_source_drift_cannot_pass(self):
        self.evidence['environment-before.json']['collector_sha256'] = 'b' * 64
        result = self.check()
        self.assertEqual(result['result'], 'FAIL')
        self.assertIn('before: collector source drift', result['errors'])

    def test_http_failure_or_unknown_is_not_native_token_permission_evidence(self):
        original = copy.deepcopy(self.evidence)
        for route in ('write_status', 'write_refs'):
            for code in (500, 429, 200, 202, 0, None, 'timeout', True, 201.0):
                self.evidence = copy.deepcopy(original)
                self.evidence['real-results.json']['control_plane_token_probes'][0]['http_status'][route] = code
                with self.subTest(route=route, code=code):
                    self.assertEqual(self.check()['result'], 'FAIL')

    def test_both_environment_snapshots_require_current_repaired_runtime_sources(self):
        result = self.check()
        self.assertEqual(result['result'], 'PASS', result['errors'])
        mutations = {
            'old_before': lambda e: e['environment-before.json']['source_sha256']['b05-demo'].update(
                **{'actions_demo.py': 'b' * 64}),
            'old_after': lambda e: e['environment-after.json']['source_sha256']['b05-demo'].update(
                **{'actions_suite.py': 'b' * 64}),
            'runtime_helper': lambda e: e['environment-before.json']['source_sha256']['b04-demo'].update(
                **{'runtime_network.py': 'b' * 64}),
            'runtime_identity_changed': lambda e: e['environment-after.json']['runtime']['execution'].update(
                ID='another-execution-runtime'),
        }
        original = copy.deepcopy(self.evidence)
        for name, mutate in mutations.items():
            self.evidence = copy.deepcopy(original)
            mutate(self.evidence)
            with self.subTest(change=name):
                self.assertEqual(self.check()['result'], 'FAIL')

    def test_runtime_prerequisite_hash_source_and_network_proofs_cannot_be_forged(self):
        mutations = {
            'missing_prerequisite': lambda e: e['real-results.json'].pop('runtime_evidence'),
            'wrong_sha': lambda e: e['real-results.json'].update(runtime_evidence_sha256='b' * 64),
            'old_daemon_unit': lambda e: e['b04-restart.json']['source_sha256'].update(**{'runtime/luojia-b04-docker.service': 'b' * 64}),
            'hidden_restart_diff': lambda e: e['b04-restart.json']['host_network']['after']['links'].clear(),
            'missing_bridge_positive': lambda e: e['b04-restart.json']['host_network']['default_bridge_control']['after'].update(result='NOT_RUN'),
            'suite_network_change': lambda e: e['real-results.json']['host_network'].update(unchanged=False),
            'fixture_workaround': lambda e: e['real-results.json'].update(fixture_network_workaround={'id': 'unapproved'}),
            'fixture_other_network': lambda e: e['real-results.json']['fixture_network'].update(network_names=['temporary-bridge']),
        }
        original = copy.deepcopy(self.evidence)
        for name, mutate in mutations.items():
            self.evidence = copy.deepcopy(original)
            mutate(self.evidence)
            with self.subTest(change=name):
                self.assertEqual(self.check()['result'], 'FAIL')

    def test_idle_controls_are_required_bounded_and_bound_to_network_and_interface(self):
        original = copy.deepcopy(self.evidence)
        changes = {
            'missing': lambda c: c.pop('idle_after'),
            'failed': lambda c: c['idle_after'].update(result='FAIL'),
            'timeout': lambda c: c['idle_after'].update(elapsed_seconds=5.001),
            'larger_budget': lambda c: c['idle_after'].update(timeout_seconds=6),
            'no_observations': lambda c: c['idle_after'].update(observations=[]),
            'wrong_network': lambda c: c['idle_after'].update(network_id='d' * 64),
            'wrong_interface': lambda c: c['idle_after']['observations'][0]['link'][0].update(ifindex=99),
            'endpoint': lambda c: c['idle_after']['observations'][0]['network'][0]['Containers'].update(foreign={}),
            'port': lambda c: c['idle_after']['observations'][0]['ports'].append({'ifname':'foreign-veth'}),
        }
        for label, mutate in changes.items():
            self.evidence = copy.deepcopy(original)
            control = self.evidence['real-results.json']['host_network']['default_bridge_control']['after']
            mutate(control)
            with self.subTest(change=label):
                self.assertEqual(self.check()['result'], 'FAIL')

    def test_idle_carrier_route_flags_and_exact_ipam_roles_cannot_be_faked(self):
        original = copy.deepcopy(self.evidence)
        changes = {
            'last_false': lambda o: o.update(idle=False),
            'lower_up': lambda o: o['link'][0]['flags'].append('LOWER_UP'),
            'operstate_up': lambda o: o['link'][0].update(operstate='UP'),
            'missing_route': lambda o: o['ipv4_routes'].pop(),
            'link_route_not_down': lambda o: o['ipv4_routes'][0].update(flags=[]),
            'local_route_down': lambda o: o['ipv4_routes'][2].update(flags=['linkdown']),
            'wrong_prefsrc': lambda o: o['ipv4_routes'][0].update(prefsrc='172.17.0.2'),
            'wrong_role': lambda o: o['ipv4_routes'][1].update(type='unicast'),
            'extra_nexthop': lambda o: o['ipv4_routes'][0].update(gateway='172.17.0.2'),
            'ipv6_unicast': lambda o: o['ipv6_routes'].append({'dst':'fe80::/64','dev':'docker0'}),
        }
        for label, mutate in changes.items():
            self.evidence = copy.deepcopy(original)
            observation = self.evidence['b04-restart.json']['host_network']['default_bridge_control']['before']['idle_before']['observations'][0]
            mutate(observation)
            with self.subTest(change=label):
                self.assertEqual(self.check()['result'], 'FAIL')

    def test_pending_idle_transition_and_exact_optional_multicast_are_preserved(self):
        for receipt in (self.evidence['b04-restart.json']['host_network'], self.evidence['real-results.json']['host_network']):
            for control in receipt['default_bridge_control'].values():
                for key in ('idle_before', 'idle_after'):
                    idle = control[key]
                    ready = idle['observations'][0]
                    ready['ipv6_routes'] = [{'type':'multicast','dst':'ff00::/8','dev':'docker0','table':'local',
                        'protocol':'kernel','metric':256,'pref':'medium','flags':['linkdown']}]
                    ready['ipv6_routes_all'] = copy.deepcopy(ready['ipv6_routes'])
                    pending = copy.deepcopy(ready)
                    pending.update(elapsed_seconds=.01, idle=False)
                    pending['link'][0].update(operstate='UP')
                    pending['link'][0]['flags'].append('LOWER_UP')
                    for route in pending['ipv4_routes']:
                        route['flags'] = []
                    pending['ipv6_routes'][0]['flags'] = []
                    pending['ipv4_routes_all'] = copy.deepcopy(pending['ipv4_routes'])
                    pending['ipv6_routes_all'] = copy.deepcopy(pending['ipv6_routes'])
                    idle['expected_link'] = copy.deepcopy(pending['link'][0])
                    idle['observations'].insert(0, pending)
        # Runtime evidence binds exact JSON bytes, so update its explicit digest
        # after constructing the new synthetic fixture, never a real report.
        sha = audit.hashlib.sha256(json.dumps(self.evidence['b04-restart.json'], sort_keys=True).encode()).hexdigest()
        real = self.evidence['real-results.json']
        real['runtime_evidence_sha256'] = real['runtime_evidence']['sha256'] = sha
        self.assertEqual(self.check()['result'], 'PASS')
        observed = real['host_network']['default_bridge_control']['after']['idle_after']['observations'][-1]
        observed['ipv6_routes'][0]['metric'] = observed['ipv6_routes_all'][0]['metric'] = 257
        self.assertEqual(self.check()['result'], 'FAIL')

    def test_idle_raw_routes_are_complete_and_hidden_bridge_references_are_refused(self):
        original = copy.deepcopy(self.evidence)
        changes = {
            'missing_ipv4_raw': lambda o: o.pop('ipv4_routes_all'),
            'missing_ipv6_raw': lambda o: o.pop('ipv6_routes_all'),
            'malformed_raw': lambda o: o.update(ipv4_routes_all={}),
            'missing_raw_own_route': lambda o: o['ipv4_routes_all'].pop(),
            'unreported_raw_own_route': lambda o: o['ipv4_routes_all'].append({'dst':'192.0.2.0/24','dev':'docker0'}),
            'unreported_raw_ipv6_route': lambda o: o['ipv6_routes_all'].append({'dst':'fe80::/64','dev':'docker0'}),
            'hidden_ipv4_multipath_dev': lambda o: o['ipv4_routes_all'].append({'dst':'192.0.2.0/24','multipath':[{'dev':'docker0'}]}),
            'hidden_ipv6_multipath_dev': lambda o: o['ipv6_routes_all'].append({'dst':'2001:db8::/64','multipath':[{'dev':'docker0'}]}),
            'hidden_multipath_oif': lambda o: o['ipv4_routes_all'].append({'dst':'192.0.2.0/24','multipath':[{'dev':'eth0','oif':7}]}),
            'hidden_top_level_oif': lambda o: o['ipv6_routes_all'].append({'dst':'2001:db8::/64','dev':'eth0','oif':7}),
        }
        for label, mutate in changes.items():
            self.evidence = copy.deepcopy(original)
            observed = self.evidence['real-results.json']['host_network']['default_bridge_control']['after']['idle_after']['observations'][0]
            mutate(observed)
            with self.subTest(change=label):
                self.assertEqual(self.check()['result'], 'FAIL')
        self.evidence = copy.deepcopy(original)
        observed = self.evidence['real-results.json']['host_network']['default_bridge_control']['after']['idle_after']['observations'][0]
        observed['ipv4_routes_all'].append({'dst':'192.0.2.0/24','multipath':[{'dev':'eth0','oif':8}]})
        observed['ipv6_routes_all'].append({'dst':'2001:db8::/64','dev':'eth0','oif':8})
        self.assertEqual(self.check()['result'], 'PASS')

    def test_helper_bytes_and_private_source_root_are_required(self):
        original = copy.deepcopy(self.evidence)
        for mutation in ('missing_helper', 'drifted_helper', 'shared_unreviewed_root'):
            self.evidence = copy.deepcopy(original)
            if mutation == 'missing_helper':
                self.evidence['real-results.json'].pop('helper_sha256')
            elif mutation == 'drifted_helper':
                self.evidence['real-results.json']['helper_sha256'] = 'c' * 64
            else:
                self.evidence['environment-after.json']['source_roots']['b05-demo'] = '/opt/luojia/b05-demo/infra/runner'
            with self.subTest(change=mutation):
                result = self.check()
                self.assertEqual(result['result'], 'FAIL')
                self.assertFalse(result['technical_ready'])

    def test_fork_requires_actual_ci_approval_of_exact_run_and_head(self):
        original = copy.deepcopy(self.evidence)
        mutations = {
            'missing_api_approval': lambda f: f.pop('native_approval'),
            'wrong_run': lambda f: f['native_approval'].update(run_id=302),
            'wrong_head': lambda f: f['native_approval'].update(head_sha='2' * 40),
            'before_wrong_run': lambda f: f['before_native_approval'].update(id=302),
            'before_terminal': lambda f: f['before_native_approval'].update(status='completed', conclusion='success'),
            'mistaken_task_review': lambda f: f.update(approval_is_not_task_review=False),
        }
        for name, mutate in mutations.items():
            self.evidence = copy.deepcopy(original)
            fork = next(n for n in self.evidence['real-results.json']['admission_negatives']
                        if n['case'] == 'fork-after-human-style-review')
            mutate(fork)
            with self.subTest(change=name):
                self.assertEqual(self.check()['result'], 'FAIL')

    def test_pr_creation_requires_exact_head_and_completed_blocking_queue_flush(self):
        original = copy.deepcopy(self.evidence)
        for change in ({'head_sha': '2' * 40}, {'blocking': False}, {'result': 'NOT_RUN'},
                       {'stage': 'after_pr_creation'}, {'timeout': '300s'}):
            self.evidence = copy.deepcopy(original)
            pr = next(c for c in self.evidence['real-results.json']['cases'] if c['case'] == 'pull-request-success')
            pr['preparation'].update(change)
            with self.subTest(change=change):
                self.assertEqual(self.check()['result'], 'FAIL')

    def test_incomplete_fork_network_child_cleanup_cancel_or_lock_coverage_cannot_pass(self):
        mutations = {
            'fork': lambda r: r['admission_negatives'].pop(),
            'network': lambda r: r['observations'][0]['network'].pop(),
            'child': lambda r: r['observations'][0].update(children_gone_after_cleanup=False),
            'old_marker': lambda r: r['observations'][0].update(previous_child_marker=True),
            'global_lock': lambda r: r['observations'][0].update(parallel_job='ALLOWED'),
            'privileged': lambda r: r['observations'][0]['container']['host_config'].update(Privileged=True),
            'actual_cgroup': lambda r: r['observations'][0]['cgroup'].update(**{'memory.max': 'max'}),
            'cleanup': lambda r: r['cases'][5].update(new_job_while_paused='ALLOWED'),
            'native_cancel': lambda r: r['cases'][4].update(native_cancel_linkage='FAIL'),
            'native_green': lambda r: r['cases'][1]['native_run'].update(conclusion='success'),
            'token_fake_denial': lambda r: r['control_plane_token_probes'][0].update(all_denied=True),
        }
        original = copy.deepcopy(self.evidence)
        for name, mutate in mutations.items():
            self.evidence = copy.deepcopy(original)
            mutate(self.evidence['real-results.json'])
            with self.subTest(change=name):
                self.assertEqual(self.check()['result'], 'FAIL')

    def test_handoff_schema_and_false_acceptance_claim_fail(self):
        self.handoff['readiness']['acceptance_ready'] = True
        self.assertEqual(self.check()['result'], 'FAIL')
        self.handoff['readiness']['acceptance_ready'] = False
        self.handoff['unexpected'] = 'field'
        self.assertEqual(self.check()['result'], 'FAIL')

    def test_runner_restart_missing_forged_identity_or_incomplete_cleanup_cannot_pass(self):
        mutations = {
            'missing': lambda r: r.pop('runner_restart'),
            'failed': lambda r: r['runner_restart'].update(result='FAIL'),
            'flag_false': lambda r: r['runner_restart'].update(fresh_runner_identity=False),
            'same_id': lambda r: r['runner_restart']['fresh_runner_job']['runner_before_start'][0].update(id=801),
            'same_name': lambda r: r['runner_restart']['fresh_runner_job']['runner_before_start'][0].update(name='synthetic-old-runner'),
            'revocation': lambda r: r['runner_restart']['interrupted_job']['runner_credential_revocation'].update(result='NOT_RUN'),
            'old_cleanup': lambda r: r['runner_restart']['interrupted_job']['cleanup'].update(residue=True),
            'old_policy': lambda r: r['runner_restart']['interrupted_job'].update(policy_status='pass'),
            'new_policy': lambda r: r['runner_restart']['fresh_runner_job'].update(policy_status='deny'),
            'same_environment': lambda r: r['runner_restart']['fresh_runner_job'].update(environment_id=r['runner_restart']['interrupted_job']['environment_id']),
            'native_green': lambda r: r['runner_restart']['interrupted_native_run'].update(conclusion='success'),
        }
        original = copy.deepcopy(self.evidence)
        for name, mutate in mutations.items():
            self.evidence = copy.deepcopy(original)
            mutate(self.evidence['real-results.json'])
            with self.subTest(change=name):
                self.assertEqual(self.check()['result'], 'FAIL')

    def test_known_runtime_defect_and_operation_failure_cannot_be_hidden_by_pass(self):
        for change in ({'known_runtime_network_defect': True},
                       {'operation_failures': [{'case': 'pull-request-success', 'result': 'FAIL'}]}):
            real = self.evidence['real-results.json']
            original = copy.deepcopy(real)
            real.update(change, result='PASS')
            with self.subTest(change=change):
                result = self.check()
                self.assertEqual(result['result'], 'FAIL')
                self.assertFalse(result['technical_ready'])
                self.assertFalse(result['acceptance_ready'])
            self.evidence['real-results.json'] = original

    def test_runner_native_recovery_requires_exact_bounded_terminal_receipt(self):
        original = copy.deepcopy(self.evidence)
        mutations = {
            'missing': lambda old: old.pop('runner_native_recovery'),
            'failed': lambda old: old['runner_native_recovery'].update(result='FAIL'),
            'wrong_run': lambda old: old['runner_native_recovery'].update(run_id='4'),
            'wrong_head': lambda old: old['runner_native_recovery'].update(head_sha='2' * 40),
            'wrong_snapshot': lambda old: old['runner_native_recovery']['before'].update(id=4),
            'fake_success': lambda old: old['runner_native_recovery']['after'].update(conclusion='success'),
            'unfinished': lambda old: old['runner_native_recovery']['after'].update(status='in_progress', conclusion=None),
            'skipped_cancel_wait': lambda old: old['runner_native_recovery'].update(cancel_wait_seconds=0),
            'false_original_success': lambda old: old['execution'].update(status='succeeded'),
            'normal_runner_exit': lambda old: old['runner_native_recovery'].update(runner_exit_code=0),
        }
        for name, mutate in mutations.items():
            self.evidence = copy.deepcopy(original)
            old = self.evidence['real-results.json']['runner_restart']['interrupted_job']
            mutate(old)
            with self.subTest(change=name):
                self.assertEqual(self.check()['result'], 'FAIL')

    def test_cancelled_native_logs_can_use_unique_complete_independent_receipts(self):
        for case in self.evidence['real-results.json']['cases']:
            if case['case'] in {'cancel', 'native-cancel-only'}:
                case['native_log']['contains_environment_id'] = False
        result = self.check()
        self.assertEqual(result['result'], 'PASS', result['errors'])
        self.assertFalse(result['acceptance_ready'])
        original = copy.deepcopy(self.evidence)
        mutations = {
            'missing_receipt': lambda r: r['cases'][3].pop('native_cancellation'),
            'wrong_source': lambda r: r['cases'][3]['native_cancellation'].update(source='untrusted'),
            'wrong_environment': lambda r: r['cases'][3].update(environment_id='9' * 32),
            'wrong_head': lambda r: r['cases'][3]['native_run'].update(head_sha='2' * 40),
            'wrong_run_id': lambda r: r['cases'][3]['native_job'].update(run_id=99),
            'wrong_image': lambda r: r['observations'][1]['container'].update(image='sha256:' + 'b' * 64),
            'duplicate_observation': lambda r: r['observations'].append(copy.deepcopy(r['observations'][1])),
            'missing_pid_start': lambda r: r['observations'][1]['host_child_identities'][0].update(start_ticks=''),
            'noncancel_log_missing_env': lambda r: r['cases'][0]['native_log'].update(contains_environment_id=False),
            'changed_profile': lambda r: r['observations'][1]['container']['host_config']['Tmpfs'].update(**{'/job': 'unbounded'}),
        }
        for name, mutate in mutations.items():
            self.evidence = copy.deepcopy(original)
            mutate(self.evidence['real-results.json'])
            with self.subTest(change=name):
                self.assertEqual(self.check()['result'], 'FAIL')

    def test_fixture_cleanup_accepts_only_known_boolean_extension(self):
        original = copy.deepcopy(self.evidence)
        for change in ({'partial_create_recovered': 'false'}, {'unexpected': False},
                       {'container_removed': False}, {'residue': True}):
            self.evidence = copy.deepcopy(original)
            self.evidence['real-results.json']['fixture_cleanup'].update(change)
            with self.subTest(change=change):
                self.assertEqual(self.check()['result'], 'FAIL')
    def test_duplicate_keys_and_nonfinite_json_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'synthetic.json'
            for raw in ('{"result":"FAIL","result":"PASS"}', '{"result":NaN}'):
                path.write_text(raw)
                with self.subTest(raw=raw), self.assertRaises(ValueError):
                    audit.load(path)


if __name__ == '__main__':
    unittest.main()
