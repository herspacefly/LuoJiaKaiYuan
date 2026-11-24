"""Explicit local unknown-check suite: synthetic control plane, real temporary Git."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import bootstrap
from c03.app import db
from c08.models import Candidate
from git_fixture import GitFixture
from prewrite_unknown import verify_prewrite_unknown
from staging_control import StagingSuite
from test_chain import NativeFixture
import run_real


class UnknownBeforeWriteTests(NativeFixture):
    def setUp(self):
        super().setUp()
        self.git = GitFixture()
        self.addCleanup(self.git.close)
        self.binding.update(self.git.binding())
        self.row = self.svc.register(self.binding)
        self.complete()
        self.app.config['C08_ATOMIC_ADAPTER'] = self.git.adapter
        owner = self

        class Suite:
            denied_permit = StagingSuite.denied_permit
            def refs(self):
                return {ref: owner.git.git('rev-parse', ref) for ref in ('refs/heads/main', 'refs/heads/feature')}
            def pull(self):
                return {'state': 'open', 'merged': False, 'head_sha': owner.binding['head_sha']}
            def record(self, family, label, **fields):
                self.fixture.staging_records.append({'family': family, 'operation': label, **fields})

        self.suite = Suite()
        self.suite.fixture = SimpleNamespace(staging_records=[])
        self.suite.ledger = SimpleNamespace(app=self.app, service=self.svc,
            candidate_id=self.row.id, setup={'author': 2})
        self.suite.candidate = self.binding

    def test_unknown_and_missing_checks_burn_nonce_without_changing_git(self):
        before = self.suite.refs()
        result = verify_prewrite_unknown(self.suite)
        self.assertEqual(result['request_state'], 'rejected')
        self.assertEqual(result['permit_state'], 'burned')
        self.assertTrue(result['permit_replay_refused'])
        self.assertTrue(result['target_unchanged'])
        self.assertEqual(result['refs_before'], result['refs_after'])
        self.assertEqual(self.suite.refs(), before)
        self.assertEqual(self.git.git('rev-parse', 'refs/heads/main'), self.git.base)
        self.assertTrue(self.svc.evaluate(self.row.id)['merge_ready'])
        self.rejected('PERMIT_REPLAY', self.svc.execute, self.suite.burned_nonce)
        self.assertEqual(list(self.git.repo.rglob('*.lock')), [])

    def test_missing_rejection_records_cannot_be_reported_as_pass(self):
        with patch.object(self.suite, 'denied_permit'):
            with self.assertRaises(ValueError): verify_prewrite_unknown(self.suite)
        self.assertEqual(self.git.git('rev-parse', 'refs/heads/main'), self.git.base)

    def test_unknown_mode_does_not_invoke_the_historical_postwrite_fault(self):
        _, suite_type = run_real.gate_suite(refuse_unknown=True)
        suite = object.__new__(suite_type)
        suite.ledger = SimpleNamespace()
        adapter = object()
        with patch.object(StagingSuite, 'prepare', return_value=adapter) as prepare:
            self.assertIs(suite.prepare(expect_unknown=True), adapter)
            prepare.assert_called_once_with(expect_unknown=False)
        self.assertEqual(suite.ledger.finalize, suite.finalize_refusal)


if __name__ == '__main__':
    unittest.main()
