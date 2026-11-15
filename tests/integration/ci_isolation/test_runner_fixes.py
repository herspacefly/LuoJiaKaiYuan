"""D04 regression of the proposed B patch, with synthetic/loopback inputs only.

The B source tree is never edited: each run copies the reviewed runner files to
an isolated temporary directory, applies runner-fixes.patch and tests that copy.
No Gitea, Runner, Docker or platform command is executed by these tests.
"""
import copy
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock
import urllib.error
import urllib.request


REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
RUNNER_ROOT = REPOSITORY_ROOT / 'infra/runner'
PATCH = REPOSITORY_ROOT / 'docs/acceptance/evidence/T-D04/runner-fixes.patch'
_TEMP = None
_SAVED_MODULES = {}
_MODULE_NAMES = ('actions_demo', 'actions_policy', 'actions_rpc', 'actions_samples')
demo = suite = support = None


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def setUpModule():
    global _TEMP, demo, suite, support
    _TEMP = tempfile.TemporaryDirectory(prefix='td04-reviewed-runner-patch-')
    copied = Path(_TEMP.name) / 'infra/runner'
    shutil.copytree(RUNNER_ROOT, copied, ignore=shutil.ignore_patterns('.local', '__pycache__'))
    for mode in ('--check', None):
        command = ['git', 'apply'] + ([mode] if mode else []) + [str(PATCH)]
        completed = subprocess.run(command, cwd=_TEMP.name, capture_output=True, text=True)
        if completed.returncode:
            raise AssertionError('reviewed B patch does not apply: ' + completed.stderr)
    for name in _MODULE_NAMES:
        _SAVED_MODULES[name] = sys.modules.pop(name, None)
    sys.path.insert(0, str(copied))
    demo = load('actions_demo', copied / 'actions_demo.py')
    sys.modules['actions_demo'] = demo
    suite = load('td04_actions_suite_patched', copied / 'actions_suite.py')
    support = load('td04_actions_test_support', copied / 'tests/test_actions_demo.py')


def tearDownModule():
    if _TEMP is not None:
        sys.path[:] = [path for path in sys.path if not path.startswith(_TEMP.name)]
        _TEMP.cleanup()
    for name in _MODULE_NAMES:
        sys.modules.pop(name, None)
        if _SAVED_MODULES.get(name) is not None:
            sys.modules[name] = _SAVED_MODULES[name]


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, value):
        self.now += value


class APISequence:
    """Trusted API substitute: exact request recording, no network."""
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def call(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        value = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(value, Exception):
            raise value
        return copy.deepcopy(value)


def run_value(binding, **changes):
    return {'id': int(binding['run_id']), 'head_sha': binding['head_sha'], 'event': binding['event'],
            'status': 'in_progress', 'conclusion': None, **changes}


class ExactQueueTests(unittest.TestCase):
    def setUp(self):
        self.candidate = {'head': '1' * 40}
        self.queued = {'id': 8, 'head_sha': self.candidate['head'], 'event': 'push',
                       'status': 'queued', 'conclusion': None}
        self.clock = Clock()

    def fixture(self, *inventories):
        return types.SimpleNamespace(base='/repos/reviewed/fixed', api=APISequence(inventories))

    def wait(self, fixture, timeout=1):
        return suite.wait_queued_run(fixture, self.candidate, 'push', timeout=timeout,
                                     clock=self.clock, sleeper=self.clock.sleep)

    def test_eventual_exact_queue_with_unrelated_runs_uses_existing_budget(self):
        unrelated = {**self.queued, 'id': 90, 'head_sha': '2' * 40}
        wrong_event = {**self.queued, 'id': 91, 'event': 'pull_request'}
        fixture = self.fixture({'workflow_runs': []}, {'workflow_runs': [unrelated, wrong_event]},
                               {'workflow_runs': [unrelated, self.queued, wrong_event]})
        self.assertEqual(self.wait(fixture), self.queued)
        self.assertAlmostEqual(self.clock.now, .6)
        self.assertEqual(len(fixture.api.calls), 3)
        self.assertTrue(all(0 < options['timeout'] <= 1 for _, _, options in fixture.api.calls))

    def test_missing_exact_candidate_times_out_without_substituting_another_run(self):
        fixture = self.fixture({'workflow_runs': [{**self.queued, 'head_sha': '2' * 40}]})
        with self.assertRaisesRegex(demo.Refused, 'within budget'):
            self.wait(fixture)
        self.assertAlmostEqual(self.clock.now, 1)

    def test_duplicate_exact_candidates_refused_immediately(self):
        fixture = self.fixture({'workflow_runs': [self.queued, {**self.queued, 'id': 9}]})
        with self.assertRaisesRegex(demo.Refused, 'ambiguous'):
            self.wait(fixture)
        self.assertEqual(self.clock.now, 0)
        self.assertEqual(len(fixture.api.calls), 1)

    def test_running_or_terminal_exact_candidate_is_never_retried_or_accepted(self):
        for state in ('in_progress', 'completed', 'cancelled', 'unknown', None):
            with self.subTest(state=state):
                fixture = self.fixture({'workflow_runs': [{**self.queued, 'status': state}]})
                with self.assertRaises(demo.Refused):
                    self.wait(fixture)
                self.assertEqual(len(fixture.api.calls), 1)
                self.assertEqual(self.clock.now, 0)

    def test_pending_with_terminal_conclusion_or_invalid_id_refused(self):
        for changes in ({'conclusion': 'success'}, {'id': True}, {'id': '8'}, {'id': 0}):
            with self.subTest(changes=changes):
                fixture = self.fixture({'workflow_runs': [{**self.queued, **changes}]})
                with self.assertRaises(demo.Refused):
                    self.wait(fixture)

    def test_upstream_failure_or_invalid_inventory_fails_closed(self):
        for response in (RuntimeError('synthetic unavailable'), {}, None,
                         {'workflow_runs': {}}, {'workflow_runs': ['invalid']}):
            with self.subTest(response_type=type(response).__name__):
                fixture = self.fixture(response)
                with self.assertRaises((demo.Refused, RuntimeError)):
                    self.wait(fixture)
                self.assertEqual(len(fixture.api.calls), 1)


class FixtureCleanupTests(unittest.TestCase):
    def setUp(self):
        self.fixture = object.__new__(suite.Fixture)
        self.fixture.name = 'luojia-tb05-fixture-reviewed-canary'
        self.fixture.local = Path('/opt/luojia/d04-review-20261115/.local-synthetic')
        self.fixture.container_id = None
        self.identifier = 'a' * 64
        self.record = {'Id': self.identifier, 'Name': '/' + self.fixture.name,
            'Config': {'Labels': {'org.luojia.task': 'T-B05', 'org.luojia.fixture': self.fixture.name}},
            'State': {'Status': 'created', 'Running': False},
            'Mounts': [{'Type': 'bind', 'Source': str(self.fixture.local / 'gitea-data'), 'Destination': '/var/lib/gitea'},
                       {'Type': 'bind', 'Source': str(self.fixture.local / 'gitea-config'), 'Destination': '/etc/gitea'},
                       {'Type': 'tmpfs', 'Source': '', 'Destination': '/tmp'}]}
        self.ids = [self.identifier]
        self.calls = []
        self.removed = False

    def command(self, argv, **kwargs):
        self.calls.append(argv)
        verb = argv[3]
        if verb == 'ps':
            return '' if self.removed else '\n'.join(self.ids)
        if verb == 'inspect':
            return json.dumps([self.record])
        if verb == 'rm':
            self.removed = True
            return self.identifier
        raise AssertionError('unexpected Docker substitute command')

    def close(self):
        with mock.patch.object(suite.demo, 'command', side_effect=self.command):
            return self.fixture.close()

    def assert_no_remove(self):
        self.assertFalse(any(argv[3] == 'rm' for argv in self.calls))

    def test_partial_created_container_is_found_and_removed_by_exact_id(self):
        outcome = self.close()
        self.assertEqual(outcome, {'container_removed': True, 'residue': False, 'partial_create_recovered': True})
        self.assertEqual(self.fixture.container_id, self.identifier)
        name_filter = next(value for value in self.calls[0] if value.startswith('name='))[5:]
        self.assertIsNotNone(re.fullmatch(name_filter, '/' + self.fixture.name))
        self.assertIsNone(re.fullmatch(name_filter, '/' + self.fixture.name + '-foreign'))
        self.assertEqual([argv[4:] for argv in self.calls if argv[3] == 'rm'], [['-f', self.identifier]])

    def test_known_running_fixture_requires_same_ownership_then_cleans(self):
        self.fixture.container_id = self.identifier
        self.record['State'] = {'Status': 'running', 'Running': True}
        outcome = self.close()
        self.assertTrue(outcome['container_removed'])
        self.assertFalse(outcome['partial_create_recovered'])
        self.assertEqual(self.calls[0][3:], ['inspect', self.identifier])

    def test_no_partial_container_reports_no_removal(self):
        self.ids = []
        self.assertEqual(self.close(), {'container_removed': False, 'residue': False, 'partial_create_recovered': False})
        self.assert_no_remove()

    def test_unknown_or_duplicate_partial_identifiers_refused_without_removal(self):
        for identifiers in (['unknown'], ['a' * 64, 'b' * 64]):
            with self.subTest(identifiers=identifiers):
                self.ids, self.calls = identifiers, []
                with self.assertRaises(demo.Refused):
                    self.close()
                self.assert_no_remove()

    def test_foreign_name_id_task_label_or_fixture_label_refused(self):
        original = copy.deepcopy(self.record)
        changes = (
            lambda record: record.update(Name='/foreign'),
            lambda record: record.update(Id='b' * 64),
            lambda record: record['Config']['Labels'].update({'org.luojia.task': 'other'}),
            lambda record: record['Config']['Labels'].update({'org.luojia.fixture': 'other'}),
            lambda record: record['Config']['Labels'].pop('org.luojia.task'),
        )
        for mutate in changes:
            with self.subTest(mutation=changes.index(mutate)):
                self.record, self.calls = copy.deepcopy(original), []
                mutate(self.record)
                with self.assertRaises(demo.Refused):
                    self.close()
                self.assert_no_remove()

    def test_foreign_missing_extra_or_duplicate_mounts_refused(self):
        original = copy.deepcopy(self.record)
        changes = (
            lambda mounts: mounts[0].update(Source='/other/platform/data'),
            lambda mounts: mounts[0].update(Destination='/other/platform'),
            lambda mounts: mounts.pop(0),
            lambda mounts: mounts.append({'Type': 'volume', 'Source': 'foreign', 'Destination': '/foreign'}),
            lambda mounts: mounts.append(copy.deepcopy(mounts[0])),
            lambda mounts: mounts[2].update(Destination='/foreign'),
        )
        for mutate in changes:
            with self.subTest(mutation=changes.index(mutate)):
                self.record, self.calls = copy.deepcopy(original), []
                mutate(self.record['Mounts'])
                with self.assertRaises(demo.Refused):
                    self.close()
                self.assert_no_remove()

    def test_unrecorded_running_or_exited_container_is_not_auto_removed(self):
        for state in ({'Status': 'running', 'Running': True}, {'Status': 'exited', 'Running': False}, {},
                      {'Status': 'created', 'Running': 0}):
            with self.subTest(state=state):
                self.record['State'], self.calls = state, []
                with self.assertRaises(demo.Refused):
                    self.close()
                self.assert_no_remove()

    def test_cleanup_failure_or_residue_never_reports_clean(self):
        for failure in ('rm', 'residue'):
            with self.subTest(failure=failure):
                def command(argv, **kwargs):
                    if argv[3] == 'rm' and failure == 'rm':
                        raise demo.Refused('synthetic remove failure')
                    if argv[3] == 'ps' and self.removed and failure == 'residue':
                        return self.identifier
                    return self.command(argv, **kwargs)
                self.removed, self.calls, self.fixture.container_id = False, [], None
                with mock.patch.object(suite.demo, 'command', side_effect=command):
                    with self.assertRaises(demo.Refused):
                        self.fixture.close()


class NativeCancellationTests(unittest.TestCase):
    def setUp(self):
        gate, task = support.gate_for()
        self.binding = gate(task)
        self.event = threading.Event()
        self.clock = Clock()

    def monitor(self, source):
        return demo.NativeCancellation(self.binding, self.event, source, clock=self.clock)

    def test_exact_native_cancel_stops_without_caller_setting_event(self):
        source = APISequence([run_value(self.binding), run_value(self.binding, status='completed', conclusion='cancelled')])
        monitor = self.monitor(lambda _binding: source.call('GET', '/exact'))
        self.assertFalse(self.event.is_set())
        self.clock.now = .3
        self.assertTrue(monitor.is_set())
        self.assertTrue(self.event.is_set())
        self.assertEqual(monitor.finish()['result'], 'CANCELLED')
        self.assertFalse(monitor.failed)

    def test_active_exact_native_run_does_not_cancel_and_finish_rechecks(self):
        count = []
        monitor = self.monitor(lambda binding: count.append(binding) or run_value(binding))
        self.assertFalse(monitor.is_set())
        self.assertEqual(len(count), 1)
        self.assertEqual(monitor.finish()['result'], 'CHECKED_ACTIVE')
        self.assertEqual(len(count), 2)

    def test_missing_unknown_cross_run_or_failed_initial_state_cannot_start(self):
        variants = [None, {}, run_value(self.binding, id=999), run_value(self.binding, id=True),
                    run_value(self.binding, head_sha='9' * 40), run_value(self.binding, event='pull_request'),
                    run_value(self.binding, status='unknown'), run_value(self.binding, status='completed', conclusion='success'),
                    run_value(self.binding, status='completed', conclusion='cancelled'),
                    run_value(self.binding, conclusion='failure')]
        for value in variants:
            with self.subTest(value=value):
                event = threading.Event()
                with self.assertRaisesRegex(demo.Refused, 'not active'):
                    demo.NativeCancellation(self.binding, event, lambda _binding: value)
                self.assertTrue(event.is_set())
        with self.assertRaises(demo.Refused):
            self.monitor(None)

    def test_upstream_exception_stops_and_remains_failed_even_after_recovery(self):
        responses = APISequence([run_value(self.binding), RuntimeError('synthetic-private-sentinel'), run_value(self.binding)])
        monitor = self.monitor(lambda _binding: responses.call('GET', '/exact'))
        self.clock.now = .3
        self.assertTrue(monitor.is_set())
        self.assertEqual(monitor.finish()['result'], 'FAILED_CLOSED')
        self.assertEqual(len(responses.calls), 2)
        self.assertNotIn('synthetic-private-sentinel', json.dumps(monitor.finish()))

    def test_final_check_prevents_pass_if_status_source_fails_after_execution(self):
        responses = APISequence([run_value(self.binding), {}])
        monitor = self.monitor(lambda _binding: responses.call('GET', '/exact'))
        self.assertEqual(monitor.finish()['result'], 'FAILED_CLOSED')
        self.assertTrue(monitor.failed)

    def test_native_source_checks_fixture_identity_and_uses_short_precise_lookup(self):
        repo = self.binding['repository']
        fixture = types.SimpleNamespace(url=repo['instance_url'], repo={'id': repo['id'], 'full_name': repo['full_name']},
                                        base='/repos/reviewed/fixed', api=APISequence([run_value(self.binding)]))
        self.assertEqual(suite.read_native_run(fixture, self.binding), run_value(self.binding))
        self.assertEqual(fixture.api.calls, [('GET', '/repos/reviewed/fixed/actions/runs/801', {'timeout': .5})])
        for key, value in (('instance_url', 'http://127.0.0.1:1'), ('id', 999), ('full_name', 'other/private')):
            binding = copy.deepcopy(self.binding)
            binding['repository'][key] = value
            with self.subTest(repository_field=key), self.assertRaises(demo.Refused):
                suite.read_native_run(fixture, binding)
        self.assertEqual(len(fixture.api.calls), 1)


class NativeBridgeLoopbackTests(unittest.TestCase):
    def start_server(self, source, *, controller=None):
        temporary = tempfile.TemporaryDirectory(prefix='td04-native-bridge-')
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        gate, task = support.gate_for()
        binding = gate(task)
        controller = controller or support.FakeController(root)
        server = demo.BridgeServer(('127.0.0.1', 0), gate, controller, root, cancellation_source=source)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        def close():
            server.shutdown()
            server.server_close()
            thread.join(2)
        self.addCleanup(close)
        self.server, self.controller, self.binding = server, controller, binding
        return root

    def post(self):
        request = urllib.request.Request('http://127.0.0.1:' + str(self.server.server_port) + '/fixed',
            data=json.dumps({'sha': self.binding['head_sha'], 'run_id': self.binding['run_id'], 'mode': 'success'}).encode(),
            headers={'Content-Type': 'application/json', 'X-Luojia-Bridge': self.server.nonce})
        try:
            with urllib.request.urlopen(request, timeout=3) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def test_bridge_loopback_native_cancel_reaches_running_controller_without_injection(self):
        called = []
        def source(binding):
            called.append(binding)
            return run_value(binding, **({'status': 'completed', 'conclusion': 'cancelled'} if len(called) > 1 else {}))
        self.start_server(source)
        original = self.controller.run_sample
        def running(*args, cancel_event, **kwargs):
            deadline = time.monotonic() + 1
            while not cancel_event.is_set() and time.monotonic() < deadline:
                time.sleep(.02)
            self.assertTrue(cancel_event.is_set())
            outcome = original(*args, cancel_event=cancel_event, **kwargs)
            outcome['execution'] = {'status': 'cancelled', 'exit_code': None}
            return outcome
        self.controller.run_sample = running
        status, report = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(report['execution']['status'], 'cancelled')
        self.assertEqual(report['cleanup']['status'], 'clean')
        self.assertEqual(report['policy_status'], 'deny')
        self.assertEqual(report['native_cancellation']['result'], 'CANCELLED')
        self.assertGreaterEqual(len(called), 2)

    def test_invalid_initial_native_source_never_reaches_controller(self):
        self.start_server(lambda _binding: {})
        status, report = self.post()
        self.assertEqual(status, 403)
        self.assertEqual(report, {'error': 'bridge refused'})
        self.assertEqual(self.controller.calls, [])

    def test_final_native_failure_denies_even_if_controller_reported_success(self):
        calls = []
        def source(binding):
            calls.append(binding)
            if len(calls) > 1:
                raise RuntimeError('synthetic-private-sentinel')
            return run_value(binding)
        root = self.start_server(source)
        status, report = self.post()
        self.assertEqual(status, 200)
        self.assertEqual(report['execution']['status'], 'succeeded')
        self.assertEqual(report['cleanup']['status'], 'clean')
        self.assertEqual(report['policy_status'], 'deny')
        self.assertEqual(report['native_cancellation']['result'], 'FAILED_CLOSED')
        stored = root / ('task-' + str(self.binding['task_id']) + '.json')
        self.assertNotIn('synthetic-private-sentinel', stored.read_text())
        self.assertEqual(json.loads(stored.read_text()), report)


if __name__ == '__main__':
    unittest.main(verbosity=2)
