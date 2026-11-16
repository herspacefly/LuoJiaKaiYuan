"""Queue gate regressions with synthetic native API replies; no services."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import actions_suite as suite


HEAD = '1' * 40


class QueueGateTests(unittest.TestCase):
    def fixture(self, rows):
        snapshots = iter(rows)
        api = SimpleNamespace(call=lambda *args: {'workflow_runs': next(snapshots)})
        return SimpleNamespace(api=api, base='/repos/fixed/reviewed')

    def wait(self, callback, timeout=60):
        self.assertEqual(timeout, 60)
        for _ in range(4):
            value = callback()
            if value:
                return value
        raise suite.demo.Refused('bounded wait expired')

    def run_gate(self, rows, candidate=None):
        candidate = candidate if candidate is not None else {'head': HEAD}
        with patch.object(suite, 'wait_for', self.wait):
            return suite.wait_candidate_queued(self.fixture(rows), candidate, 'pull_request')

    def row(self, **changes):
        return {'id': 8, 'head_sha': HEAD, 'event': 'pull_request', 'status': 'queued', 'conclusion': None, **changes}

    def test_precise_candidate_can_become_visible_after_old_history(self):
        candidate = {'head': HEAD}
        rows = [[self.row(head_sha='2' * 40, status='completed', conclusion='success')], [], [self.row()]]
        self.assertEqual(self.run_gate(rows, candidate), [self.row()])
        self.assertEqual(candidate['queue_observation']['polls'], 3)

    def test_duplicate_candidates_are_not_selected_arbitrarily(self):
        with self.assertRaises(suite.QueueRefused) as raised:
            self.run_gate([[self.row(), self.row(id=9)]])
        self.assertEqual(raised.exception.queue_observation['matching_count'], 2)
        self.assertEqual([r['id'] for r in raised.exception.queue_observation['matching_runs']], [8, 9])

    def test_timeout_preserves_empty_precise_candidate_observation(self):
        with self.assertRaises(suite.QueueRefused) as raised:
            self.run_gate([[], [], [], []])
        self.assertEqual(raised.exception.queue_observation['polls'], 4)
        self.assertEqual(raised.exception.queue_observation['matching_count'], 0)

    def test_completed_and_running_candidates_never_start_a_runner(self):
        for status, conclusion in [('completed', 'success'), ('in_progress', None)]:
            with self.subTest(status=status):
                with self.assertRaises(suite.QueueRefused):
                    self.run_gate([[self.row(status=status, conclusion=conclusion)]])

    def test_failure_diagnostics_never_copy_arbitrary_native_fields(self):
        sentinel = 'synthetic-private-native-token'
        with self.assertRaises(suite.QueueRefused) as raised:
            self.run_gate([[self.row(status=sentinel, conclusion=sentinel, token=sentinel, description=sentinel)]])
        self.assertNotIn(sentinel, repr(raised.exception.queue_observation))
        self.assertEqual(raised.exception.queue_observation['matching_runs'][0]['status'], 'unrecognized')


class PullRequestFixture:
    """Synthetic native push queue: pending pushes can discover a later PR."""
    def __init__(self, flush_failure=False):
        self.api = self
        self.base = '/repos/synthetic/reviewed'
        self.calls = []
        self.pending = []
        self.runs = []
        self.pr_exists = False
        self.flush_failure = flush_failure
        self.head = '3' * 40

    def call(self, method, path, body=None, **kwargs):
        if method != 'POST':
            raise AssertionError('unexpected synthetic API method')
        if path.endswith('/contents/pr-data.txt'):
            self.calls.append('head-push')
            self.pending.append(self.head)
            return {'commit': {'sha': self.head}}
        if path.endswith('/pulls'):
            self.calls.append('pr-create')
            self.pr_exists = True
            self.runs.append({'event': 'pull_request', 'action': 'opened', 'trigger_event': 'pull_request',
                              'head_sha': self.head})
            return {'number': 1}
        if path.endswith('/branches'):
            return {}
        if '/contents/' in path:
            return {'commit': {'sha': '2' * 40}}
        raise AssertionError('unexpected synthetic API path')

    def process_pending(self):
        for head in self.pending:
            if self.pr_exists:
                self.runs.append({'event': 'pull_request_sync', 'action': 'synchronized',
                                  'trigger_event': 'pull_request', 'head_sha': head})
        self.pending.clear()

    def cli(self, args):
        self.calls.append('flush')
        if args != ['manager', 'flush-queues', '--timeout', '30s']:
            raise AssertionError('barrier must use positive blocking official CLI')
        if self.flush_failure:
            raise suite.demo.Refused('synthetic queue flush failed')
        self.process_pending()
        return ''


class PullRequestPreparationTests(unittest.TestCase):
    def test_head_push_is_processed_before_pr_creation(self):
        fixture = PullRequestFixture()
        candidate = suite.new_pr_candidate(fixture)
        fixture.process_pending()
        self.assertEqual(fixture.calls, ['head-push', 'flush', 'pr-create'])
        self.assertEqual([(r['event'], r['action']) for r in fixture.runs], [('pull_request', 'opened')])
        self.assertEqual(candidate['pre_pr_queue_flush'], {
            'stage': 'head-push-before-pr-create', 'result': 'PASS', 'timeout_seconds': 30,
            'blocking': True, 'head_sha': candidate['head'],
            'command': ['manager', 'flush-queues', '--timeout', '30s']})

    def test_failed_flush_never_creates_a_pull_request(self):
        fixture = PullRequestFixture(flush_failure=True)
        with self.assertRaisesRegex(suite.demo.Refused, 'queue flush failed'):
            suite.new_pr_candidate(fixture)
        self.assertEqual(fixture.calls, ['head-push', 'flush'])
        self.assertFalse(fixture.pr_exists)
        self.assertEqual(fixture.runs, [])

    def test_delayed_head_push_can_create_a_sync_run_if_the_pr_already_exists(self):
        fixture = PullRequestFixture()
        fixture.call('POST', fixture.base + '/contents/pr-data.txt')
        fixture.call('POST', fixture.base + '/pulls')
        fixture.process_pending()
        self.assertEqual([(r['event'], r['action']) for r in fixture.runs],
                         [('pull_request', 'opened'), ('pull_request_sync', 'synchronized')])
        self.assertTrue(all(r['trigger_event'] == 'pull_request' and r['head_sha'] == fixture.head
                            for r in fixture.runs))


class FixedBuildContextTests(unittest.TestCase):
    def test_fixed_context_modes_and_bytes_are_stable_under_private_operator_umask(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            contents = {'Dockerfile.actions-sample': b'FROM synthetic-fixed-base\n',
                        'actions_samples.py': b'print("reviewed fixed harmless sample")\n'}
            for name, value in contents.items():
                (root / name).write_bytes(value)
            (root / 'isolation-policy.json').write_text('{}\n')
            base_ref = 'synthetic-fixed-base@sha256:' + '1' * 64
            (root / 'base-image.lock.json').write_text(json.dumps({
                'image': {'repository': 'synthetic-fixed-base', 'platform_digest': 'sha256:' + '1' * 64}}))
            original_read = Path.read_text
            records = []

            def read_text(path, *args, **kwargs):
                if str(path) == '/opt/luojia/b04-demo/infra/runner/controller.json':
                    return json.dumps({'owner': 'synthetic-controller'})
                if str(path) == '/opt/luojia/b04-demo/image-receipt.json':
                    return json.dumps({'base_content_id': 'sha256:' + '2' * 64, 'base_image': base_ref})
                return original_read(path, *args, **kwargs)

            def command(argv, **kwargs):
                args = argv[len(suite.PRIVATE):]
                if args[0] == 'build':
                    context = Path(args[-1])
                    self.assertEqual(context.stat().st_mode & 0o777, 0o700)
                    self.assertEqual({p.name for p in context.iterdir()}, set(contents))
                    actual = {}
                    for name, expected in contents.items():
                        path = context / name
                        self.assertEqual(path.stat().st_mode & 0o777, 0o644)
                        self.assertEqual(path.read_bytes(), expected)
                        actual[name] = (path.stat().st_mode & 0o777, path.read_bytes())
                    records.append(actual)
                    return ''
                if args[:2] == ['image', 'inspect']:
                    return json.dumps([{'Id': 'sha256:' + '3' * 64}])
                raise AssertionError('unexpected synthetic Docker build command')

            for mask in (0o022, 0o077):
                local = root / ('private-' + str(mask))
                local.mkdir(mode=0o700)
                previous_mask = os.umask(mask)
                try:
                    with patch.object(suite, 'ROOT', root), patch.object(Path, 'read_text', read_text), \
                         patch.object(suite.demo, 'command', command):
                        suite.prepare_sample(local)
                finally:
                    os.umask(previous_mask)
                self.assertEqual((local / 'controller.json').stat().st_mode & 0o777, 0o600)
            self.assertEqual(records[0], records[1])


class FixtureDocker:
    """An explicit Docker protocol double, never a daemon or real network."""
    container_id = 'c' * 64
    network_id = 'd' * 64

    def __init__(self):
        self.container = None
        self.network = None
        self.calls = []
        self.start_failure = True
        self.create_timeout = None
        self.remove_failure = False

    def __call__(self, argv, **kwargs):
        command = argv[len(suite.DOCKER):]
        self.calls.append(command)
        if command[:2] == ['ps', '-aq']:
            return self.filtered(self.container, command)
        if command[:3] == ['network', 'ls', '-q']:
            return self.filtered(self.network, command)
        if command[0] == 'inspect':
            return json.dumps([self.container])
        if command[:2] == ['network', 'inspect']:
            return json.dumps([self.network])
        if command[:2] == ['network', 'create']:
            self.network = {'Id': self.network_id, 'Name': command[-1], 'Driver': 'bridge',
                            'Internal': '--internal' in command, 'Labels': self.labels(command), 'Containers': {},
                            'Options': dict(command[i + 1].split('=', 1)
                                            for i, part in enumerate(command) if part == '--opt')}
            if self.create_timeout == 'network':
                raise subprocess.TimeoutExpired('synthetic Docker network create', 60)
            return self.network_id
        if command[0] == 'create':
            self.container = {'Id': self.container_id, 'Name': '/' + command[command.index('--name') + 1],
                              'Config': {'Labels': self.labels(command)},
                              'State': {'Status': 'created', 'Running': False},
                              'Mounts': [{'Type': 'bind', 'Source': command[i + 1].split(':')[0],
                                          'Destination': command[i + 1].split(':')[1]}
                                         for i, value in enumerate(command) if value == '-v']}
            if self.network is not None:
                self.network['Containers'][self.container_id] = {}
            if self.create_timeout == 'container':
                raise subprocess.TimeoutExpired('synthetic Docker container create', 60)
            return self.container_id
        if command[0] == 'start':
            if self.start_failure:
                raise suite.demo.Refused('synthetic Docker start failed')
            return self.container_id
        if command[0] == 'rm':
            if self.remove_failure:
                raise suite.demo.Refused('synthetic Docker removal failed')
            self.container = None
            if self.network is not None:
                self.network['Containers'].pop(self.container_id, None)
            return self.container_id
        if command[:2] == ['network', 'rm']:
            self.network = None
            return self.network_id
        raise AssertionError('unexpected synthetic Docker command: ' + repr(command))

    @staticmethod
    def filtered(actual, command):
        if actual is None:
            return ''
        value = command[command.index('--filter') + 1]
        if value.startswith('name='):
            return actual['Id'] if re.fullmatch(value[5:], actual['Name']) else ''
        if value.startswith('id='):
            return actual['Id'] if actual['Id'] == value[3:] else ''
        raise AssertionError('unexpected inventory filter')

    @staticmethod
    def labels(command):
        return dict(command[i + 1].split('=', 1) for i, part in enumerate(command) if part == '--label')


class FixtureLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        lock = self.root / 'infra/platform/images.lock.json'
        lock.parent.mkdir(parents=True)
        lock.write_text(json.dumps({'images': {'gitea': {'ref': 'synthetic-fixed-image@sha256:' + '0' * 64}}}))
        local = self.root / 'private'
        local.mkdir()
        self.fixture = suite.Fixture(local)
        self.docker = FixtureDocker()
        for patcher in (patch.object(suite, 'DEPLOY', self.root),
                        patch.object(suite.demo, 'command', self.docker),
                        patch.object(suite.os, 'chown')):
            patcher.start()
            self.addCleanup(patcher.stop)

    def failed_start(self):
        with self.assertRaises((suite.demo.Refused, subprocess.TimeoutExpired)):
            self.fixture.start()

    def test_explicit_default_bridge_control_never_creates_or_removes_a_network(self):
        self.fixture = suite.Fixture(self.fixture.local, network_mode='bridge')
        self.failed_start()
        create = next(command for command in self.docker.calls if command[0] == 'create')
        self.assertEqual(create[create.index('--network') + 1], 'bridge')
        self.assertTrue(self.fixture.close()['container_removed'])
        self.assertFalse(any(command[:2] in (['network', 'create'], ['network', 'rm'])
                             for command in self.docker.calls))

    def test_unknown_fixture_network_mode_is_refused(self):
        for mode in ('host', 'none', 'foreign-network'):
            with self.subTest(mode=mode), self.assertRaises(suite.demo.Refused):
                suite.Fixture(self.fixture.local, network_mode=mode)

    def test_start_failure_after_create_is_cleaned_with_its_dedicated_network(self):
        self.failed_start()
        self.assertEqual(self.fixture.container_id, self.docker.container_id)
        create = next(command for command in self.docker.calls if command[0] == 'create')
        self.assertEqual(create[create.index('--network') + 1], self.docker.network_id)
        self.assertEqual(self.docker.network['Options']['com.docker.network.bridge.host_binding_ipv4'], '127.0.0.1')
        self.assertFalse(self.docker.network['Internal'])
        self.assertEqual(create[create.index('-p') + 1], f'127.0.0.1:{self.fixture.port}:3000')
        self.assertFalse(any(command[0] == 'run' for command in self.docker.calls))
        self.assertEqual(self.fixture.close(), {'container_removed': True, 'network_removed': True, 'residue': False})
        self.assertIsNone(self.docker.container)
        self.assertIsNone(self.docker.network)
        self.assertEqual(self.fixture.close()['residue'], False)

    def test_container_create_timeout_recovers_by_exact_name_and_both_labels(self):
        self.docker.create_timeout = 'container'
        self.failed_start()
        self.assertIsNone(self.fixture.container_id)
        self.assertTrue(self.fixture.close()['container_removed'])
        self.assertIsNone(self.docker.container)
        self.assertIsNone(self.docker.network)

    def test_network_create_timeout_recovers_owned_network_without_claiming_a_container(self):
        self.docker.create_timeout = 'network'
        self.failed_start()
        self.assertIsNone(self.fixture.network_id)
        self.assertEqual(self.fixture.close(), {'container_removed': False, 'network_removed': True, 'residue': False})

    def test_foreign_task_or_fixture_label_is_never_deleted(self):
        self.failed_start()
        for key in ('org.luojia.task', 'org.luojia.fixture'):
            with self.subTest(key=key):
                original = self.docker.container['Config']['Labels'][key]
                self.docker.container['Config']['Labels'][key] = 'foreign'
                before = len(self.docker.calls)
                with self.assertRaisesRegex(suite.demo.Refused, 'ownership drift'):
                    self.fixture.close()
                self.assertFalse(any(command[0] == 'rm' for command in self.docker.calls[before:]))
                self.docker.container['Config']['Labels'][key] = original

    def test_preexisting_resources_are_not_owned_by_this_creation_attempt(self):
        self.failed_start()
        self.fixture.ownership_started = False
        with self.assertRaisesRegex(suite.demo.Refused, 'ownership unknown'):
            self.fixture.close()
        self.assertIsNotNone(self.docker.container)

    def test_network_with_foreign_label_or_changed_binding_policy_is_not_deleted(self):
        self.failed_start()
        for mutate, restore in (
                (lambda: self.docker.network['Labels'].update({'org.luojia.task': 'foreign'}),
                 lambda: self.docker.network['Labels'].update({'org.luojia.task': 'T-B05'})),
                (lambda: self.docker.network.update(Internal=True),
                 lambda: self.docker.network.update(Internal=False)),
                (lambda: self.docker.network['Options'].update({'com.docker.network.bridge.host_binding_ipv4': '0.0.0.0'}),
                 lambda: self.docker.network['Options'].update({'com.docker.network.bridge.host_binding_ipv4': '127.0.0.1'}))):
            mutate()
            with self.assertRaisesRegex(suite.demo.Refused, 'network ownership or loopback binding drift'):
                self.fixture.close()
            self.assertIsNotNone(self.docker.container)
            self.assertIsNotNone(self.docker.network)
            restore()

    def test_network_with_other_endpoints_is_retained_and_refused(self):
        self.failed_start()
        self.docker.network['Containers']['foreign-endpoint'] = {}
        with self.assertRaisesRegex(suite.demo.Refused, 'remaining endpoints'):
            self.fixture.close()
        self.assertIsNone(self.docker.container)
        self.assertIsNotNone(self.docker.network)

    def test_known_container_id_cannot_hide_behind_a_rename_and_detach(self):
        self.failed_start()
        self.docker.container['Name'] = '/renamed-owned-container'
        self.docker.network['Containers'].clear()
        with self.assertRaisesRegex(suite.demo.Refused, 'container ownership drift'):
            self.fixture.close()
        self.assertIsNotNone(self.docker.container)
        self.assertIsNotNone(self.docker.network)

    def test_known_network_id_cannot_hide_behind_a_rename(self):
        self.failed_start()
        self.docker.network['Name'] = 'renamed-owned-network'
        with self.assertRaisesRegex(suite.demo.Refused, 'network ownership or loopback binding drift'):
            self.fixture.close()
        self.assertIsNotNone(self.docker.container)
        self.assertIsNotNone(self.docker.network)

    def test_failed_remove_never_reports_clean(self):
        self.failed_start()
        self.docker.remove_failure = True
        with self.assertRaisesRegex(suite.demo.Refused, 'removal failed'):
            self.fixture.close()
        self.assertIsNotNone(self.docker.container)

    def test_cleanup_failure_is_persisted_even_if_an_earlier_step_already_failed(self):
        report = self.root / 'suite.json'
        with patch.object(suite, 'ROOT', self.root / 'infra/runner'), \
             patch.object(suite.os, 'geteuid', return_value=0), \
             patch.object(suite, 'prepare_sample', side_effect=suite.demo.Refused('synthetic preparation failure')), \
             patch.object(suite.Fixture, 'close', side_effect=suite.demo.Refused('synthetic cleanup failure')):
            with self.assertRaisesRegex(suite.demo.Refused, 'cleanup failure'):
                suite.suite(report)
        result = json.loads(report.read_text())
        self.assertEqual(result['result'], 'FAIL')
        self.assertEqual(result['fixture_cleanup']['status'], 'failed')
        self.assertIsNone(result['fixture_cleanup']['residue'])


if __name__ == '__main__':
    unittest.main()
