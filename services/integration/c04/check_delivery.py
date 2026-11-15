"""Verify current C04 real transport evidence; does not replace domain review."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def verify(path):
    report = json.loads(path.read_text())
    assert report['task_id'] == 'T-C04' and report['result'] == 'PASS'
    assert report['cleanup'] == 'PASS' and report['original_containers_preserved'] is True
    assert report['cases'] and all(c['result'] == 'PASS' for c in report['cases'])
    assert len([c for c in report['cases'] if c['case'].startswith('c04-')]) >= 20
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(report['checked_at_utc'])).total_seconds()
    assert 0 <= age < 86400, 'stale evidence'
    assert len(report['source_commit']) == 40
    for name, expected in report['source_sha256'].items():
        source = ROOT / name
        assert source.is_relative_to(ROOT) and '..' not in Path(name).parts
        assert hashlib.sha256(source.read_bytes()).hexdigest() == expected, 'source changed: ' + name
    assert report['c04']['ci_execution'].startswith('NOT_RUN')
    assert report['c04']['scanner_execution'].startswith('NOT_RUN')
    assert report['c04']['coverage'] == 'partial' and report['c04']['verdict'] == 'unknown'
    return {'result': 'PASS', 'cases': len(report['cases']),
            'source_commit': report['source_commit'], 'review': 'NOT_PROVIDED_BY_AUTHOR_CHECK'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.report), sort_keys=True))
