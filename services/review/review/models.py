"""Durable publish-request ledger.

Every row belongs to the review schema of the shared integration database, so
the table set can be created and migrated idempotently by `flask init-db`
without touching Gitea's own tables.
"""
from c03.app import db


PENDING = 'pending'
APPROVED = 'approved'
REJECTED = 'rejected'
STATUSES = (PENDING, APPROVED, REJECTED)

STAGES = (
    'submitted',    # 提交申请
    'resubmitted',  # 驳回后修改并重新提交
    'approved',     # 审核通过
    'published',    # 公开发布（可见性已切换）
    'rejected',     # 审核驳回
)


class PublishRequest(db.Model):
    __tablename__ = 'review_publish_requests'

    id = db.Column(db.String(36), primary_key=True)
    repo_id = db.Column(db.BigInteger, nullable=False, index=True)
    repo_owner = db.Column(db.String(255), nullable=False)
    repo_name = db.Column(db.String(255), nullable=False)
    submitter_id = db.Column(db.BigInteger, nullable=False)
    submitter_login = db.Column(db.String(255), nullable=False)
    summary = db.Column(db.Text, nullable=False, default='')
    status = db.Column(db.String(16), nullable=False, default=PENDING, index=True)
    attempts = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.BigInteger, nullable=False)
    updated_at = db.Column(db.BigInteger, nullable=False)
    decided_by_id = db.Column(db.BigInteger)
    decided_by_login = db.Column(db.String(255))
    decided_at = db.Column(db.BigInteger)
    decision_note = db.Column(db.Text)
    published = db.Column(db.Boolean, nullable=False, default=False)
    published_at = db.Column(db.BigInteger)

    __table_args__ = (
        db.Index('review_one_pending_per_repo', 'repo_id', unique=True,
                 postgresql_where=db.text("status = 'pending'"),
                 sqlite_where=db.text("status = 'pending'")),
    )


class PublishEvent(db.Model):
    __tablename__ = 'review_publish_events'

    id = db.Column(db.BigInteger().with_variant(db.Integer, 'sqlite'),
                   primary_key=True, autoincrement=True)
    request_id = db.Column(db.String(36),
                           db.ForeignKey('review_publish_requests.id', ondelete='CASCADE'),
                           nullable=False, index=True)
    stage = db.Column(db.String(24), nullable=False)
    actor_id = db.Column(db.BigInteger, nullable=False)
    actor_login = db.Column(db.String(255), nullable=False)
    note = db.Column(db.Text, nullable=False, default='')
    created_at = db.Column(db.BigInteger, nullable=False, index=True)
