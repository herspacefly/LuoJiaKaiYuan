"""Disposable, fixed-input C07 capability experiment on the reviewed B04 daemon.

This is a trusted operator harness, never an uploaded job, scanner, or production
controller. All API/Git traffic stays on the disposable container's loopback.
"""
from __future__ import annotations
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import subprocess
import time

IMAGE = 'sha256:d60f400a84b1b4d8483d494f4e77d17aba9765ef072e3ccfe42399a53e0ffb76'
SOCKET = 'unix:///run/luojia-b04/docker.sock'
ALLOW = 'ee350fdff5b2ae4ce6d6ea7c194967ff1eb116cd'
DENY = 'b32bf3bf6789316112b13236833ca4340c32b822'
OWNER = 'luojia-c07-capability'
LABEL = 'org.luojia.c07.owner'
REPO_ROOT = '/var/lib/gitea/git/repositories/c07-admin/'

class Refused(Exception):
    pass

def require(condition, code):
    if not condition:
        raise Refused(code)

def curl_config(method, path, username, password, payload=None):
    require(path.startswith('/') and '\n' not in path and '\r' not in path, 'BAD_API_PATH')
    values = {'url': 'http://127.0.0.1:3000'+path, 'request': method,
              'user': username+':'+password, 'max-time': '15', 'write-out': '\\n%{http_code}'}
    lines = ['silent', 'show-error', 'noproxy = "*"']
    for key, value in values.items():
        lines.append(key+' = '+json.dumps(value))
    if payload is not None:
        lines.extend(['header = "Content-Type: application/json"',
                      'data = '+json.dumps(json.dumps(payload, separators=(',', ':')))])
    return ('\n'.join(lines)+'\n').encode()

def configuration():
    return f'''APP_NAME = C07 disposable capability experiment
RUN_USER = git
WORK_PATH = /var/lib/gitea
[database]
DB_TYPE = sqlite3
PATH = /var/lib/gitea/c07.db
[server]
HTTP_ADDR = 127.0.0.1
HTTP_PORT = 3000
ROOT_URL = http://127.0.0.1:3000/
DISABLE_SSH = true
LFS_START_SERVER = false
[repository]
ROOT = /var/lib/gitea/git/repositories
DEFAULT_BRANCH = main
DISABLE_HTTP_GIT = false
DISABLE_MIGRATIONS = true
ENABLE_PUSH_CREATE_USER = false
ENABLE_PUSH_CREATE_ORG = false
DISABLED_REPO_UNITS = repo.wiki,repo.packages,repo.actions
[security]
INSTALL_LOCK = true
SECRET_KEY = {secrets.token_hex(32)}
INTERNAL_TOKEN = {secrets.token_hex(32)}
DISABLE_GIT_HOOKS = true
DISABLE_WEBHOOKS = true
[service]
DISABLE_REGISTRATION = true
REQUIRE_SIGNIN_VIEW = true
PASSWORD_COMPLEXITY = off
[session]
PROVIDER = memory
[attachment]
ENABLED = false
[packages]
ENABLED = false
[actions]
ENABLED = false
[mirror]
ENABLED = false
[log]
MODE = console
LEVEL = Warn
'''

def fixed_hook():
    # Only these inert, manifest-pinned objects are evaluated. This is deliberately
    # a capability probe and not the D08 scanner implementation.
    return f'''#!/bin/sh
blocked=0
while read -r old new ref; do
  printf '%s %s %s\\n' "$old" "$new" "$ref" >> /tmp/c07-receipts.log
  if git merge-base --is-ancestor {DENY} "$new" 2>/dev/null; then blocked=1; fi
done
if [ "$blocked" = 1 ]; then echo C07_FIXED_HISTORY_DENY >&2; exit 1; fi
exit 0
'''

def race_hook():
    # Deliberately incomplete read-before-update experiment, never deployment policy.
    return f'''#!/bin/sh
while read -r old new ref; do
  if [ "$ref" = refs/heads/race-target ]; then
    [ "$(git rev-parse refs/heads/race-head)" = {ALLOW} ] || exit 1
    : > /tmp/c07-race-ready
    count=0
    while [ ! -f /tmp/c07-race-release ]; do
      count=$((count+1)); [ "$count" -le 100 ] || exit 1; sleep .1
    done
  fi
done
exit 0
'''

class Experiment:
    def __init__(self, daemon_id, fixture_pack, admission=None):
        self.daemon_id = daemon_id
        self.fixture_pack = Path(fixture_pack)
        self.admission = None if admission is None else Path(admission)
        self.name = 'luojia-c07-'+secrets.token_hex(6)
        self.passwords = {name: secrets.token_urlsafe(24)+'aA1!' for name in ('c07-admin', 'c07-writer')}
        self.created = False
        self.creation_attempted = False
        self.checks = []
        self.report = {'kind': 'real_integration', 'scope': 'single-server-fixed-inert-capability-experiment',
                       'result': 'FAIL', 'production_authorization': False, 'checks': self.checks,
                       'container': self.name, 'image_id': IMAGE, 'fixture_allow': ALLOW, 'fixture_deny': DENY}

    def command(self, args, data=None, timeout=45, success=True):
        try:
            p = subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               timeout=timeout, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise Refused('COMMAND_UNAVAILABLE_OR_TIMEOUT') from None
        require(len(p.stdout)+len(p.stderr) <= 4*1024*1024, 'COMMAND_OUTPUT_BUDGET')
        if success:
            require(p.returncode == 0, 'COMMAND_FAILED_'+str(args[0]).split('/')[-1])
        return p

    def docker(self, args, **kwargs):
        return self.command(['docker', '--host', SOCKET, *args], **kwargs)

    def execute(self, args, **kwargs):
        return self.docker(['exec', '-i', self.name, *args], **kwargs)

    def write(self, path, value, executable=False):
        require(path.startswith(('/tmp/', '/etc/gitea/', REPO_ROOT)) and all(c not in path for c in "'\r\n"), 'BAD_OUTPUT_PATH')
        script = 'umask 077; cat > '+path
        if executable:
            script += '; chmod 755 '+path
        self.execute(['sh', '-c', script], data=value.encode() if isinstance(value, str) else value)

    def add(self, case, result, **actual):
        self.checks.append({'id': case, 'result': result, **actual})

    def validate_admission(self):
        require(self.admission is not None and self.admission.is_file() and not self.admission.is_symlink(), 'ADMISSION_REQUIRED')
        mode = self.admission.stat()
        require(mode.st_uid == os.geteuid() and not stat.S_IMODE(mode.st_mode) & 0o022, 'ADMISSION_NOT_OPERATOR_OWNED')
        record = json.loads(self.admission.read_text())
        require(record.get('version') == 'c07-server-admission.1' and record.get('approved') is True
                and record.get('scope') == self.report['scope']
                and record.get('daemon_id') == self.daemon_id and record.get('image_id') == IMAGE,
                'ADMISSION_BINDING_MISMATCH')
        require(record.get('source_sha256') == hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'ADMISSION_SOURCE_DRIFT')
        require(record.get('fixture_pack_sha256') == hashlib.sha256(self.fixture_pack.read_bytes()).hexdigest(), 'ADMISSION_FIXTURE_DRIFT')
        review = Path(record.get('review_record', ''))
        require(review.is_file() and not review.is_symlink()
                and record.get('review_record_sha256') == hashlib.sha256(review.read_bytes()).hexdigest()
                and isinstance(record.get('reviewer'), str) and record['reviewer'].strip(), 'ADMISSION_REVIEW_MISSING')
        self.report['admission'] = {key: record[key] for key in ('version', 'source_sha256', 'fixture_pack_sha256', 'reviewer', 'review_record_sha256')}

    def preflight(self):
        self.validate_admission()
        info = json.loads(self.docker(['info', '--format', '{{json .}}']).stdout)
        require(info.get('ID') == self.daemon_id, 'WRONG_DAEMON_ID')
        require(info.get('DockerRootDir') == '/var/lib/luojia-b04', 'WRONG_DAEMON_ROOT')
        require(any(x.startswith('name=seccomp') for x in info.get('SecurityOptions', [])), 'NO_SECCOMP')
        image = json.loads(self.docker(['image', 'inspect', IMAGE]).stdout)[0]
        require(image.get('Id') == IMAGE and image.get('Architecture') == 'amd64', 'IMAGE_ID_MISMATCH')
        require(self.fixture_pack.is_file() and self.fixture_pack.stat().st_size <= 8*1024*1024, 'FIXTURE_PACK_BUDGET')
        self.report['daemon_id'] = info['ID']
        self.report['fixture_pack_sha256'] = hashlib.sha256(self.fixture_pack.read_bytes()).hexdigest()
        self.add('runtime-preflight', 'PASS', daemon_root=info['DockerRootDir'])

    def start(self):
        args = ['create', '--name', self.name, '--label', LABEL+'='+OWNER,
                '--network', 'none', '--read-only', '--user', '1000:1000',
                '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
                '--memory', '384m', '--cpus', '0.5', '--pids-limit', '128',
                '--tmpfs', '/var/lib/gitea:rw,exec,nosuid,nodev,size=134217728,uid=1000,gid=1000,mode=755',
                '--tmpfs', '/etc/gitea:rw,nosuid,nodev,noexec,size=4194304,uid=1000,gid=1000,mode=755',
                '--tmpfs', '/tmp:rw,nosuid,nodev,size=134217728,uid=1000,gid=1000,mode=1777',
                '--entrypoint', '/bin/sh', IMAGE, '-c',
                'while [ ! -f /etc/gitea/app.ini ]; do sleep .1; done; while :; do /usr/local/bin/gitea --config /etc/gitea/app.ini web; sleep .1; done']
        self.creation_attempted = True
        self.docker(args)
        self.created = True
        self.docker(['start', self.name])
        self.write('/etc/gitea/app.ini', configuration())
        self.wait_ready()
        mount_line = next((line for line in self.execute(['cat','/proc/mounts']).stdout.splitlines() if b' /var/lib/gitea ' in line), b'')
        require(mount_line and b'noexec' not in mount_line, 'MAINTENANCE_HOOK_FILESYSTEM_NOEXEC')
        inspect = json.loads(self.docker(['inspect', self.name]).stdout)[0]
        host = inspect['HostConfig']
        require(host['NetworkMode'] == 'none' and not host.get('PortBindings') and
                not host.get('Binds') and not host.get('Privileged') and host.get('ReadonlyRootfs') and
                inspect['Config']['User'] == '1000:1000', 'CONTAINER_ISOLATION_MISMATCH')
        require(inspect.get('Image') == IMAGE and host.get('Memory') == 384*1024*1024
                and host.get('NanoCpus') == 500000000 and host.get('PidsLimit') == 128
                and 'ALL' in (host.get('CapDrop') or [])
                and 'no-new-privileges:true' in (host.get('SecurityOpt') or []),
                'CONTAINER_RESOURCE_OR_IDENTITY_DRIFT')
        for mount in inspect.get('Mounts', []):
            require(mount['Type'] == 'tmpfs', 'UNEXPECTED_PERSISTENT_MOUNT')
        self.report['isolation'] = {'network': 'none', 'user': '1000:1000', 'read_only_root': True,
                                    'host_mounts': False, 'published_ports': False, 'memory_bytes': host['Memory'],
                                    'pids_limit': host['PidsLimit'], 'cap_drop': host['CapDrop']}
        self.add('container-isolation', 'PASS')

    def wait_ready(self):
        for _ in range(120):
            p = self.execute(['curl', '-fsS', '--max-time', '2', 'http://127.0.0.1:3000/api/healthz'], success=False)
            if p.returncode == 0:
                return
            time.sleep(.25)
        raise Refused('GITEA_HEALTH_TIMEOUT')

    def api(self, method, path, payload=None, actor='c07-writer'):
        config = curl_config(method, path, actor, self.passwords[actor], payload)
        p = self.execute(['curl', '--config', '-'], data=config)
        try:
            raw, status = p.stdout.rsplit(b'\n', 1)
            body = json.loads(raw) if raw else None
            return int(status), body
        except (ValueError, json.JSONDecodeError):
            raise Refused('INVALID_API_RESPONSE') from None

    def bootstrap(self):
        for name, password in self.passwords.items():
            script = 'IFS= read -r password; exec /usr/local/bin/gitea --config /etc/gitea/app.ini admin user create --username '+name+' --email '+name+'@example.invalid --password "$password" --must-change-password=false'
            if name == 'c07-admin':
                script += ' --admin'
            self.execute(['sh', '-c', script], data=(password+'\n').encode())
        status, user = self.api('GET', '/api/v1/user')
        require(status == 200 and user.get('is_admin') is False, 'WRITER_IDENTITY_MISMATCH')
        self.report['writer_id'] = user['id']
        version = self.api('GET', '/api/v1/version')[1]['version']
        require(version == '28.3.0', 'WRONG_GITEA_VERSION')
        self.report['gitea_version'] = version
        self.report['git_version'] = self.execute(['git', '--version']).stdout.decode().strip()
        self.execute(['mkdir', '-p', '/tmp/c07-client'])
        self.write('/tmp/c07-client/.netrc', 'machine 127.0.0.1 login c07-writer password '+self.passwords['c07-writer']+'\n')
        self.execute(['git', 'init', '--bare', '/tmp/c07-source.git'])
        self.execute(['git', '--git-dir=/tmp/c07-source.git', 'index-pack', '--stdin'], data=self.fixture_pack.read_bytes())
        for value in (ALLOW, DENY):
            require(self.execute(['git', '--git-dir=/tmp/c07-source.git', 'cat-file', '-t', value]).stdout == b'commit\n', 'FIXTURE_NOT_COMMIT')
        self.execute(['git', '--git-dir=/tmp/c07-source.git', 'fsck', '--full', '--strict'])
        self.add('identity-version-fixed-objects', 'PASS', writer_id=user['id'])

    def repo(self, name, hook=True):
        require(name.startswith('c07-') and name.replace('-', '').isalnum(), 'BAD_REPOSITORY_NAME')
        status, result = self.api('POST', '/api/v1/user/repos', {'name': name, 'private': True, 'auto_init': False}, actor='c07-admin')
        require(status == 201, 'REPOSITORY_CREATE_FAILED')
        status, _ = self.api('PUT', '/api/v1/repos/c07-admin/'+name+'/collaborators/c07-writer', {'permission': 'write'}, actor='c07-admin')
        require(status in (201, 204), 'WRITER_ASSIGN_FAILED')
        if hook:
            self.write(REPO_ROOT+name+'.git/hooks/pre-receive.d/c07-fixed', fixed_hook(), executable=True)
        return result

    def refs(self, repo):
        p = self.execute(['git', '--git-dir='+REPO_ROOT+repo+'.git', 'for-each-ref', '--format=%(refname) %(objectname)'])
        return dict(line.split(' ', 1) for line in p.stdout.decode().splitlines())

    def push_args(self, repo, updates):
        return ['env', 'HOME=/tmp/c07-client', 'GIT_CONFIG_NOSYSTEM=1', 'GIT_CONFIG_GLOBAL=/dev/null',
                'GIT_TERMINAL_PROMPT=0', 'git', '--git-dir=/tmp/c07-source.git',
                '-c', 'core.hooksPath=/dev/null', '-c', 'credential.helper=', '-c', 'http.proxy=',
                'push', '--porcelain', 'http://127.0.0.1:3000/c07-admin/'+repo+'.git', *updates]

    def push(self, repo, updates):
        return self.execute(self.push_args(repo, updates), success=False)

    def receives(self):
        for name, updates, success, case in (
                ('c07-first-allow', [ALLOW+':refs/heads/main'], True, 'C07-01'),
                ('c07-first-deny', [DENY+':refs/heads/main'], False, 'C07-02'),
                ('c07-multi', [ALLOW+':refs/heads/allow', DENY+':refs/heads/deny'], False, 'C07-05')):
            self.repo(name)
            before = self.refs(name)
            self.add(name+'-hook-diagnostic', 'OBSERVATION_ONLY',
                     delegate_executable=self.execute(['test','-x',REPO_ROOT+name+'.git/hooks/pre-receive'],success=False).returncode==0,
                     policy_executable=self.execute(['test','-x',REPO_ROOT+name+'.git/hooks/pre-receive.d/c07-fixed'],success=False).returncode==0,
                     mount_noexec=b'noexec' in next((line for line in self.execute(['cat','/proc/mounts']).stdout.splitlines() if b' /var/lib/gitea ' in line),b''),
                     has_hooks_override=self.execute(['git','--git-dir='+REPO_ROOT+name+'.git','config','--get','core.hooksPath'],success=False).returncode==0)
            p = self.push(name, updates)
            after = self.refs(name)
            require(not before, 'FIRST_WRITE_NOT_EMPTY')
            self.add(case+'-observation', 'OBSERVATION_ONLY', before_refs=before, after_refs=after, exit_code=p.returncode,
                     receiver_marker=(b'C07_FIXED_HISTORY_DENY' in p.stderr),
                     safe_error_flags={k:(v in p.stderr) for k,v in {'hook_declined':b'pre-receive hook declined', 'internal':b'Internal Server Error', 'auth':b'Authentication failed', 'rejected':b'rejected'}.items()},
                     stdout_sha256=hashlib.sha256(p.stdout).hexdigest(), stderr_sha256=hashlib.sha256(p.stderr).hexdigest())
            require((p.returncode == 0 and after.get('refs/heads/main') == ALLOW) if success else
                    (p.returncode != 0 and after == before and b'C07_FIXED_HISTORY_DENY' in p.stderr), 'RECEIVE_EXPECTATION_MISMATCH')
            self.add(case, 'PASS', before_refs=before, after_refs=after, exit_code=p.returncode,
                     receiver_reason='fixed-manifest-history-probe' if not success else 'accepted-fixed-clean-object')
        self.repo('c07-integration')
        require(self.push('c07-integration', [ALLOW+':refs/heads/main']).returncode == 0, 'INTEGRATION_SEED_FAILED')
        before = self.refs('c07-integration')
        self.execute(['/usr/local/bin/gitea', '--config', '/etc/gitea/app.ini', 'admin', 'regenerate', 'hooks'])
        require(self.execute(['cat', REPO_ROOT+'c07-integration.git/hooks/pre-receive.d/c07-fixed']).stdout.decode() == fixed_hook(), 'RESYNC_REMOVED_POLICY')
        p = self.push('c07-integration', [DENY+':refs/heads/after-resync'])
        require(p.returncode != 0 and self.refs('c07-integration') == before, 'RESYNC_BYPASS')
        self.add('C07-25', 'PASS', before_refs=before, after_refs=self.refs('c07-integration'))
        self.execute(['sh', '-c', 'killall gitea'], success=False)
        self.wait_ready()
        p = self.push('c07-integration', [DENY+':refs/heads/after-restart'])
        require(p.returncode != 0 and self.refs('c07-integration') == before, 'RESTART_BYPASS')
        self.add('process-restart-policy', 'PASS')
        self.add('C07-26', 'NOT_RUN', reason='No different reviewed upgrade image is installed; restart is recorded separately')

    def api_file_path(self):
        repo = 'c07-integration'
        path = '/api/v1/repos/c07-admin/'+repo
        # First prove this same writer, endpoint and fixed body are valid.
        payload = {'branch': 'main', 'content': base64.b64encode(b'C07 fixed inert text\n').decode(), 'message': 'C07 safe capability probe'}
        status, _ = self.api('POST', path+'/contents/c07-safe-positive.txt', payload)
        require(status == 201, 'API_CONTENTS_POSITIVE_FAILED')
        before = self.refs(repo)
        reject = REPO_ROOT+repo+'.git/hooks/pre-receive.d/c07-api-reject'
        self.write(reject, '#!/bin/sh\ncat >/dev/null\necho C07_API_RECEIVE_DENY >&2\nexit 1\n', executable=True)
        status, response = self.api('POST', path+'/contents/c07-safe-negative.txt', payload)
        after = self.refs(repo)
        require(status >= 400 and before == after and 'C07_API_RECEIVE_DENY' in json.dumps(response), 'API_RECEIVE_DENIAL_NOT_CORRELATED')
        self.add('api-contents-receive-hook', 'PASS', positive_http_status=201, http_status=status,
                 receiver_reason='C07_API_RECEIVE_DENY', before_refs=before, after_refs=after,
                 limit='API create-content path only; Web UI not inferred')
        self.execute(['rm', reject])

    def fault_protocols(self):
        # Fixed fault-injection instruments, not a scanner or real service outage.
        repo = 'c07-integration'
        target = REPO_ROOT+repo+'.git/hooks/pre-receive.d/c07-fault'
        before = self.refs(repo)
        scripts = {
            'C07-34': '#!/bin/sh\ncat >/dev/null\ntimeout 1 sh -c "sleep 2"\ncode=$?\ncase "$code" in 124|143) ;; *) exit 2 ;; esac\necho C07_FIXED_TIMEOUT >&2\nexit 1\n',
            'C07-35': '#!/bin/sh\ncat >/dev/null\necho C07_FIXED_DEPENDENCY_UNAVAILABLE >&2\nexit 1\n',
            'C07-36': '#!/bin/sh\ncount=0\nwhile read -r old new ref; do count=$((count+1)); done\n[ "$count" -gt 0 ] || exit 2\necho C07_FIXED_BUDGET_EXCEEDED >&2\nexit 1\n',
        }
        markers = {'C07-34': b'C07_FIXED_TIMEOUT', 'C07-35': b'C07_FIXED_DEPENDENCY_UNAVAILABLE',
                   'C07-36': b'C07_FIXED_BUDGET_EXCEEDED'}
        for case, script in scripts.items():
            self.write(target, script, executable=True)
            started = time.monotonic()
            response = self.push(repo, [ALLOW+':refs/heads/fault-'+case.lower()])
            elapsed = int((time.monotonic()-started)*1000)
            require(response.returncode != 0 and markers[case] in response.stderr
                    and self.refs(repo) == before, 'FAULT_PROTOCOL_DID_NOT_FAIL_CLOSED')
            require(elapsed < 10000, 'FAULT_PROTOCOL_DEADLINE_EXCEEDED')
            self.add(case, 'PASS_FIXED_FAULT_INJECTION', duration_ms=elapsed, exit_code=response.returncode,
                     before_refs=before, after_refs=self.refs(repo),
                     scope='Real receive rejection under reviewed fixed fault instrument; no scanner/resource-size acceptance')
        self.execute(['rm', target])

    def native_status(self):
        repo = 'c07-native'
        self.repo(repo, hook=False)
        require(self.push(repo, [ALLOW+':refs/heads/main']).returncode == 0, 'NATIVE_SEED_FAILED')
        base = '/api/v1/repos/c07-admin/'+repo
        status, _ = self.api('POST', base+'/branches', {'new_branch_name': 'feature', 'old_branch_name': 'main'})
        require(status == 201, 'FEATURE_BRANCH_FAILED')
        status, created = self.api('POST', base+'/contents/c07-native.txt', {'branch': 'feature', 'content': base64.b64encode(b'C07 fixed native content\n').decode(), 'message': 'C07 fixed native content'})
        require(status == 201, 'FEATURE_CONTENT_FAILED')
        head = self.refs(repo)['refs/heads/feature']
        rule = {'branch_name': 'main', 'rule_name': 'main', 'enable_push': False,
                'enable_status_check': True, 'status_check_contexts': ['luojia/security'],
                'required_approvals': 0, 'block_admin_merge_override': True}
        status, _ = self.api('POST', base+'/branch_protections', rule, actor='c07-admin')
        require(status == 201, 'STATUS_PROTECTION_FAILED')
        status, pr = self.api('POST', base+'/pulls', {'head': 'feature', 'base': 'main', 'title': 'C07 same-context source probe'})
        require(status == 201, 'PR_CREATE_FAILED')
        mergepath = base+'/pulls/'+str(pr['number'])+'/merge'
        before = self.refs(repo)
        first, _ = self.api('POST', mergepath, {'Do': 'squash', 'head_commit_id': head})
        require(first >= 400 and self.refs(repo) == before, 'MISSING_STATUS_NOT_BLOCKED')
        # Site admin must also be blocked when override blocking is enabled.
        admin, _ = self.api('POST', mergepath, {'Do': 'squash', 'head_commit_id': head, 'force_merge': True}, actor='c07-admin')
        self.add('C07-28', 'PASS' if admin >= 400 and self.refs(repo) == before else 'OBSERVED_BYPASS', http_status=admin)
        require(self.refs(repo) == before, 'ADMIN_CHANGED_TARGET_DURING_NEGATIVE_CONTROL')
        status, forged = self.api('POST', base+'/statuses/'+head, {'state': 'success', 'context': 'luojia/security', 'description': 'C07 ordinary writer synthetic status'})
        require(status == 201 and forged.get('creator', {}).get('id') == self.report['writer_id'], 'WRITER_STATUS_NOT_CONFIRMED')
        wrong_head, _ = self.api('POST', mergepath, {'Do': 'squash', 'head_commit_id': ALLOW})
        require(wrong_head == 409 and self.refs(repo) == before, 'NATIVE_WRONG_HEAD_NOT_REJECTED')
        self.add('native-head-binding', 'PASS', http_status=wrong_head, before_refs=before, after_refs=self.refs(repo),
                 limit='Native head_commit_id only; not base/tree/policy/nonce authorization')
        merged, _ = self.api('POST', mergepath, {'Do': 'squash', 'head_commit_id': head})
        after = self.refs(repo)
        self.report['native_context_is_trusted'] = 'DISPROVEN' if merged in (200, 201) and after != before else 'NOT_PROVEN'
        self.add('C07-27', 'OBSERVED_BYPASS' if merged in (200, 201) and after != before else 'INCONCLUSIVE',
                 status_post=status, status_creator_id=forged['creator']['id'], merge_http_status=merged,
                 before_refs=before, after_refs=after, conclusion='Context name alone does not authenticate the producer')

    def race(self):
        repo = 'c07-race'
        self.repo(repo, hook=False)
        require(self.push(repo, [ALLOW+':refs/heads/main', ALLOW+':refs/heads/race-head']).returncode == 0, 'RACE_SEED_FAILED')
        self.execute(['git', '--git-dir='+REPO_ROOT+repo+'.git', 'index-pack', '--stdin'], data=self.fixture_pack.read_bytes())
        self.write(REPO_ROOT+repo+'.git/hooks/pre-receive.d/c07-race', race_hook(), executable=True)
        command = ['docker', '--host', SOCKET, 'exec', '-i', self.name, *self.push_args(repo, [ALLOW+':refs/heads/race-target'])]
        p = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for _ in range(80):
                if self.execute(['test', '-f', '/tmp/c07-race-ready'], success=False).returncode == 0:
                    break
                require(p.poll() is None, 'RACE_PUSH_EXITED_BEFORE_PAUSE')
                time.sleep(.1)
            else:
                raise Refused('RACE_PAUSE_TIMEOUT')
            self.execute(['git', '--git-dir='+REPO_ROOT+repo+'.git', 'update-ref', 'refs/heads/race-head', DENY, ALLOW])
            self.write('/tmp/c07-race-release', 'release\n')
            stdout, stderr = p.communicate(timeout=20)
            require(p.returncode == 0, 'RACE_PUSH_FAILED')
            refs = self.refs(repo)
            require(refs['refs/heads/race-head'] == DENY and refs['refs/heads/race-target'] == ALLOW, 'RACE_NOT_REPRODUCED')
            self.add('pre-receive-read-then-write-race', 'OBSERVED_BYPASS', after_refs=refs,
                     conclusion='pre-receive read then write is not final multi-ref atomic authorization',
                     instrumentation='Reviewed pause after dependent-head check, before final receive update')
            stale = self.execute(['git', '--git-dir='+REPO_ROOT+repo+'.git', 'update-ref', 'refs/heads/race-head', ALLOW, ALLOW], success=False)
            require(stale.returncode != 0 and self.refs(repo)['refs/heads/race-head'] == DENY, 'GIT_SINGLE_REF_CAS_FAILED')
            self.add('git-single-ref-CAS', 'PASS', stale_expected_old_exit=stale.returncode,
                     limit='Not proof of Gitea head/base/candidate/policy/nonce authorization transaction')
        finally:
            if p.poll() is None:
                p.kill(); p.communicate()

    def disabled(self):
        # These explicit feature flags and real responses prove this experiment's
        # closure only. They say nothing about arbitrary Gitea configurations.
        status, _ = self.api('POST', '/api/v1/repos/migrate', {'clone_addr': 'http://127.0.0.1:9/c07.git', 'repo_name': 'c07-import'})
        self.add('import-disabled', 'CONFIGURATION_INSPECTED', http_status=status, setting='repository.DISABLE_MIGRATIONS=true')
        status, _ = self.api('POST', '/api/v1/repos/c07-admin/c07-integration/wiki/new', {'title': 'c07', 'content_base64': 'YzA3Cg=='})
        self.add('wiki-disabled', 'CONFIGURATION_INSPECTED', http_status=status, setting='DISABLED_REPO_UNITS=repo.wiki')
        listeners = self.execute(['sh', '-c', 'cat /proc/net/tcp /proc/net/tcp6']).stdout.decode()
        listening_ports = [int(line.split()[1].split(':')[-1], 16) for line in listeners.splitlines()
                           if len(line.split()) > 3 and line.split()[3] == '0A']
        require(22 not in listening_ports and 2222 not in listening_ports, 'SSH_LISTENER_PRESENT')
        self.add('ssh-disabled', 'PASS', setting='server.DISABLE_SSH=true',
                 listening_ports=listening_ports,
                 limit='No SSH positive receive control; no SSH listener is enabled')
        self.report['remaining_cases'] = 'NOT_RUN unless separately recorded; catalog size is not a pass count'

    def cleanup(self):
        if not self.creation_attempted:
            self.report['cleanup'] = {'result': 'PASS', 'created': False}
            return
        lookup = self.docker(['ps', '--all', '--filter', 'name=^/'+self.name+'$', '--format', '{{.Names}}'])
        names = lookup.stdout.decode().splitlines()
        if not names:
            self.report['cleanup'] = {'result': 'PASS', 'containers_remaining': 0}
            return
        require(names == [self.name], 'CLEANUP_LOOKUP_AMBIGUOUS')
        details = json.loads(self.docker(['inspect', self.name]).stdout)[0]
        require(details['Config'].get('Labels', {}).get(LABEL) == OWNER and details['Image'] == IMAGE, 'CLEANUP_OWNER_MISMATCH')
        self.docker(['rm', '--force', self.name])
        remaining = self.docker(['ps', '--all', '--filter', 'name=^/'+self.name+'$', '--format', '{{.Names}}']).stdout
        require(not remaining.strip(), 'CLEANUP_CONTAINER_REMAINS')
        self.report['cleanup'] = {'result': 'PASS', 'containers_remaining': 0, 'persistent_volumes_created': 0}

    def run(self):
        try:
            self.preflight(); self.start(); self.bootstrap(); self.receives()
            self.api_file_path(); self.fault_protocols(); self.native_status(); self.race(); self.disabled()
            self.report['result'] = 'CAPABILITY_EXPERIMENT_RECORDED'
            self.report['capability'] = {'receive_delegate': 'OBSERVED_SUPPORTED_FIXED_INPUT',
                'native_context_is_trusted': self.report.get('native_context_is_trusted', 'NOT_PROVEN'), 'pre_receive_is_final_atomic_boundary': False,
                'production_gate': 'NO_GO', 'unsupported_entries': 'KEEP_CLOSED'}
        except Refused as exc:
            self.report['code'] = str(exc)
        except (OSError, ValueError, KeyError, TypeError):
            self.report['code'] = 'INVALID_ENVIRONMENT_OR_RESPONSE'
        finally:
            try:
                self.cleanup()
            except (Refused, OSError, ValueError, KeyError, TypeError) as exc:
                self.report['cleanup'] = {'result': 'FAIL', 'code': str(exc) if isinstance(exc, Refused) else 'CLEANUP_ENVIRONMENT_ERROR'}
                self.report['result'] = 'FAIL'
        return self.report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--daemon-id', required=True)
    parser.add_argument('--fixture-pack', required=True)
    parser.add_argument('--admission', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args()
    result = Experiment(args.daemon_id, args.fixture_pack, args.admission).run()
    Path(args.report).write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    print(result['result'])
    return 0 if result['result'] == 'CAPABILITY_EXPERIMENT_RECORDED' and result.get('cleanup', {}).get('result') == 'PASS' else 1

if __name__ == '__main__':
    raise SystemExit(main())
