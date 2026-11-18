"""Real local Git transactions/signatures, not Gitea/CI/scanner integration."""
from concurrent.futures import ThreadPoolExecutor
import unittest
from c03.app import BoundaryError
from git_fixture import GitFixture
from test_gate import Fixture

class NativeGitTests(unittest.TestCase):
    def setUp(self):self.git=GitFixture()
    def tearDown(self):self.git.close()
    def test_signed_squash_and_head_verify_in_one_transaction(self):
        proof=self.git.adapter.commit(self.git.binding(),lambda:None)
        self.assertEqual(proof['scope'],'local-Git-component-only');self.assertTrue(proof['signature_verified']);self.assertEqual(self.git.git('rev-parse','refs/heads/main'),self.git.candidate);self.assertEqual(self.git.git('rev-parse','refs/heads/feature'),self.git.head)
    def test_changed_head_ref_rejects_without_target_change(self):
        self.git.git('update-ref','refs/heads/feature',self.git.base)
        with self.assertRaises(BoundaryError):self.git.adapter.commit(self.git.binding(),lambda:None)
        self.assertEqual(self.git.git('rev-parse','refs/heads/main'),self.git.base)
    def test_changed_base_ref_rejects_without_candidate_write(self):
        self.git.git('update-ref','refs/heads/main',self.git.head)
        with self.assertRaises(BoundaryError):self.git.adapter.commit(self.git.binding(),lambda:None)
        self.assertEqual(self.git.git('rev-parse','refs/heads/main'),self.git.head)
    def test_head_and_base_locked_during_final_authorization(self):
        def attempt():
            head=self.git.git('update-ref','refs/heads/feature',self.git.base,self.git.head,check=False)
            base=self.git.git('update-ref','refs/heads/main',self.git.head,self.git.base,check=False)
            self.assertNotEqual(head.returncode,0);self.assertNotEqual(base.returncode,0)
        self.git.adapter.commit(self.git.binding(),attempt)
        self.assertEqual(self.git.git('rev-parse','refs/heads/feature'),self.git.head)
    def test_rejected_final_check_aborts_without_ref_or_lock_residue(self):
        def reject():raise BoundaryError('AUTHORIZATION_EXPIRED',409)
        with self.assertRaises(BoundaryError):self.git.adapter.commit(self.git.binding(),reject)
        self.assertEqual(self.git.git('rev-parse','refs/heads/main'),self.git.base)
        self.assertEqual(list(self.git.repo.rglob('*.lock')),[])
    def test_unsigned_wrong_tree_and_wrong_parent_denied(self):
        for oid,tree,parents in [(self.git.head,self.git.head_tree,[self.git.base]),(self.git.candidate,self.git.base_tree,[self.git.base]),(self.git.candidate,self.git.head_tree,[self.git.head])]:
            binding=self.git.binding()|{'candidate_oid':oid,'candidate_tree_oid':tree,'parents':parents}
            with self.assertRaises(BoundaryError):self.git.adapter.commit(binding,lambda:None)
        self.assertEqual(self.git.git('rev-parse','refs/heads/main'),self.git.base)
    def test_signer_policy_rotation_invalidates_candidate_execution(self):
        self.git.signers.write_text(self.git.signers.read_text()+'\n')
        with self.assertRaises(BoundaryError):self.git.adapter.commit(self.git.binding(),lambda:None)
        self.assertEqual(self.git.git('rev-parse','refs/heads/main'),self.git.base)
    def test_symbolic_source_ref_not_accepted(self):
        self.git.git('symbolic-ref','refs/heads/feature','refs/heads/main')
        with self.assertRaises(BoundaryError):self.git.adapter.commit(self.git.binding(),lambda:None)
        self.assertEqual(self.git.git('rev-parse','refs/heads/main'),self.git.base)
    def test_new_base_must_be_included_in_the_candidate_head(self):
        new_tree = self.git.tree(b'Independent target branch change.\n')
        new_base = self.git.commit(new_tree, [self.git.base], False, 'updated base')
        candidate = self.git.commit(self.git.head_tree, [new_base], True, 'obsolete head tree')
        self.git.git('update-ref', 'refs/heads/main', new_base)
        binding = self.git.binding() | {'base_sha': new_base, 'parents': [new_base], 'candidate_oid': candidate}
        with self.assertRaises(BoundaryError):
            self.git.adapter.commit(binding, lambda: None)
        self.assertEqual(self.git.git('rev-parse', 'refs/heads/main'), new_base)

    def test_symbolic_target_ref_does_not_redirect_the_update(self):
        self.git.git('update-ref', 'refs/heads/other', self.git.base)
        self.git.git('symbolic-ref', 'refs/heads/main', 'refs/heads/other')
        with self.assertRaises(BoundaryError):
            self.git.adapter.commit(self.git.binding(), lambda: None)
        self.assertEqual(self.git.git('symbolic-ref', 'refs/heads/main'), 'refs/heads/other')
        self.assertEqual(self.git.git('rev-parse', 'refs/heads/other'), self.git.base)

    def test_two_competing_candidates_only_one_updates_old_base(self):
        other=self.git.commit(self.git.head_tree,[self.git.base],True,'second fixed signed candidate')
        def attempt(binding):
            try:self.git.adapter.commit(binding,lambda:None);return True
            except BoundaryError:return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes=list(pool.map(attempt,[self.git.binding(),self.git.binding()|{'candidate_oid':other}]))
        self.assertEqual(outcomes.count(True),1);self.assertIn(self.git.git('rev-parse','refs/heads/main'),[self.git.candidate,other])

class GateWithRealGitTests(Fixture):
    def test_one_use_gate_executes_exact_real_signed_candidate(self):
        native=GitFixture()
        try:
            self.binding.update(native.binding());self.row=self.svc.register(self.binding);self.seed();self.app.config['C08_ATOMIC_ADAPTER']=native.adapter
            nonce=self.svc.issue(self.request().id);proof=self.svc.execute(nonce)
            self.assertEqual(proof['new_oid'],native.candidate);self.rejected('PERMIT_REPLAY',self.svc.execute,nonce);self.assertEqual(native.git('rev-parse','refs/heads/main'),native.candidate)
        finally:native.close()

if __name__=='__main__':unittest.main()
