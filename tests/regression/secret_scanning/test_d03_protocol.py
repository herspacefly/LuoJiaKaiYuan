"""D08 protocol regressions against fixed D03 data, NOT native Gitleaks tests."""
import base64
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'services/scanner'))
from luojia_scanner.objects import VERSION, plan
from luojia_scanner.service import scan

spec=importlib.util.spec_from_file_location('d03_generator',ROOT/'tests/fixtures/luojia_safe/generate.py')
d03=importlib.util.module_from_spec(spec)
spec.loader.exec_module(d03)


class RecordingDouble:
    def __init__(self):self.inputs=[]
    def verify(self):pass
    def scan(self,content,approved,seconds,max_findings):
        self.inputs.append(content)
        return []  # Transport-only; this is not a native rule result.


class D03ProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='luojia-d08-d03-')
        cls.addClassCleanup(cls.temp.cleanup)
        root=Path(cls.temp.name)/'fixed'
        cls.manifest=d03.generate(root)
        expected=json.loads((ROOT/'tests/fixtures/luojia_safe/expected-manifest.json').read_bytes())
        if cls.manifest!=expected:raise AssertionError('D03 fixed manifest drift')
        cls.objects={}
        for oid,row in cls.manifest['objects'].items():
            if row['bytes']>1024*1024:continue # Big-object cases aren't supplied to this small profile.
            raw=zlib.decompress((root/'fixtures.git/objects'/oid[:2]/oid[2:]).read_bytes())
            header,body=raw.split(b'\0',1)
            if d03.sha256(body)!=row['sha256']:raise AssertionError('D03 byte drift')
            cls.objects[oid]={'type':row['type'],'data':base64.b64encode(body).decode()}

    def snapshot(self,refs):
        return {'version':VERSION,'instance_id':'d03-fixed','repository_id':'d03-v1_1',
                'refs':refs,'objects':self.objects}

    def test_all_50_native_cases_reach_the_tool_unchanged(self):
        cases=[c for c in self.manifest['cases'] if c['category']=='native_secret']
        self.assertEqual(len(cases),50)
        for case in cases:
            with self.subTest(case=case['id']):
                snapshot=self.snapshot({case['ref']:case['commit_sha']})
                scope=plan(snapshot)
                covered={i.oid:i.body for i in scope.items}
                for row in case['files'].values():
                    self.assertIn(row['blob_oid'],covered)
                    self.assertEqual(d03.sha256(covered[row['blob_oid']]),
                                     self.manifest['objects'][row['blob_oid']]['sha256'])
                tool=RecordingDouble()
                report=scan(snapshot,[],'initial',tool)
                self.assertEqual(report['coverage'],'complete')
                for row in case['files'].values():
                    self.assertIn(covered[row['blob_oid']],tool.inputs)
                # Only transport coverage asserted. Native match/negative NOT_RUN.

    def test_original_marker_history_not_confused_with_native_profile(self):
        cases={c['id']:c for c in self.manifest['cases']}
        root=cases['history-removed']['commit_sha']
        scope=plan(self.snapshot({'refs/heads/history':root}))
        expected=['ee350fdff5b2ae4ce6d6ea7c194967ff1eb116cd',
                  'a358704a52045a0e55c9b0188b4409b987102ba5',
                  'b32bf3bf6789316112b13236833ca4340c32b822']
        self.assertTrue(set(expected)<=set(scope.covered_objects))
        self.assertTrue(any(b'LJ_TEST_ONLY_DO_NOT_AUTHENTICATE' in i.body for i in scope.items))
        # Production profile deliberately excludes LJ-SECRET-MARKER. No fake native PASS.

    def test_d03_path_and_hook_objects_fail_without_execution(self):
        case=next(c for c in self.manifest['cases'] if c['id']=='path-and-hook-probes')
        tool=RecordingDouble()
        report=scan(self.snapshot({case['ref']:case['commit_sha']}),[],'initial',tool)
        self.assertEqual(report['verdict'],'unknown')
        self.assertIn(report['error_code'],('UNSUPPORTED_MODE','INVALID_PATH','UNSUPPORTED_CONTENT'))
        self.assertEqual(tool.inputs,[])
        self.assertFalse(any(Path(self.temp.name).rglob('LJ_TEST_ONLY_HOOK_EXECUTED')))


if __name__=='__main__':unittest.main()
