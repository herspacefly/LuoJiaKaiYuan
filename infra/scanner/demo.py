"""Root-only D08 preparation and actual fixed-case verification on the demo server.

No platform writes, untrusted checkout, dependencies, hooks or arbitrary commands.
"""
import argparse
import copy
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import threading

import controller as ctl
import prepare
from luojia_scanner.objects import digest
from luojia_scanner.report import usable

HERE=Path(__file__).resolve().parent
LOCAL=HERE/'.local'
CONTEXT=LOCAL/'context'
BASE_ID='sha256:4076016aea5420e5c87eb52280edfc527ace1ce31dc1c9288b1cc4ef9a0e8905'


def command(args,timeout=30):
    result=subprocess.run(args,capture_output=True,text=True,timeout=timeout,
                          env={'PATH':os.defpath,'HOME':'/root','DOCKER_CONFIG':str(LOCAL/'docker-config')})
    if result.returncode:raise ctl.Refused('trusted preparation command failed')
    return result.stdout.strip()


def platform():
    # Read-only discovery scoped to B04's existing B02 project receipt.
    receipt=json.loads(Path('/opt/luojia/b04-platform/b04-platform-receipt.json').read_bytes())
    project=receipt['project']
    if not re.fullmatch(r'luojia-b02-[0-9a-f]{8}',project):raise ctl.Refused('platform ownership unknown')
    ids=command(['docker','--host','unix:///var/run/docker.sock','ps','-q','--filter','label=com.docker.compose.project='+project]).split()
    if len(ids)!=3:raise ctl.Refused('platform service inventory incomplete')
    values={}
    for cid in ids:
        item=json.loads(command(['docker','--host','unix:///var/run/docker.sock','inspect',cid]))[0]
        service=item['Config']['Labels']['com.docker.compose.service']
        if item['State'].get('Health',{}).get('Status')!='healthy':raise ctl.Refused('platform service unhealthy')
        values[service]={'id':item['Id'],'image':item['Image'],'healthy':True,
                         'data_ip':item['NetworkSettings']['Networks'].get(project+'_data',{}).get('IPAddress')}
    return values


def targets_and_positive_control(before):
    targets=[{'name':'platform_database','host':before['postgres']['data_ip'],'port':5432},
             {'name':'platform_admin','host':before['gitea']['data_ip'],'port':3000},
             {'name':'instance_metadata','host':'100.100.100.200','port':80},
             {'name':'non_allowlisted_network','host':'1.1.1.1','port':443}]
    # Validate the two actual services from the control plane before testing job denial.
    for t in targets[:2]:
        with socket.create_connection((t['host'],t['port']),timeout=3):pass
    return targets


def prepare_runtime():
    manifest=json.loads((CONTEXT/'manifest.json').read_bytes())
    review_raw=ctl.secure_file(LOCAL/'self-review.json')
    review=json.loads(review_raw)
    if (review.get('source_commit')!=manifest['source_commit'] or
        review.get('conclusion')!='PASS_FOR_FIXED_DEMO' or review.get('unresolved_findings')!=[] or
        review.get('review_mode')!='author_self_check_user_authorized'):
        raise ctl.Refused('author self-check record invalid')
    if manifest['source_files']!=prepare.source_files():raise ctl.Refused('source drift before build')
    b=ctl.base.Controller(ctl.B04_CONFIG,ctl.STATE,bundle_root=ctl.B04_BUNDLE)
    with b._lock():
        b._admit();info=b._runtime_identity()
        if (b.state/'paused.json').exists() or b._inventory():raise ctl.Refused('pool not idle for preparation')
        base_image=b._json('image','inspect',BASE_ID)[0]
        if base_image['Id']!=BASE_ID:raise ctl.Refused('B04 base image missing')
        source=manifest['source_commit'];mh=prepare.sha((CONTEXT/'manifest.json').read_bytes())
        iid=LOCAL/'image-id.txt'
        env=dict(b.env,DOCKER_BUILDKIT='0')
        result=subprocess.run(['docker','--host',b.config['docker_socket'],'build','--network=none',
                               '--pull=false','--build-arg','BASE_IMAGE='+BASE_ID,
                               '--label','org.luojia.d08-source='+source,
                               '--label','org.luojia.d08-manifest='+mh,
                               '--iidfile',str(iid),str(CONTEXT)],capture_output=True,text=True,timeout=120,env=env)
        (LOCAL/'image-build.txt').write_text(result.stdout+result.stderr)
        if result.returncode:raise ctl.Refused('fixed scanner image build failed')
        image_id=iid.read_text().strip()
        if not ctl.base.SHA.fullmatch(image_id):raise ctl.Refused('image ID invalid')
        before=platform();targets=targets_and_positive_control(before)
        activation={'version':'d08-activation-v1','source_commit':source,'manifest_sha256':mh,
                    'image_id':image_id,'base_image_id':BASE_ID,'review_mode':review['review_mode'],
                    'review_record_sha256':prepare.sha(review_raw),'denial_targets':targets}
        (LOCAL/'activation.json').write_bytes(prepare.encoded(activation));(LOCAL/'activation.json').chmod(0o600)
    c=controller();c._admit_scan('clean-first-scan');c._preflight()
    return {'date':datetime.now(timezone.utc).isoformat(),'prepared':True,'activation':activation,
            'runtime':{k:info[k] for k in ['ID','DockerRootDir','Containerd','ServerVersion','CgroupVersion']},
            'platform':before,'control_plane_database_and_admin_positive':True}


def controller(**kwargs):
    return ctl.Controller(LOCAL/'activation.json',CONTEXT,bundle_root=ctl.B04_BUNDLE,**kwargs)


def suite(report_path):
    before=platform();c=controller()
    c.startup_recover()
    runs=[]
    result={'version':'d08-real-suite-v1','source_commit':c.activation['source_commit'],
            'manifest_sha256':c.activation['manifest_sha256'],'image_id':c.activation['image_id'],
            'started_at':datetime.now(timezone.utc).isoformat(),'platform_before':before,'runs':runs,
            'ok':False,'scope':'D03 fixed harmless single-server demo; report is not a permit'}
    def save():Path(report_path).write_bytes(prepare.encoded(result))
    save()
    manifest=json.loads((CONTEXT/'manifest.json').read_bytes())
    for case in manifest['cases']:
        if case=='lifecycle-timeout':continue
        out=c.scan_case(case);runs.append(out);save()
        if out['execution']['status']!='succeeded' or out['cleanup']['status']!='clean' or not out['report']:
            raise ctl.Refused('fixed native/fault scan failed: '+case)
    timeout=c.scan_case('lifecycle-timeout');runs.append(timeout);save()
    if timeout['execution']['status']!='timed_out' or timeout['cleanup']['status']!='clean':raise ctl.Refused('real wall timeout failed')
    event=threading.Event();timer=threading.Timer(.6,event.set);timer.start()
    try:cancel=c.scan_case('lifecycle-timeout',cancel_event=event)
    finally:timer.cancel()
    runs.append(cancel);save()
    if cancel['execution']['status']!='cancelled' or cancel['cleanup']['status']!='clean':raise ctl.Refused('real cancellation failed')
    # Actual immutable scan reports: consumer binding tamper/expiry checks use the
    # real transport result plus deliberately modified copies, never fake success.
    clean=next(r['report']['report'] for r in runs if r['case_id']=='clean-first-scan')
    context={'binding_digest':clean['binding_digest'],'profile_digest':clean['profile_digest'],
             'covered_objects':clean['covered_objects'],'producer_verified':True,'cleanup_verified':True}
    if not usable(clean,**context):raise ctl.Refused('fresh real report rejected')
    tampered=copy.deepcopy(clean);tampered['binding_digest']='f'*64
    tampered['result_digest']=digest({k:v for k,v in tampered.items() if k!='result_digest'})
    if usable(tampered,**context):raise ctl.Refused('wrong binding accepted')
    if usable(clean,**dict(context,producer_verified=False)):raise ctl.Refused('untrusted producer accepted')
    before_rule=next(r['report']['report'] for r in runs if r['case_id']=='marker-before-rule-update')
    after_rule=next(r['report']['report'] for r in runs if r['case_id']=='marker-after-rule-update')
    if before_rule['verdict']!='pass' or after_rule['verdict']!='block' or before_rule['profile_digest']==after_rule['profile_digest']:
        raise ctl.Refused('actual demo rule update did not discover historical marker')
    from datetime import timedelta
    if usable(clean,**dict(context,now=datetime.fromisoformat(clean['expires_at']))):raise ctl.Refused('expired report accepted')
    if usable(before_rule,**dict(context,binding_digest=before_rule['binding_digest'],profile_digest=after_rule['profile_digest'],covered_objects=before_rule['covered_objects'])):
        raise ctl.Refused('old profile accepted')
    result['report_negative_checks']={'wrong_binding':'REJECTED','expired':'REJECTED','untrusted_producer':'REJECTED','old_rule_profile':'REJECTED',
                                      'kind':'modified copies of actual reports; consumer validation'}
    # Real stopped job + deliberate control-plane rm failure, not a daemon outage.
    original=c.runner
    def fail_remove(argv,**kw):
        if argv[3]=='rm':return subprocess.CompletedProcess(argv,1,'','fixed injected rm failure')
        return original(argv,**kw)
    c.runner=fail_remove
    try:
        c.scan_case('clean-first-scan')
        raise AssertionError('cleanup failure accepted')
    except ctl.Refused:
        if not (c.state/'paused.json').exists():raise
    finally:c.runner=original
    journal=json.loads((c.state/'journal.json').read_bytes())
    result['cleanup_failure']={'kind':'real container plus injected rm command failure','journal':journal,'new_job_refused':False}
    try:c.scan_case('clean-first-scan')
    except ctl.Refused:result['cleanup_failure']['new_job_refused']=True
    else:raise ctl.Refused('paused pool accepted job')
    result['cleanup_failure']['recovered']=c.startup_recover()
    if not result['cleanup_failure']['recovered']:raise ctl.Refused('cleanup failure left no recoverable job')
    save()
    # Prove the ORIGINAL B04 lifecycle can reclaim a D08 orphan after restart.
    env=secrets.token_hex(16);record={'environment_id':env,'job_id':'d08-restart','name':c.prefix+env}
    with c._lock():
        c._runtime_identity();c._docker(*c._create_scan_args(record,'clean-first-scan'))
    b=ctl.base.Controller(ctl.B04_CONFIG,ctl.STATE,bundle_root=ctl.B04_BUNDLE)
    result['restart_recovery']={'kind':'new original B04 controller instance; real stopped D08 orphan',
                                'recovered':b.startup_recover()}
    if len(result['restart_recovery']['recovered'])!=1:raise ctl.Refused('restart did not recover D08 orphan')
    final=c.scan_case('clean-first-scan');runs.append(final)
    if final['policy_status']!='pass':raise ctl.Refused('post-recovery job failed')
    after=platform()
    if after!=before:raise ctl.Refused('platform changed during scanning')
    if c._inventory():raise ctl.Refused('owned job residue')
    result.update(ok=True,platform_after=after,platform_unchanged_and_healthy=True,
                  remaining_owned_containers=0,shared_pause_cleared=not (c.state/'paused.json').exists(),
                  finished_at=datetime.now(timezone.utc).isoformat())
    save();return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','suite']);parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    if os.geteuid()!=0:raise SystemExit('trusted root required')
    if args.action=='prepare':
        data=prepare_runtime();args.report.write_bytes(prepare.encoded(data));print(json.dumps({'prepared':True,'image_id':data['activation']['image_id']}))
    else:
        data=suite(args.report);print(json.dumps({'ok':data['ok'],'runs':len(data['runs'])}))
