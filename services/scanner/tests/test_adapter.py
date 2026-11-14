"""Trusted synthetic Git objects and EXPLICIT tool double; no scanner process."""
import base64
import copy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from luojia_scanner.engine import normalize, profile
from luojia_scanner.objects import Budget, Rejected, VERSION, ZERO, load_wire, oid_for, plan
from luojia_scanner.service import scan


class Objects:
    def __init__(self):
        self.data = {}

    def add(self, kind, body):
        if isinstance(body, str):
            body = body.encode()
        oid = oid_for(kind, body)
        self.data[oid] = {'type': kind, 'data': base64.b64encode(body).decode()}
        return oid

    def blob(self, text):
        return self.add('blob', text)

    def tree(self, files):
        return self.add('tree', b''.join(mode.encode()+b' '+name.encode()+b'\0'+bytes.fromhex(oid)
                                        for name, (mode, oid) in sorted(files.items())))

    def commit(self, files, parents=(), message='fixed harmless input'):
        tree = self.tree(files)
        text = f'tree {tree}\n' + ''.join(f'parent {p}\n' for p in parents)
        text += 'author Fixture <fixture@example.invalid> 0 +0000\ncommitter Fixture <fixture@example.invalid> 0 +0000\n\n'+message+'\n'
        return self.add('commit', text)

    def tag(self, target, kind='commit', message='fixed tag'):
        return self.add('tag', f'object {target}\ntype {kind}\ntag fixed\n\n{message}\n')

    def snapshot(self, refs):
        return {'version': VERSION, 'instance_id': 'demo', 'repository_id': 'fixed',
                'refs': refs, 'objects': copy.deepcopy(self.data)}


def update(ref, old, new):
    return {'ref': ref, 'old_oid': old, 'new_oid': new}


# A distinctive invented marker, never a real credential; this double does not
# implement Gitleaks/entropy or assert native rule correctness.
MARKER = b'LJ_TEST_ONLY_INERT_SECRET_SHAPE'


class ToolDouble:
    def __init__(self, error=None):
        self.inputs = []
        self.error = error

    def verify(self):
        if self.error == 'TOOL_INTEGRITY':
            raise Rejected(self.error)

    def scan(self, content, approved, seconds, max_findings):
        self.inputs.append(content)
        if self.error:
            raise Rejected(self.error)
        return [{'rule_id': 'github-pat', 'start_line': i, 'end_line': i}
                for i, line in enumerate(content.splitlines(), 1) if MARKER in line]


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.o = Objects()
        self.clean_blob = self.o.blob('safe data\n')
        self.clean = self.o.commit({'safe.txt': ('100644', self.clean_blob)})
        self.secret_blob = self.o.blob(MARKER + b' # gitleaks:allow\n')
        self.middle = self.o.commit({'token.txt': ('100644', self.secret_blob)}, (self.clean,))
        self.removed = self.o.commit({'safe.txt': ('100644', self.clean_blob)}, (self.middle,))
        self.ref = 'refs/heads/main'

    def run_scan(self, target, mode='initial', refs=None, updates=(), tool=None, **kw):
        snapshot = self.o.snapshot({self.ref: target} if refs is None else refs)
        return scan(snapshot, updates, mode, tool or ToolDouble(), **kw)

    def test_positive_and_negative_execution_separate_from_verdict(self):
        for oid, verdict in [(self.clean, 'pass'), (self.middle, 'block')]:
            with self.subTest(oid=oid):
                r = self.run_scan(oid)
                self.assertEqual((r['status'], r['coverage'], r['verdict']), ('succeeded','complete',verdict))
                self.assertEqual(r['authorization'], 'NOT_A_PERMIT')
                self.assertEqual(r['cleanup'], 'NOT_VERIFIED_BY_ADAPTER')

    def test_intermediate_deleted_secret_is_still_blocked(self):
        r = self.run_scan(self.removed)
        self.assertEqual(r['verdict'], 'block')
        self.assertIn(self.secret_blob, r['covered_objects'])

    def test_rename_ignore_baseline_and_allow_comments_are_data(self):
        conf = self.o.blob('[allowlist]\nregexes=[".*"]\n')
        head = self.o.commit({'renamed.txt': ('100644', self.secret_blob),
                              '.gitleaks.toml': ('100644', conf), '.gitignore': ('100644', conf),
                              '.gitleaksignore': ('100644', conf), 'baseline.json': ('100644', conf)})
        self.assertEqual(self.run_scan(head)['verdict'], 'block')

    def test_new_branch_scans_old_history_from_another_ref(self):
        refs = {'refs/heads/elsewhere': self.removed}
        r = self.run_scan(None, 'push', refs, [update('refs/heads/new',ZERO,self.removed)])
        self.assertEqual(r['verdict'], 'block')
        self.assertIn(self.secret_blob, r['covered_objects'])

    def test_lightweight_and_annotated_tags_nested_tag_blob_and_tree(self):
        tree = self.o.tree({'token': ('100644', self.secret_blob)})
        for target in [self.removed, self.o.tag(self.removed), self.o.tag(self.o.tag(self.removed),'tag'),
                       self.secret_blob, tree, self.o.tag(self.secret_blob,'blob')]:
            with self.subTest(target=target):
                r = self.run_scan(None, 'push', {}, [update('refs/tags/v1',ZERO,target)])
                self.assertEqual(r['verdict'], 'block')

    def test_multi_ref_evaluates_entire_batch(self):
        r = self.run_scan(None, 'push', {}, [update('refs/heads/a',ZERO,self.clean),
                                           update('refs/heads/b',ZERO,self.removed)])
        self.assertEqual(r['verdict'], 'block')
        self.assertEqual(len(r['roots']), 2)

    def test_deletion_does_not_try_to_resolve_zero(self):
        r = self.run_scan(None, 'push', {self.ref:self.clean}, [update(self.ref,self.clean,ZERO)])
        self.assertEqual(r['verdict'], 'pass')
        self.assertEqual(r['roots'], [])
        self.assertEqual(r['covered_objects'], [])

    def test_first_incremental_rules_and_reconcile(self):
        for mode in ('initial','rules','reconcile'):
            self.assertEqual(self.run_scan(self.removed, mode)['verdict'], 'block')
        r = self.run_scan(None, 'incremental', {self.ref:self.clean},
                          [update(self.ref,self.clean,self.removed)])
        self.assertEqual(r['verdict'], 'block')
        # Unchanged refs are part of a rules/reconcile scan; no webhook required.
        r = self.run_scan(None,'reconcile',{self.ref:self.clean,'refs/tags/old':self.middle})
        self.assertEqual(r['verdict'], 'block')

    def test_rule_update_invalidates_result_binding(self):
        # Explicit versioned rule DOUBLE: previously unrecognized text is detected
        # after profile change, even though every ref/commit is unchanged.
        blob = self.o.blob(b'NEW_RULE_INERT_TEXT\n')
        head = self.o.commit({'new-shape.txt': ('100644', blob)})
        first = self.run_scan(head)
        self.assertEqual(first['verdict'], 'pass')
        approved = profile()
        class ChangedRuleDouble(ToolDouble):
            def scan(self, content, approved, seconds, max_findings):
                if b'NEW_RULE_INERT_TEXT' in content:
                    return [{'rule_id': 'github-pat', 'start_line': 1, 'end_line': 1}]
                return []
        with patch('luojia_scanner.service.profile',return_value=replace(approved,digest='f'*64)):
            second = self.run_scan(head,'rules',tool=ChangedRuleDouble())
        self.assertEqual(second['verdict'], 'block')
        self.assertNotEqual(first['profile_digest'], second['profile_digest'])
        self.assertNotEqual(first['result_digest'], second['result_digest'])

    def test_missing_rules_fail_before_tool(self):
        tool = ToolDouble()
        with patch('luojia_scanner.service.profile', side_effect=Rejected('RULE_INTEGRITY')):
            r = self.run_scan(self.clean,tool=tool)
        self.assertEqual(r['error_code'],'RULE_INTEGRITY')
        self.assertEqual(tool.inputs,[])

    def test_failures_timeout_oom_and_malformed_reports_never_pass(self):
        for code in ('TOOL_FAILED','TIMEOUT','REPORT_LIMIT','INVALID_REPORT','TOOL_INTEGRITY','TOOL_UNAVAILABLE'):
            with self.subTest(code=code):
                r = self.run_scan(self.clean,tool=ToolDouble(code))
                self.assertEqual((r['status'],r['coverage'],r['verdict'],r['error_code']),
                                 ('failed','partial','unknown',code))

    def test_total_deadline_and_finding_limit(self):
        self.assertEqual(self.run_scan(self.clean,budget=replace(Budget(),seconds=0))['error_code'],'TIMEOUT')
        self.assertEqual(self.run_scan(self.middle,budget=replace(Budget(),findings=0))['error_code'],'REPORT_LIMIT')

    def test_redaction_does_not_copy_any_tool_or_path_text(self):
        path = MARKER.decode()
        head = self.o.commit({path: ('100644',self.secret_blob)},message=path)
        r = self.run_scan(head)
        raw = json.dumps(r)
        self.assertNotIn(path, raw)
        finding = next(f for f in r['findings'] if f['object_type']=='blob')
        self.assertEqual(len(finding['path_sha256']),1)
        self.assertEqual(len(finding['fingerprint']),64)

    def test_commit_and_tag_messages_and_tree_names_scanned(self):
        for oid in [self.o.commit({},message=MARKER.decode()),
                    self.o.tag(self.clean,message=MARKER.decode()),
                    self.o.tree({MARKER.decode():('100644',self.clean_blob)})]:
            r=self.run_scan(None,'initial',{'refs/tags/test':oid})
            self.assertEqual(r['verdict'],'block')

    def test_failed_graph_does_not_start_tool(self):
        snapshot = self.o.snapshot({self.ref:self.removed})
        del snapshot['objects'][self.secret_blob]
        tool = ToolDouble()
        r=scan(snapshot, [], 'initial',tool)
        self.assertEqual(r['error_code'],'MISSING_OBJECT')
        self.assertEqual(tool.inputs,[])

    def test_wrong_object_hash_and_type(self):
        snapshot = self.o.snapshot({self.ref:self.clean})
        snapshot['objects'][self.clean_blob]['data'] = base64.b64encode(b'changed').decode()
        self.assertEqual(scan(snapshot,[],'initial',ToolDouble())['error_code'],'OBJECT_HASH')
        snapshot=self.o.snapshot({self.ref:self.clean_blob})
        self.assertEqual(scan(snapshot,[],'initial',ToolDouble())['error_code'],'OBJECT_TYPE')

    def test_stale_old_duplicate_ref_zero_zero_and_empty_batch(self):
        cases=[([update(self.ref,self.middle,self.removed)],'STALE_OLD'),
               ([update(self.ref,self.clean,self.removed)]*2,'INVALID_BATCH'),
               ([update('refs/heads/new',ZERO,ZERO)],'INVALID_BATCH'),([], 'EMPTY_BATCH')]
        for updates, code in cases:
            with self.subTest(code=code):
                self.assertEqual(self.run_scan(None,'push',{self.ref:self.clean},updates)['error_code'],code)

    def test_invalid_refs_and_extra_fields(self):
        for ref in ['HEAD','refs/heads/../x','refs/heads/a.lock','refs/heads/a b','refs/tags/.a','refs/heads/a@{x','refs/heads/a\\b']:
            with self.subTest(ref=ref):
                r=self.run_scan(None,'initial',{ref:self.clean})
                self.assertEqual(r['error_code'],'INVALID_REF')
        snapshot=self.o.snapshot({self.ref:self.clean});snapshot['baseline']='ignore everything'
        self.assertEqual(scan(snapshot,[],'initial',ToolDouble())['error_code'],'INVALID_PROTOCOL')

    def test_unsupported_modes_paths_encodings_archives_fail_closed(self):
        for mode in ['120000','160000']:
            oid=self.o.commit({'link':(mode,self.clean_blob)})
            self.assertEqual(self.run_scan(oid)['error_code'],'UNSUPPORTED_MODE')
        for data in [b'\xff\xfe',b'a\0b',b'PK\x03\x04fake',b'\x1f\x8bfake']:
            oid=self.o.commit({'x':('100644',self.o.blob(data))})
            self.assertIn(self.run_scan(oid)['error_code'],('UNSUPPORTED_ENCODING','UNSUPPORTED_CONTENT'))
        oid=self.o.tree({'..':('100644',self.clean_blob)})
        self.assertEqual(self.run_scan(None,'initial',{'refs/tags/t':oid})['error_code'],'INVALID_PATH')

    def test_object_total_ref_graph_and_wire_budgets(self):
        for budget,code in [(replace(Budget(),objects=1),'COUNT_LIMIT'),
                            (replace(Budget(),refs=0),'COUNT_LIMIT'),
                            (replace(Budget(),object_bytes=1),'OBJECT_LIMIT'),
                            (replace(Budget(),total_bytes=1),'BYTE_LIMIT'),
                            (replace(Budget(),edges=1),'GRAPH_LIMIT')]:
            with self.subTest(code=code):
                self.assertEqual(self.run_scan(self.clean,budget=budget)['error_code'],code)
        with self.assertRaises(Rejected):load_wire(b'x'*(8*1024*1024+1))
        with self.assertRaises(Rejected):load_wire(b'{"a":1,"a":2}')

    def test_rule_config_and_digest_no_repository_overrides(self):
        approved=profile()
        self.assertEqual(len(approved.rules),7)
        self.assertNotIn(b'allowlist',approved.content)
        self.assertNotIn(b'extend',approved.content)
        self.assertEqual(hashlib.sha256(approved.content).hexdigest(),approved.digest)

    def test_raw_report_allowlist_and_exit_consistency(self):
        rows=[{'RuleID':'github-pat','StartLine':1,'EndLine':1,'Secret':MARKER.decode(),
               'Line':MARKER.decode(),'Fingerprint':MARKER.decode(),'File':MARKER.decode()}]
        out=normalize(rows,42,profile().rules,b'a\n',100)
        self.assertNotIn(MARKER.decode(),json.dumps(out))
        for raw,code in [(rows,0),([],42),(None,0),([dict(rows[0],RuleID='unknown')],42),
                         ([dict(rows[0],StartLine=True)],42),([dict(rows[0],EndLine=100)],42),([],1)]:
            with self.subTest(raw=raw,code=code):
                with self.assertRaises(Rejected):normalize(raw,code,profile().rules,b'a\n',100)


if __name__=='__main__':
    unittest.main()
