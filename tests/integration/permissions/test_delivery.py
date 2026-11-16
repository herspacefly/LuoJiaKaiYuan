"""Adversarial evidence tests: passing summaries cannot hide missing real proof."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import check_delivery as delivery


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='luojia-d02-delivery-test-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source_name = 'probe.py'
        (self.root / self.source_name).write_text('print("trusted synthetic input")\n')
        self.git('init', '-q')
        self.git('add', self.source_name)
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                 'commit', '-qm', 'test source')
        self.source = self.git('rev-parse', 'HEAD').decode().strip()
        self.report = {
            'task_id': 'T-D02', 'kind': 'real_disposable_core_permissions',
            'result': 'PASS', 'cleanup': 'PASS', 'source_commit': self.source,
            'source_dirty': False,
            'input_sha256': {self.source_name: hashlib.sha256((self.root / self.source_name).read_bytes()).hexdigest()},
            'checks': [dict(id='case-' + str(i), category='real_integration', result='PASS',
                            role=role, transport=transport, visibility=visibility, operation=operation)
                       for i, (role, transport, visibility, operation) in enumerate(sorted(delivery.REQUIRED_CELLS))],
        }

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), *args], capture_output=True, check=True).stdout

    def validate(self, report=None):
        return delivery.validate_report(self.report if report is None else report,
                                        self.root, frozenset({self.source_name}))

    def test_complete_evidence_is_accepted(self):
        result = self.validate()
        self.assertEqual(result['core_cells'], 80)
        self.assertEqual(result['source_files'], 1)

    def test_deleted_case_cannot_be_hidden_by_green_summary(self):
        self.report['checks'].pop()
        self.report['coverage'] = {'expected': 80, 'actual': 80, 'result': 'PASS'}
        with self.assertRaisesRegex(delivery.DeliveryError, 'coverage missing'):
            self.validate()

    def test_core_success_cannot_hide_removed_security_families(self):
        for operation in ('settings', 'merge', 'identity', 'protect-force', 'revoke-read',
                          'revoke-token-api', 'unavailable', 'unassigned'):
            with self.subTest(operation=operation):
                report = copy.deepcopy(self.report)
                report['checks'] = [item for item in report['checks'] if item['operation'] != operation]
                with self.assertRaisesRegex(delivery.DeliveryError, 'coverage missing'):
                    self.validate(report)

    def test_failed_unrun_and_unknown_required_results_are_rejected(self):
        for status in ('FAIL', 'NOT_RUN', 'BLOCKED', 'UNKNOWN', None):
            with self.subTest(status=status):
                report = copy.deepcopy(self.report)
                report['checks'][0]['result'] = status
                with self.assertRaisesRegex(delivery.DeliveryError, 'failed or unrun'):
                    self.validate(report)

    def test_duplicate_cell_does_not_replace_missing_role(self):
        self.report['checks'][-1] = dict(self.report['checks'][0], id='new-id')
        with self.assertRaisesRegex(delivery.DeliveryError, 'duplicate core'):
            self.validate()

    def test_protocol_double_cannot_be_relabelled_as_passing_real_summary(self):
        for target in ('kind', 'category'):
            with self.subTest(target=target):
                report = copy.deepcopy(self.report)
                if target == 'kind':
                    report['kind'] = 'protocol_double'
                else:
                    report['checks'][0]['category'] = 'protocol_double'
                with self.assertRaises(delivery.DeliveryError):
                    self.validate(report)

    def test_cleanup_failure_or_unknown_blocks_evidence(self):
        for result in ('FAIL', 'NOT_RUN', None):
            with self.subTest(result=result):
                report = copy.deepcopy(self.report)
                report['cleanup'] = result
                with self.assertRaisesRegex(delivery.DeliveryError, 'cleanup'):
                    self.validate(report)

    def test_changed_current_file_invalidates_historical_pass(self):
        (self.root / self.source_name).write_text('print("changed")\n')
        with self.assertRaisesRegex(delivery.DeliveryError, 'current source hash mismatch'):
            self.validate()

    def test_rehashing_modified_file_cannot_rebind_old_commit(self):
        changed = b'print("changed, then report hash forged")\n'
        (self.root / self.source_name).write_bytes(changed)
        self.report['input_sha256'][self.source_name] = hashlib.sha256(changed).hexdigest()
        with self.assertRaisesRegex(delivery.DeliveryError, 'recorded source commit hash mismatch'):
            self.validate()

    def test_omitted_hash_cannot_silence_modified_code(self):
        self.report['input_sha256'] = {'unrelated.py': '0' * 64}
        with self.assertRaisesRegex(delivery.DeliveryError, 'required source file hash omitted'):
            self.validate()

    def test_nonexistent_source_commit_is_rejected(self):
        self.report['source_commit'] = 'f' * 40
        with self.assertRaisesRegex(delivery.DeliveryError, 'source Git object'):
            self.validate()

    def test_dirty_source_never_becomes_current_evidence(self):
        self.report['source_dirty'] = True
        with self.assertRaisesRegex(delivery.DeliveryError, 'dirty'):
            self.validate()

    def test_report_cannot_read_files_outside_repository(self):
        for name in ('../secret', '/etc/passwd', 'C:/secret', 'x\\y'):
            with self.subTest(path=name):
                report = copy.deepcopy(self.report)
                report['input_sha256'][name] = '0' * 64
                with self.assertRaisesRegex(delivery.DeliveryError, 'path'):
                    self.validate(report)

    def test_handoff_schema_rejects_missing_fields(self):
        schema_dir = self.root / 'docs/planning/ai-prompts'
        schema_dir.mkdir(parents=True)
        (schema_dir / 'handoff.schema.json').write_bytes(
            (delivery.ROOT / 'docs/planning/ai-prompts/handoff.schema.json').read_bytes())
        with self.assertRaisesRegex(delivery.DeliveryError, 'schema'):
            delivery.validate_handoff({'task_id': 'T-D02'}, self.root)

    def test_source_and_handoff_cannot_disagree(self):
        schema_dir = self.root / 'docs/planning/ai-prompts'
        schema_dir.mkdir(parents=True)
        (schema_dir / 'handoff.schema.json').write_bytes(
            (delivery.ROOT / 'docs/planning/ai-prompts/handoff.schema.json').read_bytes())
        handoff_dir = self.root / 'docs/planning/ai-handoffs/T-D02'
        handoff_dir.mkdir(parents=True)
        for name in ('PROGRESS.md', 'BLOCKED.md', 'handoff.json'):
            (handoff_dir / name).write_text('synthetic\n')
        handoff = {
            'task_id': 'T-D02', 'stage': 'W2', 'branch': 'test', 'base_commit': self.source,
            'source_commit': 'a' * 40, 'pr_url': None, 'pr_mode': 'none', 'status': 'draft',
            'artifacts': [{'path': self.source_name, 'purpose': 'synthetic fixture', 'version': 'test'}],
            'dependencies': [], 'readiness': {'implementation_ready': True, 'integration_ready': False,
                                            'acceptance_ready': False},
            'checks': [], 'reviews': [], 'blockers': [], 'collaboration': [], 'next': [],
        }
        for task in ('T-A05', 'T-C01', 'T-B03', 'T-C02'):
            record_path = 'docs/planning/ai-handoffs/' + task + '/handoff.json'
            record = self.root / record_path
            record.parent.mkdir(parents=True)
            record.write_text(json.dumps({'task_id': task, 'status': 'done', 'source_commit': self.source}))
            handoff['dependencies'].append({'task_id': task, 'source_commit': self.source,
                'record_path': record_path, 'satisfied': True,
                'used_for': ['develop'] if task in ('T-A05', 'T-C01') else ['integrate', 'accept']})
        with self.assertRaisesRegex(delivery.DeliveryError, 'source differs'):
            delivery.validate_handoff(handoff, self.root, self.report)


class RuntimeDependencyTests(unittest.TestCase):
    def isolated(self, body):
        # -I -S removes user/site packages, including jsonschema. The ACL runtime
        # must retain every coverage assertion with only the standard library.
        script = ('import sys; sys.path.insert(0, ' + repr(str(Path(delivery.__file__).parent)) + ')\n'
                  'import check_delivery as delivery\n' + body)
        result = subprocess.run([sys.executable, '-I', '-S', '-c', script], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def test_runtime_import_and_complete_coverage_need_only_standard_library(self):
        self.assertEqual(self.isolated('''
assert 'jsonschema' not in sys.modules
checks = [dict(id='cell-'+str(i), category='real_integration', result='PASS',
               role=r, transport=t, visibility=v, operation=o)
          for i, (r,t,v,o) in enumerate(sorted(delivery.REQUIRED_CELLS))]
result = delivery.validate_coverage(checks)
assert result['required_cells'] == 174 and result['core_cells'] == 80
try:
    delivery.validate_coverage(checks[:-1])
except delivery.DeliveryError:
    print('COMPLETE_PASS_MISSING_REFUSED')
else:
    raise AssertionError('missing coverage accepted')
'''), 'COMPLETE_PASS_MISSING_REFUSED')

    def test_actual_schema_check_still_requires_jsonschema(self):
        self.assertEqual(self.isolated('''
try:
    delivery.validate_handoff({})
except ModuleNotFoundError as error:
    assert error.name == 'jsonschema'
    print('JSONSCHEMA_REQUIRED')
else:
    raise AssertionError('schema validation silently skipped')
'''), 'JSONSCHEMA_REQUIRED')


if __name__ == '__main__':
    unittest.main()
