"""Synthetic mTLS/ACL/clock/daemon fixtures; no scanner or CI execution."""
import copy,json,hmac,hashlib
from unittest.mock import patch
from flask import g
from support import fixture
from c03.app import db,Grant,PREFIX
from c04.ledger import Report,Task,Worker,strict_json,private_bytes
from luojia_gitea.client import GiteaError
Base=fixture('c04','test_ledger.py')
class PlatformEdges(Base):
    def http(self,*args,**kwargs):g.pop('c03_identity',None);return super().http(*args,**kwargs)
    def test_valid_utf8_and_finite_json_remain_accepted(self):
        self.assertEqual(strict_json(b'{"value":1.25,"text":"\\ud83d\\ude00"}'),{'value':1.25,'text':'😀'})
    def test_database_outage_uses_safe_503(self):
        from sqlalchemy.exc import OperationalError
        with patch.object(db.session,'get',side_effect=OperationalError('synthetic-statement',{},Exception('private-db-diagnostic'))):
            response=self.http('/tasks/unknown')
        self.assertEqual(response.status_code,503);self.assertEqual(response.json['error']['code'],'STORAGE_UNAVAILABLE');self.assertNotIn(b'private-db-diagnostic',response.data)
    def test_signed_overflow_json_is_rejected_before_task_creation(self):
        raw=json.dumps({'repository':{'id':11},'ref':'refs/heads/main','before':'0'*40,'after':self.head}).encode()[:-1]+b',"size":1e999}'
        headers,raw=self.event(raw=raw);r=self.events.test_client().post(PREFIX+'/webhooks/gitea',data=raw,headers=headers,base_url='https://integration.example')
        self.assertEqual(r.status_code,400);self.assertEqual(db.session.query(Task).count(),0)
    def test_escaped_unpaired_surrogate_is_bad_request(self):
        self.rejected('BAD_REQUEST',strict_json,b'{"description":"\\ud800"}')
    def test_nul_in_nested_values_and_keys_is_bad_request(self):
        for raw in [b'{"description":"\\u0000"}',b'{"nested":[{"\\u0000":"text"}]}']:
            self.rejected('BAD_REQUEST',strict_json,raw)
        self.assertEqual(strict_json(b'{"text":"\\\\u0000"}'),{'text':r'\u0000'})
    def test_old_grant_instance_cannot_read_cached_task(self):
        task=self.submit();self.assertEqual(self.http('/tasks/'+task.id).status_code,200)
        grant=db.session.get(Grant,'fixture-grant');grant.instance_digest='0'*64;db.session.commit()
        self.assertEqual(self.http('/tasks/'+task.id).status_code,401)
    def test_repository_revocation_and_outage_refuse_historical_report(self):
        task,lease,runtime=self.running();report,_=self.ledger.result('e'*64,task.id,lease,self.report(task,runtime))
        self.assertEqual(self.http('/security/reports/'+report.id).status_code,200)
        self.allow=False;self.assertEqual(self.http('/security/reports/'+report.id).status_code,404)
        self.allow=True;self.online=False;self.assertEqual(self.http('/security/reports/'+report.id).status_code,503)
    def test_cleanup_failure_cannot_be_relabelled_as_success(self):
        task,lease,runtime=self.running(cleanup='failed');payload=self.report(task,runtime)
        self.rejected('BINDING_MISMATCH',self.ledger.result,'e'*64,task.id,lease,payload)
        self.assertEqual(db.session.query(Report).count(),0)
    def test_wrong_environment_receipt_cannot_use_original_completion(self):
        task,lease,runtime=self.running();payload=copy.deepcopy(self.report(task,runtime));payload['runtime']['container_id']='foreign-container'
        self.rejected('BINDING_MISMATCH',self.ledger.result,'e'*64,task.id,lease,payload)
    def test_revoked_worker_cannot_replay_previously_valid_result(self):
        task,lease,runtime=self.running();payload=self.report(task,runtime);self.ledger.result('e'*64,task.id,lease,payload)
        db.session.get(Worker,'worker-one').revoked=True;db.session.commit()
        self.rejected('WORKER_UNAUTHENTICATED',self.ledger.result,'e'*64,task.id,lease,payload)
    def test_cookie_and_forged_peer_header_do_not_authenticate_worker(self):
        client=self.worker_app.test_client()
        r=client.post('/internal/v1/tasks/claim',json={},headers={'X-Verified-Peer':'e'*64},base_url='https://integration.example');self.assertEqual(r.status_code,401)
        client.set_cookie('session','synthetic-cookie');r=client.post('/internal/v1/tasks/claim',json={},base_url='https://integration.example');self.assertEqual(r.status_code,401)
    def test_body_limit_rejects_before_any_enqueue(self):
        r=self.http('/scan/tasks','POST',self.payload()|{'padding':'x'*9000});self.assertEqual(r.status_code,413);self.assertEqual(db.session.query(Task).count(),0)
    def test_bad_profile_and_internal_url_are_never_executed(self):
        with patch('subprocess.run',side_effect=AssertionError('HTTP intake cannot execute commands')):
            r=self.http('/scan/tasks','POST',self.payload()|{'url':'http://169.254.169.254/'});self.assertEqual(r.status_code,422)
            r=self.http('/scan/tasks','POST',self.payload()|{'tool_profile':'../unknown'});self.assertEqual(r.status_code,400)
    def test_webhook_replay_requires_original_signature(self):
        headers,raw=self.event();first=self.ledger.receive(headers,raw)[0];again,duplicate=self.ledger.receive(headers,raw)
        self.assertTrue(duplicate);self.assertEqual(first.id,again.id)
        self.rejected('INVALID_SIGNATURE',self.ledger.receive,headers|{'X-Gitea-Signature':'0'*64},raw)
    def test_private_input_symlink_and_traversal_are_refused(self):
        from pathlib import Path
        p=Path(self.tmp.name);(p/'private').write_bytes(b'harmless');(p/'link').symlink_to(p/'private')
        self.rejected('NOT_CONFIGURED',private_bytes,p/'link');self.rejected('NOT_CONFIGURED',private_bytes,p/'sub/../private')
