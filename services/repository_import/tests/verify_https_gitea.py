"""Disposable real HTTPS Git credentials -> locked Gitea integration.

GitHub is a local authenticated smart-HTTP protocol fixture, NOT live GitHub.
No external credentials, production services or imported programs are used.
"""
import base64
from contextlib import contextmanager
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import ssl
import subprocess
import tempfile
import threading
import time
import urllib.request
from unittest.mock import patch

from services.repository_import import service


def command(args, data=None, timeout=60):
    r = subprocess.run(args, input=data, capture_output=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError('fixture command failed: ' + args[0])
    return r.stdout.decode().strip()


@contextmanager
def fixture(*,custom_assets=None,extension=None,login_receipt=None):
    if os.getuid() not in (0,1000):
        raise RuntimeError('fixture controller requires uid1000 or root')
    name = 'luojia-import-test-' + secrets.token_hex(6)
    created = False
    server = thread = None
    with tempfile.TemporaryDirectory(prefix=name) as directory:
        root = Path(directory);root.chmod(0o755)
        data = root/'data';data.mkdir(mode=0o755)
        ini = data/'app.ini'
        ini.write_text(f'''APP_NAME = Import isolated test
RUN_USER = git
WORK_PATH = /var/lib/gitea
[database]
DB_TYPE = sqlite3
PATH = /var/lib/gitea/gitea.db
[server]
HTTP_ADDR = 0.0.0.0
HTTP_PORT = 3000
ROOT_URL = http://localhost:3000/
LOCAL_ROOT_URL = http://127.0.0.1:3000/
DISABLE_SSH = true
LFS_START_SERVER = false
[repository]
ROOT = /var/lib/gitea/git/repositories
DEFAULT_BRANCH = main
[security]
INSTALL_LOCK = true
SECRET_KEY = {secrets.token_hex(32)}
INTERNAL_TOKEN = {secrets.token_hex(32)}
DISABLE_GIT_HOOKS = true
DISABLE_WEBHOOKS = true
IMPORT_LOCAL_PATHS = false
[service]
DISABLE_REGISTRATION = true
[actions]
ENABLED = false
[git]
HOME_PATH = /var/lib/gitea/git-home
[log]
LEVEL = Error
''')
        if os.getuid() == 0:
            os.chown(data,1000,1000);os.chown(ini,1000,1000)
        ini.chmod(0o600)
        if custom_assets:
            for relative,content in custom_assets.items():
                target=data/'custom'/relative
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(content)
        image=json.loads((Path(__file__).resolve().parents[3]/'infra/platform/images.lock.json').read_text())['images']['gitea']['ref']
        try:
            command(['docker','create','--name',name,'--label','org.luojia.task=private-import-test',
                     '--user','1000:1000','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges:true',
                     '--memory','768m','--cpus','1','--pids-limit','128','--tmpfs','/tmp:size=128m,mode=1777',
                     '-p','127.0.0.1::3000','-v',str(data)+':/var/lib/gitea',
                     '--entrypoint','/usr/local/bin/gitea',image,'-c','/var/lib/gitea/app.ini','web'])
            created=True;command(['docker','start',name])
            port=int(command(['docker','port',name,'3000/tcp']).rsplit(':',1)[1])
            origin=f'http://127.0.0.1:{port}'
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for _ in range(60):
                try:
                    with opener.open(origin+'/api/healthz',timeout=2) as r:
                        if r.status==200:break
                except Exception:time.sleep(.5)
            else:
                captured=subprocess.run(['docker','logs',name],capture_output=True,text=True)
                logs=(captured.stdout+captured.stderr).lower()
                hint=next((value for value in ['appsuburl','template','permission denied','database','listen tcp','panic'] if value in logs),'unknown')
                raise RuntimeError('fixture Gitea health timeout: '+hint)
            def cli(args):return command(['docker','exec',name,'/usr/local/bin/gitea','-c','/var/lib/gitea/app.ini','admin','user',*args])
            receipt=cli(['create','--username','importer','--email','importer@example.invalid','--random-password','--must-change-password=false'])
            if login_receipt is not None:
                import re
                login_receipt['password']=re.findall(r"^generated random password is '(.*)'$",receipt,re.M)[0]
            platform_token=cli(['generate-access-token','--username','importer','--token-name','fixture','--scopes','write:user,write:repository','--raw'])
            target_tokens={platform_token}
            if login_receipt is not None:
                login_receipt['worker_token']=cli(['generate-access-token','--username','importer','--token-name','sync-worker','--scopes','read:user,write:repository','--raw'])
                target_tokens.add(login_receipt['worker_token'])
            source_token=secrets.token_hex(24)
            cert=root/'ca.pem';key=root/'key.pem'
            command(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost',
                     '-addext','subjectAltName=IP:127.0.0.1','-keyout',str(key),'-out',str(cert)])
            key.chmod(0o600)
            source=root/'source.git';command(['git','init','--bare',str(source)])
            blob=command(['git','--git-dir='+str(source),'hash-object','-w','--stdin'],b'fixture README data\n')
            tree=command(['git','--git-dir='+str(source),'mktree'],f'100644 blob {blob}\tREADME.md\n'.encode())
            oid=command(['git','-c','user.name=Fixture','-c','user.email=f@example.invalid','--git-dir='+str(source),'commit-tree',tree],b'fixture data\n')
            for ref in ['refs/heads/main','refs/heads/secondary','refs/tags/v1']:
                command(['git','--git-dir='+str(source),'update-ref',ref,oid])
            observations=[]; source_status=[None]
            backend=str(Path(command(['git','--exec-path']))/'git-http-backend')
            class Handler(BaseHTTPRequestHandler):
                protocol_version='HTTP/1.0'
                def log_message(self,*args):pass
                def handle_git(self):
                    body=self.rfile.read(int(self.headers.get('Content-Length','0')))
                    if extension is not None:
                        response=extension(self.command,self.path,dict(self.headers),body)
                        if response is not None:
                            status,headers,payload=response
                            self.send_response(status)
                            for k,v in headers:
                                if k.lower() not in ('content-length','transfer-encoding','connection'):self.send_header(k,v)
                            self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload);return
                    if self.path.startswith('/source.git'):
                        expected='Basic '+base64.b64encode(('x-access-token:'+source_token).encode()).decode()
                        supplied=self.headers.get('Authorization','')
                        # Only booleans are retained; never headers/tokens in reports.
                        if supplied!=expected:
                            if supplied.startswith('Basic '):
                                decoded=base64.b64decode(supplied[6:]).decode()
                                if decoded.partition(':')[2] in target_tokens:observations.append('platform_credential_to_source')
                            observations.append('source_challenge')
                            self.send_response(401);self.send_header('WWW-Authenticate','Basic realm="fixture"');self.send_header('Content-Length','0');self.end_headers();return
                        observations.append('source_authenticated')
                        if 'git-receive-pack' in self.path:
                            self.send_response(403);self.send_header('Content-Length','0');self.end_headers();return
                        if source_status[0] is not None:
                            self.send_response(source_status[0]);self.send_header('Content-Length','0');self.end_headers();return
                        path,_,query=self.path.partition('?')
                        env={'PATH':os.defpath,'HOME':str(root),'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':os.devnull,
                             'GIT_PROJECT_ROOT':str(root),'GIT_HTTP_EXPORT_ALL':'1','PATH_INFO':path,'QUERY_STRING':query,
                             'REQUEST_METHOD':self.command,'CONTENT_TYPE':self.headers.get('Content-Type',''),
                             'CONTENT_LENGTH':str(len(body)),'REMOTE_USER':'fixture'}
                        r=subprocess.run([backend],env=env,input=body,capture_output=True,timeout=15)
                        head,_,payload=r.stdout.partition(b'\r\n\r\n')
                        headers=[];status=200
                        for line in head.decode().splitlines():
                            k,_,v=line.partition(':')
                            if k.lower()=='status':status=int(v.strip().split()[0])
                            else:headers.append((k,v.strip()))
                        self.send_response(status)
                        for k,v in headers:self.send_header(k,v)
                        self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload)
                    else:
                        authorization=self.headers.get('Authorization','')
                        if authorization:
                            scheme,_,value=authorization.partition(' ')
                            if scheme.lower()=='basic':
                                decoded=base64.b64decode(value).decode()
                                own=decoded.partition(':')[0]=='importer' and decoded.partition(':')[2] in target_tokens
                            else:
                                own=scheme.lower() in ('token','bearer') and value in target_tokens
                            observations.append('target_own_credential' if own else 'target_wrong_credential')
                        conn=http.client.HTTPConnection('127.0.0.1',port,timeout=15)
                        headers={k:v for k,v in self.headers.items() if k.lower() not in ['host','connection','content-length']}
                        headers['Host']=self.headers.get('Host','')
                        headers['X-Forwarded-Proto']='https'
                        headers['X-Forwarded-Host']=self.headers.get('Host','')
                        conn.request(self.command,self.path,body=body,headers=headers)
                        r=conn.getresponse();payload=r.read();self.send_response(r.status)
                        for k,v in r.getheaders():
                            if k.lower() not in ['transfer-encoding','connection','content-length']:self.send_header(k,v)
                        self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload);conn.close()
                do_GET=handle_git
                do_POST=handle_git
                do_PUT=handle_git
            class FixtureServer(ThreadingHTTPServer):
                def handle_error(self,request,client_address):
                    # Browser live connections may reset during fixture reload/teardown.
                    # Never dump request headers, bodies or token-bearing stack locals.
                    pass
            server=FixtureServer(('127.0.0.1',0),Handler)
            context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.load_cert_chain(cert,key)
            server.socket=context.wrap_socket(server.socket,server_side=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            https=f'https://127.0.0.1:{server.server_port}'
            if custom_assets:
                ini.write_text(ini.read_text().replace('ROOT_URL = http://localhost:3000/','ROOT_URL = '+https+'/'))
                command(['docker','restart',name])
                # Docker can reassign an automatically published host port on
                # restart. The test TLS proxy must use the new backend binding.
                port=int(command(['docker','port',name,'3000/tcp']).rsplit(':',1)[1])
                origin=https
                opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),
                    urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=cert)))
                for _ in range(60):
                    try:
                        with opener.open(origin+'/api/healthz',timeout=2) as r:
                            if r.status==200:break
                    except Exception as error:
                        if os.environ.get('SYNC_FIXTURE_DEBUG'):print('fixture reload health '+type(error).__name__,file=__import__('sys').stderr)
                        time.sleep(.5)
                else:raise RuntimeError('fixture Gitea reload timeout')
            def api(method,path,value=None):
                req=urllib.request.Request(origin+'/api/v1'+path,data=None if value is None else json.dumps(value).encode(),
                    headers={'Authorization':'token '+platform_token,'Content-Type':'application/json'},method=method)
                with opener.open(req,timeout=10) as r:return json.load(r)
            def target_refs(repo):
                return command(['docker','exec','--user','1000:1000',name,'git',
                                '--git-dir=/var/lib/gitea/git/repositories/importer/'+repo+'.git',
                                'for-each-ref','--format=%(objectname) %(refname)'])
            yield root,https,str(cert),source_token,platform_token,source,observations,api,source_status,target_refs
        finally:
            if server is not None:server.shutdown();server.server_close()
            if thread is not None:thread.join(timeout=5)
            if created:
                info=json.loads(command(['docker','inspect',name]))[0]
                assert info['Config']['Labels']['org.luojia.task']=='private-import-test'
                command(['docker','rm','-f',name])


def verify():
    checks=[]
    def check(name,value):
        checks.append({'id':name,'result':'PASS' if value else 'FAIL'})
        if not value:raise RuntimeError(name)
    with fixture() as (root,https,ca,read_token,write_token,source,seen,api,source_status,target_refs):
        jobs=root/'jobs';jobs.mkdir(mode=0o700)
        original=service._run; race_next=[False]
        # Substitute only the GitHub host with our HTTPS private Git protocol fixture.
        def transport(cmd,env,timeout):
            if 'clone' in cmd and race_next[0]:
                race_next[0]=False
                api('POST','/repos/importer/race/contents/user.txt',
                    {'content':base64.b64encode(b'concurrent user data\n').decode(),'message':'concurrent write'})
            cmd=[https+'/source.git' if x=='https://github.com/fixture/private.git' else x for x in cmd]
            return original(cmd,env,timeout)
        def invoke(name,token=read_token,trust=True):
            with patch.object(service,'_run',side_effect=transport):
                return service.import_repository('https://github.com/fixture/private.git',token,'importer/'+name,
                    platform_url=https,target_username='importer',target_token=write_token,ca_file=ca if trust else None,work_root=jobs,timeout=30)
        api('POST','/user/repos',{'name':'destination','private':True,'auto_init':False})
        result=invoke('destination');check('authenticated-https-import-to-real-gitea',result['ok'])
        check('github-protocol-fixture-challenged-and-authenticated','source_challenge' in seen and 'source_authenticated' in seen)
        check('target-only-receives-its-own-credential','target_own_credential' in seen and 'target_wrong_credential' not in seen)
        for _ in range(60):
            repo=api('GET','/repos/importer/destination')
            if not repo['empty']:break
            time.sleep(.5)
        check('private-target-has-code',repo['private'] and not repo['empty'])
        branches=api('GET','/repos/importer/destination/branches');check('all-branches-arrived',{b['name'] for b in branches}=={'main','secondary'})
        tags=api('GET','/repos/importer/destination/tags');check('tags-arrived',{t['name'] for t in tags}=={'v1'})
        api('POST','/user/repos',{'name':'denied','private':True,'auto_init':False})
        result=invoke('denied','invalid-synthetic-token');check('real-https-auth-rejection',result['code']=='AUTH_FAILED')
        check('invalid-secret-redacted','invalid-synthetic-token' not in str(result))
        for status,code in [(403,'PERMISSION_DENIED'),(404,'NOT_FOUND_OR_NO_ACCESS')]:
            source_status[0]=status
            result=invoke('denied')
            check('real-https-'+str(status),result['code']==code)
        source_status[0]=None
        result=invoke('denied',trust=False)
        check('untrusted-ca-not-bypassed',result['code']=='NETWORK_ERROR')
        api('POST','/user/repos',{'name':'race','private':True,'auto_init':False})
        race_next[0]=True
        result=invoke('race')
        check('real-gitea-concurrent-write-rejected',not result['ok'] and result['code'] in ['TARGET_CHANGED','PUSH_REJECTED'])
        content=api('GET','/repos/importer/race/contents/user.txt')
        check('real-gitea-concurrent-data-preserved',base64.b64decode(content['content'])==b'concurrent user data\n')
        check('real-gitea-rejection-is-atomic',len(target_refs('race').splitlines())==1)
        command(['git','--git-dir='+str(source),'update-ref','refs/pull/1/head',command(['git','--git-dir='+str(source),'rev-parse','refs/heads/main'])])
        api('POST','/user/repos',{'name':'provider-refs','private':True,'auto_init':False})
        result=invoke('provider-refs')
        check('provider-refs-complete-or-rejected',result['ok'] or (result['stage']=='push' and result['code']=='PUSH_REJECTED'))
        if not result['ok']:
            check('provider-rejection-has-no-partial-refs',not target_refs('provider-refs'))
        check('all-temporary-mirrors-removed',list(jobs.iterdir())==[])
    return {'scope':'local private HTTPS GitHub protocol fixture -> real locked Gitea over verified TLS; not live GitHub',
            'checks':checks,'cleanup':'PASS','result':'PASS'}


if __name__=='__main__':
    try:print(json.dumps(verify(),indent=2))
    except Exception as error:
        # Never publish raw Git stderr, commands, request headers or credentials.
        print(json.dumps({'result':'FAIL','error_type':type(error).__name__,'check':str(error) if isinstance(error,RuntimeError) else 'fixture setup or transport'}));raise SystemExit(1)
