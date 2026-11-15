"""Real C04 transport/PG/Gitea test cases, with labelled fixed result fixtures."""
import copy
import hashlib
import hmac
import json
import secrets
import threading
import time
import uuid
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests
from c03.app import db, PREFIX
from c04.app import channel_app,server
from c04.ledger import Task,Worker,Report,sha


def exercise(app,reader,outsider,api,tokens,repo,head,folder,certs,hook_key,check):
    ledger=app.extensions['c04'];original_submit=ledger.submit
    def traced_submit(*args,**kwargs):
        try:return original_submit(*args,**kwargs)
        except Exception as exc:
            cause=getattr(exc,'orig',exc)
            app.extensions['c04_diagnostic']={'type':type(exc).__name__,'cause':type(cause).__name__,'sqlstate':getattr(cause,'sqlstate',None),'trace':[{'file':Path(t.filename).name,'line':t.lineno,'function':t.name} for t in traceback.extract_tb(exc.__traceback__)]}
            raise
    ledger.submit=traced_submit
    public=app.config['C03_PUBLIC_ORIGIN'];rid=repo['id'];listeners=[];clients=[]
    def http(client,path,method='GET',body=None,extra=None):
        return client.request(method,public+PREFIX+path,json=body,headers=extra or {},timeout=10,allow_redirects=False)
    csrf=http(reader,'/session').json()['csrf_token'];headers={'Origin':public,'X-CSRF-Token':csrf,'Idempotency-Key':'c04-real-key-0000001'}
    data={'repository_id':rid,'commit_sha':head,'kind':'secret','tool_profile':'platform-default'}
    def worker_post(client,path,body):return client.post(wurl+path,json=body,timeout=10)
    try:
        for kind in ['events','worker']:
            listener=server(channel_app(app,kind),0,certs['server']['cert'],certs['server']['key'],certs['ca'] if kind=='worker' else None)
            thread=threading.Thread(target=listener.serve_forever,daemon=True);thread.start();listeners.append((listener,thread))
        eurl='https://127.0.0.1:'+str(listeners[0][0].server_port)+PREFIX+'/webhooks/gitea'
        wurl='https://127.0.0.1:'+str(listeners[1][0].server_port)+'/internal/v1/tasks'
        worker=requests.Session();worker.trust_env=False;worker.verify=certs['ca'];worker.cert=(certs['worker']['cert'],certs['worker']['key']);clients.append(worker)
        anonymous=requests.Session();anonymous.trust_env=False;anonymous.verify=certs['ca'];clients.append(anonymous)
        rejected=False
        try:worker_post(anonymous,'/claim',{})
        except requests.exceptions.SSLError:rejected=True
        check('c04-mtls-no-cert-refused',rejected)
        check('c04-read-only-cannot-submit',http(reader,'/scan/tasks','POST',data,headers).status_code==404)
        api.call('PUT','/repos/c03-owner/c03-private/collaborators/c03-reader',{'permission':'write'},token=tokens['c03-owner'],expected=(204,))
        response=http(reader,'/scan/tasks','POST',data,headers);
        if response.status_code!=202:
            diagnostic={'status':response.status_code,'error':response.json().get('error',{}),'controller':app.extensions.get('c04_diagnostic')}
            raise RuntimeError('c04-real-submit:'+json.dumps(diagnostic))
        check('c04-real-submit',True)
        taskid=response.json()['id'];response=http(reader,'/scan/tasks','POST',data,headers)
        check('c04-idempotency-same-task',response.status_code==202 and response.json()['id']==taskid and response.json()['duplicate'])
        conflict=http(reader,'/scan/tasks','POST',data|{'kind':'sast'},headers);check('c04-same-key-other-body',conflict.status_code==409)
        check('c04-outsider-task-hidden',http(outsider,'/tasks/'+taskid).status_code==404)
        def claim_once(_):
            with requests.Session() as contender:
                contender.trust_env=False;contender.verify=certs['ca'];contender.cert=(certs['worker']['cert'],certs['worker']['key'])
                return worker_post(contender,'/claim',{})
        with ThreadPoolExecutor(max_workers=2) as pool:claims=list(pool.map(claim_once,range(2)))
        check('c04-postgres-concurrent-single-assignment',sorted(r.status_code for r in claims)==[200,503])
        assigned=next(r for r in claims if r.status_code==200);check('c04-verified-worker-claim',assigned.status_code==200)
        lease=assigned.json()['lease']
        inputs=worker_post(worker,'/'+taskid+'/inputs',{'lease':lease});check('c04-bound-input-download',inputs.status_code==200 and sha(inputs.content)==ledger.registry['profiles']['platform-default']['input_digest'])
        with app.app_context():
            task=db.session.get(Task,taskid)
            receipt={k:task.plan[k] for k in ['config_digest','tool_digest','rules_digest','workflow_digest']}
            receipt.update(job_id='c04-protocol-fixture',container_id='NOT_STARTED_PROTOCOL_FIXTURE',binding_digest=sha(task.binding))
            ledger.attach_runtime(taskid,lease,receipt)
            report={'binding':task.binding,'runtime':receipt,'execution':'succeeded','cleanup':'confirmed','coverage':'partial',
                    'verdict':'unknown','input_digest':task.plan['input_digest'],'findings':[],
                    'intelligence':[{'kind':k,'status':'unavailable','updated_at':0} for k in ['vulnerability','malicious_package']]}
            ledger.attach_completion(taskid,lease,report)
        wrong=copy.deepcopy(report);wrong['runtime']['job_id']='forged-job'
        check('c04-cross-job-result-denied',worker_post(worker,'/'+taskid+'/results',{'lease':lease,'report':wrong}).status_code==409)
        api.call('PUT','/repos/c03-owner/c03-private/collaborators/c03-reader',{'permission':'read'},token=tokens['c03-owner'],expected=(204,))
        check('c04-demoted-writer-cannot-cancel',http(reader,'/tasks/'+taskid+'/cancel','POST',{},headers).status_code==404)
        check('c04-demoted-writer-cannot-publish',worker_post(worker,'/'+taskid+'/results',{'lease':lease,'report':report}).status_code==404)
        api.call('PUT','/repos/c03-owner/c03-private/collaborators/c03-reader',{'permission':'write'},token=tokens['c03-owner'],expected=(204,))
        result=worker_post(worker,'/'+taskid+'/results',{'lease':lease,'report':report});check('c04-current-result-persisted',result.status_code==200)
        reportid=result.json()['report_id'];check('c04-duplicate-result-idempotent',worker_post(worker,'/'+taskid+'/results',{'lease':lease,'report':report}).json()['duplicate'])
        check('c04-report-current-acl',http(reader,'/security/reports/'+reportid).status_code==200)
        check('c04-report-never-gate-permit',http(reader,'/security/reports/'+reportid).json()['gate_eligible'] is False)
        check('c04-report-cross-user-hidden',http(outsider,'/security/reports/'+reportid).status_code==404)
        # Verify persistence across a new application factory on the same PostgreSQL DB.
        from c04.app import create_app
        config={k:v for k,v in app.config.items() if k.startswith('C03_') or k.startswith('C04_') or k in ['SECRET_KEY','SQLALCHEMY_DATABASE_URI']}
        restarted=create_app(config)
        with restarted.app_context():check('c04-postgres-restart-persistence',db.session.get(Task,taskid).report_id==reportid)
        api.call('DELETE','/repos/c03-owner/c03-private/collaborators/c03-reader',token=tokens['c03-owner'],expected=(204,))
        check('c04-old-task-revoked',http(reader,'/tasks/'+taskid).status_code==404)
        check('c04-history-report-revoked',http(reader,'/security/reports/'+reportid).status_code==404)
        api.call('PUT','/repos/c03-owner/c03-private/collaborators/c03-reader',{'permission':'read'},token=tokens['c03-owner'],expected=(204,))
        raw=json.dumps({'repository':{'id':rid},'ref':'refs/heads/main','before':'0'*40,'after':head}).encode()
        hookheaders={'Content-Type':'application/json','X-Gitea-Event':'push','X-Gitea-Delivery':str(uuid.uuid4()),'X-Gitea-Signature':hmac.new(hook_key,raw,hashlib.sha256).hexdigest()}
        def deliver_once(_):
            with requests.Session() as sender:
                sender.trust_env=False;sender.verify=certs['ca']
                return sender.post(eurl,data=raw,headers=hookheaders,timeout=10)
        with ThreadPoolExecutor(max_workers=2) as pool:deliveries=list(pool.map(deliver_once,range(2)))
        check('c04-concurrent-delivery-single-event',all(r.status_code==202 for r in deliveries) and deliveries[0].json()['event_id']==deliveries[1].json()['event_id'])
        event=deliveries[0];check('c04-signed-event-persisted',event.status_code==202)
        again=anonymous.post(eurl,data=raw,headers=hookheaders,timeout=10);check('c04-delivery-idempotent',again.status_code==202 and again.json()['event_id']==event.json()['event_id'])
        forged=hookheaders|{'X-Gitea-Signature':'0'*64};check('c04-signature-before-dedup',anonymous.post(eurl,data=raw,headers=forged,timeout=10).status_code==401)
        # Explicitly fixed protocol report; no statement that a real B05 job or D08 scan ran here.
        with app.app_context():
            ledger.recover();created=ledger.reconcile();check('c04-authoritative-ref-reconcile',len(created)<=1)
            db.session.get(Worker,'c04-worker').revoked=True;db.session.commit()
        check('c04-worker-revocation',worker_post(worker,'/claim',{}).status_code==401)
        return {'result':'PASS','task_id':taskid,'report_id':reportid,'event_id':event.json()['event_id'],
                'scanner_execution':'NOT_RUN_FIXED_PROTOCOL_REPORT','ci_execution':'NOT_RUN_FIXED_PROTOCOL_RECEIPT',
                'native_webhook_autodelivery':'NOT_RUN_CONTROLLER_GENERATED_SIGNED_PUSH','coverage':'partial','verdict':'unknown'}
    finally:
        ledger.submit=original_submit
        for client in clients:client.close()
        for listener,thread in listeners:listener.shutdown();listener.server_close();thread.join(timeout=10)
