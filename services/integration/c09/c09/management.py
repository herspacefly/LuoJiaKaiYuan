"""Private control-plane client. Never instantiate in the browser application.

Reuse C02 origin/path/TLS/credential confinement; add only required write verbs,
204 handling, and no retry/redirect for side-effecting requests.
"""
import json
import re
from luojia_gitea.client import Client,GiteaError
from c04.ledger import strict_json


class ManagementClient(Client):
    def request(self,method,path,*,payload=None,params=None):
        allowed=(method=='GET' and re.fullmatch(r'/(repositories/[0-9]+|users/[A-Za-z0-9_.-]+|repos/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/collaborators(?:/[A-Za-z0-9_.-]+/permission)?)',path)) or (
            method=='POST' and re.fullmatch(r'/repos/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/transfer(?:/accept)?',path)) or (
            method in ['PUT','DELETE'] and re.fullmatch(r'/repos/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/collaborators/[A-Za-z0-9_.-]+',path))
        if not allowed:raise GiteaError('METHOD_NOT_SUPPORTED')
        url=self._url(path,params or {})
        token=self._token_provider()
        if type(token) is not str or not re.fullmatch('[A-Za-z0-9_.-]{1,4096}',token):raise GiteaError('INVALID_CREDENTIAL')
        raw=None if payload is None else json.dumps(payload,allow_nan=False).encode()
        if raw is not None and len(raw)>65536:raise GiteaError('REQUEST_TOO_LARGE')
        headers={'Authorization':'token '+token,'Accept':'application/json','Content-Type':'application/json'}
        response=self._transport(method,url,headers,raw,self.timeout,self.max_bytes)
        if len(response.body)>self.max_bytes:raise GiteaError('RESPONSE_TOO_LARGE')
        if response.status not in [200,201,202,204]:raise GiteaError('CONTROL_REQUEST_REJECTED',response.status)
        if response.status==204:return None,{}
        if not any(k.lower()=='content-type' and v.split(';')[0].strip()=='application/json' for k,v in response.headers.items()):raise GiteaError('INVALID_CONTENT_TYPE')
        return strict_json(response.body),response.headers
