"""D05 pure orchestration; four categories, no signed pass or final-ref update."""
from datetime import timedelta
import time
from ..objects import Rejected
from . import sast
from .common import MAX_REPORT, clock, digest, require
from .dependencies import delta, inventory
from .input import packet
from .intelligence import KINDS, match, snapshot


def failed(code, coverage='partial'):
    return {'status': 'failed', 'coverage': coverage, 'verdict': 'unknown', 'error_code': code, 'findings': []}


def scan(value, snapshots, *, pins, engine, sources_verified=False, profile_approved=False,
         now=None, test_mode=False, intelligence_now=None, seconds=110):
    begin = time.monotonic(); now = clock(now)
    intelligence_clock = clock(intelligence_now) if intelligence_now is not None else now
    require(intelligence_now is None or test_mode is True and all(v.get('data_class') == 'SYNTHETIC_TEST_DOUBLE' for v in snapshots.values()), 'TEST_CLOCK_FORBIDDEN')
    profile_lock, profile_digest = sast.profile()
    profile_approved = profile_approved is True and profile_lock['state'] == 'APPROVED'
    result = {'version': 'd05-report-v1', 'binding_digest': digest(value.get('binding')) if type(value) is dict else None,
              'input_digest': digest(value), 'profile_digest': profile_digest, 'snapshots': {},
              'intelligence_evaluated_at': intelligence_clock.isoformat(),
              'created_at': now.isoformat(), 'expires_at': (now + timedelta(hours=24)).isoformat(),
              'authorization': 'NOT_A_PERMIT', 'cleanup': 'NOT_VERIFIED_BY_ADAPTER',
              'status': 'failed', 'coverage': 'partial', 'verdict': 'unknown',
              'profile_approved': profile_approved is True,
              'inventory': {}, 'dependency_review': None, 'd05_coverage': 'partial', 'd05_verdict': 'unknown',
              'checks': {'secret': failed('SEPARATE_D08_RESULT_REQUIRED'), 'sast': failed('NOT_RUN'),
                         'sca': failed('NOT_RUN'), 'malicious_package': failed('NOT_RUN')}}
    try:
        require(type(seconds) in (int, float) and 0 < seconds <= 110, 'TIMEOUT')
        trees = packet(value)
    except Rejected as err:
        for key in ('sast', 'sca', 'malicious_package'):
            result['checks'][key] = failed(str(err))
        return seal(result)
    try:
        left = seconds - (time.monotonic() - begin)
        require(left > 0, 'TIMEOUT')
        check = sast.scan(trees['candidate'], engine, timeout=left)
        if check['test_double'] and check['verdict'] == 'pass':
            check.update(verdict='unknown', error_code='TEST_ENGINE')
        if not profile_approved:
            check['verdict'] = 'block' if check['findings'] else 'unknown'
            check.setdefault('error_code', 'PROFILE_NOT_APPROVED')
        result['checks']['sast'] = check
    except Rejected as err:
        result['checks']['sast'] = failed(str(err), 'unsupported' if str(err) == 'UNSUPPORTED_LANGUAGE' else 'partial')
    inv, inventory_errors = {}, {}
    for scope in ('base', 'head', 'candidate'):
        try:
            inv[scope] = inventory(trees[scope], value[scope]['declarations'])
        except Rejected as err:
            inventory_errors[scope] = str(err)
    # Never publish a base-only inventory as candidate coverage. Candidate
    # failure retains the bounded failure shape consumed by the fixed adapter.
    result['inventory'] = {scope: i.as_dict() for scope, i in inv.items()} if 'candidate' in inv else {}
    if len(inv) == 3:
        result['dependency_review'] = delta(inv['base'], inv['head'], inv['candidate'])
    if 'candidate' not in inv:
        for key in ('sca', 'malicious_package'):
            result['checks'][key] = failed(inventory_errors['candidate'])
    else:
        for kind, check_name in (('vulnerability', 'sca'), ('malicious_package', 'malicious_package')):
            try:
                require(type(snapshots) is dict and kind in snapshots and type(pins) is dict and kind in pins, 'MISSING_INTELLIGENCE')
                snap = snapshot(snapshots[kind], kind, trusted_pin=pins[kind],
                                source_verified=sources_verified, now=intelligence_clock, test_mode=test_mode)
                result['snapshots'][kind] = snap.summary()
                # Candidate risks survive gaps in comparison inventories/coverage.
                candidate = match(inv['candidate'], snap)
                findings_by_scope = {'candidate': candidate}
                scope_errors = dict(inventory_errors)
                for scope in ('base', 'head'):
                    if scope in inv:
                        try:
                            findings_by_scope[scope] = match(inv[scope], snap)
                        except Rejected as err:
                            scope_errors[scope] = str(err)
                verdict = ('block' if any(r['disposition'] == 'block' for r in candidate) else
                           'review' if any(r['disposition'] == 'review' for r in candidate) else 'pass')
                check = {'status': 'failed' if scope_errors else 'succeeded',
                         'coverage': 'partial' if scope_errors else 'complete', 'verdict': verdict,
                         'findings': candidate, 'findings_by_scope': findings_by_scope,
                         'test_double': snap.test_double, 'snapshot': snap.summary()}
                if scope_errors:
                    check.update(scope_errors=scope_errors, error_code='COMPARISON_COVERAGE_GAP')
                    if verdict == 'pass': check['verdict'] = 'unknown'
                if (snap.test_double or not profile_approved) and verdict == 'pass':
                    check.update(verdict='unknown', error_code='TEST_INTELLIGENCE' if snap.test_double else 'PROFILE_NOT_APPROVED')
                result['checks'][check_name] = check
            except Rejected as err:
                result['checks'][check_name] = failed(str(err))
    try:
        require(time.monotonic() - begin < seconds, 'TIMEOUT')
    except Rejected:
        for key in ('sast', 'sca', 'malicious_package'):
            result['checks'][key] = failed('TIMEOUT')
    # Overall stays partial because D05 never substitutes for D08 history scanning.
    own = [result['checks'][key] for key in ('sast', 'sca', 'malicious_package')]
    result['status'] = 'succeeded' if all(x['status'] == 'succeeded' for x in own) else 'failed'
    result['verdict'] = 'block' if any(x['verdict'] == 'block' for x in own) else 'unknown'
    result['d05_coverage'] = 'complete' if all(x['coverage'] == 'complete' for x in own) else 'partial'
    result['d05_verdict'] = ('block' if any(x['verdict'] == 'block' for x in own) else
                             'pass' if all(x['verdict'] == 'pass' for x in own) else 'unknown')
    return seal(result)


def seal(result):
    # Store only sanitized, bounded normalized fields. Drop all partial payload on overflow.
    import json
    if len(json.dumps(result).encode()) > MAX_REPORT - 100:
        for key in ('sast', 'sca', 'malicious_package'):
            result['checks'][key] = failed('REPORT_LIMIT')
        result.update(status='failed', coverage='partial', verdict='unknown', inventory={},
                      dependency_review=None, d05_coverage='partial', d05_verdict='unknown')
    result['result_digest'] = digest(result)
    return result
