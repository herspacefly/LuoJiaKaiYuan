"""Trusted synthetic daemon/CI report fixtures; actual jobs live in verify_workers."""
import copy
from test_ledger import Fixture,D,PEER
from c03.app import db,BoundaryError
from c04.ledger import Task
from c04.controller import RuntimeProof
from c04.adapters import from_b05,native_digest


class ProofTests(Fixture):
    def observed(self):
        task=self.submit();task=self.ledger.claim(PEER);proof=RuntimeProof(self.ledger,task.id,self.ledger.lease(task))
        record={'environment_id':'e'*32,'job_id':'actions-123','name':'owned-container'}
        actual={'Id':'c'*64,'Name':'/owned-container','HostConfig':{'ReadonlyRootfs':True,'Privileged':False,'NetworkMode':'none','Binds':None},'Config':{'User':'65532:65532'}}
        class Daemon:
            def _inspect(self,_):return copy.deepcopy(actual)
            def _owned(self,_):return record
            def _inventory(self):return []
        controller=Daemon();proof.bind(controller,record,actual)
        return task,proof,record,actual,controller

    def test_daemon_read_bound_container(self):
        task,proof,record,actual,c=self.observed()
        self.assertEqual(task.runtime['container_id'],actual['Id'])
        proof.destroyed(c,record,{'status':'clean','residue':False})
        self.assertEqual(proof.verify(task,task.runtime)['status'],'clean')

    def test_unknown_cleanup_refuses_report(self):
        task,proof,record,actual,c=self.observed()
        self.rejected('CLEANUP_UNCONFIRMED',proof.verify,task,task.runtime)

    def test_recovery_cannot_launder_failed_attempt_cleanup(self):
        task,proof,record,actual,c=self.observed();proof.failed_cleanup()
        proof.destroyed(c,record,{'status':'clean','residue':False})
        self.assertEqual(proof.verify(task,task.runtime)['status'],'failed')

    def test_wrong_record_cannot_confirm_cleanup(self):
        task,proof,record,actual,c=self.observed()
        self.rejected('BINDING_MISMATCH',proof.destroyed,c,record|{'environment_id':'forged'},{'status':'clean','residue':False})

    def test_daemon_failure_cannot_confirm_cleanup(self):
        task,proof,record,actual,c=self.observed()
        def failed():raise OSError('explicit daemon double failure')
        c._inventory=failed
        with self.assertRaises(OSError):proof.destroyed(c,record,{'status':'clean','residue':False})
        self.assertIsNone(proof.cleanup)

    def test_remaining_container_refuses_cleanup(self):
        task,proof,record,actual,c=self.observed();c._inventory=lambda:[actual['Id']]
        self.rejected('CLEANUP_UNCONFIRMED',proof.destroyed,c,record,{'status':'clean','residue':False})

    def test_b05_wrong_environment_and_job_refused(self):
        binding={'repository':{'id':11},'head_sha':'a'*40,'fork':False,'workflow_sha256':D,'lock_sha256':D}
        self.profile['b05_binding_digest']=native_digest(binding)
        task,proof,record,actual,c=self.observed();proof.destroyed(c,record,{'status':'clean','residue':False})
        ci={'version':'tb05-actions-report-v1','task_id':123,'binding':binding,'environment_id':record['environment_id'],
            'execution':{'status':'succeeded','exit_code':0},'cleanup':{'status':'clean','residue':False}}
        self.assertEqual(from_b05(task,proof.receipt,ci,proof)['verdict'],'unknown')
        self.rejected('BINDING_MISMATCH',from_b05,task,proof.receipt,ci|{'environment_id':'other'},proof)
        self.rejected('BINDING_MISMATCH',from_b05,task,proof.receipt,ci|{'task_id':456},proof)

    def test_daemon_failed_cleanup_overrules_ci_text(self):
        binding={'repository':{'id':11},'head_sha':'a'*40,'fork':False,'workflow_sha256':D,'lock_sha256':D}
        self.profile['b05_binding_digest']=native_digest(binding)
        task,proof,record,actual,c=self.observed();proof.failed_cleanup()
        ci={'version':'tb05-actions-report-v1','task_id':123,'binding':binding,'environment_id':record['environment_id'],
            'execution':{'status':'succeeded','exit_code':0},'cleanup':{'status':'clean','residue':False}}
        report=from_b05(task,proof.receipt,ci,proof)
        self.assertEqual((report['execution'],report['cleanup']),('succeeded','failed'))
