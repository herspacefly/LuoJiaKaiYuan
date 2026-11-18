"""Root-only D05 preparation and actual fixed-case verification on the demo server.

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
        review.get('conclusion')!='PASS_FOR_FIXED_CANDIDATE_EXPERIMENT' or review.get('unresolved_findings')!=[] or
        review.get('review_mode')!='candidate_author_review_not_acceptance'):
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
                               '--label','org.luojia.d05-source='+source,
                               '--label','org.luojia.d05-manifest='+mh,
                               '--iidfile',str(iid),str(CONTEXT)],capture_output=True,text=True,timeout=240,env=env)
        (LOCAL/'image-build.txt').write_text(result.stdout+result.stderr)
        if result.returncode:raise ctl.Refused('fixed scanner image build failed')
        image_id=iid.read_text().strip()
        if not ctl.base.SHA.fullmatch(image_id):raise ctl.Refused('image ID invalid')
        before=platform();targets=targets_and_positive_control(before)
        activation={'version':'d05-activation-v1','source_commit':source,'manifest_sha256':mh,
                    'image_id':image_id,'base_image_id':BASE_ID,'review_mode':review['review_mode'],
                    'review_record_sha256':prepare.sha(review_raw),'denial_targets':targets}
        (LOCAL/'activation.json').write_bytes(prepare.encoded(activation));(LOCAL/'activation.json').chmod(0o600)
    c=controller();c._admit_scan(next(iter(manifest['cases'])));c._preflight()
    return {'date':datetime.now(timezone.utc).isoformat(),'prepared':True,'activation':activation,
            'runtime':{k:info[k] for k in ['ID','DockerRootDir','Containerd','ServerVersion','CgroupVersion']},
            'platform':before,'control_plane_database_and_admin_positive':True}


def controller(**kwargs):
    return ctl.Controller(LOCAL/'activation.json',CONTEXT,bundle_root=ctl.B04_BUNDLE,**kwargs)


def suite(report_path):
    before=platform();c=controller()
    result={'version':'d05-real-suite-v1','source_commit':c.activation['source_commit'],
        'image_id':c.activation['image_id'],'started_at':datetime.now(timezone.utc).isoformat(),
        'platform_before':before,'runs':[],'ok':False,
        'scope':'D03 fixed harmless candidate experiment; real Semgrep, synthetic intelligence, no gate permit'}
    def save():Path(report_path).write_bytes(prepare.encoded(result))
    save()
    if c._inventory() or (c.state/'paused.json').exists():raise ctl.Refused('pool not idle')
    for case in c._admit_scan('lj-py-sql-negative') and c.manifest['cases']:
        out=c.scan_case(case);result['runs'].append(out);save()
        if out['execution']['status']!='succeeded' or out['cleanup']['status']!='clean' or not out['report']:
            raise ctl.Refused('fixed scan failed: '+case)
    result['platform_after']=platform()
    result['residue']=c._inventory()
    result['ok']=before==result['platform_after'] and not result['residue']
    result['completed_at']=datetime.now(timezone.utc).isoformat();save()
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['prepare','suite']);parser.add_argument('--report',required=True)
    args=parser.parse_args()
    if os.geteuid()!=0:raise ctl.Refused('trusted root control plane required')
    value=prepare_runtime() if args.action=='prepare' else suite(args.report)
    Path(args.report).write_bytes(prepare.encoded(value))
    print(json.dumps({'ok':value.get('ok',value.get('prepared',False)),'report':args.report}))


if __name__=='__main__': main()
