#!/usr/bin/env python3
"""One-time task-owned unit migration; no platform service is stopped."""
import hashlib,json,shutil,subprocess
from pathlib import Path
root=Path('/opt/luojia/b04-demo/infra/runner')
old_hash='6f9f224736e3431dbead4ee538ae47c759f07fc80153723cbd951a0ba9d1882a'
def run(args):
    return subprocess.check_output(args,text=True).strip()
assert not run(['docker','--host','unix:///run/luojia-b04/docker.sock','ps','-aq'])
unit=Path('/etc/systemd/system/luojia-b04-docker.service')
assert hashlib.sha256(unit.read_bytes()).hexdigest()==old_hash
history=Path('/opt/luojia/b04-demo/history')
history.mkdir(exist_ok=True,mode=0o700)
for name in ('cohost-suite.json','deployment.json','failure-closed.json','runtime-receipt.json','restart.log'):
    source=Path('/opt/luojia/b04-demo')/name
    if source.exists():
        target=history/('initial-'+name)
        assert not target.exists()
        shutil.copyfile(source,target)
run(['systemctl','stop','luojia-b04-docker.service'])
shutil.copyfile(root/'runtime/luojia-b04-docker.service',unit)
unit.chmod(0o644)
run(['/usr/bin/containerd','--config',str(root/'runtime/containerd.toml'),'config','dump'])
run(['/usr/bin/dockerd','--validate','--config-file',str(root/'runtime/daemon.json')])
print('PASS: exact owned unit upgraded; original reports retained; runtime configs parsed')
