#!/usr/bin/env python3
"""Read-only whitelisted provenance, runtime identity and shared-host headroom."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

FILES = ('admission.py', 'lifecycle.py', 'manage.py', 'probe.py', 'restart_probe.py',
         'isolation-policy.json', 'admission-policy.json', 'Dockerfile.probe', 'base-image.lock.json',
         'actions_demo.py', 'actions_suite.py', 'actions_policy.py', 'actions_rpc.py', 'actions_samples.py',
         'Dockerfile.actions-sample', 'requirements-actions.lock', 'controller-dependency.lock.json', 'actions_install.py')


def command(args):
    p = subprocess.run(args, capture_output=True, text=True, timeout=10,
                       env={'PATH': '/usr/local/bin:/usr/bin:/bin'})
    if p.returncode:
        raise RuntimeError('environment check failed: ' + args[0])
    return p.stdout.strip()


def collect():
    if os.geteuid() != 0 or not Path('/opt/luojia/b04-platform/b04-platform-receipt.json').is_file():
        raise RuntimeError('designated demo server required')
    hashes = {}
    roots = {}
    for deployment in ('b04-demo', 'b05-demo'):
        source = (Path('/opt/luojia/d04-review-20261115/b05')
                  if deployment == 'b05-demo' and Path('/opt/luojia/d04-review-20261115/b05').is_dir()
                  else Path('/opt/luojia', deployment))
        root = source / 'infra/runner'
        roots[deployment] = str(root)
        hashes[deployment] = {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
                              for name in FILES if (root/name).is_file()}
    info = {}
    for name, socket in [('platform', 'unix:///var/run/docker.sock'), ('execution', 'unix:///run/luojia-b04/docker.sock')]:
        value = json.loads(command(['docker', '--host', socket, 'info', '--format', '{{json .}}']))
        info[name] = {k: value.get(k) for k in ('ID', 'ServerVersion', 'DockerRootDir', 'Containerd',
                                               'CgroupVersion', 'SecurityOptions')}
    if info['platform']['ID'] == info['execution']['ID']:
        raise RuntimeError('shared runtime identity')
    if info['execution']['Containerd'] != {'Address':'/run/luojia-b04/containerd.sock',
            'Namespaces':{'Containers':'luojia-b04','Plugins':'luojia-b04-plugins'}}:
        raise RuntimeError('execution containerd drift')
    units = command(['systemctl', 'show', 'luojia-b04.slice', '--property=MemoryMax', '--property=MemoryLimit', '--property=CPUQuotaPerSecUSec',
                     '--property=TasksMax'])
    actual = {}
    for controller, filename in (('memory', 'memory.limit_in_bytes'), ('cpu', 'cpu.cfs_quota_us'),
                                  ('cpu', 'cpu.cfs_period_us'), ('pids', 'pids.max')):
        path = Path('/sys/fs/cgroup', controller, 'luojia-b04.slice', filename)
        if path.is_file():
            actual[controller + '/' + filename] = path.read_text().strip()
    meminfo = dict((line.split(':')[0], int(line.split()[1])) for line in Path('/proc/meminfo').read_text().splitlines())
    remaining = command(['docker', '--host', 'unix:///run/luojia-b04/docker.sock', 'ps', '-aq']).split()
    disk = os.statvfs('/var/lib/luojia-b04')
    return {'version': 'd04-environment-v1', 'collector_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'observed_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
            'runtime':info, 'source_sha256':hashes, 'source_roots': roots, 'execution_slice':units.splitlines(),
            'execution_slice_cgroup': actual,
            'memory_available_bytes':meminfo['MemAvailable']*1024,
            'execution_disk':{'total_bytes':disk.f_blocks*disk.f_frsize,'available_bytes':disk.f_bavail*disk.f_frsize},
            'runtime_remaining':remaining,
            'runner_sha256':hashlib.sha256((Path(roots['b05-demo']).parents[1]/'.local/gitea-runner-6.0.0').read_bytes()).hexdigest()}


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    output=collect()
    fd=os.open(args.report,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as f:
        json.dump(output,f,indent=2);f.write('\n')
    print(json.dumps({'observed':True,'remaining':len(output['runtime_remaining'])}))
