"""Bounded response/scripted-transport cases; no network requests."""
import json,unittest
from luojia_gitea.client import Client,GiteaError,Response
BASE='https://gitea.example.invalid/api/v1'
def reply(data,status=200,headers=None):return Response(status,{'Content-Type':'application/json',**(headers or {})},json.dumps(data).encode())
class ClientEdges(unittest.TestCase):
    def client(self,*responses):
        self.calls=[];self.waits=[];events=iter(responses)
        def transport(*args):self.calls.append(args);return next(events)
        return Client(BASE,lambda:'synthetic-c06',transport=transport,retries=0,sleep=self.waits.append)
    def denied(self,code,action):
        with self.assertRaises(GiteaError) as got:action()
        self.assertEqual(got.exception.code,code);self.assertNotIn('synthetic-c06',str(got.exception))
    def test_overflow_json_number_is_invalid_json(self):
        for raw in [b'{"id":1,"size":1e999}',b'{"size":-1e999}']:
            c=self.client(Response(200,{'Content-Type':'application/json'},raw));self.denied('INVALID_JSON',lambda:c.get('/user'))
    def test_valid_unicode_and_finite_numbers_remain_usable(self):
        expected={'name':'珞珈开源😀','size':1.25};c=self.client(reply(expected));self.assertEqual(c.get('/user'),expected)
    def test_decoded_nul_and_surrogate_are_invalid_json(self):
        for raw in [b'{"name":"\\u0000"}',b'{"\\u0000":1}',b'{"nested":["\\ud800"]}']:
            c=self.client(Response(200,{'Content-Type':'application/json'},raw));self.denied('INVALID_JSON',lambda:c.get('/user'))
    def test_literal_unicode_escape_text_remains_usable(self):
        expected={'text':r'\u0000 and \ud800'};c=self.client(reply(expected));self.assertEqual(c.get('/user'),expected)
    def test_malformed_pagination_authority_is_typed_safe_error(self):
        c=self.client(reply([{'id':1}],headers={'Link':'<https://[invalid]/api/v1/user/repos?page=2&limit=50>; rel="next"'}))
        self.denied('INVALID_PAGINATION_LINK',c.repositories);self.assertEqual(len(self.calls),1)
    def test_pagination_cannot_forward_credentials_to_internal_targets(self):
        for target in ['https://127.0.0.1','http://169.254.169.254','https://other.invalid']:
            c=self.client(reply([{'id':1}],headers={'Link':'<'+target+'/api/v1/user/repos?page=2&limit=50>; rel="next"'}))
            self.denied('UNSAFE_PAGINATION_LINK',c.repositories);self.assertEqual(len(self.calls),1)
    def test_non_ascii_path_sql_shell_and_path_strings_never_reach_transport(self):
        for name in ['../private',"repo'; SELECT 1 --",'$(printf harmless)','repo/other','repo%2fother']:
            c=self.client();self.denied('INVALID_RESOURCE_NAME',lambda:c.repository('owner',name));self.assertEqual(self.calls,[])
    def test_429_retry_budget_is_bounded_and_post_is_not_retried(self):
        c=self.client(reply({},429,{'Retry-After':'999'}));self.denied('RATE_LIMITED',lambda:c.get('/user'));self.assertEqual(self.waits,[])
        c=self.client(reply({},503,{'Retry-After':'1'}));self.denied('UPSTREAM_FAILURE',lambda:c.create_test_tag('owner','repo','c06-fixed','a'*40));self.assertEqual(len(self.calls),1)
    def test_permission_change_between_pages_never_returns_partial_success(self):
        c=self.client(reply([{'id':1}],headers={'X-Total-Count':'2'}),reply({},403));self.denied('FORBIDDEN',lambda:c.repositories(limit=1));self.assertEqual(len(self.calls),2)
    def test_html_and_duplicate_json_do_not_become_success(self):
        for raw,media,code in [(b'<html>upstream failure</html>','text/html','INVALID_CONTENT_TYPE'),(b'{"id":1,"id":2}','application/json','INVALID_JSON')]:
            c=self.client(Response(200,{'Content-Type':media},raw));self.denied(code,lambda:c.get('/user'))
    def test_upstream_error_body_never_appears_in_exception(self):
        c=self.client(Response(500,{},b'private-body-and-synthetic-token'))
        with self.assertRaises(GiteaError) as got:c.get('/user')
        self.assertEqual(str(got.exception),'UPSTREAM_FAILURE')
