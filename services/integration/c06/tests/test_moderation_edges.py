"""Benign text and temporary SQLite cases, never real moderation decisions."""
from support import fixture
from c03.app import db,Grant
from c09.service import Report,Case
Base=fixture('c09','test_service.py')
class ModerationEdges(Base):
    def test_sql_shell_path_and_html_are_data_in_restricted_case(self):
        text="' OR 1=1 -- $(printf harmless) ../../other <svg onload=alert(1)>"
        report=self.submit(payload=self.payload()|{'description':text});self.login(3)
        response=self.http('/abuse/ui/cases/'+report.case_id)
        self.assertEqual(response.status_code,200);self.assertIn(b'&lt;svg',response.data);self.assertNotIn(b'<svg onload',response.data)
        self.assertEqual(db.session.query(Case).count(),1);self.assertEqual(db.session.query(Report).count(),1)
    def test_unpaired_surrogate_text_is_400_not_storage_failure(self):
        response=self.http('/abuse/reports','POST',self.payload()|{'description':'\ud800'},{'Idempotency-Key':'c06-surrogate-key'})
        self.assertEqual(response.status_code,400);self.assertEqual(db.session.query(Report).count(),0)
    def test_other_reporter_cannot_read_ticket_or_html(self):
        row=self.submit();self.login(1)
        self.assertEqual(self.http('/abuse/reports/'+row.id).status_code,404)
        self.assertEqual(self.http('/abuse/ui/reports/'+row.id).status_code,404)
    def test_minimal_reporter_status_survives_repo_revocation_but_not_identity_failure(self):
        row=self.submit();self.assertEqual(self.http('/abuse/reports/'+row.id).status_code,200)
        self.allow=False;reply=self.http('/abuse/reports/'+row.id);self.assertEqual(reply.status_code,200);self.assertEqual(set(reply.json),{'id','status','created_at'})
        self.allow=True;self.online=False;self.assertEqual(self.http('/abuse/reports/'+row.id).status_code,503)
    def test_csrf_and_forged_identity_do_not_create_reports(self):
        for headers,status in [({'X-CSRF-Token':''},403),({'Origin':'https://other.invalid'},403),({'X-User-ID':'3'},400)]:
            self.assertEqual(self.http('/abuse/reports','POST',self.payload(),headers|{'Idempotency-Key':'c06-csrf-fixture'}).status_code,status)
        self.assertEqual(db.session.query(Report).count(),0)
    def test_user_cannot_self_assign_role_or_fetch_remote_attachment(self):
        for extra in [{'role':'A'},{'attachment_url':'http://169.254.169.254/'},{'command':'printf harmless'}]:
            self.assertEqual(self.http('/abuse/reports','POST',self.payload()|extra,{'Idempotency-Key':'c06-extra-fields'}).status_code,400)
    def test_deduplicated_report_still_checks_current_permission(self):
        row=self.submit();self.allow=False
        self.assertEqual(self.http('/abuse/reports','POST',self.payload(),{'Idempotency-Key':'fixture-key-123456'}).status_code,404)
        self.assertEqual(db.session.query(Report).count(),1)
    def test_unknown_case_cannot_be_decided_by_reporter(self):
        response=self.http('/moderation/cases/unknown/decisions','POST',{'version':0,'phase':'approve','action':'restrict','reason':'Synthetic forged decision','evidence_digest':'a'*64,'expires':1100})
        self.assertIn(response.status_code,[403,404]);self.assertEqual(db.session.query(Case).count(),0)
