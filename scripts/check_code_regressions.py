"""Run repository regressions without live platform credentials or user data."""
import ast
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(label, command, paths):
    print(f'::group::{label}', flush=True)
    environment = dict(os.environ, PYTHONPATH=os.pathsep.join(str(ROOT / p) for p in paths))
    result = subprocess.run(command, cwd=ROOT, env=environment, check=False)
    print('::endgroup::', flush=True)
    return result.returncode == 0


def main():
    python = sys.executable
    shared = ['', 'services/integration', 'services/integration/c03',
              'services/integration/chat', 'services/integration/office', 'services/review',
              'services/scanner', 'infra/platform']
    passed = []
    tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    try:
        for name in tracked:
            if name.endswith('.py'):
                ast.parse((ROOT / name).read_text(encoding='utf-8-sig'), filename=name)
        passed.append(('Python syntax', True))
    except (OSError, SyntaxError, UnicodeError) as error:
        print(f'Python syntax: {error}', flush=True)
        passed.append(('Python syntax', False))
    suites = [
        ('Platform', 'infra/platform', 'test_*.py'),
        ('AI workbench', 'services/integration/chat/tests', 'test_*.py'),
        ('Office', 'services/integration/office/tests', 'test_*.py'),
        ('Awards', 'services/awards/tests', 'test_*.py'),
        ('Review', 'services/review/tests', 'test_*.py'),
        ('Gitea client', 'services/integration/tests', 'test_*.py'),
        ('Repository import', 'services/repository_import/tests', 'test_*.py'),
        ('Upstream sync', 'services/upstream_sync/tests', 'test_*.py'),
        ('Runner', 'infra/runner/tests', 'test_*.py'),
        ('Scanner controller', 'infra/scanner/tests', 'test_*.py'),
        ('Scanner service', 'services/scanner/tests', 'test_*.py'),
        ('Backup and upgrade scripts', 'scripts', 'test_*.py'),
    ]
    for label, folder, pattern in suites:
        command = [python, '-m', 'unittest', 'discover', '-s', folder, '-p', pattern, '-v']
        extra = [str(Path(folder).parent)] if folder.startswith('infra/') else []
        passed.append((label, run(label, command, [folder, *extra, *shared])))
    passed.append(('Composer', run('Composer', [python, '-m', 'pytest',
        'services/integration/chat/tests/test_composer.py', '-q'], shared)))
    js_files = [name for name in tracked if name.endswith(('.js', '.cjs', '.mjs'))]
    syntax_results = [run(name, ['node', '--check', name], shared) for name in js_files]
    syntax = all(syntax_results)
    passed.append(('JavaScript syntax', syntax))
    ui_tests = [name for name in tracked if name.endswith('.cjs') and '/test_' in name
                and ('node:test' in (ROOT / name).read_text(encoding='utf-8-sig'))]
    passed.append(('UI unit tests', run('UI unit tests', ['node', '--test', *ui_tests], shared)))
    for label, ok in passed:
        print(f'{label}: {"PASS" if ok else "FAIL"}', flush=True)
    return 0 if all(ok for _, ok in passed) else 1


if __name__ == '__main__':
    raise SystemExit(main())
