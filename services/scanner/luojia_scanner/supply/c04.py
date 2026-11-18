"""Candidate C04 adapter, callable only by the trusted in-process controller.

The fixed demo stays partial. Assigned C08 reports can contribute SAST or SCA
after validated official intelligence and an approved rule profile. D08 is separate.
"""
from datetime import datetime, timezone
from .common import digest, require
from .report import validate_native


def from_d05(task, receipt, outcome, proof, *, value, pins,
             stamp):
    cleanup = proof.verify(task, receipt)
    require(outcome.get('environment_id') == proof.observed['environment_id'], 'BINDING_MISMATCH')
    envelope = outcome.get('report')
    require(type(envelope) is dict and envelope.get('version') == 'd05-worker-envelope-v1'
            and envelope.get('packet_sha256') == task.plan['input_digest'], 'BINDING_MISMATCH')
    native = envelope.get('report')
    require(type(native) is dict and native.get('input_digest') == digest(value)
            and native.get('profile_digest') == task.plan['rules_digest']
            and native.get('binding_digest') == task.plan.get('d05_binding_digest') == digest(value['binding']), 'BINDING_MISMATCH')
    # C04 policy_digest hashes the entire registry, which includes the input pin.
    # Native profile/input pins are separate to avoid a circular self-hash.
    require(all(value['binding'][k] == task.binding[k] for k in
                ('instance_id', 'repository_id', 'pr_number', 'head_sha', 'base_sha', 'candidate_tree_oid')), 'BINDING_MISMATCH')
    require(outcome.get('manifest_sha256') == task.plan['config_digest'], 'BINDING_MISMATCH')
    require(pins == task.plan.get('d05_intelligence_pins'), 'BINDING_MISMATCH')
    require(getattr(proof, 'd05_result_digest', None)==native.get('result_digest'), 'CONTROL_PLANE_PROOF_REQUIRED')
    approved = native.get('profile_approved') is True
    official = envelope.get('intelligence_class') == 'OFFICIAL_EXACT_PROJECTION'
    if approved:
        require(task.kind in ('sast', 'sca') and proof.ledger.gate_candidate(task) is not None,
                'PRIVATE_ASSIGNMENT_REQUIRED')
        require(task.plan.get('full_intelligence_verified') is True, 'UNTRUSTED_INTELLIGENCE')
    verdict = validate_native(native, expected=task.plan['d05_report_expectation'],
                       official_projection=official,
                       approved_profile_digest=task.plan['rules_digest'] if approved else None,
                       producer_verified=True,
                       cleanup_verified=cleanup.get('status') == 'clean' and cleanup.get('residue') is False,
                       now=datetime.fromtimestamp(stamp, timezone.utc) if type(stamp) in (int, float) else stamp)
    findings = []
    for kind in ('sast', 'sca', 'malicious_package'):
        for row in native['checks'][kind]['findings']:
            findings.append({'rule_id': row['rule_id'], 'path_digest': row.get('path_digest', digest(row['dependency_key']) if 'dependency_key' in row else digest(None)),
                             'fingerprint': row['fingerprint'], 'severity': row['severity']})
    # Do not fabricate secret history coverage or trust an exit-zero worker claim.
    report = {'binding': task.binding, 'runtime': receipt, 'execution': native['status'],
              'cleanup': 'confirmed', 'coverage': 'partial',
              'intelligence': [{'kind': k, 'status': 'fresh' if native['snapshots'].get(k, {}).get('status') == 'fresh' else 'unavailable',
                                'updated_at': int(datetime.fromisoformat(native['snapshots'][k]['source_checked_at'].replace('Z', '+00:00')).timestamp()) if k in native['snapshots'] else 0} for k in ('vulnerability', 'malicious_package')],
              'verdict': 'block' if verdict == 'block' else 'unknown',
              'input_digest': task.plan['input_digest'], 'findings': findings}
    if verdict == 'pass':
        require(all(native['snapshots'][kind]['digest'] == pins[kind]
                    for kind in ('vulnerability', 'malicious_package')), 'INTELLIGENCE_INTEGRITY')
        report.update(coverage='complete', verdict='pass')
    proof.ledger.attach_completion(task.id, proof.lease, report)
    return report
