"""Activate only the new route/script, preserving the live office/LFS/theme setup."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import socket
import subprocess
import time


GITEA = 'luojia-b02-a8a11e8d-gitea-1'
CADDY = 'luojia-b02-a8a11e8d-caddy-1'


def restart_and_wait(name):
    subprocess.run(['docker', 'restart', name], stdout=subprocess.DEVNULL, check=True)
    for _ in range(60):
        value = json.loads(subprocess.check_output(['docker', 'inspect', name]))[0]
        if value['State'].get('Health', {}).get('Status') == 'healthy':
            return
        time.sleep(1)
    raise RuntimeError('Service did not become healthy: ' + name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--platform-dir', required=True)
    parser.add_argument('--deployment-dir', required=True)
    parser.add_argument('--asset', required=True)
    args = parser.parse_args()
    platform = Path(args.platform_dir)
    deployment = Path(args.deployment_dir)
    backup = Path((deployment / 'backup-path').read_text().strip())
    manifest = json.loads((backup / 'manifest.json').read_text())
    for relative, digest in manifest['before_sha256'].items():
        if hashlib.sha256((platform / relative).read_bytes()).hexdigest() != digest:
            raise RuntimeError('Live file changed since backup; do not overwrite: ' + relative)
    caddy = platform / '.local/office.Caddyfile'
    footer = platform / 'gitea-custom/templates/custom/footer.tmpl'
    marker = '\thandle {\n\t\treverse_proxy gitea:3000 {'
    current = caddy.read_text()
    if current.count(marker) != 1 or 'repository_sync' in current:
        raise RuntimeError('Unexpected live Caddy structure')
    route = '''\t@repository_sync path_regexp repository_sync ^/api/(repos/[0-9]+/sync|tasks/[A-Za-z0-9_-]+/status)$
\thandle @repository_sync {
\t\trequest_body {
\t\t\tmax_size 8KB
\t\t}
\t\treverse_proxy unix//run/luojia-chat/repository-sync/api.sock {
\t\t\theader_up -Cookie
\t\t\theader_up -X-WEBAUTH-USER
\t\t\theader_up -X-Forwarded-User
\t\t}
\t}
'''
    candidate = deployment / 'candidate.Caddyfile'
    candidate.write_text(current.replace(marker, route + marker))
    candidate.chmod(0o600)
    # docker cp refuses a read-only rootfs, including its writable tmpfs mounts.
    # Write through the container process into the already approved /tmp tmpfs.
    subprocess.run(['docker', 'exec', '-i', CADDY, 'sh', '-c', 'umask 077; cat > /tmp/repository-services.Caddyfile'], input=candidate.read_bytes(), check=True)
    validation = subprocess.run(['docker', 'exec', CADDY, 'caddy', 'validate', '--config', '/tmp/repository-services.Caddyfile', '--adapter', 'caddyfile'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    (deployment / 'caddy-validation.log').write_bytes(validation.stdout + validation.stderr)
    (deployment / 'caddy-validation.log').chmod(0o600)
    if validation.returncode:
        raise RuntimeError('Candidate proxy validation failed; live configuration untouched')
    with socket.socket(socket.AF_UNIX) as probe:
        probe.settimeout(3)
        probe.connect('/run/luojia-chat/repository-sync/api.sock')
        probe.sendall(('GET /api/tasks/' + 'a' * 24 + '/status HTTP/1.0\r\nHost: 121.199.46.119:18443\r\n\r\n').encode())
        if b'401' not in probe.recv(128).split(b'\r\n')[0]:
            raise RuntimeError('API socket is not ready')
    addition = '''{{if and .Repository (.Permission.CanWrite ctx.Consts.RepoUnitTypeCode)}}
<script nonce="{{ctx.CspScriptNonce}}" src="{{AppSubUrl}}/assets/luojia-sync-fork.js?v=2" data-luojia-sync-repo="{{.Repository.ID}}" data-app-sub-url="{{AppSubUrl}}" data-archived="{{.Repository.IsArchived}}" data-mirror="{{.Repository.IsMirror}}" defer></script>
{{end}}
'''
    asset = platform / 'gitea-custom/public/assets/luojia-sync-fork.js'
    try:
        asset.write_bytes(Path(args.asset).read_bytes())
        asset.chmod(0o644)
        # In-place writes preserve the inode of the existing Caddy bind mount.
        caddy.write_bytes(candidate.read_bytes())
        footer.write_text(footer.read_text() + '\n' + addition)
        restart_and_wait(CADDY)
        restart_and_wait(GITEA)
    except BaseException:
        caddy.write_bytes((backup / '.local/office.Caddyfile').read_bytes())
        footer.write_bytes((backup / 'gitea-custom/templates/custom/footer.tmpl').read_bytes())
        if manifest['asset_preexisted']:
            asset.write_bytes((backup / 'luojia-sync-fork.js').read_bytes())
        elif asset.exists():
            asset.unlink()
        restart_and_wait(CADDY)
        restart_and_wait(GITEA)
        raise
    print(json.dumps({'enabled': True, 'gitea': 'healthy', 'caddy': 'healthy', 'original_footer_preserved': True, 'backup': str(backup)}))


if __name__ == '__main__':
    main()
