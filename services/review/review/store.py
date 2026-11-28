"""Persistence helpers for publish requests and their append-only event trail."""
import time
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from c03.app import db

from .models import APPROVED, PENDING, REJECTED, PublishEvent, PublishRequest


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


def latest_for(repo_id):
    return db.session.scalar(
        select(PublishRequest).where(PublishRequest.repo_id == repo_id)
        .order_by(PublishRequest.created_at.desc(), PublishRequest.id.desc())
        .limit(1))


def get(request_id):
    return db.session.get(PublishRequest, request_id)


def for_author(user_id, limit=100):
    return list(db.session.scalars(
        select(PublishRequest).where(PublishRequest.submitter_id == user_id)
        .order_by(PublishRequest.created_at.desc()).limit(limit)))


def pending_list(limit=100):
    return list(db.session.scalars(
        select(PublishRequest).where(PublishRequest.status == PENDING)
        .order_by(PublishRequest.created_at).limit(limit)))


def repo_history(repo_owner, repo_name, limit=50):
    return list(db.session.scalars(
        select(PublishRequest).where(PublishRequest.repo_owner == repo_owner,
                                     PublishRequest.repo_name == repo_name)
        .order_by(PublishRequest.created_at.desc()).limit(limit)))


def open_request(repo, submitter, summary):
    """Create a pending request, or reopen the rejected one for the same repo."""
    if pending_for(repo['id']) is not None:
        raise ReviewConflict('ALREADY_PENDING')
    previous = latest_for(repo['id'])
    if previous is not None and previous.status == REJECTED:
        stamp = now()
        previous.status = PENDING
        previous.summary = summary
        previous.attempts = previous.attempts + 1
        previous.updated_at = stamp
        previous.decided_by_id = None
        previous.decided_by_login = None
        previous.decided_at = None
        record(previous.id, 'resubmitted', submitter, summary)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            raise ReviewConflict('ALREADY_PENDING') from None
        return previous
    stamp = now()
    row = PublishRequest(id=str(uuid4()), repo_id=repo['id'], repo_owner=repo['owner'],
                         repo_name=repo['name'], submitter_id=submitter['id'],
                         submitter_login=submitter['login'], summary=summary,
                         status=PENDING, attempts=1, created_at=stamp, updated_at=stamp,
                         published=False)
    db.session.add(row)
    db.session.flush()
    record(row.id, 'submitted', submitter, summary)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ReviewConflict('ALREADY_PENDING') from None
    return row


def decide(request_id, reviewer, decision, note, version):
    """Atomically move one pending request; a stale version is refused."""
    stamp = now()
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
    if with_events:
        payload['events'] = [{'stage': entry.stage, 'actor': entry.actor_login,
                              'note': entry.note, 'created_at': entry.created_at}
                             for entry in events(request.id)]
    return payload
