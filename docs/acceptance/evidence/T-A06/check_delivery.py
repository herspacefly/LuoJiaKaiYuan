#!/usr/bin/env python3
"""Read-only T-A06 syntax, evidence, source and handoff consistency checks."""
import ast
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

import jsonschema

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
HANDOFF = ROOT / 'docs/planning/ai-handoffs/T-A06'
HISTORY_COMMIT = 'e37cd22b0da4a7b3643e9e943e31578775902134'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_ci_audit(actual, saved, after, collected_at_utc, now=None):
    """Compare the saved audit with a fresh revalidation of its raw reports."""
    # Revalidating the same raw reports necessarily creates a new audit time.
    # Every other field remains exactly bound to that independent revalidation.
    semantic = lambda report: {key: value for key, value in report.items() if key != 'checked_at_utc'}
    assert semantic(actual) == semantic(saved) and actual['result'] == 'PASS' and \
        actual['current_ci_execution'] == 'PASS', 'CI_NOT_LIVE_PASS'
    try:
        stamps = [datetime.fromisoformat(value) for value in (
            saved['checked_at_utc'], actual['suite_finished_at_utc'], after['recorded_at_utc'], collected_at_utc)]
    except (KeyError, TypeError, ValueError):
        raise AssertionError('CI_AUDIT_TIMESTAMP') from None
    assert all(stamp.tzinfo and stamp.utcoffset().total_seconds() == 0 for stamp in stamps), 'CI_AUDIT_TIMESTAMP'
    checked, suite_end, after_end, collected = stamps
    now = datetime.now(timezone.utc) if now is None else now
    assert max(suite_end, after_end, collected) <= checked <= now and \
        (now - checked).total_seconds() <= 86400, 'CI_AUDIT_TIMESTAMP'


def acceptance_check(index):
    """Require the actual bounded live reports; this is not a security gate."""
    import core_demo
    import ci_demo
    import collect_ci
    assert index['version'] == 'ta06-acceptance-v1' and index['scope'] == 'single-server fixed harmless demonstration'
    assert index['status'] == 'PASS'
    reports = index['reports']
    required = {'b03', 'c02', 'd02', 'c03', 'ci', 'environment', 'cleanup', 'review'}
    assert set(reports) == required, 'ACCEPTANCE_COVERAGE'
    loaded = {}
    for name, entry in reports.items():
        path = (ROOT / entry['path']).resolve()
        assert path.is_relative_to(HERE) and path.is_file(), 'ACCEPTANCE_PATH'
        assert digest(path) == entry['sha256'], 'ACCEPTANCE_REPORT_BYTES'
        loaded[name] = json.loads(path.read_text())
    scope_paths = {
        'b03': ['infra/platform', '.gitea'],
        'c02': ['services/integration/luojia_gitea', 'infra/platform'],
        'd02': ['tests/integration/permissions', 'tests/fixtures/permissions', 'infra/platform',
                'services/integration/luojia_gitea'],
        'c03': ['services/integration/c03', 'services/integration/luojia_gitea', 'infra/platform'],
    }
    for suite in ('b03', 'c02', 'd02', 'c03'):
        report = loaded[suite]
        source = reports[suite]['source_commit']
        assert isinstance(source, str) and re.fullmatch(r'[0-9a-f]{40}', source), 'INVALID_SOURCE_COMMIT'
        stamp = datetime.fromisoformat(report.get('checked_at', report.get('checked_at_utc')))
        assert stamp.tzinfo and 0 <= (datetime.now(timezone.utc) - stamp).total_seconds() <= 86400, 'STALE_ACCEPTANCE'
        core_demo.validate_report(suite, report, source, stamp.timestamp() - 1)
        unchanged = subprocess.run(['git', 'diff', '--quiet', source, '--', *scope_paths[suite]], cwd=ROOT)
        assert unchanged.returncode == 0, 'LIVE_SOURCE_CHANGED: ' + suite
        if suite == 'b03':
            aliases = {'policy': 'infra/platform/collaboration-policy.json',
                       'script': 'infra/platform/verify_collaboration.py',
                       'base_manage': 'infra/platform/manage.py',
                       'base_compose': 'infra/platform/compose.yaml',
                       'base_app_ini': 'infra/platform/gitea.app.ini',
                       'gitea_pr_template': '.gitea/PULL_REQUEST_TEMPLATE.md'}
            assert all(report.get('input_sha256', {}).get(alias) == digest(ROOT / name)
                       for alias, name in aliases.items()), 'B03_INPUT_SOURCE_MISMATCH'
    ci = reports['ci']
    actual = ci_demo.audit(suite_path=ROOT / ci['suite_path'], after_path=ROOT / ci['after_path'],
                           receipt_path=ROOT / ci['receipt_path'])
    validate_ci_audit(actual, loaded['ci'], json.loads((ROOT / ci['after_path']).read_text()),
                      json.loads((ROOT / ci['receipt_path']).read_text())['collected_at_utc'])
    collect_ci.validate_observation(loaded['environment'])
    cleanup = loaded['cleanup']
    for evidence, key in ((loaded['environment'], 'recorded_at_utc'), (cleanup, 'checked_at_utc')):
        stamp = datetime.fromisoformat(evidence[key])
        assert stamp.tzinfo and stamp.utcoffset().total_seconds() == 0 and \
            0 <= (datetime.now(timezone.utc) - stamp).total_seconds() <= 86400, 'STALE_FINAL_OBSERVATION'
    assert cleanup['result'] == 'PASS' and cleanup['projects'], 'CLEANUP_MISSING'
    actual_projects = {loaded[suite]['project'] for suite in ('b03', 'c02', 'd02', 'c03')}
    cleanup_projects = [item['project'] for item in cleanup['projects']]
    assert len(set(cleanup_projects)) == len(cleanup_projects) and actual_projects <= set(cleanup_projects), 'CLEANUP_PROJECT_COVERAGE'
    assert all(not item[key] for item in cleanup['projects'] for key in ('containers', 'networks', 'volumes')), 'RESIDUE'
    review = loaded['review']
    assert review['decision'] == 'approved' and review['non_author'] is True and review['reviewer'], 'REVIEW_PENDING'
    assert review['source_sha256'], 'REVIEW_BINDINGS_MISSING'
    manifest = ci_demo.read_json(ci_demo.MANIFEST)
    required_review = set(ci_demo.revision_review_sources(ROOT, manifest)) | {
        'docs/acceptance/evidence/T-A06/check_delivery.py',
        'docs/acceptance/evidence/T-A06/core_demo.py',
        'docs/acceptance/evidence/T-A06/approved-fixtures.json',
        'docs/acceptance/evidence/T-A06/approved-fixtures-v1.json',
        *('tests/integration/permissions/' + name for name in (
            'provision.py', 'run.py', 'matrix.py', 'test_matrix.py', 'test_fixture_mounts.py',
            'check_delivery.py', 'test_delivery.py', 'README.md')),
    }
    assert required_review <= review['source_sha256'].keys(), 'REVIEW_SOURCE_COVERAGE'
    for relative, sha in review['source_sha256'].items():
        path = (ROOT / relative).resolve()
        assert path.is_relative_to(ROOT) and path.is_file() and digest(path) == sha, 'REVIEWED_REPAIR_CHANGED'
    assert core_demo.dependency_receipts(), 'PREREQUISITE_MISSING'


def check():
    paths = [p for directory in (HERE, HANDOFF) for p in directory.rglob('*')
             if p.is_file() and '.local' not in p.parts and '__pycache__' not in p.parts]
    links = 0
    for path in paths:
        if path.suffix == '.pyc':
            continue
        raw = path.read_bytes()
        text = raw.decode('utf-8')
        assert raw.endswith(b'\n') and b'\r' not in raw, 'UTF8_LF: ' + path.name
        if path.suffix != '.patch':
            assert all(x == x.rstrip() for x in text.splitlines()), 'WHITESPACE: ' + path.name
        if path.suffix == '.py':
            ast.parse(text, str(path))
        if path.suffix == '.json':
            json.loads(text)
        if path.suffix == '.md':
            for target in re.findall(r'\[[^\]]*\]\(([^)\s]+)\)', text):
                if re.match(r'^[A-Za-z][A-Za-z0-9+.-]*:', target) or target.startswith('#'):
                    continue
                destination = (path.parent / unquote(target.split('#')[0])).resolve()
                assert destination.is_relative_to(ROOT) and destination.exists(), 'LINK: ' + target
                links += 1
    handoff = json.loads((HANDOFF / 'handoff.json').read_text())
    schema = json.loads((ROOT / 'docs/planning/ai-prompts/handoff.schema.json').read_text())
    jsonschema.Draft202012Validator(schema).validate(handoff)
    assert handoff['task_id'] == 'T-A06'
    for artifact in handoff['artifacts']:
        target = (ROOT / artifact['path']).resolve()
        assert target.is_relative_to(ROOT) and target.is_file(), 'MISSING_ARTIFACT'
    for item in handoff['checks']:
        if item['result'] in ('PASS', 'FAIL'):
            assert item['evidence_path'] and (ROOT / item['evidence_path']).is_file(), 'MISSING_EVIDENCE'
    review = (HERE / 'review.md').read_text()
    reviewed = re.findall(r'^\| `([^`]+)` \| `([0-9a-f]{64})` \|$', review, re.M)
    assert len(reviewed) == 9, 'HISTORICAL_REVIEW_BINDINGS'
    for name, expected in reviewed:
        old = subprocess.run(['git', 'show', HISTORY_COMMIT + ':' + str((HERE / name).relative_to(ROOT))],
                             cwd=ROOT, capture_output=True)
        assert old.returncode == 0 and hashlib.sha256(old.stdout).hexdigest() == expected, 'HISTORICAL_REVIEW_CHANGED: ' + name
    # Historical failures remain immutable even when a later reviewed rerun passes.
    ci = json.loads((HERE / 'runs/ci-20261115/ci-suite.json').read_text())
    local = json.loads((HERE / 'runs/core-local-20261115/core-results.json').read_text())
    server = json.loads((HERE / 'runs/core-server-20261115/core-results.json').read_text())
    assert ci['result'] == 'FAIL' and local['result'] == 'FAIL' and server['result'] == 'FAIL'
    for relative in ('runs/ci-20261115/ci-suite.json', 'runs/core-local-20261115/core-results.json',
                     'runs/core-server-20261115/core-results.json'):
        path = HERE / relative
        old = subprocess.run(['git', 'show', HISTORY_COMMIT + ':' + str(path.relative_to(ROOT))],
                             cwd=ROOT, capture_output=True, check=True)
        assert hashlib.sha256(old.stdout).hexdigest() == digest(path), 'FAILURE_HISTORY_CHANGED'
    index_path = HERE / 'acceptance.json'
    accepted = False
    if index_path.exists():
        index = json.loads(index_path.read_text())
        if index.get('status') == 'PASS':
            acceptance_check(index)
            accepted = True
    if handoff['readiness']['acceptance_ready'] or handoff['status'] == 'done':
        assert accepted and all(handoff['readiness'].values()), 'FALSE_ACCEPTANCE'
    return {'result': 'PASS', 'kind': 'document', 'files': len(paths), 'local_links': links,
            'historical_reviewed_source_bindings': len(reviewed),
            'real_integration': 'PASS_RESTRICTED_DEMO' if accepted else 'PENDING_REPAIRS_SEE_RUN_REPORTS',
            'note': 'Restricted demo acceptance never implies complete AC-CORE/AUTH/CI/GATE or production safety'}


if __name__ == '__main__':
    print(json.dumps(check(), ensure_ascii=False))
