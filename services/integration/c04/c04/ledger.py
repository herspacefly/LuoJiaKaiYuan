"""Transactional C04 event/task/outbox/lease/report ledger in the integration DB."""
import hashlib
import hmac
import json
import re
import secrets
import time
import uuid
import os
import stat
from pathlib import Path

from flask import current_app
from sqlalchemy import UniqueConstraint, select, update, delete, func
from sqlalchemy.exc import IntegrityError
from c03.app import db, Grant, BoundaryError, digest, upstream
from luojia_gitea.client import GiteaError, segment, repository_segment, validate_json_value

ZERO='0'*40
TERMINAL={'succeeded','failed','cancelled'}


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)


def sha(value):
    return hashlib.sha256(value if isinstance(value,bytes) else canonical(value).encode()).hexdigest()


def strict_json(raw):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result: raise BoundaryError('BAD_REQUEST',400)
            result[key]=value
        return result
    try:
        value=json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        # JSON decoding alone accepts 1e999 and escaped lone surrogates.
        # Bound intake must also survive canonical hashing and UTF-8 storage.
        return validate_json_value(value)
    except (ValueError,UnicodeError,RecursionError):
        raise BoundaryError('BAD_REQUEST',400) from None


def private_bytes(path,limit=2097152):
    try:
        path=Path(path).absolute()
        require('..' not in path.parts,'NOT_CONFIGURED',503)
        directory=os.open('/',os.O_RDONLY|os.O_DIRECTORY)
        try:
            for part in path.parts[1:-1]:
                nxt=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=directory)
                os.close(directory);directory=nxt
            fd=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
        finally: os.close(directory)
        with os.fdopen(fd,'rb') as stream:
            st=os.fstat(stream.fileno())
            require(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_mode & 0o077==0 and st.st_size<=limit,'NOT_CONFIGURED',503)
            data=stream.read(limit+1);require(len(data)<=limit,'INPUT_TOO_LARGE',413);return data
    except (OSError,TypeError,ValueError): raise BoundaryError('NOT_CONFIGURED',503) from None


def require(condition,code='INVALID_INPUT',status=422):
    if not condition: raise BoundaryError(code,status)


def oid(value,zero=False):
    require(type(value) is str and re.fullmatch('[0-9a-f]{40}',value) and (zero or value!=ZERO))
    return value


class Task(db.Model):
    __tablename__='c04_tasks'
    __table_args__=(UniqueConstraint('semantic',name='c04_semantic_unique'),)
    id=db.Column(db.String(64),primary_key=True)
    semantic=db.Column(db.String(64),nullable=False)
    repository_id=db.Column(db.BigInteger,nullable=False,index=True)
    actor_id=db.Column(db.BigInteger,nullable=True)
    grant_id=db.Column(db.String(64),nullable=True)
    binding=db.Column(db.JSON,nullable=False)
    plan=db.Column(db.JSON,nullable=False)
    kind=db.Column(db.String(16),nullable=False)
    profile=db.Column(db.String(64),nullable=False)
    status=db.Column(db.String(16),nullable=False,default='queued',index=True)
    version=db.Column(db.Integer,nullable=False,default=0)
    attempt=db.Column(db.Integer,nullable=False,default=0)
    fence=db.Column(db.Integer,nullable=False,default=0)
    worker=db.Column(db.String(64),nullable=True)
    lease_id=db.Column(db.String(64),nullable=True)
    lease_expires=db.Column(db.BigInteger,nullable=True)
    attempt_deadline=db.Column(db.BigInteger,nullable=True)
    runtime=db.Column(db.JSON,nullable=True)
    created=db.Column(db.BigInteger,nullable=False)
    deadline=db.Column(db.BigInteger,nullable=False)
    available=db.Column(db.BigInteger,nullable=False)
    report_id=db.Column(db.String(64),nullable=True)
    error=db.Column(db.String(64),nullable=True)


class Idempotency(db.Model):
    __tablename__='c04_idempotency'
    scope=db.Column(db.String(64),primary_key=True)
    body=db.Column(db.String(64),nullable=False)
    task_id=db.Column(db.String(64),nullable=False)
    expires=db.Column(db.BigInteger,nullable=False)


class Event(db.Model):
    __tablename__='c04_events'
    id=db.Column(db.String(64),primary_key=True)
    delivery=db.Column(db.String(64),unique=True,nullable=False)
    body=db.Column(db.String(64),nullable=False)
    task_id=db.Column(db.String(64),nullable=True)
    disposition=db.Column(db.String(32),nullable=False)
    received=db.Column(db.BigInteger,nullable=False)


class Outbox(db.Model):
    __tablename__='c04_outbox'
    task_id=db.Column(db.String(64),primary_key=True)
    created=db.Column(db.BigInteger,nullable=False)
    acknowledged=db.Column(db.Boolean,nullable=False,default=False)


class ControlOutbox(db.Model):
    __tablename__='c04_control_outbox'
    id=db.Column(db.String(64),primary_key=True)
    task_id=db.Column(db.String(64),nullable=False)
    worker=db.Column(db.String(64),nullable=False,index=True)
    action=db.Column(db.String(64),nullable=False)
    fence=db.Column(db.Integer,nullable=False)
    acknowledged=db.Column(db.Boolean,nullable=False,default=False)


class Worker(db.Model):
    __tablename__='c04_workers'
    id=db.Column(db.String(64),primary_key=True)
    fingerprint=db.Column(db.String(64),unique=True,nullable=False)
    profiles=db.Column(db.JSON,nullable=False)
    revoked=db.Column(db.Boolean,nullable=False,default=False)
    paused=db.Column(db.Boolean,nullable=False,default=False)
    version=db.Column(db.Integer,nullable=False,default=0)


class Report(db.Model):
    __tablename__='c04_reports'
    id=db.Column(db.String(64),primary_key=True)
    task_id=db.Column(db.String(64),unique=True,nullable=False)
    repository_id=db.Column(db.BigInteger,nullable=False)
    worker=db.Column(db.String(64),nullable=False)
    lease=db.Column(db.JSON,nullable=False)
    digest=db.Column(db.String(64),nullable=False)
    content=db.Column(db.JSON,nullable=True)
    expires=db.Column(db.BigInteger,nullable=False)
    retain_until=db.Column(db.BigInteger,nullable=False)


class Completion(db.Model):
    __tablename__='c04_control_completions'
    task_id=db.Column(db.String(64),primary_key=True)
    lease=db.Column(db.JSON,nullable=False)
    report_digest=db.Column(db.String(64),nullable=False)


class RefState(db.Model):
    __tablename__='c04_refs'
    key=db.Column(db.String(64),primary_key=True)
    repository_id=db.Column(db.BigInteger,nullable=False)
    oid=db.Column(db.String(40),nullable=False)
    policy=db.Column(db.String(64),nullable=False)
    observed=db.Column(db.BigInteger,nullable=False)


class Audit(db.Model):
    __tablename__='c04_audit'
    id=db.Column(db.String(64),primary_key=True)
    task_id=db.Column(db.String(64),nullable=False,index=True)
    action=db.Column(db.String(64),nullable=False)
    fence=db.Column(db.Integer,nullable=False)
    created=db.Column(db.BigInteger,nullable=False)


class Revision(db.Model):
    __tablename__='c04_schema_revision'
    id=db.Column(db.Integer,primary_key=True)


class Ledger:
    def __init__(self,app,clock=lambda:int(time.time())):
        self.app,self.clock=app,clock
        self.registry=app.config['C04_REGISTRY']
        require(type(self.registry) is dict and self.registry.get('instance_id'), 'NOT_CONFIGURED',503)

    def audit(self,task,action):
        if task.worker and action in ['cancelled','recovered-cleanup-required']:
            db.session.add(ControlOutbox(id='command-'+secrets.token_hex(16),task_id=task.id,worker=task.worker,action=action,fence=task.fence,acknowledged=False))
        db.session.add(Audit(id='audit-'+secrets.token_hex(16),task_id=task.id,action=action,fence=task.fence,created=self.clock()))

    def repo_config(self,repo):
        require(type(repo) is int and 0<repo<2**63)
        item=self.registry['repositories'].get(str(repo))
        require(item is not None,'NOT_CONFIGURED',503)
        return item

    def actor_client(self,grant_id,repo):
        if grant_id:
            grant=db.session.get(Grant,grant_id)
            expected=digest(self.app.config['C03_GITEA_ORIGIN']+'|'+self.app.config['C03_CLIENT_ID'])
            require(grant is not None and grant.expires>self.clock() and grant.instance_digest==expected,'UNAUTHENTICATED',401)
            try: token=self.app.extensions['c03_cipher'].decrypt(grant.token).decode()
            except Exception: raise BoundaryError('UNAUTHENTICATED',401) from None
            client=upstream(token)
            try:
                user=client.get('/user')
                require(type(user) is dict and type(user.get('id')) is int and user['id']==grant.user_id,'UNAUTHENTICATED',401)
            except GiteaError as exc: self.upstream_error(exc)
        else:
            # Dedicated read-only hook/controller credential; never taken from an event body.
            token=self.app.config.get('C04_EVENT_TOKEN')
            require(bool(token),'NOT_CONFIGURED',503)
            client=upstream(token)
        return client

    @staticmethod
    def upstream_error(exc):
        status=401 if exc.status==401 else 404 if exc.status in (403,404) else 503
        raise BoundaryError({401:'UNAUTHENTICATED',404:'NOT_FOUND',503:'DEPENDENCY_UNAVAILABLE'}[status],status) from None

    def resolve(self,repo,grant_id=None,requested=None):
        cfg=self.repo_config(repo)
        client=self.actor_client(grant_id,repo)
        try:
            obj=client.get('/repositories/'+str(repo))
            require(type(obj) is dict and obj.get('id')==repo and obj.get('permissions',{}).get('pull') is True
                    and (not grant_id or obj.get('permissions',{}).get('push') is True),'NOT_FOUND',404)
            owner=segment(obj['owner']['login']); name=repository_segment(obj['name'])
            # Ref names and candidates come only from the operator-owned registry.
            branch=segment(cfg['branch'])
            head=client.get(f'/repos/{owner}/{name}/branches/{branch}')['commit']['id']
            oid(head)
            require(head in cfg['approved_commits'],'INPUT_NOT_ADMITTED',409)
            if requested is not None: require(requested==head,'STATE_CONFLICT',409)
            commit=client.get(f'/repos/{owner}/{name}/git/commits/{head}')
            tree=oid(commit['commit']['tree']['sha'])
            return {'instance_id':self.registry['instance_id'],'repository_id':repo,'pr_number':None,
                    'head_sha':head,'base_sha':None,'candidate_tree_oid':tree,
                    'policy_digest':'sha256:'+sha(self.registry['profiles'])}
        except GiteaError as exc: self.upstream_error(exc)
        except (KeyError,TypeError,AttributeError): raise BoundaryError('DEPENDENCY_UNAVAILABLE',503) from None

    def profile(self,name,kind):
        plan=self.registry['profiles'].get(name)
        require(type(plan) is dict and plan.get('kind')==kind,'NOT_CONFIGURED',503)
        for key in ('config_digest','tool_digest','rules_digest','workflow_digest','input_digest'):
            require(type(plan.get(key)) is str and re.fullmatch('[0-9a-f]{64}',plan[key]),'NOT_CONFIGURED',503)
        return plan

    def enqueue(self,repo,binding,profile,kind,grant_id=None,actor_id=None):
        plan=self.profile(profile,kind)
        semantic=sha({'binding':binding,'profile':profile,'kind':kind,'grant':grant_id,'actor':actor_id})
        require(db.session.scalar(select(Revision).where(Revision.id==1).with_for_update()) is not None,'MIGRATION_REQUIRED',503)
        existing=db.session.scalar(select(Task).where(Task.semantic==semantic))
        if existing: return existing
        require(db.session.scalar(select(func.count()).select_from(Task))<20000,'RATE_LIMITED',429)
        stamp=self.clock()
        task=Task(id='task-'+secrets.token_hex(16),semantic=semantic,repository_id=repo,actor_id=actor_id,
                  grant_id=grant_id,binding=binding,plan=plan,profile=profile,kind=kind,status='queued',
                  version=0,attempt=0,fence=0,created=stamp,deadline=stamp+600,available=stamp)
        db.session.add(task); db.session.add(Outbox(task_id=task.id,created=stamp,acknowledged=False))
        self.audit(task,'queued')
        db.session.flush()
        return task

    def submit(self,actor,grant_id,key,payload):
        require(type(payload) is dict and set(payload)=={'repository_id','commit_sha','kind','tool_profile'})
        require(type(key) is str and re.fullmatch(r'[A-Za-z0-9_.:-]{16,128}',key),'BAD_REQUEST',400)
        repo=payload['repository_id']; oid(payload['commit_sha'])
        binding=self.resolve(repo,grant_id,payload['commit_sha'])
        scope=sha([self.registry['instance_id'],actor,'POST','scan/tasks',repo,key]); body=sha(payload)
        old=db.session.get(Idempotency,scope)
        if old and old.expires>self.clock():
            require(old.body==body,'IDEMPOTENCY_CONFLICT',409)
            task=db.session.get(Task,old.task_id);require(task is not None,'NOT_FOUND',404)
            return task,True
        require(type(payload['tool_profile']) is str and type(payload['kind']) is str)
        self.profile(payload['tool_profile'],payload['kind'])
        if old: db.session.delete(old);db.session.flush()
        try:
            with db.session.begin_nested():
                task=self.enqueue(repo,binding,payload['tool_profile'],payload['kind'],grant_id,actor)
                require(db.session.scalar(select(func.count()).select_from(Idempotency))<10000,'RATE_LIMITED',429)
                db.session.add(Idempotency(scope=scope,body=body,task_id=task.id,expires=self.clock()+604800));db.session.flush()
            db.session.commit(); return task,False
        except IntegrityError:
            db.session.rollback()
            old=db.session.get(Idempotency,scope)
            if old:
                require(old.body==body,'IDEMPOTENCY_CONFLICT',409)
                return db.session.get(Task,old.task_id),True
            raise BoundaryError('STATE_CONFLICT',409) from None

    def receive(self,headers,raw):
        require(len(raw)<=131072,'INPUT_TOO_LARGE',413)
        require(headers.get('Content-Type','').split(';')[0]=='application/json' and not headers.get('Content-Encoding'),'BAD_REQUEST',400)
        hook=self.registry['hook']; keys=self.app.config['C04_HOOK_KEYS']
        sig=headers.get('X-Gitea-Signature','')
        require(type(sig) is str and re.fullmatch('[0-9a-f]{64}',sig),'INVALID_SIGNATURE',401)
        # No identity, key ID or endpoint is chosen from unauthenticated payloads.
        valid=any(k['expires']>self.clock() and not k.get('revoked',False) and
                  hmac.compare_digest(hmac.new(k['key'],raw,hashlib.sha256).hexdigest(),sig) for k in keys)
        require(valid,'INVALID_SIGNATURE',401)
        require(headers.get('X-Gitea-Event')=='push')
        try: delivery=str(uuid.UUID(headers.get('X-Gitea-Delivery','')))
        except (ValueError,AttributeError): raise BoundaryError('BAD_REQUEST',400) from None
        payload=strict_json(raw)
        require(type(payload) is dict and type(payload.get('repository')) is dict)
        repo=payload['repository'].get('id');cfg=self.repo_config(repo)
        require(repo==hook['repository_id'] and payload.get('ref')=='refs/heads/'+cfg['branch'],'FORBIDDEN',403)
        before=oid(payload.get('before'),True);after=oid(payload.get('after'),True)
        require((before,after)!=(ZERO,ZERO))
        scope=sha([self.registry['instance_id'],hook['id'],delivery]);body=sha(raw)
        require(db.session.scalar(select(Revision).where(Revision.id==1).with_for_update()) is not None,'MIGRATION_REQUIRED',503)
        old=db.session.scalar(select(Event).where(Event.delivery==scope))
        if old:
            require(old.body==body,'IDEMPOTENCY_CONFLICT',409)
            return old,True
        require(db.session.scalar(select(func.count()).select_from(Event))<10000,'RATE_LIMITED',429)
        task=None; disposition='deleted' if after==ZERO else 'stale'
        if after!=ZERO:
            binding=self.resolve(repo)
            if binding['head_sha']==after:
                task=self.enqueue(repo,binding,hook['profile'],hook['kind']);disposition='queued'
        event=Event(id='event-'+secrets.token_hex(16),delivery=scope,body=body,task_id=task.id if task else None,
                    disposition=disposition,received=self.clock())
        try:
            db.session.add(event);db.session.commit();return event,False
        except IntegrityError:
            db.session.rollback();old=db.session.scalar(select(Event).where(Event.delivery==scope))
            if old:
                require(old.body==body,'IDEMPOTENCY_CONFLICT',409);return old,True
            raise BoundaryError('STATE_CONFLICT',409) from None

    def worker(self,fingerprint):
        worker=db.session.scalar(select(Worker).where(Worker.fingerprint==fingerprint).with_for_update().execution_options(populate_existing=True))
        require(worker is not None and not worker.revoked,'WORKER_UNAUTHENTICATED',401)
        return worker

    def change(self,task,**values):
        result=db.session.execute(update(Task).where(Task.id==task.id,Task.version==task.version).values(**values,version=Task.version+1),execution_options={'synchronize_session':False})
        require(result.rowcount==1,'LEASE_CONFLICT',409)
        db.session.expire(task)

    def current_binding(self,task):
        binding=self.resolve(task.repository_id,task.grant_id,task.binding['head_sha'])
        require(binding==task.binding and self.profile(task.profile,task.kind)==task.plan,'STATE_CONFLICT',409)

    def can_claim(self, worker, task):
        return task.profile in worker.profiles

    def claim(self,fingerprint):
        worker=self.worker(fingerprint);require(not worker.paused,'CLEANUP_UNCONFIRMED',503)
        # Lock worker as well as task on PostgreSQL; one outstanding environment per controller.
        db.session.execute(select(Worker).where(Worker.id==worker.id).with_for_update())
        require(db.session.scalar(select(Task.id).where(Task.worker==worker.id,Task.status=='running')) is None,'CLEANUP_UNCONFIRMED',503)
        candidates=db.session.scalars(select(Task).where(Task.status=='queued',Task.available<=self.clock()).order_by(Task.created).with_for_update(skip_locked=True).limit(20)).all()
        for task in candidates:
            if not self.can_claim(worker, task): continue
            if task.deadline<=self.clock(): self.change(task,status='failed',error='DEADLINE_EXCEEDED');self.audit(task,'deadline');continue
            try: self.current_binding(task)
            except BoundaryError as exc:
                if exc.status==503: db.session.rollback();raise
                self.change(task,status='cancelled',error='AUTHORIZATION_OR_INPUT_REVOKED');self.audit(task,'revoked');continue
            self.change(task,status='running',attempt=task.attempt+1,fence=task.fence+1,worker=worker.id,
                        lease_id='lease-'+secrets.token_hex(16),lease_expires=self.clock()+60,
                        attempt_deadline=min(self.clock()+300,task.deadline),runtime=None)
            out=db.session.get(Outbox,task.id);out.acknowledged=True
            self.audit(task,'claimed');db.session.commit();return task
        db.session.commit();return None

    @staticmethod
    def lease(task):
        return {'task_id':task.id,'attempt':task.attempt,'fence':task.fence,'lease_id':task.lease_id,
                'worker_id':task.worker,'expires_at':task.lease_expires}

    def validate_lease(self,worker,task,lease):
        require(type(lease) is dict and task.profile in worker.profiles and lease==self.lease(task) and worker.id==task.worker and task.status=='running'
                and self.clock()<task.lease_expires and self.clock()<task.attempt_deadline and self.clock()<task.deadline,'LEASE_CONFLICT',409)

    def inputs(self,fingerprint,task_id,lease):
        worker=self.worker(fingerprint);task=db.session.get(Task,task_id);require(task is not None,'NOT_FOUND',404)
        self.validate_lease(worker,task,lease);self.current_binding(task)
        path=task.plan.get('input_file');require(type(path) is str,'NOT_CONFIGURED',503)
        raw=private_bytes(path);require(sha(raw)==task.plan['input_digest'],'BINDING_MISMATCH',409)
        return raw

    def renew(self,fingerprint,task_id,lease):
        worker=self.worker(fingerprint);task=db.session.get(Task,task_id);require(task is not None,'NOT_FOUND',404)
        self.validate_lease(worker,task,lease);self.current_binding(task)
        renewed=min(self.clock()+60,task.attempt_deadline,task.deadline)
        if renewed==task.lease_expires: return task
        self.change(task,lease_expires=renewed);self.audit(task,'renewed');db.session.commit();return task

    def attach_runtime(self,task_id,lease,receipt):
        """Operator/controller-side API only. NEVER exposed on user/worker HTTP routes."""
        task=db.session.get(Task,task_id);require(task is not None,'NOT_FOUND',404)
        worker=db.session.get(Worker,task.worker);require(worker is not None and not worker.revoked,'WORKER_UNAUTHENTICATED',401)
        self.validate_lease(worker,task,lease)
        require(type(receipt) is dict and set(receipt)=={'job_id','container_id','binding_digest','config_digest','tool_digest','rules_digest','workflow_digest'})
        for key in ('config_digest','tool_digest','rules_digest','workflow_digest'): require(receipt[key]==task.plan[key],'BINDING_MISMATCH',409)
        require(receipt['binding_digest']==sha(task.binding),'BINDING_MISMATCH',409)
        require(all(type(receipt[k]) is str and re.fullmatch('[A-Za-z0-9_.:-]{1,128}',receipt[k]) for k in ['job_id','container_id']))
        require(task.runtime is None,'STATE_CONFLICT',409)
        self.change(task,runtime=receipt);self.audit(task,'controller-runtime-bound');db.session.commit()

    def attach_completion(self,task_id,lease,report):
        """Trusted controller only, after native output and daemon cleanup verification."""
        task=db.session.get(Task,task_id);require(task is not None,'NOT_FOUND',404)
        worker=db.session.get(Worker,task.worker);require(worker is not None and not worker.revoked,'WORKER_UNAUTHENTICATED',401)
        self.validate_lease(worker,task,lease);self.current_binding(task)
        require(type(report) is dict and task.runtime is not None and report.get('runtime')==task.runtime,'BINDING_MISMATCH',409)
        old=db.session.get(Completion,task_id)
        if old is not None and old.lease==lease:
            require(old.report_digest==sha(report),'STATE_CONFLICT',409);return
        if old is not None:db.session.delete(old);db.session.flush()
        db.session.add(Completion(task_id=task_id,lease=lease,report_digest=sha(report)));self.audit(task,'controller-completion-bound');db.session.commit()

    def gate_candidate(self, task):
        """Ordinary C04 jobs have no trusted merge assignment."""
        return None

    def validate_clean_sources(self, task, report):
        require(all(i['status'] == 'fresh' and self.clock() - i['updated_at'] < 172800
                    for i in report['intelligence']), 'INVALID_REPORT', 422)
        require(task.plan.get('full_intelligence_verified') is True, 'COVERAGE_NOT_CONFIGURED', 503)

    def result(self,fingerprint,task_id,lease,report):
        worker=self.worker(fingerprint);task=db.session.get(Task,task_id);require(task is not None,'NOT_FOUND',404)
        body=sha(report)
        existing=db.session.scalar(select(Report).where(Report.task_id==task_id))
        if existing:
            require(existing.worker==worker.id and existing.lease==lease and existing.digest==body and existing.expires>self.clock(),'LEASE_CONFLICT',409)
            self.current_binding(task);return existing,True
        self.validate_lease(worker,task,lease);self.current_binding(task)
        require(type(report) is dict and set(report)=={'binding','runtime','execution','cleanup','coverage','intelligence','verdict','input_digest','findings'},'INVALID_REPORT',422)
        require(task.runtime is not None and report['runtime']==task.runtime and report['binding']==task.binding and report['input_digest']==task.plan['input_digest'],'BINDING_MISMATCH',409)
        require(report['execution'] in ['succeeded','failed','cancelled','timed_out'] and report['cleanup'] in ['confirmed','failed','unknown'])
        require(report['coverage'] in ['complete','partial','unsupported'] and report['verdict'] in ['pass','block','review','unknown'])
        require(type(report['intelligence']) is list and len(report['intelligence'])==2 and all(type(i) is dict for i in report['intelligence']) and {i.get('kind') for i in report['intelligence']}=={'vulnerability','malicious_package'})
        require(all(set(i)=={'kind','status','updated_at'} and i['status'] in ['fresh','stale','unavailable'] and type(i['updated_at']) is int and 0<=i['updated_at']<=self.clock() for i in report['intelligence']))
        require(type(report['findings']) is list and len(report['findings'])<=1000 and all(type(f) is dict and set(f)=={'rule_id','path_digest','fingerprint','severity'} and all(type(v) is str and len(v)<=128 for v in f.values()) for f in report['findings']))
        if report['verdict']=='pass':
            require(report['execution']=='succeeded' and report['cleanup']=='confirmed' and report['coverage']=='complete'
                    and not report['findings'], 'INVALID_REPORT', 422)
            self.validate_clean_sources(task, report)
        completion=db.session.get(Completion,task.id)
        require(completion is not None,'CONTROL_PLANE_PROOF_REQUIRED',503)
        require(completion.lease==lease and completion.report_digest==body,'BINDING_MISMATCH',409)
        if report['cleanup']!='confirmed': worker.paused=True
        stored=Report(id='report-'+secrets.token_hex(16),task_id=task.id,repository_id=task.repository_id,
                      worker=worker.id,lease=lease,digest=body,content=report,expires=self.clock()+86400,retain_until=self.clock()+2592000)
        db.session.add(stored)
        status='succeeded' if report['execution']=='succeeded' and report['cleanup']=='confirmed' else 'failed'
        self.change(task,status=status,report_id=stored.id,lease_expires=None,error=None if status=='succeeded' else 'EXECUTION_OR_CLEANUP_FAILED')
        self.audit(task,'result-persisted');db.session.commit();return stored,False

    def cancel(self,task_id,actor,grant_id):
        task=db.session.get(Task,task_id);require(task is not None,'NOT_FOUND',404)
        self.resolve(task.repository_id,grant_id)
        require(task.actor_id==actor,'FORBIDDEN',403)
        require(task.status not in TERMINAL,'STATE_CONFLICT',409)
        if task.worker:
            worker=db.session.get(Worker,task.worker);worker.paused=True
        self.change(task,status='cancelled',lease_expires=None,error='CANCELLED');self.audit(task,'cancelled');db.session.commit()
        return task

    def recover(self):
        for task in db.session.scalars(select(Task).where(Task.status.in_(['queued','running'])).with_for_update(skip_locked=True)).all():
            if task.status=='running' and task.lease_expires>self.clock() and task.deadline>self.clock(): continue
            if task.status=='queued' and task.deadline>self.clock(): continue
            if task.worker:
                worker=db.session.get(Worker,task.worker);worker.paused=True
            if task.deadline<=self.clock() or task.attempt>=3:
                self.change(task,status='failed',lease_expires=None,error='DEADLINE_EXCEEDED' if task.deadline<=self.clock() else 'RETRY_EXHAUSTED')
            else:
                self.change(task,status='queued',fence=task.fence+1,lease_expires=None,available=self.clock()+[5,15,15][max(0,task.attempt-1)])
            self.audit(task,'recovered-cleanup-required')
        db.session.commit()

    def commands(self,fingerprint):
        worker=self.worker(fingerprint)
        rows=db.session.scalars(select(ControlOutbox).where(ControlOutbox.worker==worker.id,ControlOutbox.acknowledged.is_(False)).limit(20)).all()
        return [{'id':r.id,'task_id':r.task_id,'action':r.action,'fence':r.fence} for r in rows]

    def acknowledge(self,fingerprint,command_id):
        worker=self.worker(fingerprint);row=db.session.get(ControlOutbox,command_id)
        require(row is not None and row.worker==worker.id,'NOT_FOUND',404)
        row.acknowledged=True;db.session.commit()

    def confirm_cleanup(self,worker_id):
        """Trusted controller only, after external residual check; no worker HTTP route."""
        worker=db.session.get(Worker,worker_id);require(worker is not None,'NOT_FOUND',404)
        require(db.session.scalar(select(Task.id).where(Task.worker==worker_id,Task.status=='running')) is None,'STATE_CONFLICT',409)
        worker.paused=False
        db.session.execute(update(Task).where(Task.worker==worker_id,Task.status=='queued').values(runtime=None,worker=None,version=Task.version+1))
        db.session.commit()

    def reconcile(self):
        created=[]
        for raw,cfg in self.registry['repositories'].items():
            repo=int(raw);binding=self.resolve(repo);key=sha([self.registry['instance_id'],repo,cfg['branch']])
            state=db.session.get(RefState,key);policy=sha(self.registry['profiles'])
            if state is None or state.oid!=binding['head_sha'] or state.policy!=policy:
                hook=self.registry['hook'];task=self.enqueue(repo,binding,hook['profile'],hook['kind']);created.append(task.id)
                if state is None: state=RefState(key=key,repository_id=repo);db.session.add(state)
                state.oid=binding['head_sha'];state.policy=policy;state.observed=self.clock()
        db.session.commit();return created

    def purge(self):
        for row in db.session.scalars(select(Report).where(Report.retain_until<=self.clock())).all(): row.content=None
        db.session.execute(delete(Idempotency).where(Idempotency.expires<=self.clock()))
        db.session.execute(delete(Event).where(Event.received<self.clock()-2592000))
        for task in db.session.scalars(select(Task).where(Task.status.in_(list(TERMINAL)),Task.deadline<self.clock()-2678400)).all():
            db.session.execute(delete(Report).where(Report.task_id==task.id))
            db.session.execute(delete(Completion).where(Completion.task_id==task.id))
            db.session.execute(delete(Outbox).where(Outbox.task_id==task.id))
            db.session.execute(delete(ControlOutbox).where(ControlOutbox.task_id==task.id))
            db.session.execute(delete(Audit).where(Audit.task_id==task.id))
            db.session.delete(task)
        db.session.commit()
