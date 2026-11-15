"""Opt-in real C04/B05/D08 fixed-demo bridge. Creates its own Gitea and state.

Uses existing reviewed B04 daemon and immutable D08 activation, never a long-term
Gitea/DB/user/token. Only the B05 fixed workflow and D08 fixed packets may run.
"""
import argparse
import base64
import copy
from datetime import datetime,timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import zlib
import requests
import psycopg
from sqlalchemy import text
from cryptography.fernet import Fernet
from werkzeug.serving import make_server

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'infra/runner'))
sys.path.insert(0,str(Path(__file__).parent/'tests'))
import actions_suite as b05
import actions_policy
from certificates import certificates
from c03.app import db,PREFIX
from c04.app import create_app,channel_app,server,QuietTLSHandler
from c04.ledger import Revision,Worker,Task,Event,Report,sha,BoundaryError
from c04.controller import RuntimeProof
from c04.adapters import from_b05,from_d08,native_digest

D08=Path('/opt/luojia/d08-18051ca')
B05=Path('/opt/luojia/b05-demo')


def load_d08():
    spec=importlib.util.spec_from_file_location('c04_reviewed_d08',D08/'infra/scanner/controller.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def write_private(path,value):
    path.write_text(json.dumps(value,sort_keys=True));path.chmod(0o600)


def run(report_path):
    if os.getuid()!=0 or not ROOT.name.startswith('luojia-c04-workers-') or ROOT.parent!=Path('/tmp'):
        raise RuntimeError('DISPOSABLE_ROOT_CHECKOUT_REQUIRED')
    subprocess.run(['git','diff','--exit-code','HEAD','--','services/integration','infra/runner','infra/scanner'],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    tracked=subprocess.check_output(['git','ls-files','-z','services/integration/c04','services/integration/c03/c03','infra/runner','infra/scanner','services/scanner/luojia_scanner','infra/platform/images.lock.json','infra/platform/postgres-init.sh'],cwd=ROOT,text=True).split('\0')[:-1]
    hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in tracked if not p.endswith('README.md') and not p.endswith('check_delivery.py')}
    local=Path(tempfile.mkdtemp(prefix='c04-fixed-',dir='/tmp'));local.chmod(0o700)
    result={'task_id':'T-C04','version':'c04-real-workers-v1','source_commit':source,'source_sha256':hashes,
            'checked_at_utc':datetime.now(timezone.utc).isoformat(),'result':'FAIL','cases':[],'jobs':[]}
    fixture=b05.Fixture(local);listeners=[];worker=None;app=None;network_name=fixture.name+'-c04';pg_name=fixture.name+'-db'
    initial=set(b05.demo.command(b05.DOCKER+['ps','-q']).split())
    def save():report_path.write_text(json.dumps(result,indent=2)+'\n')
    def check(name,value):
        result['cases'].append({'case':name,'result':'PASS' if value else 'FAIL'});save()
        if not value:raise RuntimeError(name)
    # None of these command calls are supplied by a repository workflow.
    try:
        # Verify B05's deployed bridge command bytes before the native runner may use it.
        for name in ['actions_demo.py','actions_samples.py','actions_policy.py','actions_rpc.py','lifecycle.py']:
            check('b05-deployed-'+name,(ROOT/'infra/runner'/name).read_bytes()==(B05/'infra/runner'/name).read_bytes())
        b05.demo.command(b05.DOCKER+['network','create','--label','org.luojia.fixture='+fixture.name,network_name])
        network=json.loads(b05.demo.command(b05.DOCKER+['network','inspect',network_name]))[0]
        gateway=network['IPAM']['Config'][0]['Gateway']
        certs=certificates(local/'tls',server_ips=[gateway]);hook_key=secrets.token_bytes(32);gate=threading.Event()
        original_command=b05.demo.command
        def prepare_fixture(argv,**kwargs):
            if argv[:len(b05.DOCKER)+1]==b05.DOCKER+['run'] and fixture.name in argv:
                ini=local/'gitea-config/app.ini'
                content=ini.read_text().replace('DISABLE_WEBHOOKS = true','DISABLE_WEBHOOKS = false')
                content+='\n[webhook]\nALLOWED_HOST_LIST = '+gateway+'\nSKIP_TLS_VERIFY = false\n'
                ini.write_text(content);os.chown(ini,1000,1000);ini.chmod(0o600)
                ca=ini.parent/'c04-ca.crt';shutil.copyfile(certs['ca'],ca);ca.chmod(0o644)
                argv=list(argv);at=argv.index('--entrypoint');argv[at:at]=['--network',network_name,'--env','SSL_CERT_FILE=/etc/gitea/c04-ca.crt']
            return original_command(argv,**kwargs)
        b05.demo.command=prepare_fixture
        try:fixture.start()
        finally:b05.demo.command=original_command
        check('one-off-gitea',fixture.actual_version=='28.3.0')
        ro=fixture.cli(['admin','user','generate-access-token','--username','b05-owner','--token-name','c04-readonly','--scopes','read:user,read:repository','--raw']).strip()
        config=b05.prepare_sample(local);runner=B05/'.local/gitea-runner-6.0.0';lock=b05.tool_lock(config,runner)
        # Reuse B02's pinned PostgreSQL and exact least-privilege bootstrap;
        # all credentials/data belong to this one disposable integration run.
        credentials={name:secrets.token_hex(32) for name in ['postgres_admin_password','integration_db_password','gitea_db_password']}
        pgport=b05.demo.free_port()
        pgargs=b05.DOCKER+['run','-d','--name',pg_name,'--label','org.luojia.fixture='+pg_name,
            '--network',network_name,'--user=1000:1000','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges:true',
            '--memory=512m','--memory-swap=512m','--cpus=.5','--pids-limit=96','--restart=no',
            '-p','127.0.0.1:'+str(pgport)+':5432','--tmpfs','/tmp:rw,nosuid,nodev,size=32m',
            '--tmpfs','/var/run/postgresql:rw,nosuid,nodev,uid=1000,gid=1000,mode=0755,size=1m',
            '--tmpfs','/var/lib/postgresql/data:rw,nosuid,nodev,uid=1000,gid=1000,mode=0700,size=128m',
            '--env','POSTGRES_USER=postgres','--env','POSTGRES_DB=postgres',
            '--env','POSTGRES_PASSWORD_FILE=/run/secrets/postgres_admin_password',
            '--env','PGDATA=/var/lib/postgresql/data/pgdata']
        for name,value in credentials.items():
            path=local/name;path.write_text(value);path.chmod(0o400);os.chown(path,1000,1000)
            pgargs+=['-v',str(path)+':/run/secrets/'+name+':ro']
        init=local/'postgres-init.sh';shutil.copyfile(ROOT/'infra/platform/postgres-init.sh',init);init.chmod(0o555)
        pgargs+=['-v',str(init)+':/docker-entrypoint-initdb.d/10-roles.sh:ro']
        pgimage=json.loads((ROOT/'infra/platform/images.lock.json').read_text())['images']['postgres']['ref']
        b05.demo.command(pgargs+[pgimage])
        def pgready():
            try:
                with psycopg.connect(host='127.0.0.1',port=pgport,user='integration',password=credentials['integration_db_password'],dbname='integration',connect_timeout=2):return True
            except psycopg.OperationalError:return False
        b05.wait_for(pgready,45)
        result['postgres_image']=pgimage
        ctl=load_d08();context=D08/'infra/scanner/.local/context'
        activation=json.loads((D08/'infra/scanner/.local/activation.json').read_text())
        result['d08_source_commit']=activation['source_commit'];result['d08_manifest_sha256']=activation['manifest_sha256']
        result['d08_image_id']=activation['image_id']
        result['d08_deployed_source_sha256']=json.loads((context/'manifest.json').read_text())['source_files']
        result['b05_tool_lock_sha256']=actions_policy.lock_sha256(lock);result['b05_image_id']=config['image_id']
        # Private activation copy points network probes solely at this disposable Gitea.
        copied=local/'d08';copied.mkdir(mode=0o700)
        for row in activation['denial_targets']:row.update(host=gateway,port=fixture.port)
        write_private(copied/'activation.json',activation)
        shutil.copyfile(D08/'infra/scanner/.local/self-review.json',copied/'self-review.json');(copied/'self-review.json').chmod(0o600)
        registry={'instance_id':'c04-disposable-native','repositories':{},'profiles':{},
                  'hook':{'id':'native-ci','repository_id':fixture.repo['id'],'profile':'ci','kind':'ci'}}
        app=create_app(dict(SECRET_KEY=secrets.token_hex(32),C03_TOKEN_KEY=Fernet.generate_key(),
            SQLALCHEMY_DATABASE_URI='postgresql+psycopg://integration:'+credentials['integration_db_password']+'@127.0.0.1:'+str(pgport)+'/integration',C03_SESSION_DIR=str(local/'sessions'),
            C03_PUBLIC_ORIGIN='https://127.0.0.1:8443',C03_GITEA_ORIGIN=fixture.url,C03_ALLOW_HTTP_LOOPBACK=True,
            C03_CLIENT_ID='disposable-worker-controller',C03_CLIENT_SECRET=secrets.token_hex(32),
            C04_REGISTRY=registry,C04_EVENT_TOKEN=ro,C04_HOOK_KEYS=[{'key':hook_key,'expires':int(time.time())+3600}]))
        ledger=app.extensions['c04'];fp=certs['worker']['fingerprint']
        check('real-postgres-migration',app.test_cli_runner().invoke(args=['init-c04-db']).exit_code==0)
        check('real-postgres-idempotent-migration',app.test_cli_runner().invoke(args=['init-c04-db']).exit_code==0)
        with app.app_context():
            role=db.session.execute(text('SELECT rolsuper,rolcreatedb,rolcreaterole,rolreplication FROM pg_roles WHERE rolname=current_user')).one()
            check('integration-role-not-elevated',not any(role))
            db.session.add(Worker(id='actual-controller',fingerprint=fp,profiles=['ci','scan']));db.session.commit()
        events=channel_app(app,'events')
        @events.before_request
        def admit_fixed_candidate():
            if not gate.wait(15):raise BoundaryError('INPUT_NOT_ADMITTED',409)
        # Only this fixture-facing listener is on docker0; worker remains loopback+mTLS.
        tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);tls.minimum_version=ssl.TLSVersion.TLSv1_2;tls.load_cert_chain(certs['server']['cert'],certs['server']['key'])
        event_server=make_server(gateway,0,events,threaded=True,ssl_context=tls,request_handler=QuietTLSHandler)
        worker_server=server(channel_app(app,'worker'),0,certs['server']['cert'],certs['server']['key'],certs['ca'])
        for listener in [event_server,worker_server]:
            thread=threading.Thread(target=listener.serve_forever,daemon=True);thread.start();listeners.append((listener,thread))
        worker=requests.Session();worker.trust_env=False;worker.verify=certs['ca'];worker.cert=(certs['worker']['cert'],certs['worker']['key'])
        wurl='https://127.0.0.1:'+str(worker_server.server_port)+'/internal/v1/tasks'
        hook=fixture.api.call('POST',fixture.base+'/hooks',{'type':'gitea','active':True,'events':['push'],
            'config':{'url':'https://'+gateway+':'+str(event_server.server_port)+PREFIX+'/webhooks/gitea',
                      'content_type':'json','secret':hook_key.hex()}})
        # Gitea's signature secret is the configured UTF-8 value, not hex-decoded bytes.
        app.config['C04_HOOK_KEYS']=[{'key':hook_key.hex().encode(),'expires':int(time.time())+3600}]
        result['native_hook']={'id':hook['id'],'type':hook['type'],'active':hook['active'],'delivery':'GITEA_AUTOMATIC_PUSH_FROM_CONTENTS_API'}
        def claim():
            response=worker.post(wurl+'/claim',json={},timeout=15)
            check('mtls-claim-'+str(len(result['jobs'])),response.status_code==200)
            return response.json()
        def publish(task_id,lease,body):
            # Actual mTLS callback, same persisted fencing/ACL checks as a worker.
            forged=copy.deepcopy(body);forged['cleanup']='confirmed' if body['cleanup']!='confirmed' else 'failed'
            rejected=worker.post(wurl+'/'+task_id+'/results',json={'lease':lease,'report':forged},timeout=15)
            check('worker-cannot-replace-controller-completion-'+str(len(result['jobs'])),rejected.status_code==409)
            wrong_lease=copy.deepcopy(lease);wrong_lease['fence']+=1
            rejected=worker.post(wurl+'/'+task_id+'/results',json={'lease':wrong_lease,'report':body},timeout=15)
            check('old-fence-rejected-'+str(len(result['jobs'])),rejected.status_code==409)
            response=worker.post(wurl+'/'+task_id+'/results',json={'lease':lease,'report':body},timeout=15)
            check('persist-real-result-'+str(len(result['jobs'])),response.status_code==200)
            again=worker.post(wurl+'/'+task_id+'/results',json={'lease':lease,'report':body},timeout=15)
            check('real-result-idempotency-'+str(len(result['jobs'])),again.status_code==200 and again.json()['report_id']==response.json()['report_id'])
            return response.json()['report_id']
        def observers(parent,proof,scan=False):
            class Observed(parent):
                def _recover_locked(self):
                    for identifier in self._inventory():
                        owned=self._owned(self._inspect(identifier))
                        if proof.observed is None or owned!=proof.observed:raise b05.LifecycleRefused('foreign pool residue; C04 cannot recover it')
                    return super()._recover_locked()
                def _ready(self,record,profile):
                    actual=super()._ready(record,profile)
                    with app.app_context():proof.bind(self,record,actual)
                    return actual
                def _ready_scan(self,record,case):
                    actual=super()._ready_scan(record,case)
                    with app.app_context():proof.bind(self,record,actual)
                    return actual
                def _destroy(self,record):
                    try:
                        outcome=super()._destroy(record)
                        with app.app_context():return proof.destroyed(self,record,outcome)
                    except BaseException:
                        proof.failed_cleanup();raise
            return Observed
        for case,mode,cancel,fault,expected_execution in [('success','success',False,False,'succeeded'),('failure','failure',False,False,'failed'),('timeout','sleep',False,False,'timed_out'),('cancel','sleep',True,False,'cancelled'),('cleanup-failure','success',False,True,'succeeded')]:
            gate.clear()
            candidate=b05.new_candidate(fixture,case,mode)
            repo={'instance_url':fixture.url,'id':fixture.repo['id'],'owner':'b05-owner','name':'reviewed-fixed','full_name':'b05-owner/reviewed-fixed'}
            policy={'version':actions_policy.VERSION,'repository':repo,'lock_sha256':actions_policy.lock_sha256(lock),'candidates':[{
                'head_sha':candidate['head'],'event':'push','fixture_mode':mode,'workflow_sha256':sha(candidate['workflow']),
                'runs_on':[b05.demo.LABEL],'command':b05.demo.bridge_command(mode)}]}
            ctx={'instance_url':fixture.url,'repository_id':repo['id'],'owner':repo['owner'],'name':repo['name'],'full_name':repo['full_name'],
                 'head_sha':candidate['head'],'event':'push','fork':False,'fixture_mode':mode,'runs_on':[b05.demo.LABEL],'command':b05.demo.bridge_command(mode)}
            binding=actions_policy.admit(ctx,candidate['workflow'],policy)
            plan={'kind':'ci','config_digest':actions_policy.lock_sha256(lock),'tool_digest':sha(runner.read_bytes()),
                  'rules_digest':sha((ROOT/'infra/runner/isolation-policy.json').read_bytes()),'workflow_digest':sha(candidate['workflow']),
                  'input_digest':config['probe_sha256'],'b05_binding_digest':native_digest(binding),'full_intelligence_verified':False}
            registry['profiles']['ci']=plan;registry['repositories'][str(repo['id'])]={'branch':case,'approved_commits':[candidate['head']]}
            gate.set()
            def native_task():
                with app.app_context():
                    rows=db.session.scalars(db.select(Task).where(Task.profile=='ci',Task.status=='queued')).all()
                    matching=[t.id for t in rows if t.binding['head_sha']==candidate['head']]
                    return db.session.scalar(db.select(Event).where(Event.task_id.in_(matching))) if matching else None
            delivered=b05.wait_for(native_task,30)
            check('native-gitea-automatic-webhook-'+case,bool(delivered.task_id))
            with app.app_context():
                result.setdefault('native_deliveries',[]).append({'event_id':delivered.id,'delivery_digest':delivered.delivery,'body_sha256':delivered.body,'task_id':delivered.task_id,'case':case})
            assigned=claim();lease=assigned['lease'];proof=RuntimeProof(ledger,assigned['id'],lease)
            original_controller=b05.ActionsSampleController;b05.ActionsSampleController=observers(original_controller,proof)
            try:ci=b05.run_candidate(fixture,candidate,'push',config,lock,local,runner,cancel=cancel,cleanup_fault=fault)
            finally:b05.ActionsSampleController=original_controller
            with app.app_context():
                task=db.session.get(Task,assigned['id']);body=from_b05(task,proof.receipt,ci,proof)
            report_id=publish(assigned['id'],lease,body)
            check('real-b05-execution-and-cleanup-'+case,body['execution']==expected_execution and body['cleanup']==('failed' if fault else 'confirmed'))
            result['jobs'].append({'kind':'ci','case_id':case,'task_id':assigned['id'],'report_id':report_id,'runtime':proof.receipt,'observed':proof.observed,'binding':body['binding'],'input_digest':body['input_digest'],
                                   'execution':body['execution'],'cleanup':body['cleanup'],'coverage':body['coverage'],'verdict':body['verdict'],
                                   'native_binding':ci['binding'],'native_input_sha256':ci['sample_source_sha256'],'native_run':ci['native_run'],'native_job':ci['native_job'],'native_log':ci['native_log'],
                                   'runner_revocation':ci['runner_credential_revocation']})
            if fault:
                denied=worker.post(wurl+'/claim',json={},timeout=10)
                check('cleanup-failure-pauses-c04',denied.status_code==503)
                check('actual-b05-recovery-has-no-residue',not proof.controller._inventory())
                with app.app_context():ledger.confirm_cleanup('actual-controller')
        # D08 fixed packets are installed as exact Git objects in our second private
        # repository. This is a reviewed object import, never an arbitrary checkout.
        scanrepo=fixture.api.call('POST','/user/repos',{'name':'scan-fixed','private':True,'auto_init':True,'default_branch':'main'})
        gitdir=local/'gitea-data/git/repositories/b05-owner/scan-fixed.git'
        for case in ['clean-first-scan','native-github-pat-positive']:
            packet_raw=(context/'packets'/f'{case}.json').read_bytes();packet=json.loads(packet_raw);manifest=json.loads((context/'manifest.json').read_text())
            expect=manifest['cases'][case];head=expect['roots'][0]
            check('packet-hash-'+case,sha(packet_raw)==manifest['files']['packets/'+case+'.json'])
            for oid,obj in packet['snapshot']['objects'].items():
                raw=base64.b64decode(obj['data'],validate=True);wire=(obj['type']+' '+str(len(raw))).encode()+b'\0'+raw
                check_oid=hashlib.sha1(wire).hexdigest()
                if oid!=check_oid:raise RuntimeError('FIXED_GIT_OBJECT_MISMATCH')
                folder=gitdir/'objects'/oid[:2];folder.mkdir(exist_ok=True);os.chown(folder,1000,1000)
                target=folder/oid[2:]
                if not target.exists():target.write_bytes(zlib.compress(wire));target.chmod(0o444);os.chown(target,1000,1000)
            fixture.api.call('POST','/repos/b05-owner/scan-fixed/branches',{'new_branch_name':case,'old_ref_name':head})
            scanctl=ctl.Controller(copied/'activation.json',context,state_dir=local/'scan-state',bundle_root=ctl.B04_BUNDLE)
            scanctl._admit_scan(case) # Checks manifest/activation/source/tool/image contract.
            # Controller's envelope validator is the authority for profile digest;
            # the manifest/profile lock provide the independent expected value.
            profile_value=ctl.profile()
            expected_profile=profile_value.digest
            scan_plan={'kind':'secret','config_digest':sha(scanctl.config_bytes),'tool_digest':sha((context/'tool/gitleaks').read_bytes()),
                       'rules_digest':sha((D08/'services/scanner/luojia_scanner/profiles/secret-v1.toml').read_bytes()),
                       'workflow_digest':sha((D08/'infra/scanner/worker.py').read_bytes()),'input_digest':sha(packet_raw),'input_file':str(local/'scan-input.json'),
                       'full_intelligence_verified':False,'d08_profile_digest':expected_profile,
                       **{'d08_'+key:expect[key] for key in ['binding_digest','snapshot_digest','updates_digest','roots','covered_objects']}}
            (local/'scan-input.json').write_bytes(packet_raw);(local/'scan-input.json').chmod(0o600)
            registry['profiles']['scan']=scan_plan;registry['repositories'][str(scanrepo['id'])]={'branch':case,'approved_commits':[head]}
            with app.app_context():
                bound=ledger.resolve(scanrepo['id']);task=ledger.enqueue(scanrepo['id'],bound,'scan','secret');db.session.commit();task_id=task.id
            assigned=claim();check('exact-scan-task-'+case,assigned['id']==task_id);lease=assigned['lease'];proof=RuntimeProof(ledger,task_id,lease)
            Observed=observers(ctl.Controller,proof,scan=True)
            scanctl=Observed(copied/'activation.json',context,state_dir=local/'scan-state',bundle_root=ctl.B04_BUNDLE)
            outcome=scanctl.scan_case(case)
            with app.app_context():
                task=db.session.get(Task,task_id);body=from_d08(task,proof.receipt,outcome,proof,int(time.time()))
                changed=copy.deepcopy(outcome);changed['environment_id']='forged-environment'
                try:from_d08(task,proof.receipt,changed,proof,int(time.time()))
                except BoundaryError:refused=True
                else:refused=False
                check('cross-environment-rejected-'+case,refused)
            report_id=publish(task_id,lease,body)
            expected='block' if case.endswith('positive') else 'unknown'
            check('actual-scan-verdict-'+case,body['execution']=='succeeded' and body['cleanup']=='confirmed' and body['verdict']==expected and body['coverage']=='partial')
            result['jobs'].append({'kind':'secret','case_id':case,'task_id':task_id,'report_id':report_id,'runtime':proof.receipt,'observed':proof.observed,'binding':body['binding'],'input_digest':body['input_digest'],
                                  'execution':body['execution'],'cleanup':body['cleanup'],'coverage':body['coverage'],'verdict':body['verdict'],
                                  'native_report':outcome['report'],'manifest_sha256':outcome['manifest_sha256']})
        result.update(result='PASS',native_webhook_autodelivery='PASS',ci_execution='PASS_REAL_B05',scanner_execution='PASS_REAL_D08',
                      gate_eligible=False,coverage='partial',verdict='unknown')
    except Exception as exc:
        if fixture.container_id:
            inspected=json.loads(b05.demo.command(b05.DOCKER+['inspect',fixture.container_id]))[0]
            result['fixture_state']={k:inspected['State'].get(k) for k in ['Status','Running','ExitCode','OOMKilled']}
            logs=b05.demo.command(b05.DOCKER+['logs','--tail','40',fixture.container_id])
            result['fixture_log_sha256']=sha(logs.encode())
            result['fixture_log_categories']=[term for term in ['permission denied','address already in use','database is locked','fatal','error','failed'] if term in logs.lower()]
        result['error']={'type':type(exc).__name__,'code':getattr(exc,'code',None),
                         'trace':[{'file':Path(t.filename).name,'line':t.lineno,'function':t.name} for t in traceback.extract_tb(exc.__traceback__)]}
        save()
    finally:
        gate.set() if 'gate' in locals() else None
        if worker:worker.close()
        for listener,thread in listeners:listener.shutdown();listener.server_close();thread.join(timeout=10)
        if fixture.container_id is None:
            found=subprocess.run(b05.DOCKER+['inspect',fixture.name],capture_output=True,text=True)
            if found.returncode==0:
                owned=json.loads(found.stdout)[0]
                if owned['Config']['Labels'].get('org.luojia.fixture')==fixture.name:fixture.container_id=owned['Id']
                else:raise RuntimeError('FIXTURE_OWNERSHIP_CHANGED')
        result['fixture_cleanup']=fixture.close()
        pgfound=subprocess.run(b05.DOCKER+['inspect',pg_name],capture_output=True,text=True)
        if pgfound.returncode==0:
            pgowned=json.loads(pgfound.stdout)[0]
            if pgowned['Config']['Labels'].get('org.luojia.fixture')!=pg_name:raise RuntimeError('POSTGRES_OWNERSHIP_CHANGED')
            b05.demo.command(b05.DOCKER+['rm','-f','-v',pgowned['Id']])
        result['postgres_cleanup']='PASS'
        found=subprocess.run(b05.DOCKER+['network','inspect',network_name],capture_output=True,text=True)
        if found.returncode==0:
            owned=json.loads(found.stdout)[0]
            if owned['Labels'].get('org.luojia.fixture')!=fixture.name:raise RuntimeError('NETWORK_OWNERSHIP_CHANGED')
            b05.demo.command(b05.DOCKER+['network','rm',network_name])
        result['network_cleanup']='PASS'
        remaining=set(b05.demo.command(b05.DOCKER+['ps','-q']).split())
        result['original_containers_preserved']=initial<=remaining
        if app:
            with app.app_context():db.session.remove();db.engine.dispose()
        shutil.rmtree(local)
        result['temporary_files_removed']=not local.exists()
        if not result['original_containers_preserved'] or not result['temporary_files_removed'] or result['fixture_cleanup']['residue']:
            result['result']='FAIL'
        save()
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--allow-disposable-write',action='store_true');p.add_argument('--report',type=Path,required=True);args=p.parse_args()
    if not args.allow_disposable_write:p.error('explicit disposable write required')
    outcome=run(args.report);print(json.dumps({'result':outcome['result'],'cases':len(outcome['cases'])}));sys.exit(0 if outcome['result']=='PASS' else 1)
