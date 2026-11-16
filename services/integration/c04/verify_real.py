"""Operator-only C04 queue/event/mTLS checks on a NEW disposable B02-pinned stack.

No target URL or credential is accepted. Never operates on the maintenance stack.
"""
import argparse
from datetime import datetime, timezone
import platform
import hashlib
import html
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import traceback
import threading
from werkzeug.serving import make_server, WSGIRequestHandler
from urllib.parse import urlencode, urlsplit, parse_qs

from cryptography.fernet import Fernet
import requests
import psycopg
from sqlalchemy import text

from c04.app import create_app
from c03.app import db, Grant, PREFIX
from c04.ledger import Worker,sha
from exercise import exercise
sys.path.insert(0,str(Path(__file__).resolve().parent/"tests"))
from certificates import certificates
from luojia_gitea.verify_real import make_profile, FixtureAPI, manage, successful

ROOT = Path(__file__).resolve().parents[3]
LOCAL = ROOT/'services/integration/.local'


class Form(HTMLParser):
    def __init__(self, markup):
        super().__init__(); self.values = {}; self.action = None; self.feed(markup)

    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if tag=='form' and '/login/oauth/grant' in attrs.get('action',''):
            self.action=attrs['action']
        if tag=='meta' and attrs.get('name')=='_csrf':
            self.values['_csrf']=attrs.get('content','')
        if tag=='input' and attrs.get('name') and attrs.get('type') not in ('submit','password'):
            self.values[attrs['name']]=attrs.get('value','')


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0)); return sock.getsockname()[1]


def verify():
    if subprocess.run(['git','diff','--quiet','HEAD','--','services/integration/c04','services/integration/c03','services/integration/luojia_gitea','infra/platform'],cwd=ROOT).returncode:
        raise RuntimeError('SOURCE_TREE_DIRTY')
    LOCAL.mkdir(mode=0o700,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='c02-c03-',dir=LOCAL))
    project='luojia-c02-'+secrets.token_hex(6)
    port,integration_port=free_port(),free_port()
    origin=f'https://localhost:{port}'
    initial=successful(manage.run(['docker','ps','-q']),'ENGINE_REQUIRED').split()
    report={'task_id':'T-C04','result':'FAIL','scope':'Real PostgreSQL/Gitea OAuth plus HTTPS task/event and mTLS worker channels; controller-generated fixed reports, no CI/scanner execution',
            'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
            'checked_at_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),
            'cases':[],'images':manage.image_refs(manage.load_lock()),'project':project}
    tracked=subprocess.check_output(['git','ls-files','services/integration/c04','services/integration/c03/c03'],cwd=ROOT,text=True).splitlines()
    tracked=[p for p in tracked if not p.endswith('/README.md') and not p.endswith('/check_delivery.py')]
    report['source_sha256']={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in tracked}
    config_path=folder/'compose.json'
    attempted=False
    web_server=None
    web_thread=None
    browser_clients=[]
    def check(name,condition):
        report['cases'].append({'case':name,'result':'PASS' if condition else 'FAIL'})
        if not condition: raise RuntimeError(name)

    def compose(args,timeout=120):
        return manage.run(['docker','compose','--env-file','/dev/null','--project-name',project,
                           '-f',str(config_path),*args],timeout=timeout)

    try:
        profile=make_profile(folder,project,port)
        # Scoped deviations from C02: enable OAuth/login on this disposable instance,
        # and connect the controller to its owned internal database bridge; no DB ports.
        ini=(folder/'app.ini').read_text().replace('[oauth2]\nENABLED = false','[oauth2]\nENABLED = true')
        (folder/'app.ini').write_text(ini)
        caddy=(folder/'Caddyfile').read_text().replace('@api path /api/v1/* /swagger.v1.json',
            '@api path /api/v1/* /swagger.v1.json /user/login /login/oauth/* /user/settings/applications*')
        (folder/'Caddyfile').write_text(caddy); (folder/'Caddyfile').chmod(0o644)
        # B02 service processes use UID1000; the controller may be root on ECS.
        # Keep parent directory0700; expose only exact bind-mounted files to that UID.
        if os.geteuid() == 0:
            for path in [folder/'app.ini', *(folder/'secrets').iterdir()]:
                os.chown(path, 1000, 1000)
            (manage.ROOT/'postgres-init.sh').chmod(0o755)
        elif os.geteuid() != 1000:
            raise RuntimeError('CONTROLLER_UID_MUST_MATCH_B02_UID1000')
        for service in profile['services'].values():
            check('bounded-service-'+service['image'].split('@')[0].split('/')[-1],
                  service['read_only'] and service['cap_drop']==['ALL'] and not service.get('privileged') and
                  all(p['host_ip']=='127.0.0.1' for p in service.get('ports',[])))
        manage.private_file(config_path,json.dumps(profile))
        check('no-preexisting-project',not successful(manage.run(['docker','ps','-aq','--filter','label=com.docker.compose.project='+project]),'INSPECT').strip())
        attempted=True
        started=compose(['up','-d','--wait','--wait-timeout','180'],240)
        if started.returncode:
            logs=compose(['logs','--no-color','--tail','20','postgres','gitea','caddy'])
            report['startup_errors']=[line[:400] for line in logs.stdout.splitlines() if any(term in line.lower() for term in ['permission denied','read-only file','fatal:','no such file'])]
        successful(started,'C03_STACK_START_FAILED')
        successful(compose(['cp','caddy:/data/caddy/pki/authorities/local/root.crt',str(folder/'ca.crt')]),'CA_EXPORT')
        report['profile_sha256']=hashlib.sha256(json.dumps(profile,sort_keys=True).encode()).hexdigest()
        report['gitea_config_sha256']=hashlib.sha256((folder/'app.ini').read_bytes()).hexdigest()
        ids=successful(compose(['ps','--all','--quiet']),'INSPECT_RUNTIME').split()
        runtime=json.loads(successful(manage.run(['docker','inspect',*ids]),'INSPECT_RUNTIME'))
        check('three-owned-services',len(runtime)==3 and all(c['Config']['Labels']['com.docker.compose.project']==project for c in runtime))
        report['runtime']=[]
        for container in runtime:
            h=container['HostConfig']
            check('runtime-'+container['Config']['Labels']['com.docker.compose.service'],h['ReadonlyRootfs'] and not h['Privileged'] and h['CapDrop']==['ALL'] and h['Memory']>0 and h['PidsLimit']>0)
            report['runtime'].append({'image':container['Config']['Image'],'readonly_root':h['ReadonlyRootfs'],'privileged':h['Privileged'],'cap_drop':h['CapDrop'],'memory':h['Memory'],'pids':h['PidsLimit']})
        pg_container=next(c for c in runtime if c['Config']['Labels']['com.docker.compose.service']=='postgres')
        pg_host=pg_container['NetworkSettings']['Networks'][project+'_data']['IPAddress']
        pgport=5432
        check('owned-internal-database-address',bool(pg_host) and not pg_container['HostConfig'].get('PortBindings'))
        api=FixtureAPI(origin+'/api/v1',str(folder/'ca.crt'))
        check('gitea-version',api.call('GET','/version')['version']=='28.3.0')
        passwords={}; tokens={}
        for name in ['c03-owner','c03-reader','c03-outsider']:
            output=successful(compose(['exec','-T','gitea','/usr/local/bin/gitea','-c','/etc/gitea/app.ini','admin','user','create',
                '--username',name,'--email',name+'@example.invalid','--random-password','--random-password-length','40','--must-change-password=false']),'CREATE_USER')
            passwords[name]=re.search(r"generated random password is '(.*)'",output)[1]
            result=api.call('POST','/users/'+name+'/tokens',{'name':'c03-setup','scopes':['write:user','write:repository']},basic=(name,passwords[name]))
            tokens[name]=result.get('sha1') or result.get('token')
        repo=api.call('POST','/user/repos',{'name':'c03-private','private':True,'auto_init':True,'default_branch':'main'},token=tokens['c03-owner'])
        api.call('PUT','/repos/c03-owner/c03-private/collaborators/c03-reader',{'permission':'read'},token=tokens['c03-owner'],expected=(204,))
        public=f'https://localhost:{integration_port}'; callback=public+PREFIX+'/auth/callback'
        registered=api.call('POST','/user/applications/oauth2',{'name':'C03 disposable','redirect_uris':[callback],'confidential_client':True},token=tokens['c03-owner'])
        password=(folder/'secrets/integration_db_password').read_text().strip()
        head=api.call('GET','/repos/c03-owner/c03-private/branches/main',token=tokens['c03-owner'])['commit']['id']
        commit_shape=api.call('GET','/repos/c03-owner/c03-private/git/commits/'+head,token=tokens['c03-owner'])
        report['gitea_shapes']={'commit_keys':sorted(commit_shape),'tree_type':type(commit_shape.get('tree')).__name__,'tree_keys':sorted(commit_shape['tree']) if isinstance(commit_shape.get('tree'),dict) else [],'owner_keys':sorted(repo.get('owner',{}))}
        payload=b'C04 reviewed fixed input; no repository code execution.\n'
        input_file=folder/'approved-input.bin';input_file.write_bytes(payload);input_file.chmod(0o600)
        certs=certificates(folder/'worker-tls')
        plan={'kind':'secret','input_file':str(input_file),'input_digest':sha(payload),
              'config_digest':sha((ROOT/'infra/runner/controller-dependency.lock.json').read_bytes()),
              'tool_digest':sha((ROOT/'services/scanner/luojia_scanner/profiles/profile.lock.json').read_bytes()),
              'rules_digest':sha((ROOT/'services/scanner/luojia_scanner/profiles/secret-v1.toml').read_bytes()),
              'workflow_digest':sha((ROOT/'infra/runner/actions_policy.py').read_bytes()),'full_intelligence_verified':False}
        registry={'instance_id':'gitea-c04-demo','repositories':{str(repo['id']):{'branch':'main','approved_commits':[head]}},
                  'profiles':{'platform-default':plan},'hook':{'id':'c04-hook','repository_id':repo['id'],'profile':'platform-default','kind':'secret'},
                  'workers':[{'id':'c04-worker','fingerprint':certs['worker']['fingerprint'],'profiles':['platform-default']}]}
        hook_key=secrets.token_bytes(32)
        event_credential=api.call('POST','/users/c03-owner/tokens',{'name':'c04-event-readonly','scopes':['read:user','read:repository']},basic=('c03-owner',passwords['c03-owner']))
        event_token=event_credential.get('sha1') or event_credential.get('token')
        app=create_app(dict(C04_REGISTRY=registry,C04_EVENT_TOKEN=event_token,C04_HOOK_KEYS=[{'key':hook_key,'expires':int(time.time())+3600}],SECRET_KEY=secrets.token_hex(32),C03_TOKEN_KEY=Fernet.generate_key(),
            C03_SESSION_DIR=str(folder/'sessions'),C03_PUBLIC_ORIGIN=public,C03_GITEA_ORIGIN=origin,
            C03_CLIENT_ID=registered['client_id'],C03_CLIENT_SECRET=registered['client_secret'],C03_CA_FILE=str(folder/'ca.crt'),
            SQLALCHEMY_DATABASE_URI=f'postgresql+psycopg://integration:{password}@{pg_host}:{pgport}/integration'))
        initialized=app.test_cli_runner().invoke(args=['init-c04-db'])
        if initialized.exit_code:
            failure=initialized.exception
            cause=getattr(failure,'orig',failure)
            report['migration_error']={'type':type(failure).__name__,'cause_type':type(cause).__name__,'sqlstate':getattr(cause,'sqlstate',None),
                'categories':[word for word in ['connection refused','timeout','permission denied','schema','unrecognized','does not exist'] if word in str(cause).lower()],
                'trace':[{'file':Path(t.filename).name,'line':t.lineno,'function':t.name} for t in traceback.extract_tb(failure.__traceback__)]}
        check('postgres-migrate',initialized.exit_code==0)
        check('postgres-migrate-idempotent',app.test_cli_runner().invoke(args=['init-c04-db']).exit_code==0)
        with app.app_context():
            row=db.session.execute(text('SELECT current_user, rolsuper, rolcreatedb, rolcreaterole FROM pg_roles WHERE rolname=current_user')).one()
            check('independent-least-privilege-db',row[0]=='integration' and not any(row[1:]))
        denied=False
        try:
            with psycopg.connect(host=pg_host,port=pgport,user='integration',password=password,dbname='gitea',connect_timeout=5):
                pass
        except psycopg.OperationalError as exc:
            denied=exc.sqlstate in (None,'42501') and 'permission denied' in str(exc).lower()
        check('integration-cannot-connect-gitea-db',denied)
        for suffix in ['crt','key']:
            successful(compose(['cp','caddy:/data/caddy/certificates/local/localhost/localhost.'+suffix,str(folder/('tls.'+suffix))]),'EXPORT_DISPOSABLE_TLS')
        class QuietHandler(WSGIRequestHandler):
            def log(self, *args, **kwargs): pass
        web_server=make_server('127.0.0.1',integration_port,app,threaded=True,
                               ssl_context=(str(folder/'tls.crt'),str(folder/'tls.key')),request_handler=QuietHandler)
        web_thread=threading.Thread(target=web_server.serve_forever,daemon=True); web_thread.start()
        def browser_client():
            client=requests.Session(); client.trust_env=False; client.verify=str(folder/'ca.crt')
            browser_clients.append(client); return client
        def get(client,path,**kwargs): return client.get(public+PREFIX+path,timeout=10,allow_redirects=False,**kwargs)
        def post(client,path,**kwargs): return client.post(public+PREFIX+path,timeout=10,allow_redirects=False,**kwargs)
        check('real-https-health',get(browser_client(),'/health').status_code==200)
        check('real-https-readiness',get(browser_client(),'/readiness').status_code==200)
        def login(name):
            client=browser_client()
            start=get(client,'/auth/login'); check('login-start-'+name,start.status_code==302)
            with requests.Session() as browser:
                browser.trust_env=False; browser.verify=str(folder/'ca.crt')
                page=browser.get(origin+'/user/login',timeout=10)
                form=Form(page.text).values
                form.update(user_name=name,password=passwords[name])
                response=browser.post(origin+'/user/login',data=form,timeout=10,allow_redirects=False)
                check('native-user-login-'+name,response.status_code in (302,303))
                consent=browser.get(start.headers['Location'],timeout=10,allow_redirects=False)
                if consent.status_code==200:
                    grant_form=Form(consent.text)
                    check('native-grant-form-'+name,grant_form.action=='/login/oauth/grant')
                    fields=grant_form.values; fields['granted']='true'
                    consent=browser.post(origin+'/login/oauth/grant',data=fields,timeout=10,allow_redirects=False)
                check('native-oauth-consent-'+name,consent.status_code in (302,303) and consent.headers.get('Location','').startswith(callback+'?'))
                target=urlsplit(consent.headers['Location'])
                response=get(client,'/auth/callback?'+target.query)
                check('real-code-exchange-'+name,response.status_code==302)
                check('callback-replay-'+name,get(client,'/auth/callback?'+target.query).status_code==400)
            check('session-identity-'+name,get(client,'/session').status_code==200)
            return client
        reader=login('c03-reader'); outsider=login('c03-outsider')
        report['c04']=exercise(app,reader,outsider,api,tokens,repo,head,folder,certs,hook_key,check)
        path='/repositories/'+str(repo['id'])+'/access'
        with app.app_context():
            grant=db.session.scalar(db.select(Grant).where(Grant.user_id==api.call('GET','/user',token=tokens['c03-reader'])['id']))
            read_token=app.extensions['c03_cipher'].decrypt(grant.token).decode()
        scope_probe=requests.Session(); scope_probe.trust_env=False; scope_probe.verify=str(folder/'ca.crt')
        scope_result=scope_probe.post(origin+'/api/v1/user/repos',json={'name':'c03-oauth-scope-denied','private':True},headers={'Authorization':'Bearer '+read_token},timeout=10,allow_redirects=False)
        check('oauth-read-scope-cannot-write',scope_result.status_code==403)
        scope_probe.close()
        check('reader-access',get(reader,path).status_code==200)
        check('reader-no-write',get(reader,path).json()['permissions']['push'] is False)
        check('cross-user-private-hidden',get(outsider,path).status_code==404)
        check('anonymous-rejected',get(browser_client(),path).status_code==401)
        check('forged-identity',get(outsider,path,headers={'X-User-ID':'1'}).status_code==400)
        api.call('DELETE','/repos/c03-owner/c03-private/collaborators/c03-reader',token=tokens['c03-owner'],expected=(204,))
        check('same-session-acl-revocation',get(reader,path).status_code==404)
        csrf=get(reader,'/session').json()['csrf_token']
        check('csrf-missing-denied',post(reader,'/auth/logout').status_code==403)
        check('csrf-cross-origin-denied',post(reader,'/auth/logout',headers={'X-CSRF-Token':csrf,'Origin':'https://other.example'}).status_code==403)
        check('logout',post(reader,'/auth/logout',headers={'X-CSRF-Token':csrf,'Origin':public}).status_code==204)
        check('logged-out-rejected',get(reader,'/session').status_code==401)
        # Native user revokes the actual grant, not a substituted invalid token.
        revoked=api.call('DELETE','/user/applications/oauth2/'+str(registered['id']),token=tokens['c03-owner'],expected=(204,))
        check('same-oauth-grant-revoked',get(outsider,'/session').status_code==401)
        owner_app=api.call('POST','/user/applications/oauth2',{'name':'C03 outage','redirect_uris':[callback],'confidential_client':True},token=tokens['c03-owner'])
        app.config['C03_CLIENT_ID']=owner_app['client_id']; app.config['C03_CLIENT_SECRET']=owner_app['client_secret']
        live=login('c03-owner')
        csrf=get(live,'/session').json()['csrf_token']
        successful(compose(['stop','gitea']),'STOP_DISPOSABLE_GITEA')
        check('gitea-offline-fails-closed',get(live,'/session').status_code==503)
        check('gitea-offline-readiness',get(live,'/readiness').status_code==503)
        check('gitea-offline-logout',post(live,'/auth/logout',headers={'X-CSRF-Token':csrf,'Origin':public}).status_code==204)
        check('gitea-offline-logged-out',get(live,'/session').status_code==401)
        successful(compose(['start','gitea']),'RESTART_DISPOSABLE_GITEA')
        report['result']='PASS'
    except Exception as exc:
        # Never serialize arbitrary exception strings containing credential-bearing URLs.
        report['error_type']=type(exc).__name__
        if hasattr(exc,'code'): report['error_code']=exc.code
        report['error_trace']=[{'file':Path(t.filename).name,'line':t.lineno,'function':t.name} for t in traceback.extract_tb(exc.__traceback__)]
        if isinstance(exc,RuntimeError): report['error_case']=str(exc)
    finally:
        if web_server is not None:
            web_server.shutdown(); web_server.server_close(); web_thread.join(timeout=10)
        for client in browser_clients: client.close()
        if attempted:
            stopped=compose(['down','--volumes','--remove-orphans'],120)
            leftovers=[]
            for kind in ['container','network','volume']:
                args=['docker',kind,'ls','-q','--filter','label=com.docker.compose.project='+project]
                if kind=='container': args.insert(3,'--all')
                found=manage.run(args)
                if found.returncode or found.stdout.strip(): leftovers.append(kind)
            report['cleanup']='PASS' if stopped.returncode==0 and not leftovers else 'FAIL'
        else: report['cleanup']='NOT_STARTED'
        current=successful(manage.run(['docker','ps','-q']),'ENGINE_INSPECT').split()
        report['original_containers_preserved']=set(initial).issubset(current)
        if report['cleanup']!='PASS' or not report['original_containers_preserved']: report['result']='FAIL'
        shutil.rmtree(folder)
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--allow-disposable-write',action='store_true'); parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    if not args.allow_disposable_write: parser.error('Explicit disposable fixture write required')
    result=verify(); args.report.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['result','cleanup','original_containers_preserved']},sort_keys=True))
    sys.exit(0 if result['result']=='PASS' else 1)
