"""Independent integration database only; no Gitea table access."""
from c03.app import db

class Slot(db.Model):
    __tablename__='c08_slots'
    key=db.Column(db.String(64),primary_key=True)
    current=db.Column(db.String(64),nullable=False)
    generation=db.Column(db.BigInteger,nullable=False,default=0)

class Candidate(db.Model):
    __tablename__='c08_candidates'
    id=db.Column(db.String(64),primary_key=True)
    binding=db.Column(db.JSON,nullable=False)
    version=db.Column(db.Integer,nullable=False,default=0)
    created=db.Column(db.BigInteger,nullable=False)
    active_evidence=db.Column(db.JSON,nullable=False,default=dict)

class Evidence(db.Model):
    __tablename__='c08_evidence'
    __table_args__=(db.UniqueConstraint('candidate','kind','task_id',name='c08_evidence_task_unique'),)
    id=db.Column(db.String(64),primary_key=True)
    candidate=db.Column(db.String(64),nullable=False,index=True)
    kind=db.Column(db.String(16),nullable=False)
    task_id=db.Column(db.String(100),nullable=False)
    content=db.Column(db.JSON,nullable=False)
    digest=db.Column(db.String(64),nullable=False)
    provenance=db.Column(db.String(64),nullable=False)

class Approval(db.Model):
    __tablename__='c08_approvals'
    __table_args__=(db.UniqueConstraint('candidate','actor',name='c08_approval_actor_unique'),)
    id=db.Column(db.String(64),primary_key=True)
    candidate=db.Column(db.String(64),nullable=False,index=True)
    actor=db.Column(db.BigInteger,nullable=False)
    person=db.Column(db.String(100),nullable=False)
    roles=db.Column(db.JSON,nullable=False)
    policy_digest=db.Column(db.String(64),nullable=False)
    reason=db.Column(db.String(500),nullable=False)
    expires=db.Column(db.BigInteger,nullable=False)
    active=db.Column(db.Boolean,nullable=False,default=True)
    grant_id=db.Column(db.String(64),nullable=True)

class Item(db.Model):
    __tablename__='c08_items'
    id=db.Column(db.String(64),primary_key=True)
    candidate=db.Column(db.String(64),nullable=False,index=True)
    text=db.Column(db.String(1000),nullable=False)
    opened_by=db.Column(db.BigInteger,nullable=False)
    origin_item=db.Column(db.String(64),nullable=True)
    resolved_by=db.Column(db.BigInteger,nullable=True)
    reason=db.Column(db.String(500),nullable=True)
    state=db.Column(db.String(16),nullable=False,default='open')

class ExceptionCase(db.Model):
    __tablename__='c08_exceptions'
    id=db.Column(db.String(64),primary_key=True)
    candidate=db.Column(db.String(64),nullable=False,index=True)
    finding=db.Column(db.JSON,nullable=False)
    expires=db.Column(db.BigInteger,nullable=False)
    reason=db.Column(db.String(500),nullable=False)
    proof_digest=db.Column(db.String(64),nullable=False)
    proposer=db.Column(db.BigInteger,nullable=False)
    proposer_person=db.Column(db.String(100),nullable=False)
    proposer_grant=db.Column(db.String(64),nullable=True)
    reviewer=db.Column(db.BigInteger,nullable=True)
    reviewer_person=db.Column(db.String(100),nullable=True)
    reviewer_grant=db.Column(db.String(64),nullable=True)
    state=db.Column(db.String(16),nullable=False,default='requested')

class MergeRequest(db.Model):
    __tablename__='c08_merge_requests'
    id=db.Column(db.String(64),primary_key=True)
    candidate=db.Column(db.String(64),nullable=False,index=True)
    actor=db.Column(db.BigInteger,nullable=False)
    key=db.Column(db.String(64),unique=True,nullable=False)
    body=db.Column(db.String(64),nullable=False)
    state=db.Column(db.String(32),nullable=False,default='queued')
    error=db.Column(db.String(64),nullable=True)
    scope=db.Column(db.String(64),nullable=False,default='platform-merge-closed')

class Permit(db.Model):
    __tablename__='c08_permits'
    nonce_digest=db.Column(db.String(64),primary_key=True)
    request_id=db.Column(db.String(64),nullable=False,index=True)
    candidate=db.Column(db.String(64),nullable=False)
    version=db.Column(db.Integer,nullable=False)
    binding_digest=db.Column(db.String(64),nullable=False)
    evidence_digest=db.Column(db.String(64),nullable=False)
    created=db.Column(db.BigInteger,nullable=False)
    expires=db.Column(db.BigInteger,nullable=False)
    state=db.Column(db.String(16),nullable=False,default='issued')

class Audit(db.Model):
    __tablename__='c08_audit'
    sequence=db.Column(db.Integer,primary_key=True,autoincrement=True)
    candidate=db.Column(db.String(64),nullable=False,index=True)
    actor=db.Column(db.String(100),nullable=False)
    action=db.Column(db.String(64),nullable=False)
    data=db.Column(db.JSON,nullable=False)
    created=db.Column(db.BigInteger,nullable=False)
    previous=db.Column(db.String(64),nullable=False)
    digest=db.Column(db.String(64),nullable=False)

class UpstreamObservation(db.Model):
    __tablename__='c08_upstream_observations'
    id=db.Column(db.String(64),primary_key=True)
    candidate=db.Column(db.String(64),nullable=True,index=True)
    repository_id=db.Column(db.BigInteger,nullable=False,index=True)
    report_id=db.Column(db.String(64),nullable=False)
    task_id=db.Column(db.String(64),nullable=False)
    binding=db.Column(db.JSON,nullable=False)
    runtime=db.Column(db.JSON,nullable=False)
    report_digest=db.Column(db.String(64),nullable=False)
    reason=db.Column(db.String(100),nullable=False)


class NativeAssignment(db.Model):
    __tablename__ = 'c08_native_assignments'

    id = db.Column(db.String(64), primary_key=True)
    candidate = db.Column(db.String(64), nullable=False)
    kind = db.Column(db.String(16), nullable=False)
    task_id = db.Column(db.String(64), nullable=False, unique=True)
    task_created = db.Column(db.BigInteger, nullable=False)
    plan_digest = db.Column(db.String(64), nullable=False)
