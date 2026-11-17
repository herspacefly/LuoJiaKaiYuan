"""Control-plane protocol and bounded ACL tests, with explicit transport doubles."""
import copy,json,unittest
from c03.app import BoundaryError
from c04.ledger import sha
from c09.backend import GiteaCustody
from c09.management import ManagementClient
from luojia_gitea.client import Response,GiteaError

class ClientTests(unittest.TestCase):
    def setUp(self):self.calls=[];self.status=204;self.body=b'';self.client=ManagementClient('https://gitea.example/api/v1',lambda:'test-private-token',transport=self.transport)
    def transport(self,method,url,headers,body,timeout,max_bytes):
        self.calls.append((method,url,headers,body));return Response(self.status,{'Content-Type':'application/json'},self.body)
    def test_delete_empty_response_and_credential_confinement(self):
        self.assertEqual(self.client.request('DELETE','/repos/fixed/repo/collaborators/reader'),(None,{}));self.assertEqual(len(self.calls),1)
        self.assertNotIn('test-private-token',self.calls[0][1]);self.assertIn('Authorization',self.calls[0][2])
    def test_only_management_allowlist(self):
        for method,path in [('DELETE','/users/admin'),('POST','/user/repos'),('PUT','/repos/fixed/repo'),('GET','/repos/fixed/repo/../secrets')]:
            with self.assertRaises(GiteaError):self.client.request(method,path)
        self.assertEqual(len(self.calls),0)
    def test_no_retry_or_redirect_on_write(self):
        for status in [302,429,503]:
            self.status=status
            with self.assertRaises(GiteaError):self.client.request('POST','/repos/fixed/repo/transfer',payload={'new_owner':'custodian'})
        self.assertEqual(len(self.calls),3)
    def test_bounded_json_and_duplicate_fields(self):
        self.status=200;self.body=b'{"id":1,"id":2}'
        with self.assertRaises(BoundaryError):self.client.request('GET','/repositories/11')

class Fake:
    def __init__(self):
        self.base='https://gitea.example/api/v1';self.owner={'id':1,'login':'owner','is_admin':False};self.members=[{'id':2,'login':'reader','permission':'read'},{'id':3,'login':'writer','permission':'write'}];self.users={1:'owner',2:'reader',3:'writer',9:'custodian'};self.transfers=0
    def request(self,method,path,*,payload=None,params=None):
        if method=='GET' and path=='/repositories/11':return {'id':11,'name':'fixed','private':True,'owner':dict(self.owner),'has_wiki':False,'mirror':False,'has_packages':False},{}
        if method=='GET' and path.startswith('/users/'):
            name=path.split('/')[-1];return {'id':next(i for i,n in self.users.items() if n==name),'active':True,'prohibit_login':False},{}
        if method=='GET' and path.endswith('/collaborators'):return copy.deepcopy(self.members[(params['page']-1)*getattr(self,'page_size',30):params['page']*getattr(self,'page_size',30)]),{}
        if method=='GET' and path.endswith('/permission'):return {'permission':next(r['permission'] for r in self.members if r['login']==path.split('/')[-2])},{}
        if method=='POST' and path.endswith('/transfer'):
            self.owner={'id':next(i for i,n in self.users.items() if n==payload['new_owner']),'login':payload['new_owner']};self.transfers+=1;return {},{}
        if method=='DELETE':self.members=[r for r in self.members if r['login']!=path.split('/')[-1]];return None,{}
        if method=='PUT':
            name=path.split('/')[-1];self.members=[r for r in self.members if r['login']!=name]+[{'id':next(i for i,n in self.users.items() if n==name),'login':name,'permission':payload['permission']}];return None,{}
        raise AssertionError((method,path))

class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.fake=Fake();self.inventory={'instance_digest':sha('https://gitea.example'),'enabled':['web','ssh'],'closed':['wiki']};self.registry={'11':{'name':'fixed','owner_id':1,'custodian_id':9,'custodian_login':'custodian'}}
        self.adapter=GiteaCustody(self.fake,self.fake,self.registry,self.inventory,lambda snapshot,mode,desired:{'entries':{'web':{'verified':True},'ssh':{'verified':True}}})
        self.snapshot=self.adapter.snapshot(11)
    def test_native_restriction_then_restore_intersection(self):
        self.adapter.restrict(self.snapshot);self.assertEqual(self.fake.owner['id'],9);self.assertEqual(self.fake.members,[])
        self.adapter.restore(self.snapshot,{'1':'admin','3':'read','50':'admin'})
        self.assertEqual(self.fake.owner['id'],1);self.assertEqual(self.fake.members,[{'id':3,'login':'writer','permission':'read'}])
        self.assertTrue(self.adapter.verify(self.snapshot,'restored')['complete'])
    def test_restrict_retry_idempotent(self):
        self.adapter.restrict(self.snapshot);self.adapter.restrict(self.snapshot);self.assertEqual(self.fake.transfers,1)
    def test_acl_change_and_owner_revocation_fail_closed(self):
        self.fake.members.append({'id':8,'login':'unexpected','permission':'read'})
        with self.assertRaises(BoundaryError):self.adapter.restrict(self.snapshot)
        self.assertEqual(self.fake.owner['id'],1)
        with self.assertRaises(BoundaryError):self.adapter.desired(self.snapshot,{'2':'read'})
    def test_incomplete_entry_or_changed_inventory_not_complete(self):
        self.adapter.probe=lambda *args:{'entries':{'web':{'verified':True}}}
        with self.assertRaises(BoundaryError):self.adapter.verify(self.snapshot,'restricted')
        self.inventory['enabled'].append('archive')
        with self.assertRaises(BoundaryError):self.adapter.verify(self.snapshot,'restricted')
    def test_short_server_pages_do_not_truncate_acl(self):
        self.fake.page_size=1
        self.assertEqual(self.adapter.snapshot(11)['collaborators'],self.snapshot['collaborators'])
    def test_wrong_instance_is_rejected(self):
        with self.assertRaises(BoundaryError):GiteaCustody(self.fake,self.fake,self.registry,self.inventory|{'instance_digest':'a'*64},lambda *args:{})

    def test_failed_restore_requarantines_existing_old_members(self):
        self.adapter.quarantine(self.snapshot);self.assertEqual(self.fake.owner['id'],9);self.assertFalse(self.fake.members)

if __name__=='__main__':unittest.main()
