"""Verify current C04 protocol AND native worker evidence; never approves a PR."""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[3]


def digest(value,ascii=False):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=ascii,allow_nan=False).encode()).hexdigest()


def source_evidence(report):
    assert report['task_id']=='T-C04' and report['result']=='PASS'
    assert report['cases'] and all(c['result']=='PASS' for c in report['cases'])
    assert report['original_containers_preserved'] is True
    age=(datetime.now(timezone.utc)-datetime.fromisoformat(report['checked_at_utc'])).total_seconds()
    assert 0<=age<86400,'stale evidence'
    assert len(report['source_commit'])==40
    assert subprocess.run(['git','merge-base','--is-ancestor',report['source_commit'],'HEAD'],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
    for name,expected in report['source_sha256'].items():
        source=ROOT/name
        assert source.is_relative_to(ROOT) and '..' not in Path(name).parts
        assert hashlib.sha256(source.read_bytes()).hexdigest()==expected,'source changed: '+name
    required={'services/integration/c04/c04/'+p for p in ['app.py','ledger.py','adapters.py','controller.py']}
    assert required<=set(report['source_sha256']),'incomplete source inventory'


def worker_evidence(report,source_commit):
    source_evidence(report)
    assert report['source_commit']==source_commit,'mixed source revisions'
    assert report['version']=='c04-real-workers-v1'
    assert report['fixture_cleanup']['residue'] is False and report['fixture_cleanup']['container_removed'] is True
    assert report['postgres_cleanup']==report['network_cleanup']=='PASS' and report['temporary_files_removed'] is True
    assert report['native_webhook_autodelivery']=='PASS' and report['native_hook']['delivery']=='GITEA_AUTOMATIC_PUSH_FROM_CONTENTS_API'
    assert report['ci_execution']=='PASS_REAL_B05' and report['scanner_execution']=='PASS_REAL_D08'
    assert report['gate_eligible'] is False and (report['coverage'],report['verdict'])==('partial','unknown')
    jobs=report['jobs'];ci=[j for j in jobs if j['kind']=='ci'];scans=[j for j in jobs if j['kind']=='secret']
    expected={'success':'succeeded','failure':'failed','timeout':'timed_out','cancel':'cancelled','cleanup-failure':'succeeded'}
    assert len(ci)==5 and {j['case_id'] for j in ci}==set(expected)
    assert len(scans)==2 and {j['case_id'] for j in scans}=={'clean-first-scan','native-github-pat-positive'}
    assert len({j['runtime']['container_id'] for j in jobs})==7,'container reused'
    assert len(report['native_deliveries'])==5
    deliveries={d['task_id'] for d in report['native_deliveries']}
    for job in jobs:
        runtime=job['runtime'];binding=job['binding']
        assert runtime['binding_digest']==digest(binding)
        assert runtime['job_id']==job['observed']['job_id']
        assert len(runtime['container_id'])==64 and job['coverage']=='partial'
        if job['kind']=='ci':
            native=job['native_binding']
            assert job['task_id'] in deliveries
            assert job['execution']==expected[job['case_id']]
            assert job['cleanup']==('failed' if job['case_id']=='cleanup-failure' else 'confirmed')
            assert native['head_sha']==binding['head_sha']==job['native_run']['head_sha']
            assert native['repository']['id']==binding['repository_id']
            assert native['workflow_sha256']==runtime['workflow_digest']
            assert native['lock_sha256']==runtime['config_digest']==report['b05_tool_lock_sha256']
            assert job['input_digest']==job['native_input_sha256']
            assert job['runner_revocation']['result']=='PASS_SERVER_REJECTED'
        else:
            envelope=job['native_report'];native=envelope['report']
            assert envelope['case_id']==job['case_id'] and envelope['packet_sha256']==job['input_digest']
            assert native['result_digest']==digest({k:v for k,v in native.items() if k!='result_digest'},True)
            assert binding['head_sha'] in native['roots']
            assert job['execution']=='succeeded' and job['cleanup']=='confirmed'
            assert job['verdict']==('block' if job['case_id'].endswith('positive') else 'unknown')
            assert bool(native['findings'])==job['case_id'].endswith('positive')
    return len(jobs)


def verify(path,workers=None,self_test=False):
    report=json.loads(path.read_text());source_evidence(report)
    assert report['cleanup']=='PASS'
    assert len([c for c in report['cases'] if c['case'].startswith('c04-')])>=20
    # This separate suite deliberately exercises report protocol fixtures. Actual
    # execution claims must come from the second, native controller suite.
    assert report['c04']['ci_execution'].startswith('NOT_RUN') and report['c04']['scanner_execution'].startswith('NOT_RUN')
    result={'result':'PASS','protocol_cases':len(report['cases']),'source_commit':report['source_commit'],'independent_review':'NOT_PROVIDED_BY_AUTHOR_CHECK'}
    if workers:
        native=json.loads(workers.read_text());result['real_jobs']=worker_evidence(native,report['source_commit'])
        result['worker_cases']=len(native['cases'])
        if self_test:
            mutations=[lambda r:r.update(source_commit='0'*40),lambda r:r['jobs'].pop(),
                       lambda r:r['jobs'][0]['binding'].update(repository_id=999999),
                       lambda r:r['jobs'][0].update(cleanup='unknown'),
                       lambda r:r.update(native_webhook_autodelivery='NOT_RUN'),
                       lambda r:r['jobs'][-1]['native_report']['report'].update(result_digest='f'*64)]
            for mutate in mutations:
                bad=copy.deepcopy(native);mutate(bad)
                try:worker_evidence(bad,report['source_commit'])
                except AssertionError:continue
                raise AssertionError('corrupted evidence accepted')
            result['corruption_checks']=len(mutations)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--workers',type=Path);parser.add_argument('--self-test',action='store_true');args=parser.parse_args()
    print(json.dumps(verify(args.report,args.workers,args.self_test),sort_keys=True))
