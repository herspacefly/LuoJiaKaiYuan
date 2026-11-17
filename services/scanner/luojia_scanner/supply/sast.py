"""Semgrep CE only, controlled local rules and safe generated filenames.

The process boundary is for B04 read-only admitted containers ONLY. Pure tests
inject an explicitly labelled runner. Never call the real runner on the platform.
"""
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time
from .common import MAX_REPORT, digest, exact, loads, require, sha, sha_file

HERE = Path(__file__).resolve().parent
RULES = HERE / 'profiles/sast-v1.json'
PROFILE_LOCK = HERE / 'profiles/profile.lock.json'
SUFFIXES = {'.py': 'python', '.js': 'javascript', '.jsx': 'javascript', '.ts': 'typescript', '.tsx': 'typescript'}
DATA_SUFFIXES = {'.md', '.txt', '.json', '.toml', '.yml', '.yaml'}
DATA_NAMES = {'.gitignore', '.semgrepignore', '.gitattributes', '.gitmodules', 'LICENSE'}


def profile():
    lock = loads(PROFILE_LOCK.read_bytes())
    require(lock['rule_distribution_license'] == 'MIT' and lock['rule_license_file'] == 'SAST-LICENSE'
            and sha((HERE / 'profiles/SAST-LICENSE').read_bytes()) == lock['rule_license_sha256'], 'RULE_LICENSE_INTEGRITY')
    require(sha(RULES.read_bytes()) == lock['rules_sha256'], 'RULE_INTEGRITY')
    value = loads(RULES.read_bytes())
    require([r['id'] for r in value['rules']] == lock['rule_ids'], 'RULE_INTEGRITY')
    return lock, digest(lock)


def partition(files):
    selected = {}
    unsupported = []
    for index, file in enumerate(files):
        suffix = Path(file.path).suffix
        if suffix in SUFFIXES:
            selected[f'{index:04d}{suffix}'] = file
        else:
            if suffix not in DATA_SUFFIXES and file.path.rsplit('/', 1)[-1] not in DATA_NAMES:
                unsupported.append(file.path_digest)
    return selected, sorted(unsupported)


def targets(files):
    selected, unsupported = partition(files)
    require(not unsupported, 'UNSUPPORTED_LANGUAGE')
    return selected


def normalize(value, exit_code, selected, lock):
    require(type(exit_code) is int and exit_code == 0, 'SAST_TOOL_FAILED')
    require(type(value) is dict and value.get('version') == lock['semgrep_version']
            and value.get('errors') == [], 'INVALID_SAST_REPORT')
    paths = value.get('paths')
    require(type(paths) is dict and type(paths.get('scanned')) is list, 'SAST_COVERAGE_GAP')
    require(paths.get('skipped', []) == [] and len(paths['scanned']) == len(selected)
            and set(paths['scanned']) == set(selected), 'SAST_COVERAGE_GAP')
    rows = value.get('results')
    require(type(rows) is list and len(rows) <= 1000, 'REPORT_LIMIT')
    result, seen = [], set()
    for row in rows:
        require(type(row) is dict and row.get('check_id') in lock['rule_ids']
                and row.get('path') in selected, 'INVALID_SAST_REPORT')
        file = selected[row['path']]
        start, end = row.get('start', {}).get('line'), row.get('end', {}).get('line')
        require(type(start) is int and type(end) is int and 1 <= start <= end <= max(1, len(file.body.splitlines())), 'INVALID_SAST_REPORT')
        require(SUFFIXES[Path(file.path).suffix] in lock['rule_languages'][row['check_id']], 'INVALID_SAST_REPORT')
        finding = {'rule_id': row['check_id'], 'path_digest': file.path_digest, 'object_oid': file.oid,
                   'start_line': start, 'end_line': end, 'severity': 'high', 'mapping': 'd05-rule-severity-v1'}
        finding['fingerprint'] = digest(finding)
        require(finding['fingerprint'] not in seen, 'INVALID_SAST_REPORT'); seen.add(finding['fingerprint'])
        result.append(finding)
    return sorted(result, key=lambda r: r['fingerprint'])


class Semgrep:
    """A trusted deployment passes an installed file-manifest pin from its image.

    The manifest must cover *all* files under the venv except pyc/cache. An image
    identity and producer proof are additionally required by the controller.
    Caller cannot choose a shell or repository-provided executable/config.
    """
    test_double = False

    def __init__(self, root, *, manifest_pin):
        self.root = Path(root)
        self.manifest_pin = manifest_pin

    def verify(self):
        lock, _ = profile()
        raw = (self.root / 'installed-files.json').read_bytes()
        require(sha(raw) == self.manifest_pin, 'TOOL_INTEGRITY')
        manifest = loads(raw, 4 * 1024 * 1024)
        require(manifest.get('semgrep_version') == lock['semgrep_version'], 'TOOL_INTEGRITY')
        actual = {}
        for file in self.root.rglob('*'):
            if file.is_dir() or '__pycache__' in file.parts or file.suffix == '.pyc' or file.name == 'installed-files.json':
                continue
            if file.is_symlink():
                # Venv interpreter links are image-owned, never input-supplied.
                require(file.parent == self.root / 'bin' and file.name.startswith('python'), 'TOOL_INTEGRITY')
                actual[str(file.relative_to(self.root))] = 'link:' + os.readlink(file)
            else:
                actual[str(file.relative_to(self.root))] = sha_file(file)
        require(actual == manifest.get('files'), 'TOOL_INTEGRITY')

    def command(self, selected):
        return [str(self.root / 'bin/python'), '-I',
            str(self.root / 'lib/python3.12/site-packages/semgrep/console_scripts/entrypoint.py'),
            'scan', '--experimental',
            '--config', str(RULES), '--metrics', 'off', '--disable-version-check',
            '--disable-nosem', '--no-git-ignore', '--no-rewrite-rule-ids',
            '--strict', '--json', '--oss-only', '--jobs', '1', '--timeout', '5',
            '--max-target-bytes', '1048576', '--max-memory', '192',
            '--no-exclude-minified-files', '--no-exclude-binary-files'] + sorted(selected)

    def run(self, selected, *, timeout=100):
        lock, _ = profile()
        self.verify()
        require(0 < timeout <= 110, 'TIMEOUT')
        with tempfile.TemporaryDirectory(prefix='luojia-d05-') as temp:
            cwd = Path(temp)
            for name, file in selected.items():
                dest = cwd / name
                dest.write_bytes(file.body); dest.chmod(0o400)
            # No input .git/.semgrepignore/config/paths enters this directory.
            env = {'PATH': str(self.root / 'bin') + ':/usr/bin:/bin', 'HOME': str(cwd / 'home'),
                   'XDG_CONFIG_HOME': str(cwd / 'home'), 'SEMGREP_SEND_METRICS': 'off',
                   'SEMGREP_ENABLE_VERSION_CHECK': '0', 'PYTHONDONTWRITEBYTECODE': '1',
                   'LANG': 'C.UTF-8', 'TMPDIR': str(cwd)}
            (cwd / 'home').mkdir()
            args = self.command(selected)
            with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
                begin = time.monotonic()
                process = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                           stdout=stdout, stderr=stderr, start_new_session=True)
                failure = None
                try:
                    while process.poll() is None:
                        if time.monotonic() - begin >= timeout:
                            failure = 'TIMEOUT'; break
                        if os.fstat(stdout.fileno()).st_size > 2 * 1024 * 1024 or os.fstat(stderr.fileno()).st_size > 256 * 1024:
                            failure = 'REPORT_LIMIT'; break
                        time.sleep(0.02)
                finally:
                    # Stop every process in the scanner group, including children.
                    try: os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError: pass
                    process.wait()
                require(failure is None, failure or 'SAST_TOOL_FAILED')
                stdout.seek(0)
                raw = stdout.read(2 * 1024 * 1024 + 1)
                return loads(raw, 2 * 1024 * 1024), process.returncode


def scan(files, engine, *, timeout=100):
    lock, pin = profile()
    selected, unsupported = partition(files)
    require(selected or not unsupported, 'UNSUPPORTED_LANGUAGE')
    if not selected:
        return {'status': 'succeeded', 'coverage': 'complete', 'verdict': 'pass',
                'findings': [], 'covered': [], 'reason': 'complete_tree_has_no_supported_source', 'profile_digest': pin,
                'test_double': getattr(engine, 'test_double', True)}
    value, code = engine.run(selected, timeout=timeout)
    findings = normalize(value, code, selected, lock)
    result = {'status': 'failed' if unsupported else 'succeeded',
            'coverage': 'unsupported' if unsupported else 'complete',
            'verdict': 'block' if findings else 'unknown' if unsupported else 'pass',
            'findings': findings, 'covered': sorted(f.path_digest for f in selected.values()),
            'reason': 'seven_bounded_patterns_only', 'profile_digest': pin,
            'test_double': getattr(engine, 'test_double', True)}
    if unsupported:
        result.update(error_code='UNSUPPORTED_LANGUAGE', unsupported_paths=unsupported)
    return result
