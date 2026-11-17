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

from c09.app import create_app
from c03.app import db, Grant, PREFIX
from c04.ledger import Worker,sha
from real_exercise import exercise
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'c04/tests'))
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
    if subprocess.run(['git','diff','--quiet','HEAD','--','services/integration/c09','services/integration/c03','services/integration/c04/c04','services/integration/luojia_gitea','infra/platform'],cwd=ROOT).returncode:
        raise RuntimeError('SOURCE_TREE_DIRTY')
    LOCAL.mkdir(mode=0o700,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix='c02-c03-',dir=LOCAL))
    project='luojia-c02-'+secrets.token_hex(6)
    port,integration_port=free_port(),free_port();ssh_port=free_port()
    origin=f'https://localhost:{port}'
    initial=successful(manage.run(['docker','ps','-q']),'ENGINE_REQUIRED').split()
    report={'task_id':'T-C09','result':'FAIL','scope':'Disposable PostgreSQL/Gitea OAuth/HTTPS moderation; native Web/raw/archive/API/Git HTTP/SSH, no CI or repository code execution',
            'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
            'checked_at_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),
            'cases':[],'images':manage.image_refs(manage.load_lock()),'project':project}
    tracked=subprocess.check_output(['git','ls-files','services/integration/c09','services/integration/c03/c03','services/integration/c04/c04','services/integration/luojia_gitea','infra/platform'],cwd=ROOT,text=True).splitlines()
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
        ini=ini.replace('DISABLE_HTTP_GIT = true','DISABLE_HTTP_GIT = false').replace('DISABLE_DOWNLOAD_SOURCE_ARCHIVES = true','DISABLE_DOWNLOAD_SOURCE_ARCHIVES = false').replace('DISABLE_SSH = true','DISABLE_SSH = false').replace('START_SSH_SERVER = false','START_SSH_SERVER = true\nSSH_LISTEN_HOST = 0.0.0.0\nSSH_LISTEN_PORT = 2222')
        (folder/'app.ini').write_text(ini)
        profile['services']['gitea']['networks']['ingress']={}
        profile['services']['gitea']['ports']=[{'host_ip':'127.0.0.1','published':str(ssh_port),'target':2222,'protocol':'tcp'}]
        caddy=(folder/'Caddyfile').read_text().replace('@api path /api/v1/* /swagger.v1.json',
            '@api path /api/v1/* /swagger.v1.json /user/login /login/oauth/* /user/settings/applications* /c03-owner/* /c09-custodian/*')
        caddy=caddy.replace(' @api path', ' @closed path_regexp ^/(api/v1/repos/[^/]+/[^/]+/(forks|releases|wiki)(/|$)|api/packages(/|$)|[^/]+/[^/]+/(fork|forks|wiki|releases)(/|$))\n handle @closed {\n  respond 403\n }\n @api path')
        caddy=caddy.replace(' @api path', ' @moderated path_regexp ^/(api/v1/repos/)?(c03-owner|c09-custodian)/c03-private(\\.git)?(/|$)\n handle @moderated {\n  reverse_proxy gitea:3000 {\n   @moved status 301 302 303 307 308\n   handle_response @moved {\n    header -Location\n    respond 404\n   }\n  }\n }\n @api path')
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
        for name in ['c03-owner','c03-reader','c03-outsider','c09-writer','c09-custodian','c09-A','c09-D','c09-D2']:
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
        api.call('PUT','/repos/c03-owner/c03-private/collaborators/c09-writer',{'permission':'write'},token=tokens['c03-owner'],expected=(204,))
        api.call('PATCH','/repos/c03-owner/c03-private',{'has_wiki':False,'has_issues':False,'has_pull_requests':False},token=tokens['c03-owner'])
        control=api.call('POST','/user/repos',{'name':'c09-control','private':True,'auto_init':True},token=tokens['c03-owner'])
        successful(compose(['exec','-T','gitea','/usr/local/bin/gitea','-c','/etc/gitea/app.ini','admin','user','create','--username','c09-manager','--email','c09-manager@example.invalid','--random-password','--admin','--must-change-password=false']),'CREATE_CONTROLLER')
        tokens['c09-manager']=successful(compose(['exec','-T','gitea','/usr/local/bin/gitea','-c','/etc/gitea/app.ini','admin','user','generate-access-token','--username','c09-manager','--token-name','c09-private-controller','--scopes','all','--raw']),'CONTROLLER_CREDENTIAL').strip()
        ids={name:api.call('GET','/user',token=token)['id'] for name,token in tokens.items()}
        policy={'repositories':{str(repo['id']):{'name':repo['name'],'owner_id':ids['c03-owner'],'custodian_id':ids['c09-custodian'],'custodian_login':'c09-custodian','restore_cap':{str(ids['c03-owner']):'admin',str(ids['c09-writer']):'read'}}},
                'staff':{str(ids[name]):{'role':role,'person':name,'repositories':[repo['id']]} for name,role in [('c09-A','A'),('c09-D','D'),('c09-D2','D')]}}
        app=create_app(dict(C09_POLICY=policy,C09_EXECUTION_LOCK=str(folder/'controller.lock'),C04_REGISTRY={'instance_id':'gitea-c09-disposable','repositories':{},'profiles':{}},C04_HOOK_KEYS=[],C04_EVENT_TOKEN=None,SECRET_KEY=secrets.token_hex(32),C03_TOKEN_KEY=Fernet.generate_key(),
            C03_SESSION_DIR=str(folder/'sessions'),C03_PUBLIC_ORIGIN=public,C03_GITEA_ORIGIN=origin,
            C03_CLIENT_ID=registered['client_id'],C03_CLIENT_SECRET=registered['client_secret'],C03_CA_FILE=str(folder/'ca.crt'),
            SQLALCHEMY_DATABASE_URI=f'postgresql+psycopg://integration:{password}@{pg_host}:{pgport}/integration'))
        initialized=app.test_cli_runner().invoke(args=['init-c09-db'])
        if initialized.exit_code:
            failure=initialized.exception
            cause=getattr(failure,'orig',failure)
            report['migration_error']={'type':type(failure).__name__,'cause_type':type(cause).__name__,'sqlstate':getattr(cause,'sqlstate',None),
                'categories':[word for word in ['connection refused','timeout','permission denied','schema','unrecognized','does not exist'] if word in str(cause).lower()],
                'trace':[{'file':Path(t.filename).name,'line':t.lineno,'function':t.name} for t in traceback.extract_tb(failure.__traceback__)]}
        check('postgres-migrate',initialized.exit_code==0)
        check('postgres-migrate-idempotent',app.test_cli_runner().invoke(args=['init-c09-db']).exit_code==0)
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
        native={}
        def login(name):
            client=browser_client()
            start=get(client,'/auth/login'); check('login-start-'+name,start.status_code==302)
            browser=browser_client();native[name]=browser
            if True:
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
        clients={name:login(name) for name in ['c03-owner','c03-reader','c03-outsider','c09-writer','c09-A','c09-D','c09-D2']}
        report['c09']=exercise(app,clients,native,api,tokens,repo,control,ids,folder,ssh_port,compose,check)
        successful(compose(['stop','gitea']),'STOP_DISPOSABLE_GITEA')
        check('gitea-offline-ticket-fails-closed',get(clients['c03-reader'],'/abuse/reports/'+report['c09']['report_id']).status_code==503)
        successful(compose(['start','gitea']),'RESTART_DISPOSABLE_GITEA')
        report['result']='PASS'
    except Exception as exc:
        # Never serialize arbitrary exception strings containing credential-bearing URLs.
        report['error_type']=type(exc).__name__
        if 'app' in locals():
            report['native_observations_partial']=app.extensions.get('c09_native_observations',[])
            try:
                from c09.service import Case
                with app.app_context():
                    db.session.rollback()
                    report['case_states']=[{'id':c.id,'state':c.state,'last_error':c.last_error,'version':c.version} for c in db.session.scalars(db.select(Case).limit(20))]
            except Exception:report['case_state_capture']='unavailable'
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
