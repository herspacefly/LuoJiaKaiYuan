#!/usr/bin/env python3
"""Bounded disposable LFS capability probe. Never targets production.

Uses the locked Gitea image, SQLite and tmpfs; loopback HTTP is intentional
for this local experiment. This is not TLS, scanning or production acceptance.
"""
import argparse
import base64
import http.client
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import tempfile
import time
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
MAX_FILE_BYTES = 100_000_000


def verify(report_path, lfs_bin, seconds, protocol_only=False):
    if not 30 <= seconds <= 300:
        raise ValueError('seconds must be between 30 and 300')
    if not protocol_only and (lfs_bin is None or not lfs_bin.is_file()):
        raise ValueError('verified git-lfs binary required')
    # Reserve evidence without overwriting an earlier attempt.
    with report_path.open('x'):
        pass
    deadline = time.monotonic() + seconds
    name = 'luojia-lfs-' + secrets.token_hex(6)
    image = json.loads((ROOT / 'images.lock.json').read_text())['images']['gitea']['ref']
    report = {'scope': 'local disposable native LFS capability; NOT security acceptance',
              'image': image, 'container': name, 'checks': [], 'observations': {},
              'production_changed': False, 'transport': 'loopback HTTP',
              'database': 'disposable SQLite', 'result': 'FAIL',
              'client_mode': 'custom LFS HTTP probe; NOT standard git-lfs' if protocol_only else 'standard git-lfs',
              'probe_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    created = False
    redact = []
    def run(args, *, env=None, cwd=None, cleanup=False):
        remaining = 15 if cleanup else min(45, deadline-time.monotonic())
        if remaining <= 0:
            raise TimeoutError('experiment deadline')
        p = subprocess.run(args, capture_output=True, timeout=remaining, env=env, cwd=cwd)
        if p.returncode:
            message = p.stderr.decode(errors='replace')[-1800:]
            for secret in redact:
                message = message.replace(secret, '[REDACTED]')
            raise RuntimeError('command failed: ' + args[0] + ' exit=' + str(p.returncode) + ': ' + message)
        return p.stdout.decode().strip()
    def check(label, value):
        report['checks'].append({'id': label, 'result': 'PASS' if value else 'FAIL'})
        if not value:
            raise RuntimeError(label)
    try:
        with tempfile.TemporaryDirectory(prefix=name) as temp:
            temp = Path(temp)
            temp.chmod(0o755)
            config = temp / 'app.ini'
            with socket.socket() as reservation:
                reservation.bind(('127.0.0.1', 0))
                host_port = reservation.getsockname()[1]
            config.write_text(f'''APP_NAME = LFS disposable probe
RUN_USER = git
WORK_PATH = /var/lib/gitea
[database]
DB_TYPE = sqlite3
PATH = /var/lib/gitea/probe.db
[server]
HTTP_ADDR = 0.0.0.0
HTTP_PORT = 3000
ROOT_URL = http://127.0.0.1:{host_port}/
DISABLE_SSH = true
LFS_START_SERVER = true
LFS_JWT_SECRET = {secrets.token_urlsafe(32)}
LFS_MAX_FILE_SIZE = {MAX_FILE_BYTES}
[lfs]
PATH = /var/lib/gitea/lfs
[repository]
ROOT = /var/lib/gitea/repos
DEFAULT_BRANCH = main
MAX_CREATION_LIMIT = 5
DISABLE_HTTP_GIT = false
[security]
INSTALL_LOCK = true
SECRET_KEY = {secrets.token_hex(32)}
INTERNAL_TOKEN = {secrets.token_hex(32)}
DISABLE_GIT_HOOKS = true
DISABLE_WEBHOOKS = true
[service]
DISABLE_REGISTRATION = true
PASSWORD_COMPLEXITY = off
[actions]
ENABLED = false
[oauth2]
JWT_SECRET = {secrets.token_urlsafe(32)}
[git]
HOME_PATH = /var/lib/gitea/git-home
[log]
LEVEL = Warn
''')
            config.chmod(0o644)  # Only generated fixture secrets; removed after probe.
            run(['docker', 'create', '--name', name, '--platform', 'linux/amd64',
                 '--label', 'org.luojia.task=lfs-native-probe', '--user', '1000:1000',
                 '--read-only', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
                 '--memory', '768m', '--cpus', '1', '--pids-limit', '128',
                 '--tmpfs', '/tmp:size=128m,mode=1777',
                 '--tmpfs', '/var/lib/gitea:size=768m,uid=1000,gid=1000,mode=0700',
                 '-p', f'127.0.0.1:{host_port}:3000', '-v', str(config)+':/etc/gitea/app.ini:ro',
                 '--entrypoint', '/bin/sh', image, '-ec',
                 'mkdir -p /tmp/gitea; exec /usr/local/bin/gitea -c /etc/gitea/app.ini web'])
            created = True
            run(['docker', 'start', name])
            port = run(['docker', 'port', name, '3000/tcp']).split(':')[-1]
            origin = 'http://127.0.0.1:' + port
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            def request(method, path, payload=None, token=None):
                headers = {'Accept': 'application/vnd.git-lfs+json' if 'info/lfs' in path else 'application/json'}
                if token:
                    headers['Authorization'] = 'token ' + token
                    if 'info/lfs' in path:
                        headers['Authorization'] = 'Basic ' + base64.b64encode(('lfs-owner:'+token).encode()).decode()
                if payload is not None:
                    headers['Content-Type'] = 'application/vnd.git-lfs+json' if 'info/lfs' in path else 'application/json'
                req = urllib.request.Request(origin+path, method=method, headers=headers,
                    data=None if payload is None else json.dumps(payload).encode())
                timeout = min(10, max(0.1, deadline-time.monotonic()))
                try:
                    with opener.open(req, timeout=timeout) as response:
                        return response.status, response.read(2*1024*1024)
                except urllib.error.HTTPError as e:
                    return e.code, e.read(2*1024*1024)
            last_health = None
            while time.monotonic() < deadline:
                try:
                    last_health = request('GET', '/api/healthz')[0]
                    if last_health == 200:
                        break
                except OSError:
                    pass
                state = json.loads(run(['docker', 'inspect', '--format', '{{json .State}}', name]))
                if not state.get('Running'):
                    report['observations']['startup_container_state'] = {
                        'status': state.get('Status'), 'exit_code': state.get('ExitCode'),
                        'error': state.get('Error') or ''}
                    raise RuntimeError('container exited during startup')
                time.sleep(0.5)
            else:
                report['observations']['last_health_status'] = last_health
                raise RuntimeError('startup failed')
            cli = ['docker', 'exec', name, '/usr/local/bin/gitea', '-c', '/etc/gitea/app.ini', 'admin', 'user']
            run(cli+['create', '--username', 'lfs-owner', '--email', 'lfs@example.invalid',
                     '--random-password', '--must-change-password=false'])
            token = run(cli+['generate-access-token', '--username', 'lfs-owner',
                            '--token-name', 'probe', '--scopes', 'write:user,write:repository', '--raw'])
            redact.append(token)
            check('temporary-token-format', bool(re.fullmatch('[a-f0-9]{40}', token)))
            check('private-repository-created', request('POST', '/api/v1/user/repos',
                  {'name': 'large', 'private': True, 'auto_init': True, 'default_branch': 'main'}, token)[0] == 201)
            askpass = temp / 'askpass'
            askpass.write_text('#!/bin/sh\ncase "$1" in *Username*) printf "%s\\n" "lfs-owner";; *) printf "%s\\n" "$LFS_PROBE_TOKEN";; esac\n')
            askpass.chmod(0o700)
            env = dict(os.environ, HOME=str(temp), GIT_CONFIG_NOSYSTEM='1',
                       GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT='0',
                       GIT_ASKPASS=str(askpass), LFS_PROBE_TOKEN=token,
                       PATH=(str(lfs_bin.parent)+os.pathsep if lfs_bin else '')+os.environ['PATH'],
                       NO_PROXY='127.0.0.1,localhost', no_proxy='127.0.0.1,localhost')
            for key in ('GIT_TRACE', 'GIT_TRACE_CURL', 'GIT_CURL_VERBOSE'):
                env.pop(key, None)
            repo = temp / 'work'
            def git(*args, cwd=repo):
                return run(['git', '-c', 'credential.helper=', *args], env=env, cwd=cwd)
            report['client_version'] = 'NOT_RUN' if protocol_only else run([str(lfs_bin), 'version'], env=env)
            git('clone', origin+'/lfs-owner/large.git', str(repo), cwd=temp)
            if not protocol_only:
                git('lfs', 'install', '--local')
            git('config', 'user.name', 'LFS Probe')
            git('config', 'user.email', 'lfs@example.invalid')
            if protocol_only:
                (repo/'.gitattributes').write_text('*.bin filter=lfs diff=lfs merge=lfs -text\n')
            else:
                git('lfs', 'track', '*.bin')
            fixture = repo / 'sample.bin'
            digest = hashlib.sha256()
            block = b'LFS SAFE FIXTURE\n' * (1024*1024//17)
            # Exact size, deterministic harmless bytes; no repository code executes.
            remaining = MAX_FILE_BYTES
            with fixture.open('wb') as f:
                while remaining:
                    part = block[:min(remaining,len(block))]
                    f.write(part); digest.update(part); remaining -= len(part)
            oid = digest.hexdigest()
            report['fixture'] = {'size': fixture.stat().st_size, 'sha256': oid}
            batch_path='/lfs-owner/large.git/info/lfs/objects/batch'
            batch={'operation':'download','transfers':['basic'],'objects':[{'oid':oid,'size':MAX_FILE_BYTES}]}
            if protocol_only:
                status, raw=request('POST',batch_path,dict(batch,operation='upload'),token)
                try:
                    batch_reply = json.loads(raw)
                    first = (batch_reply.get('objects') or [{}])[0]
                    report['observations']['batch_upload'] = {
                        'status': status,
                        'has_upload_action': 'upload' in first.get('actions', {}),
                        'object_error': first.get('error'),
                        'message': batch_reply.get('message'),
                    }
                except (ValueError, TypeError):
                    report['observations']['batch_upload'] = {
                        'status': status, 'json': False, 'body_size': len(raw)}
                check('native-batch-upload',status==200)
                obj=batch_reply['objects'][0]
                action=obj['actions']['upload']
                url=urllib.parse.urlsplit(action['href'])
                check('upload-action-same-origin',url.scheme=='http' and url.hostname=='127.0.0.1' and url.port==int(port))
                conn=http.client.HTTPConnection('127.0.0.1',int(port),timeout=min(30,max(1,deadline-time.monotonic())))
                target=urllib.parse.urlunsplit(('', '', url.path, url.query, ''))
                conn.putrequest('PUT',target)
                headers=dict(action.get('header',{}))
                report['observations']['upload_action_header_names'] = sorted(headers)
                # Content framing belongs to this client.  Never replay a
                # transfer-encoding hint from a batch action alongside the
                # exact Content-Length, which would make the server parse the
                # raw fixture bytes as HTTP chunks.
                headers.pop('Transfer-Encoding', None)
                headers.pop('transfer-encoding', None)
                headers.setdefault('Authorization','Basic '+base64.b64encode(('lfs-owner:'+token).encode()).decode())
                headers['Content-Length']=str(MAX_FILE_BYTES)
                for k,v in headers.items(): conn.putheader(k,v)
                conn.endheaders()
                with fixture.open('rb') as f:
                    for chunk in iter(lambda:f.read(1024*1024),b''): conn.send(chunk)
                response=conn.getresponse(); response.read(); status=response.status; conn.close()
                check('native-stream-upload-100mb',status in (200,201,202,204))
                fixture.write_text('version https://git-lfs.github.com/spec/v1\noid sha256:'+oid+'\nsize '+str(MAX_FILE_BYTES)+'\n')
            git('add', '.gitattributes', 'sample.bin')
            git('commit', '-m', 'test: add harmless LFS fixture')
            pointer = git('show', 'HEAD:sample.bin')
            check('git-stores-pointer', 'oid sha256:'+oid in pointer and 'size '+str(MAX_FILE_BYTES) in pointer and len(pointer)<1024)
            if not protocol_only:
                git('lfs', 'push', '--all', 'origin')
            status, raw = request('POST','/lfs-owner/large.git/info/lfs/objects/batch',batch,token)
            body = json.loads(raw) if status == 200 else {}
            objects = body.get('objects', [])
            report['observations']['download_action_before_git_ref_push'] = bool(objects and 'download' in objects[0].get('actions',{}))
            # This observation is deliberately not labelled security PASS.
            git('push', 'origin', 'main')
            check('git-ref-pushed', True)
            clone = temp / 'fresh'
            git('clone', origin+'/lfs-owner/large.git', str(clone), cwd=temp)
            received = hashlib.sha256()
            if protocol_only:
                check('fresh-clone-pointer', 'oid sha256:'+oid in (clone/'sample.bin').read_text())
                status,raw=request('POST',batch_path,batch,token)
                check('native-batch-download',status==200)
                action=json.loads(raw)['objects'][0]['actions']['download']
                url=urllib.parse.urlsplit(action['href'])
                check('download-action-same-origin',url.scheme=='http' and url.hostname=='127.0.0.1' and url.port==int(port))
                headers=dict(action.get('header',{}))
                headers.setdefault('Authorization','Basic '+base64.b64encode(('lfs-owner:'+token).encode()).decode())
                total=0
                with opener.open(urllib.request.Request(action['href'],headers=headers),timeout=20) as f:
                    for chunk in iter(lambda:f.read(1024*1024),b''):
                        received.update(chunk); total+=len(chunk)
                check('native-download-size-and-hash',total==MAX_FILE_BYTES and received.hexdigest()==oid)
            else:
                # The probe deliberately disables the user's global Git config,
                # so a fresh clone cannot inherit globally installed LFS filter
                # definitions.  Install them in this clone only, then exercise
                # the standard pull path without changing the host config.
                git('lfs', 'install', '--local', cwd=clone)
                git('lfs', 'pull', cwd=clone)
                with (clone/'sample.bin').open('rb') as f:
                    for chunk in iter(lambda:f.read(1024*1024), b''):
                        received.update(chunk)
                check('fresh-clone-size-and-hash', (clone/'sample.bin').stat().st_size==MAX_FILE_BYTES and received.hexdigest()==oid)
            status, raw = request('POST','/lfs-owner/large.git/info/lfs/objects/batch',batch)
            check('anonymous-private-lfs-denied', status in (401,403,404))
            report['result'] = 'PASS_CAPABILITY_ONLY'
    except Exception as e:
        report['failure'] = str(e) if isinstance(e,RuntimeError) else type(e).__name__
        if created:
            try:
                logs=run(['docker','logs','--tail','20',name],cleanup=True)
                logs=re.sub(r'[A-Za-z0-9_+/=-]{40,}','[REDACTED_LONG_VALUE]',logs)
                for secret in redact: logs=logs.replace(secret,'[REDACTED]')
                report['diagnostic_tail']=logs[-3000:]
            except Exception:
                report['diagnostic_tail']='UNAVAILABLE'
    finally:
        if created:
            try:
                owner = run(['docker','inspect','--format','{{index .Config.Labels "org.luojia.task"}}',name],cleanup=True)
                if owner != 'lfs-native-probe':
                    raise RuntimeError('container identity mismatch')
                run(['docker','rm','-f',name],cleanup=True)
                report['cleanup']='PASS'
            except Exception:
                report['cleanup']='FAIL'; report['result']='FAIL'
        report['checked_at_utc']=datetime.now(timezone.utc).isoformat()
        report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report,ensure_ascii=False))
    return 0 if report['result']=='PASS_CAPABILITY_ONLY' else 1


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--git-lfs',type=Path)
    p.add_argument('--protocol-only',action='store_true')
    p.add_argument('--seconds',type=int,default=180)
    a=p.parse_args()
    raise SystemExit(verify(a.report.resolve(),a.git_lfs.resolve() if a.git_lfs else None,a.seconds,a.protocol_only))
