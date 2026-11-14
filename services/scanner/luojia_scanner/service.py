"""Pure orchestration. Tool substitutes must be explicitly labelled by callers.

Reports are data, NEVER a signed admission/merge permit. The receiving service
must check authenticated producer, assignment/nonce, full bindings, age, cleanup,
coverage and policy. No user-supplied report can authorize a ref update.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import time

from .engine import normalize, profile
from .objects import Budget, Rejected, digest, plan


def scan(snapshot, updates, mode, engine, *, budget=Budget()):
    begin = time.monotonic()
    now = datetime.now(timezone.utc)
    report = {'version': 'd08-secret-report-v1', 'kind': 'secret',
              'status': 'failed', 'coverage': 'partial', 'verdict': 'unknown',
              'error_code': None, 'findings': [], 'binding_digest': None,
              'profile_digest': None, 'snapshot_digest': None,
              'updates_digest': None, 'mode': mode if mode in ('initial', 'incremental', 'push', 'rules', 'reconcile') else 'invalid',
              'scope': 'specified_refs_reachable_history_only',
              'roots': [], 'covered_objects': [], 'tool_version': None,
              'created_at': now.isoformat(), 'expires_at': (now + timedelta(hours=24)).isoformat(),
              'cleanup': 'NOT_VERIFIED_BY_ADAPTER', 'authorization': 'NOT_A_PERMIT'}
    try:
        approved = profile()
        report.update(profile_digest=approved.digest, tool_version=approved.tool_version)
        scope = plan(snapshot, updates, mode, budget)
        report.update(binding_digest=scope.binding_digest, snapshot_digest=scope.snapshot_digest,
                      updates_digest=scope.updates_digest, roots=list(scope.roots))
        engine.verify()
        findings = []
        batch = None
        if scope.items and hasattr(engine, 'scan_many'):
            left = budget.seconds - (time.monotonic() - begin)
            if left <= 0:raise Rejected('TIMEOUT')
            batch = engine.scan_many(scope.items, approved, left, budget.findings)
            if set(batch) != {i.oid for i in scope.items}:raise Rejected('INVALID_REPORT')
        for item in scope.items:
            left = budget.seconds - (time.monotonic() - begin)
            if left <= 0:
                raise Rejected('TIMEOUT')
            rows = batch[item.oid] if batch is not None else engine.scan(item.body, approved, left, budget.findings - len(findings))
            # Validate even an internal transport implementation; never echo payload.
            rows = normalize([{'RuleID': r['rule_id'], 'StartLine': r['start_line'],
                               'EndLine': r['end_line']} for r in rows],
                             42 if rows else 0, approved.rules, item.body,
                             budget.findings - len(findings))
            for row in rows:
                entry = dict(row, object_oid=item.oid, object_type=item.kind,
                             path_sha256=list(item.path_sha256), severity='high')
                entry['fingerprint'] = digest(entry)
                findings.append(entry)
        if time.monotonic() - begin > budget.seconds:
            raise Rejected('TIMEOUT')
        report.update(status='succeeded', coverage='complete',
                      verdict='block' if findings else 'pass', findings=findings,
                      covered_objects=list(scope.covered_objects))
    except Rejected as err:
        # Only implementation-defined constant codes can enter logs.
        code = str(err)
        allowed = {'INVALID_OID','INVALID_REF','INVALID_PROTOCOL','PROTOCOL_VERSION',
                   'INVALID_BINDING','COUNT_LIMIT','INVALID_OBJECT','OBJECT_LIMIT',
                   'BYTE_LIMIT','OBJECT_HASH','INVALID_MODE','INVALID_BATCH','STALE_OLD',
                   'EMPTY_BATCH','MISSING_OBJECT','OBJECT_TYPE','GRAPH_LIMIT','INVALID_TREE',
                   'INVALID_PATH','UNSUPPORTED_MODE','INVALID_HEADERS','UNSUPPORTED_ENCODING',
                   'UNSUPPORTED_CONTENT','RULE_INTEGRITY','REPORT_LIMIT','TOOL_FAILED',
                   'INVALID_REPORT','TOOL_NOT_PINNED','TOOL_INTEGRITY','TOOL_UNAVAILABLE','TIMEOUT'}
        report['error_code'] = code if code in allowed else 'ADAPTER_FAILED'
    except Exception:
        report['error_code'] = 'ADAPTER_FAILED'
    report['result_digest'] = digest(report)
    return report
