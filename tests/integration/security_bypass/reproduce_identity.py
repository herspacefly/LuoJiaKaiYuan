"""Reproduce C08 identity reuse with trusted synthetic data; never execute a job."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
from unittest.mock import patch

from bootstrap import ROOT
import test_chain as chain
from c03.app import db, BoundaryError
from c04.ledger import sha
from c08.models import Permit


def reproduce():
    fixture = chain.NativeFixture()
    fixture.setUp()
    rows = []
    try:
        fixture.configure_profiles()
        fixture.approve_native()
        original = chain.assigned.FixedDaemon
        class ReusedDaemon(original):
            def __init__(self, job):
                super().__init__(job)
                self.container['Id'] = 'f' * 64
        with patch.object(chain.assigned, 'FixedDaemon', ReusedDaemon):
            for kind in chain.native.p.KINDS:
                report, proof = fixture.finish(fixture.enqueue(kind))
                try:
                    chain.native.collect_assigned(fixture.svc, fixture.row.id, report, proof)
                except BoundaryError as error:
                    db.session.rollback()
                    return {'result': 'PASS', 'rejection': error.code, 'reports': rows,
                            'permit_issued': False, 'execution': 'NOT_RUN'}
                rows.append({'kind': kind, 'report_id': report, 'task_id': proof.task_id,
                             'container_id': proof.receipt['container_id'], 'job_id': proof.receipt['job_id']})
        fixture.app.config['C08_ATOMIC_ADAPTER'] = fixture.adapter
        decision = fixture.svc.evaluate(fixture.row.id)
        issued = False
        if decision['merge_ready']:
            nonce = fixture.svc.issue(fixture.request().id)
            issued = db.session.get(Permit, sha(nonce)).state == 'issued'
        return {'result': 'FAIL' if issued else 'PASS', 'actual_merge_ready': decision['merge_ready'],
                'permit_issued': issued, 'reports': rows, 'execution': 'NOT_RUN',
                'expected': 'RUNTIME_IDENTITY_REUSED; no merge authorization',
                'actual': 'four task/report identities, one container identity, permit issued' if issued else decision['reasons']}
    finally:
        fixture.tearDown()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    result = {'task_id': 'T-D09', 'kind': 'protocol_double',
        'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'checked_at': datetime.now(timezone.utc).isoformat(), **reproduce()}
    with args.report.open('x') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(json.dumps({key: result.get(key) for key in ('result', 'permit_issued', 'execution')}))
    raise SystemExit(0 if result['result'] == 'PASS' else 1)
