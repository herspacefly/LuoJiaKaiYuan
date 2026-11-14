"""Explicit Docker and tool doubles; no daemon or Gitleaks is contacted."""
import copy
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parents[1]
sys.path[:0]=[str(HERE),str(ROOT/'services/scanner')]
import controller as mod
import prepare
from context_double import prepare_context
from luojia_scanner import service
from luojia_scanner.objects import digest

spec=importlib.util.spec_from_file_location('d08_b04_test_doubles',ROOT/'infra/runner/tests/test_lifecycle.py')
b04=importlib.util.module_from_spec(spec);spec.loader.exec_module(b04)
SCAN='sha256:'+'b'*64
BASE='sha256:'+'c'*64


class EmptyToolDouble:
    def verify(self):pass
    def scan(self,*args):return []


class DockerDouble(b04.DockerDouble):
    def __init__(self,activation,context):
        super().__init__();self.activation=activation;self.context=context;self.bad_ready=False
        self.bad_report=None;self.bad_image=False
    def __call__(self,argv,**kw):
        args=argv[3:]
        def result(data='',status=0):return subprocess.CompletedProcess(argv,status,data if isinstance(data,str) else json.dumps(data),'')
        if args[0]=='image' and args[-1] in (SCAN,BASE):
            self.calls.append((argv,kw))
            if args[-1]==BASE:return result([{'Id':BASE,'RootFS':{'Layers':['base-layer']}}])
            return result([{'Id':SCAN,'RootFS':{'Layers':['base-layer','scan-layer']},'Config':{
                'User':'65532:65532','Entrypoint':mod.ENTRY,'Env':['PATH=/usr/local/bin:/usr/bin:/bin'],
                'Labels':{'org.luojia.d08-manifest':self.activation['manifest_sha256'] if not self.bad_image else 'bad',
                          'org.luojia.d08-source':self.activation['source_commit']}}}])
        if args[0]=='create':
            self.calls.append((argv,kw));self.serial+=1
            labels=dict(value.split('=',1) for i,value in enumerate(args) if i and args[i-1]=='--label')
            data={'Id':str(self.serial).zfill(64),'Name':'/'+args[args.index('--name')+1],
                  'Config':{'Image':SCAN,'User':'65532:65532','Entrypoint':mod.ENTRY,'Cmd':[args[-1]],
                            'Env':['PATH=/usr/local/bin:/usr/bin:/bin']+[args[args.index('--env')+1]],'Labels':labels},
                  'HostConfig':{'ReadonlyRootfs':not self.bad_ready,'Privileged':False,'NetworkMode':'none',
                                'Memory':mod.MEMORY,'MemorySwap':mod.MEMORY,'NanoCpus':500000000,'PidsLimit':64,
                                'CapDrop':['ALL'],'SecurityOpt':['seccomp=builtin','no-new-privileges'],
                                'Tmpfs':dict(v.split(':',1) for i,v in enumerate(args) if i and args[i-1]=='--tmpfs'),
                                'Ulimits':[{'Name':'nofile','Soft':256,'Hard':256},{'Name':'core','Soft':0,'Hard':0}],
                                'IpcMode':'private','LogConfig':{'Type':'json-file','Config':{'max-size':'256k','max-file':'1'}}},
                  'State':{'Running':False,'ExitCode':0}}
            self.containers[data['Id']]=data
            return result(data['Id'])
        if args[0]=='logs':
            self.calls.append((argv,kw))
            if self.logs is not None:return result(self.logs)
            data=next(v for v in self.containers.values() if v['Name']=='/'+args[-1])
            case=data['Config']['Cmd'][0]
            packet=json.loads((self.context/'packets'/f'{case}.json').read_bytes())
            report=service.scan(packet['snapshot'],packet['updates'],packet['mode'],EmptyToolDouble())
            envelope={'version':'d08-worker-envelope-v1','case_id':case,
                      'packet_sha256':self.activation_manifest['files'][f'packets/{case}.json'],'report':report,
                      'isolation':{'uid':65532,'gid':65532,'input_readonly':True,'root_readonly':True,
                                   'fresh_workspace':True,'marker_written':True,
                                   'network_denied':sorted(mod.base.DENIAL_CLASSES),'forbidden_paths_inaccessible':True,
                                   'credential_env_absent':True}}
            if self.bad_report:self.bad_report(envelope)
            return result(envelope)
        return super().__call__(argv,**kw)


class ControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.fixture.cleanup)
        cls.context=Path(cls.fixture.name)/'context'
        cls.manifest=prepare_context(cls.context,'1'*40)
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        bundle=self.root/'b04';bundle.mkdir()
        for name in ('probe.py',*mod.base.admission.CONFIGURATIONS):shutil.copyfile(ROOT/'infra/runner'/name,bundle/name)
        sealed=mod.base.admission.seal_policy('1'*40,bundle)
        (bundle/'admission-policy.json').write_text(json.dumps(sealed))
        config=self.root/'b04.json';config.write_text(json.dumps(b04.CONFIG))
        review={'source_commit':'1'*40,'review_mode':'author_self_check_user_authorized',
                'conclusion':'PASS_FOR_FIXED_DEMO','unresolved_findings':[]}
        raw=prepare.encoded(review);(self.root/'self-review.json').write_bytes(raw)
        targets=[{'name':name,'host':'192.0.2.1','port':80} for name in sorted(mod.base.DENIAL_CLASSES)]
        self.activation={'version':'d08-activation-v1','source_commit':'1'*40,
                         'manifest_sha256':prepare.sha((self.context/'manifest.json').read_bytes()),
                         'image_id':SCAN,'base_image_id':BASE,'review_mode':review['review_mode'],
                         'review_record_sha256':prepare.sha(raw),'denial_targets':targets}
        activation=self.root/'activation.json';activation.write_bytes(prepare.encoded(self.activation))
        self.docker=DockerDouble(self.activation,self.context);self.docker.activation_manifest=self.manifest
        self.clock=b04.Clock()
        self.c=mod.Controller(activation,self.context,config_path=config,state_dir=self.root/'state',
                              runner=self.docker,clock=self.clock,sleeper=self.clock.sleep,
                              bundle_root=bundle,lock_path=self.root/'runtime.lock')
    def run_case(self,**kw):return self.c.scan_case('clean-first-scan',**kw)
    def test_clean_execution_report_and_separate_cleanup(self):
        r=self.run_case();self.assertEqual(r['policy_status'],'pass');self.assertEqual(r['cleanup']['status'],'clean')
        self.assertEqual(r['report']['report']['authorization'],'NOT_A_PERMIT');self.assertFalse(self.docker.containers)
    def test_unknown_case_and_source_drift_contact_no_runtime(self):
        with self.assertRaises(mod.Refused):self.c.scan_case('../unknown')
        with patch.object(prepare,'source_files',return_value={}):
            with self.assertRaises(mod.Refused):self.run_case()
        self.assertEqual(self.docker.calls,[])
    def test_image_and_readonly_drift(self):
        self.docker.bad_image=True
        with self.assertRaises(mod.Refused):self.run_case()
        self.assertNotIn('create',[x[0][3] for x in self.docker.calls])
        self.docker.bad_image=False;self.docker.bad_ready=True
        self.assertEqual(self.run_case()['policy_status'],'deny');self.assertFalse(self.docker.containers)
        self.assertNotIn('start',[x[0][3] for x in self.docker.calls])
    def test_wrong_binding_bad_digest_and_missing_reports_are_denied(self):
        for change in [lambda e:e.update(packet_sha256='f'*64),lambda e:e['report'].update(binding_digest='f'*64),
                       lambda e:e['report'].update(Secret='must never persist')]:
            self.docker.bad_report=change
            self.assertEqual(self.run_case()['policy_status'],'deny');self.assertFalse(self.docker.containers)
            self.assertNotIn('must never persist',(self.c.state/'journal.json').read_text())
        for raw in ['', '{}','null','{"version":"a","version":"b"}']:
            self.docker.logs=raw
            self.assertEqual(self.run_case()['policy_status'],'deny')
    def test_expired_report_rejected_even_with_recomputed_digest(self):
        def mutate(e):
            e['report']['created_at']=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat()
            e['report']['expires_at']=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat()
            e['report']['result_digest']=digest({k:v for k,v in e['report'].items() if k!='result_digest'})
        self.docker.bad_report=mutate
        self.assertEqual(self.run_case()['policy_status'],'deny')
    def test_timeout_cancel_and_failing_exit_are_destroyed(self):
        self.docker.running=True
        r=self.c.scan_case('lifecycle-timeout');self.assertEqual(r['execution']['status'],'timed_out')
        event=threading.Event();event.set()
        self.assertEqual(self.run_case(cancel_event=event)['execution']['status'],'cancelled')
        self.docker.running=False;self.docker.exit_code=137
        self.assertEqual(self.run_case()['policy_status'],'deny');self.assertFalse(self.docker.containers)
    def test_cleanup_failure_pauses_shared_pool_and_recovers(self):
        self.docker.fail.add('rm')
        with self.assertRaisesRegex(mod.Refused,'cleanup failed'):self.run_case()
        self.assertTrue((self.c.state/'paused.json').exists())
        with self.assertRaisesRegex(mod.Refused,'paused'):self.run_case()
        # The original B04 API sees the identical pause marker and pool lock.
        original=mod.base.Controller(self.c.config_path,self.c.state,runner=self.docker,
                                     bundle_root=self.c.bundle_root,lock_path=self.c.lock_path)
        with self.assertRaisesRegex(mod.Refused,'paused'):
            original.run_probe('job','marker-12345678',b04.TARGETS)
        self.docker.fail.clear()
        self.assertEqual(len(original.startup_recover()),1)
        self.assertFalse(self.docker.containers);self.assertFalse((self.c.state/'paused.json').exists())
        self.assertEqual(self.run_case()['policy_status'],'pass')
    def test_ownership_mismatch_is_not_removed(self):
        environment='d'*32
        record={'environment_id':environment,'job_id':'d08-fixed','name':self.c.prefix+environment}
        self.c._docker(*self.c._create_scan_args(record,'clean-first-scan'))
        next(iter(self.docker.containers.values()))['Name']='/unknown-container'
        with self.assertRaises(mod.Refused):self.c.startup_recover()
        self.assertTrue(self.docker.containers)
    def test_shared_lock_refuses_concurrent_jobs(self):
        with self.c._lock():
            with self.assertRaisesRegex(mod.Refused,'concurrency'):self.run_case()
        self.assertEqual(self.docker.calls,[])
    def test_activation_drift_and_missing_self_check_refused(self):
        (self.root/'self-review.json').unlink()
        with self.assertRaises(OSError):self.run_case()
        self.assertEqual(self.docker.calls,[])
    def test_fixed_packet_coverage(self):
        self.assertEqual(len([k for k in self.manifest['cases'] if k.startswith('native-') and 'rule_id' in self.manifest['cases'][k] and self.manifest['cases'][k]['rule_id']]),50)
        for name in ['native-history-removed','native-tag','native-incremental','native-rule-rescan',
                     'fault-missing-rules','fault-incomplete-objects','marker-after-rule-update']:
            self.assertIn(name,self.manifest['cases'])


if __name__=='__main__':unittest.main()
