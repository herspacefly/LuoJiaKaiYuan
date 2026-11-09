import io
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from luojia_gitea.client import Client, GiteaError, Response, UrllibTransport
from luojia_gitea import probe

BASE = 'https://gitea-test.example.invalid/api/v1'
SYNTHETIC = 'synthetic-test-only'


def response(data=None, status=200, **headers):
    return Response(status, {'content-type': 'application/json', **headers},
                    json.dumps(data).encode())


class Scripted:
    def __init__(self, *events): self.events, self.calls = list(events), []
    def __call__(self, *args):
        self.calls.append(args)
        if not self.events: raise AssertionError('unexpected request')
        event = self.events.pop(0)
        if isinstance(event, Exception): raise event
        return event


class ClientTests(unittest.TestCase):
    def test_repository_reserved_and_traversal_names_are_rejected_before_transport(self):
        for name in ['.', '..', '-', '../repo', 'repo/name', 'r..x', 'a.git', 'a.wiki', 'a.rss', 'a.atom', '%2e', 'x?y']:
            with self.subTest(name=name):
                c, t = self.client()
                with self.assertRaises(GiteaError): c.repository('owner', name)
                self.assertFalse(t.calls)

    def test_invalid_ca_is_safe_and_cannot_disable_tls(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'ca'; p.write_text('invalid public CA')
            with self.assertRaises(GiteaError) as exc: Client(BASE, lambda: None, ca_file=p)
            self.assertEqual(exc.exception.code, 'INVALID_CA_CONFIGURATION')
            self.assertNotIn(str(p), str(exc.exception))

    def test_gitea_repository_names_with_leading_dot_and_hyphen(self):
        for name in ['.github', '.gitea', '-demo']:
            with self.subTest(name=name):
                c, t = self.client(response({'id': 1}), response([], **{'x-total-count': '0'}))
                self.assertEqual(c.repository('owner', name), {'id': 1})
                self.assertEqual(c.pulls('owner', name), [])
                self.assertIn('/repos/owner/' + name, t.calls[0][1])

    def client(self, *events, **kwargs):
        transport = Scripted(*events)
        self.sleeps = []
        return Client(BASE, lambda: SYNTHETIC, transport=transport,
                      sleep=self.sleeps.append, **kwargs), transport

    def error(self, code, action):
        with self.assertRaises(GiteaError) as found: action()
        self.assertEqual(found.exception.code, code)
        self.assertNotIn(SYNTHETIC, str(found.exception))
        return found.exception

    def test_auth_only_header_and_no_response_repr(self):
        client, t = self.client(response({'id': 1}))
        client.get('/user')
        self.assertEqual(t.calls[0][2]['Authorization'], 'token '+SYNTHETIC)
        self.assertNotIn(SYNTHETIC, t.calls[0][1])
        self.assertNotIn('private-body', repr(Response(200, {}, b'private-body')))
        self.assertNotIn(SYNTHETIC, repr(client))

    def test_credentials_refresh_and_revocation_never_cached_or_retried(self):
        client, t = self.client(response({'id':1}), response(status=401))
        tokens = iter(['first-synthetic', 'second-synthetic'])
        client._token_provider = lambda: next(tokens)
        self.assertEqual(client.get('/user')['id'], 1)
        self.error('UNAUTHENTICATED', lambda: client.get('/user'))
        self.assertEqual(len(t.calls), 2)
        self.assertEqual(t.calls[1][2]['Authorization'], 'token second-synthetic')
        self.assertEqual(self.sleeps, [])

    def test_paginate_total_and_next_no_omission(self):
        link=BASE+'/user/repos?page=2&limit=1'
        client,t=self.client(response([{'id':1}], **{'x-total-count':'2','link':f'<{link}>; rel="next"'}),
                             response([{'id':2}], **{'x-total-count':'2'}))
        self.assertEqual([x['id'] for x in client.repositories(limit=1)], [1,2])
        self.assertEqual(len(t.calls),2)

    def test_clamped_page_without_total_continues_to_empty(self):
        client,t=self.client(response([{'id':1}]),response([{'id':2}]),response([]))
        self.assertEqual(len(client.repositories(limit=50)),2)
        self.assertEqual(len(t.calls),3)

    def test_empty_repository_list_is_valid(self):
        client,_=self.client(response([], **{'x-total-count':'0'}))
        self.assertEqual(client.repositories(),[])

    def test_duplicate_page_rejected(self):
        client,_=self.client(response([{'id':1}]),response([{'id':1}]))
        self.error('DUPLICATE_ITEM',client.repositories)

    def test_missing_items_is_not_success(self):
        client,_=self.client(response([{'id':1}], **{'x-total-count':'2'}),response([]))
        self.error('PAGINATION_TRUNCATED',client.repositories)

    def test_total_changes_rejected(self):
        client,_=self.client(response([{'id':1}], **{'x-total-count':'3'}),
                             response([{'id':2}], **{'x-total-count':'2'}))
        self.error('PAGINATION_CHANGED',client.repositories)

    def test_malformed_total_and_item(self):
        for value in ['-1','NaN','1.5']:
            with self.subTest(value=value):
                c,_=self.client(response([], **{'x-total-count':value}))
                self.error('INVALID_TOTAL',c.repositories)
        for value in [[{'id':True}], [{'id':0}], [{}], {'data':[]}]:
            with self.subTest(value=value):
                c,_=self.client(response(value))
                with self.assertRaises(GiteaError): c.repositories()

    def test_pagination_bounds(self):
        c,_=self.client(response([{'id':1}]))
        self.error('PAGINATION_LIMIT',lambda:c.repositories(max_pages=1))
        c,_=self.client(response([{'id':1},{'id':2}]))
        self.error('PAGINATION_LIMIT',lambda:c.repositories(max_items=1))

    def test_link_origin_path_query_and_loop_defended(self):
        links=['https://attacker.invalid/api/v1/user/repos?page=2&limit=50',
               BASE+'/user/repos?page=1&limit=50',
               BASE+'/user/repos?page=2&limit=50&token=synthetic',
               BASE+'/admin/users?page=2&limit=50',
               BASE+'/user/repos?page=2&limit=50#fragment',
               '//attacker.invalid/api/v1/user/repos?page=2&limit=50']
        for link in links:
            with self.subTest(link=link):
                c,t=self.client(response([{'id':1}],link=f'<{link}>; rel="next"'))
                with self.assertRaises(GiteaError):c.repositories()
                self.assertEqual(len(t.calls),1)

    def test_relative_valid_link_and_duplicate_next(self):
        c,_=self.client(response([{'id':1}],link='<?page=2&limit=50>; rel="next"'),response([]))
        self.assertEqual(c.repositories(),[{'id':1}])
        link=f'<{BASE}/user/repos?page=2&limit=50>; rel="next"'
        c,_=self.client(response([{'id':1}],link=link+','+link))
        self.error('INVALID_PAGINATION_LINK',c.repositories)

    def test_json_media_and_size_fail_closed(self):
        for event, code in [(Response(200, {'content-type':'text/html'},b'<login>'),'INVALID_CONTENT_TYPE'),
                            (Response(200, {'content-type':'application/json'},b'{broken'),'INVALID_JSON'),
                            (Response(200, {'content-type':'application/json'},b'NaN'),'INVALID_JSON'),
                            (Response(200, {'content-type':'application/json'},b'{"id":1,"id":2}'),'INVALID_JSON'),
                            (Response(200, {'content-type':'application/json'},b'\xff'),'INVALID_JSON'),
                            (response('x'*100),'RESPONSE_TOO_LARGE')]:
            with self.subTest(code=code):
                c,_=self.client(event,max_bytes=20)
                self.error(code,lambda:c.get('/user'))

    def test_base_and_paths_cannot_redirect_credentials(self):
        for base in ['https://api.github.com/api/v1','http://example.invalid/api/v1',
                     'https://user:pass@gitea.invalid/api/v1','https://gitea.invalid/api/v1?token=x',
                     'https://gitea.invalid/api/v1#x','https://gitea.invalid/../api/v1',
                     'https://gitea.invalid/%2e/api/v1','https://gitea.invalid:0/api/v1']:
            with self.subTest(base=base):
                with self.assertRaises(GiteaError):Client(base,lambda:None)
        c,t=self.client()
        for path in ['https://evil.invalid','//evil.invalid','/../user','/user?token=x','/user%2fother','/user\\other']:
            with self.subTest(path=path):
                with self.assertRaises(GiteaError):c.get(path)
        self.assertFalse(t.calls)
        Client('http://127.0.0.1:1234/api/v1',lambda:None,allow_http_loopback=True)
        with self.assertRaises(GiteaError):Client('http://localhost/api/v1',lambda:None,allow_http_loopback=True)

    def test_invalid_parameters_credentials_and_payload_never_sent(self):
        c,t=self.client()
        for run in [lambda:c.get('/user',token='x'),lambda:c.get('/user',page=True),
                    lambda:c.get('/user',limit=51),lambda:c.get('/user',state='evil'),
                    lambda:c.request('DELETE','/user'),lambda:c.request('GET','/user',payload={}),
                    lambda:c.create_test_tag('../other','repo','tag','a'*40),
                    lambda:c.request('POST','/user',payload=float('nan'))]:
            with self.assertRaises(GiteaError):run()
        c._token_provider=lambda:'bad\r\nInjected: yes'
        self.error('INVALID_CREDENTIAL',lambda:c.get('/user'))
        self.assertFalse(t.calls)

    def test_transient_get_retry_is_bounded(self):
        for status in [429,502,503,504]:
            with self.subTest(status=status):
                c,t=self.client(response(status=status),response({'id':1}))
                self.assertEqual(c.get('/user'),{'id':1})
                self.assertEqual(len(t.calls),2)
                self.assertEqual(self.sleeps,[.25])
        c,t=self.client(*[response(status=503) for _ in range(3)])
        self.error('UPSTREAM_FAILURE',lambda:c.get('/user'))
        self.assertEqual(len(t.calls),3)

    def test_retry_after_seconds_date_and_excessive_delay(self):
        now=datetime(2026,11,8,tzinfo=timezone.utc)
        for header in ['2','Sun, 08 Nov 2026 00:00:02 GMT']:
            c,_=self.client(response(status=429,**{'retry-after':header}),response({}),clock=lambda:now)
            c.get('/user');self.assertEqual(self.sleeps,[2])
        c,t=self.client(response(status=429,**{'retry-after':'999'}))
        exc=self.error('RATE_LIMITED',lambda:c.get('/user'))
        self.assertEqual(exc.retry_after,999);self.assertEqual(len(t.calls),1)
        c,_=self.client(response(status=429,**{'retry-after':'malformed'}))
        self.error('INVALID_RETRY_AFTER',lambda:c.get('/user'))

    def test_post_never_retried_including_timeouts(self):
        for event in [response(status=503),GiteaError('UPSTREAM_TIMEOUT'),response(status=429)]:
            c,t=self.client(event)
            with self.assertRaises(GiteaError):c.create_test_tag('owner','repo','c02-tag','a'*40)
            self.assertEqual(len(t.calls),1);self.assertFalse(self.sleeps)

    def test_private_not_found_and_read_only_forbidden_preserve_semantics(self):
        for status,code in [(401,'UNAUTHENTICATED'),(403,'FORBIDDEN'),(404,'NOT_FOUND')]:
            c,t=self.client(response({'message':SYNTHETIC},status=status))
            exc=self.error(code,lambda:c.repository('owner','private'))
            self.assertEqual(exc.status,status);self.assertEqual(len(t.calls),1)

    def test_transport_failures_retry_get_but_not_auth(self):
        c,t=self.client(GiteaError('UPSTREAM_TIMEOUT'),GiteaError('UPSTREAM_UNAVAILABLE'),response({}))
        self.assertEqual(c.get('/user'),{});self.assertEqual(len(t.calls),3)


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.seen=[]
        seen=self.seen
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_GET(self):
                seen.append((self.path,self.headers.get('Authorization')))
                if self.path.endswith('/redirect'):
                    self.send_response(302);self.send_header('Location','/api/v1/recipient');self.end_headers();return
                if self.path.endswith('/failure'):
                    self.send_response(503);self.end_headers();self.wfile.write(b'upstream-private-body');return
                body=b'{"id": 1}' if not self.path.endswith('/large') else b'x'*1000
                self.send_response(200);self.send_header('Content-Type','application/json')
                self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.base=f'http://127.0.0.1:{self.server.server_port}/api/v1'
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join()
    def client(self,**kwargs):
        return Client(self.base,lambda:SYNTHETIC,allow_http_loopback=True,retries=0,**kwargs)
    def test_real_http_transport_synthetic_server(self):
        self.assertEqual(self.client().get('/user'),{'id':1})
        self.assertEqual(self.seen,[('/api/v1/user','token '+SYNTHETIC)])
    def test_redirect_does_not_follow_or_forward(self):
        with self.assertRaises(GiteaError) as exc:self.client().get('/redirect')
        self.assertEqual(exc.exception.code,'REDIRECT_REJECTED');self.assertEqual(len(self.seen),1)
    def test_response_byte_limit(self):
        with self.assertRaises(GiteaError) as exc:self.client(max_bytes=10).get('/large')
        self.assertEqual(exc.exception.code,'RESPONSE_TOO_LARGE')
    def test_http_error_body_is_not_exposed(self):
        with self.assertRaises(GiteaError) as exc:self.client().get('/failure')
        self.assertEqual(exc.exception.status,503)
        self.assertNotIn('upstream-private-body',str(exc.exception))
    def test_proxy_environment_is_not_used(self):
        with patch.dict(os.environ,{'http_proxy':'http://127.0.0.1:1','HTTP_PROXY':'http://127.0.0.1:1','no_proxy':'','NO_PROXY':''}):
            self.assertEqual(self.client().get('/user'),{'id':1})


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.m=json.loads((Path(__file__).resolve().parents[1]/'probe.example.json').read_text())
        self.m['confirmed_test_instance']=True;self.m['expected_version']='test-version'
    def client_factory(self,role):
        if role=='reader':
            return Client(BASE,lambda:SYNTHETIC,transport=Scripted(
                response({'version':'test-version'}),response({'id':7}),response({'id':101}),
                response([{'id':101}],**{'x-total-count':'2'}),response([{'id':102}],**{'x-total-count':'2'}),
                response([{'id':201}],**{'x-total-count':'2'}),response([{'id':202}],**{'x-total-count':'2'}),
                response(status=403)))
        if role=='writer':
            return Client(BASE,lambda:SYNTHETIC,transport=Scripted(response({'id':7}),response({'name':self.m['tag_prefix']+'-writer','commit':{'sha':self.m['target_sha']}}),response({'id':999,'private':True})))
        return Client(BASE,lambda:SYNTHETIC,transport=Scripted(response({'id':7}) if role=='revocable' else response(status=404)))
    def test_complete_baseline_double(self):
        report=probe.run_probe(self.m,'baseline',allow_test_write=True,make_client=self.client_factory)
        self.assertEqual(report['result'],'PASS')
        self.assertEqual(report['kind'],'protocol_double')
        self.assertNotIn(SYNTHETIC,json.dumps(report));self.assertEqual(len(report['cases']),11)
    def test_manifest_requires_test_instance_and_no_inline_tokens(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'input.json';p.write_text(json.dumps(self.m));probe.load_manifest(p)
            for change in [{'confirmed_test_instance':False},{'tokens':{**self.m['tokens'],'reader':'actual-inline-secret'}},
                           {'api_base':'https://user:secret@gitea.invalid/api/v1'},{'unexpected':'field'}]:
                with self.subTest(change=change):
                    p.write_text(json.dumps({**self.m,**change}))
                    with self.assertRaises(GiteaError):probe.load_manifest(p)
    def test_missing_b02_blocks_before_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(GiteaError) as exc:probe.check_b02(self.m,Path(tmp))
            self.assertEqual(exc.exception.code,'B02_NOT_READY')
    def test_b02_source_and_integration_readiness_must_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'docs/planning/ai-handoffs/T-B02/handoff.json';p.parent.mkdir(parents=True)
            handoff={'task_id':'T-B02','source_commit':self.m['b02_source_commit'],'readiness':{'integration_ready':True}}
            p.write_text(json.dumps(handoff));probe.check_b02(self.m,root)
            handoff['source_commit']='1'*40;p.write_text(json.dumps(handoff))
            with self.assertRaises(GiteaError):probe.check_b02(self.m,root)
    def test_write_requires_explicit_flag(self):
        with self.assertRaises(GiteaError):probe.run_probe(self.m,'baseline',make_client=lambda role:self.fail('network called'))
    def test_revoked_requires_matching_successful_before_report(self):
        with self.assertRaises(GiteaError):probe.run_probe(self.m,'revoked',baseline={},make_client=lambda role:self.fail('network called'))
        before=probe.run_probe(self.m,'baseline',allow_test_write=True,make_client=self.client_factory)
        after=probe.run_probe(self.m,'revoked',baseline=before,make_client=lambda role:Client(BASE,lambda:SYNTHETIC,transport=Scripted(response(status=401))))
        self.assertEqual(after['result'],'PASS')
    def test_insufficient_scope_cannot_count_as_revoked_credential(self):
        before=probe.run_probe(self.m,'baseline',allow_test_write=True,make_client=self.client_factory)
        after=probe.run_probe(self.m,'revoked',baseline=before,make_client=lambda role:Client(BASE,lambda:SYNTHETIC,transport=Scripted(response(status=403))))
        self.assertEqual(after['result'],'FAIL')
    def test_unexpected_read_only_write_success_is_failure(self):
        original=self.client_factory
        def factory(role):
            client=original(role)
            if role=='reader': client._transport.events[-1]=response({'name':'unexpected-tag'})
            return client
        report=probe.run_probe(self.m,'baseline',allow_test_write=True,make_client=factory)
        self.assertEqual(report['result'],'FAIL')
        denied=next(x for x in report['cases'] if x['case']=='reader_write_denied')
        self.assertEqual(denied['result'],'FAIL');self.assertEqual(denied['http_statuses'],[200])

    def test_wrong_principal_prevents_write_attempts(self):
        original=self.client_factory; clients={}
        def factory(role):
            client=original(role);clients[role]=client._transport
            if role=='writer':client._transport.events[0]=response({'id':99})
            return client
        report=probe.run_probe(self.m,'baseline',allow_test_write=True,make_client=factory)
        self.assertEqual(report['result'],'FAIL')
        self.assertFalse(any(c[0]=='POST' for transport in clients.values() for c in transport.calls))

    def test_private_nonexistence_cannot_fake_acl_success(self):
        original=self.client_factory
        def factory(role):
            client=original(role)
            if role=='writer':client._transport.events[-1]=response(status=404)
            return client
        report=probe.run_probe(self.m,'baseline',allow_test_write=True,make_client=factory)
        self.assertEqual(report['result'],'FAIL')
        self.assertFalse(any(x['case']=='outsider_private_hidden' for x in report['cases']))

    def test_wrong_fixture_before_report_rejected(self):
        before=probe.run_probe(self.m,'baseline',allow_test_write=True,make_client=self.client_factory)
        before['fixture_label']='another-fixture'
        with self.assertRaises(GiteaError):
            probe.run_probe(self.m,'revoked',baseline=before,make_client=lambda role:self.fail('network called'))

    def test_cli_missing_gate_has_nonzero_exit_and_safe_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            config=Path(tmp)/'manifest.json';config.write_text(json.dumps(self.m));report=Path(tmp)/'result.json'
            with patch('sys.stdout',new_callable=io.StringIO):
                status=probe.main(['--manifest',str(config),'--phase','baseline','--allow-test-write',
                                   '--source-commit','a'*40,'--report',str(report)])
            self.assertEqual(status,2);self.assertEqual(json.loads(report.read_text())['result'],'BLOCKED')


if __name__=='__main__': unittest.main()
