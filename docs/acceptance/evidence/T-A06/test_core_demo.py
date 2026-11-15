"""Synthetic/offline tests of T-A06's fail-closed driver; no services started."""
from __future__ import annotations

import copy
from datetime import datetime, timezone
import importlib.util
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('a06_core_demo', Path(__file__).with_name('core_demo.py'))
demo = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(demo)
SOURCE = 'a' * 40


def fixture(suite):
    # Committed historical reports are input shapes, never current test evidence.
    names = {'b03': ('T-B03', 'collaboration.json'),
             'c02': ('T-C02', 'real-integration.json'),
             'd02': ('T-D02', 'real-permissions.json'),
             'c03': ('T-C03', 'real-integration.json')}
    task, name = names[suite]
    data = json.loads((demo.ROOT / 'docs/acceptance/evidence' / task / name).read_text())
    data['source_commit'] = SOURCE
    data['checked_at'] = datetime.now(timezone.utc).isoformat()
    if suite == 'c02':
        for phase in ('baseline', 'revoked'):
            data[phase]['source_commit'] = SOURCE
    return data


class ReportValidationTests(unittest.TestCase):
    def validate(self, suite, data=None):
        return demo.validate_report(suite, fixture(suite) if data is None else data,
                                    SOURCE, time.time() - 1)

    def test_current_structures_accepted_as_synthetic_input(self):
        for suite in demo.SUITES:
            with self.subTest(suite=suite):
                self.assertGreater(self.validate(suite)['pass_cases'], 0)

    def test_missing_core_operation_cannot_hide_behind_top_level_pass(self):
        data = fixture('b03')
        data['checks'] = [r for r in data['checks'] if r['id'] != 'ISS-01/02']
        with self.assertRaisesRegex(demo.Refused, 'REQUIRED_COVERAGE_MISSING'):
            self.validate('b03', data)

    def test_b03_deferred_gate_must_stay_not_run(self):
        data = fixture('b03')
        data['checks'][-1]['result'] = 'PASS'
        with self.assertRaisesRegex(demo.Refused, 'B03_DEFERRED_SCOPE_CHANGED'):
            self.validate('b03', data)

    def test_cleanup_fail_overrides_green_child_summary(self):
        for cleanup in ('FAIL', 'PASS_BUT_FAILED', {'result': 'NOT_RUN'}, None):
            data = fixture('d02')
            data['cleanup'] = cleanup
            with self.subTest(cleanup=cleanup), self.assertRaisesRegex(demo.Refused, 'CHILD_CLEANUP_NOT_PASS'):
                self.validate('d02', data)

    def test_source_mismatch_and_dirty_source_refused(self):
        data = fixture('d02')
        data['source_commit'] = 'b' * 40
        with self.assertRaisesRegex(demo.Refused, 'REPORT_SOURCE_MISMATCH'):
            self.validate('d02', data)
        data['source_commit'] = SOURCE
        data['source_dirty'] = True
        with self.assertRaisesRegex(demo.Refused, 'REPORT_SOURCE_DIRTY_OR_UNKNOWN'):
            self.validate('d02', data)

    def test_stale_and_naive_timestamp_refused(self):
        data = fixture('c03')
        for timestamp in ('2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00'):
            data['checked_at'] = timestamp
            with self.subTest(timestamp=timestamp), self.assertRaises(demo.Refused):
                self.validate('c03', data)

    def test_permission_matrix_cell_cannot_be_replaced_by_extra_pass(self):
        data = fixture('d02')
        row = next(c for c in data['checks'] if c['id'] == 'token-revoked-https')
        row['id'] = 'irrelevant-extra-pass'
        with self.assertRaisesRegex(demo.Refused, 'REQUIRED_COVERAGE_MISSING'):
            self.validate('d02', data)

    def test_duplicate_case_refused(self):
        data = fixture('c03')
        data['cases'].append(copy.deepcopy(data['cases'][0]))
        with self.assertRaisesRegex(demo.Refused, 'DUPLICATE_CASE'):
            self.validate('c03', data)

    def test_protocol_substitute_cannot_be_counted_as_real_acl(self):
        data = fixture('d02')
        data['checks'][0]['category'] = 'protocol_double'
        with self.assertRaisesRegex(demo.Refused, 'SUBSTITUTE_REPORT_REFUSED'):
            self.validate('d02', data)

    def test_c02_fault_proxy_kept_separate_and_required(self):
        result = self.validate('c02')
        self.assertEqual(result['controlled_fault_proxy_cases'], 6)
        self.assertIs(result['fault_proxy_is_platform_rate_limit_acceptance'], False)
        data = fixture('c02')
        data['faults']['cases'].pop()
        with self.assertRaisesRegex(demo.Refused, 'REQUIRED_COVERAGE_MISSING'):
            self.validate('c02', data)

    def test_c03_does_not_accept_changed_original_services(self):
        data = fixture('c03')
        data['original_containers_preserved'] = False
        with self.assertRaisesRegex(demo.Refused, 'ORIGINAL_CONTAINERS_CHANGED'):
            self.validate('c03', data)


class DriverSafetyTests(unittest.TestCase):
    def test_plan_never_invokes_a_service(self):
        with patch.object(demo.subprocess, 'run', side_effect=AssertionError('service invoked')):
            result = demo.plan(SOURCE, '/usr/bin/python3', demo.EVIDENCE / 'runs', demo.SUITES)
        self.assertEqual(result['result'], 'NOT_RUN')
        self.assertFalse(result['services_started'])
        self.assertEqual(len(result['suites']), 4)

    def test_write_ack_is_checked_before_dependency_or_docker_access(self):
        with patch.object(demo, 'source_snapshot', side_effect=AssertionError('preflight invoked')):
            with self.assertRaisesRegex(demo.Refused, 'EXPLICIT_DISPOSABLE_WRITE_REQUIRED'):
                demo.run_suites(SOURCE, demo.EVIDENCE / 'runs', '/usr/bin/python3', demo.SUITES, False)

    def test_existing_and_escaped_and_symlink_output_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            evidence = root / 'T-A06'
            evidence.mkdir()
            created = demo.safe_new_directory(evidence / 'runs', evidence)
            self.assertTrue(created.is_dir())
            for invalid in (evidence / 'runs', evidence / '..' / 'outside', evidence):
                with self.subTest(path=invalid), self.assertRaises(demo.Refused):
                    demo.safe_new_directory(invalid, evidence)
            (evidence / 'link').symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(demo.Refused, 'OUTPUT_SYMLINK_REFUSED'):
                demo.safe_new_directory(evidence / 'link' / 'escape', evidence)

    def test_unsafe_record_paths_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'valid.json').write_text('{}')
            (root / 'link.json').symlink_to(root / 'valid.json')
            self.assertEqual(demo.repo_path('valid.json', root), root / 'valid.json')
            for value in ('../outside', '/etc/passwd', 'x\\y', 'https://example.invalid', 'link.json'):
                with self.subTest(value=value), self.assertRaises(demo.Refused):
                    demo.repo_path(value, root)

    def test_cleanup_unknown_stops_later_probe_and_preserves_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output = root / 'runs'
            output.mkdir()
            calls = []
            bad = fixture('b03')
            bad['cleanup'] = 'FAIL'

            def child(command, env):
                calls.append(command)
                (output / 'b03.json').write_text(json.dumps(bad))
                return 0

            with patch.object(demo, 'source_snapshot', return_value={'source': 'hash'}), \
                    patch.object(demo, 'dependency_receipts', return_value=[]), \
                    patch.object(demo, 'local_engine'), \
                    patch.object(demo, 'safe_new_directory', return_value=output), \
                    patch.object(demo, 'ROOT', root):
                result = demo.run_suites(SOURCE, output, '/usr/bin/python3', ('b03', 'c02'), True, child)
            self.assertEqual(len(calls), 1)
            self.assertEqual(result['result'], 'FAIL')
            self.assertEqual(result['suites'][1]['result'], 'NOT_RUN')
            self.assertTrue((output / 'b03.json').is_file())
            self.assertEqual(json.loads((output / 'core-results.json').read_text())['result'], 'FAIL')

    def test_wrong_source_is_checked_before_creating_output(self):
        with patch.object(demo, 'git', return_value='b' * 40):
            with self.assertRaisesRegex(demo.Refused, 'SOURCE_COMMIT_MISMATCH'):
                demo.source_snapshot(SOURCE)

    def test_remote_docker_host_refused_before_docker_call(self):
        with patch.dict(demo.os.environ, {'DOCKER_HOST': 'tcp://other.example:2375'}), \
                patch.object(demo.subprocess, 'run', side_effect=AssertionError('docker invoked')):
            with self.assertRaisesRegex(demo.Refused, 'REMOTE_DOCKER_ENDPOINT_REFUSED'):
                demo.local_engine()


if __name__ == '__main__':
    unittest.main()
