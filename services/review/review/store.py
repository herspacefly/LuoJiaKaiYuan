"""Persistence helpers for publish/update requests and their append-only trail."""
import time
from uuid import uuid4

from sqlalchemy import and_, delete, select, update
from sqlalchemy.exc import IntegrityError

from c03.app import db

from .models import (APPROVED, CAMPUS, LEAGUE, ORIGINATOR, PARTY, PENDING, REJECTED, STAGE_LABELS,
                     STAGE_SEQUENCES, WITHDRAWN, PublishEvent, PublishRequest, PublishSnapshot,
                     ReviewEffect, ReviewRole, ReviewRoleClaim, ReviewRoundLink, ReviewStage,
                     StaticReview)


class ReviewConflict(Exception):
    """The request moved while the caller was looking at it."""


def now():
    return int(time.time())


def events(request_id):
    return list(db.session.scalars(
        select(PublishEvent).where(PublishEvent.request_id == request_id)
        .order_by(PublishEvent.id)))


def record(request_id, stage, actor, note=''):
    db.session.add(PublishEvent(request_id=request_id, stage=stage,
                                actor_id=actor['id'], actor_login=actor['login'],
                                note=note, created_at=now()))


def pending_for(repo_id):
    return db.session.scalar(
        select(PublishRequest).where(PublishRequest.repo_id == repo_id,
                                     PublishRequest.status == PENDING))


def latest_for(repo_id, *, lock=False):
    query = (select(PublishRequest).where(PublishRequest.repo_id == repo_id)
        .order_by(PublishRequest.created_at.desc(), PublishRequest.updated_at.desc(), PublishRequest.id.desc())
        .limit(1))
    if lock:
        query = query.with_for_update()
    return db.session.scalar(query)


def get(request_id, *, lock=False):
    return db.session.get(PublishRequest, request_id, with_for_update=lock, populate_existing=lock)


def for_author(user_id, limit=100):
    return list(db.session.scalars(
        select(PublishRequest).where(PublishRequest.submitter_id == user_id)
        .order_by(PublishRequest.created_at.desc(), PublishRequest.updated_at.desc()).limit(limit)))


def published_requests(limit=200):
    """Approved publish requests, newest first, for protection backfill."""
    return list(db.session.scalars(
        select(PublishRequest).where(PublishRequest.status == APPROVED,
                                     PublishRequest.published.is_(True))
        .order_by(PublishRequest.updated_at.desc()).limit(limit)))


def pending_list(limit=100):
    return list(db.session.scalars(
        select(PublishRequest).where(PublishRequest.status == PENDING)
        .order_by(PublishRequest.created_at).limit(limit)))


def repo_history(repo_id, *, submitter_id=None, limit=50):
    query = select(PublishRequest).where(PublishRequest.repo_id == repo_id)
    if submitter_id is not None:
        query = query.where(PublishRequest.submitter_id == submitter_id)
    return list(db.session.scalars(query.order_by(PublishRequest.created_at.desc(), PublishRequest.updated_at.desc()).limit(limit)))


def originator_pending(login):
    """Request ids waiting specifically for this user's originator review."""
    return list(db.session.scalars(
        select(PublishRequest.id)
        .join(ReviewStage, ReviewStage.request_id == PublishRequest.id)
        .where(PublishRequest.status == PENDING, ReviewStage.stage == ORIGINATOR,
               ReviewStage.originator_login == login)))


def role_for(user_id):
    row = role_record(user_id)
    return row.role if row is not None else None


def role_list():
    return list(db.session.scalars(
        select(ReviewRole).where(ReviewRole.granted_by_login != 'self-signup')
        .order_by(ReviewRole.role, ReviewRole.login)))


def role_record(user_id):
    row = db.session.get(ReviewRole, user_id)
    return row if row is not None and row.granted_by_login != 'self-signup' else None


def claim_for(user_id):
    return db.session.get(ReviewRoleClaim, user_id)


def pending_role_claims():
    active_assignment = and_(ReviewRole.user_id == ReviewRoleClaim.user_id,
                             ReviewRole.granted_by_login != 'self-signup')
    return list(db.session.scalars(select(ReviewRoleClaim).outerjoin(ReviewRole, active_assignment)
        .where(ReviewRoleClaim.role.in_((LEAGUE, PARTY)), ReviewRole.user_id.is_(None))
        .order_by(ReviewRoleClaim.claimed_at, ReviewRoleClaim.user_id).limit(100)))


def claim_role(user_id, login, role):
    row = claim_for(user_id)
    if row is None:
        row = ReviewRoleClaim(user_id=user_id, login=login, role=role, claimed_at=now())
        db.session.add(row)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            row = claim_for(user_id)
            if row is None:
                raise
    if row.role != role:
        raise ReviewConflict('ROLE_ALREADY_CLAIMED')
    return row


def assign_role(login, user_id, role, actor_login):
    if role not in (LEAGUE, 'party'):
        raise ValueError('INVALID_ROLE')
    row = db.session.get(ReviewRole, user_id)
    if row is None:
        row = ReviewRole(user_id=user_id, login=login, role=role,
                         granted_by_login=actor_login, updated_at=now())
        db.session.add(row)
    else:
        row.login, row.role = login, role
        row.granted_by_login, row.updated_at = actor_login, now()
    db.session.commit()
    return row


def remove_role(user_id):
    db.session.execute(delete(ReviewRole).where(ReviewRole.user_id == user_id))
    db.session.commit()


def stage_for(request_id):
    return db.session.get(ReviewStage, request_id)


def sequence_for(stage):
    if stage is None:
        return STAGE_SEQUENCES['publish']
    return STAGE_SEQUENCES.get(stage.kind, STAGE_SEQUENCES['publish'])


def is_final_stage(stage):
    return stage is not None and stage.stage == sequence_for(stage)[-1]


def _stage_row(request_id, kind, branch, base_branch, originator_login, commit_sha):
    row = db.session.get(ReviewStage, request_id)
    if row is None:
        row = ReviewStage(request_id=request_id)
        db.session.add(row)
    row.kind = kind
    row.stage = LEAGUE
    row.originator_login = originator_login
    row.branch = branch
    row.base_branch = base_branch
    row.commit_sha = commit_sha
    return row


def open_request(repo, submitter, summary, *, commit_sha=None, static_review=None,
                 kind='publish', branch=None, base_branch=None, originator_login=None):
    """Create a new round without rewriting the previous decision or version."""
    previous = latest_for(repo['id'], lock=True)
    if pending_for(repo['id']) is not None:
        db.session.rollback()
        raise ReviewConflict('ALREADY_PENDING')
    retry = (previous is not None and previous.status in (REJECTED, WITHDRAWN)
             and previous.submitter_id == submitter['id'])
    created = now()
    version = max(created, previous.updated_at + 1) if previous is not None else created
    row = PublishRequest(id=str(uuid4()), repo_id=repo['id'], repo_owner=repo['owner'],
                         repo_name=repo['name'], submitter_id=submitter['id'],
                         submitter_login=submitter['login'], summary=summary,
                         status=PENDING, attempts=previous.attempts + 1 if retry else 1,
                         created_at=created, updated_at=version, published=False)
    db.session.add(row)
    try:
        db.session.flush()
        _stage_row(row.id, kind, branch, base_branch, originator_login, commit_sha)
        if retry:
            db.session.add(ReviewRoundLink(request_id=row.id, previous_request_id=previous.id))
        record(row.id, 'resubmitted' if retry else 'submitted', submitter, summary)
        db.session.add(PublishSnapshot(request_id=row.id, submission=row.attempts, commit_sha=commit_sha))
        if static_review is not None:
            static_review.request_id = row.id
            static_review.submission = row.attempts
            db.session.add(static_review)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ReviewConflict('ALREADY_PENDING') from None
    return row


def withdraw(row, actor, version):
    if row.status != PENDING or row.updated_at != version:
        raise ReviewConflict('REQUEST_STATE_CHANGED')
    stamp = max(now(), version + 1)
    changed = db.session.execute(update(PublishRequest)
        .where(PublishRequest.id == row.id, PublishRequest.status == PENDING,
               PublishRequest.updated_at == version)
        .values(status=WITHDRAWN, updated_at=stamp))
    if changed.rowcount != 1:
        db.session.rollback()
        raise ReviewConflict('REQUEST_STATE_CHANGED')
    db.session.execute(update(StaticReview)
        .where(StaticReview.request_id == row.id, StaticReview.status.in_(('queued', 'running')))
        .values(status='skipped', error='REVIEW_REQUEST_WITHDRAWN', lease_id=None,
                lease_until=None, updated_at=stamp))
    record(row.id, WITHDRAWN, actor)
    db.session.commit()
    return row


def decide_stage(request_id, actor, decision, note, version):
    """Move one stage, or close the request, against a stale-version guard.

    Returns ``(request, next_stage_or_None)``. The caller performs the final
    side effect (publish visibility or branch merge) before this call.
    """
    row = db.session.get(PublishRequest, request_id, with_for_update=True)
    if row is None:
        raise ReviewConflict('NOT_FOUND')
    if row.status != PENDING or row.updated_at != version:
        db.session.rollback()
        raise ReviewConflict('REQUEST_STATE_CHANGED')
    stage = stage_for(request_id)
    if stage is None:
        raise ReviewConflict('REVIEW_ROUND_NEEDS_RESUBMIT')
    current = stage.stage
    seq = sequence_for(stage)
    position = seq.index(current) if current in seq else len(seq) - 1
    stamp = max(now(), version + 1)
    if decision == REJECTED:
        row.status = REJECTED
        row.decided_by_id, row.decided_by_login = actor['id'], actor['login']
        row.decided_at, row.decision_note, row.updated_at = stamp, note, stamp
        record(request_id, 'rejected', actor, note)
        db.session.commit()
        return row, None
    record(request_id, current + '_approved', actor, note)
    if position < len(seq) - 1:
        next_stage = seq[position + 1]
        if (next_stage == ORIGINATOR and stage.originator_login == row.repo_owner
                and stage.originator_login == row.submitter_login):
            record(request_id, 'originator_confirmed',
                   {'id': row.submitter_id, 'login': row.submitter_login})
            next_stage = CAMPUS
        stage.stage = next_stage
        row.updated_at = stamp
        db.session.commit()
        return row, stage.stage
    row.status = APPROVED
    row.decided_by_id, row.decided_by_login = actor['id'], actor['login']
    row.decided_at, row.decision_note, row.updated_at = stamp, note, stamp
    # The external side effect (visibility flip or branch merge) is applied by
    # the caller and recorded by complete_effect(); the ledger never claims a
    # publication that Gitea did not confirm.
    db.session.commit()
    return row, None


def begin_effect(row, actor, *, kind, version, note='', branch=None, base_branch=None,
                 commit_sha=None):
    """Persist the intent to change Gitea before the change is attempted."""
    effect = db.session.get(ReviewEffect, row.id)
    if effect is None:
        effect = ReviewEffect(request_id=row.id, created_at=now())
        db.session.add(effect)
    stamp = now()
    effect.kind = kind
    effect.status = 'pending'
    effect.actor_id, effect.actor_login = actor['id'], actor['login']
    effect.note, effect.version = note, version
    effect.branch, effect.base_branch, effect.commit_sha = branch, base_branch, commit_sha
    effect.error, effect.updated_at = None, stamp
    db.session.commit()
    return effect


def effect_for(request_id):
    return db.session.get(ReviewEffect, request_id)


def fail_effect(request_id, code):
    effect = db.session.get(ReviewEffect, request_id)
    if effect is None:
        return None
    effect.status, effect.error, effect.updated_at = 'failed', code, now()
    db.session.commit()
    return effect


def complete_effect(request_id, actor):
    """Confirm the side effect and append the published/merged audit event."""
    row = db.session.get(PublishRequest, request_id, with_for_update=True)
    effect = db.session.get(ReviewEffect, request_id)
    if row is None or effect is None:
        db.session.rollback()
        raise ReviewConflict('NOT_FOUND')
    stamp = max(now(), row.updated_at + 1)
    effect.status, effect.error, effect.updated_at = 'applied', None, stamp
    if effect.kind == 'publish':
        row.published, row.published_at = True, stamp
        record(request_id, 'published', actor, '')
    else:
        record(request_id, 'merged', actor, '')
    row.updated_at = stamp
    db.session.commit()
    return row


def snapshot_for(row):
    return db.session.get(PublishSnapshot, (row.id, row.attempts))


def serialize(request, with_events=True):
    stage = stage_for(request.id)
    payload = {
        'id': request.id,
        'repo': {'owner': request.repo_owner, 'name': request.repo_name,
                 'id': request.repo_id},
        'submitter': {'login': request.submitter_login},
        'summary': request.summary,
        'status': request.status,
        'attempts': request.attempts,
        'created_at': request.created_at,
        'updated_at': request.updated_at,
        'decided_by': request.decided_by_login,
        'decided_at': request.decided_at,
        'decision_note': request.decision_note,
        'published': request.published,
        'published_at': request.published_at,
        'kind': stage.kind if stage is not None else 'publish',
        'stage': stage.stage if stage is not None else None,
        'stage_label': STAGE_LABELS.get(stage.stage, '') if stage is not None else '',
        'originator': stage.originator_login if stage is not None else None,
        'branch': stage.branch if stage is not None else None,
        'base_branch': stage.base_branch if stage is not None else None,
    }
    effect = db.session.get(ReviewEffect, request.id)
    payload['effect'] = None if effect is None else {
        'kind': effect.kind, 'status': effect.status, 'error': effect.error}
    candidate = snapshot_for(request)
    if candidate is not None:
        payload['commit_sha'] = candidate.commit_sha
    if with_events:
        retry = db.session.get(ReviewRoundLink, request.id)
        if retry is not None:
            payload['previous_request_id'] = retry.previous_request_id
        payload['events'] = [{'stage': entry.stage, 'actor': entry.actor_login,
                              'note': entry.note, 'created_at': entry.created_at}
                             for entry in events(request.id)]
    return payload
