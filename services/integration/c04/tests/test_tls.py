"""Real TLS client-certificate verification; Gitea and database remain fixture doubles."""
import threading
from pathlib import Path
import requests
from c03.app import db
from c04.app import server
from c04.ledger import Worker
from test_ledger import Fixture
from certificates import certificates


class MTLS(Fixture):
    def setUp(self):
        super().setUp();self.certs=certificates(Path(self.tmp.name)/'tls')
        db.session.get(Worker,'worker-one').fingerprint=self.certs['worker']['fingerprint'];db.session.commit()
        self.server=server(self.worker_app,0,self.certs['server']['cert'],self.certs['server']['key'],self.certs['ca'])
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.url='https://127.0.0.1:'+str(self.server.server_port)+'/internal/v1/tasks/claim'
        self.browser=requests.Session();self.browser.trust_env=False;self.browser.verify=self.certs['ca']

    def tearDown(self):
        self.browser.close();self.server.shutdown();self.server.server_close();self.thread.join();super().tearDown()

    def test_no_certificate_refused_at_tls(self):
        with self.assertRaises(requests.exceptions.SSLError):self.browser.post(self.url,json={},timeout=5)

    def test_unknown_valid_certificate_is_not_worker_identity(self):
        self.browser.cert=(self.certs['other']['cert'],self.certs['other']['key'])
        self.assertEqual(self.browser.post(self.url,json={},timeout=5).status_code,401)

    def test_verified_certificate_claims_own_assignment(self):
        self.submit();self.browser.cert=(self.certs['worker']['cert'],self.certs['worker']['key'])
        r=self.browser.post(self.url,json={},timeout=5);self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['lease']['worker_id'],'worker-one')

    def test_revoked_certificate_refused_after_tls(self):
        db.session.get(Worker,'worker-one').revoked=True;db.session.commit()
        self.browser.cert=(self.certs['worker']['cert'],self.certs['worker']['key'])
        self.assertEqual(self.browser.post(self.url,json={},timeout=5).status_code,401)
