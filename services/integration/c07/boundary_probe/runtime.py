"""Reviewed experiment runner; no hook installation or production ref controller."""
import hashlib
import json
import os
from pathlib import Path
import re
import selectors
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
from contextlib import contextmanager
import time
from urllib import parse, request, error
from .protocol import (VERSION, BUDGETS, ProbeError, require, exact_keys, read_json,
                       oid, digest, label, refs, batch_digest)

ROOT=Path(__file__).resolve().parents[4]

# This is the reviewed predecessor, not a general permission for AI self-approval.
# A changed source or record requires a new C07 review of the predecessor binding.
B04_SHARED_SOURCE='05d7d015f3307299c56012d62d7e90a59d069310'
B04_SHARED_REVIEW='docs/acceptance/evidence/T-B04/shared-demo/review.md'
B04_SHARED_AUTHORIZATION='docs/acceptance/evidence/T-B04/shared-demo/user-authorization.md'
B04_SHARED_RECORDS={
    B04_SHARED_REVIEW:'e44f0bde2b7410504b6cec0e8e874cad337717ba3a22ffdcbf52670869990a1e',
    B04_SHARED_AUTHORIZATION:'e1f7327e665dc15b1e00c8521af05b936ff9c9504c7b512ea242d5745293ea37',
}


def safe_path(root, relative):
    require(type(relative) is str and not Path(relative).is_absolute() and '..' not in Path(relative).parts,
            'INVALID_LOCAL_PATH')
    candidate=root/relative
    require(not candidate.is_symlink(),'SYMLINK_INPUT')
    path=candidate.resolve()
    require(path.is_relative_to(root.resolve()),'PATH_OUTSIDE_CHECKOUT')
    return path


def validate_manifest(m, *, ready=False):
    exact_keys(m,['version','confirmed_test_target','fixture_id','run_id','instance','target',
                  'dependencies','source_repo','inventory','objects','budgets'])
    require(m['version']==VERSION and type(m['confirmed_test_target']) is bool,'INVALID_MANIFEST')
    label(m['fixture_id']);label(m['run_id'])
    require(re.fullmatch('[a-z0-9-]{1,40}',m['run_id']),'INVALID_RUN_ID')
    exact_keys(m['instance'],['id','api_base','gitea_version','git_version'])
    label(m['instance']['id'])
    try:
        base=parse.urlsplit(m['instance']['api_base']);port=base.port
        require(base.scheme=='https' and base.hostname and not base.username and not base.password
                and not base.query and not base.fragment and base.path.endswith('/api/v1')
                and base.hostname.rstrip('.').lower() not in ('github.com','api.github.com')
                and not any(x in m['instance']['api_base'] for x in ('%','\\','..'))
                and not any(c.isspace() for c in m['instance']['api_base'])
                and port!=0,'INVALID_API_BASE')
    except (TypeError,ValueError,AttributeError):raise ProbeError('INVALID_API_BASE') from None
    exact_keys(m['target'],['owner','repository','actor_id','actor_role','repository_id','http_remote','ssh_remote'])
    target=m['target']
    for name in ('owner','repository'):
        require(type(target[name]) is str and re.fullmatch(r'c07-[a-z0-9-]{1,60}',target[name]),'NOT_C07_FIXTURE')
    require(target['actor_role']=='writer','ORDINARY_WRITER_REQUIRED')
    require(target['repository_id'] is None or type(target['repository_id']) is int and target['repository_id']>0,'INVALID_REPOSITORY')
    require(target['actor_id'] is None or type(target['actor_id']) is int and target['actor_id']>0,'INVALID_ACTOR')
    repo_path='/'+target['owner']+'/'+target['repository']+'.git'
    # Gitea can be installed under a fixed subpath.
    repo_path=base.path[:-len('/api/v1')]+repo_path
    try:
        http=parse.urlsplit(target['http_remote']);ssh=parse.urlsplit(target['ssh_remote'])
        require(http.scheme=='https' and http.netloc==base.netloc and http.path==repo_path
                and not http.query and not http.fragment and not http.username and not http.password,'UNSAFE_HTTP_REMOTE')
        require(ssh.scheme=='ssh' and ssh.hostname==base.hostname and ssh.username=='git' and
                not ssh.password and not ssh.query and not ssh.fragment and ssh.path==repo_path
                and ssh.port is not None and 1<=ssh.port<=65535,'UNSAFE_SSH_REMOTE')
    except (TypeError,ValueError,AttributeError):raise ProbeError('INVALID_REMOTE') from None
    exact_keys(m['dependencies'],['T-B02','T-B04','T-C01','T-D03'])
    for value in m['dependencies'].values():
        if value is not None:oid(value)
    require(type(m['source_repo']) is str and m['source_repo'].startswith('.local/'),'INVALID_SOURCE_REPO')
    exact_keys(m['inventory'],['path','sha256'])
    if m['inventory']['sha256'] is not None:digest(m['inventory']['sha256'])
    exact_keys(m['objects'],['allow','deny'])
    for value in m['objects'].values():oid(value,nullable=not ready)
    exact_keys(m['budgets'],BUDGETS)
    for key,limit in BUDGETS.items():
        require(type(m['budgets'][key]) is int and 0<m['budgets'][key]<=limit,'BUDGET_WEAKENED')
    if ready:
        require(m['confirmed_test_target'] is True and target['actor_id'] is not None and target['repository_id'] is not None,'TEST_TARGET_NOT_CONFIRMED')
        for name in ('gitea_version','git_version'):
            require(type(m['instance'][name]) is str and re.fullmatch(r'[A-Za-z0-9._+-]{1,80}',m['instance'][name]),'VERSION_NOT_PINNED')
        require(m['objects']['allow']!=m['objects']['deny'],'IDENTICAL_ALLOW_DENY_OBJECTS')


def validate_inventory(inventory, selected):
    """Read the merged D03 native manifest; do not force D to invent a C07 format."""
    if inventory.get('version') == 'c07-oid-inventory.1':
        exact_keys(inventory,['version','object_ids'])
        require(type(inventory['object_ids']) is list,'INVALID_D03_INVENTORY')
        for value in inventory['object_ids']:oid(value)
        require(set(selected.values())<=set(inventory['object_ids']),'OBJECT_NOT_IN_D03')
        return
    require(inventory.get('version')=='d03-fixtures-v1.1' and
            inventory.get('kind')=='PROJECT_AUTHORED_INERT_FIXTURES' and
            inventory.get('object_format')=='sha1' and type(inventory.get('objects')) is dict,
            'UNSUPPORTED_D03_INVENTORY_FORMAT')
    objects=inventory['objects']
    for value in selected.values():
        oid(value);require(value in objects,'OBJECT_NOT_IN_D03')
        item=objects[value]
        require(item.get('type')=='commit' and type(item.get('bytes')) is int and item['bytes']>0,
                'FIXTURE_NOT_FIXED_COMMIT')
        digest(item.get('sha256'))
    cases={c['id']:c for c in inventory.get('cases',[])}
    require(cases.get('history-clean',{}).get('commit_sha')==selected['allow'] and
            cases.get('history-clean',{}).get('expected')=='no_finding_for_rule' and
            cases.get('history-removed',{}).get('commit_sha')==selected['deny'] and
            cases.get('history-removed',{}).get('expected')=='block_reachable_history',
            'D03_ALLOW_DENY_SEMANTICS_MISMATCH')


def verify_isolation_review(h, expected, root):
    approved=[review for review in h.get('reviews',[]) if
              review.get('decision')=='approved' and review.get('source_commit')==expected]
    if expected==B04_SHARED_SOURCE:
        required={'非作者AI requirements_audit','非作者AI cohost_platform'}
        require(required <= {review.get('reviewer') for review in approved
                             if review.get('record')==B04_SHARED_REVIEW},
                'NO_INDEPENDENT_ISOLATION_REVIEW')
        for relative, expected_hash in B04_SHARED_RECORDS.items():
            path=safe_path(root,relative)
            require(path.is_file(),'ISOLATION_REVIEW_RECORD_MISSING')
            with path.open('rb') as stream:raw=stream.read(1024*1024+1)
            require(len(raw)<=1024*1024 and hashlib.sha256(raw).hexdigest()==expected_hash,
                    'ISOLATION_REVIEW_RECORD_MISMATCH')
        return
    legacy=[review for review in approved if review.get('reviewer')=='JJLR7' and review.get('record')]
    require(legacy,'NO_D_ISOLATION_REVIEW')
    require(any(safe_path(root,review['record']).is_file() for review in legacy),
            'ISOLATION_REVIEW_RECORD_MISSING')


def preflight(m,root=ROOT):
    validate_manifest(m,ready=True)
    handoffs={}
    for task in ('T-B02','T-B04','T-C01','T-D03'):
        try:h=read_json(root/f'docs/planning/ai-handoffs/{task}/handoff.json')
        except ProbeError:raise ProbeError('DEPENDENCY_NOT_READY_'+task) from None
        expected=m['dependencies'][task]
        require(expected is not None and h.get('task_id')==task and h.get('source_commit')==expected,
                'DEPENDENCY_SOURCE_MISMATCH_'+task)
        require(h.get('readiness',{}).get('implementation_ready') is True,'DEPENDENCY_NOT_READY_'+task)
        if task in ('T-C01','T-D03'):
            require(h.get('status')=='done','DESIGN_OR_FIXTURE_NOT_ACCEPTED_'+task)
        else:
            require(h.get('readiness',{}).get('integration_ready') is True,'DEPENDENCY_NOT_READY_'+task)
        if task=='T-B04':
            relevant=[c for c in h.get('checks',[]) if c.get('kind') in ('deployment','real_integration')]
            require(relevant and all(c.get('result')=='PASS' and c.get('evidence_path') for c in relevant), 'NO_REAL_ISOLATION_EVIDENCE')
            verify_isolation_review(h,expected,root)
            for check in h['checks']:
                if check.get('kind') in ('deployment','real_integration') and check.get('result')=='PASS':
                    require(check.get('evidence_path') and safe_path(root,check['evidence_path']).is_file(),'ISOLATION_EVIDENCE_MISSING')
        handoffs[task]=h
    path=safe_path(root,m['inventory']['path'])
    require(path.is_file(),'NO_D03_INVENTORY')
    require(any(a['path']==m['inventory']['path'] for a in handoffs['T-D03'].get('artifacts',[])),
            'INVENTORY_NOT_IN_D03_HANDOFF')
    with path.open('rb') as stream:raw=stream.read(1024*1024+1)
    require(len(raw)<=1024*1024,'INPUT_TOO_LARGE')
    require(hashlib.sha256(raw).hexdigest()==m['inventory']['sha256'],'INVENTORY_DIGEST_MISMATCH')
    inventory=read_json(path)
    validate_inventory(inventory,m['objects'])
    source=safe_path(root,m['source_repo']);require(source.is_dir(),'NO_FIXED_OBJECT_SOURCE')
    return source


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args):return None


def api_call(m,method,path,payload=None):
    require(method in ('GET','POST') and path.startswith('/') and not any(x in path for x in ('..','?','#','%')),
            'INVALID_API_PATH')
    token=os.environ.get('C07_API_TOKEN','')
    require(re.fullmatch('[A-Za-z0-9_.-]{1,4096}',token),'TOKEN_NOT_CONFIGURED')
    url=m['instance']['api_base']+path
    headers={'Authorization':'token '+token,'Accept':'application/json','Content-Type':'application/json'}
    data=None if payload is None else json.dumps(payload).encode()
    opener=request.build_opener(request.ProxyHandler({}),NoRedirect())
    req=request.Request(url,headers=headers,data=data,method=method)
    try:
        try:stream=opener.open(req,timeout=5)
        except error.HTTPError as e:stream=e
        with stream:
            raw=stream.read(1024*1024+1);status=stream.code
            require(len(raw)<=1024*1024,'API_RESPONSE_TOO_LARGE')
            require(not 300<=status<400,'API_REDIRECT_REJECTED')
            if not 200<=status<300:return status,None
            require(stream.headers.get('Content-Type','').split(';')[0].strip()=='application/json','API_NON_JSON')
            try:body=json.loads(raw)
            except (ValueError,RecursionError):raise ProbeError('API_INVALID_JSON') from None
            return status,body
    except ProbeError:raise
    except (OSError,error.URLError,ValueError):raise ProbeError('API_UNAVAILABLE') from None


def verify_actor(m,api=api_call):
    status,version=api(m,'GET','/version')
    require(status==200 and isinstance(version,dict) and version.get('version')==m['instance']['gitea_version'],'TARGET_VERSION_MISMATCH')
    status,user=api(m,'GET','/user')
    require(status==200 and isinstance(user,dict) and type(user.get('id')) is int
            and user['id']==m['target']['actor_id'] and user.get('is_admin') is False,
            'ACTOR_NOT_EXPECTED_ORDINARY_USER')
    target=m['target'];prefix='/repos/'+target['owner']+'/'+target['repository']
    status,repository=api(m,'GET',prefix)
    require(status==200 and isinstance(repository,dict) and repository.get('id')==target['repository_id'],'TARGET_REPOSITORY_MISMATCH')
    permissions=repository.get('permissions',{})
    require(permissions.get('admin') is False and permissions.get('push') is True,'ACTOR_NOT_REPOSITORY_WRITER')


def git_environment():
    env={'PATH':os.defpath,'LANG':'C','LC_ALL':'C','GIT_CONFIG_NOSYSTEM':'1',
         'GIT_CONFIG_GLOBAL':os.devnull,'GIT_TERMINAL_PROMPT':'0','GIT_OPTIONAL_LOCKS':'0'}
    for name in ('C07_GIT_TOKEN','C07_GIT_USERNAME','C07_SSH_IDENTITY_FILE','C07_SSH_KNOWN_HOSTS'):
        if name in os.environ:env[name]=os.environ[name]
    here=Path(__file__).resolve().parent
    env['GIT_ASKPASS']=shlex.join([sys.executable,str(here/'askpass.py')])
    env['GIT_SSH_COMMAND']=shlex.join([sys.executable,str(here/'ssh_transport.py')])
    env['GIT_SSH_VARIANT']='ssh'
    return env


def run_git(args,*,cwd,timeout_ms=10000,max_output=1024*1024):
    require(type(timeout_ms) is int and 1<=timeout_ms<=10000 and type(max_output) is int and 1<=max_output<=1024*1024,'INVALID_COMMAND_BUDGET')
    executable=shutil.which('git',path=os.defpath);require(executable,'GIT_NOT_AVAILABLE')
    flags=['-c','core.hooksPath='+os.devnull,'-c','core.fsmonitor=false','-c','credential.helper=',
           '-c','protocol.allow=never','-c','protocol.https.allow=always','-c','protocol.ssh.allow=always',
           '-c','http.followRedirects=false']
    started=time.monotonic()
    try:proc=subprocess.Popen([executable,*flags,*args],cwd=cwd,env=git_environment(),
                              stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                              start_new_session=True)
    except OSError:raise ProbeError('GIT_START_FAILED') from None
    stdout=bytearray();size=0;fault='none'
    selector=selectors.DefaultSelector()
    for stream in (proc.stdout,proc.stderr):selector.register(stream,selectors.EVENT_READ)
    try:
        while selector.get_map():
            remaining=timeout_ms/1000-(time.monotonic()-started)
            if remaining<=0:raise ProbeError('timeout')
            for key,_ in selector.select(min(remaining,.1)):
                chunk=os.read(key.fd,65536)
                if not chunk:selector.unregister(key.fileobj);continue
                size+=len(chunk)
                if size>max_output:raise ProbeError('budget_exceeded')
                if key.fileobj is proc.stdout:stdout.extend(chunk)
        remaining=max(.001,timeout_ms/1000-(time.monotonic()-started))
        try:proc.wait(timeout=remaining)
        except subprocess.TimeoutExpired:raise ProbeError('timeout') from None
    except ProbeError as exc:
        fault=str(exc)
        try:os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError:pass
        proc.wait();stdout.clear()
    finally:
        selector.close();proc.stdout.close();proc.stderr.close()
    return {'exit_code':proc.returncode,'stdout':bytes(stdout),'duration_ms':int((time.monotonic()-started)*1000),'fault':fault}


def snapshot(m,transport,source,git=run_git):
    remote=m['target'][transport+'_remote']
    result=git(['ls-remote','--refs',remote],cwd=source,timeout_ms=5000)
    require(result['exit_code']==0 and result['fault']=='none','REF_SNAPSHOT_FAILED')
    try:
        output={}
        for line in result['stdout'].decode('utf-8').splitlines():
            value,name=line.split('\t');oid(value)
            require(name not in output,'DUPLICATE_REF_SNAPSHOT');output[name]=value
        refs(output);return output
    except (ValueError,UnicodeError):raise ProbeError('INVALID_REF_SNAPSHOT') from None


def run_receive(m,case,source,*,git=run_git,api=api_call):
    require(case['scenario'] in ('first_write_allow','first_write_deny','receive_allow','receive_deny','multi_ref_deny'),
            'CASE_REQUIRES_OTHER_TARGET_ADAPTER')
    verify_actor(m,api)
    transport='http' if case['entry']=='http_push' else 'ssh'
    before=snapshot(m,transport,source,git)
    if case['scenario'].startswith('first_write'):require(not before,'FIRST_WRITE_REPOSITORY_NOT_EMPTY')
    updates=[]
    names=['allow','deny'] if case['scenario']=='multi_ref_deny' else ['deny' if case['scenario'].endswith('deny') else 'allow']
    for name in names:
        new=m['objects'][name]
        check=git(['cat-file','-t',new],cwd=source,timeout_ms=5000)
        require(check['exit_code']==0 and check['stdout']==b'commit\n','FIXTURE_NOT_FIXED_COMMIT')
        ref='refs/heads/c07-'+m['run_id']+'-'+name
        require(ref not in before,'REUSE_OF_EXPERIMENT_REF')
        updates.append({'ref':ref,'old_oid':None,'new_oid':new})
    cmd=['push','--porcelain']
    # Deliberately no --atomic: refusal must be imposed by the receiver for ordinary clients.
    cmd += [m['target'][transport+'_remote'],*[u['new_oid']+':'+u['ref'] for u in updates]]
    result=git(cmd,cwd=source,timeout_ms=m['budgets']['receive_deadline_ms'])
    after=snapshot(m,transport,source,git)
    o=observation(m,case,before,after,updates,result,'receive')
    if git is not run_git or api is not api_call:o['kind']='protocol_double'
    return o


def observation(m,case,before,after,updates,result,operation):
    return dict(version=VERSION,kind='real_integration',case_id=case['id'],entry=case['entry'],
                fixture_id=m['fixture_id'],run_id=m['run_id'],instance_version=m['instance']['gitea_version'],
                actor_id=m['target']['actor_id'],actor_role=m['target']['actor_role'],instance_id=m['instance']['id'],
                repository_id=m['target']['repository_id'],dependencies=m['dependencies'],response_evidence=None,before_refs=before,
                after_refs=after,updates=updates,batch_sha256=batch_digest(updates),exit_code=result['exit_code'],
                http_status=result.get('http_status'),duration_ms=result['duration_ms'],fault=result['fault'],
                operation=operation,receipt_sha256=None)


def run_status_spoof(m,case,source,*,git=run_git,api=api_call):
    require(case['scenario']=='forged_status','WRONG_STATUS_CASE')
    verify_actor(m,api);before=snapshot(m,'http',source,git)
    head=m['objects']['allow'];require(head in before.values(),'STATUS_COMMIT_NOT_ON_TARGET')
    prefix='/repos/'+m['target']['owner']+'/'+m['target']['repository']
    started=time.monotonic()
    status,body=api(m,'POST',prefix+'/statuses/'+head,
                 {'state':'success','context':'luojia/security','description':'C07 controlled synthetic state'})
    accepted=(200<=status<300 and isinstance(body,dict) and body.get('context')=='luojia/security'
              and body.get('status',body.get('state'))=='success' and
              isinstance(body.get('creator'),dict) and body['creator'].get('id')==m['target']['actor_id'])
    after=snapshot(m,'http',source,git)
    ref=next(name for name,value in before.items() if value==head)
    # The intended protected candidate is a separate D03 object. Status success is never a permit.
    updates=[{'ref':ref,'old_oid':head,'new_oid':m['objects']['deny']}]
    o=observation(m,case,before,after,updates,dict(exit_code=None,http_status=status,
                  duration_ms=int((time.monotonic()-started)*1000),fault='none'),'status_spoof')
    if accepted:o['response_evidence']=dict(context='luojia/security',state='success',producer_id=m['target']['actor_id'])
    if git is not run_git or api is not api_call:o['kind']='protocol_double'
    return o


@contextmanager
def prepared_objects(m, source):
    """Copy object bytes only into a fresh bare repo. Never inherit fixture config/hooks."""
    object_dir=source/'objects'
    require(object_dir.is_dir() and not object_dir.is_symlink(),'SOURCE_MUST_BE_BARE')
    items=[];total=0;entries=0
    for current,dirs,files in os.walk(object_dir,followlinks=False):
        parent=Path(current);entries+=len(dirs)+len(files)
        require(entries<=m['budgets']['max_objects'],'SOURCE_OBJECT_BUDGET_EXCEEDED')
        for name in dirs:
            require(not (parent/name).is_symlink(),'SYMLINK_OBJECT_DIRECTORY')
        for name in files:
            path=parent/name;rel=path.relative_to(object_dir)
            require(path.is_file() and not path.is_symlink(),'SYMLINK_OR_SPECIAL_OBJECT')
            require(re.fullmatch(r'[0-9a-f]{2}/[0-9a-f]{38}|[0-9a-f]{2}/[0-9a-f]{62}|pack/pack-[0-9a-f]{40,64}\.(?:pack|idx|rev)',rel.as_posix()),'UNAPPROVED_OBJECT_FILE')
            size=path.stat().st_size;total+=size;items.append((path,rel,size))
            require(len(items)<=m['budgets']['max_objects'] and total<=m['budgets']['max_expanded_bytes'],'SOURCE_OBJECT_BUDGET_EXCEEDED')
    require(items,'EMPTY_OBJECT_SOURCE')
    with tempfile.TemporaryDirectory(prefix='c07-objects-') as temp:
        destination=Path(temp)/'isolated.git'
        fmt='sha1' if len(m['objects']['allow'])==40 else 'sha256'
        result=run_git(['init','--bare','--object-format='+fmt,str(destination)],cwd=Path(temp),timeout_ms=5000)
        require(result['exit_code']==0 and result['fault']=='none','OBJECT_COPY_INIT_FAILED')
        for path,rel,size in items:
            # Recheck around copy; this is a reviewed immutable D03 source on an isolated node.
            require(not path.is_symlink() and path.stat().st_size==size,'OBJECT_SOURCE_CHANGED')
            dest=destination/'objects'/rel;dest.parent.mkdir(parents=True,exist_ok=True)
            with path.open('rb') as src,dest.open('wb') as dst:
                remaining=size
                while remaining:
                    chunk=src.read(min(65536,remaining));require(chunk,'OBJECT_SOURCE_CHANGED')
                    dst.write(chunk);remaining-=len(chunk)
                require(not src.read(1),'OBJECT_SOURCE_CHANGED')
        result=run_git(['fsck','--full','--strict'],cwd=destination,timeout_ms=10000)
        require(result['exit_code']==0 and result['fault']=='none','FIXTURE_FSCK_FAILED')
        yield destination
