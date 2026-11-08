"""Validate task-scoped owner closure without inventing integration or human review."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check


class HandoffStateTests(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory(prefix='luojia-d03-handoff-tests-')
        self.root = Path(self.workspace.name)
        self.root_patch = patch.object(check, 'ROOT', self.root)
        self.root_patch.start()
        self.addCleanup(self.workspace.cleanup)
        self.addCleanup(self.root_patch.stop)
        self.source = 'a' * 40
        self.record = 'docs/acceptance/evidence/T-D03/user-confirmation.md'
        self.pending = {
            'task_id': 'T-D03', 'stage': 'W2', 'status': 'draft',
            'source_commit': self.source,
            'readiness': {'implementation_ready': True, 'integration_ready': False,
                          'acceptance_ready': False},
            'reviews': [{'reviewer': '待A协调的非作者评审者',
                         'role': 'C审契约与样例，B审执行边界',
                         'source_commit': self.source, 'record': None, 'decision': 'pending'}],
            'checks': [
                {'kind': 'unit', 'result': 'PASS', 'exit_code': 0},
                {'kind': 'document', 'result': 'PASS', 'exit_code': 0},
                {'kind': 'real_integration', 'result': 'NOT_RUN', 'exit_code': None}],
            'blockers': [{'scope': 'accept'}],
        }
        self.done = copy.deepcopy(self.pending)
        self.done.update(status='done', blockers=[])
        self.done['readiness']['acceptance_ready'] = True
        self.done['reviews'].append({
            'reviewer': '用户/项目负责人', 'role': 'owner_scope_confirmation',
            'source_commit': self.source, 'record': self.record, 'decision': 'approved'})
        record = self.root / self.record
        record.parent.mkdir(parents=True)
        record.write_text('T-D03\n我授权你可以自行merge这些PR\n仅输入准备与本地验证\n'
                          + self.source + '\n真实执行和领域人工评审 NOT_RUN\n')

    def test_pending_and_owner_scoped_done_are_valid(self):
        check.validate_handoff_state(self.pending)
        check.validate_handoff_state(self.done)

    def test_missing_owner_cannot_close_task(self):
        self.done['reviews'].pop()
        with self.assertRaises(ValueError):
            check.validate_handoff_state(self.done)

    def test_owner_source_must_match_accepted_source(self):
        self.done['reviews'][-1]['source_commit'] = 'b' * 40
        with self.assertRaises(ValueError):
            check.validate_handoff_state(self.done)

    def test_confirmation_record_is_required(self):
        (self.root / self.record).unlink()
        with self.assertRaises(ValueError):
            check.validate_handoff_state(self.done)

    def test_confirmation_must_contain_authorization_source_and_scope(self):
        path = self.root / self.record
        original = path.read_text()
        for required in ('T-D03', self.source, '我授权你可以自行merge这些PR',
                         '仅输入准备与本地验证', 'NOT_RUN'):
            with self.subTest(missing=required):
                path.write_text(original.replace(required, ''))
                with self.assertRaises(ValueError):
                    check.validate_handoff_state(self.done)

    def test_owner_confirmation_cannot_claim_real_integration(self):
        self.done['readiness']['integration_ready'] = True
        with self.assertRaises(ValueError):
            check.validate_handoff_state(self.done)

    def test_real_execution_must_remain_not_run(self):
        self.done['checks'][-1].update(result='PASS', exit_code=0)
        with self.assertRaises(ValueError):
            check.validate_handoff_state(self.done)

    def test_owner_confirmation_cannot_impersonate_domain_approval(self):
        self.done['reviews'][0].update(decision='approved', record=self.record)
        with self.assertRaises(ValueError):
            check.validate_handoff_state(self.done)

    def test_failed_local_check_prevents_closure(self):
        self.done['checks'][0].update(result='FAIL', exit_code=1)
        with self.assertRaises(ValueError):
            check.validate_handoff_state(self.done)

    def test_pending_state_cannot_claim_acceptance_or_owner_approval(self):
        self.pending['readiness']['acceptance_ready'] = True
        with self.assertRaises(ValueError):
            check.validate_handoff_state(self.pending)
        self.pending['readiness']['acceptance_ready'] = False
        self.pending['reviews'].append(self.done['reviews'][-1])
        with self.assertRaises(ValueError):
            check.validate_handoff_state(self.pending)


if __name__ == '__main__':
    unittest.main(verbosity=2)
