"""Meaningful refusal cases for A07's review aid, with synthetic files only."""
import copy
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import tempfile
import unittest

from check_audit import AuditError, REQUIRED, SCOPE, inspect, sha


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.now = datetime(2026, 11, 19, tzinfo=timezone.utc)
        (self.root / 'source.py').write_text('trusted fixed source\n')
        (self.root / 'real.json').write_text('{"result":"PASS"}\n')
        deps = []
        for task in ('T-B05', 'T-D04', 'T-B08', 'T-C08'):
            path = self.root / (task + '.json')
            path.write_text(json.dumps({'task_id': task, 'status': 'done', 'readiness': {'acceptance_ready': True}}))
            deps.append({'task_id': task, 'path': path.name, 'sha256': sha(path)})
        record = {'path': 'real.json', 'sha256': sha(self.root / 'real.json'), 'kind': 'real_integration',
                  'source_commit': 'a' * 40, 'finished_at': self.now.isoformat(), 'exit_code': 0, 'result': 'PASS'}
        self.audit = {'source_commit': 'a' * 40, 'scope': SCOPE, 'production_accepted': False, 'author': 'author',
                      'source_sha256': {'source.py': sha(self.root / 'source.py')}, 'dependencies': deps,
                      'checks': [{'id': item, 'required': True, 'result': 'PASS', 'reason': 'synthetic test only',
                                  'records': [copy.deepcopy(record)]} for item in sorted(REQUIRED)],
                      'independent_review': {'decision': 'pending'}}

    def inspect(self):
        return inspect(self.audit, self.root, self.now)

    def row(self):
        return self.audit['checks'][0]

    def test_pending_review_blocks_otherwise_complete_matrix(self):
        result = self.inspect()
        self.assertEqual(result['review_inputs'], 'BLOCKED')
        self.assertEqual(result['blockers'], ['independent_review:pending'])

    def test_complete_inputs_never_produce_automatic_acceptance(self):
        path = self.root / 'review.txt'
        path.write_text('synthetic reviewer fixture; no actual acceptance\n')
        self.audit['independent_review'] = {'decision': 'approved', 'reviewer': 'independent',
            'source_commit': 'a' * 40, 'path': path.name, 'sha256': sha(path)}
        result = self.inspect()
        self.assertEqual(result['review_inputs'], 'COMPLETE')
        self.assertEqual(result['stage_decision'], 'NOT_EVALUATED')
        # Even a referenced FAIL body cannot be turned into stage PASS by metadata.
        (self.root / 'real.json').write_text('{"result":"FAIL","cleanup":"failed"}\n')
        for check in self.audit['checks']:
            check['records'][0]['sha256'] = sha(self.root / 'real.json')
        self.assertEqual(self.inspect()['stage_decision'], 'NOT_EVALUATED')
        self.assertEqual(result['platform_permit'], 'NOT_ISSUED')

    def test_missing_duplicate_or_demoted_p0_refused(self):
        original = copy.deepcopy(self.audit['checks'])
        for checks in (original[:-1], original + original[:1], [{**original[0], 'required': False}] + original[1:]):
            self.audit['checks'] = checks
            with self.assertRaises(AuditError): self.inspect()

    def test_tampered_source_or_raw_evidence_refused(self):
        for name in ('source.py', 'real.json'):
            path = self.root / name
            old = path.read_bytes()
            path.write_bytes(old + b'changed')
            with self.assertRaises(AuditError): self.inspect()
            path.write_bytes(old)

    def test_old_sha_future_and_expired_real_results_refused(self):
        record = self.row()['records'][0]
        record['source_commit'] = 'b' * 40
        with self.assertRaises(AuditError): self.inspect()
        record['source_commit'] = 'a' * 40
        for stamp in (self.now + timedelta(seconds=1), self.now - timedelta(hours=24)):
            record['finished_at'] = stamp.isoformat()
            with self.assertRaises(AuditError): self.inspect()

    def test_multiple_actual_source_versions_require_explicit_pins(self):
        record = copy.deepcopy(self.row()['records'][0]); record['source_commit'] = 'b' * 40
        self.row()['records'].append(record)
        with self.assertRaises(AuditError): self.inspect()
        self.row()['source_commits'] = ['a' * 40, 'b' * 40]
        self.assertEqual(self.inspect()['stage_decision'], 'NOT_EVALUATED')

    def test_historical_or_unit_success_cannot_fill_real_check(self):
        for kind in ('historical', 'unit_protocol_double', 'document'):
            self.row()['records'][0]['kind'] = kind
            with self.assertRaises(AuditError): self.inspect()

    def test_failed_exit_and_unresolved_failure_cannot_be_green(self):
        self.row()['records'][0]['exit_code'] = 1
        with self.assertRaises(AuditError): self.inspect()
        self.row()['records'][0]['exit_code'] = 0
        self.row()['records'].append({**self.row()['records'][0], 'result': 'FAIL', 'exit_code': 1})
        with self.assertRaises(AuditError): self.inspect()

    def test_missing_real_check_is_an_explicit_blocker(self):
        self.row().update(result='NOT_RUN', records=[])
        self.assertIn(self.row()['id'] + ':NOT_RUN', self.inspect()['blockers'])

    def test_handoff_drift_and_omitted_prerequisite_refused(self):
        old = self.audit['dependencies'].pop()
        with self.assertRaises(AuditError): self.inspect()
        self.audit['dependencies'].append(old)
        (self.root / old['path']).write_text('{}')
        with self.assertRaises(AuditError): self.inspect()

    def test_self_approval_and_scope_expansion_refused(self):
        self.audit['independent_review'] = {'decision': 'approved', 'reviewer': 'author'}
        with self.assertRaises(AuditError): self.inspect()
        self.audit['independent_review'] = {'decision': 'pending'}
        self.audit['production_accepted'] = True
        with self.assertRaises(AuditError): self.inspect()

    def test_external_paths_and_symlinks_refused(self):
        record = self.row()['records'][0]
        for name in ('../real.json', '/etc/passwd'):
            record['path'] = name
            with self.assertRaises(AuditError): self.inspect()
        (self.root / 'link.json').symlink_to(self.root / 'real.json')
        record['path'] = 'link.json'
        with self.assertRaises(AuditError): self.inspect()


if __name__ == '__main__':
    unittest.main()
