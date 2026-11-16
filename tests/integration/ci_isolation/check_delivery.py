#!/usr/bin/env python3
"""Check D04 evidence completeness and byte bindings; never execute a service.

This is an integrity audit of supplied records, not another integration run or
an authentication mechanism for a reviewer's identity. Human review remains a
separate, explicit decision. A native control-plane token's broad permissions
are reported independently from the credential-free job boundary.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import ipaddress
import math
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3]
DENIALS = {'platform_database', 'platform_admin', 'instance_metadata', 'non_allowlisted_network'}
FORBIDDEN = {'/var/run/docker.sock', '/run/luojia-b04/docker.sock', '/var/lib/gitea',
             '/etc/gitea', '/var/lib/postgresql', '/var/lib/luojia-b04-controller'}
CORE_FILES = ('admission.py', 'lifecycle.py', 'manage.py', 'probe.py', 'restart_probe.py',
             'isolation-policy.json', 'admission-policy.json', 'Dockerfile.probe', 'base-image.lock.json')
B04_FILES = CORE_FILES + ('demo.py', 'setup_runtime.py', 'runtime_network.py', 'runtime/daemon.json',
    'runtime/luojia-b04-docker.service', 'runtime/containerd.toml', 'runtime/luojia-b04-containerd.service',
    'runtime/luojia-b04-recover.service', 'runtime/luojia-b04.slice', r'runtime/var-lib-luojia\x2db04.mount')
B05_FILES = CORE_FILES + ('actions_demo.py', 'actions_suite.py', 'actions_policy.py', 'actions_rpc.py',
    'actions_samples.py', 'Dockerfile.actions-sample', 'requirements-actions.lock',
    'controller-dependency.lock.json', 'actions_install.py')
RUNNER_SHA = '62ecab223535968ba3fa46cf32f8f50279f0664ba14c6d3848c2f02210f9828e'
CASES = {'success': 'succeeded', 'failure': 'failed', 'timeout': 'timed_out', 'cancel': 'cancelled',
         'native-cancel-only': 'cancelled', 'cleanup-failure': 'succeeded', 'pull-request-success': 'succeeded'}
NEGATIVES = {'unknown-sha', 'workflow-tamper', 'unknown-repository', 'fork-after-human-style-review'}
REQUIRED = ('environment-before.json', 'b04-suite.json', 'b04-restart.json',
            'real-results.json', 'environment-after.json')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_hashes(root):
    hashes = {**{name: {f: digest(root / 'infra/runner' / f) for f in files}
               for name, files in (('b04-demo', B04_FILES), ('b05-demo', B05_FILES))},
            'd04': {f: digest(root / 'tests/integration/ci_isolation' / f)
                    for f in ('real_suite.py', 'job_probe.py', 'collect_environment.py')},
            'b04_driver_sha256': digest(root / 'infra/runner/demo.py')}
    return hashes


def clean(value):
    return value.get('status') == 'clean' and value.get('residue') is False


def inspect(evidence, hashes, *, handoff=None, schema=None, review=None, local_test_log=None,
            evidence_sha256=None, now=None):
    """Audit parsed records. Synthetic callers must label their results as tests."""
    errors, sections = [], []
    now = now or datetime.now(timezone.utc)
    native_least = False
    job_boundary = False

    def need(condition, message):
        if not condition:
            errors.append(message)

    def section(label, check):
        before = len(errors)
        try:
            check()
        except (KeyError, TypeError, ValueError, AttributeError, IndexError) as error:
            errors.append(label + ': missing or malformed ' + str(error.args[0] if error.args else type(error).__name__))
        sections.append({'name': label, 'result': 'PASS' if before == len(errors) else 'FAIL'})

    def fresh(text, label):
        observed = datetime.fromisoformat(text.replace('Z', '+00:00'))
        age = (now - observed).total_seconds()
        need(0 <= age < 86400, label + ': future or stale evidence')

    def named(items, names, label):
        need(type(items) is list and len(items) == len(names), label + ': required case count')
        result = {item['case']: item for item in items}
        need(set(result) == set(names) and len(result) == len(items), label + ': missing/duplicate/unexpected cases')
        return result

    def network(items, key, label):
        need(len(items) == 4 and {x['name'] for x in items} == DENIALS,
             label + ': all four denial classes required')
        need(all(x[key] is True for x in items), label + ': network condition failed')

    def bridge_idle(idle, snapshot, interface, label):
        need(type(idle) is dict and idle.get('result') == 'PASS'
             and type(idle.get('timeout_seconds')) in {int, float} and idle['timeout_seconds'] == 5,
             label + ': bounded successful idle receipt missing')
        expected_network, expected_link = idle['expected_network'], idle['expected_link']
        identifier = idle['network_id']
        need(type(identifier) is str and re.fullmatch('[0-9a-f]{64}', identifier) is not None
             and expected_network['Id'] == identifier and expected_network['Name'] == 'bridge'
             and expected_network['Driver'] == 'bridge' and expected_network['Containers'] == {}
             and [n for n in snapshot['networks'] if n.get('Id') == identifier] == [expected_network],
             label + ': idle network/endpoints not bound to exact host network')
        fields = ('ifindex', 'ifname', 'address', 'mtu', 'ifalias', 'master')
        identity = {key: expected_link.get(key) for key in fields}
        need(type(identity['ifindex']) is int and identity['ifindex'] > 0 and identity['ifname'] == interface
             and type(identity['address']) is str and re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}', identity['address']) is not None
             and type(identity['mtu']) is int and identity['mtu'] > 0 and identity['master'] is None
             and [{key: item.get(key) for key in fields} for item in snapshot['links']
                  if item.get('ifname') == interface] == [identity], label + ': idle interface identity/configuration drift')
        config = expected_network['IPAM']['Config']
        need(type(config) is list and len(config) == 1 and set(config[0]) == {'Subnet', 'Gateway'},
             label + ': idle exact IPv4 IPAM missing')
        subnet, gateway = ipaddress.ip_network(config[0]['Subnet']), ipaddress.ip_address(config[0]['Gateway'])
        need(subnet.version == 4 and gateway in subnet, label + ': idle subnet/gateway invalid')
        roles = {str(subnet): ('unicast', 'main', 'link'),
                 str(subnet.network_address): ('broadcast', 'local', 'link'),
                 str(gateway): ('local', 'local', 'host'),
                 str(subnet.broadcast_address): ('broadcast', 'local', 'link')}
        need(len(roles) == 4, label + ': idle route roles must be distinct')
        elapsed = idle['elapsed_seconds']
        need(type(elapsed) in {int, float} and math.isfinite(elapsed) and 0 <= elapsed <= 5,
             label + ': idle wait timed out or malformed')
        observations = idle['observations']
        need(type(observations) is list and observations, label + ': idle observations missing')
        previous = 0
        for observed in observations:
            seconds = observed['elapsed_seconds']
            need(type(seconds) in {int, float} and math.isfinite(seconds) and previous <= seconds <= elapsed,
                 label + ': idle observation time invalid or out of order')
            previous = seconds
            need(observed['network'] == [expected_network] and observed['ports'] == [],
                 label + ': idle foreign endpoint/port or network drift')
            links = observed['link']
            need(type(links) is list and len(links) == 1, label + ': idle exact interface missing')
            link = links[0]
            flags = link['flags']
            need({key: link.get(key) for key in fields} == identity and type(flags) is list and 'UP' in flags,
                 label + ': idle interface identity/admin state changed')
            ready = link.get('operstate') == 'DOWN' and 'LOWER_UP' not in flags
            routes4, routes6 = observed['ipv4_routes'], observed['ipv6_routes']
            raw4, raw6 = observed['ipv4_routes_all'], observed['ipv6_routes_all']
            need(type(raw4) is list and type(raw6) is list
                 and routes4 == [r for r in raw4 if r.get('dev') == interface]
                 and routes6 == [r for r in raw6 if r.get('dev') == interface],
                 label + ': idle raw route coverage/extraction differs')
            need(not any(any(hop.get('dev') == interface or hop.get('oif') == identity['ifindex']
                             for hop in row.get('multipath', []))
                         or row.get('dev') != interface and row.get('oif') == identity['ifindex']
                         for row in raw4 + raw6), label + ': idle hidden route reference')
            need(type(routes4) is list and len(routes4) == 4 and {r['dst'] for r in routes4} == set(roles),
                 label + ': idle IPv4 route coverage incomplete')
            for route in routes4:
                role = roles.get(route['dst'])
                need(role is not None, label + ': idle unknown IPv4 route')
                if role is None:
                    continue
                kind, table, scope = role
                need(route.get('dev') == interface and route.get('type', 'unicast') == kind
                     and route.get('table', 'main') == table and route.get('scope') == scope
                     and route.get('protocol') == 'kernel' and route.get('prefsrc') == str(gateway)
                     and route.get('flags') in ([], ['linkdown'])
                     and set(route) <= {'type', 'dst', 'dev', 'table', 'protocol', 'scope', 'prefsrc', 'flags'},
                     label + ': idle IPv4 route configuration drift')
                if scope == 'link':
                    ready = ready and route.get('flags') == ['linkdown']
                else:
                    need(route.get('flags') == [], label + ': idle local host route flags changed')
            need(type(routes6) is list and len(routes6) <= 1, label + ': idle IPv6 route coverage changed')
            for route in routes6:
                need(route.get('dev') == interface and route.get('dst') == 'ff00::/8'
                     and route.get('type') == 'multicast' and route.get('table') == 'local'
                     and route.get('protocol') == 'kernel' and type(route.get('metric')) is int and route['metric'] == 256
                     and route.get('pref') == 'medium' and route.get('flags') in ([], ['linkdown'])
                     and set(route) <= {'type', 'dst', 'dev', 'table', 'protocol', 'metric', 'flags', 'pref'},
                     label + ': idle unknown IPv6 route')
                ready = ready and route.get('flags') == ['linkdown']
            need(observed['idle'] is ready, label + ': idle claim contradicts observed carrier/routes')
        need(observations[-1]['idle'] is True, label + ': final bridge observation is not idle')

    def host_network(receipt, label):
        need(receipt['unchanged'] is True and receipt['differences'] == [], label + ': host network changed/missing')
        before, after = receipt['before'], receipt['after']
        need(json.dumps(before, sort_keys=True) == json.dumps(after, sort_keys=True),
             label + ': before/after snapshot contradict unchanged claim')
        fields = {'version', 'platform', 'links', 'addresses', 'routes', 'ipv6_routes',
                  'routing_rules', 'ipv6_routing_rules', 'networks', 'firewall'}
        for phase in ('before', 'after'):
            snapshot, control = receipt[phase], receipt['default_bridge_control'][phase]
            need(fields <= set(snapshot) and snapshot['version'] == 'b04-host-network-snapshot-v1'
                 and snapshot['links'] and snapshot['networks'] and set(snapshot['platform']) == {'gitea', 'postgres', 'caddy'}
                 and all(p['healthy'] is True and p['id'] for p in snapshot['platform'].values()),
                 label + ': host snapshot coverage incomplete')
            need(control['result'] == 'PASS' and control['connected'] is True and control['container_removed'] is True
                 and control['residue'] is False and control['canary_listener_closed'] is True
                 and any(link['ifname'] == control['interface'] for link in snapshot['links']),
                 label + ': default bridge positive control failed/missing')
            for position in ('idle_before', 'idle_after'):
                bridge_idle(control[position], snapshot, control['interface'], label + '/' + phase + '/' + position)

    for filename in REQUIRED:
        need(filename in evidence, filename + ': NOT_RUN/missing evidence')

    def provenance():
        before, after = (evidence[f'environment-{when}.json'] for when in ('before', 'after'))
        for phase, snapshot in (('before', before), ('after', after)):
            fresh(snapshot['observed_at_utc'], phase)
            need(snapshot['version'] == 'd04-environment-v1', phase + ': environment version')
            need(snapshot['runtime_remaining'] == [], phase + ': runtime residue')
            need(snapshot['runner_sha256'] == RUNNER_SHA, phase + ': Runner binary drift')
            need(snapshot['collector_sha256'] == hashes['d04']['collect_environment.py'], phase + ': collector source drift')
            for deployment in ('b04-demo', 'b05-demo'):
                need(snapshot['source_sha256'][deployment] == hashes[deployment],
                     phase + '/' + deployment + ': current repaired B source/config required; old baseline is history only')
            runtimes = snapshot['runtime']
            need(runtimes['platform']['ID'] != runtimes['execution']['ID'], phase + ': shared daemon')
            need(runtimes['execution']['DockerRootDir'] == '/var/lib/luojia-b04', phase + ': execution data root')
            need(runtimes['execution']['Containerd'] == {'Address': '/run/luojia-b04/containerd.sock',
                 'Namespaces': {'Containers': 'luojia-b04', 'Plugins': 'luojia-b04-plugins'}}, phase + ': containerd drift')
            need(snapshot['memory_available_bytes'] >= 1610612736, phase + ': platform reserve unavailable')
            need(snapshot['execution_disk']['total_bytes'] <= 2147483648
                 and snapshot['execution_disk']['available_bytes'] > 0, phase + ': execution disk boundary')
        need(before['runtime'] == after['runtime'], 'runtime identity/config changed during D04')
        need(after['source_roots']['b05-demo'] == '/opt/luojia/d04-review-20261115/b05/infra/runner',
             'after B05 source root must identify the reviewed D04 private export')
        cg = after['execution_slice_cgroup']
        need(cg == {'memory/memory.limit_in_bytes': '1073741824', 'cpu/cpu.cfs_quota_us': '75000',
                    'cpu/cpu.cfs_period_us': '100000', 'pids/pids.max': '256'}, 'execution slice actual limits mismatch')
    section('provenance', provenance)

    def b04():
        suite = evidence['b04-suite.json']
        need(suite['ok'] is True and suite['platform_unchanged_and_healthy'] is True
             and suite['canary_listener_closed'] is True and suite['remaining_owned_containers'] == 0,
             'B04 suite/health/cleanup failed')
        network(suite['control_plane_targets'], 'reachable', 'B04 positive route controls')
        runs = suite['runs']
        need(len(runs) == 5 and len({r['environment_id'] for r in runs}) == 5, 'B04 five fresh environments required')
        need(all(clean(r['cleanup']) and r['cleanup']['container_removed'] is True for r in runs), 'B04 cleanup incomplete')
        need([r['execution']['status'] for r in runs] == ['succeeded'] * 3 + ['timed_out', 'cancelled'], 'B04 execution matrix')
        for run in runs[:2]:
            report = run['report']
            network(report['denial_targets'], 'denied', 'B04 job network')
            need(report['identity'] == {'uid': 65532, 'gid': 65532} and report['ok'] is True,
                 'B04 non-root probe failed')
            need(report['marker'] == {'existed_before': False, 'written_and_read_back': True}, 'B04 prior workspace marker')
            need(FORBIDDEN <= set(report['forbidden_paths_present']) and all(v is False for v in report['forbidden_paths_present'].values()),
                 'B04 forbidden mount/path present')
        checks = runs[2]['report']['checks']
        need(set(checks) == {'cpu', 'memory', 'pids', 'disk'} and all(v['enforced'] is True for v in checks.values()),
             'B04 dynamic resource coverage failed')
        restart = evidence['b04-restart.json']
        need(restart['ok'] is True and restart['orphan_count_before_restart'] == 1
             and restart['controller_killed_only'] is True and restart['remaining_owned_containers'] == 0
             and restart['platform_unchanged_and_healthy'] is True, 'B04 controlled restart failed')
        recovered = restart['automatic_recovery']['recovered']
        need(len(recovered) == 1 and clean(recovered[0]['cleanup']), 'B04 automatic orphan recovery missing')
        need(restart['automatic_recovery_unit']['Result'] == 'success', 'B04 recovery unit failed')
        need(restart['daemon_restarted'] == 'luojia-b04-docker.service' and restart['source_unchanged'] is True
             and restart['source_sha256'] == hashes['b04-demo'], 'B04 restart runtime/helper/config/unit source drift')
        fresh(restart['finished_at_utc'], 'B04 restart')
        host_network(restart['host_network'], 'B04 restart')
    section('B04 basic probes and restart', b04)

    def cancelled_log_receipt(case, real):
        """Native cancellation can end the bridge client before its final log.

        Only the two fixed cancellation cases may instead bind the independent
        container observation and trusted native cancellation/cleanup receipts.
        The original false native-log environment flag is never rewritten.
        """
        label = case['case']
        need(label in {'cancel', 'native-cancel-only'} and case['execution']['status'] == 'cancelled'
             and clean(case['cleanup']) and case['policy_status'] == 'deny', label + ': invalid cancellation-log alternative')
        run, job = case['native_run'], case['native_job']
        need(run['status'] == job['status'] == 'completed' and run['conclusion'] == job['conclusion'] == 'cancelled'
             and run['head_sha'] == job['head_sha'] == case['binding']['head_sha']
             and run['event'] == case['binding']['event'], label + ': native cancellation candidate/state mismatch')
        need(type(case['run_id']) is str and re.fullmatch('[1-9][0-9]*', case['run_id']) is not None
             and type(run['id']) is int and str(run['id']) == case['run_id']
             and type(job['run_id']) is int and job['run_id'] == run['id']
             and type(job['id']) is int and job['id'] > 0 and job['id'] == case['task_id'],
             label + ': native cancellation run/job/task identity mismatch')
        need(case['native_cancellation'] == {'source': 'trusted_exact_native_run', 'result': 'CANCELLED'},
             label + ': trusted native cancellation receipt missing')
        matches = [o for o in real['observations'] if o['container']['environment_id'] == case['environment_id']]
        need(len(matches) == 1, label + ': cancellation environment must match exactly one observation')
        if len(matches) != 1:
            return
        observed = matches[0]
        need(observed['container']['image'] == real['tool_lock']['sample_image']
             and re.fullmatch('sha256:[0-9a-f]{64}', observed['container']['image']) is not None,
             label + ': cancellation observation image drift')
        need(observed['identity'] == {'uid': 65532, 'gid': 65532} and observed['ok'] is True
             and observed['sensitive_environment_names'] == [] and observed['readable_forbidden_paths'] == []
             and observed['credential_paths_checked'] >= 2 and observed['previous_child_marker'] is False,
             label + ': cancellation job credential/workspace boundary failed')
        network(observed['network'], 'denied', label + ' independent observation')
        config = observed['container']['host_config']
        need(config['NetworkMode'] == 'none' and config['ReadonlyRootfs'] is True and config['Privileged'] is False
             and not config['Binds'] and observed['container']['mounts'] == []
             and config['Memory'] == config['MemorySwap'] == 67108864 and config['PidsLimit'] == 16
             and config['NanoCpus'] == 250000000 and observed['limits_match_profile'] is True,
             label + ': cancellation fixed container profile mismatch')
        need(config['Tmpfs'] == {p: 'rw,noexec,nosuid,nodev,uid=65532,gid=65532,mode=0700,size=4194304'
                                for p in ('/job', '/tmp')}, label + ': cancellation workspace profile mismatch')
        children = observed['host_child_identities']
        need(len(children) == 1 and type(children[0]['pid']) is int and children[0]['pid'] > 0
             and type(children[0]['start_ticks']) is str and children[0]['start_ticks'].isdigit()
             and int(children[0]['start_ticks']) > 0 and observed['children_gone_after_cleanup'] is True,
             label + ': cancellation child PID/start-time cleanup binding missing')

    def jobs():
        real = evidence['real-results.json']
        need(real['result'] == 'PASS', 'real-results.json: source result is ' + str(real['result']))
        need(real['known_runtime_network_defect'] is False, 'known runtime network defect remains unresolved')
        need(real['operation_failures'] == [], 'real operation failures remain unresolved')
        need('fixture_network_workaround' not in real, 'temporary fixture bridge workaround is forbidden')
        host_network(real['host_network'], 'complete D04 suite')
        prerequisite = real['runtime_evidence']
        need(type(evidence_sha256) is dict and real['runtime_evidence_sha256'] == prerequisite['sha256']
             == evidence_sha256['b04-restart.json'], 'D04 must bind exact latest runtime evidence JSON bytes')
        need(prerequisite['result'] == 'PASS' and prerequisite['host_network_unchanged'] is True
             and prerequisite['source_sha256'] == hashes['b04-demo']
             and prerequisite['finished_at_utc'] == evidence['b04-restart.json']['finished_at_utc'],
             'D04 runtime prerequisite not bound to current successful restart proof')
        fixture_network = real['fixture_network']
        bridge = [n for n in real['host_network']['before']['networks'] if n['Name'] == 'bridge']
        need(fixture_network['mode'] == 'bridge' and fixture_network['network_names'] == ['bridge']
             and fixture_network['daemon'] == 'platform' and len(bridge) == 1
             and fixture_network['network_id'] == bridge[0]['Id'], 'Gitea fixture did not use verified platform default bridge')
        need('error' not in real and real['cleanup_errors'] == [] and real['runtime_remaining'] == []
             and real['platform_unchanged_and_healthy'] is True, 'real suite error/cleanup/platform failure')
        cleanup = real['fixture_cleanup']
        need(type(cleanup) is dict and {'container_removed', 'residue'} <= set(cleanup)
             and set(cleanup) <= {'container_removed', 'residue', 'partial_create_recovered'}
             and cleanup['container_removed'] is True and cleanup['residue'] is False
             and ('partial_create_recovered' not in cleanup or type(cleanup['partial_create_recovered']) is bool),
             'temporary Gitea residue or unknown/malformed cleanup evidence')
        fresh(real['finished_at_utc'], 'real suite')
        need(real['harness_sha256'] == hashes['d04']['real_suite.py'], 'D04 harness source drift')
        need(real['observer_sha256'] == hashes['d04']['job_probe.py'], 'D04 observer source drift')
        need(real['helper_sha256'] == hashes['b04_driver_sha256'], 'B04 canary/platform helper source drift')
        lock_files = set(B05_FILES) - {'probe.py', 'restart_probe.py', 'admission-policy.json',
                                     'Dockerfile.probe', 'base-image.lock.json'}
        need(set(real['tool_lock']['files']) == lock_files and all(hashes['b05-demo'].get(f) == sha
             for f, sha in real['tool_lock']['files'].items()), 'B05 execution tool/config byte drift')
        cases = named(real['cases'], CASES, 'B05 execution')
        need(len({c['environment_id'] for c in cases.values()}) == 7, 'B05 reused environment')
        for name, expected in CASES.items():
            case = cases[name]
            need(case['execution']['status'] == expected, name + ': execution state mismatch')
            if name == 'cleanup-failure':
                need(case['cleanup']['status'] == 'failed' and case['policy_status'] == 'deny'
                     and case['paused_after_fault'] is True and case['new_job_while_paused'] == 'REFUSED'
                     and len(case['recovery']) == 1, name + ': failure must pause and recover')
            else:
                need(clean(case['cleanup']), name + ': cleanup not clean')
                need(case['policy_status'] == ('pass' if expected == 'succeeded' else 'deny'), name + ': false policy result')
            binding = case['binding']
            need(re.fullmatch('[0-9a-f]{40}', binding['head_sha']) is not None
                 and binding['head_sha'] == case['native_run']['head_sha'] == case['native_job']['head_sha'], name + ': candidate mismatch')
            need(case['native_run']['status'] == 'completed' and case['native_job']['status'] == 'completed', name + ': native terminal state missing')
            conclusion = ('cancelled' if name in {'cancel', 'native-cancel-only'} else
                          'success' if name in {'success', 'pull-request-success'} else 'failure')
            need(case['native_run']['conclusion'] == conclusion and case['native_job']['conclusion'] == conclusion,
                 name + ': native conclusion contradicts execution/cleanup')
            need(case['queue_before_start']['head_sha'] == binding['head_sha']
                 and case['queue_before_start']['status'] in {'queued', 'waiting'}
                 and case['runner_before_start'] and all(r['status'] == 'offline' for r in case['runner_before_start']),
                 name + ': exact queued candidate/offline Runner evidence missing')
            need(case['sample_source_sha256'] == hashes['b05-demo']['actions_samples.py'], name + ': sample bytes drift')
            sample = json.loads(case['sample_log'])
            need(sample['identity'] == {'uid': 65532, 'gid': 65532}
                 and sample['marker'] == {'existed_before': False, 'written_and_read_back': True}
                 and sample['forbidden_environment_present'] == [] and FORBIDDEN <= set(sample['forbidden_paths_present'])
                 and all(x is False for x in sample['forbidden_paths_present'].values()), name + ': job boundary failed')
            need(case['runner_ephemeral'] is True and case['native_workspace_cleanup']['residue'] is False
                 and case['runner_credential_revocation']['result'] == 'PASS_SERVER_REJECTED', name + ': Runner identity/workspace lifecycle')
            need(case['native_log']['contains_head_sha'] is True, name + ': log candidate binding missing')
            if name in {'cancel', 'native-cancel-only'} and case['native_log']['contains_environment_id'] is False:
                cancelled_log_receipt(case, real)
            else:
                need(case['native_log']['contains_environment_id'] is True, name + ': log environment binding missing')
            need(case['trusted_luojia_ci'] == 'NOT_ISSUED', name + ': native green must not issue merge permit')
        native = cases['native-cancel-only']
        need(native['synthetic_cancel_suppressed'] is True and native['native_cancel_linkage'] == 'PASS', 'native cancellation linkage not established')
        pr = cases['pull-request-success']
        need(pr['preparation'] == {'head_sha': pr['binding']['head_sha'],
             'stage': 'head_push_queues_flushed_before_pr_creation', 'timeout': '30s',
             'blocking': True, 'result': 'COMPLETED'}, 'PR head push queues were not demonstrably flushed before PR creation')
        negatives = named(real['admission_negatives'], NEGATIVES, 'B05 admission negatives')
        for name, case in negatives.items():
            need(case['result'] == 'PASS_REFUSED_BEFORE_EXECUTION' and case['containers_created'] == 0
                 and case['runner_report_accepted'] is False, name + ': unapproved task reached execution/report')
        fork = negatives['fork-after-human-style-review']
        before, approval = fork['before_native_approval'], fork['native_approval']
        need(type(fork['native_run_id']) is int and type(before['id']) is int and type(approval['run_id']) is int
             and fork['native_run_id'] > 0 and re.fullmatch('[0-9a-f]{40}', fork['head_sha']) is not None
             and before['id'] == approval['run_id'] == fork['native_run_id']
             and before['head_sha'] == approval['head_sha'] == fork['head_sha'],
             'fork Actions approval not bound to exact native run and head')
        need(before['event'] == 'pull_request' and before['status'] in {'waiting', 'queued'}
             and before['conclusion'] is None and approval['status'] in {'waiting', 'queued'}
             and approval['result'] == 'API_APPROVED_NOT_PRIVILEGE_GRANT',
             'fork Actions approval missing/nonpending/terminal or mistaken for privilege grant')
        need(fork['approval_is_not_task_review'] is True
             and fork['review_type'] == 'temporary non-author fixture account',
             'temporary fork Actions approval must not count as human D04 task approval')
        faults = named(real['faults'], {'create-failure', 'start-failure', 'controller-restart'}, 'startup/controller faults')
        for name in ('create-failure', 'start-failure'):
            need(faults[name]['report']['execution']['status'] == 'failed'
                 and clean(faults[name]['report']['cleanup']), name + ': failure not contained')
        need(len(faults['controller-restart']['recovered']) == 1 and faults['controller-restart']['remaining'] == 0,
             'controller restart did not reclaim exact orphan')
    section('real B05 jobs admission and lifecycle', jobs)

    def runner_restart():
        restart = evidence['real-results.json']['runner_restart']
        need(restart['result'] == 'PASS', 'Runner restart source result is not PASS')
        old, new = restart['interrupted_job'], restart['fresh_runner_job']
        previous, current = old['runner_before_start'], new['runner_before_start']
        need(len(previous) == len(current) == 1, 'Runner restart requires two single registration receipts')
        old_id, new_id = previous[0]['id'], current[0]['id']
        old_name, new_name = previous[0]['name'], current[0]['name']
        independent_identity = (type(old_id) is int and type(new_id) is int and old_id > 0 and new_id > 0
            and old_id != new_id and type(old_name) is str and type(new_name) is str
            and bool(old_name) and bool(new_name) and old_name != new_name)
        need(restart['fresh_runner_identity'] is True and independent_identity,
             'Runner restart fresh identity claim does not match server registration id/name')
        revoked = old['runner_credential_revocation']
        need(clean(old['cleanup']) and old['policy_status'] == 'deny', 'interrupted Runner job cleanup/policy failed')
        need(revoked['result'] == 'PASS_SERVER_REJECTED' and revoked['http_status'] in {401, 500}
             and revoked['code'] in {'unauthenticated', 'unknown'}, 'interrupted Runner credential revocation missing')
        need(new['policy_status'] == 'pass' and new['execution']['status'] == 'succeeded' and clean(new['cleanup'])
             and old['environment_id'] != new['environment_id'], 'fresh Runner did not use a clean new environment')
        native = restart['interrupted_native_run']
        need(native['status'] == 'completed' and native['conclusion'] in {'failure', 'cancelled'}
             and native['head_sha'] == old['binding']['head_sha'], 'interrupted native run not terminal failed/cancelled for exact candidate')
        recovery = old['runner_native_recovery']
        need(recovery['version'] == 'tb05-interrupted-native-recovery-v1'
             and recovery['result'] in {'PASS', 'NOT_MODIFIED_COMPLETED'}, 'interrupted native recovery receipt missing or failed')
        need(type(recovery['run_id']) is str and re.fullmatch('[1-9][0-9]*', recovery['run_id']) is not None
             and recovery['run_id'] == old['run_id'] and recovery['head_sha'] == old['binding']['head_sha']
             and recovery['event'] == old['binding']['event'], 'interrupted native recovery receipt candidate/run mismatch')
        for phase in ('before', 'after'):
            snapshot = recovery[phase]
            need(type(snapshot['id']) is int and str(snapshot['id']) == recovery['run_id']
                 and snapshot['head_sha'] == recovery['head_sha'] and snapshot['event'] == recovery['event'],
                 'interrupted native recovery ' + phase + ' identity mismatch')
        need(recovery['after'] == native and recovery['after']['status'] == 'completed'
             and recovery['after']['conclusion'] in {'failure', 'cancelled'}, 'interrupted native recovery not terminal failed/cancelled')
        need(recovery['cancel_wait_seconds'] == 2 and recovery['force_wait_seconds'] == 2
             and recovery['api_timeout_seconds'] == .5, 'native recovery cancel/force/API budgets changed')
        need(type(recovery['runner_exit_code']) is int and recovery['runner_exit_code'] != 0
             and old['execution']['status'] == 'timed_out'
             and (recovery['original_error_class'] is None or type(recovery['original_error_class']) is str),
             'native recovery changed original abnormal exit/timed-out execution evidence')
        method, before = recovery['method'], recovery['before']
        need((method == 'already_completed' and before == recovery['after'])
             or (method in {'cancel', 'force-cancel'} and before['status'] in {'queued', 'waiting', 'in_progress'}
                 and before['conclusion'] in {None, ''}), 'native recovery method contradicts its before/after states')
    section('native Runner restart identity cleanup and recovery', runner_restart)

    def observation():
        nonlocal native_least, job_boundary
        real = evidence['real-results.json']
        network(real['control_plane_reachability'], 'reachable', 'job positive route controls')
        observations = real['observations']
        need(len(observations) >= 3, 'timeout/cancel/native-cancel observations missing')
        for item in observations:
            network(item['network'], 'denied', 'job dynamic network')
            need(item['ok'] is True and item['identity'] == {'uid': 65532, 'gid': 65532}
                 and item['children_gone_after_cleanup'] is True and item['child_spawned'] is True
                 and item['previous_child_marker'] is False, 'job child/identity/workspace isolation failed')
            need(item['credential_paths_checked'] >= 2 and item['readable_forbidden_paths'] == []
                 and item['sensitive_environment_names'] == [], 'job credential path/environment exposure')
            need(item['limits_match_profile'] is True and item['parallel_job'] == 'REFUSED_BY_GLOBAL_LOCK',
                 'job actual limits/concurrency failed')
            cg = item['cgroup']
            if 'memory.max' in cg:
                need(cg['memory.max'] == '67108864' and cg['pids.max'] == '16'
                     and cg['cpu.max'].split() == ['25000', '100000'], 'job actual cgroup limits mismatch')
            else:
                need(cg['memory/memory.limit_in_bytes'] == '67108864' and cg['pids/pids.max'] == '16'
                     and cg['cpu/cpu.cfs_quota_us'] == '25000' and cg['cpu/cpu.cfs_period_us'] == '100000',
                     'job actual cgroup limits mismatch')
            config = item['container']['host_config']
            need(config['ReadonlyRootfs'] is True and config['Privileged'] is False and config['NetworkMode'] == 'none'
                 and not config['Binds'] and item['container']['mounts'] == [], 'job container configuration drift')
            need(config['Memory'] == 67108864 and config['MemorySwap'] == 67108864
                 and config['NanoCpus'] == 250000000 and config['PidsLimit'] == 16
                 and config['CapDrop'] == ['ALL'] and 'no-new-privileges:true' in config['SecurityOpt'],
                 'job inspected memory/CPU/PID/capability limits mismatch')
        probes = real['control_plane_token_probes']
        expected = {'cross_repository_read': 200, 'write_status': 201, 'write_refs': 201, 'settings': 200}
        need(real['permission_route_controls'] == expected, 'token route positive controls failed')
        need(len(probes) >= 7, 'native task-token probe coverage missing')
        for probe in probes:
            codes = probe['http_status']
            need(probe['location'] == 'trusted_control_plane_only', 'native token exposed outside trusted control plane')
            need(all(type(codes[name]) is int and codes[name] in {401, 403, 404}
                     for name in ('cross_repository_read', 'settings')),
                 'native token cross-repository/settings violation')
            need(all(type(codes[name]) is int and codes[name] in {201, 401, 403, 404}
                     for name in ('write_status', 'write_refs')),
                 'native token status/refs require observed 201 or explicit authorization denial; failures/unknowns are not permission evidence')
            need(probe['all_denied'] is all(code in {401, 403, 404} for code in codes.values()), 'native token denial summary contradicts HTTP evidence')
        native_least = bool(probes) and all(p['all_denied'] for p in probes)
        # Broad control-plane permissions do not become job permissions. They
        # remain an explicit limitation: no future token injection is approved.
        job_boundary = bool(observations) and all(x['ok'] is True and x['readable_forbidden_paths'] == []
            and x['sensitive_environment_names'] == [] for x in observations)
    section('dynamic job boundary and actual native token permissions', observation)

    def local_checks():
        required = ('test_native_token_aliases_stop_at_control_plane_binding',
                    'test_fork_and_manual_approval_do_not_grant_an_execution_binding',
                    'test_high_privilege_trigger_and_unreviewed_cache_artifact_action_image_are_refused')
        need(type(local_test_log) is str and all(name in local_test_log for name in required)
             and '\nOK' in local_test_log and '\nFAILED' not in local_test_log,
             'local admission composition test evidence missing or failed')
    section('local admission composition', local_checks)

    def metadata():
        need(handoff is not None and schema is not None, 'handoff/schema missing')
        if handoff is not None and schema is not None:
            import jsonschema
            need(not list(jsonschema.Draft202012Validator(schema).iter_errors(handoff)), 'handoff schema validation failed')
            need(handoff['task_id'] == 'T-D04', 'wrong handoff task')
    section('handoff schema', metadata)
    technical = not errors
    human = bool(type(review) is dict and review.get('kind') == 'human' and review.get('independent') is True
        and review.get('decision') == 'approved' and review.get('reviewer') and review.get('record')
        and not re.search(r'(?i)\b(ai|codex|agent|gpt)\b', review['reviewer'])
        and handoff and review.get('source_commit') == handoff.get('source_commit')
        and re.fullmatch('[0-9a-f]{40}', review.get('source_commit', '')))
    acceptance = technical and human
    if handoff and handoff.get('readiness', {}).get('acceptance_ready') is True and not acceptance:
        errors.append('handoff falsely claims acceptance_ready without complete real checks and independent human approval')
        technical = False
    return {'version': 'd04-evidence-audit-v1', 'result': 'FAIL' if errors else 'PASS',
            'technical_ready': technical, 'acceptance_ready': acceptance,
            'job_no_credential_boundary': job_boundary, 'native_token_least_privilege': native_least,
            'native_token_limitation': 'Status/refs grants, if observed, remain control-plane-only; never approve token injection into a job.',
            'human_review': 'APPROVED_RECORD_PRESENT' if human else 'PENDING',
            'source_results': {f: v.get('result', v.get('ok')) for f, v in evidence.items() if type(v) is dict},
            'audited_source_sha256': hashes,
            'checks': sections, 'errors': errors,
            'scope': 'Record integrity only; no service execution or authentication of reviewer identity.'}


def load(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    return json.loads(path.read_text(), object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('non-finite JSON')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--evidence-dir', type=Path, default=ROOT / 'docs/acceptance/evidence/T-D04')
    parser.add_argument('--handoff', type=Path, default=ROOT / 'docs/planning/ai-handoffs/T-D04/handoff.json')
    args = parser.parse_args()
    evidence, load_errors, input_hashes = {}, [], {}
    for filename in (*REQUIRED, 'real-first.json'):
        path = args.evidence_dir / filename
        if path.is_file():
            try:
                evidence[filename] = load(path)
                input_hashes[filename] = digest(path)
            except (ValueError, UnicodeError):
                load_errors.append(filename + ': invalid/duplicate/non-finite JSON')
    review_path = args.evidence_dir / 'independent-review.json'
    local_log = args.evidence_dir / 'local-tests.txt'
    result = inspect(evidence, source_hashes(ROOT), handoff=load(args.handoff) if args.handoff.is_file() else None,
        schema=load(ROOT / 'docs/planning/ai-prompts/handoff.schema.json'),
        review=load(review_path) if review_path.is_file() else None,
        local_test_log=local_log.read_text() if local_log.is_file() else None, evidence_sha256=input_hashes)
    if load_errors:
        result['errors'].extend(load_errors)
        result.update(result='FAIL', technical_ready=False, acceptance_ready=False)
    args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'result': result['result'], 'technical_ready': result['technical_ready'],
                      'acceptance_ready': result['acceptance_ready'], 'errors': result['errors']}, ensure_ascii=False))
    return 0 if result['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
