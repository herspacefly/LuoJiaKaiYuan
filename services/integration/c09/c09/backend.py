"""Operator-only Gitea adapter. Tokens and probes are never exposed over HTTP."""
from c04.ledger import require,sha
from luojia_gitea.client import segment,repository_segment,GiteaError
from .service import RANK

REQUIRED_ENTRIES={'web','raw','archive','api','api_raw','api_archive','api_contents','git_http','ssh','c03_access','c04_reports'}


class GiteaCustody:
    def __init__(self,manager,custodian,registry,inventory,probe):
        self.manager=manager;self.custodian=custodian;self.registry=registry
        self.inventory=inventory;self.probe=probe;self.restore_plan=None
        require(manager.base==custodian.base and inventory.get('instance_digest')==sha(manager.base.removesuffix('/api/v1')),'INSTANCE_MISMATCH',503)
        enabled=inventory.get('enabled')
        require(type(enabled) is list and all(type(entry) is str for entry in enabled)
                and len(enabled)==len(set(enabled)) and REQUIRED_ENTRIES.issubset(enabled),'ENTRY_INVENTORY_INCOMPLETE',503)

    def call(self,method,path,payload=None,client=None,params=None):
        try:return (client or self.manager).request(method,path,payload=payload,params=params)[0]
        except GiteaError as exc:
            raise __import__('c03.app',fromlist=['BoundaryError']).BoundaryError('PLATFORM_UNAVAILABLE' if exc.status not in [403,404,409,422] else 'PLATFORM_CONFLICT',503 if exc.status not in [403,404,409,422] else 409) from None

    def repo(self,rid):
        require(str(rid) in self.registry,'NOT_FOUND',404)
        value=self.call('GET','/repositories/'+str(rid));require(value['id']==rid,'PLATFORM_CONFLICT',409);return value

    @staticmethod
    def path(repo):return '/repos/'+segment(repo['owner']['login'])+'/'+repository_segment(repo['name'])

    def collabs(self,repo):
        path=self.path(repo);rows=[];seen=set()
        for page in range(1,32):
            batch=self.call('GET',path+'/collaborators',params={'page':page,'limit':30})
            require(type(batch) is list,'ACL_UNAVAILABLE',503)
            if not batch:break
            require(all(type(row) is dict and type(row.get('id')) is int and row['id'] not in seen for row in batch),'ACL_UNAVAILABLE',503)
            seen.update(row['id'] for row in batch);rows+=batch
            require(len(rows)<30,'ACL_TOO_LARGE',503)
        else:require(False,'ACL_TOO_LARGE',503)
        result=[]
        for user in rows:
            if user['id']==repo['owner']['id']:continue
            permission=self.call('GET',path+'/collaborators/'+segment(user['login'])+'/permission')['permission']
            require(permission in RANK,'UNSUPPORTED_ACL',503)
            result.append({'id':user['id'],'login':user['login'],'permission':permission})
        return sorted(result,key=lambda r:r['id'])

    def snapshot(self,rid):
        repo=self.repo(rid);cfg=self.registry[str(rid)]
        require(repo['owner']['id']==cfg['owner_id'] and repo['name']==cfg['name'],'PLATFORM_CONFLICT',409)
        require(repo.get('private') is True and repo['owner'].get('is_admin') is False
                and repo['owner'].get('type')=='User','UNSUPPORTED_TARGET',409)
        custodian=self.call('GET','/users/'+segment(cfg['custodian_login']))
        require(custodian.get('id')==cfg['custodian_id'] and custodian.get('type')=='User'
                and custodian.get('is_admin') is False and custodian.get('active') is True
                and custodian.get('prohibit_login') is False,'UNSUPPORTED_CUSTODIAN',409)
        require(not repo.get('has_wiki') and not repo.get('mirror') and not repo.get('has_packages'),'UNSUPPORTED_ENTRY',409)
        return {'repository_id':rid,'owner_id':repo['owner']['id'],'owner_login':repo['owner']['login'],'name':repo['name'],
                'private':repo['private'],'collaborators':self.collabs(repo),'inventory_digest':sha(self.inventory)}

    def transfer(self,repo,owner_login):
        path=self.path(repo);self.call('POST',path+'/transfer',{'new_owner':owner_login})
        current=self.repo(repo['id'])
        if current['owner']['login']!=owner_login:
            require(owner_login==self.registry[str(repo['id'])]['custodian_login'],'TRANSFER_INCOMPLETE',503)
            self.call('POST',path+'/transfer/accept',client=self.custodian)
        current=self.repo(repo['id']);require(current['owner']['login']==owner_login,'TRANSFER_INCOMPLETE',503)
        return current

    def restrict(self,snapshot):
        rid=snapshot['repository_id'];cfg=self.registry[str(rid)];repo=self.repo(rid)
        if repo['owner']['id']==snapshot['owner_id']:
            require(self.snapshot(rid)==snapshot,'ACL_CHANGED',409)
            repo=self.transfer(repo,cfg['custodian_login'])
        require(repo['owner']['id']==cfg['custodian_id'] and repo['private'] is True and repo['name']==snapshot['name'],'PLATFORM_CONFLICT',409)
        known={r['id'] for r in snapshot['collaborators']}|{snapshot['owner_id']}
        for row in self.collabs(repo):
            require(row['id'] in known,'ACL_CHANGED',409)
            self.call('DELETE',self.path(repo)+'/collaborators/'+segment(row['login']))
        require(self.collabs(repo)==[],'RESTRICTION_INCOMPLETE',503)

    def quarantine(self,snapshot):
        """Compensation after a failed restore; never reports completion itself."""
        cfg=self.registry[str(snapshot['repository_id'])];repo=self.repo(snapshot['repository_id'])
        require(repo['private'] is True and repo['name']==snapshot['name'],'PLATFORM_CONFLICT',409)
        require(repo['owner']['id'] in [cfg['custodian_id'],snapshot['owner_id']],'PLATFORM_CONFLICT',409)
        if repo['owner']['id']!=cfg['custodian_id']:repo=self.transfer(repo,cfg['custodian_login'])
        known={r['id'] for r in snapshot['collaborators']}|{snapshot['owner_id']}
        for row in self.collabs(repo):
            require(row['id'] in known,'ACL_CHANGED',409)
            self.call('DELETE',self.path(repo)+'/collaborators/'+segment(row['login']))
        require(not self.collabs(repo),'RESTRICTION_INCOMPLETE',503)

    def desired(self,snapshot,cap):
        require(type(cap) is dict and cap.get(str(snapshot['owner_id']))=='admin','OWNER_AUTHORIZATION_REVOKED',409)
        owner=self.call('GET','/users/'+segment(snapshot['owner_login']))
        require(owner['id']==snapshot['owner_id'] and owner.get('active') is True and not owner.get('prohibit_login'),'OWNER_AUTHORIZATION_REVOKED',409)
        result=[]
        for row in snapshot['collaborators']:
            allowed=cap.get(str(row['id']))
            if allowed is None:continue
            require(allowed in RANK,'UNSUPPORTED_ACL',503)
            user=self.call('GET','/users/'+segment(row['login']))
            if user['id']!=row['id'] or user.get('active') is not True or user.get('prohibit_login'):continue
            permission=min([row['permission'],allowed],key=lambda x:RANK[x])
            result.append(dict(row,permission=permission))
        return result

    def restore(self,snapshot,cap):
        rid=snapshot['repository_id'];cfg=self.registry[str(rid)];desired=self.desired(snapshot,cap)
        repo=self.repo(rid)
        require(repo['private'] is True and repo['name']==snapshot['name'],'PLATFORM_CONFLICT',409)
        require(repo['owner']['id'] in [cfg['custodian_id'],snapshot['owner_id']],'PLATFORM_CONFLICT',409)
        require(all(row in desired or row['id']==cfg['custodian_id'] for row in self.collabs(repo)),'ACL_CHANGED',409)
        if repo['owner']['id']==cfg['custodian_id']:
            repo=self.transfer(repo,snapshot['owner_login'])
        # Transfer may add the former custodian as a collaborator. Remove that
        # service account before re-granting only the independently approved cap.
        for row in self.collabs(repo):
            require(row['id']==cfg['custodian_id'] or row in desired,'ACL_CHANGED',409)
            if row['id']==cfg['custodian_id']:self.call('DELETE',self.path(repo)+'/collaborators/'+segment(row['login']))
        for row in desired:self.call('PUT',self.path(repo)+'/collaborators/'+segment(row['login']),{'permission':row['permission']})
        require(self.collabs(repo)==desired,'RESTORE_INCOMPLETE',503)
        self.restore_plan=desired

    def verify(self,snapshot,mode):
        require(sha(self.inventory)==snapshot['inventory_digest'],'ENTRY_INVENTORY_CHANGED',409)
        proof=self.probe(snapshot,mode,self.restore_plan)
        require(set(proof['entries'])==set(self.inventory['enabled']),'ENTRY_VERIFICATION_FAILED',503)
        require(all(v.get('verified') is True for v in proof['entries'].values()),'ENTRY_VERIFICATION_FAILED',503)
        return {'repository_id':snapshot['repository_id'],'inventory_digest':snapshot['inventory_digest'],'complete':True,
                'entries':proof['entries'],'closed_entries':self.inventory['closed'],'restore_acl_digest':sha(self.restore_plan) if mode=='restored' else None}
