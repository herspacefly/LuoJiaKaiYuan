"""D09 pre-write unknown semantics with synthetic identities and real local Git."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import test_chain as chain
from git_fixture import GitFixture
from prewrite_unknown import verify_prewrite_unknown
from staging_control import StagingSuite


class UnknownRefusalTests(chain.NativeFixture):
    def setUp(self):
        super().setUp()
        self.git = GitFixture(); self.addCleanup(self.git.close)
        self.binding.update(self.git.binding())
        self.row = self.svc.register(self.binding)
        self.complete()
        self.app.config['C08_ATOMIC_ADAPTER'] = self.git.adapter
        parent = self
        class Suite:
            denied_permit = StagingSuite.denied_permit
            def refs(self):
                return {ref: parent.git.git('rev-parse', ref) for ref in ('refs/heads/main', 'refs/heads/feature')}
            def pull(self):
                return {'state': 'open', 'merged': False, 'head_sha': parent.git.head}
            def record(self, family, operation, **observed):
                self.fixture.staging_records.append({'family': family, 'operation': operation, **observed})
        self.suite = Suite()
        self.suite.fixture = SimpleNamespace(staging_records=[])
        self.suite.ledger = SimpleNamespace(app=self.app, service=self.svc, candidate_id=self.row.id,
                                          setup={'author': 2})
        self.suite.candidate = self.binding

    def test_unknown_and_missing_checks_burn_nonces_without_ref_update(self):
        before = self.suite.refs()
        result = verify_prewrite_unknown(self.suite)
        self.assertEqual(result['request_state'], 'rejected')
        self.assertTrue(result['target_unchanged'])
        self.assertEqual(result['refs_before'], result['refs_after'])
        self.assertEqual(self.suite.refs(), before)
        self.assertEqual([r['operation'] for r in result['negative_checks']],
                         ['d09-unknown-before-write', 'd09-incomplete-before-write'])
        self.assertTrue(all(r['permit_state'] == 'burned' and r['replay_refused'] for r in result['negative_checks']))
        self.assertTrue(self.svc.evaluate(self.row.id)['merge_ready'])
        self.rejected('PERMIT_REPLAY', self.svc.execute, self.suite.burned_nonce)
        self.assertEqual(list(self.git.repo.rglob('*.lock')), [])

    def test_missing_refusal_records_cannot_be_summarized_as_pass(self):
        with patch.object(self.suite, 'denied_permit'):
            with self.assertRaisesRegex(ValueError, 'unverified'):
                verify_prewrite_unknown(self.suite)
        self.assertEqual(self.git.git('rev-parse', 'refs/heads/main'), self.git.base)


if __name__ == '__main__':
    unittest.main()
