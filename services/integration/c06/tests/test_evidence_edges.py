"""Reject missing evidence and mutable fixture inputs before any Docker call."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[4]


def load(name, filename):
    spec=importlib.util.spec_from_file_location(name,ROOT/'services/integration/c06'/filename)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


evidence=load('c06_evidence_test','evidence.py')
runner=load('c06_runner_test','verify_real.py')


class EvidenceEdges(unittest.TestCase):
    def test_missing_duplicate_and_failed_cases_are_rejected(self):
        rows=[{'case':'one','result':'PASS'},{'case':'two','result':'PASS'}]
        evidence.cases(rows,{'one','two'})
        for invalid in [[],rows[:1],rows+[rows[0]],[rows[0],{'case':'two','result':'FAIL'}]]:
            with self.assertRaises(AssertionError):evidence.cases(invalid,{'one','two'})

    def test_each_native_mode_requires_complete_cases_and_cleanup(self):
        for mode in ('api','auth','abuse'):
            original=json.loads((ROOT/'docs/acceptance/evidence/T-C06'/(mode+'-native.json')).read_text())
            evidence.verify_native(original,mode,original)
            for field in (('baseline','revoked','faults','checks') if mode=='api' else ('cases',)):
                changed=copy.deepcopy(original)
                if mode=='api' and field!='checks':changed['native'][field]['cases']=[]
                elif field=='checks':changed['native']['checks']=[]
                else:changed['native']['cases']=[]
                with self.assertRaises(AssertionError):evidence.verify_native(changed,mode,original)
            changed=copy.deepcopy(original)
            if mode=='api':changed['native']['cleanup']['result']='FAIL'
            else:changed['native']['cleanup']='FAIL'
            with self.assertRaises(AssertionError):evidence.verify_native(changed,mode,original)

    def test_empty_source_manifest_is_rejected(self):
        with self.assertRaises(AssertionError):
            evidence.verify_source({'source_commit':evidence.HISTORICAL_SOURCE,'source_sha256':{}},ROOT,legacy=True)


class CheckoutEdges(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='luojia-c06-checkout-')
        self.root=Path(self.tmp.name);self.root.chmod(0o700)
        self.source=self.root/'services/integration/fixed.py';self.source.parent.mkdir(parents=True);self.source.write_text('# fixed harmless fixture\n')
        def git(*args):
            subprocess.run(['git',*args],cwd=self.root,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        git('init');git('add','services');git('-c','user.name=C06 fixture','-c','user.email=c06@example.invalid','commit','-m','fixed fixture')
    def tearDown(self):self.tmp.cleanup()
    def test_private_clean_checkout_is_accepted(self):
        self.assertEqual(runner.validate_checkout(self.root),['services/integration/fixed.py'])
    def test_shared_root_is_rejected(self):
        self.root.chmod(0o755)
        with self.assertRaises(ValueError):runner.validate_checkout(self.root)
    def test_untracked_controller_code_is_rejected(self):
        (self.source.parent/'untracked.py').write_text('# fixed harmless fixture\n')
        with self.assertRaises(ValueError):runner.validate_checkout(self.root)
    def test_group_writable_source_is_rejected(self):
        self.source.chmod(0o664)
        with self.assertRaises(ValueError):runner.validate_checkout(self.root)
    def test_dirty_source_is_rejected(self):
        self.source.write_text('# changed fixture\n')
        with self.assertRaises(subprocess.CalledProcessError):runner.validate_checkout(self.root)
