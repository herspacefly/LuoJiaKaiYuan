"""Object-scoped reports, distinct-person decisions and private execution outbox."""
import fcntl
import os
import stat
import re
import secrets
import time
from contextlib import contextmanager
from functools import wraps
from sqlalchemy import select,update,delete,func
from c03.app import db,identity,require_repository,BoundaryError
from c04.ledger import sha,require,Task,Worker
from .policy import validate

CATEGORIES={'vulnerability','research','suspected_abuse'}
RANK={'read':1,'write':2,'admin':3}


def serialized(method):
    @wraps(method)
    def guarded(self,*args,**kwargs):
        with self.execution_lock(exclusive=False):
            return method(self,*args,**kwargs)
    return guarded


class Target(db.Model):
    __tablename__='c09_targets'
    repository_id=db.Column(db.BigInteger,primary_key=True)
    case_id=db.Column(db.String(64),nullable=True)


class Case(db.Model):
    __tablename__='c09_cases'
    id=db.Column(db.String(64),primary_key=True)
    repository_id=db.Column(db.BigInteger,nullable=False,index=True)
    state=db.Column(db.String(32),nullable=False)
    version=db.Column(db.Integer,nullable=False,default=0)
    classification=db.Column(db.String(32),nullable=True)
    snapshot=db.Column(db.JSON,nullable=True)
    proposal=db.Column(db.JSON,nullable=True)
    approval=db.Column(db.JSON,nullable=True)
    operation=db.Column(db.String(64),nullable=True)
    receipts=db.Column(db.JSON,nullable=True)
    created=db.Column(db.BigInteger,nullable=False)
    closed=db.Column(db.BigInteger,nullable=True)
    last_error=db.Column(db.String(64),nullable=True)


class Report(db.Model):
    __tablename__='c09_reports'
    id=db.Column(db.String(64),primary_key=True)
    actor=db.Column(db.BigInteger,nullable=False,index=True)
    case_id=db.Column(db.String(64),nullable=False,index=True)
    repository_id=db.Column(db.BigInteger,nullable=False)
    category=db.Column(db.String(32),nullable=False)
    description=db.Column(db.Text,nullable=False)
    evidence_digest=db.Column(db.String(64),nullable=False)
    semantic=db.Column(db.String(64),nullable=False,unique=True)
    created=db.Column(db.BigInteger,nullable=False)


class RequestKey(db.Model):
    __tablename__='c09_request_keys'
    key=db.Column(db.String(64),primary_key=True)
    body=db.Column(db.String(64),nullable=False)
    report_id=db.Column(db.String(64),nullable=False)
    created=db.Column(db.BigInteger,nullable=False)


class Audit(db.Model):
    __tablename__='c09_audit'
    sequence=db.Column(db.Integer,primary_key=True,autoincrement=True)
    case_id=db.Column(db.String(64),nullable=False,index=True)
    actor=db.Column(db.String(64),nullable=False)
    action=db.Column(db.String(64),nullable=False)
    data=db.Column(db.JSON,nullable=False)
    created=db.Column(db.BigInteger,nullable=False)
    previous=db.Column(db.String(64),nullable=False)
    digest=db.Column(db.String(64),nullable=False)


class Service:
    def __init__(self,app):
        self.app=app;self.clock=app.config.get('C09_CLOCK',lambda:int(time.time()))

    @property
    def policy(self):
        loader=self.app.config.get('C09_POLICY_LOADER')
        return validate(loader() if loader else self.app.config['C09_POLICY'])

    def target(self,repo):
        require(type(repo) is int and 0<repo<2**63,'NOT_FOUND',404)
        require(str(repo) in self.policy['repositories'],'NOT_FOUND',404)
        row=db.session.scalar(select(Target).where(Target.repository_id==repo).with_for_update().execution_options(populate_existing=True))
        require(row is not None,'MIGRATION_REQUIRED',503)
        return row

    def case(self,cid):
        repo=db.session.scalar(select(Case.repository_id).where(Case.id==cid))
        require(repo is not None,'NOT_FOUND',404)
        self.target(repo)
        row=db.session.scalar(select(Case).where(Case.id==cid).with_for_update().execution_options(populate_existing=True))
        require(row is not None,'NOT_FOUND',404);return row

    def staff(self,actor,repo,roles=None):
        row=self.policy['staff'].get(str(actor))
        require(row is not None and repo in row['repositories'] and (roles is None or row['role'] in roles),'NOT_FOUND',404)
        return row

    def change(self,case,version,**values):
        require(type(version) is int and version==case.version,'VERSION_CONFLICT',409)
        changed=db.session.execute(update(Case).where(Case.id==case.id,Case.version==version).values(**values,version=version+1),execution_options={'synchronize_session':False})
        require(changed.rowcount==1,'VERSION_CONFLICT',409);db.session.expire(case)

    def audit(self,case,actor,action,data=None):
        last=db.session.scalar(select(Audit).where(Audit.case_id==case.id).order_by(Audit.sequence.desc()).limit(1))
        previous=last.digest if last else '0'*64
        value={'case_id':case.id,'actor':str(actor),'action':action,'data':data or {},'created':self.clock(),'previous':previous}
        db.session.add(Audit(**value,digest=sha(value)))

    def verify_audit(self,case):
        previous='0'*64
        for row in db.session.scalars(select(Audit).where(Audit.case_id==case.id).order_by(Audit.sequence)).all():
            value={k:getattr(row,k) for k in ['case_id','actor','action','data','created','previous']}
            require(row.previous==previous and row.digest==sha(value),'AUDIT_UNAVAILABLE',503);previous=row.digest

    @serialized
    def submit(self,actor,key,payload):
        require(type(payload) is dict and set(payload)=={'repository_id','category','description','evidence_digest'},'BAD_REQUEST',400)
        require(db.session.scalar(select(Target).where(Target.repository_id==0).with_for_update()) is not None,'MIGRATION_REQUIRED',503)
        repo=payload['repository_id'];self.target(repo);require_repository(repo)
        require(type(key) is str and re.fullmatch('[A-Za-z0-9_.:-]{16,128}',key),'BAD_REQUEST',400)
        require(type(payload['category']) is str and payload['category'] in CATEGORIES and type(payload['description']) is str and 1<=len(payload['description'])<=1000,'BAD_REQUEST',400)
        require(type(payload['evidence_digest']) is str and re.fullmatch('[0-9a-f]{64}',payload['evidence_digest']),'BAD_REQUEST',400)
        scoped=sha([actor,key]);body=sha(payload);old=db.session.get(RequestKey,scoped)
        if old:
            require(old.body==body,'IDEMPOTENCY_CONFLICT',409);return db.session.get(Report,old.report_id),True
        require(db.session.scalar(select(func.count()).select_from(RequestKey))<10000,'RATE_LIMITED',429)
        require(db.session.scalar(select(func.count()).select_from(RequestKey).where(RequestKey.key.is_not(None),RequestKey.created>self.clock()-3600,RequestKey.report_id.in_(select(Report.id).where(Report.actor==actor))))<5,'RATE_LIMITED',429)
        target=self.target(repo);case=self.case(target.case_id) if target.case_id else None
        if case is None or case.state in ['restored','closed_no_action']:
            case=Case(id='case-'+secrets.token_hex(16),repository_id=repo,state='submitted',version=0,created=self.clock())
            db.session.add(case);target.case_id=case.id;db.session.flush()
        semantic=sha([actor,payload,case.id]);old=db.session.scalar(select(Report).where(Report.semantic==semantic))
        if old is None:
            require(db.session.scalar(select(func.count()).select_from(Report))<10000,'RATE_LIMITED',429)
            # New evidence invalidates an unexecuted decision, including failed
            # operations awaiting retry. Never reuse approval of an older case view.
            if case.proposal is not None and case.state not in ['restricted','appeal_review']:
                state={'restriction_authorized':'triaged','restore_authorized':'appeal_review'}.get(case.state,case.state)
                self.change(case,case.version,state=state,proposal=None,approval=None)
            old=Report(id='report-'+secrets.token_hex(16),actor=actor,case_id=case.id,repository_id=repo,
                category=payload['category'],description=payload['description'],evidence_digest=payload['evidence_digest'],semantic=semantic,created=self.clock())
            db.session.add(old);self.audit(case,actor,'report-submitted',{'report_id':old.id,'evidence_digest':old.evidence_digest})
        db.session.add(RequestKey(key=scoped,body=body,report_id=old.id,created=self.clock()));db.session.commit();return old,False

    def report_view(self,actor,rid):
        row=db.session.get(Report,rid);require(row is not None and row.actor==actor,'NOT_FOUND',404)
        case=db.session.get(Case,row.case_id)
        state='closed' if case.state in ['closed_no_action','restored'] else 'reviewing' if case.state!='submitted' else 'submitted'
        return {'id':row.id,'status':state,'created_at':row.created}

    def list_cases(self,actor):
        role=self.policy['staff'].get(str(actor));require(role is not None and role['repositories'],'NOT_FOUND',404)
        rows=db.session.scalars(select(Case).where(Case.repository_id.in_(role['repositories'])).order_by(Case.created.desc(),Case.id).limit(20)).all()
        result=[]
        for row in rows:
            case=self.case(row.id);self.audit(case,actor,'case-index-read')
            result.append({'id':case.id,'repository_id':case.repository_id,'state':case.state,'version':case.version})
        db.session.commit();return result

    def case_view(self,actor,cid):
        case=self.case(cid);self.staff(actor,case.repository_id);self.audit(case,actor,'case-read');db.session.commit()
        return {'id':case.id,'repository_id':case.repository_id,'state':case.state,'version':case.version,'classification':case.classification,
                'snapshot_digest':sha(case.snapshot) if case.snapshot else None,'proposal':case.proposal,'approval':case.approval,
                'last_error':case.last_error,'reports':[{'category':r.category,'description':r.description,'evidence_digest':r.evidence_digest} for r in db.session.scalars(select(Report).where(Report.case_id==cid)).all()]}

    def triage(self,actor,cid,version,classification):
        case=self.case(cid);self.staff(actor,case.repository_id,['A','D'])
        require(case.state in ['submitted','triaged'],'STATE_CONFLICT',409)
        require(classification in ['research','vulnerability','suspected_abuse','confirmed_abuse'],'BAD_REQUEST',400)
        self.change(case,version,state='triaged',classification=classification,proposal=None,approval=None)
        self.audit(case,actor,'triaged',{'classification':classification});db.session.commit();return case

    @serialized
    def capture(self,cid,adapter):
        """Private operator only; never registered as a browser or worker route."""
        case=self.case(cid);require(case.state=='triaged','STATE_CONFLICT',409)
        self.verify_audit(case);snapshot=adapter.snapshot(case.repository_id)
        require(snapshot['repository_id']==case.repository_id and snapshot['private'] is True,'UNSUPPORTED_TARGET',409)
        require(snapshot['owner_id']==self.policy['repositories'][str(case.repository_id)]['owner_id'],'STATE_CONFLICT',409)
        self.change(case,case.version,snapshot=snapshot,proposal=None,approval=None)
        self.audit(case,'controller','snapshot-captured',{'snapshot_digest':sha(snapshot)});db.session.commit()

    def uninvolved(self,case,*actors):
        involved={case.snapshot['owner_id'],self.policy['repositories'][str(case.repository_id)]['custodian_id']}
        involved.update(row['id'] for row in case.snapshot['collaborators'] if row['permission'] in ['write','admin'])
        involved.update(db.session.scalars(select(Report.actor).where(Report.case_id==case.id)).all())
        people={self.policy['staff'][str(uid)]['person'] for uid in involved if str(uid) in self.policy['staff']}
        for actor in actors:
            require(actor not in involved and self.staff(actor,case.repository_id)['person'] not in people,'CONFLICT_OF_INTEREST',403)

    @serialized
    def decide(self,actor,cid,payload):
        require(type(payload) is dict and set(payload)=={'version','phase','action','reason','evidence_digest','expires'},'BAD_REQUEST',400)
        case=self.case(cid);role=self.staff(actor,case.repository_id,['A','D'])
        require(case.snapshot is not None,'SNAPSHOT_REQUIRED',409)
        self.uninvolved(case,actor)
        require(type(payload['reason']) is str and 1<=len(payload['reason'])<=500 and type(payload['evidence_digest']) is str and re.fullmatch('[0-9a-f]{64}',payload['evidence_digest']),'BAD_REQUEST',400)
        require(type(payload['expires']) is int and self.clock()<payload['expires']<=self.clock()+86400,'DECISION_EXPIRED',409)
        if payload['phase']=='propose':
            require(role['role']=='A','FORBIDDEN',403)
            action=payload['action'];require(action in ['restrict','restore','close'],'BAD_REQUEST',400)
            allowed=case.state in ['triaged','restricting','restricted'] and case.classification=='confirmed_abuse' if action=='restrict' else case.state in ['appeal_review','restoring'] if action=='restore' else case.state=='triaged'
            require(allowed,'STATE_CONFLICT',409)
            proposal={'action':action,'actor':actor,'person':role['person'],'reason':payload['reason'],'evidence_digest':payload['evidence_digest'],
                      'expires':payload['expires'],'policy_digest':sha(self.policy),'snapshot_digest':sha(case.snapshot),
                      'original_approvers':case.receipts.get('approvers',[]) if case.receipts else []}
            self.change(case,payload['version'],proposal=proposal,approval=None)
        else:
            require(payload['phase']=='approve' and role['role']=='D','FORBIDDEN',403)
            p=case.proposal;require(case.state in ['triaged','appeal_review','restricting','restricted','restoring'],'STATE_CONFLICT',409)
            require(p is not None and p['action']==payload['action'] and p['expires']>self.clock() and p['policy_digest']==sha(self.policy),'DECISION_EXPIRED',409)
            self.uninvolved(case,p['actor'])
            require(role['person']!=p['person'] and actor!=p['actor'],'CONFLICT_OF_INTEREST',403)
            if p['action']=='restore':require(role['person'] not in p['original_approvers'],'CONFLICT_OF_INTEREST',403)
            approval={'actor':actor,'person':role['person'],'evidence_digest':payload['evidence_digest'],'reason':payload['reason'],'expires':min(payload['expires'],p['expires'])}
            action_state={'restrict':'restriction_authorized','restore':'restore_authorized','close':'closed_no_action'}[p['action']]
            values={}
            if p['action']=='restrict':
                # Preserve every restriction decision, even if entry verification
                # later fails. Reapproval must not erase appeal recusals.
                values['receipts']={**(case.receipts or {}),'approvers':sorted(set((case.receipts or {}).get('approvers',[])+[p['person'],role['person']])),
                                    'restriction_reason':p['reason'],'review_due_at':approval['expires']}
            self.change(case,payload['version'],state=action_state,approval=approval,operation='operation-'+secrets.token_hex(16),closed=self.clock() if p['action']=='close' else None,**values)
        self.audit(case,actor,'decision-'+payload['phase'],{'action':payload['action'],'evidence_digest':payload['evidence_digest']});db.session.commit();return case

    @serialized
    def appeal(self,actor,cid,version,reason):
        case=self.case(cid);require(case.snapshot is not None and actor==case.snapshot['owner_id'],'NOT_FOUND',404)
        require(case.state=='restricted' and type(reason) is str and 1<=len(reason)<=500,'STATE_CONFLICT',409)
        self.change(case,version,state='appeal_review',proposal=None,approval=None)
        self.audit(case,actor,'appeal-submitted',{'reason':reason});db.session.commit();return case

    def owner_cases(self,actor):
        rows=db.session.scalars(select(Case).where(Case.snapshot['owner_id'].as_integer()==actor).order_by(Case.created.desc(),Case.id).limit(20)).all()
        return [{'id':c.id,'state':c.state,'version':c.version,
                 'reason':(c.receipts or {}).get('restriction_reason'),
                 'review_due_at':(c.receipts or {}).get('review_due_at')} for c in rows]

    @contextmanager
    def execution_lock(self,exclusive=True):
        # Decisions and evidence writers share this lock across external calls
        # and commits, so an operation cannot execute under replaced approvals.
        path=self.app.config.get('C09_EXECUTION_LOCK')
        require(type(path) is str and os.path.isabs(path),'NOT_CONFIGURED',503)
        fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
        try:
            st=os.fstat(fd)
            require(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and st.st_mode&0o077==0,'NOT_CONFIGURED',503)
            try:fcntl.flock(fd,(fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)|fcntl.LOCK_NB)
            except BlockingIOError:raise BoundaryError('CONTROLLER_BUSY',409) from None
            yield
        except Exception:
            db.session.rollback();raise
        finally:os.close(fd)

    def execute(self,cid,adapter):
        with self.execution_lock():
            return self._execute(cid,adapter)

    def _execute(self,cid,adapter):
        case=self.case(cid);self.verify_audit(case);p=case.proposal;a=case.approval
        require(p is not None and a is not None and a['expires']>self.clock() and p['policy_digest']==sha(self.policy) and p['snapshot_digest']==sha(case.snapshot),'DECISION_EXPIRED',409)
        # Recheck configured roles/persons after queueing; browser assertions are not authority.
        require(self.staff(p['actor'],case.repository_id,['A'])['person']==p['person'] and self.staff(a['actor'],case.repository_id,['D'])['person']==a['person'] and p['person']!=a['person'],'CONFLICT_OF_INTEREST',403)
        self.uninvolved(case,p['actor'],a['actor'])
        state='restricting' if p['action']=='restrict' else 'restoring'
        terminal='restricted' if p['action']=='restrict' else 'restored'
        if case.state==terminal:return case
        require(case.state in [state,'restriction_authorized' if p['action']=='restrict' else 'restore_authorized'],'STATE_CONFLICT',409)
        self.target(case.repository_id)
        # Check before gating new claims: existing jobs must retain their normal
        # authenticated completion path. A paused worker/assigned retry is still
        # unconfirmed even when a browser has ACKed a stop command.
        idle=True
        for task in db.session.scalars(select(Task).where(Task.repository_id==case.repository_id)).all():
            worker=db.session.get(Worker,task.worker,populate_existing=True) if task.worker else None
            if task.status=='running' or (task.worker and (task.status=='queued' or worker is None or worker.paused)):
                idle=False
        if not idle:
            self.change(case,case.version,last_error='ACTIVE_WORK_REQUIRES_CLEANUP')
            self.audit(case,'controller','admission-blocked',{'error':'ACTIVE_WORK_REQUIRES_CLEANUP'});db.session.commit()
            raise BoundaryError('EXECUTION_INCOMPLETE',503)
        self.change(case,case.version,state=state,last_error=None);self.audit(case,'controller',state,{'operation':case.operation});db.session.commit()
        try:
            # Active workers need external cleanup proof, never an ACK-only assertion.
            running=db.session.scalars(select(Task).where(Task.repository_id==case.repository_id,Task.status=='running')).all()
            require(not running,'ACTIVE_WORK_REQUIRES_CLEANUP',503)
            for task in db.session.scalars(select(Task).where(Task.repository_id==case.repository_id,Task.status=='queued')).all():
                self.app.extensions['c04'].change(task,status='cancelled',lease_expires=None,error='REPOSITORY_RESTRICTED')
                self.app.extensions['c04'].audit(task,'cancelled')
            db.session.commit()
            if p['action']=='restrict':adapter.restrict(case.snapshot)
            else:adapter.restore(case.snapshot,self.policy['repositories'][str(case.repository_id)]['restore_cap'])
            proof=adapter.verify(case.snapshot,'restricted' if p['action']=='restrict' else 'restored')
            require(type(proof) is dict and proof.get('repository_id')==case.repository_id and proof.get('inventory_digest')==case.snapshot['inventory_digest']
                    and proof.get('complete') is True,'ENTRY_VERIFICATION_FAILED',503)
            # Release any response-spanning session state and CAS the same operation.
            db.session.expire_all();case=self.case(cid)
            require(case.state==state and case.proposal==p and case.approval==a,'VERSION_CONFLICT',409)
            receipt={**(case.receipts or {}),'operation':case.operation,'proof':proof}
            self.change(case,case.version,state=terminal,receipts=receipt,closed=self.clock() if terminal=='restored' else None)
            self.audit(case,'controller',terminal,{'proof_digest':sha(proof)});db.session.commit();return case
        except Exception as exc:
            db.session.rollback();case=self.case(cid)
            if p['action']=='restore':
                try:
                    adapter.quarantine(case.snapshot)
                    self.audit(case,'controller','restore-compensated')
                except Exception:
                    self.audit(case,'controller','compensation-incomplete')
            self.change(case,case.version,last_error=exc.code if isinstance(exc,BoundaryError) else 'DEPENDENCY_UNAVAILABLE')
            self.audit(case,'controller','execution-failed',{'state':case.state,'error':case.last_error});db.session.commit()
            raise BoundaryError('EXECUTION_INCOMPLETE',503) from None

    def purge(self):
        """Closed cases only; never removes a live restriction or reopens access."""
        purged={'reports':0,'cases':0}
        for cid in db.session.scalars(select(Case.id).where(Case.closed.is_not(None))).all():
            case=self.case(cid)
            age=self.clock()-case.closed
            if age>=90*86400:
                ids=select(Report.id).where(Report.case_id==case.id)
                db.session.execute(delete(RequestKey).where(RequestKey.report_id.in_(ids)))
                purged['reports']+=db.session.execute(delete(Report).where(Report.case_id==case.id)).rowcount
                if case.snapshot is not None:
                    self.audit(case,'controller','sensitive-data-expired',{'snapshot_digest':sha(case.snapshot)})
                    case.snapshot=None;case.proposal=None;case.approval=None
            if age>=180*86400:
                db.session.execute(update(Target).where(Target.case_id==case.id).values(case_id=None))
                db.session.execute(delete(Audit).where(Audit.case_id==case.id));db.session.delete(case);purged['cases']+=1
        db.session.commit();return purged
