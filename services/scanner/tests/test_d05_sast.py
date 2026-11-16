from copy import deepcopy
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from luojia_scanner.objects import Rejected
from luojia_scanner.supply.common import digest, sha
from luojia_scanner.supply.input import tree
from luojia_scanner.supply.sast import scan, Semgrep
from supply_helpers import make_tree, SastDouble


class SastTests(unittest.TestCase):
    def test_seven_normalized_rules_no_raw_source_or_messages(self):
        for suffix, rules in (('.py', ('LJ-PY-SQL', 'LJ-PY-SHELL', 'LJ-PY-PATH')),
                              ('.js', ('LJ-JS-SQL', 'LJ-JS-SHELL', 'LJ-JS-XSS', 'LJ-JS-PATH')),
                              ('.jsx', ('LJ-JS-XSS',)), ('.ts', ('LJ-JS-XSS',)), ('.tsx', ('LJ-JS-XSS',))):
            for rule in rules:
                files = tree(make_tree({'semi;$(data)' + suffix: 'inert\n'}))
                engine = SastDouble([rule])
                result = scan(files, engine)
                self.assertEqual(result['verdict'], 'block')
                self.assertNotIn('DO_NOT_ECHO_RAW_SOURCE', str(result))
                self.assertNotIn('UNTRUSTED', str(result))
                self.assertEqual(result['findings'][0]['rule_id'], rule)
                self.assertNotIn('semi', list(engine.calls[0])[0])

    def test_missing_skipped_error_unknown_rule_path_line_fail_closed(self):
        mutations = [lambda r: r['paths'].update(scanned=[]), lambda r: r['paths'].update(skipped=[{'path': '0000.py'}]),
                     lambda r: r.update(errors=[{'message': 'do-not-echo'}]), lambda r: r['results'][0].update(check_id='FAKE'),
                     lambda r: r['results'][0].update(path='../outside'), lambda r: r['results'][0]['start'].update(line=0),
                     lambda r: r.update(version='0.0'), lambda r: r['results'].append(deepcopy(r['results'][0]))]
        for mutate in mutations:
            with self.subTest(mutate=mutate), self.assertRaises(Rejected):
                scan(tree(make_tree({'source.py': 'inert\n'})), SastDouble(['LJ-PY-SQL'], mutate))

    def test_unsupported_language_not_clean(self):
        for filename in ('main.rs', 'source', 'view.html', 'bundle.zip', 'code.c'):
            with self.assertRaisesRegex(Rejected, 'UNSUPPORTED_LANGUAGE'):
                scan(tree(make_tree({filename: 'inert'})), SastDouble())

    def test_empty_applicability_does_not_call_real_tool(self):
        engine = SastDouble()
        result = scan(tree(make_tree({'README.md': 'inert'})), engine)
        self.assertEqual(engine.calls, [])
        self.assertEqual(result['reason'], 'complete_tree_has_no_supported_source')

    def test_repo_ignore_and_config_are_never_tool_inputs(self):
        engine = SastDouble(['LJ-PY-SHELL'])
        files = tree(make_tree({'source.py': 'inert # nosemgrep\n', '.semgrepignore': '*', 'rules.yml': 'rules: []'}))
        scan(files, engine)
        self.assertEqual(set(engine.calls[0]), {'0002.py'})

    def test_language_rule_mismatch_rejected(self):
        with self.assertRaises(Rejected):
            scan(tree(make_tree({'source.py': 'inert'})), SastDouble(['LJ-JS-SQL']))

    def test_wrong_tool_manifest_cannot_run(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'installed-files.json').write_text('{}')
            tool = Semgrep(root, manifest_pin='0' * 64)
            with patch('subprocess.Popen', side_effect=AssertionError('must not run')):
                with self.assertRaisesRegex(Rejected, 'TOOL_INTEGRITY'): tool.verify()

    def test_tool_manifest_hash_streams_large_binary(self):
        from luojia_scanner.supply.common import sha_file
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); binary = root / 'binary'
            binary.write_bytes(b'x' * (2 * 1024 * 1024))
            manifest = {'semgrep_version': '1.184.0', 'files': {'binary': sha_file(binary)}}
            import json
            raw = json.dumps(manifest).encode(); (root / 'installed-files.json').write_bytes(raw)
            original = Path.read_bytes
            def bounded(path):
                if path == binary: raise AssertionError('must stream large tool bytes')
                return original(path)
            with patch.object(Path, 'read_bytes', bounded):
                Semgrep(root, manifest_pin=sha(raw)).verify()

    def test_pinned_supported_entrypoint_native_without_module_fallback(self):
        args = Semgrep('/opt/tools', manifest_pin='0' * 64).command({'0000.py': None})
        self.assertEqual(args[:2], ['/opt/tools/bin/python', '-I'])
        self.assertTrue(args[2].endswith('semgrep/console_scripts/entrypoint.py'))
        self.assertIn('--experimental', args)
        self.assertNotIn('-m', args)
        self.assertEqual(args[-1], '0000.py')
