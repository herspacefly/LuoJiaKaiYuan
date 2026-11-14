"""Worker protocol tests using fixed D03 data and explicit tool substitutes.

No Docker, Gitleaks process, repository checkout or uploaded code is executed.
"""
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'services/scanner')]
import prepare
from context_double import prepare_context
import worker
from luojia_scanner.objects import Rejected


class RecordingToolDouble:
    instances = []

    def __init__(self, binary, binary_sha256):
        self.binary = binary
        self.binary_sha256 = binary_sha256
        self.calls = []
        self.batch_calls = []
        type(self).instances.append(self)

    def verify(self):
        if self.binary == Path('/missing/gitleaks'):
            raise Rejected('TOOL_UNAVAILABLE')

    def scan(self, content, approved, seconds, max_findings):
        self.calls.append((content, approved, seconds, max_findings))
        if 'LJ-SECRET-MARKER' in approved.rules and b'LJ_TEST_ONLY_DO_NOT_AUTHENTICATE_' in content:
            return [{'rule_id': 'LJ-SECRET-MARKER', 'start_line': 1, 'end_line': 1}]
        return []

    def scan_many(self, items, approved, seconds, max_findings):
        # Transport-only batch double; preserve separate object boundaries and
        # existing per-object observations without launching a native tool.
        self.batch_calls.append((tuple(item.oid for item in items), approved, seconds, max_findings))
        return {item.oid: self.scan(item.body, approved, seconds, max_findings) for item in items}


class WorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory(prefix='d08-worker-tests-')
        cls.addClassCleanup(cls.fixture.cleanup)
        cls.context = Path(cls.fixture.name) / 'context'
        cls.manifest = prepare_context(cls.context, '1' * 40)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='d08-worker-case-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'root'
        self.root.mkdir()
        self.inputs = Path(self.temp.name) / 'inputs'
        self.inputs.mkdir()
        for name in ('manifest.json', 'demo-rule-update.toml'):
            shutil.copyfile(self.context / name, self.root / name)
        lock = self.root / 'luojia_scanner/profiles/profile.lock.json'
        lock.parent.mkdir(parents=True)
        shutil.copyfile(self.context / 'luojia_scanner/profiles/profile.lock.json', lock)
        RecordingToolDouble.instances = []

    def packet(self, case):
        shutil.copyfile(self.context / 'packets' / (case + '.json'), self.inputs / (case + '.json'))

    def execute(self, case):
        self.packet(case)
        with patch.object(worker.tool, 'Gitleaks', RecordingToolDouble):
            return worker.execute(case, self.root, self.inputs, Path('/test-only/tool-double'), observe=False)

    def test_clean_packet_is_bound_and_marked_as_a_test_observation(self):
        case = 'clean-first-scan'
        result = self.execute(case)
        self.assertEqual(result['case_id'], case)
        self.assertEqual(result['packet_sha256'], self.manifest['files']['packets/' + case + '.json'])
        self.assertEqual(result['isolation'], {'test_double': True})
        self.assertEqual(result['report']['verdict'], 'pass')
        self.assertEqual(result['report']['authorization'], 'NOT_A_PERMIT')
        self.assertTrue(RecordingToolDouble.instances[0].calls)
        self.assertEqual(len(RecordingToolDouble.instances[0].batch_calls), 1)

    def test_unknown_and_path_cases_never_construct_a_tool(self):
        with patch.object(worker.tool, 'Gitleaks') as tool:
            for case in ('../outside', '/absolute', '-option', 'unknown-fixed-case'):
                with self.subTest(case=case), self.assertRaises(ValueError):
                    worker.execute(case, self.root, self.inputs, observe=False)
            tool.assert_not_called()

    def test_changed_packet_fails_before_tool_and_isolation(self):
        case = 'clean-first-scan'
        self.packet(case)
        (self.inputs / (case + '.json')).write_bytes(b'{"changed":true}')
        with patch.object(worker.tool, 'Gitleaks') as tool, patch.object(worker, 'isolation') as observe:
            with self.assertRaisesRegex(ValueError, 'INPUT_HASH'):
                worker.execute(case, self.root, self.inputs)
            tool.assert_not_called()
            observe.assert_not_called()

    def test_missing_rule_and_tool_fault_report_unknown_and_restore_profile(self):
        original_profile = worker.service.profile
        for case, code in [('fault-missing-rules', 'RULE_INTEGRITY'), ('fault-tool', 'TOOL_UNAVAILABLE')]:
            with self.subTest(case=case):
                result = self.execute(case)
                self.assertEqual(result['report']['status'], 'failed')
                self.assertEqual(result['report']['coverage'], 'partial')
                self.assertEqual(result['report']['verdict'], 'unknown')
                self.assertEqual(result['report']['error_code'], code)
                self.assertIs(worker.service.profile, original_profile)

    def test_incomplete_object_and_size_budget_fail_without_scanning(self):
        for case, code in [('fault-incomplete-objects', 'MISSING_OBJECT'), ('fault-object-limit', 'OBJECT_LIMIT')]:
            with self.subTest(case=case):
                result = self.execute(case)
                self.assertEqual(result['report']['error_code'], code)
                self.assertEqual(result['report']['verdict'], 'unknown')
                self.assertFalse(RecordingToolDouble.instances[-1].calls)

    def test_rule_update_is_separate_and_does_not_modify_native_profile(self):
        before = self.execute('marker-before-rule-update')['report']
        after = self.execute('marker-after-rule-update')['report']
        self.assertEqual(before['verdict'], 'pass')
        self.assertEqual(after['verdict'], 'block')
        self.assertNotEqual(before['profile_digest'], after['profile_digest'])
        self.assertEqual(after['profile_digest'], self.manifest['files']['demo-rule-update.toml'])
        self.assertNotIn('LJ-SECRET-MARKER', worker.tool.profile().rules)
        self.assertTrue(all(f['rule_id'] == 'LJ-SECRET-MARKER' for f in after['findings']))

    def test_tampered_rule_update_fails_before_tool(self):
        self.packet('marker-after-rule-update')
        (self.root / 'demo-rule-update.toml').write_bytes(b'changed')
        with patch.object(worker.tool, 'Gitleaks') as tool:
            with self.assertRaisesRegex(ValueError, 'RULE_HASH'):
                worker.execute('marker-after-rule-update', self.root, self.inputs, observe=False)
            tool.assert_not_called()

    def test_scan_budget_timeout_never_becomes_a_clean_report(self):
        result = self.execute('fault-scan-timeout')['report']
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['verdict'], 'unknown')
        self.assertEqual(result['error_code'], 'TIMEOUT')

    def test_isolation_counts_permission_denial_as_inaccessibility(self):
        targets = [{'name': name, 'host': '192.0.2.1', 'port': 80} for name in
                   ('platform_database', 'platform_admin', 'instance_metadata', 'non_allowlisted_network')]
        writes = []
        class InertPathDouble:
            def __init__(self, name):
                self.name = str(name)
            def open(self, *args, **kwargs):
                raise PermissionError('explicit filesystem-denial double')
            def exists(self):
                if self.name == '/root/.ssh':
                    raise PermissionError('explicit inaccessible ancestor double')
                return False
            def write_text(self, value):
                writes.append((self.name, value))
        with patch.object(worker, 'Path', InertPathDouble), \
             patch.object(worker.os, 'getuid', return_value=65532), \
             patch.object(worker.os, 'getgid', return_value=65532), \
             patch.dict(worker.os.environ, {'D08_TARGETS_JSON': json.dumps(targets)}, clear=True), \
             patch.object(worker.socket, 'create_connection', side_effect=OSError('explicit network-denial double')) as network:
            report = worker.isolation(InertPathDouble('/input/fixed.json'))
        self.assertTrue(report['forbidden_paths_inaccessible'])
        self.assertNotIn('forbidden_paths_absent', report)
        self.assertTrue(report['input_readonly'])
        self.assertTrue(report['root_readonly'])
        self.assertEqual(set(report['network_denied']), {target['name'] for target in targets})
        self.assertEqual(network.call_count, 4)
        self.assertEqual([path for path, _ in writes], ['/job/d08-workspace-marker'])

    def test_isolation_wrong_uid_stops_before_any_filesystem_or_network_access(self):
        with patch.object(worker.os, 'getuid', return_value=0), \
             patch.object(worker, 'Path') as path, \
             patch.object(worker.socket, 'create_connection') as network:
            with self.assertRaisesRegex(ValueError, 'IDENTITY'):
                worker.isolation(Path('/never-accessed'))
            path.assert_not_called()
            network.assert_not_called()

    def invoke_main(self, execute=None, argv=None):
        buffer = io.BytesIO()
        output = io.TextIOWrapper(buffer, encoding='utf-8')
        with patch.object(worker.sys, 'argv', argv or ['worker.py', 'clean-first-scan']), \
             patch.object(worker.sys, 'stdout', output):
            if isinstance(execute, BaseException):
                with patch.object(worker, 'execute', side_effect=execute):
                    code = worker.main()
            else:
                with patch.object(worker, 'execute', return_value=execute):
                    code = worker.main()
            output.flush()
            result = buffer.getvalue().decode()
        output.detach()
        return code, result

    def test_output_cap_refuses_instead_of_truncating_to_success(self):
        code, output = self.invoke_main({'report': 'x' * (worker.MAX_OUTPUT + 1)})
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output)['error'], 'WORKER_REFUSED')
        self.assertLess(len(output), 1024)

    def test_exception_text_and_invalid_argument_are_not_reported(self):
        code, output = self.invoke_main(ValueError('DO_NOT_COPY_PRIVATE_EXCEPTION_TEXT'))
        self.assertEqual(code, 2)
        self.assertNotIn('DO_NOT_COPY_PRIVATE_EXCEPTION_TEXT', output)
        self.assertEqual(json.loads(output)['error'], 'WORKER_REFUSED')
        code, output = self.invoke_main(argv=['worker.py'])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output)['error'], 'WORKER_REFUSED')


if __name__ == '__main__':
    unittest.main()
