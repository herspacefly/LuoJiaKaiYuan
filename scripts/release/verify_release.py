#!/usr/bin/env python3
"""Verify a staged release before and after activation.

The previous v1.0.0 rollout compiled Python sources with the host's default
``python3`` (3.6 on the target host) while the service ran 3.12, so a valid
walrus expression was reported as a syntax error and the release was marked
failed after its files had already been copied. This checker always compiles
with the interpreter that will actually run the code and verifies exact bytes,
so a partial activation is detected instead of reported as success.

Manifest format::

    {"files": [{"path": "/opt/luojia/.../app.py", "sha256": "<64 hex>"}]}
"""
import argparse
import hashlib
import json
import os
import py_compile
import subprocess
import sys
import urllib.request


def digest(path):
    try:
        with open(path, 'rb') as stream:
            return hashlib.sha256(stream.read()).hexdigest()
    except OSError:
        return None


def load_manifest(path):
    with open(path, encoding='utf-8') as stream:
        data = json.load(stream)
    files = data.get('files')
    if not isinstance(files, list) or not files:
        raise ValueError('manifest must contain a non-empty files list')
    seen = set()
    result = []
    for entry in files:
        if not isinstance(entry, dict):
            raise ValueError('each file entry must be an object')
        target, expected = entry.get('path'), entry.get('sha256')
        if (not isinstance(target, str) or not target.startswith('/')
                or '..' in target.split('/')):
            raise ValueError('file paths must be absolute without ".."')
        if target in seen:
            raise ValueError('duplicate file path: ' + target)
        if (not isinstance(expected, str) or len(expected) != 64
                or any(c not in '0123456789abcdef' for c in expected)):
            raise ValueError('sha256 must be 64 lowercase hex characters')
        seen.add(target)
        result.append({'path': target, 'sha256': expected})
    return result


def check_files(files):
    problems = []
    for entry in files:
        actual = digest(entry['path'])
        if actual is None:
            problems.append('missing: ' + entry['path'])
        elif actual != entry['sha256']:
            problems.append('digest mismatch: ' + entry['path'])
    return problems


def check_python(files, interpreter):
    problems = []
    python = [entry['path'] for entry in files if entry['path'].endswith('.py')]
    for path in python:
        result = subprocess.run(
            [interpreter, '-c',
             'import py_compile,sys;py_compile.compile(sys.argv[1],doraise=True)', path],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
        if result.returncode != 0:
            detail = (result.stderr or '').strip().splitlines()
            problems.append('syntax error under %s: %s (%s)' % (
                interpreter, path, detail[-1] if detail else 'exit %d' % result.returncode))
    return problems


def probe(urls, timeout=5):
    problems = []
    for url in urls:
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                if response.status != 200:
                    problems.append('probe %s -> HTTP %s' % (url, response.status))
        except Exception as exc:  # noqa: BLE001 - report the failure verbatim
            problems.append('probe %s -> %s' % (url, type(exc).__name__))
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True)
    parser.add_argument('--python', default=sys.executable,
                        help='interpreter that runs the service (not the host default)')
    parser.add_argument('--probe', action='append', default=[],
                        help='HTTP endpoint that must answer 200; repeatable')
    parser.add_argument('--label', default='release')
    args = parser.parse_args(argv)

    files = load_manifest(args.manifest)
    problems = check_files(files)
    if not problems:
        problems.extend(check_python(files, args.python))
    if not problems and args.probe:
        problems.extend(probe(args.probe))
    if problems:
        for item in problems:
            print('FAIL ' + item, file=sys.stderr)
        return 1
    print('%s verified: %d files%s' % (
        args.label, len(files), ', %d probes OK' % len(args.probe) if args.probe else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())