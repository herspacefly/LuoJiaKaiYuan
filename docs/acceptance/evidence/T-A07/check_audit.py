"""Check A07 review-material integrity without making an acceptance decision.

This read-only review aid never creates a platform permit or authenticates a
reviewer's identity. Independent source review remains necessary.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[4]
SCOPE = 'single-server-reviewed-fixed-harmless-demo'
REQUIRED = {'receive', 'secret', 'sast', 'sca', 'malicious_package', 'gate',
            'job', 'ci', 'isolation', 'core_merge'}
STATUSES = {'PASS', 'FAIL', 'BLOCKED', 'NOT_RUN'}


class AuditError(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise AuditError(reason)


def file_at(root, name):
    require(type(name) is str and name and '\\' not in name, 'invalid evidence path')
    path = Path(name)
    require(not path.is_absolute() and '..' not in path.parts, 'path outside repository')
    current = root
    for part in path.parts:
        current /= part
        require(not current.is_symlink(), 'symlink evidence refused')
    require(current.is_file(), 'missing evidence: ' + name)
    return current


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    return json.loads(path.read_text(), object_pairs_hook=unique)


def inspect(audit, root=ROOT, now=None):
    now = now or datetime.now(timezone.utc)
    require(audit['scope'] == SCOPE and audit['production_accepted'] is False, 'scope broadened')
    require(re.fullmatch('[0-9a-f]{40}', audit['source_commit']) is not None, 'missing source commit')
    require(audit['source_sha256'], 'missing source byte binding')
    for path, expected in audit['source_sha256'].items():
        require(sha(file_at(root, path)) == expected, 'source drift: ' + path)
    require({x['id'] for x in audit['checks']} == REQUIRED and len(audit['checks']) == len(REQUIRED),
            'missing or duplicate mandatory P0 domain')
    blockers = []
    for check in audit['checks']:
        require(check['result'] in STATUSES and check['required'] is True, 'P0 demoted')
        require(check['reason'], 'missing evidence interpretation')
        if check['result'] != 'PASS':
            blockers.append(check['id'] + ':' + check['result'])
        current_real = False
        for record in check['records']:
            require(record['result'] in STATUSES, 'unknown record status')
            if record['result'] in {'NOT_RUN', 'BLOCKED'}:
                require(record['exit_code'] is None, 'unrun command has exit status')
            path = file_at(root, record['path'])
            require(sha(path) == record['sha256'], 'evidence tampered: ' + record['path'])
            require(record['kind'] in {'document', 'unit_protocol_double', 'real_integration', 'historical'},
                    'unknown evidence layer')
            if record['result'] == 'PASS':
                require(type(record['exit_code']) is int and record['exit_code'] == 0, 'false green exit status')
            if record['kind'] == 'real_integration' and record['result'] == 'PASS':
                sources = check.get('source_commits', [check.get('source_commit', audit['source_commit'])])
                require(type(sources) is list and sources and all(re.fullmatch('[0-9a-f]{40}', s) for s in sources), 'invalid source pins')
                require(record['source_commit'] in sources, 'wrong real source')
                stamp = datetime.fromisoformat(record['finished_at'])
                require(stamp.utcoffset() is not None, 'untrusted clock')
                require(0 <= (now - stamp).total_seconds() < 86400, 'stale or future real evidence')
                current_real = True
        if check['result'] == 'PASS':
            require(current_real, 'no current real evidence: ' + check['id'])
            require(not any(r['result'] == 'FAIL' and r['kind'] != 'historical'
                            for r in check['records']), 'unresolved failing check')
    # The four direct prerequisite declarations alone never establish acceptance.
    deps = audit['dependencies']
    require({x['task_id'] for x in deps} == {'T-B05', 'T-D04', 'T-B08', 'T-C08'} and len(deps) == 4,
            'direct prerequisite omitted')
    for dep in deps:
        path = file_at(root, dep['path'])
        require(sha(path) == dep['sha256'], 'handoff drift')
        handoff = read_json(path)
        require(handoff['task_id'] == dep['task_id'], 'wrong dependency handoff')
        if handoff['status'] != 'done' or handoff['readiness']['acceptance_ready'] is not True:
            blockers.append(dep['task_id'] + ':PREREQUISITE_INCOMPLETE')
    review = audit['independent_review']
    require(review['decision'] in {'pending', 'approved', 'changes_requested'}, 'invalid review decision')
    if review['decision'] != 'approved':
        blockers.append('independent_review:' + review['decision'])
    else:
        require(review['reviewer'] and review['reviewer'] != audit['author'], 'author self-approval')
        require(review['source_commit'] == audit['source_commit'], 'review of old source')
        require(sha(file_at(root, review['path'])) == review['sha256'], 'review record missing or changed')
    return {'integrity': 'PASS', 'review_inputs': 'BLOCKED' if blockers else 'COMPLETE',
            'stage_decision': 'NOT_EVALUATED', 'blockers': blockers, 'scope': SCOPE,
            'production_accepted': False, 'platform_permit': 'NOT_ISSUED',
            'limitation': 'References and freshness checked; report semantics and reviewer identity need independent review.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', type=Path, default=Path(__file__).with_name('audit.json'))
    parser.add_argument('--report', type=Path)
    parser.add_argument('--require-complete', action='store_true', help='Require complete review inputs; never grants acceptance')
    args = parser.parse_args()
    result = inspect(read_json(args.audit))
    if args.report:
        args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(int(args.require_complete and result['review_inputs'] != 'COMPLETE'))
