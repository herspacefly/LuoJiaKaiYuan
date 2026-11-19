"""Read-only final health, source, network and task-residue verification."""
import hashlib
import json
import os
from pathlib import Path
import ssl
import subprocess
import sys
import time
import urllib.request

CONTROL = Path('/tmp/luojia-a07-final-114b7282')
TREE = Path('/tmp/luojia-d04-a07-final-114b7282')
sys.path.insert(0, str(TREE / 'infra/runner'))
import demo
import restart_probe as guard

assert os.getuid() == 0 and not (CONTROL / 'postflight.json').exists()
execution = json.loads((CONTROL / 'execution.json').read_bytes())
assert execution['result'] == 'PASS'
result = {'result': 'FAIL', 'source_commit': execution['source_commit'],
          'access': 'Workbench', 'commands': [], 'checked_at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}


def run(argv):
    result['commands'].append(argv)
    return demo.run(argv, timeout=15)


try:
    project, platform = demo.platform_snapshot()
    previous = json.loads((CONTROL / 'd04.json').read_bytes())
    result['network_differences'] = guard.network_diff(previous['host_network']['after'], guard.collect_settled_network_snapshot())
    assert result['network_differences'] == []
    ca = CONTROL / 'public-platform-ca.crt'
    pem = run(['docker', '--host', 'unix:///var/run/docker.sock', 'exec', platform['caddy']['id'],
               'cat', '/data/caddy/pki/authorities/local/root.crt'])
    assert pem.startswith('-----BEGIN CERTIFICATE-----') and 'PRIVATE KEY' not in pem
    ca.write_text(pem + '\n'); ca.chmod(0o600)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=str(ca))))
    with opener.open('https://localhost:8443/api/healthz', timeout=8) as response:
        result['https_health'] = {'status': response.status, 'body': json.loads(response.read(65536)),
                                 'ca_sha256': hashlib.sha256(ca.read_bytes()).hexdigest()}
        assert response.status == 200
    result['platform'] = platform
    result['runtime_remaining'] = run(['docker', '--host', 'unix:///run/luojia-b04/docker.sock', 'ps', '-aq']).split()
    result['b08_fixture_residue'] = run(['docker', '--host', 'unix:///var/run/docker.sock', 'ps', '-aq',
                                      '--filter', 'label=org.luojia.b08.owner=t-b08-fixed-demo']).split()
    result['b04_paused'] = Path('/var/lib/luojia-b04-controller/paused.json').exists()
    result['private_bridge_phase'] = json.loads(Path('/var/lib/luojia-b04-network/bridge.json').read_bytes())['phase']
    result['services'] = {name: run(['systemctl', 'is-active', name]).strip()
                          for name in ('docker', 'luojia-b04-docker', 'luojia-b04-containerd')}
    assert not result['runtime_remaining'] and not result['b08_fixture_residue'] and not result['b04_paused']
    assert result['private_bridge_phase'] == 'active' and all(x == 'active' for x in result['services'].values())
    target = Path('/opt/luojia/b04-demo/infra/runner/lifecycle.py')
    info = target.lstat()
    result['runtime_lifecycle_metadata'] = {'uid': info.st_uid, 'gid': info.st_gid, 'mode': oct(info.st_mode & 0o777)}
    assert info.st_uid == 0 and info.st_mode & 0o022 == 0 and not target.is_symlink()
    result['runtime_lifecycle_sha256'] = hashlib.sha256(target.read_bytes()).hexdigest()
    assert result['runtime_lifecycle_sha256'] == hashlib.sha256((TREE / 'infra/runner/lifecycle.py').read_bytes()).hexdigest()
    result['result'] = 'PASS'
finally:
    (CONTROL / 'postflight.json').write_text(json.dumps(result, indent=2) + '\n')
    (CONTROL / 'postflight.json').chmod(0o600)
print(json.dumps({'result': result['result']}))
