"""Source-bound LOCAL Git component evidence; never platform AC-GATE success."""
import argparse,hashlib,json,os,platform,subprocess,sys,unittest
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]


def verify():
    relevant=['services/integration/c08','services/integration/c03/c03','services/integration/c04/c04']
    if subprocess.run(['git','diff','--quiet','HEAD','--',*relevant],cwd=ROOT).returncode:raise RuntimeError('SOURCE_TREE_DIRTY')
    sys.path.insert(0,str(Path(__file__).parent/'tests'))
    suite=unittest.defaultTestLoader.discover(str(Path(__file__).parent/'tests'),pattern='test_git_component.py')
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    paths=subprocess.check_output(['git','ls-files',*relevant],cwd=ROOT,text=True).splitlines()
    paths=[p for p in paths if not p.endswith('README.md') and '/check_delivery.py' not in p]
    return {'task_id':'T-C08','kind':'local_git_component','result':'PASS' if result.wasSuccessful() else 'FAIL',
        'source_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        'checked_at_utc':datetime.now(timezone.utc).isoformat(),'python':platform.python_version(),
        'git':subprocess.check_output(['/usr/bin/git','--version'],text=True).strip(),
        'source_sha256':{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths},
        'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'scope':'Fixed generated bare Git, real SSH signatures and ref transactions; synthetic C08 evidence/identities',
        'platform_atomic_control_verified':False,'gitea_ci_scanner_integration':'NOT_RUN',
        'note':'Not evidence of Gitea all-writer control or real B05/D04/D05/D08 success. Each fixture cleans its own TemporaryDirectory.'}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--report',required=True,type=Path);args=parser.parse_args()
    value=verify()
    fd=os.open(args.report,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as stream:json.dump(value,stream,ensure_ascii=False,indent=2);stream.write('\n')
    print(json.dumps({k:value[k] for k in ['result','tests_run','source_commit','platform_atomic_control_verified']},sort_keys=True))
    sys.exit(not value['result']=='PASS')
