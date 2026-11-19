#!/usr/bin/env python3
"""Read-only whitelisted provenance, runtime identity and shared-host headroom."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

CORE_FILES = ('admission.py', 'lifecycle.py', 'manage.py', 'probe.py', 'restart_probe.py',
         'isolation-policy.json', 'admission-policy.json', 'Dockerfile.probe', 'base-image.lock.json')
B04_FILES = CORE_FILES + ('demo.py', 'setup_runtime.py', 'runtime_network.py', 'runtime/daemon.json',
    'runtime/luojia-b04-docker.service', 'runtime/containerd.toml', 'runtime/luojia-b04-containerd.service',
    'runtime/luojia-b04-recover.service', 'runtime/luojia-b04.slice', r'runtime/var-lib-luojia\x2db04.mount')
B05_FILES = CORE_FILES + (
         'actions_demo.py', 'actions_suite.py', 'actions_policy.py', 'actions_rpc.py', 'actions_samples.py',
         'Dockerfile.actions-sample', 'requirements-actions.lock', 'controller-dependency.lock.json', 'actions_install.py')


def command(args):
    p = subprocess.run(args, capture_output=True, text=True, timeout=10,
                       env={'PATH': '/usr/local/bin:/usr/bin:/bin'})
    if p.returncode:
        raise RuntimeError('environment check failed: ' + args[0])
    return p.stdout.strip()


def collect(runner_root=None):
    if os.geteuid() != 0 or not Path('/opt/luojia/b04-platform/b04-platform-receipt.json').is_file():
        raise RuntimeError('designated demo server required')
    hashes = {}
    roots = {}
    for deployment, files in (('b04-demo', B04_FILES), ('b05-demo', B05_FILES)):
        source = ((runner_root or Path('/opt/luojia/d04-review-20261116-final/b05'))
                  if deployment == 'b05-demo'
                  else Path('/opt/luojia', deployment))
        root = source / 'infra/runner'
        roots[deployment] = str(root)
        hashes[deployment] = {name: hashlib.sha256((root/name).read_bytes()).hexdigest()
                              for name in files}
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
    group = command(['systemctl', 'show', 'luojia-b04.slice', '--property=ControlGroup', '--value'])
    if not re.fullmatch(r'/(?:[A-Za-z0-9_.-]+/)*luojia-b04\.slice', group):
        raise RuntimeError('unexpected execution slice control group')
    for controller, filename in (('memory', 'memory.limit_in_bytes'), ('cpu', 'cpu.cfs_quota_us'),
                                  ('cpu', 'cpu.cfs_period_us'), ('pids', 'pids.max')):
        path = Path('/sys/fs/cgroup', controller, group.lstrip('/'), filename)
        if path.is_file():
            actual[controller + '/' + filename] = path.read_text().strip()
    meminfo = dict((line.split(':')[0], int(line.split()[1])) for line in Path('/proc/meminfo').read_text().splitlines())
    remaining = command(['docker', '--host', 'unix:///run/luojia-b04/docker.sock', 'ps', '-aq']).split()
    disk = os.statvfs('/var/lib/luojia-b04')
    return {'version': 'd04-environment-v1', 'collector_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'observed_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
            'runtime':info, 'source_sha256':hashes, 'source_roots': roots, 'execution_slice':units.splitlines(),
            'execution_slice_cgroup': actual,
            'execution_slice_control_group': group,
            'memory_available_bytes':meminfo['MemAvailable']*1024,
            'execution_disk':{'total_bytes':disk.f_blocks*disk.f_frsize,'available_bytes':disk.f_bavail*disk.f_frsize},
            'runtime_remaining':remaining,
            'runner_sha256':hashlib.sha256((Path(roots['b05-demo']).parents[1]/'.local/gitea-runner-6.0.0').read_bytes()).hexdigest()}


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--runner-root', type=Path, help='Explicit current task-owned source export; read-only hashing')
    args=parser.parse_args()
    output=collect(args.runner_root)
    fd=os.open(args.report,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'w') as f:
        json.dump(output,f,indent=2);f.write('\n')
    print(json.dumps({'observed':True,'remaining':len(output['runtime_remaining'])}))
