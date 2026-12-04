"""Trusted synthetic identities/platform adapter: never a real-platform verdict."""
import copy,fcntl,json,os,secrets,tempfile,time,unittest
from base64 import b64encode
from hashlib import sha256
from urllib.parse import urlsplit
from cryptography.fernet import Fernet
from sqlalchemy import select
from c03.app import db,Grant,digest,BoundaryError,PREFIX
from c04.ledger import Revision,sha
from luojia_gitea.client import Response,GiteaError
from c09.app import create_app
from c09.service import Target,Case,Report,Audit

class Adapter:
    def __init__(self):self.mode='normal';self.fail=False;self.compensated=False
    def snapshot(self,rid):return {'repository_id':rid,'owner_id':1,'owner_login':'owner','name':'fixed','private':True,'collaborators':[{'id':2,'login':'reader','permission':'read'}],'inventory_digest':'f'*64}
    def restrict(self,snapshot):self.mode='restricted'
    def restore(self,snapshot,cap):self.mode='restored'
    def quarantine(self,snapshot):self.mode='restricted';self.compensated=True
    def verify(self,snapshot,mode):
        if self.fail:raise BoundaryError('ENTRY_VERIFICATION_FAILED',503)
        return {'repository_id':snapshot['repository_id'],'inventory_digest':'f'*64,'complete':True}

class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.clock=1000;self.actor=2;self.allow=True;self.online=True
        self.policy={'repositories':{'11':{'owner_id':1,'name':'fixed','custodian_id':9,'custodian_login':'custodian','restore_cap':{'1':'admin','2':'read'}}},'staff':{
            '3':{'role':'A','person':'person-A','repositories':[11]},'4':{'role':'D','person':'person-D','repositories':[11]},'5':{'role':'D','person':'person-D2','repositories':[11]}}}
        self.config=dict(TESTING=True,SECRET_KEY=secrets.token_hex(32),C03_TOKEN_KEY=Fernet.generate_key(),SQLALCHEMY_DATABASE_URI='sqlite:///'+self.tmp.name+'/db.sqlite',
            C03_SESSION_DIR=self.tmp.name+'/sessions',C03_PUBLIC_ORIGIN='https://integration.example',C03_GITEA_ORIGIN='https://gitea.example',C03_CLIENT_ID='fixture',C03_CLIENT_SECRET='fixture-secret',
            C03_TRANSPORT=self.transport,C04_REGISTRY={'instance_id':'gitea-test','repositories':{},'profiles':{}},C04_HOOK_KEYS=[],C04_EVENT_TOKEN='fixture-event-token',
            C09_POLICY=self.policy,C09_CLOCK=lambda:self.clock,C09_EXECUTION_LOCK=self.tmp.name+'/controller.lock')
        self.app=create_app(self.config);self.ctx=self.app.app_context();self.ctx.push();db.create_all();db.session.add_all([Revision(id=1),Target(repository_id=0),Target(repository_id=11)])
        self.client=self.app.test_client();self.svc=self.app.extensions['c09'];self.adapter=Adapter();self.request_ctx=self.app.test_request_context(base_url='https://integration.example');self.request_ctx.push();self.login(2)
    def login(self,actor):
        from flask import g
        g.pop('c03_identity',None)
        self.actor=actor;gid='grant-'+str(actor)
        if not db.session.get(Grant,gid):db.session.add(Grant(id=gid,user_id=actor,instance_digest=digest('https://gitea.example|fixture'),token=self.app.extensions['c03_cipher'].encrypt(b'fixture-user-token'),expires=int(time.time())+1800))
        db.session.commit()
        from flask import session
        session['grant_id']=gid;session['csrf']='csrf'
        with self.client.session_transaction(base_url='https://integration.example') as s:s['grant_id']=gid;s['csrf']='csrf'
    def transport(self,method,url,headers,body,timeout,max_bytes):
        if not self.online:raise GiteaError('UPSTREAM_UNAVAILABLE')
        path=urlsplit(url).path
        status=200
        if path=='/api/v1/user':data={'id':self.actor}
        elif path=='/api/v1/repositories/11':
            data={'id':11,'owner':{'login':'owner'},'name':'fixed','permissions':{'pull':True,'push':True}};status=200 if self.allow else 404
        else:data={};status=404
        return Response(status,{'Content-Type':'application/json'},json.dumps(data).encode())
    def tearDown(self):db.session.remove();db.engine.dispose();self.request_ctx.pop();self.ctx.pop();self.tmp.cleanup()
    def http(self,path,method='GET',data=None,headers=None):
        from flask import g
        g.pop('c03_identity',None)
        response=self.client.open(PREFIX+path,method=method,json=data,headers={'Origin':'https://integration.example','X-CSRF-Token':'csrf',**(headers or {})},base_url='https://integration.example')
        if response.status_code>=400:db.session.rollback()
        return response
    def payload(self):return {'repository_id':11,'category':'suspected_abuse','description':'Fixed harmless synthetic report','evidence_digest':'a'*64}
    def submit(self,key='fixture-key-123456',payload=None):return self.svc.submit(self.actor,key,payload or self.payload())[0]
    def rejected(self,code,fn,*args):
        with self.assertRaises(BoundaryError) as caught:fn(*args)
        self.assertEqual(caught.exception.code,code);db.session.rollback()
    def ready(self):
        row=self.submit();case=db.session.get(Case,row.case_id);self.svc.triage(3,case.id,case.version,'confirmed_abuse');self.svc.capture(case.id,self.adapter);return case
    def vote(self,case,actor,phase,action='restrict'):
        return self.svc.decide(actor,case.id,{'version':case.version,'phase':phase,'action':action,'reason':'Fixed synthetic human-role decision','evidence_digest':'b'*64,'expires':self.clock+3600})
    def authorized(self):
        case=self.ready();self.vote(case,3,'propose');self.vote(case,4,'approve');return case

class ServiceTests(Fixture):
    def test_browser_submission_uses_moderated_ledger(self):
        from unittest.mock import patch
        from c04.ledger import Ledger
        case=self.authorized();self.svc.execute(case.id,self.adapter)
        # Native ACL still permits this synthetic user. The local moderation
        # state must independently block the actual browser route.
        with patch.object(Ledger,'resolve',return_value={'synthetic':'bound'}) as parent:
            response=self.http('/scan/tasks','POST',{'repository_id':11,'commit_sha':'a'*40,'kind':'secret','tool_profile':'synthetic'}, {'Idempotency-Key':'browser-key-12345678'})
            self.assertEqual(response.status_code,404);parent.assert_not_called()

    def test_registered_target_without_migration_cannot_admit_work(self):
        db.session.delete(db.session.get(Target,11));db.session.commit()
        self.rejected('MIGRATION_REQUIRED',self.app.extensions['c04'].resolve,11)

    def test_same_content_after_closure_creates_new_case(self):
        case=self.ready();old_id=case.id
        self.vote(case,3,'propose','close');self.vote(case,4,'approve','close')
        new=self.submit('new-case-key-12345678')
        self.assertNotEqual(new.case_id,old_id)
        self.assertEqual(db.session.get(Case,new.case_id).state,'submitted')
        self.assertEqual(self.submit().case_id,old_id)  # Exact request retry is stable.

    def test_new_evidence_invalidates_pending_approval(self):
        case=self.authorized();before=case.version
        self.submit('new-evidence-12345678',self.payload()|{'description':'Additional evidence'})
        self.assertEqual(case.state,'triaged');self.assertGreater(case.version,before)
        self.assertIsNone(case.proposal);self.assertIsNone(case.approval)
        self.rejected('DECISION_EXPIRED',self.svc.execute,case.id,self.adapter)
        self.assertEqual(self.adapter.mode,'normal')

    def test_registered_alias_of_reporter_must_recuse(self):
        self.policy['staff']['2']={'role':'D','person':'person-A','repositories':[11]}
        case=self.ready();self.rejected('CONFLICT_OF_INTEREST',self.vote,case,3,'propose')

    def test_write_collaborator_must_recuse(self):
        self.adapter.snapshot=lambda rid:{'repository_id':rid,'owner_id':1,'private':True,'collaborators':[{'id':3,'permission':'write'}],'inventory_digest':'f'*64}
        case=self.ready();self.rejected('CONFLICT_OF_INTEREST',self.vote,case,3,'propose')

    def test_execution_freezes_decisions_and_new_evidence(self):
        case=self.authorized()
        with self.svc.execution_lock():
            self.rejected('CONTROLLER_BUSY',self.vote,case,3,'propose')
            self.rejected('CONTROLLER_BUSY',self.submit,'new-evidence-12345678')
        self.assertEqual(case.state,'restriction_authorized')

    def test_failed_restriction_preserves_original_appeal_recusals(self):
        case=self.authorized();self.adapter.fail=True
        self.rejected('EXECUTION_INCOMPLETE',self.svc.execute,case.id,self.adapter)
        self.vote(case,3,'propose');self.vote(case,5,'approve');self.adapter.fail=False
        self.svc.execute(case.id,self.adapter);self.svc.appeal(1,case.id,case.version,'appeal')
        self.vote(case,3,'propose','restore')
        self.rejected('CONFLICT_OF_INTEREST',self.vote,case,4,'approve','restore')

    def test_reviewer_sees_proposal_and_owner_gets_sanitized_reason(self):
        case=self.authorized();self.login(4)
        page=self.http('/abuse/ui/cases/'+case.id)
        self.assertIn(b'Fixed synthetic human-role decision',page.data)
        self.assertIn(('b'*64).encode(),page.data)
        self.svc.execute(case.id,self.adapter);self.login(1)
        owner=self.http('/abuse/appeals').json['cases'][0]
        self.assertEqual(owner['reason'],'Fixed synthetic human-role decision')
        self.assertNotIn('reports',owner);self.assertNotIn('reporter',owner)
        self.assertEqual(self.svc.owner_cases(2),[])

    def test_report_minimum_and_dedup(self):
        row=self.submit();self.assertEqual(self.submit().id,row.id);self.assertEqual(self.submit('different-key-123456').id,row.id)
        self.assertEqual(set(self.svc.report_view(2,row.id)),{'id','status','created_at'});self.assertEqual(db.session.query(Report).count(),1)
    def test_private_probe_and_revoked_duplicate(self):
        self.submit();self.allow=False;self.rejected('NOT_FOUND',self.submit)
    def test_private_missing_same_response(self):
        self.allow=False
        a=self.http('/abuse/reports','POST',self.payload(),{'Idempotency-Key':'fixture-key-123456'})
        b=self.http('/abuse/reports','POST',self.payload()|{'repository_id':12},{'Idempotency-Key':'fixture-key-123456'})
        self.assertEqual((a.status_code,b.status_code),(404,404));self.assertEqual(a.json['error']['code'],b.json['error']['code'])
    def test_cross_report_case_isolation(self):
        row=self.submit();self.rejected('NOT_FOUND',self.svc.report_view,1,row.id);self.rejected('NOT_FOUND',self.svc.case_view,2,row.case_id)
    def test_idempotency_conflict(self):
        self.submit();self.rejected('IDEMPOTENCY_CONFLICT',self.svc.submit,2,'fixture-key-123456',self.payload()|{'description':'changed'})
    def test_rate_limits_dedup_keys(self):
        for i in range(5):self.submit('fixture-key-123456-'+str(i))
        self.rejected('RATE_LIMITED',self.submit,'fixture-key-123456-6')
    def test_untrusted_identity_csrf_origin_and_outage(self):
        for headers,code in [({'X-CSRF-Token':''},403),({'Origin':'https://evil.invalid'},403),({'X-User':'3'},400)]:
            self.assertEqual(self.http('/abuse/reports','POST',self.payload(),headers).status_code,code)
        self.online=False;self.assertEqual(self.http('/abuse/reports','POST',self.payload()).status_code,503)
        self.assertEqual(db.session.query(Report).count(),0)
    def test_invalid_types_extra_url_duplicate_json(self):
        for patch in [{'category':[]},{'repository_id':True},{'evidence_digest':{}},{'description':'x'*1001},{'url':'http://127.0.0.1'}]:
            self.assertIn(self.http('/abuse/reports','POST',self.payload()|patch,{'Idempotency-Key':'fixture-key-123456'}).status_code,[400,404])
        response=self.client.post(PREFIX+'/abuse/reports',data='{"a":1,"a":2}',content_type='application/json',headers={'Origin':'https://integration.example','X-CSRF-Token':'csrf'},base_url='https://integration.example');self.assertEqual(response.status_code,400)
    def test_research_and_vulnerability_do_not_authorize_restriction(self):
        for category in ['research','vulnerability']:
            case=self.ready();self.svc.triage(3,case.id,case.version,category)
            self.rejected('STATE_CONFLICT',self.vote,case,3,'propose')
    def test_distinct_roles_people_and_conflicts(self):
        case=self.ready();self.rejected('FORBIDDEN',self.vote,case,4,'propose');self.vote(case,3,'propose')
        self.policy['staff']['4']['person']='person-A'
        self.rejected('DECISION_EXPIRED',self.vote,case,4,'approve')
        self.policy['staff']['4']['person']='person-D';self.vote(case,3,'propose');self.vote(case,4,'approve')
        self.policy['staff']['2']={'role':'A','person':'reporter','repositories':[11]}
        self.rejected('CONFLICT_OF_INTEREST',self.vote,case,2,'propose')
    def test_version_stale_and_decision_expired(self):
        case=self.ready();self.rejected('VERSION_CONFLICT',self.svc.triage,3,case.id,0,'confirmed_abuse')
        self.vote(case,3,'propose');self.clock+=3601;self.rejected('DECISION_EXPIRED',self.vote,case,4,'approve')
    def test_restriction_appeal_distinct_review_restore(self):
        case=self.authorized();self.svc.execute(case.id,self.adapter);self.assertEqual(case.state,'restricted')
        self.rejected('NOT_FOUND',self.svc.appeal,2,case.id,case.version,'appeal')
        self.svc.appeal(1,case.id,case.version,'Fixed harmless appeal');self.vote(case,3,'propose','restore')
        self.rejected('CONFLICT_OF_INTEREST',self.vote,case,4,'approve','restore');self.vote(case,5,'approve','restore')
        self.svc.execute(case.id,self.adapter);self.assertEqual(case.state,'restored');self.svc.verify_audit(case)
    def test_failure_never_marks_restricted(self):
        case=self.authorized();self.adapter.fail=True;self.rejected('EXECUTION_INCOMPLETE',self.svc.execute,case.id,self.adapter)
        self.assertEqual(case.state,'restricting');self.assertEqual(case.last_error,'ENTRY_VERIFICATION_FAILED')
    def test_restore_probe_failure_compensates(self):
        case=self.authorized();self.svc.execute(case.id,self.adapter);self.svc.appeal(1,case.id,case.version,'appeal');self.vote(case,3,'propose','restore');self.vote(case,5,'approve','restore');self.adapter.fail=True
        self.rejected('EXECUTION_INCOMPLETE',self.svc.execute,case.id,self.adapter);self.assertTrue(self.adapter.compensated);self.assertEqual(self.adapter.mode,'restricted');self.assertEqual(case.state,'restoring')
    def test_policy_change_and_audit_tamper_close_execution(self):
        case=self.authorized();self.policy['staff']['4']['person']='changed';self.rejected('DECISION_EXPIRED',self.svc.execute,case.id,self.adapter)
        self.policy['staff']['4']['person']='person-D';row=db.session.scalar(select(Audit).where(Audit.case_id==case.id));row.action='changed';db.session.commit();self.rejected('AUDIT_UNAVAILABLE',self.svc.execute,case.id,self.adapter)
    def test_operator_lock_conflict_and_no_browser_executor(self):
        case=self.authorized()
        with open(self.config['C09_EXECUTION_LOCK'],'w') as lock:
            os.chmod(lock.name,0o600);fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);self.rejected('CONTROLLER_BUSY',self.svc.execute,case.id,self.adapter)
        self.assertEqual(self.http('/moderation/cases/'+case.id+'/execute','POST',{}).status_code,404)
    def test_c04_admission_uses_moderation_state(self):
        from unittest.mock import patch
        from c04.ledger import Ledger
        case=self.authorized();self.svc.execute(case.id,self.adapter)
        ledger=self.app.extensions['c04']
        with patch.object(Ledger,'resolve',return_value={'synthetic':'bound'}) as parent:
            self.rejected('NOT_FOUND',ledger.resolve,11,'grant-2','a'*40);parent.assert_not_called()
            self.assertEqual(ledger.resolve(12,'grant-2','a'*40),{'synthetic':'bound'})
    def test_active_work_does_not_accept_client_cleanup_assertion(self):
        from c04.ledger import Task
        case=self.authorized()
        task=Task(id='synthetic-running',semantic='synthetic-running',repository_id=11,binding={},plan={},kind='secret',profile='synthetic',status='running',created=1000,deadline=5000,available=1000)
        db.session.add(task);db.session.commit();self.rejected('EXECUTION_INCOMPLETE',self.svc.execute,case.id,self.adapter)
        self.assertEqual(case.last_error,'ACTIVE_WORK_REQUIRES_CLEANUP');self.assertEqual(self.adapter.mode,'normal')
    def test_stop_ack_cannot_clear_paused_worker(self):
        from c04.ledger import Task,Worker,ControlOutbox
        case=self.authorized();worker=Worker(id='worker-fixed',fingerprint='e'*64,profiles=[],paused=True)
        task=Task(id='synthetic-retry',semantic='synthetic-retry',repository_id=11,binding={},plan={},kind='secret',profile='synthetic',status='queued',worker=worker.id,created=1000,deadline=5000,available=1000)
        db.session.add_all([worker,task,ControlOutbox(id='synthetic-stop',task_id=task.id,worker=worker.id,action='stop',fence=1,acknowledged=True)]);db.session.commit()
        self.rejected('EXECUTION_INCOMPLETE',self.svc.execute,case.id,self.adapter);self.assertEqual(case.state,'restriction_authorized');self.assertEqual(self.adapter.mode,'normal')

    def test_retention_does_not_restore_or_remove_active_restriction(self):
        case=self.authorized();self.svc.execute(case.id,self.adapter);self.clock+=200*86400
        self.svc.purge();self.assertIsNotNone(case.snapshot);self.assertEqual(case.state,'restricted')
    def test_closed_retention_expires_material_and_then_audit(self):
        case=self.ready();self.vote(case,3,'propose','close');self.vote(case,4,'approve','close')
        self.clock+=91*86400;self.svc.purge();self.assertEqual(db.session.query(Report).count(),0);self.assertIsNone(case.snapshot);self.assertGreater(db.session.query(Audit).count(),0)
        self.clock+=90*86400;self.svc.purge();self.assertEqual(db.session.query(Case).count(),0);self.assertEqual(db.session.query(Audit).count(),0)

    def test_partial_expired_operation_can_be_reapproved(self):
        case=self.authorized();self.adapter.fail=True;self.rejected('EXECUTION_INCOMPLETE',self.svc.execute,case.id,self.adapter)
        self.clock+=3601;self.rejected('DECISION_EXPIRED',self.svc.execute,case.id,self.adapter)
        self.vote(case,3,'propose');self.vote(case,4,'approve');self.adapter.fail=False;self.svc.execute(case.id,self.adapter);self.assertEqual(case.state,'restricted')
    def test_private_policy_rejects_unknown_role_and_broad_scope(self):
        from c09.policy import validate
        for patch in [{'role':'admin','person':'A','repositories':[11]},{'role':'A','person':'A','repositories':['*']}]:
            value=copy.deepcopy(self.policy);value['staff']['3']=patch;self.rejected('NOT_CONFIGURED',validate,value)
    def test_anonymous_and_admin_without_case_role_rejected(self):
        row=self.submit();self.login(7);self.assertEqual(self.http('/moderation/cases/'+row.case_id).status_code,404)
        # App-context identity cache belongs to the synthetic fixture, clear it.
        from flask import g
        g.pop('c03_identity',None)
        response=self.app.test_client().get(PREFIX+'/abuse/reports/'+row.id,base_url='https://integration.example');self.assertEqual(response.status_code,401)

    def test_staff_index_is_scoped_and_audited(self):
        row=self.submit();self.assertEqual(self.http('/moderation/cases').status_code,404)
        self.login(3);response=self.http('/moderation/cases');self.assertEqual(response.status_code,200);self.assertEqual(response.json['cases'][0]['id'],row.case_id)
        self.assertNotIn('description',response.json['cases'][0]);self.assertEqual(self.http('/abuse/ui/cases').status_code,200)

    def test_html_escaping_and_form_csrf(self):
        row=self.submit(payload=self.payload()|{'description':'<script>alert(1)</script>'});self.login(3)
        page=self.http('/abuse/ui/cases/'+row.case_id);self.assertEqual(page.status_code,200);self.assertIn(b'&lt;script&gt;',page.data);self.assertNotIn(b'<script>',page.data)
        response=self.client.post(PREFIX+'/abuse/ui/report',data={'repository_id':'11','category':'research','description':'ok','key':'form-key-123456789','csrf':'wrong'},headers={'Origin':'https://integration.example'},base_url='https://integration.example');self.assertEqual(response.status_code,403)
        response=self.client.post(PREFIX+'/abuse/ui/report',data={'repository_id':'11','category':'research','description':'Fixed safe form','key':'form-key-123456789','csrf':'csrf'},headers={'Origin':'https://integration.example'},base_url='https://integration.example');self.assertEqual(response.status_code,303)

    def test_platform_panel_allows_only_its_fixed_stylesheet(self):
        page = self.http('/abuse/ui')
        self.assertEqual(page.status_code, 200)
        stylesheet = page.data.split(b'<style>', 1)[1].split(b'</style>', 1)[0]
        digest = b64encode(sha256(stylesheet).digest()).decode('ascii')
        default_csp = "default-src 'none'; frame-ancestors 'none'"
        self.assertEqual(page.headers['Content-Security-Policy'], f"{default_csp}; style-src 'sha256-{digest}'")
        self.assertEqual(self.http('/moderation/cases').headers['Content-Security-Policy'], default_csp)

if __name__=='__main__':unittest.main()
