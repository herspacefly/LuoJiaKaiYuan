"""Run existing admitted fixed upstream jobs and C08's actual refusal bridge.

This is real upstream collection, NOT a successful final-merge demonstration.
No B/D source/config changes, long-term platform data, or user code execution.
"""
import argparse,hashlib,importlib.util,json,os,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(ROOT/'services/integration/c08'),str(ROOT/'services/integration/c04'),str(ROOT/'services/integration/c03'),str(ROOT/'services/integration'),str(ROOT/'services/scanner')]
from native_observer import Recorder

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--mode',choices=['b05-d08','d05'],required=True);parser.add_argument('--report',type=Path,required=True);parser.add_argument('--allow-disposable-write',action='store_true');parser.add_argument('--owned-b05-export',action='store_true');args=parser.parse_args()
    if not args.allow_disposable_write or os.getuid()!=0 or ROOT.parent!=Path('/tmp') or not ROOT.name.startswith('luojia-c04-workers-c08-'):parser.error('Owned disposable root checkout required')
    if args.report.exists():parser.error('New report required')
    recorder=Recorder(args.report.with_suffix('.observations.json'));summary={'task_id':'T-C08','kind':'real-upstream-not-full-gate','mode':args.mode,'result':'FAIL','records':recorder.records,'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()}
    if args.mode=='b05-d08':
        sys.path.insert(0,str(ROOT/'infra/runner'));module=load('c08_existing_native_workers',ROOT/'services/integration/c04/verify_workers.py');module.create_app=recorder.app;module.RuntimeProof=recorder.proof
        if args.owned_b05_export:
            # Execute the exact clean Git export, never patch the long-term B05.
            # The bridge subprocess uses only its fixed authenticated loopback RPC.
            binary=Path('/opt/luojia/b05-demo/.local/gitea-runner-6.0.0')
            raw=binary.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=module.b05.RUNNER_SHA:raise RuntimeError('RUNNER_PIN_MISMATCH')
            target=ROOT/'.local/gitea-runner-6.0.0';target.parent.mkdir(mode=0o700,exist_ok=True)
            fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o500)
            with os.fdopen(fd,'wb') as stream:stream.write(raw)
            module.B05=ROOT;module.b05.DEPLOY=ROOT;module.b05.demo.DEPLOY=ROOT;module.b05.demo.PYTHON=str(ROOT/'.venv/bin/python')
            summary['b05_execution_export']={'root':str(ROOT),'source_commit':summary['source_commit'],'runner_sha256':module.b05.RUNNER_SHA,'long_term_deployment_modified':False}
        original=module.b05.demo.command
        def owned_create(argv,**kwargs):
            if argv[:len(module.b05.DOCKER)+1]==module.b05.DOCKER+['create'] and '--name' in argv and argv[argv.index('--name')+1].startswith('luojia-tb05-fixture-'):
                name=argv[argv.index('--name')+1];mounts=[argv[i+1] for i,v in enumerate(argv[:-1]) if v=='-v'];config=next(Path(m.split(':')[0]) for m in mounts if m.endswith(':/etc/gitea'));local=config.parent
                network=name+'-c04';gateway=json.loads(original(module.b05.DOCKER+['network','inspect',network]))[0]['IPAM']['Config'][0]['Gateway']
                ini=config/'app.ini';value=ini.read_text().replace('DISABLE_WEBHOOKS = true','DISABLE_WEBHOOKS = false');value+='\n[webhook]\nALLOWED_HOST_LIST = '+gateway+'\nSKIP_TLS_VERIFY = false\n';ini.write_text(value);os.chown(ini,1000,1000);ini.chmod(0o600)
                ca=config/'c04-ca.crt';shutil.copyfile(local/'tls/ca.crt',ca);ca.chmod(0o644)
                argv=list(argv);argv[argv.index('--network')+1]=network;at=argv.index('--entrypoint');argv[at:at]=['--env','SSL_CERT_FILE=/etc/gitea/c04-ca.crt']
            return original(argv,**kwargs)
        module.b05.demo.command=owned_create
        native=args.report.with_suffix('.upstream.json')
        fd=os.open(native,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600);os.close(fd)
        try:module.run(native)
        finally:module.b05.demo.command=original
        result=json.loads(native.read_text());summary['upstream']=result
    else:
        import c04.controller
        original=c04.controller.RuntimeProof;c04.controller.RuntimeProof=recorder.proof
        try:
            module=load('c08_existing_d05_bridge',ROOT/'tests/integration/supply_scanning/verify_c04.py');module.D05=Path('/opt/luojia/d05-f4ea092')
            real=module.load('c08_d05_existing_fixture',ROOT/'services/integration/c04/verify_real.py');real.create_app=recorder.app;real.exercise=module.exercise;original_profile=real.make_profile
            real.make_profile=lambda folder,project,port:module.fixed_git_profile(original_profile,folder,project,port)
            result=real.verify();result['scope']='Actual fixed D03 native D05 scan plus PostgreSQL/OAuth/HTTPS/mTLS; synthetic intelligence; C08 unassigned observation, no merge permit';summary['upstream']=result
        finally:c04.controller.RuntimeProof=original
    paths=subprocess.check_output(['git','ls-files','-z','services/integration/c08','services/integration/c04','services/integration/c03/c03','services/scanner','infra/scanner','infra/runner','infra/platform','tests/integration/supply_scanning'],cwd=ROOT,text=True).split('\0')[:-1]
    summary['source_sha256']={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths if not p.endswith('README.md') and not p.endswith('check_delivery.py')}
    summary['result']='PASS' if result['result']=='PASS' and recorder.records and all(r['result']=='PASS' for r in recorder.records) else 'FAIL'
    summary['full_candidate_pipeline']='NOT_RUN';summary['platform_atomic_control_verified']=False;summary['merge_permits_issued']=0
    fd=os.open(args.report,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as stream:json.dump(summary,stream,indent=2);stream.write('\n')
    print(json.dumps({'result':summary['result'],'upstream_result':result['result'],'records':len(recorder.records),'full_gate':'NOT_RUN'}))
    return summary['result']!='PASS'

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        import traceback
        report=Path(sys.argv[sys.argv.index('--report')+1])
        value={'task_id':'T-C08','result':'FAIL','kind':'upstream-invocation','error_type':type(exc).__name__,
               'error_code':getattr(exc,'code',None),'full_candidate_pipeline':'NOT_RUN',
               'trace':[{'file':Path(t.filename).name,'line':t.lineno,'function':t.name} for t in traceback.extract_tb(exc.__traceback__)]}
        try:
            fd=os.open(report,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,'w') as stream:json.dump(value,stream,indent=2);stream.write('\n')
        except FileExistsError:pass
        print(json.dumps(value));sys.exit(1)
