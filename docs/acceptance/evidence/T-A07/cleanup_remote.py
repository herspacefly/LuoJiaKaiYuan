"""Delete only the exact reviewed A07 temporary paths after verified export."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import urllib.request

sys.path.insert(0, '/opt/luojia/b04-demo/infra/runner')
import demo

assert os.getuid() == 0
plan_file = Path('/tmp/luojia-a07-cleanup-plan.json')
raw = plan_file.read_bytes()
assert hashlib.sha256(raw).hexdigest() == sys.argv[1]
plan = json.loads(raw)
assert plan['task_id'] == 'T-A07'
paths = list(plan['source_trees']) + plan['task_directories'] + plan['task_files']
assert len(paths) == len(set(paths)) == 15
for text in paths:
    p = Path(text)
    assert p.parent == Path('/tmp') and p.name.startswith('luojia-')
    assert p.exists() and not p.is_symlink() and p.lstat().st_uid == 0
    if p.is_dir():
        assert p.lstat().st_mode & 0o077 == 0
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        mount = line.split()[4].replace('\\040', ' ')
        assert mount != text and not mount.startswith(text + '/')
for path, expected in plan['source_trees'].items():
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=path, text=True).strip() == expected
    assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=path, text=True).strip()
for path, expected in plan['exported_evidence_sha256'].items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected
_, before = demo.platform_snapshot()
assert {k: v['id'] for k, v in before.items()} == plan['platform_ids']
private = ['docker', '--host', 'unix:///run/luojia-b04/docker.sock']
assert not demo.run(private + ['ps', '-aq']).split()
assert not demo.run(['docker', '--host', 'unix:///var/run/docker.sock', 'ps', '-aq',
                     '--filter', 'label=org.luojia.b08.owner=t-b08-fixed-demo']).split()
target = Path('/opt/luojia/b04-demo/infra/runner/lifecycle.py')
assert hashlib.sha256(target.read_bytes()).hexdigest() == plan['runtime_lifecycle_sha256']
for path in paths:
    p = Path(path)
    if p.is_dir(): shutil.rmtree(p)
    else: p.unlink()
_, after = demo.platform_snapshot()
assert before == after and not demo.run(private + ['ps', '-aq']).split()
assert all(not Path(path).exists() for path in paths)
pem = demo.run(['docker', '--host', 'unix:///var/run/docker.sock', 'exec', after['caddy']['id'],
                'cat', '/data/caddy/pki/authorities/local/root.crt'])
assert pem.startswith('-----BEGIN CERTIFICATE-----') and 'PRIVATE KEY' not in pem
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
    urllib.request.HTTPSHandler(context=ssl.create_default_context(cadata=pem)))
with opener.open('https://localhost:8443/api/healthz', timeout=8) as response:
    assert response.status == 200
result = {'result': 'PASS', 'task_id': 'T-A07', 'plan_sha256': sys.argv[1], 'removed': paths,
          'exported_report_hashes_verified': len(plan['exported_evidence_sha256']),
          'original_platform_preserved_and_healthy': True, 'https_status': 200,
          'runtime_remaining': [], 'runtime_lifecycle_sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
          'preserved': plan['preserve']}
output = Path('/tmp/luojia-a07-cleanup-result.json')
assert not output.exists()
output.write_text(json.dumps(result, indent=2) + '\n'); output.chmod(0o600)
print(json.dumps({'result': 'PASS', 'removed_count': len(paths), 'https_status': 200}))
