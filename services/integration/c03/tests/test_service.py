"""Synthetic OAuth HTTPS provider and real Authlib/SQLAlchemy/Flask-Session integration."""
import base64
from datetime import datetime, timedelta, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import ssl
import tempfile
import threading
import unittest
from urllib.parse import parse_qs, urlencode, urlsplit
from unittest.mock import patch
from requests.exceptions import ConnectionError

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
import ipaddress
from cryptography.fernet import Fernet
from sqlalchemy import select

from c03.app import Attempt, Grant, PREFIX, SCOPES, create_app, db, require_repository
from luojia_gitea.client import GiteaError


class Provider:
    def __init__(self, folder):
        self.codes, self.tokens = {}, {}
        self.user_status, self.repo_status, self.token_status = 200, 200, 200
        self.user_id, self.repo_id, self.scope = 7, 11, SCOPES
        self.include_scope = True
        self.permissions = {'pull': True, 'push': False, 'admin': False}
        self.calls = []
        provider = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, status, value):
                raw = json.dumps(value).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_POST(self):
                body = parse_qs(self.rfile.read(int(self.headers['Content-Length'])).decode())
                provider.calls.append(('POST', self.path))
                code = body.get('code', [''])[0]
                challenge = provider.codes.pop(code, None)
                verifier = body.get('code_verifier', [''])[0]
                actual = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
                valid = (challenge == actual and body.get('client_id') == ['fixture-client']
                         and body.get('client_secret') == ['fixture-client-secret']
                         and body.get('redirect_uri') == ['https://integration.example' + PREFIX + '/auth/callback'])
                if not valid or provider.token_status != 200:
                    self.reply(400, {'error': 'invalid_grant'})
                    return
                token = secrets.token_hex(32)
                provider.tokens[token] = True
                payload={'access_token':token,'token_type':'bearer','expires_in':3600,'refresh_token':'never-stored'}
                if provider.include_scope: payload['scope']=provider.scope
                self.reply(200,payload)

            def do_GET(self):
                provider.calls.append(('GET', self.path))
                token = self.headers.get('Authorization', '').removeprefix('Bearer ')
                if not provider.tokens.get(token):
                    self.reply(401, {'message': 'revoked'})
                elif self.path == '/api/v1/user':
                    self.reply(provider.user_status, {'id': provider.user_id, 'login': 'fixture'})
                elif self.path.startswith('/api/v1/repositories/'):
                    self.reply(provider.repo_status, {'id': provider.repo_id, 'permissions': provider.permissions})
                else:
                    self.reply(404, {})

        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'C03 fixture')])
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(datetime.now(timezone.utc)-timedelta(minutes=1))
                .not_valid_after(datetime.now(timezone.utc)+timedelta(days=1))
                .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]),False)
                .add_extension(x509.BasicConstraints(ca=True, path_length=None),True).sign(key,hashes.SHA256()))
        cert_path, key_path = Path(folder)/'cert.pem', Path(folder)/'key.pem'
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        server = self.server = ThreadingHTTPServer(('127.0.0.1',0),Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert_path,key_path)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        self.origin = 'https://127.0.0.1:' + str(server.server_port)
        self.ca = str(cert_path)
        self.thread = threading.Thread(target=server.serve_forever,daemon=True)
        self.thread.start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.provider = Provider(self.tmp.name)
        self.config = dict(TESTING=True, SECRET_KEY=secrets.token_hex(32),
            SQLALCHEMY_DATABASE_URI='sqlite:///' + self.tmp.name + '/integration.db',
            C03_SESSION_DIR=self.tmp.name+'/sessions', C03_TOKEN_KEY=Fernet.generate_key(), C03_PUBLIC_ORIGIN='https://integration.example',
            C03_GITEA_ORIGIN=self.provider.origin, C03_CLIENT_ID='fixture-client',
            C03_CLIENT_SECRET='fixture-client-secret', C03_CA_FILE=self.provider.ca)
        self.app = create_app(self.config)
        self.app.test_cli_runner().invoke(args=['init-db'])
        self.client = self.app.test_client()

    def tearDown(self):
        self.provider.close()
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        self.tmp.cleanup()

    def get(self,path,**kw):
        return self.client.get(PREFIX+path,base_url='https://integration.example',**kw)

    def start(self):
        response = self.get('/auth/login')
        self.assertEqual(response.status_code,302)
        query = parse_qs(urlsplit(response.location).query)
        self.assertEqual(query['code_challenge_method'],['S256'])
        self.assertEqual(query['scope'],[SCOPES])
        self.assertEqual(query['redirect_uri'],['https://integration.example'+PREFIX+'/auth/callback'])
        code = secrets.token_hex(16)
        self.provider.codes[code] = query['code_challenge'][0]
        return query['state'][0], code

    def login(self):
        state,code = self.start()
        response = self.get('/auth/callback?'+urlencode(dict(state=state,code=code)))
        self.assertEqual(response.status_code,302,response.json)
        return response

    def post(self,path,csrf=None,origin='https://integration.example'):
        headers={'Origin':origin}
        if csrf is not None: headers['X-CSRF-Token']=csrf
        return self.client.post(PREFIX+path,base_url='https://integration.example',headers=headers)

    def test_complete_pkce_login_and_session(self):
        self.login()
        r=self.get('/session'); self.assertEqual(r.status_code,200); self.assertEqual(r.json['user_id'],7)
        self.assertNotIn('access_token',r.text)

    def test_cookie_flags_and_sid_rotation(self):
        state,code=self.start(); old=self.client.get_cookie('__Host-c03',domain='integration.example').value
        r=self.get('/auth/callback?'+urlencode(dict(state=state,code=code)))
        cookie=r.headers['Set-Cookie']
        for flag in ['Secure','HttpOnly','SameSite=Lax','Path=/']: self.assertIn(flag,cookie)
        self.assertNotEqual(old,self.client.get_cookie('__Host-c03',domain='integration.example').value)

    def test_encrypted_token_only_server_side(self):
        self.login()
        with self.app.app_context():
            grant=db.session.scalar(select(Grant)); token=next(iter(self.provider.tokens))
            self.assertNotIn(token.encode(),grant.token)
            self.assertEqual(self.app.extensions['c03_cipher'].decrypt(grant.token).decode(),token)
            raw=Path(self.tmp.name+'/integration.db').read_bytes()
            self.assertNotIn(token.encode(),raw); self.assertNotIn(b'never-stored',raw)

    def test_wrong_state_rejected_before_exchange(self):
        state,code=self.start()
        r=self.get('/auth/callback?'+urlencode(dict(state=state+'x',code=code)))
        self.assertEqual(r.status_code,400); self.assertEqual(self.provider.calls,[])

    def test_callback_without_browser_session(self):
        self.assertEqual(self.get('/auth/callback?state=x&code=x').status_code,400)

    def test_unicode_state_is_rejected_before_exchange(self):
        _,code=self.start()
        response=self.get('/auth/callback?'+urlencode(dict(state='错误状态',code=code)))
        self.assertEqual(response.status_code,400)
        self.assertEqual(response.json['error']['code'],'STATE_REJECTED')
        self.assertEqual(self.provider.calls,[])

    def test_code_and_state_replay(self):
        state,code=self.start(); path='/auth/callback?'+urlencode(dict(state=state,code=code))
        self.assertEqual(self.get(path).status_code,302)
        self.assertEqual(self.get(path).status_code,400)
        self.assertEqual(sum(m=='POST' for m,p in self.provider.calls),1)

    def test_expired_state(self):
        state,code=self.start()
        with self.app.app_context():
            row=db.session.scalar(select(Attempt)); row.expires=0; db.session.commit()
        self.assertEqual(self.get('/auth/callback?'+urlencode(dict(state=state,code=code))).status_code,400)

    def test_state_bound_to_browser(self):
        state,code=self.start()
        with self.client.session_transaction(base_url='https://integration.example') as s: s['binding']='other'
        self.assertEqual(self.get('/auth/callback?'+urlencode(dict(state=state,code=code))).status_code,400)

    def test_duplicate_callback_parameter(self):
        state,code=self.start()
        self.assertEqual(self.get('/auth/callback?state='+state+'&state='+state+'&code='+code).status_code,400)

    def test_wrong_callback_host(self):
        self.assertEqual(self.client.get(PREFIX+'/auth/callback',base_url='https://attacker.example').status_code,400)

    def test_no_open_redirect(self):
        self.assertEqual(self.get('/auth/login?next=https://attacker.example').status_code,400)

    def test_pkce_rejects_wrong_verifier(self):
        state,code=self.start(); self.provider.codes[code]='wrong-challenge'
        self.assertEqual(self.get('/auth/callback?'+urlencode(dict(state=state,code=code))).status_code,401)

    def test_oauth_denial(self):
        state,_=self.start()
        self.assertEqual(self.get('/auth/callback?'+urlencode(dict(state=state,error='access_denied'))).status_code,400)

    def test_omitted_scope_means_original_requested_scope(self):
        self.provider.include_scope=False
        self.login()
        self.assertEqual(self.get('/session').status_code,200)

    def test_broad_scope_rejected(self):
        self.provider.scope='all'; state,code=self.start()
        self.assertEqual(self.get('/auth/callback?'+urlencode(dict(state=state,code=code))).status_code,401)

    def test_anonymous_and_forged_identity(self):
        self.assertEqual(self.get('/session').status_code,401)
        self.assertEqual(self.get('/session',headers={'X-User-ID':'7'}).status_code,400)

    def test_forwarded_host_cannot_change_callback(self):
        r=self.get('/auth/login',headers={'Forwarded':'host=attacker.example;proto=http','X-Forwarded-Host':'attacker.example'})
        self.assertEqual(parse_qs(urlsplit(r.location).query)['redirect_uri'],['https://integration.example'+PREFIX+'/auth/callback'])

    def test_revalidate_user_every_request(self):
        self.login(); self.get('/session'); self.get('/session')
        self.assertEqual(sum(p=='/api/v1/user' for m,p in self.provider.calls),3)

    def test_same_token_revoked(self):
        self.login(); self.provider.tokens[next(iter(self.provider.tokens))]=False
        self.assertEqual(self.get('/session').status_code,401)
        with self.app.app_context(): self.assertEqual(db.session.query(Grant).count(),0)

    def test_wrong_principal_rejected(self):
        self.login(); self.provider.user_id=8
        self.assertEqual(self.get('/session').status_code,401)

    def test_expired_grant(self):
        self.login()
        with self.app.app_context():
            grant=db.session.scalar(select(Grant)); grant.expires=0; db.session.commit()
        self.assertEqual(self.get('/session').status_code,401)

    def test_repository_allowed_then_revoked(self):
        self.login(); self.assertEqual(self.get('/repositories/11/access').status_code,200)
        self.provider.repo_status=404
        self.assertEqual(self.get('/repositories/11/access').status_code,404)

    def test_cross_repository_id_binding(self):
        self.login(); self.assertEqual(self.get('/repositories/12/access').status_code,404)

    def test_missing_permissions_fail_closed(self):
        self.login(); self.provider.permissions={}
        self.assertEqual(self.get('/repositories/11/access').status_code,404)

    def test_read_only_cannot_authorize_write(self):
        self.login()
        with self.app.test_request_context(PREFIX+'/repositories/11/access',base_url='https://integration.example',headers={'Cookie':'__Host-c03='+self.client.get_cookie('__Host-c03',domain='integration.example').value}):
            from c03.app import BoundaryError
            with self.assertRaises(BoundaryError) as caught: require_repository(11,write=True)
            self.assertEqual(caught.exception.status,404)

    def test_csrf_and_origin_required(self):
        self.login(); csrf=self.get('/session').json['csrf_token']
        self.assertEqual(self.post('/auth/logout').status_code,403)
        self.assertEqual(self.post('/auth/logout',csrf,'https://attacker.example').status_code,403)
        self.assertEqual(self.post('/auth/logout','wrong').status_code,403)
        self.assertEqual(self.post('/auth/logout',csrf).status_code,204)
        self.assertEqual(self.get('/session').status_code,401)

    def test_logout_remains_available_during_provider_outage(self):
        self.login(); csrf=self.get('/session').json['csrf_token']
        self.provider.user_status=503
        self.assertEqual(self.post('/auth/logout',csrf).status_code,204)
        self.assertEqual(self.get('/session').status_code,401)

    def test_unicode_csrf_rejected_without_revoking_session(self):
        self.login()
        response=self.post('/auth/logout','错误令牌')
        self.assertEqual(response.status_code,403)
        self.assertEqual(response.json['error']['code'],'CSRF_REJECTED')
        self.assertEqual(self.get('/session').status_code,200)

    def test_readiness_requires_valid_version_response(self):
        for value in ([],{}, {'version':None}, {'version':7}, {'version':''}):
            with self.subTest(value=value), patch('c03.app.Client.get',return_value=value):
                response=self.get('/readiness')
                self.assertEqual(response.status_code,503)
                self.assertEqual(response.json['error']['code'],'IDENTITY_UNAVAILABLE')
        with patch('c03.app.Client.get',return_value={'version':'28.3.0'}):
            self.assertEqual(self.get('/readiness').status_code,200)

    def test_oauth_dependency_outage_is_not_bad_credentials(self):
        for error in (GiteaError('UPSTREAM_FAILURE',503), ConnectionError()):
            state,code=self.start()
            with self.subTest(error=type(error).__name__), patch('c03.app.Client.get',side_effect=error):
                response=self.get('/auth/callback?'+urlencode(dict(state=state,code=code)))
                self.assertEqual(response.status_code,503)
                self.assertEqual(response.json['error']['code'],'IDENTITY_UNAVAILABLE')
            with self.app.app_context():
                self.assertEqual(db.session.query(Grant).count(),0)
            self.assertEqual(self.get('/session').status_code,401)

    def test_oauth_exchange_connection_failure_is_unavailable(self):
        state,code=self.start()
        with patch('c03.app.OAuth2Session.fetch_token',side_effect=ConnectionError()):
            response=self.get('/auth/callback?'+urlencode(dict(state=state,code=code)))
        self.assertEqual(response.status_code,503)
        self.assertEqual(response.json['error']['code'],'IDENTITY_UNAVAILABLE')
        self.assertEqual(self.provider.calls,[])
        self.assertEqual(self.get('/session').status_code,401)

    def test_consumed_state_cannot_be_reused_with_restored_session(self):
        state,code=self.start()
        with self.app.app_context():
            attempt=db.session.scalar(select(Attempt)); attempt.used=True; db.session.commit()
        self.assertEqual(self.get('/auth/callback?'+urlencode(dict(state=state,code=code))).status_code,400)
        self.assertEqual(self.provider.calls,[])

    def test_global_attempt_limit(self):
        with self.app.app_context():
            for i in range(120):
                db.session.add(Attempt(id=str(i),binding='fixture',verifier=b'fixture',expires=2**40,used=False))
            db.session.commit()
        self.assertEqual(self.get('/auth/login').status_code,429)

    def test_bad_repository_shape_rejected(self):
        self.login(); self.provider.permissions={'pull':'true'}
        self.assertEqual(self.get('/repositories/11/access').status_code,404)

    def test_logged_out_cookie_cannot_restore_grant(self):
        self.login(); old=self.client.get_cookie('__Host-c03',domain='integration.example').value
        csrf=self.get('/session').json['csrf_token']; self.assertEqual(self.post('/auth/logout',csrf).status_code,204)
        self.client.set_cookie('__Host-c03',old,domain='integration.example')
        self.assertEqual(self.get('/session').status_code,401)

    def test_upstream_failure_never_uses_cached_acl(self):
        self.login(); self.assertEqual(self.get('/repositories/11/access').status_code,200)
        self.provider.user_status=503
        self.assertEqual(self.get('/repositories/11/access').status_code,503)
        self.provider.user_status=200; self.provider.repo_status=503
        self.assertEqual(self.get('/repositories/11/access').status_code,503)

    def test_invalid_ca_fails_closed(self):
        state,code=self.start(); self.app.config['C03_CA_FILE']=None
        response=self.get('/auth/callback?'+urlencode(dict(state=state,code=code)))
        self.assertEqual(response.status_code,503)
        self.assertEqual(response.json['error']['code'],'IDENTITY_UNAVAILABLE')

    def test_headers_do_not_leak_credentials(self):
        r=self.get('/session'); self.assertEqual(r.headers['Cache-Control'],'no-store')
        self.assertEqual(r.headers['Referrer-Policy'],'no-referrer')
        self.assertNotIn('Access-Control-Allow-Origin',r.headers)

    def test_migration_idempotent_and_restart(self):
        self.login()
        self.assertEqual(self.app.test_cli_runner().invoke(args=['init-db']).exit_code,0)
        other=create_app(self.config)
        with other.app_context(): self.assertEqual(db.session.query(Grant).count(),1)

    def test_http_rejected(self):
        self.assertEqual(self.client.get(PREFIX+'/health',base_url='http://integration.example').status_code,400)

    def test_gitea_database_credentials_rejected(self):
        with self.assertRaises(ValueError):
            create_app({**self.config,'TESTING':False,'SQLALCHEMY_DATABASE_URI':'postgresql+psycopg://gitea:fixture@localhost/gitea'})

    def test_instance_reconfiguration_invalidates_old_grants(self):
        self.login(); before=len(self.provider.calls)
        self.app.config['C03_CLIENT_ID']='other-client'
        self.assertEqual(self.get('/session').status_code,401)
        self.assertEqual(len(self.provider.calls),before)

    def test_production_sqlite_rejected(self):
        with self.assertRaises(ValueError): create_app({**self.config,'TESTING':False})


if __name__=='__main__': unittest.main()
