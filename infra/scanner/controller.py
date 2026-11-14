"""D08 fixed-case controller on B04's dedicated runtime and shared lifecycle.

The B04 execution-pool labels/owner/prefix and state/lock are intentionally reused
so its existing recovery service can reclaim D08 orphans and cleanup failure
pauses ALL new pool jobs. org.luojia.scan-task=T-D08 identifies the capability.
No B04 config or probe admission is changed, no public execution API is exposed.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import signal
import stat
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE));sys.path.insert(0,str(ROOT/'services/scanner'))
import prepare
from luojia_scanner.objects import digest, load_wire
from luojia_scanner.engine import profile

spec=importlib.util.spec_from_file_location('d08_b04_lifecycle',ROOT/'infra/runner/lifecycle.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
Refused=base.Refused
B04_CONFIG=Path('/opt/luojia/b04-demo/infra/runner/controller.json')
B04_BUNDLE=B04_CONFIG.parent
STATE=Path('/var/lib/luojia-b04-controller')
ENTRY=['python3','-I','/opt/luojia/worker.py']
MEMORY=268435456
TMPFS={'/job':8388608,'/tmp':16777216}
MAX_REPORT=192*1024
CASE=re.compile(r'[a-z0-9][a-z0-9-]{0,95}\Z')


def secure_file(path):
    info=path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid() or info.st_mode&0o022:
        raise Refused('unprotected control-plane file')
    return path.read_bytes()


class Controller(base.Controller):
    def __init__(self, activation_path, context, *, config_path=B04_CONFIG, state_dir=STATE, **kwargs):
        self.activation_path=Path(activation_path)
        self.context=Path(context)
        self.activation_bytes=secure_file(self.activation_path)
        self.activation=load_wire(self.activation_bytes)
        super().__init__(config_path,state_dir,**kwargs)

    def run_probe(self,*args,**kwargs):
        raise Refused('D08 only accepts fixed scan case identifiers')

    def _admit_scan(self,case):
        if not isinstance(case,str) or not CASE.fullmatch(case):raise Refused('invalid fixed case')
        if secure_file(self.activation_path)!=self.activation_bytes:raise Refused('activation drift')
        a=self.activation
        if set(a)!={'version','source_commit','manifest_sha256','image_id','base_image_id',
                    'review_mode','review_record_sha256','denial_targets'}:
            raise Refused('activation material incomplete')
        if (a['version']!='d08-activation-v1' or
            a['review_mode']!='author_self_check_user_authorized' or
            not re.fullmatch(r'[0-9a-f]{40}',a['source_commit']) or
            any(not base.SHA.fullmatch(a[k]) for k in ('image_id','base_image_id'))):
            raise Refused('activation identity invalid')
        review_raw=secure_file(self.activation_path.parent/'self-review.json')
        review=load_wire(review_raw)
        if (prepare.sha(review_raw)!=a['review_record_sha256'] or
            review.get('source_commit')!=a['source_commit'] or
            review.get('review_mode')!=a['review_mode'] or review.get('conclusion')!='PASS_FOR_FIXED_DEMO' or
            review.get('unresolved_findings')!=[]):
            raise Refused('author self-check record missing or stale')
        manifest_raw=secure_file(self.context/'manifest.json')
        if prepare.sha(manifest_raw)!=a['manifest_sha256']:raise Refused('manifest drift')
        manifest=load_wire(manifest_raw)
        if manifest['version']!='d08-fixed-bundle-v1' or manifest['source_commit']!=a['source_commit']:
            raise Refused('source binding drift')
        if manifest['source_files']!=prepare.source_files():raise Refused('physical source drift')
        actual=set()
        for path in self.context.rglob('*'):
            info=path.lstat()
            if stat.S_ISDIR(info.st_mode):
                if info.st_uid!=os.getuid() or info.st_mode&0o022:raise Refused('unprotected context')
                continue
            relative=str(path.relative_to(self.context))
            raw=secure_file(path)
            actual.add(relative)
            if relative!='manifest.json' and prepare.sha(raw)!=manifest['files'].get(relative):
                raise Refused('context content drift')
        if actual!=set(manifest['files'])|{'manifest.json'}:raise Refused('context coverage drift')
        if case not in manifest['cases']:raise Refused('unreviewed fixed case')
        targets=a['denial_targets']
        if (not isinstance(targets,list) or len(targets)!=4 or
            {t['name'] for t in targets}!=base.DENIAL_CLASSES):raise Refused('denial coverage incomplete')
        for t in targets:
            ipaddress.ip_address(t['host'])
            if set(t)!={'name','host','port'} or type(t['port']) is not int or not 1<=t['port']<=65535:
                raise Refused('invalid denial target')
        self._admit() # Also verify unchanged B04 physical probe/config admission.
        self.manifest=manifest
        return manifest['cases'][case]

    def _preflight(self):
        super()._preflight()
        a=self.activation
        image=self._json('image','inspect',a['image_id'])[0]
        config=image.get('Config',{})
        labels=config.get('Labels') or {}
        if (image.get('Id')!=a['image_id'] or config.get('User')!='65532:65532' or
            config.get('Entrypoint')!=ENTRY or config.get('Volumes') not in (None,{}) or
            labels.get('org.luojia.d08-manifest')!=a['manifest_sha256'] or
            labels.get('org.luojia.d08-source')!=a['source_commit']):
            raise Refused('scanner image drift')
        base_image=self._json('image','inspect',a['base_image_id'])[0]
        layers=base_image.get('RootFS',{}).get('Layers',[])
        if not layers or image.get('RootFS',{}).get('Layers',[])[:len(layers)]!=layers:
            raise Refused('base image ancestry drift')
        self.image_env=config.get('Env',[])

    def _create_scan_args(self,record,case):
        args=['create','--name',record['name'],'--pull=never','--init','--read-only',
              '--network=none','--user=65532:65532','--cap-drop=ALL',
              '--security-opt=no-new-privileges:true','--security-opt=seccomp=builtin',
              '--pids-limit','64','--cpus','0.5','--memory',str(MEMORY),'--memory-swap',str(MEMORY),
              '--ulimit','nofile=256:256','--ulimit','core=0:0','--restart=no','--stop-timeout','1',
              '--log-driver=json-file','--log-opt','max-size=256k','--log-opt','max-file=1']
        for destination,size in TMPFS.items():
            args+=['--tmpfs',destination+':rw,noexec,nosuid,nodev,uid=65532,gid=65532,mode=0700,size='+str(size)]
        for key,value in [('task','T-B04'),('owner',self.config['owner']),
                          ('environment',record['environment_id']),('job',record['job_id']),('scan-task','T-D08')]:
            args+=['--label','org.luojia.'+key+'='+value]
        args+=['--env','D08_TARGETS_JSON='+json.dumps(self.activation['denial_targets'],separators=(',',':')),
               self.activation['image_id'],case]
        return args

    def _ready_scan(self,record,case):
        data=self._inspect(record['name'])
        if self._owned(data)!={k:record[k] for k in ('environment_id','job_id','name')}:raise Refused('job ownership drift')
        hc,cfg=data.get('HostConfig',{}),data.get('Config',{})
        expected_env=set(self.image_env)|{'D08_TARGETS_JSON='+json.dumps(self.activation['denial_targets'],separators=(',',':'))}
        if (cfg.get('Image')!=self.activation['image_id'] or cfg.get('User')!='65532:65532' or
            cfg.get('Entrypoint')!=ENTRY or cfg.get('Cmd')!=[case] or set(cfg.get('Env',[]))!=expected_env or
            cfg.get('Labels',{}).get('org.luojia.scan-task')!='T-D08' or
            hc.get('ReadonlyRootfs') is not True or hc.get('Privileged') is not False or
            hc.get('NetworkMode')!='none' or hc.get('Memory')!=MEMORY or hc.get('MemorySwap')!=MEMORY or
            hc.get('NanoCpus')!=500000000 or hc.get('PidsLimit')!=64 or hc.get('CapDrop')!=['ALL'] or
            hc.get('PidMode') not in ('',None) or hc.get('IpcMode') not in ('private',None,'') or
            hc.get('RestartPolicy',{}).get('Name') not in ('no',None) or
            hc.get('LogConfig')!={'Type':'json-file','Config':{'max-size':'256k','max-file':'1'}}):
            raise Refused('scanner runtime configuration drift')
        if any(hc.get(k) not in (None,[]) for k in ('Binds','Mounts','VolumesFrom','CapAdd','Devices','DeviceRequests')) or cfg.get('Volumes') not in (None,{}):
            raise Refused('forbidden scanner attachment')
        if hc.get('Ulimits') is None or not {'nofile':(256,256),'core':(0,0)}.items()<= {x['Name']:(x['Soft'],x['Hard']) for x in hc['Ulimits']}.items():
            raise Refused('scanner ulimit drift')
        security=set(hc.get('SecurityOpt') or [])
        if (not {'seccomp=builtin'}<=security or not security.intersection({'no-new-privileges','no-new-privileges:true'}) or any('unconfined' in s for s in security)):
            raise Refused('scanner security drift')
        tmpfs=hc.get('Tmpfs') or {}
        if set(tmpfs)!=set(TMPFS):raise Refused('scanner tmpfs missing')
        for target,size in TMPFS.items():
            if set(tmpfs[target].split(','))!={'rw','noexec','nosuid','nodev','uid=65532','gid=65532','mode=0700','size='+str(size)}:
                raise Refused('scanner tmpfs drift')
        if any(m.get('Type')!='tmpfs' or m.get('Destination') not in TMPFS or m.get('RW') is not True for m in data.get('Mounts',[])):
            raise Refused('scanner mount drift')
        return data

    def _validate_envelope(self,raw,case):
        if len(raw.encode())>MAX_REPORT:raise Refused('report capacity exceeded')
        envelope=load_wire(raw.encode())
        expected=self.manifest['cases'][case]
        if (set(envelope)!={'version','case_id','packet_sha256','report','isolation'} or
            envelope['version']!='d08-worker-envelope-v1' or envelope['case_id']!=case or
            envelope['packet_sha256']!=self.manifest['files']['packets/'+case+'.json']):
            raise Refused('report input binding drift')
        report=envelope['report']
        if set(report)!={'version','kind','status','coverage','verdict','error_code','findings','binding_digest',
                         'profile_digest','snapshot_digest','updates_digest','mode','scope','roots','covered_objects',
                         'tool_version','created_at','expires_at','cleanup','authorization','result_digest'}:
            raise Refused('report fields drift')
        if report['result_digest']!=digest({k:v for k,v in report.items() if k!='result_digest'}):raise Refused('report digest drift')
        if (report['version']!='d08-secret-report-v1' or report['kind']!='secret' or
            report['mode']!=expected['mode'] or report['scope']!='specified_refs_reachable_history_only' or
            report['cleanup']!='NOT_VERIFIED_BY_ADAPTER' or report['authorization']!='NOT_A_PERMIT'):
            raise Refused('report semantics drift')
        for key in ('binding_digest','snapshot_digest','updates_digest','profile_digest'):
            if report[key] is not None and (not isinstance(report[key],str) or not base.HEX.fullmatch(report[key])):
                raise Refused('report digest format')
        if report['tool_version'] not in (profile().tool_version,None):raise Refused('tool version drift')
        created=datetime.fromisoformat(report['created_at']);expires=datetime.fromisoformat(report['expires_at'])
        now=datetime.now(timezone.utc)
        if (created.utcoffset()!=timedelta(0) or expires.utcoffset()!=timedelta(0) or
            not created<=now<expires<=created+timedelta(hours=24)):
            raise Refused('report time invalid')
        if report['status']=='failed' and expected['error_code'] is None:raise Refused('unexpected scan failure')
        expected_profile=self.manifest['profile_sha256']
        if expected['operation']=='rules_v2':expected_profile=self.manifest['files']['demo-rule-update.toml']
        if report['status']=='succeeded':
            if report['tool_version']!=profile().tool_version:raise Refused('tool version missing')
            if (report['coverage']!='complete' or report['error_code'] is not None or
                report['binding_digest']!=expected['binding_digest'] or report['roots']!=expected['roots'] or
                report['snapshot_digest']!=expected['snapshot_digest'] or report['updates_digest']!=expected['updates_digest'] or
                report['covered_objects']!=expected['covered_objects'] or report['profile_digest']!=expected_profile):
                raise Refused('report scope binding drift')
            if report['verdict']!=('block' if report['findings'] else 'pass'):raise Refused('report finding verdict drift')
        elif report['status']!='failed' or report['verdict']!='unknown' or report['coverage']!='partial' or report['findings']:
            raise Refused('invalid failed report')
        if report['status']=='failed' and (report['covered_objects']!=[] or report['roots'] not in ([],expected['roots'])):
            raise Refused('failed report leaked unbound object metadata')
        allowed=profile().rules|({'LJ-SECRET-MARKER'} if expected['operation']=='rules_v2' else set())
        for finding in report['findings']:
            if (set(finding)!={'rule_id','start_line','end_line','object_oid','object_type','path_sha256','severity','fingerprint'} or
                finding['rule_id'] not in allowed or finding['object_oid'] not in expected['covered_objects'] or
                finding['object_type'] not in ('blob','tree','commit','tag') or finding['severity']!='high' or
                type(finding['start_line']) is not int or type(finding['end_line']) is not int or
                not 1<=finding['start_line']<=finding['end_line'] or
                any(not base.HEX.fullmatch(p) for p in finding['path_sha256']) or
                finding['fingerprint']!=digest({k:v for k,v in finding.items() if k!='fingerprint'})):
                raise Refused('invalid redacted finding')
        observed=envelope['isolation']
        if (set(observed)!={'uid','gid','input_readonly','root_readonly','fresh_workspace','marker_written','network_denied',
                            'forbidden_paths_inaccessible','credential_env_absent'} or observed['uid']!=65532 or observed['gid']!=65532 or
            any(observed[k] is not True for k in ('input_readonly','root_readonly','fresh_workspace','marker_written','forbidden_paths_inaccessible','credential_env_absent')) or
            set(observed['network_denied'])!=base.DENIAL_CLASSES):raise Refused('isolation report incomplete')
        # Fixed known-case expectations are independent of tool execution success.
        if expected['error_code'] is not None:
            if report['error_code']!=expected['error_code']:raise Refused('fault expectation mismatch')
        elif expected['rule_id']:
            match=any(f['rule_id']==expected['rule_id'] for f in report['findings'])
            if match!=(expected['verdict']=='block'):raise Refused('native rule expectation mismatch')
        elif report['verdict']!=expected['verdict']:raise Refused('fixed history expectation mismatch')
        return envelope

    def scan_case(self,case,*,cancel_event=None):
        with self._lock():
            self.cancel_event.clear()
            if (self.state/'paused.json').exists():raise Refused('execution paused; explicit recovery required')
            expected=self._admit_scan(case)
            self._preflight()
            if self._inventory():
                self._pause('startup_recovery_required');raise Refused('owned orphan requires recovery')
            environment=secrets.token_hex(16)
            record={'environment_id':environment,'job_id':'d08-'+secrets.token_hex(6),
                    'name':self.prefix+environment,'phase':'creating','scan_task':'T-D08'}
            outcome={'case_id':case,'environment_id':environment,'execution':{'status':'failed'},
                     'cleanup':{'status':'unknown'},'policy_status':'deny','report':None,
                     'manifest_sha256':self.activation['manifest_sha256']}
            self._write('journal.json',record);self._audit('d08_creating',environment_id=environment,case_id=case)
            try:
                self._docker(*self._create_scan_args(record,case))
                created=self._ready_scan(record,case)
                hc=created['HostConfig']
                outcome['isolation_config']={k:hc.get(k) for k in ('ReadonlyRootfs','Privileged','NetworkMode','Memory','MemorySwap','NanoCpus','PidsLimit','CapDrop','SecurityOpt','Tmpfs','LogConfig','Ulimits')}
                self._write('journal.json',dict(record,phase='ready'))
                wall=2 if case=='lifecycle-timeout' else 10 if expected['mode'] in ('push','incremental') else 120
                deadline=self.clock()+wall
                self._docker('start',record['name'])
                self._write('journal.json',dict(record,phase='running'))
                while True:
                    if self.cancel_event.is_set() or (cancel_event and cancel_event.is_set()):
                        outcome['execution']={'status':'cancelled'};break
                    if self.clock()>=deadline:outcome['execution']={'status':'timed_out'};break
                    state=self._inspect(record['name'])['State']
                    if self.clock()>=deadline:outcome['execution']={'status':'timed_out'};break
                    if state.get('Running') is False:
                        code=state.get('ExitCode')
                        if type(code) is not int:raise Refused('exit status unavailable')
                        outcome['execution']={'status':'succeeded' if code==0 and not state.get('OOMKilled') else 'failed',
                                              'exit_code':code,'oom_killed':state.get('OOMKilled',False)}
                        break
                    self.sleeper(.1)
                if outcome['execution']['status'] in ('cancelled','timed_out'):
                    self._docker('stop','--time','1',record['name'])
                if outcome['execution']['status']=='succeeded':
                    logs=self._docker('logs','--tail','2',record['name'])
                    if logs.stderr:raise Refused('unexpected worker diagnostic output')
                    outcome['report']=self._validate_envelope(logs.stdout,case)
                self._audit('d08_execution_finished',environment_id=environment,**outcome['execution'])
            except (Refused,ValueError,OSError,KeyError,TypeError):
                outcome['execution']={'status':'failed','error':'D08_EXECUTION_REFUSED'}
                outcome['report']=None
                self._audit('d08_execution_failed',environment_id=environment)
            finally:
                try:
                    outcome['cleanup']=self._destroy(record)
                    self._write('journal.json',dict(record,phase='destroyed',outcome=outcome))
                except BaseException:
                    outcome['cleanup']={'status':'failed','residue':'unknown'}
                    self._pause('cleanup_failed')
                    self._write('journal.json',dict(record,phase='cleanup_failed',outcome=outcome))
                    raise Refused('cleanup failed; execution pool paused')
            if outcome['execution']['status']=='succeeded' and outcome['cleanup']['status']=='clean' and outcome['report']:
                outcome['policy_status']=outcome['report']['report']['verdict']
            return outcome


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['run','recover'])
    parser.add_argument('--case')
    args=parser.parse_args()
    if os.geteuid()!=0:raise Refused('trusted root controller required')
    if args.action=='recover':
        result=base.Controller(B04_CONFIG,STATE,bundle_root=B04_BUNDLE).startup_recover()
    else:
        c=Controller(HERE/'.local/activation.json',HERE/'.local/context',bundle_root=B04_BUNDLE)
        result=c.scan_case(args.case)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    signal.signal(signal.SIGTERM,lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    try:main()
    except (Refused,OSError,ValueError):raise SystemExit('D08_CONTROLLER_REFUSED') from None
