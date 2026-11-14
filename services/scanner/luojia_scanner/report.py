"""Validate one secret result against a trusted assignment, never grant a permit.

The C controller supplies expected values from its authenticated ledger/current
inputs and independently verifies producer + cleanup. Do NOT populate those
arguments from a user request or from report fields. This function has no ACL,
network, nonce consumer, ref update or merge authorization side effects.
"""
from datetime import datetime, timedelta, timezone
import re

from .objects import digest


def usable(report, *, binding_digest, profile_digest, covered_objects,
           producer_verified=False, cleanup_verified=False, now=None):
    if producer_verified is not True or cleanup_verified is not True:
        return False
    try:
        if not isinstance(report, dict):
            return False
        if any(not isinstance(v, str) or not re.fullmatch(r'[0-9a-f]{64}', v)
               for v in (binding_digest, profile_digest)):
            return False
        payload = {k: v for k, v in report.items() if k != 'result_digest'}
        if report['result_digest'] != digest(payload):
            return False
        if (report['version'] != 'd08-secret-report-v1' or report['kind'] != 'secret' or
            report['status'] != 'succeeded' or report['coverage'] != 'complete' or
            report['verdict'] != 'pass' or report['findings'] != [] or report['error_code'] is not None or
            report['binding_digest'] != binding_digest or report['profile_digest'] != profile_digest or
            report['covered_objects'] != sorted(set(covered_objects))):
            return False
        created = datetime.fromisoformat(report['created_at'])
        expires = datetime.fromisoformat(report['expires_at'])
        clock = now if now is not None else datetime.now(timezone.utc)
        if any(d.utcoffset() != timedelta(0) for d in (created, expires, clock)):
            return False
        return created <= clock < expires <= created + timedelta(hours=24)
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError, AttributeError):
        return False
