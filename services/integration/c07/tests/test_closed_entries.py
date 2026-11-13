"""Closed-boundary evidence must reject unrelated failures and target drift."""
import copy
from contextlib import ExitStack
import importlib.util
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

SOURCE=Path(__file__).resolve().parents[1]/'collect_closed_entries.py'
spec=importlib.util.spec_from_file_location('c07_closed_entries',SOURCE)
collector=importlib.util.module_from_spec(spec)
spec.loader.exec_module(collector)
MARKER=b'LJ-MAINTENANCE: repository writes and unverified routes are closed'


class Response(io.BytesIO):
    def __init__(self,body,status=200):
        super().__init__(body)
        self.status=status
        self.code=status


class ClosedBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/'.local').mkdir()
        (self.root/'b04-platform-receipt.json').write_text(json.dumps({'project':'luojia-b02-28e4378a'}))
        (self.root/'.local/app.ini').write_text('[server]\nDISABLE_SSH=true\n[repository]\nDISABLE_HTTP_GIT=true\n[actions]\nENABLED=false\n[packages]\nENABLED=false\n')
        (self.root/'Caddyfile').write_text('Reviewed synthetic boundary configuration.\n')
        self.healthy={name:{'id':name+'-id','image':'sha256:'+name,'health':'healthy'}
                      for name in ('gitea','postgres','caddy')}
        self.mutation=None
        self.calls=[]

    def open(self,request,timeout):
        path=request if isinstance(request,str) else request.full_url
        self.calls.append(path)
        if self.mutation:
            changed=self.mutation(path)
            if changed is not None:return changed
        if path.endswith('/api/v1/version'):return Response(b'{"version":"28.3.0"}')
        if path.endswith('/api/healthz'):return Response(b'{"status":"pass"}')
        # Real urllib represents the expected 403 as HTTPError, not a 2xx response.
        raise urllib.error.HTTPError(path,403,'Forbidden',{},Response(MARKER,403))

    def collect(self,before=None,after=None,bindings=None):
        class Opener:
            pass
        opener=Opener();opener.open=self.open
        states=[before or copy.deepcopy(self.healthy),after or copy.deepcopy(self.healthy)]
        inspection=[{'HostConfig':{'PortBindings':bindings or {'3000/tcp':None}}}]
        with ExitStack() as stack:
            stack.enter_context(patch.object(collector,'PLATFORM',self.root))
            stack.enter_context(patch.object(collector,'snapshot',side_effect=states))
            stack.enter_context(patch.object(collector,'docker',return_value=json.dumps(inspection).encode()))
            stack.enter_context(patch.object(collector.ssl,'create_default_context',return_value=None))
            stack.enter_context(patch.object(collector.urllib.request,'build_opener',return_value=opener))
            return collector.collect()

    def test_exact_proxy_marker_and_healthy_target_produce_only_closed_boundary_evidence(self):
        result=self.collect()
        self.assertEqual(result['result'],'PASS_CLOSED_BOUNDARY_ONLY')
        self.assertEqual(len(result['observations']),21)
        self.assertFalse(result['production_authorization'])
        self.assertTrue(result['platform_unchanged_and_healthy'])
        self.assertEqual(len(self.calls),21)
        self.assertTrue(all(o['maintenance_marker'] for o in result['observations'] if 'http_status' in o))

    def test_auth_or_routing_403_never_counts_as_closed_boundary(self):
        for body in (b'Forbidden',b'Authentication required',MARKER+b'\n'):
            with self.subTest(body=body):
                self.mutation=lambda url:Response(body,403) if url.endswith('/git-receive-pack') else None
                with self.assertRaisesRegex(RuntimeError,'maintenance boundary did not reject'):self.collect()

    def test_success_or_redirect_even_with_matching_marker_is_rejected(self):
        for status in (200,201,302,401,404,500):
            with self.subTest(status=status):
                self.mutation=lambda url:Response(MARKER,status) if url.endswith('/git-receive-pack') else None
                with self.assertRaisesRegex(RuntimeError,'maintenance boundary did not reject'):self.collect()

    def test_positive_control_failure_prevents_write_probes(self):
        for response in (lambda:Response(b'error',500),lambda:Response(b'x'*65537),
                         lambda:Response(b'{"version":"other"}'),lambda:Response(b'not-json')):
            with self.subTest(response=response):
                self.calls=[]
                self.mutation=lambda url:response() if url.endswith('/api/v1/version') else None
                with self.assertRaises((RuntimeError,ValueError)):self.collect()
                self.assertEqual(len(self.calls),1)

    def test_health_identity_or_image_change_invalidates_report(self):
        for field,value in (('health','unhealthy'),('id','replacement-id'),('image','replacement-image')):
            after=copy.deepcopy(self.healthy);after['gitea'][field]=value
            with self.subTest(field=field),self.assertRaisesRegex(RuntimeError,'identity or health changed'):
                self.collect(after=after)
        before=copy.deepcopy(self.healthy);before['postgres']['health']='unhealthy'
        self.calls=[]
        with self.assertRaisesRegex(RuntimeError,'platform unhealthy'):self.collect(before=before)
        self.assertEqual(self.calls,[])

    def test_unreviewed_project_or_open_settings_are_rejected_before_network(self):
        (self.root/'b04-platform-receipt.json').write_text('{"project":"unrelated"}')
        with self.assertRaisesRegex(RuntimeError,'unreviewed platform project'):self.collect()
        self.assertEqual(self.calls,[])
        (self.root/'b04-platform-receipt.json').write_text('{"project":"luojia-b02-28e4378a"}')
        ini=self.root/'.local/app.ini';ini.write_text(ini.read_text().replace('DISABLE_SSH=true','DISABLE_SSH=false'))
        with self.assertRaisesRegex(RuntimeError,'settings drifted'):self.collect()
        self.assertEqual(self.calls,[])

    def test_published_ssh_port_invalidates_disabled_claim(self):
        with self.assertRaisesRegex(RuntimeError,'unexpected public SSH binding'):
            self.collect(bindings={'2222/tcp':[{'HostIp':'127.0.0.1','HostPort':'2222'}]})

    def test_redirect_handler_refuses_target_change(self):
        calls=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                calls.append(self.path)
                self.send_response(302 if self.path=='/start' else 403)
                if self.path=='/start':self.send_header('Location','/unrelated-marker')
                self.end_headers()
                if self.path!='/start':self.wfile.write(MARKER)
        server=HTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),collector.NoRedirect())
            with self.assertRaises(urllib.error.HTTPError) as error:
                opener.open('http://127.0.0.1:'+str(server.server_port)+'/start',timeout=2)
            self.assertEqual(error.exception.code,302)
            error.exception.close()
            self.assertEqual(calls,['/start'])
        finally:
            server.shutdown();server.server_close();thread.join(timeout=2)


if __name__=='__main__':unittest.main()
