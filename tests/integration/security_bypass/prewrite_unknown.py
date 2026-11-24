"""Invalidate only a disposable candidate's control state before its ref write.

Caller must be D09's private fixed-input staging suite, never a public endpoint.
The upstream helper checks actual refs/PR, rejected request, burned nonce and
replay after restoring each condition. Reports never contain the raw nonce.
"""
def verify_prewrite_unknown(suite):
    from c03.app import db
    from c04.ledger import Task, sha
    from c08.models import Candidate, NativeAssignment

    before, pull = suite.refs(), suite.pull()
    start = len(suite.fixture.staging_records)
    saved = {}

    def unknown(nonce):
        assignment = db.session.get(NativeAssignment, sha([suite.ledger.candidate_id, 'ci']))
        if assignment is None:
            raise ValueError('Assigned CI task required for unknown-result check')
        task = db.session.get(Task, assignment.task_id)
        saved.update(task_id=task.id, status=task.status)
        task.status = 'unknown'  # Controlled temporary ledger, not a worker success report.
        db.session.commit()

    def restore_status():
        if 'task_id' in saved:
            db.session.get(Task, saved['task_id']).status = saved['status']
            db.session.commit()

    suite.denied_permit('d09-unknown-before-write', unknown, restore_status, family='D09')

    def incomplete(nonce):
        row = db.session.get(Candidate, suite.ledger.candidate_id)
        saved['evidence'] = dict(row.active_evidence)
        row.active_evidence = {k: v for k, v in row.active_evidence.items() if k != 'ci'}
        db.session.commit()

    def restore_evidence():
        if 'evidence' in saved:
            db.session.get(Candidate, suite.ledger.candidate_id).active_evidence = saved['evidence']
            db.session.commit()

    suite.denied_permit('d09-incomplete-before-write', incomplete, restore_evidence, family='D09')
    records = suite.fixture.staging_records[start:]
    if (len(records) != 2 or any(row.get('request_state') != 'rejected'
            or row.get('permit_state') != 'burned' or row.get('replay_refused') is not True for row in records)
            or suite.refs() != before or suite.pull() != pull):
        raise ValueError('Pre-write unknown/incomplete refusal is unverified')
    return {'request_state': 'rejected', 'permit_state': 'burned', 'permit_replay_refused': True,
            'target_unchanged': True, 'refs_before': before, 'refs_after': suite.refs(),
            'pull_before': pull, 'pull_after': suite.pull(), 'negative_checks': records}
