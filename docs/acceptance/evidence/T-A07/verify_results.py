"""Read real A07 reports with the existing domain validators; no stage permit."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / p) for p in ('services/integration/c08', 'services/integration/c04',
                 'services/integration/c03', 'services/integration', 'services/scanner')]
from verify_platform_control import summarize
from luojia_scanner.supply.report import validate_native


def read(path):
    return json.loads(path.read_bytes())


def verify(evidence=EVIDENCE, *, now=None):
    baseline, final = evidence / 'baseline', evidence / 'final'
    native = summarize(read(baseline / 'confirmed.json'), read(baseline / 'unknown.json'))
    spec = importlib.util.spec_from_file_location('a07_d04_validator', ROOT / 'tests/integration/ci_isolation/check_delivery.py')
    validator = importlib.util.module_from_spec(spec); spec.loader.exec_module(validator)
    inputs = {'environment-before.json': final / 'environment-before.json', 'environment-after.json': final / 'environment-after.json',
              'b04-suite.json': final / 'b04.json', 'b04-restart.json': final / 'restart.json', 'real-results.json': final / 'd04.json'}
    handoff = read(ROOT / 'docs/planning/ai-handoffs/T-A07/handoff.json')
    d04 = validator.inspect({k: read(p) for k, p in inputs.items()}, validator.source_hashes(ROOT),
        handoff=handoff, schema=read(ROOT / 'docs/planning/ai-prompts/handoff.schema.json'),
        evidence_sha256={k: validator.digest(p) for k, p in inputs.items()},
        local_test_log=(evidence / 'isolation-fixed.txt').read_text(), task_id='T-A07',
        runner_root=Path(read(final / 'd04.json')['runner_source_root']).parents[1], now=now)
    assert d04['result'] == 'PASS' and d04['technical_ready'] is True, d04['errors']
    assert d04['acceptance_ready'] is False  # This validator cannot sign A07.
    (final / 'd04-semantic-validation.json').write_text(json.dumps(d04, indent=2) + '\n')
    d08 = read(final / 'd08.json')
    assert d08['ok'] is True and len(d08['runs']) == 74 and d08['remaining_owned_containers'] == 0
    assert d08['platform_unchanged_and_healthy'] is True and d08['shared_pause_cleared'] is True
    assert d08['cleanup_failure']['new_job_refused'] is True and d08['cleanup_failure']['recovered']
    assert len(d08['restart_recovery']['recovered']) == 1
    assert all(d08['report_negative_checks'][key] == 'REJECTED' for key in ('expired', 'old_rule_profile', 'untrusted_producer', 'wrong_binding'))
    assert all(row['cleanup']['status'] == 'clean' and row['cleanup']['residue'] is False for row in d08['runs'])
    b08 = read(final / 'b08.json')
    assert b08['result'] == b08['cleanup'] == 'PASS' and b08['production_authorization'] is False
    counts = {status: sum(r['result'] == status for r in b08['checks']) for status in ('PASS', 'OBSERVATION_ONLY')}
    assert counts == {'PASS': 80, 'OBSERVATION_ONLY': 4} and len(b08['checks']) == 84
    assert all(hashlib.sha256((ROOT / 'infra/platform' / name).read_bytes()).hexdigest() == digest
               for name, digest in b08['source_files_sha256'].items())
    d05, manifest = read(final / 'd05.json'), read(final / 'd05-manifest.json')
    assert d05['ok'] is True and d05['residue'] == [] and d05['platform_before'] == d05['platform_after']
    expected = manifest['cases']
    assert len(expected) == len(d05['runs']) == 28 and {r['case_id'] for r in d05['runs']} == set(expected)
    for row in d05['runs']:
        assert row['execution']['status'] == 'succeeded' and row['cleanup']['status'] == 'clean' and row['cleanup']['residue'] is False
        envelope = row['report']
        assert envelope['case_id'] == row['case_id'] and envelope['intelligence_class'] == 'SYNTHETIC_TEST_DOUBLE'
        validate_native(envelope['report'], expected=expected[row['case_id']]['report_expectation'],
                        producer_verified=True, metadata_only=True, official_projection=False, now=now)
    postflight = read(final / 'postflight.json')
    assert postflight['result'] == 'PASS' and postflight['network_differences'] == []
    assert not postflight['runtime_remaining'] and not postflight['b08_fixture_residue']
    assert postflight['https_health']['status'] == 200 and postflight['b04_paused'] is False
    return {'result': 'PASS', 'scope': 'single-server-reviewed-fixed-harmless-demo',
            'native_staging_checks': native['checks_run'], 'd04_technical_ready': True,
            'd08_executions': 74, 'b08': counts, 'd05_fixed_cases': 28,
            'source_commit': read(final / 'execution.json')['source_commit'],
            'stage_decision': 'INDEPENDENT_REVIEW_REQUIRED', 'production_accepted': False}


if __name__ == '__main__':
    result = verify()
    (EVIDENCE / 'semantic-validation.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))
