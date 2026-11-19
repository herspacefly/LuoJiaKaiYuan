"""C03/C04/C09 composition over synthetic identity and native ACL adapters."""
import unittest
from unittest.mock import patch

import bootstrap
import test_service as moderation
from observations import ObservedChecks
from c03.app import db
from c04.ledger import Ledger, Task
from c09.service import Case


class AbuseChainTests(ObservedChecks, moderation.Fixture):
    def test_D09_17_cross_report_and_case_hidden_after_acl_revocation(self):
        row = self.submit()
        self.login(1)
        for path in ('/abuse/reports/' + row.id, '/moderation/cases/' + row.case_id):
            self.assertEqual(self.http(path).status_code, 404)
        self.login(2)
        self.allow = False
        self.assertEqual(set(self.http('/abuse/reports/' + row.id).json), {'id', 'status', 'created_at'})
        self.assertEqual(self.http('/abuse/reports', 'POST', self.payload(),
                                   {'Idempotency-Key': 'd09-revoked-key-123456'}).status_code, 404)

    def test_D09_18_restriction_blocks_browser_work_even_with_stale_allowing_acl(self):
        case = self.authorized()
        self.svc.execute(case.id, self.adapter)
        self.assertEqual(case.state, 'restricted')
        with patch.object(Ledger, 'resolve', return_value={'unreachable': True}) as base:
            response = self.http('/scan/tasks', 'POST', {'repository_id': 11, 'commit_sha': 'a' * 40,
                'kind': 'secret', 'tool_profile': 'synthetic'}, {'Idempotency-Key': 'd09-work-key-123456'})
            self.assertEqual(response.status_code, 404)
            base.assert_not_called()
        self.assertEqual(db.session.query(Task).count(), 0)

    def test_D09_19_new_evidence_invalidates_decision_before_execution(self):
        case = self.authorized()
        self.submit('d09-new-evidence-123456', self.payload() | {'description': 'Additional harmless evidence'})
        self.rejected('DECISION_EXPIRED', self.svc.execute, case.id, self.adapter)
        self.assertEqual(self.adapter.mode, 'normal')
        self.assertNotEqual(case.state, 'restricted')

    def test_D09_20_failed_restore_cannot_report_restored_or_expand_acl(self):
        case = self.authorized()
        self.svc.execute(case.id, self.adapter)
        self.svc.appeal(1, case.id, case.version, 'Harmless synthetic appeal')
        self.vote(case, 3, 'propose', 'restore')
        self.vote(case, 5, 'approve', 'restore')
        self.adapter.fail = True
        self.rejected('EXECUTION_INCOMPLETE', self.svc.execute, case.id, self.adapter)
        self.assertNotEqual(case.state, 'restored')
        self.assertTrue(self.adapter.compensated)
        self.assertEqual(self.adapter.mode, 'restricted')

    def test_D09_21_controller_lock_blocks_concurrent_evidence_and_approval(self):
        case = self.authorized()
        with self.svc.execution_lock():
            self.rejected('CONTROLLER_BUSY', self.submit, 'd09-concurrent-key-123456')
            self.rejected('CONTROLLER_BUSY', self.vote, case, 3, 'propose')
        self.assertEqual(case.state, 'restriction_authorized')

    def test_D09_22_restriction_reviewer_cannot_approve_own_restore(self):
        case = self.authorized()
        self.svc.execute(case.id, self.adapter)
        self.svc.appeal(1, case.id, case.version, 'Synthetic appeal')
        self.vote(case, 3, 'propose', 'restore')
        self.rejected('CONFLICT_OF_INTEREST', self.vote, case, 4, 'approve', 'restore')
        self.assertNotEqual(case.state, 'restored')
