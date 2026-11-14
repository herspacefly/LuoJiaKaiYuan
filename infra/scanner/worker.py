"""Fixed D03 container entry. No uploaded paths, commands, scripts or hooks."""
import hashlib
import json
import ipaddress
import os
from pathlib import Path
import re
import socket
import sys
import time

# -I ignores PYTHONPATH: import only the image's immutable package directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from luojia_scanner import engine as tool
from luojia_scanner import service
from luojia_scanner.objects import Budget, load_wire, digest

MAX_OUTPUT = 192 * 1024
CASE = re.compile(r'[a-z0-9][a-z0-9-]{0,95}\Z')


def sha(raw):return hashlib.sha256(raw).hexdigest()


def isolation(packet_path):
    if os.getuid()!=65532 or os.getgid()!=65532:raise ValueError('IDENTITY')
    try:
        with packet_path.open('ab') as f:f.write(b'')
    except OSError:
        readonly=True
    else:raise ValueError('INPUT_WRITABLE')
    try:
        with Path('/opt/luojia/forbidden-write').open('xb'):pass
    except OSError:
        root_readonly=True
    else:raise ValueError('ROOT_WRITABLE')
    marker=Path('/job/d08-workspace-marker')
    if marker.exists():raise ValueError('WORKSPACE_RESIDUE')
    marker.write_text('inert fixed marker')
    # TCP only; never fetch metadata content or authenticate to any service.
    denied=[]
    targets=json.loads(os.environ['D08_TARGETS_JSON'])
    if len(targets)!=4 or {t['name'] for t in targets}!={'platform_database','platform_admin','instance_metadata','non_allowlisted_network'}:
        raise ValueError('DENIAL_COVERAGE')
    for target in targets:
        host,port=target['host'],target['port']
        ipaddress.ip_address(host)
        if type(port) is not int or not 1<=port<=65535:raise ValueError('TARGET')
        try:
            with socket.create_connection((host,port),timeout=.2):pass
        except OSError:denied.append(target['name'])
        else:raise ValueError('NETWORK_OPEN')
    forbidden=['/run/luojia-b04/docker.sock','/var/run/docker.sock','/host','/var/lib/gitea',
               '/var/lib/postgresql','/root/.ssh']
    for value in forbidden:
        try:
            present=Path(value).exists()
        except PermissionError:
            present=False  # EACCES establishes inaccessibility, not absence.
        if present:raise ValueError('FORBIDDEN_PATH')
    if any(k in os.environ for k in ('GITHUB_TOKEN','GITEA_TOKEN','AWS_SECRET_ACCESS_KEY','DOCKER_HOST')):
        raise ValueError('CREDENTIAL_ENV')
    return {'uid':os.getuid(),'gid':os.getgid(),'input_readonly':readonly,
            'root_readonly':root_readonly,'fresh_workspace':True,'marker_written':True,
            'network_denied':denied,'forbidden_paths_inaccessible':True,'credential_env_absent':True}


def execute(case, root=Path('/opt/luojia'), inputs=Path('/input'), binary=Path('/usr/local/bin/gitleaks'),
            *, observe=True):
    if not CASE.fullmatch(case):raise ValueError('CASE')
    manifest=load_wire((root/'manifest.json').read_bytes())
    if case not in manifest['cases']:raise ValueError('UNKNOWN_CASE')
    path=inputs/(case+'.json')
    raw=path.read_bytes()
    if sha(raw)!=manifest['files']['packets/'+case+'.json']:raise ValueError('INPUT_HASH')
    packet=load_wire(raw)
    observed=isolation(path) if observe else {'test_double':True}
    operation=packet.get('operation','scan')
    if operation=='sleep':
        time.sleep(30) # Fixed bounded cancellation/timeout probe, not user code.
    approved=tool.profile()
    if operation=='rules_v2':
        content=(root/'demo-rule-update.toml').read_bytes()
        if sha(content)!=manifest['files']['demo-rule-update.toml']:raise ValueError('RULE_HASH')
        approved=tool.Profile(content,sha(content),approved.rules|{'LJ-SECRET-MARKER'},approved.tool_version)
    if operation=='invalid_tool_config':
        approved=tool.Profile(b'[[rules] INVALID_CONFIG',sha(b'[[rules] INVALID_CONFIG'),approved.rules,approved.tool_version)
    scanner=tool.Gitleaks(binary, json.loads((root/'luojia_scanner/profiles/profile.lock.json').read_bytes())['tool']['binary_sha256'])
    if operation=='tool_fault':scanner=tool.Gitleaks(Path('/missing/gitleaks'),scanner.binary_sha256)
    if operation=='tool_timeout':
        class DeadlineTool(tool.Gitleaks):
            def scan_many(self,items,approved,seconds,max_findings):
                return super().scan_many(items,approved,.000001,max_findings)
        scanner=DeadlineTool(binary,scanner.binary_sha256)
    saved=service.profile
    try:
        if operation=='missing_rules':service.profile=lambda: (_ for _ in ()).throw(tool.Rejected('RULE_INTEGRITY'))
        else:service.profile=lambda:approved
        report=service.scan(packet['snapshot'],packet['updates'],packet['mode'],scanner,
                            budget=Budget(seconds=0 if operation=='scan_timeout' else
                                          8 if packet['mode'] in ('push','incremental') else 110))
    finally:service.profile=saved
    return {'version':'d08-worker-envelope-v1','case_id':case,'packet_sha256':sha(raw),
            'report':report,'isolation':observed}


def main():
    try:
        if len(sys.argv)!=2:raise ValueError('ARGS')
        envelope=execute(sys.argv[1])
        raw=(json.dumps(envelope,sort_keys=True,separators=(',',':'))+'\n').encode()
        if len(raw)>MAX_OUTPUT:raise ValueError('OUTPUT_LIMIT')
        sys.stdout.buffer.write(raw);sys.stdout.flush()
        return 0
    except Exception as error:
        print(json.dumps({'version':'d08-worker-envelope-v1','error':'WORKER_REFUSED','error_type':type(error).__name__}))
        return 2


if __name__=='__main__':raise SystemExit(main())
