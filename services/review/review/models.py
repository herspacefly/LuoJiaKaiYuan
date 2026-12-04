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


class PublishSnapshot(db.Model):
    __tablename__ = 'review_publish_snapshots'

    request_id = db.Column(db.String(36),
                           db.ForeignKey('review_publish_requests.id', ondelete='CASCADE'), primary_key=True)
    submission = db.Column(db.Integer, primary_key=True)
    commit_sha = db.Column(db.String(64))


class StaticReviewSettings(db.Model):
    __tablename__ = 'review_static_settings'

    id = db.Column(db.Integer, primary_key=True)
    endpoint = db.Column(db.String(512), nullable=False)
    model = db.Column(db.String(128), nullable=False)
    protocol = db.Column(db.String(32), nullable=False, server_default='chat_completions')
    encrypted_key = db.Column(db.LargeBinary, nullable=False)
    enabled = db.Column(db.Boolean, nullable=False)


class StaticReview(db.Model):
    __tablename__ = 'review_static_jobs'

    request_id = db.Column(db.String(36),
                           db.ForeignKey('review_publish_requests.id', ondelete='CASCADE'),
                           primary_key=True)
    submission = db.Column(db.Integer, primary_key=True)
    commit = db.Column(db.String(64))
    consent_id = db.Column(db.String(64), nullable=False)
    grant_id = db.Column(db.String(64))
    grant_user_id = db.Column(db.BigInteger)
    status = db.Column(db.String(16), nullable=False, index=True)
    error = db.Column(db.String(48))
    lease_id = db.Column(db.String(32))
    lease_until = db.Column(db.BigInteger)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.BigInteger, nullable=False)
    updated_at = db.Column(db.BigInteger, nullable=False)
    result = db.Column(db.JSON)


class ReviewRound(db.Model):
    __tablename__ = 'review_rounds'

    request_id = db.Column(db.String(36),
                           db.ForeignKey('review_publish_requests.id', ondelete='CASCADE'),
                           primary_key=True)
    source_repo_id = db.Column(db.BigInteger, nullable=False)
    source_branch = db.Column(db.String(255), nullable=False)
    target_branch = db.Column(db.String(255), nullable=False)
    base_sha = db.Column(db.String(64))
    previous_request_id = db.Column(db.String(36), db.ForeignKey('review_publish_requests.id'))
    phase = db.Column(db.String(24), nullable=False, index=True)
    author_reviewer_id = db.Column(db.BigInteger)


class RepositoryAuthor(db.Model):
    __tablename__ = 'review_repository_authors'

    repo_id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(db.BigInteger, nullable=False)
    login = db.Column(db.String(255), nullable=False)
    nominated_by_id = db.Column(db.BigInteger, nullable=False)
    nominated_at = db.Column(db.BigInteger, nullable=False)
    confirmed_at = db.Column(db.BigInteger)
