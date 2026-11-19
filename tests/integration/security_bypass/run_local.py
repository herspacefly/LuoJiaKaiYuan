"""Run D09 tests without hiding failures; JSON never includes credentials."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import unittest

from bootstrap import ROOT


class Result(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rows = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.rows.append({'test': test.id(), 'result': 'PASS',
                          'observations': getattr(test, 'd09_observations', [])})

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.rows.append({'test': test.id(), 'result': 'FAIL', 'error_type': err[0].__name__})

    def addError(self, test, err):
        super().addError(test, err)
        self.rows.append({'test': test.id(), 'result': 'FAIL', 'error_type': err[0].__name__})

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.rows.append({'test': test.id(), 'result': 'NOT_RUN'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    if args.report.exists() or args.report.is_symlink():
        parser.error('Report must be a new file')
    paths = subprocess.check_output(['git', 'ls-files', '-z', '--', 'services/integration', 'infra/runner',
        'infra/platform', 'services/scanner', 'tests/integration/security_bypass',
        'tests/fixtures/security_bypass'], cwd=ROOT).decode().split('\0')[:-1]
    paths = sorted(set(paths) | {str(p.relative_to(ROOT)) for p in Path(__file__).parent.glob('*.py')})
    sources = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in paths}
    suite = unittest.defaultTestLoader.discover(str(Path(__file__).parent), pattern='test_*.py')
    result = unittest.TextTestRunner(verbosity=2, resultclass=Result).run(suite)
    report = {'task_id': 'T-D09', 'kind': 'protocol_double',
        'scope': 'Synthetic C03/C04/C08/C09; actual local harmless Git only in D09-14',
        'source_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
        'source_dirty': bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT)),
        'source_sha256': sources, 'python': platform.python_version(),
        'checked_at': datetime.now(timezone.utc).isoformat(), 'cases': result.rows,
        'result': 'PASS' if result.wasSuccessful() and not result.skipped else 'FAIL',
        'real_platform': 'NOT_RUN', 'independent_review': 'NOT_RUN'}
    with args.report.open('x') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
