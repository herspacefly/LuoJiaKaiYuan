"""Subprocess protocol DOUBLE tests; no Gitleaks or repository code executed."""
import hashlib
import json
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from luojia_scanner.engine import Gitleaks, profile
from luojia_scanner.objects import Rejected


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.binary=Path(self.temp.name)/'tool'
        self.binary.write_bytes(b'not executable: protocol double only')
        self.engine=Gitleaks(self.binary,hashlib.sha256(self.binary.read_bytes()).hexdigest())
        self.calls=[]

    def popen(self, rows, code=0, timeout=False):
        outer=self
        class ProcessDouble:
            pid=12345
            returncode=code
            count=0
            def communicate(self, **kw):
                self.count+=1
                if timeout and self.count==1:
                    raise subprocess.TimeoutExpired('fixed double',1)
                return None,None
        def create(command, **kw):
            outer.calls.append((command,kw))
            path=Path(command[command.index('--report-path')+1])
            path.write_text(json.dumps(rows))
            return ProcessDouble()
        return create

    def test_fixed_args_empty_environment_and_discarded_logs(self):
        rows=[{'RuleID':'github-pat','StartLine':1,'EndLine':1,'Secret':'DO_NOT_COPY'}]
        with patch('subprocess.Popen',self.popen(rows,42)):
            result=self.engine.scan(b'fake input',profile(),1,10)
        command,options=self.calls[0]
        self.assertEqual(command[1],'stdin')
        for flag in ['--ignore-gitleaks-allow','--redact=100','--config','--gitleaks-ignore-path']:
            self.assertIn(flag,command)
        self.assertNotIn('--baseline-path',command)
        self.assertEqual(options['stderr'],subprocess.DEVNULL)
        self.assertEqual(options['stdout'],subprocess.DEVNULL)
        self.assertTrue(options['start_new_session'])
        self.assertFalse(options.get('shell',False))
        self.assertEqual(set(options['env']),{'PATH','HOME','TMPDIR','XDG_CONFIG_HOME','LC_ALL','GOMAXPROCS'})
        self.assertFalse(options['cwd'].exists()) # raw report and private workdir removed
        self.assertNotIn('DO_NOT_COPY',json.dumps(result))

    def test_empty_and_missing_reports(self):
        with patch('subprocess.Popen',self.popen([],0)):
            self.assertEqual(self.engine.scan(b'safe',profile(),1,10),[])
        with patch('subprocess.Popen',self.popen(None,0)):
            with self.assertRaisesRegex(Rejected,'REPORT_LIMIT'):
                self.engine.scan(b'safe',profile(),1,10)
        def missing(command,**kw):
            class P:
                returncode=0
                def communicate(self,**kw):pass
            return P()
        with patch('subprocess.Popen',missing):
            with self.assertRaisesRegex(Rejected,'INVALID_REPORT'):
                self.engine.scan(b'safe',profile(),1,10)

    def test_timeout_kills_group_and_removes_raw_files(self):
        with patch('subprocess.Popen',self.popen([],0,True)),patch('os.killpg') as kill:
            with self.assertRaisesRegex(Rejected,'TIMEOUT'):
                self.engine.scan(b'safe',profile(),0.1,10)
        kill.assert_called_once_with(12345,signal.SIGKILL)
        self.assertFalse(self.calls[0][1]['cwd'].exists())

    def test_failure_and_start_error(self):
        with patch('subprocess.Popen',self.popen([],137)):
            with self.assertRaisesRegex(Rejected,'TOOL_FAILED'):
                self.engine.scan(b'safe',profile(),1,10)
        with patch('subprocess.Popen',side_effect=FileNotFoundError):
            with self.assertRaisesRegex(Rejected,'TOOL_UNAVAILABLE'):
                self.engine.scan(b'safe',profile(),1,10)

    def test_binary_integrity_and_absent_lock(self):
        self.engine.verify()
        self.binary.write_bytes(b'changed')
        with self.assertRaisesRegex(Rejected,'TOOL_INTEGRITY'):self.engine.verify()
        with self.assertRaisesRegex(Rejected,'TOOL_NOT_PINNED'):Gitleaks(self.binary,None).verify()
        with self.assertRaisesRegex(Rejected,'TOOL_NOT_PINNED'):Gitleaks(Path('relative'), 'a'*64).verify()
        self.binary.unlink()
        with self.assertRaisesRegex(Rejected,'TOOL_UNAVAILABLE'):self.engine.verify()

    def test_profile_missing_or_changed_fails(self):
        import luojia_scanner.engine as module
        with patch.object(module,'PROFILES',Path(self.temp.name)):
            with self.assertRaisesRegex(Rejected,'RULE_INTEGRITY'):profile()
        with patch.object(Path,'read_bytes',return_value=b'{}'):
            with self.assertRaisesRegex(Rejected,'RULE_INTEGRITY'):profile()


if __name__=='__main__':unittest.main()

class BatchEngineTests(unittest.TestCase):
    def setUp(self):
        from luojia_scanner.objects import Item
        self.items=(Item('a'*40,'blob',b'first inert text\n'),Item('b'*40,'commit',b'second inert text\n'))
        self.tool=Gitleaks(Path('/fixed/gitleaks'),'0'*64)

    def process(self,unknown=False,timeout=False):
        outer=self
        class P:
            pid=12345;returncode=42
            calls=0
            def communicate(self,**kw):
                self.calls+=1
                if timeout and self.calls==1:raise subprocess.TimeoutExpired('fixed',1)
                return None,None
        def popen(command,**kw):
            self.command=command;self.options=kw
            self.source=Path(command[2]);self.assertEqual(command[1],'dir')
            self.assertEqual({p.name for p in self.source.iterdir()},{i.oid for i in self.items})
            for item in self.items:
                p=self.source/item.oid;self.assertEqual(p.read_bytes(),item.body)
                self.assertEqual(p.stat().st_mode&0o777,0o400)
            rows=[{'RuleID':'github-pat','StartLine':1,'EndLine':1,
                   'File':'../../outside' if unknown else str(self.source/('b'*40)),'Secret':'DO_NOT_COPY'}]
            Path(command[command.index('--report-path')+1]).write_text(json.dumps(rows))
            return P()
        return popen

    def test_one_process_exact_oid_files_and_mapping_without_cross_object_join(self):
        with patch('subprocess.Popen',side_effect=self.process()) as proc:
            result=self.tool.scan_many(self.items,profile(),1,10)
        self.assertEqual(proc.call_count,1)
        self.assertEqual(result['a'*40],[])
        self.assertEqual(result['b'*40][0]['rule_id'],'github-pat')
        self.assertNotIn('DO_NOT_COPY',json.dumps(result));self.assertFalse(self.source.exists())
        self.assertNotIn('--follow-symlinks',self.command)
        self.assertEqual(self.options['stdin'],subprocess.DEVNULL)
        self.assertEqual(self.command[self.command.index('--max-target-megabytes')+1],'0')

    def test_unknown_report_file_never_maps_to_an_object(self):
        with patch('subprocess.Popen',self.process(unknown=True)):
            with self.assertRaisesRegex(Rejected,'INVALID_REPORT'):self.tool.scan_many(self.items,profile(),1,10)
        self.assertFalse(self.source.exists())

    def test_batch_timeout_reaps_group_and_private_files(self):
        with patch('subprocess.Popen',self.process(timeout=True)),patch('os.killpg') as kill:
            with self.assertRaisesRegex(Rejected,'TIMEOUT'):self.tool.scan_many(self.items,profile(),.1,10)
        kill.assert_called_once_with(12345,signal.SIGKILL);self.assertFalse(self.source.exists())

    def test_global_finding_budget_is_not_per_file(self):
        with patch('subprocess.Popen',self.process()):
            with self.assertRaisesRegex(Rejected,'REPORT_LIMIT'):self.tool.scan_many(self.items,profile(),1,0)
