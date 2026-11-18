"""Validate normalized output against current independent ledger expectations.

Does not prove identity/ACL/cleanup or consume a nonce. C04/C08 own those duties.
Even a valid D05 report cannot fill the separately required secret check.
"""
from datetime import timedelta
from ..objects import Rejected
from .common import MAX_REPORT, clock, digest, require, utc
from .sast import profile
from .service import scan


def validate(report, *, value, snapshots, pins, engine, sources_verified=False,
             profile_approved=False, producer_verified=False, cleanup_verified=False, now=None,
             test_mode=False, intelligence_now=None):
    """Recompute using a trusted normalized SAST proof, never user report data.

    engine is a controller-held proof of the *same admitted* execution (or a
    labelled test double). The caller must not create it from untrusted report.
    No scanner process is invoked by a receiver; provide its bounded saved proof.
    """
    require(producer_verified is True and cleanup_verified is True, 'UNTRUSTED_PRODUCER')
    require(getattr(engine, 'test_double', False) is True, 'SYNTHETIC_VALIDATOR_ONLY')
    import json
    require(type(report) is dict and len(json.dumps(report).encode()) <= MAX_REPORT, 'INVALID_REPORT')
    created, expires, stamp = utc(report.get('created_at')), utc(report.get('expires_at')), clock(now)
    require(created <= stamp < expires == created + timedelta(hours=24), 'STALE_REPORT')
    require(report.get('result_digest') == digest({k: v for k, v in report.items() if k != 'result_digest'}), 'REPORT_INTEGRITY')
    # Re-evaluate snapshot age at receive time, not only at report creation time.
    from .intelligence import KINDS, snapshot
    evaluation = clock(intelligence_now) if intelligence_now is not None else stamp
    test_mode = test_mode is True or getattr(engine, 'test_double', True)
    for kind in KINDS:
        if kind in snapshots and kind in pins:
            snapshot(snapshots[kind], kind, trusted_pin=pins[kind], source_verified=sources_verified,
                     now=evaluation, test_mode=test_mode)
    expected = scan(value, snapshots, pins=pins, engine=engine,
                    sources_verified=sources_verified, profile_approved=profile_approved,
                    now=created, test_mode=test_mode, intelligence_now=intelligence_now)
    require(expected == report, 'REPORT_SEMANTICS')
    return report['d05_verdict'] if report['d05_coverage'] == 'complete' else 'unknown'


def usable(*args, **kwargs):
    try:
        return validate(*args, **kwargs) == 'pass'
    except (Rejected, TypeError, ValueError, KeyError, AttributeError, OverflowError, RecursionError):
        return False


def validate_native(report, *, expected, producer_verified=False, cleanup_verified=False,
                    metadata_only=False, approved_profile_digest=None, official_projection=False, now=None):
    """Controller validator for fixed D03 reports, NEVER parse source/lockfile.

    expected is the immutable operator-owned case metadata, not user/worker data.
    Full source parsing and intelligence matching stay inside the admitted image.
    A gate report needs the independently pinned approved profile and fresh official snapshots.
    """
    require(producer_verified is True and (cleanup_verified is True or metadata_only is True), 'UNTRUSTED_PRODUCER')
    import json
    require(type(report) is dict and len(json.dumps(report).encode()) <= MAX_REPORT, 'INVALID_REPORT')
    fields = {'version','binding_digest','input_digest','profile_digest','snapshots','intelligence_evaluated_at',
              'created_at','expires_at','authorization','cleanup','status','coverage','verdict','profile_approved',
              'inventory','dependency_review','d05_coverage','d05_verdict','checks','result_digest'}
    require(set(report) == fields, 'INVALID_REPORT')
    lock, profile_digest = profile()
    approved = approved_profile_digest is not None
    official = official_projection is True or approved
    if approved:
        require(lock['state'] == 'APPROVED'
                and approved_profile_digest == profile_digest == expected['profile_digest'],
                'PROFILE_NOT_APPROVED')

    require(report['result_digest'] == digest({k:v for k,v in report.items() if k!='result_digest'}), 'REPORT_INTEGRITY')
    require(report['version']=='d05-report-v1' and report['authorization']=='NOT_A_PERMIT'
            and report['cleanup']=='NOT_VERIFIED_BY_ADAPTER' and report['profile_approved'] is approved
            and report['coverage']=='partial', 'REPORT_SEMANTICS')
    created, expires, stamp = utc(report['created_at']), utc(report['expires_at']), clock(now)
    require(created <= stamp < expires == created + timedelta(hours=24), 'STALE_REPORT')
    if official:
        require(utc(report['intelligence_evaluated_at']) == created, 'STALE_INTELLIGENCE')
    for field in ('binding_digest', 'input_digest', 'profile_digest'):
        require(report[field] == expected[field], 'BINDING_MISMATCH')
    if not official:
        require(report['intelligence_evaluated_at'] == expected['intelligence_evaluated_at'], 'BINDING_MISMATCH')
    require(type(report['snapshots']) is dict and set(report['snapshots']) <= set(expected['snapshots']), 'INVALID_REPORT')
    for kind, summary in report['snapshots'].items():
        require(summary == expected['snapshots'][kind]
                and summary['status'] == ('fresh' if official else 'test_double'), 'INTELLIGENCE_INTEGRITY')
        if official:
            updated, expires_at = utc(summary['source_checked_at']), utc(summary['expires_at'])
            require(updated <= created <= stamp < expires_at <= updated + timedelta(hours=48),
                    'STALE_INTELLIGENCE')
    checks=report['checks']
    require(type(checks) is dict and set(checks)=={'secret','sast','sca','malicious_package'}, 'INVALID_REPORT')
    require(checks['secret']=={'status':'failed','coverage':'partial','verdict':'unknown',
                             'error_code':'SEPARATE_D08_RESULT_REQUIRED','findings':[]}, 'REPORT_SEMANTICS')
    files = expected['files']
    allowed_rules=lock['rule_ids']
    for kind in ('sast','sca','malicious_package'):
        check=checks[kind]
        require(type(check) is dict and check.get('status') in ('succeeded','failed')
                and check.get('coverage') in ('complete','partial','unsupported')
                and check.get('verdict') in (('block','unknown','review','pass') if approved else ('block','unknown','review')), 'REPORT_SEMANTICS')
        require(type(check.get('findings')) is list and len(check['findings'])<=1000, 'INVALID_REPORT')
        if check['status']=='failed':
            require(set(check)=={'status','coverage','verdict','error_code','findings'}
                    and check['findings']==[] and check['coverage']!='complete' and check['verdict']=='unknown', 'REPORT_SEMANTICS')
            require(type(check['error_code']) is str and __import__('re').fullmatch('[A-Z_]{1,80}',check['error_code']), 'INVALID_REPORT')
            continue
        require(check['coverage']=='complete', 'REPORT_SEMANTICS')
        allowed = {'status','coverage','verdict','findings','covered','reason','profile_digest','test_double','error_code'} if kind=='sast' else {'status','coverage','verdict','findings','findings_by_scope','test_double','snapshot','error_code'}
        require(set(check)<=allowed, 'INVALID_REPORT')
        if kind=='sast':
            require(check.get('profile_digest')==expected['profile_digest'] and check.get('test_double') is False
                    and check.get('covered')==expected['sast_paths'] and check.get('reason') in ('seven_bounded_patterns_only','complete_tree_has_no_supported_source'), 'SAST_COVERAGE_GAP')
        else:
            snap_kind='vulnerability' if kind=='sca' else 'malicious_package'
            require(check.get('test_double') is (not official) and check.get('snapshot')==expected['snapshots'][snap_kind]
                    and check['snapshot']==report['snapshots'].get(snap_kind), 'INTELLIGENCE_INTEGRITY')
            require(check.get('findings_by_scope')==expected['supply_findings'][kind]
                    and check['findings']==expected['supply_findings'][kind]['candidate'], 'INVALID_REPORT')
        for finding in check['findings']:
            require(type(finding) is dict and finding.get('fingerprint')==digest({k:v for k,v in finding.items() if k!='fingerprint'}), 'INVALID_REPORT')
            if kind=='sast':
                require(set(finding)=={'rule_id','path_digest','object_oid','start_line','end_line','severity','mapping','fingerprint'}
                        and finding['rule_id'] in allowed_rules and finding['severity']=='high'
                        and finding['mapping']=='d05-rule-severity-v1', 'INVALID_REPORT')
                selected=next((f for f in files if f['path_digest']==finding['path_digest'] and f['oid']==finding['object_oid']),None)
                require(selected is not None and type(finding['start_line']) is int and type(finding['end_line']) is int
                        and 1<=finding['start_line']<=finding['end_line']<=selected['lines'], 'INVALID_REPORT')
            else:
                require(set(finding)=={'rule_id','dependency_key','snapshot_digest','classification','severity','severity_evidence','disposition','fingerprint'}
                        and finding['rule_id'] in expected['advisory_ids']
                        and finding['dependency_key'] in expected['dependency_keys']
                        and finding['snapshot_digest']==expected['snapshots']['vulnerability' if kind=='sca' else 'malicious_package']['digest']
                        and finding['disposition'] in ('block','review','notice'), 'INVALID_REPORT')
        if check['findings']:
            require(check['verdict']=='block' if kind=='sast' or any(f.get('disposition')=='block' for f in check['findings']) else check['verdict'] in ('review','unknown'), 'REPORT_SEMANTICS')
        else:require(check['verdict'] == ('pass' if approved else 'unknown'), 'REPORT_SEMANTICS')
    own=[checks[k] for k in ('sast','sca','malicious_package')]
    blocked=any(c['verdict']=='block' for c in own)
    decision = 'block' if blocked else 'unknown'
    require(report['verdict'] == decision, 'REPORT_SEMANTICS')
    if approved and all(c['verdict'] == 'pass' for c in own):
        decision = 'pass'
        require(set(report['snapshots']) == {'vulnerability', 'malicious_package'}
                and set(report['inventory']) == {'base', 'head', 'candidate'}
                and report['dependency_review'] is not None, 'DEPENDENCY_COVERAGE_GAP')
    require(report['d05_verdict'] == decision, 'REPORT_SEMANTICS')
    require(report['status']==('succeeded' if all(c['status']=='succeeded' for c in own) else 'failed')
            and report['d05_coverage']==('complete' if all(c['coverage']=='complete' for c in own) else 'partial'), 'REPORT_SEMANTICS')
    if report['inventory']:
        require(report['inventory']==expected['inventory'] and report['dependency_review']==expected['dependency_review'], 'DEPENDENCY_COVERAGE_GAP')
    else:
        require(checks['sca']['status']==checks['malicious_package']['status']=='failed' and report['dependency_review'] is None, 'DEPENDENCY_COVERAGE_GAP')
    return 'unknown' if metadata_only and decision == 'pass' else decision
