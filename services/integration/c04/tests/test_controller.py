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

    def scan_report(self):
        from datetime import datetime,timezone
        self.profile.update(d08_binding_digest=D,d08_profile_digest=D,d08_snapshot_digest=D,d08_updates_digest=D,
                            d08_roots=['a'*40],d08_covered_objects=['a'*40])
        task,proof,record,actual,c=self.observed();proof.destroyed(c,record,{'status':'clean','residue':False})
        secret={'version':'d08-secret-report-v1','kind':'secret','status':'succeeded','coverage':'complete','verdict':'pass',
                'binding_digest':D,'profile_digest':D,'snapshot_digest':D,'updates_digest':D,'roots':['a'*40],'covered_objects':['a'*40],
                'cleanup':'NOT_VERIFIED_BY_ADAPTER','authorization':'NOT_A_PERMIT','findings':[],
                'created_at':datetime.fromtimestamp(self.clock,timezone.utc).isoformat(),'expires_at':datetime.fromtimestamp(self.clock+3600,timezone.utc).isoformat()}
        secret['result_digest']=native_digest(secret)
        outcome={'environment_id':record['environment_id'],'execution':{'status':'succeeded','exit_code':0},
                 'report':{'version':'d08-worker-envelope-v1','packet_sha256':D,'report':secret}}
        return task,proof,outcome

    def test_secret_only_complete_is_still_partial_unknown(self):
        from c04.adapters import from_d08
        task,proof,outcome=self.scan_report();report=from_d08(task,proof.receipt,outcome,proof,self.clock)
        self.assertEqual((report['coverage'],report['verdict']),('partial','unknown'))

    def test_scan_wrong_input_or_environment_rejected(self):
        from c04.adapters import from_d08
        task,proof,outcome=self.scan_report()
        self.rejected('BINDING_MISMATCH',from_d08,task,proof.receipt,outcome|{'environment_id':'other'},proof,self.clock)
        changed=copy.deepcopy(outcome);changed['report']['packet_sha256']='0'*64
        self.rejected('BINDING_MISMATCH',from_d08,task,proof.receipt,changed,proof,self.clock)

    def test_scan_expired_or_wrong_root_rejected(self):
        from c04.adapters import from_d08
        task,proof,outcome=self.scan_report()
        self.rejected('STALE_REPORT',from_d08,task,proof.receipt,outcome,proof,self.clock+3600)
        changed=copy.deepcopy(outcome);secret=changed['report']['report'];secret['roots']=['b'*40]
        secret['result_digest']=native_digest({k:v for k,v in secret.items() if k!='result_digest'})
        self.rejected('BINDING_MISMATCH',from_d08,task,proof.receipt,changed,proof,self.clock)

    def test_scan_native_finding_is_block(self):
        from c04.adapters import from_d08
        task,proof,outcome=self.scan_report();secret=outcome['report']['report']
        finding={'rule_id':'github-pat','path_sha256':[D],'object_oid':'a'*40,'severity':'high'}
        finding['fingerprint']=native_digest(finding);secret['findings']=[finding];secret['verdict']='block'
        secret['result_digest']=native_digest({k:v for k,v in secret.items() if k!='result_digest'})
        self.assertEqual(from_d08(task,proof.receipt,outcome,proof,self.clock)['verdict'],'block')

    def test_scan_invalid_finding_fingerprint_rejected(self):
        from c04.adapters import from_d08
        task,proof,outcome=self.scan_report();secret=outcome['report']['report']
        secret['findings']=[{'rule_id':'github-pat','path_sha256':[D],'object_oid':'a'*40,'severity':'high','fingerprint':'f'*64}]
        secret['result_digest']=native_digest({k:v for k,v in secret.items() if k!='result_digest'})
        self.rejected('INVALID_REPORT',from_d08,task,proof.receipt,outcome,proof,self.clock)

    def test_scanner_cleanup_failure_not_hidden_by_execution_success(self):
        from c04.adapters import from_d08
        task,proof,outcome=self.scan_report();proof.failed_cleanup()
        report=from_d08(task,proof.receipt,outcome,proof,self.clock)
        self.assertEqual((report['execution'],report['cleanup']),('succeeded','failed'))

    def test_worker_cannot_self_certify_unobserved_completion(self):
        task,lease,runtime=self.running(attest=False)
        self.rejected('CONTROL_PLANE_PROOF_REQUIRED',self.ledger.result,PEER,task.id,lease,self.report(task,runtime))

    def test_worker_cannot_change_control_plane_verdict(self):
        task,lease,runtime=self.running()
        self.rejected('BINDING_MISMATCH',self.ledger.result,PEER,task.id,lease,self.report(task,runtime)|{'verdict':'block'})

    def test_additive_completion_migration_preserves_queued_task(self):
        from sqlalchemy import text
        from c04.ledger import Completion
        task=self.submit();task_id=task.id
        db.session.execute(text('DROP TABLE c04_control_completions'));db.session.commit()
        migrated=self.app.test_cli_runner().invoke(args=['init-c04-db'])
        self.assertEqual(migrated.exit_code,0)
        self.assertEqual(db.session.get(Task,task_id).status,'queued')
        self.assertIsNone(db.session.get(Completion,task_id))
        self.assertEqual(self.app.test_cli_runner().invoke(args=['init-c04-db']).exit_code,0)
