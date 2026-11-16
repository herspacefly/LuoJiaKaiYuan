"""Trusted synthetic API/ACL/clock fixtures; not a real Gitea or scanner verdict."""
import copy
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import tempfile
import time
import unittest
import uuid
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from sqlalchemy import select
from c03.app import db, Grant, digest, BoundaryError, PREFIX
from luojia_gitea.client import Response, GiteaError
from c04.app import create_app, channel_app
from c04.ledger import Task, Outbox, Event, Worker, Report, Audit, Ledger, sha, Revision

A='a'*40; B='b'*40; C='c'*40; D='d'*64; PEER='e'*64


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.clock=1000;self.head=A;self.allow=True;self.online=True;self.actor=7;self.write=True
        self.profile=dict(kind='secret',config_digest=D,tool_digest=D,rules_digest=D,workflow_digest=D,input_digest=D,full_intelligence_verified=False)
        self.registry={'instance_id':'gitea-test','repositories':{'11':{'branch':'main','approved_commits':[A,C]}},
                       'profiles':{'platform-default':self.profile},'hook':{'id':'hook-one','repository_id':11,'profile':'platform-default','kind':'secret'}}
        self.config=dict(TESTING=True,SECRET_KEY=secrets.token_hex(32),C03_TOKEN_KEY=Fernet.generate_key(),
            SQLALCHEMY_DATABASE_URI='sqlite:///'+self.tmp.name+'/db.sqlite',C03_SESSION_DIR=self.tmp.name+'/sessions',
            C03_PUBLIC_ORIGIN='https://integration.example',C03_GITEA_ORIGIN='https://gitea.example',
            C03_CLIENT_ID='fixture',C03_CLIENT_SECRET='fixture-secret',C03_TRANSPORT=self.transport,
            C04_REGISTRY=self.registry,C04_CLOCK=lambda:self.clock,C04_EVENT_TOKEN='fixture-event-token',
            C04_HOOK_KEYS=[{'key':b'fixture-hook-key','expires':10000}])
        self.app=create_app(self.config);self.ctx=self.app.app_context();self.ctx.push()
        db.create_all();db.session.add(Revision(id=1));self.ledger=self.app.extensions['c04']
        grant=Grant(id='fixture-grant',user_id=7,instance_digest=digest('https://gitea.example|fixture'),
                    token=self.app.extensions['c03_cipher'].encrypt(b'fixture-user-token'),expires=int(time.time())+1800)
        db.session.add(grant);db.session.add(Worker(id='worker-one',fingerprint=PEER,profiles=['platform-default']))
        db.session.commit();self.client=self.app.test_client();self.csrf='fixture-csrf'
        with self.client.session_transaction(base_url='https://integration.example') as session:
            session['grant_id']=grant.id;session['csrf']=self.csrf
        self.worker_app=channel_app(self.app,'worker');self.events=channel_app(self.app,'events')

    def tearDown(self):
        db.session.remove();db.engine.dispose();self.ctx.pop();self.tmp.cleanup()

    def transport(self,method,url,headers,body,timeout,max_bytes):
        if not self.online: raise GiteaError('UPSTREAM_UNAVAILABLE')
        path=urlsplit(url).path;status=200
        if path=='/api/v1/user': data={'id':self.actor}
        elif path=='/api/v1/repositories/11':
            status=200 if self.allow else 404;data={'id':11,'owner':{'login':'fixture'},'name':'repo','permissions':{'pull':True,'push':self.write}}
        elif path.endswith('/branches/main'): data={'commit':{'id':self.head}}
        elif '/git/commits/' in path: data={'sha':self.head,'commit':{'tree':{'sha':B}}}
        else: status=404;data={}
        return Response(status,{'Content-Type':'application/json'},json.dumps(data).encode())

    def payload(self): return dict(repository_id=11,commit_sha=A,kind='secret',tool_profile='platform-default')

    def submit(self,key='fixture-key-123456',payload=None):
        return self.ledger.submit(7,'fixture-grant',key,self.payload() if payload is None else payload)[0]

    def http(self,path,method='GET',data=None,headers=None):
        h={'Origin':'https://integration.example','X-CSRF-Token':self.csrf,**(headers or {})}
        return self.client.open(PREFIX+path,method=method,data=json.dumps(data) if data is not None else None,
                                content_type='application/json',headers=h,base_url='https://integration.example')

    def event(self,delivery=None,payload=None,raw=None,signature=None):
        payload=payload or {'repository':{'id':11},'ref':'refs/heads/main','before':'0'*40,'after':self.head}
        raw=json.dumps(payload).encode() if raw is None else raw
        headers={'Content-Type':'application/json','X-Gitea-Event':'push','X-Gitea-Delivery':delivery or str(uuid.uuid4()),
                 'X-Gitea-Signature':signature if signature is not None else hmac.new(b'fixture-hook-key',raw,hashlib.sha256).hexdigest()}
        return headers,raw

    def running(self,cleanup='confirmed',attest=True):
        task=self.submit();claimed=self.ledger.claim(PEER);self.assertEqual(task.id,claimed.id)
        lease=self.ledger.lease(claimed)
        receipt={k:claimed.plan[k] for k in ['config_digest','tool_digest','rules_digest','workflow_digest']}
        receipt.update(job_id='actions-123',container_id='fixture-container',binding_digest=sha(claimed.binding))
        self.ledger.attach_runtime(task.id,lease,receipt)
        if attest:self.ledger.attach_completion(task.id,lease,self.report(claimed,receipt)|{'cleanup':cleanup})
        return claimed,lease,receipt

    def report(self,task,receipt):
        return {'binding':task.binding,'runtime':receipt,'execution':'succeeded','cleanup':'confirmed','coverage':'partial',
                'intelligence':[{'kind':k,'status':'unavailable','updated_at':0} for k in ['vulnerability','malicious_package']],
                'verdict':'unknown','input_digest':D,'findings':[]}

    def rejected(self,code,fn,*args):
        with self.assertRaises(BoundaryError) as caught: fn(*args)
        self.assertEqual(caught.exception.code,code)
        db.session.rollback()


class LedgerTests(Fixture):
    def test_transactional_task_and_outbox(self):
        task=self.submit();self.assertEqual(task.status,'queued');self.assertIsNotNone(db.session.get(Outbox,task.id))

    def test_idempotency_same_request(self):
        task=self.submit();again,duplicate=self.ledger.submit(7,'fixture-grant','fixture-key-123456',self.payload())
        self.assertTrue(duplicate);self.assertEqual(task.id,again.id);self.assertEqual(db.session.query(Task).count(),1)

    def test_idempotency_different_body(self):
        self.submit();other=self.payload()|{'kind':'sast'}
        self.rejected('IDEMPOTENCY_CONFLICT',self.ledger.submit,7,'fixture-grant','fixture-key-123456',other)

    def test_semantic_dedup_different_key(self):
        self.assertEqual(self.submit().id,self.submit('another-key-123456').id)

    def test_acl_before_idempotency_lookup(self):
        self.submit();self.allow=False;self.rejected('NOT_FOUND',self.submit)

    def test_read_only_user_cannot_submit_http(self):
        self.write=False
        response=self.http('/scan/tasks','POST',self.payload(),{'Idempotency-Key':'fixture-key-123456'})
        self.assertEqual(response.status_code,404)
        self.assertEqual(db.session.query(Task).count(),0)

    def test_read_only_owner_cannot_cancel_http(self):
        task=self.submit();self.write=False
        self.assertEqual(self.http('/tasks/'+task.id+'/cancel','POST',{}).status_code,404)
        self.assertEqual(task.status,'queued')

    def test_writer_demotion_before_claim(self):
        task=self.submit();self.write=False
        self.assertIsNone(self.ledger.claim(PEER))
        self.assertEqual(task.status,'cancelled')

    def test_writer_demotion_before_result(self):
        task,lease,runtime=self.running();self.write=False
        self.rejected('NOT_FOUND',self.ledger.result,PEER,task.id,lease,self.report(task,runtime))

    def test_unknown_commit(self):
        self.rejected('STATE_CONFLICT',self.submit,'fixture-key-123456',self.payload()|{'commit_sha':C})

    def test_unadmitted_head(self):
        self.head='f'*40;self.rejected('INPUT_NOT_ADMITTED',self.submit)

    def test_no_arbitrary_worker_profile_or_url(self):
        self.rejected('INVALID_INPUT',self.submit,'fixture-key-123456',self.payload()|{'url':'http://127.0.0.1'})

    def test_rollback_removes_outbox_and_task(self):
        from unittest.mock import patch
        with patch.object(self.ledger,'audit',side_effect=RuntimeError('synthetic crash')):
            with self.assertRaises(RuntimeError): self.submit()
        db.session.rollback();self.assertEqual(db.session.query(Task).count(),0);self.assertEqual(db.session.query(Outbox).count(),0)

    def test_event_signature_and_delivery(self):
        h,raw=self.event();event,dup=self.ledger.receive(h,raw);again,dup=self.ledger.receive(h,raw)
        self.assertTrue(dup);self.assertEqual(event.id,again.id)

    def test_signature_before_dedup(self):
        h,raw=self.event();self.ledger.receive(h,raw);h['X-Gitea-Signature']='0'*64
        self.rejected('INVALID_SIGNATURE',self.ledger.receive,h,raw)

    def test_delivery_conflict(self):
        h,raw=self.event();self.ledger.receive(h,raw);other=json.loads(raw);other['sender']={'id':99};h2,raw2=self.event(h['X-Gitea-Delivery'],other)
        self.rejected('IDEMPOTENCY_CONFLICT',self.ledger.receive,h2,raw2)

    def test_changed_delivery_not_duplicate_task(self):
        h,raw=self.event();first,_=self.ledger.receive(h,raw);h['X-Gitea-Delivery']=str(uuid.uuid4());second,_=self.ledger.receive(h,raw)
        self.assertEqual(first.task_id,second.task_id);self.assertEqual(db.session.query(Task).count(),1)

    def test_stale_and_deleted_events_record_without_job(self):
        for after in [C,'0'*40]:
            h,raw=self.event(payload={'repository':{'id':11},'ref':'refs/heads/main','before':A,'after':after})
            event,_=self.ledger.receive(h,raw);self.assertIsNone(event.task_id)
        self.assertEqual(db.session.query(Task).count(),0)

    def test_duplicate_json_rejected(self):
        h,raw=self.event(raw=b'{"repository":{"id":11,"id":12}}')
        self.rejected('BAD_REQUEST',self.ledger.receive,h,raw)

    def test_cross_repo_signed_event_rejected(self):
        h,raw=self.event(payload={'repository':{'id':12},'ref':'refs/heads/main','before':'0'*40,'after':A})
        with self.assertRaises(BoundaryError): self.ledger.receive(h,raw)
        self.assertEqual(db.session.query(Event).count(),0)

    def test_expired_hook_key(self):
        self.app.config['C04_HOOK_KEYS'][0]['expires']=self.clock
        h,raw=self.event();self.rejected('INVALID_SIGNATURE',self.ledger.receive,h,raw)

    def test_claim_fence_and_outbox_ack(self):
        task=self.submit();claimed=self.ledger.claim(PEER)
        self.assertEqual((claimed.attempt,claimed.fence),(1,1));self.assertTrue(db.session.get(Outbox,task.id).acknowledged)

    def test_worker_unknown_or_revoked(self):
        self.submit();self.rejected('WORKER_UNAUTHENTICATED',self.ledger.claim,'0'*64)
        worker=db.session.get(Worker,'worker-one');worker.revoked=True;db.session.commit()
        self.rejected('WORKER_UNAUTHENTICATED',self.ledger.claim,PEER)

    def test_worker_profile_restricted(self):
        self.submit();worker=db.session.get(Worker,'worker-one');worker.profiles=[];db.session.commit()
        self.assertIsNone(self.ledger.claim(PEER))

    def test_no_second_outstanding_assignment(self):
        self.submit();self.ledger.claim(PEER);self.rejected('CLEANUP_UNCONFIRMED',self.ledger.claim,PEER)

    def test_renew_current_and_reject_old_lease(self):
        task,lease,_=self.running();self.clock+=20
        self.ledger.renew(PEER,task.id,lease);self.assertEqual(task.lease_expires,1080)
        self.rejected('LEASE_CONFLICT',self.ledger.renew,PEER,task.id,lease)

    def test_recovery_requires_external_cleanup(self):
        task,lease,_=self.running();self.clock+=61;self.ledger.recover()
        self.assertEqual(task.status,'queued');self.assertGreater(task.fence,lease['fence'])
        self.rejected('CLEANUP_UNCONFIRMED',self.ledger.claim,PEER)
        self.ledger.confirm_cleanup('worker-one');self.clock+=5
        newer=self.ledger.claim(PEER);self.assertEqual(newer.attempt,2)
        self.rejected('LEASE_CONFLICT',self.ledger.renew,PEER,task.id,lease)

    def test_retry_exhaustion(self):
        task=self.submit()
        for n in range(3):
            task=self.ledger.claim(PEER);self.clock+=61;self.ledger.recover()
            if n<2:self.ledger.confirm_cleanup('worker-one');self.clock+=15
        self.assertEqual(task.status,'failed');self.assertEqual(task.error,'RETRY_EXHAUSTED')

    def test_queue_deadline(self):
        task=self.submit();self.clock+=600;self.ledger.recover();self.assertEqual(task.status,'failed')

    def test_revocation_before_claim_cancels_task(self):
        task=self.submit();self.allow=False;self.assertIsNone(self.ledger.claim(PEER));self.assertEqual(task.status,'cancelled')

    def test_upstream_offline_cannot_claim(self):
        self.submit();self.online=False;self.rejected('DEPENDENCY_UNAVAILABLE',self.ledger.claim,PEER)

    def test_report_current_assignment_and_idempotency(self):
        task,lease,runtime=self.running();report=self.report(task,runtime)
        stored,_=self.ledger.result(PEER,task.id,lease,report);again,dup=self.ledger.result(PEER,task.id,lease,report)
        self.assertTrue(dup);self.assertEqual(stored.id,again.id);self.assertEqual(task.status,'succeeded')

    def test_runtime_must_be_bound_by_controller(self):
        task=self.submit();self.ledger.claim(PEER);lease=self.ledger.lease(task)
        self.rejected('BINDING_MISMATCH',self.ledger.result,PEER,task.id,lease,self.report(task,{}))

    def test_wrong_binding_and_runtime(self):
        task,lease,runtime=self.running()
        for key in ['binding','runtime']:
            report=self.report(task,runtime);report[key]={}
            self.rejected('BINDING_MISMATCH',self.ledger.result,PEER,task.id,lease,report)

    def test_expired_lease_result(self):
        task,lease,runtime=self.running();self.clock+=60
        self.rejected('LEASE_CONFLICT',self.ledger.result,PEER,task.id,lease,self.report(task,runtime))

    def test_revocation_before_report(self):
        task,lease,runtime=self.running();self.allow=False
        self.rejected('NOT_FOUND',self.ledger.result,PEER,task.id,lease,self.report(task,runtime))

    def test_incomplete_report_cannot_claim_pass(self):
        task,lease,runtime=self.running();report=self.report(task,runtime)|{'verdict':'pass'}
        self.rejected('INVALID_REPORT',self.ledger.result,PEER,task.id,lease,report)

    def test_full_report_requires_configured_intelligence(self):
        task,lease,runtime=self.running();report=self.report(task,runtime)|{'verdict':'pass','coverage':'complete',
          'intelligence':[{'kind':k,'status':'fresh','updated_at':self.clock} for k in ['vulnerability','malicious_package']]}
        self.rejected('COVERAGE_NOT_CONFIGURED',self.ledger.result,PEER,task.id,lease,report)

    def test_cleanup_failure_pauses_controller(self):
        task,lease,runtime=self.running(cleanup='failed');report=self.report(task,runtime)|{'cleanup':'failed'}
        self.ledger.result(PEER,task.id,lease,report);self.assertEqual(task.status,'failed')
        self.rejected('CLEANUP_UNCONFIRMED',self.ledger.claim,PEER)

    def test_cancel_result_race_loser_rejected(self):
        task,lease,runtime=self.running();self.ledger.cancel(task.id,7,'fixture-grant')
        self.rejected('LEASE_CONFLICT',self.ledger.result,PEER,task.id,lease,self.report(task,runtime))

    def test_result_then_cancel_cannot_reopen(self):
        task,lease,runtime=self.running();self.ledger.result(PEER,task.id,lease,self.report(task,runtime))
        self.rejected('STATE_CONFLICT',self.ledger.cancel,task.id,7,'fixture-grant')

    def test_non_owner_cannot_cancel(self):
        task=self.submit();self.rejected('FORBIDDEN',self.ledger.cancel,task.id,8,'fixture-grant')

    def test_reconcile_missed_event_and_policy_rescan(self):
        first=self.ledger.reconcile();self.assertEqual(len(first),1);self.assertEqual(self.ledger.reconcile(),[])
        self.profile['rules_digest']='f'*64;new=self.ledger.reconcile();self.assertEqual(len(new),1);self.assertNotEqual(first,new)

    def test_reconcile_new_ref(self):
        self.ledger.reconcile();self.head=C;self.assertEqual(len(self.ledger.reconcile()),1)

    def test_restart_persists_task_and_outbox(self):
        task=self.submit();new=create_app(self.config)
        with new.app_context():
            restored=db.session.get(Task,task.id);self.assertEqual(restored.binding['head_sha'],A)
            self.assertIsNotNone(db.session.get(Outbox,task.id))

    def test_no_cookie_on_worker_channel(self):
        response=self.worker_app.test_client(use_cookies=False).post('/internal/v1/tasks/claim',data='{}',base_url='https://integration.example',headers={'Cookie':'__Host-c03=forged'})
        self.assertEqual(response.status_code,401)

    def test_http_identity_headers_cannot_forge_certificate(self):
        response=self.worker_app.test_client().post('/internal/v1/tasks/claim',data='{}',base_url='https://integration.example',headers={'X-User-ID':'worker-one'})
        self.assertEqual(response.status_code,401)

    def test_user_http_submit_csrf_and_query_acl(self):
        r=self.http('/scan/tasks','POST',self.payload(),{'Idempotency-Key':'fixture-key-123456'})
        self.assertEqual(r.status_code,202,r.json);task_id=r.json['id']
        self.assertEqual(self.http('/tasks/'+task_id).status_code,200)
        self.allow=False;self.assertEqual(self.http('/tasks/'+task_id).status_code,404)

    def test_history_report_revocation_and_expiry(self):
        task,lease,runtime=self.running();report,_=self.ledger.result(PEER,task.id,lease,self.report(task,runtime))
        self.assertEqual(self.http('/security/reports/'+report.id).status_code,200)
        self.allow=False;self.assertEqual(self.http('/security/reports/'+report.id).status_code,404)
        self.allow=True;self.clock=report.retain_until;self.ledger.purge()
        self.assertEqual(self.http('/security/reports/'+report.id).status_code,410)

    def test_input_download_binding_expiry_and_acl(self):
        path=Path(self.tmp.name)/'approved-input.bin';raw=b'reviewed fixture';path.write_bytes(raw);path.chmod(0o600)
        self.profile.update(input_file=str(path),input_digest=sha(raw))
        task,lease,_=self.running();self.assertEqual(self.ledger.inputs(PEER,task.id,lease),raw)
        path.write_bytes(b'changed');self.rejected('BINDING_MISMATCH',self.ledger.inputs,PEER,task.id,lease)
        path.write_bytes(raw);self.allow=False;self.rejected('NOT_FOUND',self.ledger.inputs,PEER,task.id,lease)

    def test_input_symlink_refused(self):
        target=Path(self.tmp.name)/'data';target.write_bytes(b'fixed');target.chmod(0o600)
        link=Path(self.tmp.name)/'link';link.symlink_to(target)
        self.profile.update(input_file=str(link),input_digest=sha(b'fixed'))
        task,lease,_=self.running();self.rejected('NOT_CONFIGURED',self.ledger.inputs,PEER,task.id,lease)

    def test_legacy_combined_adapter_requires_separate_proofs(self):
        from c04.adapters import from_b05_d08,native_digest
        from datetime import datetime,timezone
        binding={'repository':{'id':11},'head_sha':A,'fork':False,'workflow_sha256':D,'lock_sha256':D}
        self.profile.update(d08_binding_digest=D,d08_profile_digest=D,d08_snapshot_digest=D,b05_binding_digest=native_digest(binding))
        task,_,receipt=self.running()
        ci={'version':'tb05-actions-report-v1','task_id':123,'binding':binding,'execution':{'status':'succeeded','exit_code':0},'cleanup':{'status':'clean','residue':False}}
        secret={'version':'d08-secret-report-v1','binding_digest':D,'profile_digest':D,'snapshot_digest':D,'findings':[],'status':'succeeded',
                'created_at':datetime.fromtimestamp(self.clock,timezone.utc).isoformat(),'expires_at':datetime.fromtimestamp(self.clock+86400,timezone.utc).isoformat()}
        secret['result_digest']=native_digest(secret)
        self.rejected('CONTROL_PLANE_PROOF_REQUIRED',from_b05_d08,task,receipt,ci,secret,self.clock)

    def test_cancel_notification_is_durable_and_ack_is_not_cleanup(self):
        task,lease,_=self.running();self.ledger.cancel(task.id,7,'fixture-grant')
        commands=self.ledger.commands(PEER);self.assertEqual(len(commands),1)
        self.assertEqual(commands[0]['task_id'],task.id)
        self.ledger.acknowledge(PEER,commands[0]['id'])
        self.assertTrue(db.session.get(Worker,'worker-one').paused)

    def test_same_idempotency_wrong_actor_not_reused(self):
        task=self.submit();self.actor=8
        self.rejected('UNAUTHENTICATED',self.submit)


if __name__=='__main__':unittest.main()
