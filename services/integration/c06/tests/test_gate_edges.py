"""Cross-service candidate/report boundaries with labelled synthetic evidence."""
from support import fixture
from c03.app import db
from c08.models import Approval,Permit,Item
from c03.app import PREFIX
Base=fixture('c08','test_gate.py')
class GateEdges(Base):
    def test_gate_form_nul_does_not_create_review_item(self):
        self.login(2)
        response=self.client.post(PREFIX+'/gate/ui/11/1',data={'csrf':'csrf','command':'item','expected_candidate':self.row.id,'version':'0','text':'before\x00after'},headers={'Origin':'https://integration.example'},base_url='https://integration.example')
        self.assertEqual(response.status_code,400);self.assertEqual(db.session.query(Item).count(),0)
    def test_html_and_json_approval_use_identical_candidate_boundary(self):
        self.login(3);old=self.row;self.svc.register(self.binding|{'head_sha':'e'*40,'candidate_oid':'f'*40})
        response=self.http('/repositories/11/pulls/1/gate/approvals','POST',{'expected_candidate':old.id,'version':0,'reason':'Stale synthetic review','expires':1100})
        self.assertEqual(response.status_code,409);self.assertEqual(db.session.query(Approval).count(),0)
    def test_repository_acl_revocation_hides_old_candidate_and_merge_request(self):
        request=self.request();self.assertEqual(self.http('/merge-requests/'+request.id).status_code,200)
        self.allow=False;self.assertEqual(self.http('/merge-requests/'+request.id).status_code,404)
        self.assertEqual(self.http('/repositories/11/pulls/1/gate').status_code,404)
    def test_caller_status_or_runtime_claim_cannot_become_evidence(self):
        for fake in [{'context':'luojia/security','state':'success'},{'job_id':'client-job','container_id':'client-container','cleanup':'confirmed'}]:
            self.rejected('CONTROL_PLANE_PROOF_REQUIRED',self.svc.observe,self.row.id,fake)
        self.assertFalse(self.svc.evaluate(self.row.id)['evidence_ready']);self.assertEqual(db.session.query(Permit).count(),0)
    def test_default_no_adapter_never_issues_despite_synthetic_success(self):
        self.seed();self.app.config.pop('C08_ATOMIC_ADAPTER');state=self.svc.evaluate(self.row.id)
        self.assertFalse(state['merge_ready']);self.assertIn('ATOMIC_PLATFORM_CONTROL_UNAVAILABLE',state['reasons'])
        self.rejected('GATE_CLOSED',self.svc.issue,self.request().id);self.assertEqual(db.session.query(Permit).count(),0)
