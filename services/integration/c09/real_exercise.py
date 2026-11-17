"""Fixed harmless disposable inputs; human-role flows are synthetic, not review."""
import os,re,secrets,subprocess,time
from pathlib import Path
from c03.app import PREFIX,db
from c04.ledger import sha
from c09.service import Case,Report
from c09.management import ManagementClient
from c09.backend import GiteaCustody
from luojia_gitea.verify_real import successful


def exercise(app,clients,native,api,tokens,repo,control,ids,folder,ssh_port,compose,check):
    origin=app.config['C03_GITEA_ORIGIN'];public=app.config['C03_PUBLIC_ORIGIN'];rid=repo['id']
    inventory={'enabled':['web','raw','archive','api','api_raw','api_archive','api_contents','git_http','ssh','c03_access','c04_reports'],
        'instance_digest':sha(origin),'gitea_config_digest':sha((folder/'app.ini').read_bytes()),'gateway_config_digest':sha((folder/'Caddyfile').read_bytes()),
        'closed':['wiki','lfs','packages','actions','fork','mirror','release_attachments','pull_requests','public_repositories','organization_teams']}
    # Inventory is a fixture-specific capability declaration, not a platform-wide
    # claim. Only fixed target/control routes are forwarded by the Caddy profile.
    observations=[];credentials={}
    reviewed_head=api.call('GET','/repos/c03-owner/c03-private/branches/main',token=tokens['c03-owner'])['commit']['id']
    for path in ['/c03-owner/c03-private/fork','/c03-owner/c03-private/wiki','/c03-owner/c03-private/releases','/api/v1/repos/c03-owner/c03-private/forks','/api/v1/repos/c03-owner/c03-private/releases','/api/v1/repos/c03-owner/c03-private/wiki/pages','/api/packages/c03-owner']:
        check('fixture-closed-'+path,native['c03-owner'].get(origin+path,timeout=10,allow_redirects=False).status_code==403)
    askpass=folder/'git-askpass.py';askpass.write_text('#!/usr/bin/env python3\nimport os,sys\nprint(os.environ["C09_GIT_USER"] if "username" in sys.argv[1].lower() else os.environ["C09_GIT_TOKEN"])\n');askpass.chmod(0o700)
    hostkey=successful(compose(['exec','-T','gitea','cat','/var/lib/gitea/data/ssh/gitea.ed25519.pub']),'HOST_KEY_EXPORT').strip()
    known=folder/'known_hosts';known.write_text('[127.0.0.1]:'+str(ssh_port)+' '+hostkey+'\n');known.chmod(0o600)
    for name in ['c03-owner','c03-reader','c09-writer','c03-outsider']:
        key=folder/('key-'+name)
        subprocess.run(['ssh-keygen','-q','-t','ed25519','-N','','-f',str(key)],check=True,capture_output=True)
        api.call('POST','/user/keys',{'title':'c09-ephemeral','key':key.with_suffix('.pub').read_text()},token=tokens[name])
        ssh=['ssh','-F','/dev/null','-i',str(key),'-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile='+str(known),'-p',str(ssh_port)]
        credentials[name]=ssh
    def http(name,path,method='GET',data=None,headers=None):
        client=clients[name]
        h=headers or {}
        if method=='POST':h={'Origin':public,'X-CSRF-Token':client.get(public+PREFIX+'/session',timeout=10).json()['csrf_token'],**h}
        return client.request(method,public+PREFIX+path,json=data,headers=h,timeout=15,allow_redirects=False)
    def git_probe(name,owner,transport):
        env={**os.environ,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','GIT_TERMINAL_PROMPT':'0'}
        if transport=='git_http':
            env.update(GIT_ASKPASS=str(askpass),GIT_SSL_CAINFO=app.config['C03_CA_FILE'],C09_GIT_USER=name,C09_GIT_TOKEN=tokens[name])
            url=origin+'/'+owner+'/c03-private.git';extra=[]
        else:
            import shlex
            env['GIT_SSH_COMMAND']=shlex.join(credentials[name]);url='ssh://git@127.0.0.1:'+str(ssh_port)+'/'+owner+'/c03-private.git';extra=[]
        done=subprocess.run(['git','-c','credential.helper=',*extra,'ls-remote',url,'HEAD'],capture_output=True,env=env,timeout=20,text=True)
        success=done.returncode==0 and done.stdout.strip()==reviewed_head+'\tHEAD'
        # A network/host-key failure is not evidence of ACL enforcement.
        exact_http_404=transport=='git_http' and re.search(r"^fatal: repository '"+re.escape(url)+r"/?' not found$",done.stderr,re.M) is not None
        denial=done.returncode!=0 and (exact_http_404 or any(term in done.stderr.lower() for term in ['repository not found','does not exist','not exist or','not authorized','repository does not','cannot find repository', 'has no "read" permission for','requested url returned error: 404']))
        return success,denial,(done.stderr[-600:] if not success and not denial else None)
    def probe(snapshot,mode,desired):
        entries={k:{'verified':True,'requests':[]} for k in inventory['enabled']}
        for name in ['c03-owner','c03-reader','c09-writer','c03-outsider']:
            allowed=name in (['c03-owner','c03-reader','c09-writer'] if mode=='baseline' else ['c03-owner','c09-writer'] if mode=='restored' else [])
            for owner in ['c03-owner','c09-custodian']:
                expected=allowed and owner=='c03-owner'
                paths={'web':f'/{owner}/c03-private','raw':f'/{owner}/c03-private/raw/branch/main/README.md','archive':f'/{owner}/c03-private/archive/main.zip',
                       'api':f'/api/v1/repos/{owner}/c03-private',
                       'api_raw':f'/api/v1/repos/{owner}/c03-private/raw/README.md',
                       'api_archive':f'/api/v1/repos/{owner}/c03-private/archive/main.zip',
                       'api_contents':f'/api/v1/repos/{owner}/c03-private/contents/README.md'}
                for entry,path in paths.items():
                    response=native[name].get(origin+path,headers={'Authorization':'token '+tokens[name]} if entry.startswith('api') else {},timeout=15,allow_redirects=False)
                    ok=response.status_code==200 if expected else response.status_code in [403,404] and 'Location' not in response.headers
                    entries[entry]['verified'] &= ok
                    entries[entry]['requests'].append({'actor':name,'namespace':owner,'status':response.status_code,'redirect_header':bool(response.headers.get('Location')),'expected':'allow' if expected else 'deny'})
                for entry in ['git_http','ssh']:
                    git_expected=allowed and (owner=='c03-owner' or (mode=='restored' and entry=='ssh'))
                    success,denial,diagnostic=git_probe(name,owner,entry);ok=success if git_expected else denial
                    if entry=='git_http':
                        refs=native[name].get(origin+'/'+owner+'/c03-private.git/info/refs?service=git-upload-pack',headers={'Authorization':'token '+tokens[name]},timeout=15,allow_redirects=False)
                        ok &= refs.status_code==(200 if expected else 404) and not refs.headers.get('Location')
                    entries[entry]['verified'] &= ok
                    entries[entry]['requests'].append({'actor':name,'namespace':owner,'allowed':success,'acl_denial':denial,'diagnostic':diagnostic,'refs_status':refs.status_code if entry=='git_http' else None,'redirect_header':bool(refs.headers.get('Location')) if entry=='git_http' else False,'expected':'allow' if git_expected else 'deny'})
            # Stable ID access is checked in addition to old/new names.
            access=http(name,'/repositories/'+str(rid)+'/access')
            entries['c03_access']['verified'] &= access.status_code==(200 if allowed else 404)
            entries['c03_access']['requests'].append({'actor':name,'status':access.status_code})
            # C04 must not expose reports without revalidating current Gitea ACL.
            # Missing report IDs alone do not demonstrate that check: insert a
            # synthetic no-finding report below, explicitly not a scanner result.
            response=http(name,'/security/reports/c09-synthetic-report')
            entries['c04_reports']['verified'] &= response.status_code==(200 if allowed else 404)
            entries['c04_reports']['requests'].append({'actor':name,'status':response.status_code})
        unaffected=api.call('GET','/repositories/'+str(control['id']),token=tokens['c03-owner'])
        check('unaffected-private-control-'+mode,unaffected['id']==control['id'])
        if mode=='restored':
            permission=api.call('GET','/repos/c03-owner/c03-private/collaborators/c09-writer/permission',token=tokens['c03-owner'])
            check('restore-writer-capped-to-read',permission['permission']=='read')
        observations.append({'mode':mode,'entries':entries})
        app.extensions['c09_native_observations']=observations
        # Each individual failed check is preserved even if execution compensates.
        for entry,value in entries.items():check('native-'+mode+'-'+entry,value['verified'])
        return {'entries':entries}
    from c04.ledger import Report as ScanReport
    with app.app_context():
        synthetic={'binding':{'repository_id':rid},'execution':'not_run','cleanup':'not_run','coverage':'partial','intelligence':[],'verdict':'unknown','findings':[]}
        # A deliberately synthetic C04 row only tests C04's actual ACL read path.
        db.session.add(ScanReport(id='c09-synthetic-report',task_id='c09-no-execution',repository_id=rid,content=synthetic,worker='synthetic-acl-only',lease={},digest=sha(synthetic),expires=int(time.time())+3600,retain_until=int(time.time())+86400))
        db.session.commit()
    manager=ManagementClient(origin+'/api/v1',lambda:tokens['c09-manager'],ca_file=app.config['C03_CA_FILE'])
    custodian=ManagementClient(origin+'/api/v1',lambda:tokens['c09-custodian'],ca_file=app.config['C03_CA_FILE'])
    adapter=GiteaCustody(manager,custodian,app.config['C09_POLICY']['repositories'],inventory,probe)
    with app.app_context():snapshot=adapter.snapshot(rid)
    probe(snapshot,'baseline',None)
    payload={'repository_id':rid,'category':'suspected_abuse','description':'固定无害 README 演示举报；不含真实用户数据。','evidence_digest':sha(b'fixed-harmless-demonstration')}
    response=http('c03-reader','/abuse/reports','POST',payload,{'Idempotency-Key':'c09-real-report-123456'})
    check('real-report-created',response.status_code==202);report_id=response.json()['id']
    check('real-reporter-minimal-state',set(response.json())=={'id','created_at','status','duplicate'})
    check('real-report-dedup',http('c03-reader','/abuse/reports','POST',payload,{'Idempotency-Key':'c09-real-report-123456'}).json()['id']==report_id)
    check('real-other-ticket-denied',http('c03-outsider','/abuse/reports/'+report_id).status_code==404)
    check('real-private-probe-denied',http('c03-outsider','/abuse/reports','POST',payload,{'Idempotency-Key':'c09-real-private-123456'}).status_code==404)
    with app.app_context():cid=db.session.get(Report,report_id).case_id
    path='/moderation/cases/'+cid
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=3) as pool:
        concurrent=[pool.submit(http,'c03-reader','/abuse/reports','POST',payload|{'description':'固定无害并发举报 A'}, {'Idempotency-Key':'c09-concurrent-reader-123456'}),
                    pool.submit(http,'c09-writer','/abuse/reports','POST',payload|{'description':'固定无害并发举报 B'}, {'Idempotency-Key':'c09-concurrent-writer-123456'}),
                    pool.submit(http,'c09-A',path)]
        check('real-concurrent-report-and-staff-audit', [f.result().status_code for f in concurrent]==[202,202,200])
    with app.app_context():app.extensions['c09'].verify_audit(db.session.get(Case,cid))
    check('real-non-staff-case-denied',http('c03-owner',path).status_code==404)
    check('real-scoped-staff-index',http('c09-A','/abuse/ui/cases').status_code==200 and http('c03-reader','/moderation/cases').status_code==404)
    check('real-csrf-denied',http('c09-A',path+'/triage','POST',{'version':0,'classification':'confirmed_abuse'},{'X-CSRF-Token':''}).status_code==403)
    response=http('c09-A',path+'/triage','POST',{'version':0,'classification':'confirmed_abuse'});check('real-A-triage',response.status_code==200)
    with app.app_context():app.extensions['c09'].capture(cid,adapter)
    def vote(name,phase,action):
        case=http(name,path).json();data={'version':case['version'],'phase':phase,'action':action,'reason':'固定演示人工角色决定；不是独立验收签字。','evidence_digest':sha(b'fixed-role-decision'),'expires':int(time.time())+1800}
        return http(name,path+'/decisions','POST',data)
    check('real-D-cannot-propose',vote('c09-D','propose','restrict').status_code==403)
    check('real-A-propose-restrict',vote('c09-A','propose','restrict').status_code==202)
    check('real-D-approve-restrict',vote('c09-D','approve','restrict').status_code==202)
    native_restrict=adapter.restrict
    def guarded_restrict(snapshot):
        # The actual browser route must reject before native transfer removes
        # push permission. Testing after transfer alone hides closure miswiring.
        job={'repository_id':rid,'commit_sha':reviewed_head,'kind':'secret','tool_profile':'synthetic-no-execution'}
        response=http('c09-writer','/scan/tasks','POST',job,{'Idempotency-Key':'c09-browser-gate-123456'})
        check('real-browser-task-gated-before-native-transfer',response.status_code==404)
        check('real-decision-frozen-during-execution',vote('c09-A','propose','restrict').status_code==409)
        response=http('c09-writer','/abuse/reports','POST',payload,{'Idempotency-Key':'c09-during-execution-123456'})
        check('real-new-evidence-frozen-during-execution',response.status_code==409)
        native_restrict(snapshot)
    adapter.restrict=guarded_restrict
    with app.app_context():
        case=app.extensions['c09'].execute(cid,adapter);check('real-state-restricted',case.state=='restricted')
    check('real-former-reader-keeps-only-ticket-state',http('c03-reader','/abuse/reports/'+report_id).status_code==200)
    appeal_case=next(c for c in http('c03-owner','/abuse/appeals').json()['cases'] if c['id']==cid)
    check('real-owner-sees-sanitized-restriction-reason',appeal_case['reason']=='固定演示人工角色决定；不是独立验收签字。' and 'reports' not in appeal_case)
    check('real-owner-appeal',http('c03-owner',path+'/appeals','POST',{'version':appeal_case['version'],'reason':'固定演示恢复申诉'}).status_code==202)
    check('real-A-propose-restore',vote('c09-A','propose','restore').status_code==202)
    check('real-original-D-cannot-restore',vote('c09-D','approve','restore').status_code==403)
    check('real-independent-D2-approve-restore',vote('c09-D2','approve','restore').status_code==202)
    with app.app_context():
        case=app.extensions['c09'].execute(cid,adapter);check('real-state-restored',case.state=='restored');app.extensions['c09'].verify_audit(case)
    response=http('c09-writer','/abuse/reports','POST',payload|{'description':'固定无害并发举报 B'}, {'Idempotency-Key':'c09-new-case-12345678'})
    check('real-repeat-report-after-restoration-reopens',response.status_code==202)
    with app.app_context():check('real-new-case-is-distinct',db.session.get(Report,response.json()['id']).case_id!=cid)
    return {'report_id':report_id,'case_id':cid,'native_observations':observations,'inventory':inventory,'fixture_policy_digest':sha(app.config['C09_POLICY']),'reviewed_head':reviewed_head,
            'human_roles':'synthetic one-time accounts; not independent acceptance review','c04_report':'synthetic ACL-only record; no scanner execution'}
