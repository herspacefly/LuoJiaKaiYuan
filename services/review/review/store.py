"""Persistence helpers for publish requests and their append-only event trail."""
import time
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from c03.app import db

from .models import APPROVED, PENDING, REJECTED, PublishEvent, PublishRequest, PublishSnapshot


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
    return db.session.get(PublishRequest, request_id, with_for_update=lock)


def for_author(user_id, limit=100):
    return list(db.session.scalars(
        select(PublishRequest).where(PublishRequest.submitter_id == user_id)
        .order_by(PublishRequest.created_at.desc()).limit(limit)))


def pending_list(limit=100):
    return list(db.session.scalars(
        select(PublishRequest).where(PublishRequest.status == PENDING)
        .order_by(PublishRequest.created_at).limit(limit)))


def repo_history(repo_id, *, submitter_id=None, limit=50):
    query = select(PublishRequest).where(PublishRequest.repo_id == repo_id)
    if submitter_id is not None:
        query = query.where(PublishRequest.submitter_id == submitter_id)
    return list(db.session.scalars(query.order_by(PublishRequest.created_at.desc()).limit(limit)))


def open_request(repo, submitter, summary, *, commit_sha=None, static_review=None):
    """Create a pending request, or reopen the rejected one for the same repo."""
    previous = latest_for(repo['id'], lock=True)
    if pending_for(repo['id']) is not None:
        db.session.rollback()
        raise ReviewConflict('ALREADY_PENDING')
    if (previous is not None and previous.status == REJECTED
            and previous.submitter_id == submitter['id']):
        stamp = max(now(), previous.updated_at + 1)
        previous.status = PENDING
        previous.summary = summary
        previous.repo_owner = repo['owner']
        previous.repo_name = repo['name']
        previous.submitter_id = submitter['id']
        previous.submitter_login = submitter['login']
        previous.attempts = previous.attempts + 1
        previous.updated_at = stamp
        previous.decided_by_id = None
        previous.decided_by_login = None
        previous.decided_at = None
        previous.decision_note = None
        row, stage = previous, 'resubmitted'
    else:
        stamp = now()
        row = PublishRequest(id=str(uuid4()), repo_id=repo['id'], repo_owner=repo['owner'],
                             repo_name=repo['name'], submitter_id=submitter['id'],
                             submitter_login=submitter['login'], summary=summary,
                             status=PENDING, attempts=1, created_at=stamp, updated_at=stamp,
                             published=False)
        db.session.add(row)
        stage = 'submitted'
    try:
        db.session.flush()
        record(row.id, stage, submitter, summary)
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


def decide(request_id, reviewer, decision, note, version):
    """Atomically move one pending request; a stale version is refused."""
    stamp = max(now(), version + 1)
    values = {'status': decision, 'decided_by_id': reviewer['id'],
              'decided_by_login': reviewer['login'], 'decided_at': stamp,
              'decision_note': note, 'updated_at': stamp}
    if decision == APPROVED:
        values['published'] = True
        values['published_at'] = stamp
    changed = db.session.execute(
        update(PublishRequest)
        .where(PublishRequest.id == request_id,
               PublishRequest.status == PENDING,
               PublishRequest.updated_at == version)
        .values(**values))
    if changed.rowcount != 1:
        db.session.rollback()
        raise ReviewConflict('REQUEST_STATE_CHANGED')
    record(request_id, decision, reviewer, note)
    if decision == APPROVED:
        record(request_id, 'published', reviewer, '')
    db.session.commit()
    return db.session.get(PublishRequest, request_id)


def snapshot_for(row):
    return db.session.get(PublishSnapshot, (row.id, row.attempts))


def serialize(request, with_events=True):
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
    }
    candidate = snapshot_for(request)
    if candidate is not None:
        payload['commit_sha'] = candidate.commit_sha
    if with_events:
        payload['events'] = [{'stage': entry.stage, 'actor': entry.actor_login,
                              'note': entry.note, 'created_at': entry.created_at}
                             for entry in events(request.id)]
    return payload
