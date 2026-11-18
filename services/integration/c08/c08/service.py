"""Trusted evidence, review/issue/exception state and one-use authorization.

Control methods register/observe/issue/execute are deliberately not HTTP routes.
Only the explicit local component fixture has an implemented atomic adapter;
production Gitea merge remains closed until a reviewed platform adapter exists.
"""
import copy,re,secrets,time
from sqlalchemy import select,update,func
from c03.app import db,BoundaryError,Grant,upstream,digest,now
from c04.ledger import require,sha
from . import native, protocol as p
from .gitea_observer import GiteaMergeComponent
from .models import Slot,Candidate,Evidence,Approval,Item,ExceptionCase,MergeRequest,Permit,Audit

class Service:
    def __init__(self,app):self.app=app;self.clock=app.config.get('C08_CLOCK',lambda:int(time.time()))
    @property
    def policy(self):
        loader=self.app.config.get('C08_POLICY_LOADER')
        return p.policy(loader() if loader else self.app.config['C08_POLICY'])
    @staticmethod
    def slot_key(binding):return sha([binding['instance_id'],binding['repository_id'],binding['pr_number']])
    def register(self,binding):
        require(type(binding) is dict and set(binding)==p.BINDING-{'generation'},'INVALID_CANDIDATE',422)
        value=copy.deepcopy(binding);value['generation']=1;p.binding(value,self.policy);key=self.slot_key(value)
        slot=db.session.scalar(select(Slot).where(Slot.key==key).with_for_update().execution_options(populate_existing=True))
        current=None
        if slot is not None:
            current=db.session.get(Candidate,slot.current)
            if current is not None and {k:v for k,v in current.binding.items() if k!='generation'}==binding:return current
            value['generation']=slot.generation+1
        else:
            slot=Slot(key=key,current=sha(value),generation=0);db.session.add(slot);db.session.flush()
        require(db.session.scalar(select(func.count()).select_from(Candidate))<10000,'CAPACITY_EXCEEDED',503)
        row=Candidate(id=sha(value),binding=value,created=self.clock(),version=0,active_evidence={});db.session.add(row);db.session.flush()
        self.audit(row,'controller','candidate-registered')
        if current is not None:
            for old_item in db.session.scalars(select(Item).where(Item.candidate==current.id,Item.state=='open')).all():
                carried=Item(id='item-'+secrets.token_hex(16),candidate=row.id,text=old_item.text,opened_by=old_item.opened_by,origin_item=old_item.origin_item or old_item.id,state='open')
                db.session.add(carried);self.audit(row,'controller','unresolved-item-carried',{'origin_item':carried.origin_item,'item_id':carried.id})
        slot.current=row.id;slot.generation=value['generation'];db.session.commit();return row
    def current(self,repo,number):
        require(type(repo) is int and type(number) is int,'NOT_FOUND',404)
        key=sha([self.policy['instance_id'],repo,number]);slot=db.session.get(Slot,key)
        require(slot is not None,'NOT_FOUND',404);return self.lock(slot.current)
    def lock(self,cid):
        row=db.session.get(Candidate,cid);require(row is not None,'NOT_FOUND',404)
        slot=db.session.scalar(select(Slot).where(Slot.key==self.slot_key(row.binding)).with_for_update().execution_options(populate_existing=True))
        require(slot is not None and slot.current==cid,'STALE_CANDIDATE',409)
        return db.session.scalar(select(Candidate).where(Candidate.id==cid).with_for_update().execution_options(populate_existing=True))
    def touch(self,row,version):
        require(type(version) is int and version==row.version,'VERSION_CONFLICT',409)
        result=db.session.execute(update(Candidate).where(Candidate.id==row.id,Candidate.version==version).values(version=version+1),execution_options={'synchronize_session':False})
        require(result.rowcount==1,'VERSION_CONFLICT',409);db.session.expire(row)
    def audit(self,row,actor,action,data=None):
        last=db.session.scalar(select(Audit).where(Audit.candidate==row.id).order_by(Audit.sequence.desc()).limit(1))
        value={'candidate':row.id,'actor':str(actor),'action':action,'data':data or {},'created':self.clock(),'previous':last.digest if last else '0'*64}
        db.session.add(Audit(**value,digest=sha(value)))
    def verify_audit(self,row):
        rows=db.session.scalars(select(Audit).where(Audit.candidate==row.id).order_by(Audit.sequence)).all();require(rows,'AUDIT_UNAVAILABLE',503);previous='0'*64
        for event in rows:
            value={k:getattr(event,k) for k in ['candidate','actor','action','data','created','previous']}
            require(event.previous==previous and event.digest==sha(value),'AUDIT_UNAVAILABLE',503);previous=event.digest
    def reviewer(self,row,actor,roles=None):
        repo=self.policy['repositories'].get(str(row.binding['repository_id']));staff=repo['reviewers'].get(str(actor)) if repo else None
        require(staff is not None and (roles is None or set(roles)&set(staff['roles'])),'FORBIDDEN',403)
        require(actor!=row.binding['author_id'] and staff['person']!=row.binding['author_person'],'SELF_APPROVAL',403);return staff
    def live_reviewer(self,row,actor,grant_id):
        if self.app.testing and grant_id is None:return
        grant=db.session.get(Grant,grant_id,populate_existing=True) if type(grant_id) is str else None
        require(grant is not None and grant.user_id==actor and grant.expires>now() and grant.instance_digest==digest(self.app.config['C03_GITEA_ORIGIN']+'|'+self.app.config['C03_CLIENT_ID']),'STALE_REVIEW_IDENTITY',403)
        try:
            token=self.app.extensions['c03_cipher'].decrypt(grant.token).decode();client=upstream(token)
            upstream_actor = client.get('/user').get('id')
            require(type(upstream_actor) is int and upstream_actor == actor, 'STALE_REVIEW_IDENTITY', 403)
            repo=client.get('/repositories/'+str(row.binding['repository_id']))
            require(type(repo.get('id')) is int and repo['id'] == row.binding['repository_id']
                    and repo.get('permissions', {}).get('pull') is True, 'STALE_REVIEW_IDENTITY', 403)
        except BoundaryError:raise
        except Exception:raise BoundaryError('REVIEW_IDENTITY_UNAVAILABLE',503) from None
    def approve(self,actor,cid,version,reason,expires,grant_id=None):
        row=self.lock(cid);p.binding(row.binding,self.policy);staff=self.reviewer(row,actor,['code','security']);self.live_reviewer(row,actor,grant_id)
        require(type(reason) is str and 1<=len(reason)<=500,'BAD_REQUEST',400)
        require(type(expires) is int and self.clock()<expires<=self.clock()+86400,'STALE_APPROVAL',409)
        self.touch(row,version);key=sha([cid,actor]);old=db.session.get(Approval,key)
        if old is None:old=Approval(id=key,candidate=cid,actor=actor,person=staff['person'],roles=staff['roles'],policy_digest=sha(self.policy),reason=reason,expires=expires,active=True);db.session.add(old)
        else:old.person=staff['person'];old.roles=staff['roles'];old.policy_digest=sha(self.policy);old.reason=reason;old.expires=expires;old.active=True
        old.grant_id=grant_id
        self.audit(row,actor,'approved',{'expires':expires,'reason_digest':sha(reason)});db.session.commit();return row
    def revoke(self,actor,cid,version):
        row=self.lock(cid);self.reviewer(row,actor);approval=db.session.get(Approval,sha([cid,actor]));require(approval is not None,'NOT_FOUND',404)
        self.touch(row,version);approval.active=False;self.audit(row,actor,'approval-revoked');db.session.commit()
    def open_item(self,actor,cid,version,text):
        row=self.lock(cid);require(type(text) is str and 1<=len(text)<=1000,'BAD_REQUEST',400)
        require(db.session.scalar(select(func.count()).select_from(Item).where(Item.candidate==cid))<100,'CAPACITY_EXCEEDED',429)
        self.touch(row,version);item=Item(id='item-'+secrets.token_hex(16),candidate=cid,text=text,opened_by=actor,state='open');db.session.add(item);self.audit(row,actor,'item-opened',{'item_id':item.id});db.session.commit();return item
    def resolve(self,actor,cid,item_id,version,reason):
        row=self.lock(cid);self.reviewer(row,actor,['code','security']);item=db.session.get(Item,item_id)
        require(item is not None and item.candidate==cid,'NOT_FOUND',404);require(item.state=='open','STATE_CONFLICT',409)
        require(type(reason) is str and 1<=len(reason)<=500,'BAD_REQUEST',400)
        self.touch(row,version);item.state='resolved';item.resolved_by=actor;item.reason=reason;self.audit(row,actor,'item-resolved',{'item_id':item.id,'reason_digest':sha(reason)});db.session.commit()
    def observe(self, cid, observation):
        require(type(observation) is p.Observation, 'CONTROL_PLANE_PROOF_REQUIRED', 503)
        require(self.app.testing and observation.provenance == 'synthetic-component-fixture',
                'UNTRUSTED_PRODUCER', 403)
        row = self.lock(cid)
        return self._record_observation(row, observation, self.policy)

    def _record_observation(self, row, observation, policy):
        p.binding(row.binding, policy)
        data = p.validate_observation(observation, row.binding, policy, self.clock())
        cid = row.id
        self.verify_audit(row);key=sha([cid,data['kind'],data['task_id']]);old=db.session.get(Evidence,key)
        if old is not None:
            require(old.digest==sha(data) and old.provenance==observation.provenance,'REPORT_CONFLICT',409);return old
        old=Evidence(id=key,candidate=cid,kind=data['kind'],task_id=data['task_id'],content=copy.deepcopy(data),digest=sha(data),provenance=observation.provenance)
        db.session.add(old);self.touch(row,row.version);row.active_evidence={**row.active_evidence,data['kind']:key}
        self.audit(row,'controller','evidence-observed',{'kind':data['kind'],'digest':old.digest,'provenance':old.provenance});db.session.commit();return old
    @staticmethod
    def non_waivable(finding):
        return finding['confirmed'] and finding['kind'] in ('secret', 'malicious_package')

    def finding(self,row,key):
        require(type(key) is dict and set(key)=={'kind','rule_id','fingerprint'},'BAD_REQUEST',400)
        require(type(key['kind']) is str and type(key['rule_id']) is str and p.hex64(key['fingerprint']) and '*' not in key['rule_id'],'BAD_REQUEST',400)
        report_digests = set()
        for eid in row.active_evidence.values():
            entry = db.session.get(Evidence, eid)
            require(entry is not None and entry.digest == sha(entry.content), 'REPORT_INTEGRITY', 503)
            for finding in entry.content['findings']:
                if all(finding[field] == value for field, value in key.items()):
                    require(not self.non_waivable(finding), 'NON_WAIVABLE', 403)
                    report_digests.add(entry.digest)
        require(report_digests, 'NOT_FOUND', 404)
        return {**key, 'report_digests': sorted(report_digests)}
    def propose_exception(self,actor,cid,version,key,reason,expires,proof_digest,grant_id=None):
        row=self.lock(cid);staff=self.reviewer(row,actor,['governance']);self.live_reviewer(row,actor,grant_id);key=self.finding(row,key)
        require(type(reason) is str and 1<=len(reason)<=500 and p.hex64(proof_digest),'BAD_REQUEST',400)
        require(type(expires) is int and self.clock()<expires<=self.clock()+86400,'EXCEPTION_EXPIRED',409)
        self.touch(row,version);case=ExceptionCase(id='exception-'+secrets.token_hex(16),candidate=cid,finding=key,expires=expires,reason=reason,proof_digest=proof_digest,proposer=actor,proposer_person=staff['person'],proposer_grant=grant_id,state='requested')
        db.session.add(case);self.audit(row,actor,'exception-requested',{'exception_id':case.id,'finding':key,'proof_digest':proof_digest});db.session.commit();return case
    def approve_exception(self,actor,cid,eid,version,grant_id=None):
        row=self.lock(cid);staff=self.reviewer(row,actor,['security']);self.live_reviewer(row,actor,grant_id);case=db.session.get(ExceptionCase,eid)
        require(case is not None and case.candidate==cid,'NOT_FOUND',404)
        require(case.state=='requested' and case.expires>self.clock(),'EXCEPTION_EXPIRED',409)
        proposer=self.reviewer(row,case.proposer,['governance']);require(proposer['person']==case.proposer_person and actor!=case.proposer and staff['person']!=case.proposer_person,'SELF_APPROVAL',403)
        key = {field: case.finding[field] for field in ('kind', 'rule_id', 'fingerprint')}
        require(self.finding(row, key) == case.finding, 'STALE_EXCEPTION_EVIDENCE', 409)
        self.touch(row,version);case.state='approved';case.reviewer=actor;case.reviewer_person=staff['person'];case.reviewer_grant=grant_id;self.audit(row,actor,'exception-approved',{'exception_id':eid});db.session.commit()
    def revoke_exception(self,actor,cid,eid,version,reason):
        row=self.lock(cid);self.reviewer(row,actor,['governance','security']);case=db.session.get(ExceptionCase,eid)
        require(case is not None and case.candidate==cid,'NOT_FOUND',404)
        require(case.state in ['requested','approved'],'STATE_CONFLICT',409)
        require(type(reason) is str and 1<=len(reason)<=500,'BAD_REQUEST',400)
        self.touch(row,version);case.state='revoked';self.audit(row,actor,'exception-revoked',{'exception_id':eid,'reason_digest':sha(reason)});db.session.commit()
    def exception_for(self, row, finding, report_digest):
        key = {field: finding[field] for field in ('kind', 'rule_id', 'fingerprint')}
        for case in db.session.scalars(select(ExceptionCase).where(ExceptionCase.candidate==row.id,ExceptionCase.state=='approved')).all():
            if (case.expires <= self.clock()
                    or report_digest not in case.finding.get('report_digests', [])
                    or any(case.finding.get(field) != value for field, value in key.items())):
                continue
            a=self.reviewer(row,case.proposer,['governance']);d=self.reviewer(row,case.reviewer,['security'])
            self.live_reviewer(row,case.proposer,case.proposer_grant);self.live_reviewer(row,case.reviewer,case.reviewer_grant)
            if a['person']==case.proposer_person and d['person']==case.reviewer_person and a['person']!=d['person']:return case
        return None
    def evaluate(self,cid):
        row = self.lock(cid)
        policy = self.policy
        p.binding(row.binding, policy)
        self.verify_audit(row)
        reasons=[];digests={};deadlines=[]
        pull_checked = False
        for kind in p.KINDS:
            eid=row.active_evidence.get(kind);entry=db.session.get(Evidence,eid) if eid else None
            if entry is None:reasons.append(kind+':MISSING');continue
            try:
                require(entry.candidate == cid and entry.kind == kind and entry.digest == sha(entry.content),
                        'REPORT_INTEGRITY', 503)
                if entry.provenance == native.PROVENANCE:
                    if not pull_checked:
                        native.verify_current_pull(self, row, policy)
                        pull_checked = True
                    native.revalidate(self, row, entry, policy)
                else:
                    require(self.app.testing and entry.provenance == 'synthetic-component-fixture',
                            'UNTRUSTED_PRODUCER', 403)
                data = p.validate_observation(p.Observation(entry.content, entry.provenance), row.binding, policy, self.clock())
                require(data['kind'] == kind, 'REPORT_INTEGRITY', 503)
                require(data['execution']=='succeeded' and data['cleanup']=='confirmed' and data['coverage']=='complete','CHECK_INCOMPLETE',403)
                require(data['verdict'] in ['pass','block'],'UNKNOWN_VERDICT',403)
                blocking=[f for f in data['findings'] if f['blocking'] or f['kind'] in ['secret','malicious_package'] or f['severity'] in ['high','critical']]
                require(data['verdict']!='block' or blocking,'INCONSISTENT_REPORT',403)
                for finding in blocking:
                    require(not self.non_waivable(finding), 'NON_WAIVABLE', 403)
                    exception=self.exception_for(row, finding, entry.digest)
                    require(exception is not None,'BLOCKING_FINDING',403);deadlines.append(exception.expires)
                digests[kind]=entry.digest;deadlines.append(data['expires']);deadlines += [i['expires'] for i in data['intelligence']]
            except BoundaryError as exc:reasons.append(kind+':'+exc.code)
        approvals=[]
        for approval in db.session.scalars(select(Approval).where(Approval.candidate==cid,Approval.active.is_(True))).all():
            try:
                staff=self.reviewer(row,approval.actor,['code','security']);self.live_reviewer(row,approval.actor,approval.grant_id)
                require(approval.expires>self.clock() and approval.policy_digest==sha(self.policy) and staff['person']==approval.person and staff['roles']==approval.roles,'STALE_APPROVAL',409)
                approvals.append(approval);deadlines.append(approval.expires)
            except BoundaryError:continue
        codes={a.person for a in approvals if 'code' in a.roles};security={a.person for a in approvals if 'security' in a.roles}
        if not codes:reasons.append('APPROVAL_REQUIRED')
        if row.binding['critical'] and not any(c!=s for c in codes for s in security):reasons.append('INDEPENDENT_SECURITY_APPROVAL_REQUIRED')
        if db.session.scalar(select(Item.id).where(Item.candidate==cid,Item.state=='open').limit(1)):reasons.append('UNRESOLVED_ITEMS')
        adapter=self.app.config.get('C08_ATOMIC_ADAPTER');atomic=self.app.testing and getattr(adapter,'component_fixture',False) is True
        # No deployed-platform atomic adapter is implemented or implied by C07.
        if not atomic:reasons.append('ATOMIC_PLATFORM_CONTROL_UNAVAILABLE')
        return {'candidate':cid,'version':row.version,'binding_digest':sha(row.binding),'evidence_ready':not any(r!='ATOMIC_PLATFORM_CONTROL_UNAVAILABLE' for r in reasons),
                'merge_ready':not reasons,'reasons':reasons,'evidence_digest':sha(digests),'valid_until':min(deadlines) if deadlines else self.clock(),
                'scope':'synthetic-evidence/local-Git-component' if atomic else 'platform-merge-closed'}
    def request_merge(self,actor,cid,key,head,base):
        row=self.lock(cid);require(head==row.binding['head_sha'] and base==row.binding['base_sha'],'STALE_CANDIDATE',409)
        require(type(key) is str and re.fullmatch('[A-Za-z0-9_.:-]{16,128}',key),'BAD_REQUEST',400)
        scoped=sha([actor,key]);body=sha([cid,head,base]);old=db.session.scalar(select(MergeRequest).where(MergeRequest.key==scoped))
        if old:require(old.body==body,'IDEMPOTENCY_CONFLICT',409);return old
        require(db.session.scalar(select(func.count()).select_from(MergeRequest).where(MergeRequest.candidate==cid))<100,'RATE_LIMITED',429)
        old=MergeRequest(id='merge-'+secrets.token_hex(16),candidate=cid,actor=actor,key=scoped,body=body,state='queued');db.session.add(old)
        self.audit(row,actor,'merge-requested',{'request_id':old.id});db.session.commit();return old
    def issue(self,request_id):
        try:return self._issue(request_id)
        except Exception:db.session.rollback();raise
    def _issue(self,request_id):
        request=db.session.get(MergeRequest,request_id);require(request is not None,'NOT_FOUND',404);row=self.lock(request.candidate)
        request=db.session.scalar(select(MergeRequest).where(MergeRequest.id==request_id).with_for_update().execution_options(populate_existing=True))
        result=self.evaluate(row.id);require(result['merge_ready'],'GATE_CLOSED',403)
        require(request.state=='queued','STATE_CONFLICT',409)
        nonce=secrets.token_hex(32);expires=min(self.clock()+self.policy['permit_seconds'],result['valid_until'])
        require(expires>self.clock(),'AUTHORIZATION_EXPIRED',409)
        permit=Permit(nonce_digest=sha(nonce),request_id=request.id,candidate=row.id,version=row.version,binding_digest=sha(row.binding),evidence_digest=result['evidence_digest'],created=self.clock(),expires=expires,state='issued')
        db.session.add(permit);request.state='authorized';self.audit(row,'controller','permit-issued',{'request_id':request.id,'expires':expires});db.session.commit();return nonce
    def execute(self,nonce):
        try:return self._execute(nonce)
        except Exception:db.session.rollback();raise
    def _execute(self,nonce):
        require(type(nonce) is str and p.hex64(nonce),'INVALID_PERMIT',403)
        permit=db.session.scalar(select(Permit).where(Permit.nonce_digest==sha(nonce)).with_for_update().execution_options(populate_existing=True))
        require(permit is not None and permit.state=='issued','PERMIT_REPLAY',409)
        row=self.lock(permit.candidate);request=db.session.get(MergeRequest,permit.request_id)
        require(request.state=='authorized','STATE_CONFLICT',409)
        # Burn before touching Git. A crash can lose availability, never create a
        # second usable authorization after an external commit/DB commit split.
        permit_id, candidate_id, request_id = permit.nonce_digest, permit.candidate, request.id
        permit.state = 'burned'
        request.state = 'executing'
        db.session.commit()
        write_may_have_started = False
        try:
            permit = db.session.get(Permit, permit_id)
            row = self.lock(candidate_id)
            result = self.evaluate(row.id)
            require(result['merge_ready'] and permit.version == row.version
                    and permit.binding_digest == sha(row.binding)
                    and permit.evidence_digest == result['evidence_digest'], 'STALE_AUTHORIZATION', 409)
            require(self.clock() < permit.expires, 'AUTHORIZATION_EXPIRED', 409)
            adapter = self.app.config['C08_ATOMIC_ADAPTER']

            def final_check():
                nonlocal write_may_have_started
                again = self.evaluate(row.id)
                require(self.clock() < permit.expires and again['merge_ready']
                        and again['version'] == permit.version
                        and again['evidence_digest'] == permit.evidence_digest, 'STALE_AUTHORIZATION', 409)
                write_may_have_started = True

            proof = adapter.commit(row.binding, final_check)
            require(write_may_have_started and proof.get('new_oid') == row.binding['candidate_oid']
                    and proof.get('old_oid') == row.binding['base_sha']
                    and proof.get('signature_verified') is True, 'ATOMIC_PROOF_INVALID', 503)
            request = db.session.get(MergeRequest, request_id)
            request.state = 'merged'
            gitea_confirmed = isinstance(adapter, GiteaMergeComponent)
            request.scope = GiteaMergeComponent.scope if gitea_confirmed else 'local-Git-component-only'
            permit.state = 'consumed'
            self.audit(row, 'controller', 'fixture-gitea-merge-confirmed' if gitea_confirmed else 'component-ref-updated', {
                'request_id': request.id, 'proof_digest': sha(proof),
            })
            db.session.commit()
            return proof
        except Exception as exc:
            db.session.rollback()
            # The slot may already have moved. Lock the old record for its audit
            # trail without requiring it to be the current candidate.
            row = db.session.scalar(select(Candidate).where(Candidate.id == candidate_id).with_for_update())
            request = db.session.get(MergeRequest, request_id, populate_existing=True)
            if request.state == 'executing':
                if write_may_have_started:
                    request.state = 'unknown'
                    request.error = 'EXECUTION_UNKNOWN'
                else:
                    request.state = 'rejected'
                    request.error = exc.code if isinstance(exc, BoundaryError) else 'EXECUTION_FAILED'
                self.audit(row, 'controller', 'authorization-' + request.state, {
                    'request_id': request.id, 'error': request.error,
                })
                db.session.commit()
            raise BoundaryError('MERGE_NOT_CONFIRMED', 503) from None
