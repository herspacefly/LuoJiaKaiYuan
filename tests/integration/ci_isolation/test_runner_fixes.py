"""D04 regression of the proposed B patch, with synthetic/loopback inputs only.

The B source tree is never edited: each run copies the reviewed runner files to
an isolated temporary directory, restores the two B files from the explicit
pre-fix Git baseline, applies runner-fixes.patch and tests that copy.
No Gitea, Runner, Docker or platform command is executed by these tests.
"""
import ast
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
PATCH_BASELINE = 'ef56f016d5b703853f68bc083c337d14c36f767b'
PATCHED_B_FILES = ('actions_demo.py', 'actions_suite.py')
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
    # The working tree may already contain the authorized B fix. Restore only
    # its two patch inputs from the reviewed, immutable pre-fix source so the
    # same regression remains runnable before and after integration.
    for name in PATCHED_B_FILES:
        original = subprocess.run(
            ['git', 'show', PATCH_BASELINE + ':infra/runner/' + name],
            cwd=REPOSITORY_ROOT, capture_output=True, timeout=10)
        if original.returncode:
            raise AssertionError('reviewed pre-fix B source is unavailable: ' + name)
        (copied / name).write_bytes(original.stdout)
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


class InterruptedNativeRecoveryTests(unittest.TestCase):
    def setUp(self):
        gate, task = support.gate_for(mode='sleep')
        self.binding = gate(task)
        core = {key: self.binding[key] for key in demo.policy_module.BINDING_FIELDS}
        self.report = demo.policy_module.reduce_report(core, {'status': 'timed_out', 'exit_code': None},
                                                       {'status': 'clean', 'residue': False})
        self.report.update(task_id=self.binding['task_id'], run_id=self.binding['run_id'])
        repo = self.binding['repository']
        self.fixture = types.SimpleNamespace(url=repo['instance_url'],
            repo={'id': repo['id'], 'full_name': repo['full_name']}, base='/repos/' + repo['full_name'])
        self.calls = []
        self.state = 'initial'
        self.native = run_value(self.binding)
        self.ordinary_completes = True
        self.force_completes = True
        self.fail_stage = None
        self.drift_stage = None
        self.clock = Clock()
        self.fixture.api = types.SimpleNamespace(call=self.call)

    def call(self, method, path, value=None, **options):
        self.calls.append((method, path, copy.deepcopy(value), options))
        operation = ('force' if path.endswith('/force-cancel') else 'cancel') if method == 'POST' else 'read-' + self.state
        if operation == self.fail_stage:
            raise demo.Refused('synthetic upstream rejection')
        if method == 'POST':
            self.state = operation
            if (operation == 'cancel' and self.ordinary_completes) or (operation == 'force' and self.force_completes):
                self.native = run_value(self.binding, status='completed', conclusion='cancelled')
        run = copy.deepcopy(self.native)
        if self.state == self.drift_stage:
            run['id'] = 999
        return run

    def recover(self, code=-9):
        before = copy.deepcopy(self.report)
        try:
            return suite.recover_interrupted_native_run(self.fixture, self.binding, self.report, code,
                cancel_wait=.4, force_wait=.4, clock=self.clock, sleeper=self.clock.sleep)
        finally:
            self.assertEqual(self.report, before, 'recovery changed execution or cleanup evidence')

    def writes(self):
        return [path for method, path, _, _ in self.calls if method == 'POST']

    def test_ordinary_cancel_confirms_terminal_without_force_or_evidence_rewrite(self):
        receipt = self.recover()
        self.assertEqual(receipt['result'], 'PASS')
        self.assertEqual(receipt['method'], 'cancel')
        self.assertEqual(receipt['before']['status'], 'in_progress')
        self.assertEqual(receipt['after']['conclusion'], 'cancelled')
        self.assertEqual(self.writes(), [self.fixture.base + '/actions/runs/801/cancel'])
        self.assertTrue(all(options['timeout'] <= .5 for _, _, _, options in self.calls))

    def test_unacknowledged_cancel_uses_force_only_after_bounded_wait(self):
        self.ordinary_completes = False
        receipt = self.recover()
        self.assertEqual(receipt['result'], 'PASS')
        self.assertEqual(receipt['method'], 'force-cancel')
        self.assertEqual(receipt['after']['conclusion'], 'cancelled')
        self.assertAlmostEqual(self.clock.now, .4)
        self.assertEqual(self.writes(), [self.fixture.base + '/actions/runs/801/cancel',
                                        self.fixture.base + '/actions/runs/801/force-cancel'])
        force_at = next(index for index, call in enumerate(self.calls) if call[1].endswith('/force-cancel'))
        cancel_at = next(index for index, call in enumerate(self.calls) if call[1].endswith('/cancel'))
        self.assertGreaterEqual(sum(call[0] == 'GET' for call in self.calls[cancel_at + 1:force_at]), 2)

    def test_already_completed_run_is_never_changed_even_if_native_success(self):
        for conclusion in ('cancelled', 'failure', 'success', 'skipped', None):
            with self.subTest(conclusion=conclusion):
                self.native = run_value(self.binding, status='completed', conclusion=conclusion)
                self.calls = []
                receipt = self.recover()
                self.assertEqual(receipt['method'], 'already_completed')
                self.assertEqual(self.writes(), [])
                self.assertEqual(receipt['result'], 'PASS' if conclusion in {'cancelled', 'failure'} else 'NOT_MODIFIED_COMPLETED')

    def test_normal_missing_or_boolean_exit_never_queries_native_run(self):
        for code in (0, None, True, False, '-9'):
            with self.subTest(code=code), self.assertRaises(demo.Refused):
                self.recover(code)
        self.assertEqual(self.calls, [])

    def test_unproven_binding_cross_repository_cleanup_or_denial_never_queries(self):
        original_binding, original_report, original_base = copy.deepcopy(self.binding), copy.deepcopy(self.report), self.fixture.base
        changes = (
            lambda: self.binding.update(task_id=True),
            lambda: self.report.update(task_id='101'),
            lambda: self.report.update(run_id='999'),
            lambda: self.report.update(binding={}),
            lambda: self.report.update(policy_status='pass'),
            lambda: self.report['cleanup'].update(status='failed'),
            lambda: self.report['cleanup'].update(residue=True),
            lambda: self.report['cleanup'].update(residue=0),
            lambda: self.report['cleanup'].pop('residue'),
            lambda: setattr(self.fixture, 'base', '/repos/foreign/private'),
        )
        for index, mutate in enumerate(changes):
            self.binding, self.report, self.fixture.base = copy.deepcopy(original_binding), copy.deepcopy(original_report), original_base
            with self.subTest(mutation=index):
                mutate()
                with self.assertRaises(demo.Refused):
                    self.recover()
                self.assertEqual(self.calls, [])

    def test_wrong_native_identity_unknown_or_inconsistent_state_refuses_before_write(self):
        for changes in ({'id': 999}, {'id': True}, {'head_sha': '9' * 40}, {'event': 'pull_request'},
                        {'status': 'unknown'}, {'conclusion': 'success'}):
            with self.subTest(changes=changes):
                self.native, self.calls = run_value(self.binding, **changes), []
                with self.assertRaises(demo.Refused):
                    self.recover()
                self.assertEqual(self.writes(), [])

    def test_initial_query_or_ordinary_cancel_rejection_cannot_escalate(self):
        for stage in ('read-initial', 'cancel'):
            with self.subTest(stage=stage):
                self.fail_stage, self.calls = stage, []
                with self.assertRaises(demo.Refused):
                    self.recover()
                self.assertFalse(any(path.endswith('/force-cancel') for path in self.writes()))

    def test_failure_or_identity_drift_during_cancel_confirmation_cannot_force(self):
        self.ordinary_completes = False
        for failure in ('unavailable', 'wrong-run'):
            with self.subTest(failure=failure):
                self.state, self.calls = 'initial', []
                self.fail_stage = 'read-cancel' if failure == 'unavailable' else None
                self.drift_stage = 'cancel' if failure == 'wrong-run' else None
                with self.assertRaises(demo.Refused):
                    self.recover()
                self.assertFalse(any(path.endswith('/force-cancel') for path in self.writes()))

    def test_force_rejection_or_missing_terminal_confirmation_never_passes(self):
        self.ordinary_completes = False
        for failure in ('force', 'read-force', 'unresponsive'):
            with self.subTest(failure=failure):
                self.state, self.calls, self.native = 'initial', [], run_value(self.binding)
                self.fail_stage = failure if failure != 'unresponsive' else None
                self.force_completes = failure != 'unresponsive'
                self.clock = Clock()
                with self.assertRaises(demo.Refused):
                    self.recover()
                self.assertLessEqual(self.clock.now, .8)

    def failing_finally(self, local):
        # Execute the real trusted cleanup block with protocol substitutes so
        # an upstream recovery error cannot mask the original job exception.
        module = ast.parse(Path(suite.__file__).read_text())
        function = next(node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == 'run_candidate')
        finalbody = next(node.finalbody for node in function.body if isinstance(node, ast.Try))
        block = compile(ast.Module(body=finalbody, type_ignores=[]), '<trusted Runner cleanup block>', 'exec')
        noop = lambda *args, **kwargs: None
        bridge = types.SimpleNamespace(reports={self.binding['task_id']: self.report},
            close_admission=noop, wait_drained=noop, shutdown=noop, server_close=noop)
        context = dict(vars(suite))
        def recovery_failure(*args, **kwargs):
            raise demo.Refused('synthetic recovery failure')
        context.update(bridge=bridge, process=types.SimpleNamespace(returncode=-9, poll=lambda: -9),
            controller=types.SimpleNamespace(cancel=noop, _inventory=lambda: []),
            gate=types.SimpleNamespace(cancel_events={self.binding['task_id']: threading.Event()},
                                       bindings={self.binding['task_id']: self.binding}),
            fixture=types.SimpleNamespace(api=types.SimpleNamespace(call=lambda *args, **kwargs: {'runners': []}), base=self.fixture.base),
            registration=types.SimpleNamespace(stem='reviewed-runner'), registration_data=None,
            proxy=types.SimpleNamespace(shutdown=noop, server_close=noop), local=local, negative_report=None,
            recover_interrupted_native_run=recovery_failure)
        exec(block, context)

    def test_recovery_error_preserves_original_exception_and_cleanup_receipt(self):
        class OriginalJobError(RuntimeError):
            pass
        with tempfile.TemporaryDirectory(prefix='td04-recovery-exception-') as directory:
            local = Path(directory)
            try:
                raise OriginalJobError('synthetic original job failure')
            except OriginalJobError:
                self.failing_finally(local)
                self.assertIs(sys.exc_info()[0], OriginalJobError)
            stored = json.loads((local / ('final-task-' + str(self.binding['task_id']) + '.json')).read_text())
            self.assertEqual(stored['runner_native_recovery']['result'], 'FAIL')
            self.assertEqual(stored['runner_native_recovery']['original_error_class'], 'OriginalJobError')
            self.assertEqual(stored['execution']['status'], 'timed_out')
            self.assertEqual(stored['cleanup'], {'status': 'clean', 'residue': False})
            self.assertEqual(stored['policy_status'], 'deny')

    def test_recovery_error_without_original_exception_raises_after_evidence_is_saved(self):
        with tempfile.TemporaryDirectory(prefix='td04-recovery-no-original-') as directory:
            local = Path(directory)
            with self.assertRaisesRegex(demo.Refused, 'cleanup evidence retained'):
                self.failing_finally(local)
            stored = json.loads((local / ('final-task-' + str(self.binding['task_id']) + '.json')).read_text())
            self.assertEqual(stored['runner_native_recovery']['result'], 'FAIL')
            self.assertIsNone(stored['runner_native_recovery']['original_error_class'])
            self.assertEqual(stored['cleanup']['status'], 'clean')

    def test_success_race_during_ordinary_cancel_is_left_unchanged_and_never_forced(self):
        original = self.fixture.api.call
        def complete_success(method, path, value=None, **options):
            run = original(method, path, value, **options)
            if method == 'POST':
                self.native = run_value(self.binding, status='completed', conclusion='success')
            return run
        self.fixture.api.call = complete_success
        receipt = self.recover()
        self.assertEqual(receipt['result'], 'NOT_MODIFIED_COMPLETED')
        self.assertEqual(receipt['after']['conclusion'], 'success')
        self.assertFalse(any(path.endswith('/force-cancel') for path in self.writes()))


class PRPreparationTests(unittest.TestCase):
    def fixture(self, *, flush_failure=False, head_failure=False):
        self.events = []
        head, base_sha = '1' * 40, '2' * 40
        base = '/repos/reviewed/fixed'
        def call(method, path, value=None):
            self.events.append(('api', method, path))
            if path.endswith('/contents/pr-data.txt'):
                if head_failure:
                    raise demo.Refused('synthetic head commit failure')
                return {'commit': {'sha': head}}
            if path.endswith('/contents/' + demo.WORKFLOW):
                return {'commit': {'sha': base_sha}}
            if path == base + '/pulls':
                return {'number': 17}
            return {'commit': {'sha': '3' * 40}}
        def cli(argv):
            self.events.append(('cli', tuple(argv)))
            if flush_failure:
                raise demo.Refused('synthetic queue flush failure')
            return 'queues flushed'
        return types.SimpleNamespace(base=base, api=types.SimpleNamespace(call=call), cli=cli)

    def test_head_push_queue_flush_finishes_before_pr_creation_with_bound_receipt(self):
        fixture = self.fixture()
        candidate = suite.new_pr_candidate(fixture)
        head_at = self.events.index(('api', 'POST', fixture.base + '/contents/pr-data.txt'))
        flush_at = self.events.index(('cli', ('manager', 'flush-queues', '--timeout', '30s')))
        pull_at = self.events.index(('api', 'POST', fixture.base + '/pulls'))
        self.assertLess(head_at, flush_at)
        self.assertLess(flush_at, pull_at)
        self.assertEqual(candidate['preparation'], {
            'head_sha': candidate['head'], 'stage': 'head_push_queues_flushed_before_pr_creation',
            'timeout': '30s', 'blocking': True, 'result': 'COMPLETED'})
        self.assertEqual(candidate['pr_id'], 17)
        self.assertEqual(sum(event[0] == 'cli' for event in self.events), 1)

    def test_queue_flush_failure_refuses_before_pr_post(self):
        fixture = self.fixture(flush_failure=True)
        with self.assertRaisesRegex(demo.Refused, 'queue flush failure'):
            suite.new_pr_candidate(fixture)
        self.assertIn(('cli', ('manager', 'flush-queues', '--timeout', '30s')), self.events)
        self.assertNotIn(('api', 'POST', fixture.base + '/pulls'), self.events)

    def test_head_commit_failure_cannot_flush_or_create_pr(self):
        fixture = self.fixture(head_failure=True)
        with self.assertRaisesRegex(demo.Refused, 'head commit failure'):
            suite.new_pr_candidate(fixture)
        self.assertFalse(any(event[0] == 'cli' for event in self.events))
        self.assertNotIn(('api', 'POST', fixture.base + '/pulls'), self.events)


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
