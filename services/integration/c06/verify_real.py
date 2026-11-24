"""Run reviewed disposable API/OAuth/moderation suites; never a long-term target."""
import argparse,fcntl,hashlib,importlib.util,json,os,stat,subprocess,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
for part in ['services/integration','services/integration/c03','services/integration/c04','services/integration/c08','services/integration/c09']:sys.path.insert(0,str(ROOT/part))

def validate_checkout(root):
    """Refuse mutable/untracked controller inputs before creating any fixture."""
    if root.parent!=Path('/tmp') or not root.name.startswith('luojia-c06-'):
        raise ValueError('UNOWNED_CHECKOUT')
    info=root.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode & 0o077:
        raise ValueError('CHECKOUT_NOT_PRIVATE')
    subprocess.run(['git','diff','--exit-code','HEAD'],cwd=root,check=True,stdout=subprocess.DEVNULL)
    paths=subprocess.check_output(['git','ls-files','-z','services/integration','infra/platform'],cwd=root,text=True).split('\0')[:-1]
    untracked=subprocess.check_output(['git','ls-files','--others','--exclude-standard','--','services/integration','infra/platform'],cwd=root,text=True)
    if untracked or not paths:
        raise ValueError('UNTRACKED_CONTROLLER_INPUT')
    for name in paths:
        path=root/name
        for parent in path.parents:
            if parent==root:break
            info=parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode & 0o022:
                raise ValueError('MUTABLE_CONTROLLER_DIRECTORY')
        info=path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode & 0o022:
            raise ValueError('MUTABLE_CONTROLLER_INPUT')
    return paths


def container_state():
    ids=subprocess.check_output(['docker','ps','-q'],text=True).split()
    if not ids:return {}
    containers=json.loads(subprocess.check_output(['docker','inspect',*ids],text=True))
    return {row['Id']:{'running':row['State']['Running'],'health':row['State'].get('Health',{}).get('Status')} for row in containers}

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module);return module

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--mode',choices=['api','auth','abuse'],required=True);parser.add_argument('--allow-disposable-write',action='store_true');parser.add_argument('--report',required=True,type=Path);args=parser.parse_args()
    if not args.allow_disposable_write or os.getuid()!=0 or ROOT.parent!=Path('/tmp') or not ROOT.name.startswith('luojia-c06-') or args.report.exists():parser.error('New report and owned disposable root checkout required')
    paths=validate_checkout(ROOT)
    # Always use the platform Engine for these owned disposable service stacks.
    # No inherited Docker context, TLS credential, Compose override or proxy.
    for key in list(os.environ):
        if key.startswith(('DOCKER_','COMPOSE_')):os.environ.pop(key)
    os.environ['DOCKER_HOST']='unix:///var/run/docker.sock'
    docker_config=ROOT/'.local/c06-docker-client';docker_config.mkdir(mode=0o700,parents=True,exist_ok=True)
    info=docker_config.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=0 or info.st_mode & 0o077:
        raise ValueError('DOCKER_CONFIG_NOT_PRIVATE')
    os.environ['DOCKER_CONFIG']=str(docker_config)
    lock=open('/run/luojia-c06-regression.lock','a+')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    fd=os.open(args.report,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    # A private root export with umask077 gives this tracked executable mode700.
    # Only this owned checkout's reviewed bind script must be readable by UID1000.
    # The root stays0700; bytes and the Git executable bit remain unchanged.
    (ROOT/'infra/platform/postgres-init.sh').chmod(0o755)
    from c03.app import PREFIX
    source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip();report={'task_id':'T-C06','mode':args.mode,'source_commit':source,'result':'FAIL'}
    initial=None
    try:
        initial=container_state()
        if args.mode=='api':
            from luojia_gitea import verify_real as fixture
            original_profile=fixture.make_profile
            def root_owned_fixture(folder,project,port):
                profile=original_profile(folder,project,port)
                # Same explicit UID1000 bind-file handling as C04/C09. Only
                # this fixture's newly generated files change owner, not B data.
                assert folder.parent==fixture.LOCAL and not folder.is_symlink()
                for path in [folder/'app.ini',*(folder/'secrets').iterdir()]:
                    assert path.is_file() and not path.is_symlink() and path.stat().st_uid==0
                    os.chown(path,1000,1000)
                return profile
            fixture.make_profile=root_owned_fixture
            try:result=fixture.verify(source)
            finally:fixture.make_profile=original_profile
            report['fixture_adaptation']='Own app.ini/secrets use B02 UID1000; own tracked init script is readable/executable for that UID even with umask077; no long-term files modified'
        elif args.mode=='auth':
            module=load('c06_native_oauth',ROOT/'services/integration/c08/verify_oauth.py');result=module.verify()
        else:
            module=load('c06_native_abuse',ROOT/'services/integration/c09/verify_real.py');original=module.exercise
            def exercise(app,clients,native,api,tokens,repo,control,ids,folder,ssh_port,compose,check):
                client=clients['c03-reader'];base=app.config['C03_PUBLIC_ORIGIN']+PREFIX
                session=client.get(base+'/session',timeout=10);check('c06-real-session-before-negative-input',session.status_code==200)
                headers={'Origin':app.config['C03_PUBLIC_ORIGIN'],'X-CSRF-Token':session.json()['csrf_token'],'Content-Type':'application/json','Idempotency-Key':'c06-native-invalid-input'}
                payload={'repository_id':repo['id'],'category':'research','description':'C06 fixed harmless input','evidence_digest':'a'*64}
                for label,raw in [('unicode-surrogate',json.dumps(payload|{'description':'\ud800'}).encode()),('nul-text',json.dumps(payload|{'description':'before\x00after'}).encode()),('overflow-number',json.dumps(payload).encode()[:-1]+b',"size":1e999}'),('duplicate-json-key',json.dumps(payload).encode()[:-1]+b',"repository_id":1}')]:
                    r=client.post(base+'/abuse/reports',data=raw,headers=headers,timeout=10,allow_redirects=False);check('c06-real-'+label+'-400',r.status_code==400)
                    check('c06-real-'+label+'-safe-error',set(r.json())=={'error'} and 'code' in r.json()['error'])
                for label,changed,status in [('missing-csrf',headers|{'X-CSRF-Token':''},403),('other-origin',headers|{'Origin':'https://other.invalid'},403),('forged-identity',headers|{'X-User-ID':str(ids['c09-A'])},400)]:
                    r=client.post(base+'/abuse/reports',data=json.dumps(payload),headers=changed,timeout=10,allow_redirects=False);check('c06-real-'+label,r.status_code==status)
                r=client.post(base+'/abuse/reports',data=json.dumps(payload|{'description':'x'*9000}),headers=headers,timeout=10,allow_redirects=False);check('c06-real-body-limit',r.status_code==413)
                for extra in [{'url':'http://169.254.169.254/'},{'command':'printf harmless'},{'role':'A'}]:
                    r=client.post(base+'/abuse/reports',data=json.dumps(payload|extra),headers=headers,timeout=10,allow_redirects=False);check('c06-real-no-unapproved-'+next(iter(extra)),r.status_code==400)
                form_headers={'Origin':app.config['C03_PUBLIC_ORIGIN']}
                form={'csrf':headers['X-CSRF-Token'],'repository_id':str(repo['id']),'category':'research','key':'c06-native-form-key','description':'before\x00after'}
                r=client.post(base+'/abuse/ui/report',data=form,headers=form_headers,timeout=10,allow_redirects=False);check('c06-real-form-nul-400',r.status_code==400)
                for label,number in [('huge-number','1'*4500),('bigint-overflow',str(2**63))]:
                    r=client.post(base+'/abuse/ui/report',data=form|{'repository_id':number,'description':'fixed harmless form'},headers=form_headers,timeout=10,allow_redirects=False);check('c06-real-form-'+label+'-400',r.status_code==400)
                # A valid form must still write/read through actual PostgreSQL.
                r=client.post(base+'/abuse/ui/report',data=form|{'repository_id':str(repo['id']),'description':'珞珈开源😀 '+r'\u0000'},headers=form_headers,timeout=10,allow_redirects=False);check('c06-real-valid-form-303',r.status_code==303)
                page=client.get(app.config['C03_PUBLIC_ORIGIN']+r.headers['Location'],timeout=10,allow_redirects=False);check('c06-real-valid-form-status-200',page.status_code==200)
                # Remove only this known fixture report/case through the owned DB,
                # leaving the original moderation exercise's initial state intact.
                from c03.app import db
                from c09.service import Report,Case,RequestKey,Audit,Target
                with app.app_context():
                    rows=db.session.query(Report).filter(Report.description=='珞珈开源😀 '+r'\u0000').all()
                    check('c06-real-valid-form-persisted',len(rows)==1)
                    row=rows[0];cid=row.case_id
                    db.session.query(RequestKey).filter(RequestKey.report_id==row.id).delete()
                    db.session.query(Audit).filter(Audit.case_id==cid).delete()
                    db.session.delete(row);db.session.query(Case).filter(Case.id==cid).delete()
                    db.session.get(Target,repo['id']).case_id=None;db.session.commit()
                page=client.get(base+'/abuse/ui',timeout=10);check('c06-real-page-no-store',page.headers.get('Cache-Control')=='no-store');check('c06-real-page-nosniff',page.headers.get('X-Content-Type-Options')=='nosniff')
                return original(app,clients,native,api,tokens,repo,control,ids,folder,ssh_port,compose,check)
            module.exercise=exercise;result=module.verify()
        report['native']=result;report['result']=result['result'];report['scope']='Fresh fixed harmless Gitea/PostgreSQL/TLS/OAuth fixture; C02 controlled fault proxy is explicitly a proxy, C08/C09 synthetic control reports remain labelled; no CI/scanner or production deployment is claimed'
    except Exception as exc:
        report.update(error_type=type(exc).__name__,error_code=getattr(exc,'code',None),trace=[{'file':Path(t.filename).name,'line':t.lineno,'function':t.name} for t in traceback.extract_tb(exc.__traceback__)])
    try:
        current=container_state();report['original_containers_preserved']=initial is not None and all(current.get(key)==value for key,value in initial.items())
    except Exception:
        report['original_containers_preserved']=False
    if not report['original_containers_preserved']:report['result']='FAIL'
    report['source_sha256']={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths if not p.endswith('.md')}
    with os.fdopen(fd,'w') as stream:json.dump(report,stream,indent=2);stream.write('\n')
    print(json.dumps({'result':report['result'],'mode':args.mode,'native_result':report.get('native',{}).get('result')}));return report['result']!='PASS'

if __name__=='__main__':sys.exit(main())
