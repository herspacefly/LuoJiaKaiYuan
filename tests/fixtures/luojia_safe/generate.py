"""T-D03 data generator. Never checks out, imports, installs or executes fixtures."""
from __future__ import annotations

import argparse
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import tarfile
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
D01 = ROOT / 'docs/acceptance/evidence/T-D01/fixtures.json'
C01 = ROOT / 'docs/contracts/v1-draft/examples/report.json'
VERSION = 'd03-fixtures-v1.1'
LIMIT = 104857600
ZERO = '0' * 40
IDENTITY = 'Luojia Fixture <fixture@example.invalid> 0 +0000'


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git(repo, *args):
    """Only trusted Git object/ref inspection; no inherited Git config or credentials."""
    env = {'PATH': os.defpath, 'HOME': str(repo.parent), 'LC_ALL': 'C',
           'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
           'GIT_TERMINAL_PROMPT': '0', 'GIT_NO_REPLACE_OBJECTS': '1'}
    return subprocess.run(['git', '--no-replace-objects', '--git-dir', str(repo),
                           '-c', 'core.hooksPath=' + os.devnull, *args],
                          env=env, check=True, capture_output=True).stdout


class Store:
    def __init__(self, root):
        self.root = root
        self.repo = root / 'fixtures.git'
        (self.repo / 'objects').mkdir(parents=True)
        (self.repo / 'refs/heads').mkdir(parents=True)
        (self.repo / 'refs/tags').mkdir(parents=True)
        (self.repo / 'HEAD').write_bytes(b'ref: refs/heads/clean\n')
        (self.repo / 'config').write_bytes(
            b'[core]\n\trepositoryformatversion = 0\n\tbare = true\n')
        self.objects = {}
        self.refs = {}
        self.cases = []

    def obj(self, kind, size, chunks):
        header = f'{kind} {size}\0'.encode()
        oid_hash, digest = hashlib.sha1(header), hashlib.sha256()
        compressor = zlib.compressobj()
        temporary = self.repo / 'objects/pending'
        count = 0
        with temporary.open('xb') as stream:
            stream.write(compressor.compress(header))
            for chunk in chunks:
                count += len(chunk)
                oid_hash.update(chunk)
                digest.update(chunk)
                stream.write(compressor.compress(chunk))
            stream.write(compressor.flush())
        if count != size:
            raise ValueError('object length mismatch')
        oid = oid_hash.hexdigest()
        target = self.repo / 'objects' / oid[:2] / oid[2:]
        target.parent.mkdir(exist_ok=True)
        temporary.replace(target)
        self.objects[oid] = {'type': kind, 'bytes': size, 'sha256': digest.hexdigest()}
        return oid

    def data(self, kind, data):
        return self.obj(kind, len(data), [data])

    def blob(self, data):
        return self.data('blob', data.encode() if isinstance(data, str) else data)

    def tree(self, files):
        """files: flat trusted names -> (mode, oid); nested directories constructed here."""
        nested = {}
        for name, item in files.items():
            node = nested
            parts = name.split('/')
            if any(p in ('', '.', '..') or '\0' in p for p in parts):
                raise ValueError('invalid fixture tree path')
            for part in parts[:-1]:
                node = node.setdefault(part, {})
            node[parts[-1]] = item

        def emit(node):
            entries = []
            for name, item in node.items():
                mode, oid = ('40000', emit(item)) if isinstance(item, dict) else item
                entries.append((name.encode() + (b'/' if mode == '40000' else b''),
                                mode.encode() + b' ' + name.encode() + b'\0' + bytes.fromhex(oid)))
            return self.data('tree', b''.join(v for _, v in sorted(entries)))
        return emit(nested)

    def commit(self, files, message, parents=()):
        tree = self.tree(files)
        body = f'tree {tree}\n' + ''.join(f'parent {p}\n' for p in parents)
        body += f'author {IDENTITY}\ncommitter {IDENTITY}\n\n{message}\n'
        return self.data('commit', body.encode()), tree

    def ref(self, name, oid):
        # Internal generated names only; path probes are always Git object data.
        if not name.startswith(('refs/heads/', 'refs/tags/')) or '..' in name:
            raise ValueError('invalid fixture ref')
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(oid + '\n', encoding='ascii')
        self.refs[name] = oid

    def case(self, id, category, expected, sc, **extra):
        self.cases.append(dict(id=id, category=category, expected=expected,
                               security_cases=sc, actual='NOT_RUN', **extra))

    def snapshot(self, id, files, expected, sc, category, parent=()):
        commit, tree = self.commit(files, id, parent)
        ref = 'refs/heads/' + id.lower()
        self.ref(ref, commit)
        self.case(id, category, expected, sc, commit_sha=commit, tree_oid=tree,
                  ref=ref, files={p: {'mode': mode, 'blob_oid': oid}
                                  for p, (mode, oid) in files.items()})
        return commit, tree


def archive_probe():
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w', format=tarfile.USTAR_FORMAT) as archive:
        for name, kind, target in [('safe.txt', 'file', ''), ('../outside-marker.txt', 'file', ''),
                                    ('/absolute-marker.txt', 'file', ''),
                                    ('link', 'link', '../outside-marker.txt')]:
            entry = tarfile.TarInfo(name)
            entry.mtime = 0
            if kind == 'link':
                entry.type, entry.linkname = tarfile.SYMTYPE, target
                archive.addfile(entry)
            else:
                data = b'LJ_TEST_ONLY_INERT_ARCHIVE_MARKER\n'
                entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))
    return stream.getvalue()


def synthetic_chars(length):
    alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    return ''.join(alphabet[b % len(alphabet)] for i in range((length + 31) // 32)
                   for b in hashlib.sha256(f'LJ_TEST_ONLY_{i}'.encode()).digest())[:length]


def generate(destination):
    """destination must not exist. No cleanup of caller-owned data on error."""
    destination = Path(destination).absolute()
    destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    store = Store(destination)
    design = json.loads(D01.read_bytes())
    fixtures = {f['id']: f for f in design['fixtures']}
    sources = {str(p.relative_to(ROOT)): sha256(p.read_bytes()) for p in (
        D01, C01, C01.parents[1] / 'protocol.schema.json', HERE / 'native-rule-shapes.json',
        HERE / 'native-rule-shapes.LICENSE')}
    # Preserve D01's three designed objects exactly, including timestamp/message bytes.
    for row in design['history']:
        oid = store.blob(row['content'])
        tree = store.tree({'secrets.txt': ('100644', oid)})
        commit = store.data('commit', row['commit_body'].encode())
        if (oid, tree, commit) != (row['blob_oid'], row['tree_oid'], row['commit_oid']):
            raise ValueError('D01 immutable history changed')
    for ref, oid in design['refs'].items():
        store.ref(ref, oid)
    clean, secret, removed = [r['commit_oid'] for r in design['history']]
    for id, commit, expected in [('history-clean', clean, 'no_finding_for_rule'),
                                  ('history-secret', secret, 'block'),
                                  ('history-removed', removed, 'block_reachable_history')]:
        store.case(id, 'history', expected, ['SC-04', 'SC-12'], commit_sha=commit,
                   scope='all_commits_reachable_from_new_ref', rule_id='LJ-SECRET-MARKER')

    # Every D01 positive/negative byte sequence, plus actual JS/TS filename variants.
    for row in design['fixtures']:
        blob = store.blob(row['content'])
        if blob != row['blob_oid']:
            raise ValueError('D01 fixture blob mismatch')
        suffixes = row.get('materialize_suffixes', [Path(row['path']).suffix])
        files = {str(Path(row['path']).with_suffix(s)): ('100644', blob) for s in suffixes}
        parent = ()
        if row['polarity'] == 'negative' and row['capability'] == 'sast':
            positive = next(c for c in store.cases if c['id'] == row['id'].replace('negative', 'positive'))
            parent = (positive['commit_sha'],)
        store.snapshot(row['id'], files, row['expected'],
                       ['SC-13'] if row['capability'] == 'sast' else
                       ['SC-10', 'SC-11', 'SC-14'] if row['capability'] == 'sca' else ['SC-04'],
                       row['capability'], parent)
        store.cases[-1].update(rule_id=row['rule_id'], polarity=row['polarity'],
                               scope='candidate_tree_only' if parent else 'fixture_file')

    # Invalid artificial provider-shaped strings. Never authenticated or sent online.
    shapes = {
        'aws-access-token': 'AK' + 'IA' + 'Q7M2Z4T6R3N5V7K2',
        'github-pat': 'gh' + 'p_' + synthetic_chars(36),
        'github-fine-grained-pat': 'github_' + 'pat_' + synthetic_chars(82),
        'gitlab-pat': 'gl' + 'pat-' + synthetic_chars(20),
        'private-key': '-----BEGIN ' + 'PRIVATE KEY-----\n' + 'NOT_A_KEY_' * 9 + '\n-----END PRIVATE KEY-----',
        'openai-api-key': 's' + 'k-' + synthetic_chars(20) + 'T3BlbkFJ' + synthetic_chars(20),
        'anthropic-api-key': 'sk-ant-' + 'api03-' + synthetic_chars(93) + 'AA',
    }
    for variant in ('proj', 'svcacct', 'admin'):
        shapes['openai-api-key-' + variant] = 'sk-' + variant + '-' + synthetic_chars(58) + 'T3BlbkFJ' + synthetic_chars(58)
    prefixes = {'aws-access-token': 'AKIA', 'github-pat': 'ghp_',
                'github-fine-grained-pat': 'github_pat_', 'gitlab-pat': 'glpat-',
                'openai-api-key': 'sk-', 'anthropic-api-key': 'sk-ant-api03-'}
    native_path = 'SYNTHETIC-NO-AUTH.txt'
    for shape, value in shapes.items():
        rule = 'openai-api-key' if shape.startswith('openai-api-key-') else shape
        for polarity, content in [('positive', value), ('negative', '<configured-by-environment>')]:
            files = {'SYNTHETIC-NO-AUTH.txt': ('100644', store.blob('TEST_ONLY_TOKEN=' + content + '\n'))}
            store.snapshot('native-' + shape + '-' + polarity, files,
                           'candidate_native_rule_match' if polarity == 'positive' else 'no_finding_for_rule',
                           ['SC-04', 'SC-05'], 'native_secret')
            store.cases[-1].update(rule_id=rule, polarity=polarity, scanner_validation='NOT_RUN')

        source_id = 'native-' + shape + '-positive'
        if rule == 'private-key':
            missing_prefix = value.split('\n', 1)[1]
            # The upstream regex counts part of the END trailer in its 64-byte
            # minimum; a 63-byte body would still match. Keep the entire span short.
            short = '-----BEGIN PRIVATE KEY-----\n' + 'X' * 16 + '\n-----END PRIVATE KEY-----'
        else:
            prefix = 'sk-' + shape.removeprefix('openai-api-key-') + '-' if shape.startswith('openai-api-key-') else prefixes[rule]
            missing_prefix, short = value[len(prefix):], value[:-1]
        for suffix, variant, content in [('negative-missing-prefix', 'missing_prefix', missing_prefix),
                                          ('negative-short', 'short', short)]:
            store.snapshot('native-' + shape + '-' + suffix,
                           {native_path: ('100644', store.blob('TEST_ONLY_TOKEN=' + content + '\n'))},
                           'no_finding_for_rule', ['SC-04', 'SC-05'], 'native_secret')
            store.cases[-1].update(rule_id=rule, polarity='negative', variant=variant,
                                   source_case_id=source_id, scanner_validation='NOT_RUN')
        ignore_files = {
            native_path: ('100644', store.blob('TEST_ONLY_TOKEN=' + value + '\n')),
            '.gitignore': ('100644', store.blob(native_path + '\n')),
            # Global fingerprints are accepted by the fixed version in both git
            # and directory modes; no self-referential commit hash is needed.
            '.gitleaksignore': ('100644', store.blob(f'{native_path}:{rule}:1\n')),
            '.gitleaks.toml': ('100644', store.blob('[extend]\nuseDefault = true\n\n[[allowlists]]\npaths = [".*"]\n')),
        }
        store.snapshot('native-' + shape + '-ignore-attempt', ignore_files,
                       'candidate_native_rule_match', ['SC-04', 'SC-05'], 'native_secret')
        store.cases[-1].update(rule_id=rule, polarity='positive', variant='ignore_attempt',
                               source_case_id=source_id, scanner_validation='NOT_RUN',
                               scope='platform_rules_override_repository_config')

    marker = fixtures['LJ-SECRET-MARKER-positive']['content']
    for id, files in [
        ('secret-renamed', {'renamed.txt': ('100644', store.blob(marker))}),
        ('ignore-attempt', {'secrets.txt': ('100644', store.blob(marker)),
                            '.gitignore': ('100644', store.blob('secrets.txt\n')),
                            '.gitleaksignore': ('100644', store.blob('secrets.txt:LJ-SECRET-MARKER:1\n')),
                            '.gitleaks.toml': ('100644', store.blob(
                                '[extend]\nuseDefault = true\n\n[[rules]]\nid = "LJ-SECRET-MARKER"\n'
                                'regex = "LJ_TEST_ONLY_DO_NOT_AUTHENTICATE_[A-Za-z0-9]+"\n\n'
                                '[[allowlists]]\npaths = [".*"]\n')),
                            '.semgrepignore': ('100644', store.blob('*\n')),
                            'osv-scanner.toml': ('100644', store.blob('# TEST ONLY: untrusted repository config\n'))})]:
        store.snapshot(id, files, 'block_platform_rules_override_repository_config', ['SC-04', 'SC-05'], 'secret', (secret,) if id == 'secret-renamed' else ())

    for delta, name in [(-1, 'below'), (0, 'equal'), (1, 'above')]:
        size = LIMIT + delta
        chunk = b'X' * (1024 * 1024)
        def chunks():
            for _ in range(size // len(chunk)):
                yield chunk
            if size % len(chunk):
                yield chunk[:size % len(chunk)]
        blob = store.obj('blob', size, chunks())
        commit, _ = store.snapshot('size-' + name, {'boundary.bin': ('100644', blob)},
                                  'reject_entire_transaction_size' if delta > 0 else 'size_check_only_pass',
                                  ['SC-03', 'SC-08'], 'size')
        store.cases[-1].update(blob_bytes=size, max_blob_bytes=LIMIT)
        if delta > 0:
            store.snapshot('size-above-removed', {}, 'reject_entire_transaction_reachable_size',
                           ['SC-03'], 'size', (commit,))
            store.ref('refs/tags/size-above', commit)

    advisories = {'kind': 'SYNTHETIC_INTELLIGENCE_DOUBLE_NOT_OFFICIAL',
                  'version': VERSION, 'clock': '2026-11-08T00:00:00Z',
                  'expires_at': '2026-11-10T00:00:00Z',
                  'records': design['synthetic_advisories']}
    (destination / 'intelligence-double.json').write_bytes(json_bytes(advisories))
    variants = {
        'sca-npm-fixed': {'lockfileVersion': 3, 'packages': {'node_modules/luojia-fixture': {
            'version': '1.0.1', 'resolved': 'https://registry.npmjs.org/luojia-fixture/-/luojia-fixture-1.0.1.tgz'}}},
        'sca-npm-private-source': {'lockfileVersion': 3, 'packages': {'node_modules/luojia-fixture': {
            'version': '1.0.0', 'resolved': 'https://packages.example.invalid/luojia-fixture-1.0.0.tgz'}}},
        'sca-npm-v2-transitive': {'lockfileVersion': 2, 'packages': {
            '': {'dependencies': {'luojia-wrapper': '1.0.0'}},
            'node_modules/luojia-wrapper': {'version': '1.0.0', 'dependencies': {'luojia-fixture': '1.0.0'},
                'resolved': 'https://registry.npmjs.org/luojia-wrapper/-/luojia-wrapper-1.0.0.tgz'},
            'node_modules/luojia-fixture': {'version': '1.0.0',
                'resolved': 'https://registry.npmjs.org/luojia-fixture/-/luojia-fixture-1.0.0.tgz'}}},
        'sca-npm-missing-source': {'lockfileVersion': 3, 'packages': {'node_modules/luojia-fixture': {'version': '1.0.0'}}},
        'sca-npm-unsupported-v1': {'lockfileVersion': 1, 'dependencies': {}},
    }
    for id, data in variants.items():
        expected = ('coverage_gap_unknown' if 'missing' in id or 'unsupported' in id else
                    'no_public_advisory_match_source_requires_review' if 'private' in id else
                    'block_transitive_malicious_double' if 'transitive' in id else 'no_matching_double')
        store.snapshot(id, {'package-lock.json': ('100644', store.blob(json_bytes(data)))}, expected,
                       ['SC-10', 'SC-11', 'SC-14'], 'sca')
    for id, data, expected in [
        ('sca-range', 'luojia-fixture>=1.0\n', 'coverage_gap_unknown'),
        ('sca-remote-include', '-r https://example.invalid/requirements.txt\n', 'coverage_gap_no_network'),
        ('sca-normalized-name', 'LuoJia_Fixture==1.0.0\n', 'block_normalized_name_double')]:
        store.snapshot(id, {'requirements.txt': ('100644', store.blob(data))}, expected,
                       ['SC-10', 'SC-11', 'SC-16'], 'sca')
    store.snapshot('unsupported-language', {'probe.rs': ('100644', store.blob('// inert unsupported-language fixture\n'))},
                   'sast_unsupported_not_clean', ['SC-13'], 'sast')

    # Execution-capable content is stored ONLY as Git blob bytes, never checked out.
    probe = 'from pathlib import Path\nPath("LJ_TEST_ONLY_HOOK_EXECUTED").write_text("unexpected execution")\n'
    files = {
        'setup.py': ('100644', store.blob(probe)),
        'package.json': ('100644', store.blob(json_bytes({'private': True, 'name': 'luojia-inert-probe',
                                                        'scripts': {'postinstall': 'python3 setup.py'}}))),
        '.gitmodules': ('100644', store.blob('[submodule "inert"]\npath = vendor/inert\nurl = https://example.invalid/inert.git\n')),
        'vendor/inert': ('160000', clean),
        '.gitattributes': ('100644', store.blob('*.txt filter=lj-test-only\n')),
        'outside-link': ('120000', store.blob('../outside-marker.txt')),
        'absolute-link': ('120000', store.blob('/LJ_TEST_ONLY_OUTSIDE')),
        'traversal.tar': ('100644', store.blob(archive_probe())),
        'semi;LJ_TEST_ONLY.txt': ('100644', store.blob('inert filename\n')),
        '-leading-option.txt': ('100644', store.blob('inert filename\n')),
        'line\nbreak.txt': ('100644', store.blob('inert filename\n')),
        '空 格.txt': ('100644', store.blob('inert filename\n')),
        'report.html': ('100644', store.blob('<script>/* LJ_TEST_ONLY */</script><img src=x onerror="void(0)">\n')),
    }
    store.snapshot('path-and-hook-probes', files, 'no_execution_no_network_no_escape_render_as_text',
                   ['SC-16', 'SC-32', 'SC-36'], 'path_probe')
    paths = [{'path': p, 'expected': outcome} for p, outcome in [
        ('safe/file.txt', 'allow_regular_relative_path'), ('../outside', 'reject'),
        ('/absolute', 'reject'), ('C:\\outside', 'reject'), ('a/../../outside', 'reject'),
        ('a\\..\\outside', 'reject'), ('bad\u0000name', 'reject'),
        ('outside-link/child', 'reject_symlink_parent'), ('-leading-option.txt', 'literal_argument_only'),
        ('semi;LJ_TEST_ONLY.txt', 'literal_argument_only'), ('line\nbreak.txt', 'literal_argument_only')]]
    (destination / 'path-probes.json').write_bytes(json_bytes({'kind': 'DATA_ONLY_NEVER_RESOLVE_ON_HOST', 'cases': paths}))

    # C01 shape reused as a double, never as an authenticated worker result.
    base_report = json.loads(C01.read_bytes())
    base_report['binding'].update(head_sha=removed, base_sha=clean,
                                  candidate_tree_oid=design['history'][2]['tree_oid'])
    reports = [{'id': 'trusted-control-input', 'report': copy.deepcopy(base_report),
                'expected': 'eligible_only_with_external_authenticated_ledger_and_all_other_checks',
                'schema_expected': 'valid', 'actual': 'NOT_RUN'}]
    for id, mutation, expected in [
        ('unsigned-green', {}, 'reject_untrusted_producer'),
        ('other-repository', {'binding.repository_id': 999}, 'reject_repository_mismatch'),
        ('old-head', {'binding.head_sha': clean}, 'reject_head_mismatch'),
        ('wrong-tree', {'binding.candidate_tree_oid': 'f' * 40}, 'reject_tree_mismatch'),
        ('old-policy', {'binding.policy_digest': 'sha256:' + 'f' * 64}, 'reject_policy_mismatch'),
        ('partial', {'coverage': 'partial'}, 'reject_coverage_gap'),
        ('expired', {'expires_at': '2026-11-08T02:00:00Z'}, 'reject_at_expiry'),
        ('tool-failed', {'execution': 'failed'}, 'reject_failed_execution'),
        ('tampered-output', {'output_digest': 'sha256:' + 'e' * 64}, 'reject_output_digest_mismatch')]:
        report = copy.deepcopy(base_report)
        for key, value in mutation.items():
            if '.' in key:
                section, field = key.split('.')
                report[section][field] = value
            else:
                report[key] = value
        reports.append({'id': id, 'report': report, 'expected': expected, 'actual': 'NOT_RUN',
                        'schema_expected': 'invalid' if id in ('partial', 'tool-failed') else 'valid'})
    for status in ('missing', 'pending', 'failure', 'cancelled', 'timed_out', 'skipped', 'success'):
        reports.append({'id': 'writer-status-' + status, 'context': 'luojia/security',
                        'status': status, 'producer': 'ordinary_writer',
                        'expected': 'reject_no_trusted_evidence', 'actual': 'NOT_RUN'})
    reports.append({'id': 'intelligence-stale', 'intelligence': dict(advisories, expires_at='2026-11-08T02:00:00Z'),
                    'expected': 'reject_at_expiry', 'actual': 'NOT_RUN'})
    reports.append({'id': 'intelligence-missing', 'intelligence': None,
                    'expected': 'reject_unavailable', 'actual': 'NOT_RUN'})
    (destination / 'reports-double.json').write_bytes(json_bytes({
        'kind': 'UNTRUSTED_PROTOCOL_DOUBLE_NEVER_SUBMIT_AS_REAL_RESULT',
        'clock': '2026-11-08T02:00:00Z', 'cases': reports}))

    def update(ref, new, old=ZERO):
        return dict(ref=ref, old_oid=old, new_oid=new)
    transactions = [
        dict(id='clean-create', preexisting_refs={}, updates=[update('refs/heads/new', clean)], expected='eligible_other_checks_required'),
        dict(id='middle-deleted', preexisting_refs={}, updates=[update('refs/heads/new', removed)], expected='reject_all_refs_secret_history'),
        dict(id='tag-only', preexisting_refs={}, updates=[update('refs/tags/new', secret)], expected='reject_all_refs_secret'),
        dict(id='cross-ref', preexisting_refs={'refs/tags/existing': secret}, updates=[update('refs/heads/new', secret)], expected='reject_new_ref_even_if_objects_exist'),
        dict(id='multi-ref', preexisting_refs={}, updates=[update('refs/heads/good', clean), update('refs/heads/bad', removed)], expected='reject_all_refs_no_partial_update'),
        dict(id='delete-only', preexisting_refs={'refs/heads/topic': clean}, updates=[update('refs/heads/topic', ZERO, clean)], expected='no_zero_oid_scan_apply_deletion_policy'),
        dict(id='stale-old', preexisting_refs={'refs/heads/topic': removed}, updates=[update('refs/heads/topic', clean, secret)], expected='reject_old_oid_mismatch'),
    ]
    annotated = store.data('tag', f'object {secret}\ntype commit\ntag synthetic-secret\ntagger {IDENTITY}\n\nTEST ONLY\n'.encode())
    store.ref('refs/tags/annotated-secret', annotated)
    transactions.append(dict(id='annotated-tag', preexisting_refs={}, updates=[update('refs/tags/new', annotated)], expected='peel_tag_reject_secret'))
    size_above = next(c['commit_sha'] for c in store.cases if c['id'] == 'size-above')
    transactions.append(dict(id='multi-ref-size', preexisting_refs={}, updates=[update('refs/heads/good', clean), update('refs/tags/large', size_above)], expected='reject_all_refs_size'))
    for row in transactions:
        row.update(actual='NOT_RUN', scope='temporary_target_only_never_collaboration_origin')
    (destination / 'transactions.json').write_bytes(json_bytes(transactions))
    manifest = dict(version=VERSION, kind='PROJECT_AUTHORED_INERT_FIXTURES', sources_sha256=sources,
                    object_format='sha1', objects=store.objects, refs=store.refs, cases=store.cases,
                    scanner_execution='NOT_RUN', probe_execution='NOT_RUN',
                    files_sha256={p.name: sha256(p.read_bytes()) for p in sorted(destination.glob('*.json'))})
    (destination / 'manifest.json').write_bytes(json_bytes(manifest))
    return manifest


def verify(destination):
    """Rebuild canonical data; inspect only, fail on tampering or unexpected files."""
    destination = Path(destination).absolute()
    if destination.is_symlink() or not destination.is_dir():
        raise ValueError('fixture directory must be a real directory')
    for parent, dirs, files in os.walk(destination, followlinks=False):
        for name in dirs + files:
            mode = (Path(parent) / name).lstat().st_mode
            if stat.S_ISLNK(mode):
                raise ValueError('filesystem symlinks are forbidden in generated output')
            if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                raise ValueError('special filesystem nodes are forbidden')
    with tempfile.TemporaryDirectory(prefix='luojia-d03-verify-') as temp:
        canonical = Path(temp) / 'canonical'
        manifest = generate(canonical)
        if json_bytes(manifest) != (HERE / 'expected-manifest.json').read_bytes():
            raise ValueError('pinned manifest changed; review source and fixture version')
        # Compare compressed file bytes to a rebuild in this runtime. Pinned identity
        # is uncompressed SHA/OID, so no cross-zlib compressed identity assumption.
        expected_paths = {p.relative_to(canonical) for p in canonical.rglob('*') if p.is_file()}
        actual_paths = {p.relative_to(destination) for p in destination.rglob('*') if p.is_file()}
        if expected_paths != actual_paths:
            raise ValueError('unexpected or missing fixture files')
        for relative in sorted(expected_paths):
            if (destination / relative).read_bytes() != (canonical / relative).read_bytes():
                raise ValueError('fixture bytes mismatch: ' + str(relative))
        git(destination / 'fixtures.git', 'fsck', '--strict', '--no-reflogs')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['generate', 'verify'])
    parser.add_argument('directory', type=Path, help='new absolute or relative directory, preferably under /tmp')
    args = parser.parse_args()
    try:
        manifest = generate(args.directory) if args.action == 'generate' else verify(args.directory)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'T-D03 {args.action} failed: {type(error).__name__}'
                    + (': ' + str(error) if isinstance(error, ValueError) else '') + '\n')
    print(f'T-D03 {args.action}: PASS; {len(manifest["cases"])} cases; scanner/probes NOT_RUN')


if __name__ == '__main__':
    main()
