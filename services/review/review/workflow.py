"""Staged review ledger. Publication requires a separate trusted controller."""
import json
import re
from uuid import uuid4

from flask import current_app
from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError

from c03.app import BoundaryError, db

from . import store
from .models import PENDING, REJECTED, PublishRequest, PublishSnapshot, RepositoryAuthor, ReviewRound

YOUTH, PARTY, CAMPUS = 'branch_youth', 'branch_party', 'campus_final'
AUTHOR, AWAITING = 'original_author', 'awaiting_publication'
WITHDRAWN, MIGRATED = 'withdrawn', 'needs_resubmit'
SCHOOL_STAGES = (YOUTH, PARTY, CAMPUS)
SHA = re.compile(r'(?:[0-9a-f]{40}|[0-9a-f]{64})\Z')


def assignments(value):
    """Require one explicit, distinct live Gitea user ID per school stage."""
    if not value:
        return {}
    try:
        data = json.loads(value)
        if not isinstance(data, dict):
            raise ValueError()
        result = {}
        for key, users in data.items():
            if (not re.fullmatch(r'[1-9][0-9]{0,17}', key)
                    or not isinstance(users, dict) or set(users) != set(SCHOOL_STAGES)
                    or any(type(user) is not int or not 0 < user < 2**63 for user in users.values())
                    or len(set(users.values())) != len(SCHOOL_STAGES)):
                raise ValueError()
            result[int(key)] = users
        return result
    except (TypeError, ValueError, RecursionError):
        raise ValueError('Invalid REVIEW_STAGE_ASSIGNMENTS') from None


def roles(repo_id):
    return current_app.config['REVIEW_STAGE_ASSIGNMENTS'].get(repo_id, {})


def is_school_reviewer(user_id):
    return any(user_id in users.values()
               for users in current_app.config['REVIEW_STAGE_ASSIGNMENTS'].values())


def has_author_role(user_id):
    return db.session.scalar(select(RepositoryAuthor.repo_id)
                             .where(RepositoryAuthor.user_id == user_id,
                                    RepositoryAuthor.confirmed_at.is_not(None))
                             .limit(1)) is not None


def author(repo_id):
    return db.session.get(RepositoryAuthor, repo_id)


def nominate(repo_id, actor_id, nominee):
    existing = db.session.get(RepositoryAuthor, repo_id, with_for_update=True)
    if existing and existing.confirmed_at is not None:
        raise store.ReviewConflict('AUTHOR_ALREADY_REGISTERED')
    if not existing:
        existing = RepositoryAuthor(repo_id=repo_id)
        db.session.add(existing)
    existing.user_id = nominee['id']
    existing.login = nominee['login']
    existing.nominated_by_id = actor_id
    existing.nominated_at = max(store.now(), (existing.nominated_at or 0) + 1)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise store.ReviewConflict('AUTHOR_NOMINATION_CHANGED') from None
    return existing


def confirm_author(repo_id, user_id, expected_version):
    existing = db.session.get(RepositoryAuthor, repo_id, with_for_update=True)
    if existing is None or existing.user_id != user_id:
        raise BoundaryError('NOT_FOUND', 404)
    if existing.nominated_at != expected_version:
        raise store.ReviewConflict('AUTHOR_NOMINATION_CHANGED')
    if existing.confirmed_at is None:
        existing.confirmed_at = store.now()
        db.session.commit()
    return existing


def author_view(record):
    if record is None:
        return None
    return {'login': record.login, 'version': record.nominated_at,
            'confirmed': record.confirmed_at is not None}


def round_for(request_id):
    return db.session.get(ReviewRound, request_id)


def assigned_user(row, round_):
    if round_.phase == AUTHOR:
        return round_.author_reviewer_id
    return roles(row.repo_id).get(round_.phase)


def can_decide(row, round_, user_id):
    return (row.status == PENDING and bool(roles(row.repo_id)) and user_id != row.submitter_id
            and assigned_user(row, round_) == user_id)


def can_read_record(row, round_, user_id):
    if row.submitter_id == user_id or can_decide(row, round_, user_id):
        return True
    permitted = user_id in roles(row.repo_id).values() or round_.author_reviewer_id == user_id
    return permitted and any(entry.actor_id == user_id and entry.stage.endswith(('_pass', '_reject'))
                             for entry in store.events(row.id))


def queue(user_id):
    school_repos = [key for key, users in current_app.config['REVIEW_STAGE_ASSIGNMENTS'].items()
                    if user_id in users.values()]
    options = [PublishRequest.repo_id.in_(school_repos),
               ReviewRound.author_reviewer_id == user_id]
    rows = db.session.execute(
        select(PublishRequest, ReviewRound).join(ReviewRound, ReviewRound.request_id == PublishRequest.id)
        .where(PublishRequest.status == PENDING, or_(*options))
        .order_by(PublishRequest.created_at, PublishRequest.id))
    return [(row, round_) for row, round_ in rows if can_decide(row, round_, user_id)][:100]


def add_round(target, source, candidate_sha, base_sha, actor, summary):
    if not SHA.fullmatch(candidate_sha) or (base_sha is not None and not SHA.fullmatch(base_sha)):
        raise BoundaryError('REVIEW_CANDIDATE_INVALID', 400)
    if base_sha == candidate_sha:
        raise store.ReviewConflict('REVIEW_NO_CHANGES')
    previous = store.latest_for(target['id'], lock=True)
    pending = store.pending_for(target['id'])
    if pending is not None:
        if round_for(pending.id):
            raise store.ReviewConflict('ALREADY_PENDING')
        version = pending.updated_at
        changed = db.session.execute(update(PublishRequest)
            .where(PublishRequest.id == pending.id, PublishRequest.status == PENDING,
                   PublishRequest.updated_at == version)
            .values(status=MIGRATED, updated_at=max(store.now(), version + 1)))
        if changed.rowcount != 1:
            raise store.ReviewConflict('REQUEST_STATE_CHANGED')
        store.record(pending.id, MIGRATED, actor)
    created = store.now()
    stamp = max(created, previous.updated_at + 1 if previous else 0)
    row = PublishRequest(id=str(uuid4()), repo_id=target['id'], repo_owner=target['owner'],
                         repo_name=target['name'], submitter_id=actor['id'],
                         submitter_login=actor['login'], summary=summary, status=PENDING,
                         attempts=1, created_at=stamp, updated_at=stamp, published=False)
    db.session.add(row)
    try:
        db.session.flush()
        round_ = ReviewRound(request_id=row.id, source_repo_id=source['id'],
                             source_branch=source['default_branch'], target_branch=target['default_branch'],
                             base_sha=base_sha, phase=YOUTH,
                             previous_request_id=previous.id if previous else None)
        db.session.add(round_)
        db.session.add(PublishSnapshot(request_id=row.id, submission=1, commit_sha=candidate_sha))
        store.record(row.id, 'submitted', actor, summary)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise store.ReviewConflict('ALREADY_PENDING') from None
    return row, round_


def transition(row, round_, actor, decision, note, version):
    if row.status != PENDING or row.updated_at != version:
        raise store.ReviewConflict('REQUEST_STATE_CHANGED')
    old_phase = round_.phase
    author_submission = False
    if decision == WITHDRAWN:
        if row.submitter_id != actor['id']:
            raise BoundaryError('NOT_FOUND', 404)
        next_phase, status = WITHDRAWN, WITHDRAWN
    else:
        if not can_decide(row, round_, actor['id']):
            raise BoundaryError('REVIEW_STAGE_REQUIRED', 403)
        if any(entry.actor_id == actor['id'] and entry.stage.endswith('_pass')
               for entry in store.events(row.id)):
            raise BoundaryError('REVIEW_DISTINCT_REVIEWER_REQUIRED', 403)
        if decision == REJECTED:
            if not note:
                raise BoundaryError('REASON_REQUIRED', 400)
            next_phase, status = REJECTED, REJECTED
        else:
            next_phase, status = {YOUTH: PARTY, PARTY: CAMPUS, AUTHOR: CAMPUS,
                                  CAMPUS: AWAITING}[old_phase], PENDING
    if decision == 'approved' and old_phase == PARTY and round_.base_sha:
        registered = author(row.repo_id)
        if not registered or registered.confirmed_at is None:
            raise store.ReviewConflict('REVIEW_AUTHOR_REQUIRED')
        round_.author_reviewer_id = registered.user_id
        author_submission = registered.user_id == row.submitter_id
        if not author_submission:
            next_phase = AUTHOR
    stamp = max(store.now(), version + 1)
    values = {'status': status, 'updated_at': stamp}
    if decision != WITHDRAWN:
        values.update(decided_by_id=actor['id'], decided_by_login=actor['login'],
                      decided_at=stamp, decision_note=note)
    changed = db.session.execute(update(PublishRequest)
        .where(PublishRequest.id == row.id, PublishRequest.status == PENDING,
               PublishRequest.updated_at == version).values(**values))
    if changed.rowcount != 1:
        db.session.rollback()
        raise store.ReviewConflict('REQUEST_STATE_CHANGED')
    round_.phase = next_phase
    if decision == WITHDRAWN:
        store.record(row.id, WITHDRAWN, actor, note)
    else:
        store.record(row.id, old_phase + ('_pass' if decision == 'approved' else '_reject'), actor, note)
    if author_submission:
        store.record(row.id, 'author_submission', {'id': row.submitter_id, 'login': row.submitter_login})
    db.session.commit()
    return row


def present(row, round_=None, *, with_events=True):
    payload = store.serialize(row, with_events=with_events)
    if round_ is None:
        round_ = round_for(row.id)
    if round_ is not None:
        payload.update(phase=round_.phase, base_sha=round_.base_sha,
                       previous_request_id=round_.previous_request_id,
                       author_review_required=bool(round_.base_sha and
                                                   round_.author_reviewer_id != row.submitter_id))
        if round_.phase == AWAITING:
            payload['status'] = AWAITING
    elif roles(row.repo_id):
        payload['legacy'] = True
        if row.status == PENDING:
            payload['status'] = MIGRATED
    return payload
