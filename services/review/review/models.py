"""Durable publish/update request ledger.

Every row belongs to the review schema of the shared integration database, so
the table set can be created and migrated idempotently by `flask init-db`
without touching Gitea's own tables.
"""
from c03.app import db


PENDING = 'pending'
APPROVED = 'approved'
REJECTED = 'rejected'
WITHDRAWN = 'withdrawn'
STATUSES = (PENDING, APPROVED, REJECTED, WITHDRAWN)

# Workflow stages. A publish request walks 分团委 → 分党委 → 智慧校园部; a
# branch update inserts the repository originator before 智慧校园部.
LEAGUE = 'league'
PARTY = 'party'
ORIGINATOR = 'originator'
CAMPUS = 'campus'
ROLE_LABELS = {LEAGUE: '分团委', PARTY: '分党委', CAMPUS: '智慧校园部'}
STAGE_LABELS = {
    LEAGUE: '分团委审核',
    PARTY: '分党委审核',
    ORIGINATOR: '原创者审核',
    CAMPUS: '智慧校园部审核',
}
STAGE_SEQUENCES = {
    'publish': (LEAGUE, PARTY, CAMPUS),
    'branch_update': (LEAGUE, PARTY, ORIGINATOR, CAMPUS),
}
KINDS = tuple(STAGE_SEQUENCES)

STAGES = (
    'submitted',        # 提交申请
    'resubmitted',      # 驳回或撤回后重新提交
    'league_approved',  # 分团委通过
    'party_approved',   # 分党委通过
    'originator_approved',  # 原创者通过
    'originator_confirmed',  # 原作者本人提交时确认
    'campus_approved',  # 智慧校园部通过
    'approved',         # 审核通过
    'published',        # 公开发布（可见性已切换）
    'merged',           # 分支更新已合入默认分支
    'rejected',         # 审核驳回
    'withdrawn',        # 提交者撤回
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


class ReviewRole(db.Model):
    """Explicit 分团委/分党委 reviewer assignment.

    Site administrators act as 智慧校园部; the two middle review stages need an
    explicit grant so a normal account cannot approve them by guessing an id.
    """

    __tablename__ = 'review_roles'

    user_id = db.Column(db.BigInteger, primary_key=True)
    login = db.Column(db.String(255), nullable=False, unique=True)
    role = db.Column(db.String(16), nullable=False)
    granted_by_login = db.Column(db.String(255), nullable=False)
    updated_at = db.Column(db.BigInteger, nullable=False)


class ReviewRoleClaim(db.Model):
    """One-time self-declared identity from the signup/identity page."""

    __tablename__ = 'review_role_claims'

    user_id = db.Column(db.BigInteger, primary_key=True)
    login = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(16), nullable=False)
    claimed_at = db.Column(db.BigInteger, nullable=False)


class ReviewStage(db.Model):
    """Current workflow position and branch-update target for one request."""

    __tablename__ = 'review_request_stages'

    request_id = db.Column(db.String(36),
                           db.ForeignKey('review_publish_requests.id', ondelete='CASCADE'),
                           primary_key=True)
    kind = db.Column(db.String(16), nullable=False, default='publish')
    stage = db.Column(db.String(24), nullable=False, default=LEAGUE)
    originator_login = db.Column(db.String(255))
    branch = db.Column(db.String(255))
    base_branch = db.Column(db.String(255))
    commit_sha = db.Column(db.String(64))


class ReviewRoundLink(db.Model):
    """The new request after a withdrawn or rejected round."""

    __tablename__ = 'review_round_links'

    request_id = db.Column(db.String(36),
                           db.ForeignKey('review_publish_requests.id', ondelete='CASCADE'),
                           primary_key=True)
    previous_request_id = db.Column(db.String(36),
                                    db.ForeignKey('review_publish_requests.id'),
                                    nullable=False)


class ReviewEffect(db.Model):
    """Durable intent for the external side effect of a final decision.

    The row is committed before Gitea is touched, so a crash or upstream error
    between "approved" and "published/merged" is visible and retryable instead of
    leaving a public repository without a review record.
    """

    __tablename__ = 'review_effects'

    request_id = db.Column(db.String(36),
                           db.ForeignKey('review_publish_requests.id', ondelete='CASCADE'),
                           primary_key=True)
    kind = db.Column(db.String(16), nullable=False)      # publish | branch_merge
    status = db.Column(db.String(16), nullable=False, default='pending', index=True)
    actor_id = db.Column(db.BigInteger, nullable=False)
    actor_login = db.Column(db.String(255), nullable=False)
    note = db.Column(db.Text, nullable=False, default='')
    version = db.Column(db.BigInteger, nullable=False)
    branch = db.Column(db.String(255))
    base_branch = db.Column(db.String(255))
    commit_sha = db.Column(db.String(64))
    error = db.Column(db.String(48))
    created_at = db.Column(db.BigInteger, nullable=False)
    updated_at = db.Column(db.BigInteger, nullable=False)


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
