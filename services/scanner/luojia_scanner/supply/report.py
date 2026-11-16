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
