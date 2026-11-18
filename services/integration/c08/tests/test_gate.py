"""Synthetic identity/control-plane observations; never real CI/scanner proof."""
import copy,json,secrets,tempfile,time,unittest
from urllib.parse import urlsplit
from cryptography.fernet import Fernet
from sqlalchemy import select
from c03.app import db,Grant,digest,BoundaryError,PREFIX
from c04.ledger import sha
from luojia_gitea.client import Response,GiteaError
from c08.app import create_app
from c08.protocol import Observation,KINDS
from c08.models import Candidate,Permit,Evidence,Approval,Audit,MergeRequest

class FakeAdapter:
    component_fixture=True
    def __init__(self):self.calls=0;self.before=None
    def commit(self,binding,check):
        if self.before:self.before()
        check();self.calls+=1
        return {'old_oid':binding['base_sha'],'new_oid':binding['candidate_oid'],'signature_verified':True}

class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.clock=1000;self.actor=2;self.allow=True;self.online=True;self.write=True;self.revoked=set()
        self.policy={'instance_id':'test-gitea','repositories':{'11':{'owner':'fixed','name':'harmless','target_ref':'refs/heads/main','reviewers':{
            '1':{'person':'author','roles':['code']},'3':{'person':'code-reviewer','roles':['code']},'4':{'person':'security-reviewer','roles':['security']},
            '5':{'person':'governance-reviewer','roles':['governance']},'6':{'person':'author','roles':['code','security']}}}},
            'profiles':{k:{'producer':'fixture-'+k,'config_digest':'a'*64,'tool_digest':'b'*64,'rules_digest':'c'*64,'workflow_digest':'d'*64,'max_age':3600} for k in KINDS},
            'intelligence':{'vulnerability':'f'*64,'malicious_package':'e'*64},'report_max_age':3600,'permit_seconds':60}
        self.config=dict(TESTING=True,SECRET_KEY=secrets.token_hex(32),C03_TOKEN_KEY=Fernet.generate_key(),SQLALCHEMY_DATABASE_URI='sqlite:///'+self.tmp.name+'/db.sqlite',
            C03_SESSION_DIR=self.tmp.name+'/sessions',C03_PUBLIC_ORIGIN='https://integration.example',C03_GITEA_ORIGIN='https://gitea.example',C03_CLIENT_ID='fixture',C03_CLIENT_SECRET='fixture-secret',
            C03_TRANSPORT=self.transport,C04_REGISTRY={'instance_id':'test-gitea','repositories':{},'profiles':{}},C04_HOOK_KEYS=[],C04_EVENT_TOKEN='fixture-event-token',C08_POLICY=self.policy,C08_CLOCK=lambda:self.clock)
        self.app=create_app(self.config);self.ctx=self.app.app_context();self.ctx.push();db.create_all();self.svc=self.app.extensions['c08'];self.client=self.app.test_client();self.adapter=FakeAdapter()
        self.binding={'instance_id':'test-gitea','repository_id':11,'pr_number':1,'author_id':1,'author_person':'author','target_ref':'refs/heads/main','head_ref':'refs/heads/feature',
            'head_sha':'b'*40,'base_sha':'a'*40,'candidate_oid':'c'*40,'candidate_tree_oid':'d'*40,'parents':['a'*40],'policy_digest':sha(self.policy),'artifact_digest':'e'*64,'critical':False}
        self.row=self.svc.register(self.binding);self.login(2)
    def tearDown(self):db.session.remove();db.engine.dispose();self.ctx.pop();self.tmp.cleanup()
    def login(self,actor):
        from flask import g
        g.pop('c03_identity',None);self.actor=actor;gid='grant-'+str(actor)
        if not db.session.get(Grant,gid):db.session.add(Grant(id=gid,user_id=actor,instance_digest=digest('https://gitea.example|fixture'),token=self.app.extensions['c03_cipher'].encrypt(('synthetic-user-token-'+str(actor)).encode()),expires=int(time.time())+1800))
        db.session.commit()
        with self.client.session_transaction(base_url='https://integration.example') as s:s['grant_id']=gid;s['csrf']='csrf'
    def transport(self,method,url,headers,body,timeout,max_bytes):
        if not self.online:raise GiteaError('UPSTREAM_UNAVAILABLE')
        path=urlsplit(url).path;status=200
        if path=='/api/v1/user':data={'id':int(headers['Authorization'].split('-')[-1])}
        elif path=='/api/v1/repositories/11':data={'id':11,'permissions':{'pull':True,'push':self.write,'admin':self.actor==7}};status=200 if self.allow and int(headers['Authorization'].split('-')[-1]) not in self.revoked else 404
        else:data={};status=404
        return Response(status,{'Content-Type':'application/json'},json.dumps(data).encode())
    def http(self,path,method='GET',data=None,headers=None):
        from flask import g
        g.pop('c03_identity',None)
        response=self.client.open(PREFIX+path,method=method,json=data,headers={'Origin':'https://integration.example','X-CSRF-Token':'csrf',**(headers or {})},base_url='https://integration.example')
        if response.status_code>=400:db.session.rollback()
        return response
    def rejected(self,code,fn,*args):
        with self.assertRaises(BoundaryError) as caught:fn(*args)
        self.assertEqual(caught.exception.code,code);db.session.rollback()
    def observation(self,kind,**changes):
        expected=self.policy['profiles'][kind]
        data={'kind':kind,'binding_digest':sha(self.row.binding),'producer':expected['producer'],'task_id':'task-'+kind,'runtime':{'job_id':'job-'+kind,'container_id':'f'*64,'binding_digest':sha(self.row.binding)},
            'execution':'succeeded','cleanup':'confirmed','coverage':'complete','verdict':'pass','created':self.clock,'expires':self.clock+1800,
            'profile':{k:expected[k] for k in ['config_digest','tool_digest','rules_digest','workflow_digest']},'intelligence':[],'findings':[],'native_digest':'a'*64}
        if kind=='sca':data['intelligence']=[{'kind':k,'digest':self.policy['intelligence'][k],'updated':self.clock-100,'expires':self.clock+1800,'status':'fresh'} for k in ['vulnerability','malicious_package']]
        return Observation(data|changes,'synthetic-component-fixture')
    def seed(self):
        for kind in KINDS:self.svc.observe(self.row.id,self.observation(kind))
        self.svc.approve(3,self.row.id,self.row.version,'Synthetic non-author review',self.clock+1800)
        self.app.config['C08_ATOMIC_ADAPTER']=self.adapter
    def request(self):return self.svc.request_merge(2,self.row.id,'fixture-key-123456',self.row.binding['head_sha'],self.row.binding['base_sha'])
    def finding(self,kind='sast',confirmed=False):return {'kind':kind,'rule_id':'fixed.rule','fingerprint':'d'*64,'severity':'high','blocking':True,'confirmed':confirmed}

class GateTests(Fixture):
    def test_default_platform_closed_even_with_all_synthetic_success(self):
        self.seed();self.app.config.pop('C08_ATOMIC_ADAPTER');gate=self.svc.evaluate(self.row.id)
        self.assertTrue(gate['evidence_ready']);self.assertFalse(gate['merge_ready']);self.assertEqual(gate['reasons'],['ATOMIC_PLATFORM_CONTROL_UNAVAILABLE'])
        self.rejected('GATE_CLOSED',self.svc.issue,self.request().id)
    def test_no_test_observation_in_production(self):
        self.app.config['TESTING']=False;self.rejected('UNTRUSTED_PRODUCER',self.svc.observe,self.row.id,self.observation('ci'))
    def test_provenance_label_cannot_supply_live_evidence(self):
        observation = self.observation('ci')
        self.app.config['TESTING'] = False
        self.rejected(
            'UNTRUSTED_PRODUCER',
            self.svc.observe,
            self.row.id,
            Observation(observation.value, 'c04-controller-read'),
        )

    def test_missing_checks_and_context_name_cannot_grant(self):
        self.assertIn('secret:MISSING',self.svc.evaluate(self.row.id)['reasons']);self.rejected('CONTROL_PLANE_PROOF_REQUIRED',self.svc.observe,self.row.id,{'context':'luojia/security','status':'success'})
    def test_all_non_success_execution_states_block(self):
        self.seed()
        for index,state in enumerate(['pending','failed','cancelled','timed_out','skipped','unknown']):
            self.svc.observe(self.row.id,self.observation('ci',task_id='ci-'+str(index),execution=state));self.assertFalse(self.svc.evaluate(self.row.id)['merge_ready'])
    def test_partial_unknown_cleanup_and_coverage_fail(self):
        self.seed()
        for index,change in enumerate([{'coverage':'partial'},{'coverage':'unsupported'},{'verdict':'unknown'},{'cleanup':'unknown'},{'cleanup':'failed'}]):
            self.svc.observe(self.row.id,self.observation('secret',task_id='secret-'+str(index),**change));self.assertFalse(self.svc.evaluate(self.row.id)['merge_ready'])
    def test_old_sha_repo_policy_and_workflow_rejected(self):
        for field,value in [('binding_digest','0'*64),('producer','repository-author')]:self.rejected('BINDING_MISMATCH' if field=='binding_digest' else 'STALE_PROFILE',self.svc.observe,self.row.id,self.observation('ci',**{field:value}))
        data=self.observation('ci');data.value['profile']['workflow_digest']='0'*64;self.rejected('STALE_PROFILE',self.svc.observe,self.row.id,data)
        self.policy['profiles']['ci']['rules_digest']='0'*64;self.rejected('STALE_POLICY',self.svc.evaluate,self.row.id)
    def test_expired_report_intelligence_and_changed_snapshot_rejected(self):
        data=self.observation('sca');data.value['intelligence'][0]['expires']=self.clock;self.rejected('STALE_INTELLIGENCE',self.svc.observe,self.row.id,data)
        data=self.observation('sca');data.value['intelligence'][1]['digest']='0'*64;self.rejected('INVALID_REPORT',self.svc.observe,self.row.id,data)
        self.seed();self.clock+=1801;self.assertFalse(self.svc.evaluate(self.row.id)['merge_ready'])
    def test_self_approval_alias_admin_and_unknown_reviewer_rejected(self):
        for actor,code in [(1,'SELF_APPROVAL'),(6,'SELF_APPROVAL'),(7,'FORBIDDEN'),(2,'FORBIDDEN')]:self.rejected(code,self.svc.approve,actor,self.row.id,self.row.version,'denied',self.clock+100)
    def test_stale_approval_and_critical_two_domains(self):
        self.binding['critical']=True;self.row=self.svc.register(self.binding);self.seed();self.assertFalse(self.svc.evaluate(self.row.id)['merge_ready'])
        self.svc.approve(4,self.row.id,self.row.version,'Security review',self.clock+100);self.assertTrue(self.svc.evaluate(self.row.id)['merge_ready'])
        self.clock+=101;self.assertFalse(self.svc.evaluate(self.row.id)['merge_ready'])
    def test_distinct_people_required_for_two_domains(self):
        self.policy['repositories']['11']['reviewers']['4']['person']='code-reviewer';self.binding['policy_digest']=sha(self.policy);self.binding['critical']=True;self.row=self.svc.register(self.binding);self.seed()
        self.svc.approve(4,self.row.id,self.row.version,'second account same person',self.clock+100);self.assertFalse(self.svc.evaluate(self.row.id)['merge_ready'])
    def test_new_candidate_invalidates_approvals_reports_and_request(self):
        self.seed();old=self.row;self.binding['head_sha']='e'*40;self.row=self.svc.register(self.binding)
        self.assertIn('APPROVAL_REQUIRED',self.svc.evaluate(self.row.id)['reasons']);self.rejected('STALE_CANDIDATE',self.svc.evaluate,old.id)
    def test_return_to_old_sha_does_not_revive_old_approval_or_nonce(self):
        self.seed();old=self.row;nonce=self.svc.issue(self.request().id)
        self.binding['head_sha']='e'*40;self.row=self.svc.register(self.binding)
        self.binding['head_sha']='b'*40;self.row=self.svc.register(self.binding)
        self.assertNotEqual(self.row.id,old.id);self.assertGreater(self.row.binding['generation'],old.binding['generation'])
        self.assertIn('APPROVAL_REQUIRED',self.svc.evaluate(self.row.id)['reasons']);self.rejected('STALE_CANDIDATE',self.svc.execute,nonce);self.assertEqual(self.adapter.calls,0)

    def test_unresolved_items_follow_candidate_changes(self):
        self.svc.open_item(2,self.row.id,self.row.version,'Must remain unresolved across commits')
        self.binding['head_sha']='e'*40;self.row=self.svc.register(self.binding);self.seed()
        self.assertIn('UNRESOLVED_ITEMS',self.svc.evaluate(self.row.id)['reasons'])
    def test_reviewer_acl_revocation_invalidates_old_approval(self):
        self.seed();self.login(3);self.svc.approve(3,self.row.id,self.row.version,'Bound to actual synthetic grant',self.clock+1800,grant_id='grant-3')
        self.assertTrue(self.svc.evaluate(self.row.id)['merge_ready']);nonce=self.svc.issue(self.request().id)
        self.revoked.add(3);self.assertFalse(self.svc.evaluate(self.row.id)['merge_ready']);self.rejected('MERGE_NOT_CONFIRMED',self.svc.execute,nonce);self.assertEqual(self.adapter.calls,0)

    def test_issue_resolution_author_and_cross_candidate_denied(self):
        self.seed();item=self.svc.open_item(2,self.row.id,self.row.version,'A blocking review item');self.assertFalse(self.svc.evaluate(self.row.id)['merge_ready'])
        self.rejected('SELF_APPROVAL',self.svc.resolve,1,self.row.id,item.id,self.row.version,'self close')
        self.rejected('NOT_FOUND',self.svc.resolve,3,self.row.id,'other-item',self.row.version,'cross object')
        self.svc.resolve(3,self.row.id,item.id,self.row.version,'Verified resolution');self.assertTrue(self.svc.evaluate(self.row.id)['merge_ready'])
    def test_exact_exception_two_roles_expiry_and_no_true_secret_waiver(self):
        self.seed();finding=self.finding();self.svc.observe(self.row.id,self.observation('sast',task_id='sast-block',verdict='block',findings=[finding]));key={k:finding[k] for k in ['kind','rule_id','fingerprint']}
        case=self.svc.propose_exception(5,self.row.id,self.row.version,key,'Proven fixed false positive',self.clock+100,'b'*64);self.assertFalse(self.svc.evaluate(self.row.id)['merge_ready'])
        self.svc.approve_exception(4,self.row.id,case.id,self.row.version);self.assertTrue(self.svc.evaluate(self.row.id)['merge_ready']);self.clock+=101;self.assertFalse(self.svc.evaluate(self.row.id)['merge_ready'])
        self.clock=1000;finding=self.finding('secret',True);self.svc.observe(self.row.id,self.observation('secret',task_id='real-secret',verdict='block',findings=[finding]));self.rejected('NON_WAIVABLE',self.svc.propose_exception,5,self.row.id,self.row.version,{k:finding[k] for k in ['kind','rule_id','fingerprint']},'deny',1100,'b'*64)
    def test_exception_requires_reapproval_after_report_replacement(self):
        self.seed()
        finding = self.finding()
        self.svc.observe(self.row.id, self.observation('sast', task_id='sast-original', verdict='block', findings=[finding]))
        key = {field: finding[field] for field in ('kind', 'rule_id', 'fingerprint')}
        case = self.svc.propose_exception(5, self.row.id, self.row.version, key, 'Reviewed report', 1100, 'b' * 64)
        pending = self.svc.propose_exception(5, self.row.id, self.row.version, key, 'Pending review', 1100, 'c' * 64)
        self.svc.approve_exception(4, self.row.id, case.id, self.row.version)
        self.assertTrue(self.svc.evaluate(self.row.id)['merge_ready'])

        self.svc.observe(self.row.id, self.observation('sast', task_id='sast-replacement', verdict='block', findings=[finding]))
        self.assertIn('sast:BLOCKING_FINDING', self.svc.evaluate(self.row.id)['reasons'])
        self.rejected('STALE_EXCEPTION_EVIDENCE', self.svc.approve_exception, 4, self.row.id, pending.id, self.row.version)

    def test_confirmed_findings_block_even_with_an_approved_exception(self):
        self.seed()
        for report_kind, finding_kind in [('secret', 'secret'), ('sca', 'malicious_package')]:
            with self.subTest(finding_kind=finding_kind):
                finding = self.finding(finding_kind)
                self.svc.observe(self.row.id, self.observation(report_kind, task_id='unconfirmed', verdict='block', findings=[finding]))
                key = {field: finding[field] for field in ('kind', 'rule_id', 'fingerprint')}
                case = self.svc.propose_exception(5, self.row.id, self.row.version, key, 'Reviewed possible false positive', 1100, 'b' * 64)
                self.svc.approve_exception(4, self.row.id, case.id, self.row.version)
                confirmed = {**finding, 'confirmed': True}
                self.svc.observe(self.row.id, self.observation(report_kind, task_id='confirmed', verdict='block', findings=[confirmed]))
                result = self.svc.evaluate(self.row.id)
                self.assertIn(report_kind + ':NON_WAIVABLE', result['reasons'])
                self.assertFalse(result['evidence_ready'])

    def test_exception_wildcard_wrong_rule_and_wrong_person_rejected(self):
        self.seed();finding=self.finding();self.svc.observe(self.row.id,self.observation('sast',task_id='sast-block',verdict='block',findings=[finding]));key={k:finding[k] for k in ['kind','rule_id','fingerprint']}
        self.rejected('BAD_REQUEST',self.svc.propose_exception,5,self.row.id,self.row.version,key|{'rule_id':'*'},'deny',1100,'b'*64)
        self.rejected('NOT_FOUND',self.svc.propose_exception,5,self.row.id,self.row.version,key|{'rule_id':'other'},'deny',1100,'b'*64)
        case=self.svc.propose_exception(5,self.row.id,self.row.version,key,'bounded proof',1100,'b'*64);self.rejected('FORBIDDEN',self.svc.approve_exception,3,self.row.id,case.id,self.row.version)
    def test_exception_revocation_invalidates_issued_authorization(self):
        self.seed();finding=self.finding();self.svc.observe(self.row.id,self.observation('sast',task_id='sast-block',verdict='block',findings=[finding]));key={k:finding[k] for k in ['kind','rule_id','fingerprint']}
        case=self.svc.propose_exception(5,self.row.id,self.row.version,key,'Bounded false-positive proof',self.clock+100,'b'*64);self.svc.approve_exception(4,self.row.id,case.id,self.row.version)
        nonce=self.svc.issue(self.request().id);self.svc.revoke_exception(4,self.row.id,case.id,self.row.version,'Evidence corrected');self.rejected('MERGE_NOT_CONFIRMED',self.svc.execute,nonce);self.assertEqual(self.adapter.calls,0)
    def test_low_risk_warning_is_distinct_from_blocking_finding(self):
        self.seed();finding=self.finding()|{'severity':'low','blocking':False};self.svc.observe(self.row.id,self.observation('sast',task_id='sast-warning',findings=[finding]));self.assertTrue(self.svc.evaluate(self.row.id)['merge_ready'])
    def test_missing_or_fake_intelligence_not_skipped_for_no_dependencies(self):
        self.rejected('INTELLIGENCE_UNAVAILABLE',self.svc.observe,self.row.id,self.observation('sca',intelligence=[]))
    def test_changed_candidate_parent_tree_and_old_ref_rejected(self):
        for patch in [{'parents':['f'*40]},{'target_ref':'refs/heads/other'},{'head_ref':'refs/heads/main'}]:self.rejected('INVALID_CANDIDATE',self.svc.register,self.binding|patch)
    def test_incomplete_json_fields_and_duplicate_keys_rejected(self):
        self.login(3);path='/repositories/11/pulls/1/gate/approvals'
        good = {'expected_candidate': self.row.id, 'version': self.row.version, 'reason': 'review', 'expires': 1100}
        for omitted in ('expected_candidate', 'expires'):
            self.assertEqual(self.http(path, 'POST', {key: value for key, value in good.items() if key != omitted}).status_code, 400)
        duplicate = json.dumps(good)[:-1] + ', "version": 1}'
        response=self.client.post(PREFIX+path,data=duplicate,content_type='application/json',headers={'Origin':'https://integration.example','X-CSRF-Token':'csrf'},base_url='https://integration.example');self.assertEqual(response.status_code,400)

    def test_one_use_authorization_and_expiry(self):
        self.seed();request=self.request();nonce=self.svc.issue(request.id);proof=self.svc.execute(nonce);self.assertEqual(proof['new_oid'],self.binding['candidate_oid']);self.assertEqual(request.state,'merged');self.rejected('PERMIT_REPLAY',self.svc.execute,nonce)
        self.assertFalse(self.http('/merge-requests/' + request.id).json['platform_merged'])
    def test_expired_nonce_burned_no_retry(self):
        self.seed();nonce=self.svc.issue(self.request().id);self.clock+=61;self.rejected('MERGE_NOT_CONFIRMED',self.svc.execute,nonce);self.rejected('PERMIT_REPLAY',self.svc.execute,nonce);self.assertEqual(self.adapter.calls,0)
    def test_unconfirmed_result_after_final_check_requires_reconciliation(self):
        self.seed()
        request = self.request()
        nonce = self.svc.issue(request.id)

        def no_result(binding, final_check):
            final_check()
            raise TimeoutError('fixture lost the result after authorization')

        self.adapter.commit = no_result
        self.rejected('MERGE_NOT_CONFIRMED', self.svc.execute, nonce)
        self.assertEqual(request.state, 'unknown')
        self.assertEqual(request.error, 'EXECUTION_UNKNOWN')
        self.assertFalse(self.http('/merge-requests/' + request.id).json['platform_merged'])
        self.rejected('PERMIT_REPLAY', self.svc.execute, nonce)

    def test_review_revoke_between_authorization_and_update(self):
        self.seed();nonce=self.svc.issue(self.request().id);self.svc.revoke(3,self.row.id,self.row.version);self.rejected('MERGE_NOT_CONFIRMED',self.svc.execute,nonce);self.assertEqual(self.adapter.calls,0)
    def test_expiry_rechecked_while_native_locks_held(self):
        self.seed();nonce=self.svc.issue(self.request().id);self.adapter.before=lambda:setattr(self,'clock',self.clock+61);self.rejected('MERGE_NOT_CONFIRMED',self.svc.execute,nonce);self.assertEqual(self.adapter.calls,0)
    def test_idempotency_conflict_no_raw_permit_in_http_response(self):
        first=self.request();self.assertEqual(self.request().id,first.id)
        self.login(2);response=self.http('/repositories/11/pulls/1/merge-requests','POST',{'expected_candidate':self.row.id,'expected_head':self.binding['head_sha'],'expected_base':self.binding['base_sha']},{'Idempotency-Key':'http-fixture-key-123456'})
        self.assertEqual(response.status_code,202);self.assertFalse(response.json['merged']);self.assertNotIn('nonce',response.json)
    def test_http_auth_acl_csrf_injection_and_outage(self):
        path='/repositories/11/pulls/1/gate/approvals';data={'expected_candidate':self.row.id,'version':self.row.version,'reason':'test','expires':1100}
        self.login(3)
        for headers,code in [({'X-CSRF-Token':''},403),({'Origin':'https://evil.invalid'},403),({'X-User-ID':'3'},400)]:self.assertEqual(self.http(path,'POST',data,headers).status_code,code)
        self.allow=False;self.assertEqual(self.http('/repositories/11/pulls/1/gate').status_code,404);self.allow=True
        self.online=False;self.assertEqual(self.http('/repositories/11/pulls/1/gate').status_code,503)
    def test_http_role_field_and_public_evidence_permit_endpoints_absent(self):
        self.login(7);path='/repositories/11/pulls/1/gate/approvals';data={'expected_candidate':self.row.id,'version':self.row.version,'reason':'admin bypass','expires':1100}
        self.assertEqual(self.http(path,'POST',data).status_code,403);self.assertEqual(self.http(path,'POST',data|{'role':'code'}).status_code,400)
        for path in ['/gate/evidence','/gate/permits','/gate/execute']:self.assertEqual(self.http(path,'POST',{}).status_code,404)
    def test_json_and_form_approvals_bind_to_the_displayed_candidate(self):
        self.login(3)
        path = '/repositories/11/pulls/1/gate/approvals'
        ui = '/gate/ui/11/1'
        displayed = self.http('/repositories/11/pulls/1/gate').json
        expected = displayed['candidate']
        self.assertIn(f'name="expected_candidate" value="{expected}"'.encode(), self.http(ui).data)
        self.row = self.svc.register(self.binding | {'artifact_digest': 'f' * 64})
        self.assertEqual(displayed['version'], self.row.version)
        body = {'expected_candidate': expected, 'version': displayed['version'], 'reason': 'Reviewed candidate', 'expires': 1100}
        self.assertEqual(self.http(path, 'POST', body).status_code, 409)

        from flask import g
        g.pop('c03_identity', None)
        response = self.client.post(
            PREFIX + ui,
            data={**body, 'csrf': 'csrf', 'command': 'approve'},
            headers={'Origin': 'https://integration.example'},
            base_url='https://integration.example',
        )
        self.assertEqual(response.status_code, 409)
        db.session.rollback()
        self.assertEqual(db.session.query(Approval).count(), 0)
        self.assertEqual(self.http(path, 'POST', {**body, 'expected_candidate': self.row.id}).status_code, 202)

    def test_html_escape_and_version_conflict(self):
        self.svc.open_item(2,self.row.id,self.row.version,'<script>alert(1)</script>');page=self.http('/gate/ui/11/1');self.assertEqual(page.status_code,200);self.assertIn(b'&lt;script&gt;',page.data);self.assertNotIn(b'<script>',page.data)
        self.rejected('VERSION_CONFLICT',self.svc.approve,3,self.row.id,0,'stale version',1100)
    def test_audit_and_evidence_digest_tampering_rejected(self):
        self.seed();evidence=db.session.get(Evidence,self.row.active_evidence['ci']);evidence.digest='0'*64;db.session.commit();self.assertFalse(self.svc.evaluate(self.row.id)['merge_ready'])
        event=db.session.scalar(select(Audit).where(Audit.candidate==self.row.id));event.action='tampered';db.session.commit();self.rejected('AUDIT_UNAVAILABLE',self.svc.evaluate,self.row.id)
    def test_one_report_cannot_cover_another_required_kind(self):
        self.seed()
        self.row.active_evidence = {**self.row.active_evidence, 'sca': self.row.active_evidence['sast']}
        db.session.commit()
        self.assertIn('sca:REPORT_INTEGRITY', self.svc.evaluate(self.row.id)['reasons'])

    def c04_fixture(self):
        from c04.ledger import Task,Report,Completion,Worker
        from c04.controller import RuntimeProof
        class DaemonDouble:
            def _inventory(self):return []
        native={'instance_id':'test-gitea','repository_id':11,'pr_number':None,'head_sha':self.binding['head_sha'],'base_sha':None,'candidate_tree_oid':self.binding['candidate_tree_oid'],'policy_digest':'a'*64}
        runtime={'job_id':'actions-fixture','container_id':'f'*64,'binding_digest':sha(native)}
        task=Task(id='native-fixture-task',semantic='native-fixture-task',repository_id=11,binding=native,plan={'input_digest':'e'*64},runtime=runtime,kind='ci',profile='fixture',status='succeeded',worker='native-worker',report_id='native-fixture-report',created=1000,deadline=2000,available=1000)
        content={'binding':native,'runtime':runtime,'input_digest':'e'*64,'execution':'succeeded','cleanup':'confirmed','coverage':'partial','verdict':'unknown'}
        report=Report(id='native-fixture-report',task_id=task.id,repository_id=11,worker=task.worker,lease={},digest=sha(content),content=content,expires=2000,retain_until=3000)
        db.session.add_all([Worker(id=task.worker,fingerprint='d'*64,profiles=['fixture']),task,report,Completion(task_id=task.id,lease={},report_digest=report.digest)]);db.session.commit()
        proof=RuntimeProof(self.app.extensions['c04'],task.id,{});proof.receipt=runtime;proof.cleanup={'status':'clean','residue':False};proof.observed={'environment_id':'synthetic-env','job_id':runtime['job_id'],'name':'fixed-synthetic'};proof.controller=DaemonDouble()
        return task,report,proof
    def test_c04_native_binding_is_preserved_unassigned_not_promoted(self):
        from c08.c04_observer import collect_unassigned
        task,report,proof=self.c04_fixture();observation=collect_unassigned(self.svc,report.id,proof)
        self.assertIsNone(observation.candidate);self.assertEqual(observation.binding,task.binding);self.assertIsNone(observation.binding['pr_number']);self.assertEqual(db.session.query(Evidence).count(),0);self.assertEqual(db.session.query(Permit).count(),0)
    def test_c04_daemon_residue_and_missing_completion_reject(self):
        from c08.c04_observer import collect_unassigned
        from c04.ledger import Completion
        task,report,proof=self.c04_fixture();proof.controller._inventory=lambda:['residue'];proof.controller._inspect=lambda _: {'Id':task.runtime['container_id'],'Name':'/fixed-synthetic'}
        self.rejected('CLEANUP_UNCONFIRMED',collect_unassigned,self.svc,report.id,proof)
        db.session.delete(db.session.get(Completion,task.id));db.session.commit();self.rejected('CONTROL_PLANE_PROOF_REQUIRED',collect_unassigned,self.svc,report.id,proof)

    def test_c04_worker_dict_cannot_become_control_proof(self):
        from c08.c04_observer import collect
        self.rejected('CONTROL_PLANE_PROOF_REQUIRED',collect,self.svc,self.row.id,'forged-report',{'job_id':'fake','cleanup':'confirmed'})

if __name__=='__main__':unittest.main()
