#!/usr/bin/env python3
"""Operator-only Workbench replay of the already reviewed B05 fixed suite.

No deployment, credentials, target URL or user-supplied workflow is accepted.
The only remote mutations are the existing disposable B05 suite and its reports.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import secrets
import shlex
import subprocess
import time

ROOT = Path(__file__).resolve().parents[4]
BASE = Path('/opt/luojia/b05-demo')
INSTANCE = 'i-bp1cgu6q2xx1uelxxn18'
UPSTREAM = '78068bc6e74f6305e04330055302fc5534b83478'
PYTHON = str(BASE / '.local/venv/bin/python')


class RemoteExecutionUnknown(RuntimeError):
    """No authenticated CLI completion marker; a remote process may still run."""


def utc():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def remote(command, timeout=45):
    marker = 'TA06_STATUS_' + secrets.token_hex(12) + ':'
    wrapped = '(' + command + '); lj_a06_exit=$?; printf ' + shlex.quote('\n' + marker + '%s\n') + ' "$lj_a06_exit"'
    result = subprocess.run(['workbench', 'exec', '-i', INSTANCE, '-c', wrapped,
                             '--timeout', str(timeout)], capture_output=True, text=True,
                            timeout=timeout + 30)
    # Remote stderr can contain private suite diagnostics. Never replay it.
    match = re.search(r'\n' + re.escape(marker) + r'([0-9]{1,3})\n?$', result.stdout)
    if result.returncode or not match or int(match.group(1)) > 255:
        raise RemoteExecutionUnknown('REMOTE_EXECUTION_MAY_STILL_RUN')
    return int(match.group(1)), result.stdout[:match.start()]


def remote_json(script):
    code, output = remote(shlex.join([PYTHON, '-c', script]))
    if code:
        raise RuntimeError('WORKBENCH_READ_FAILED')
    try:
        return json.loads(output)
    except (ValueError, TypeError):
        raise RuntimeError('WORKBENCH_INVALID_JSON') from None


def observe():
    return remote_json('''import hashlib,json,pathlib,subprocess
b=pathlib.Path('/opt/luojia/b05-demo')
lock=json.loads((b/'real-results.json').read_text())['tool_lock']['files']
files={n:hashlib.sha256((b/'infra/runner'/n).read_bytes()).hexdigest() for n in lock}
def run(a):
 r=subprocess.run(a,capture_output=True,text=True,timeout=20)
 if r.returncode: raise RuntimeError('observation failed')
 return r.stdout.strip()
public=['docker','--host','unix:///var/run/docker.sock']
private=['docker','--host','unix:///run/luojia-b04/docker.sock']
platform={}
for s in ['gitea','postgres','caddy']:
 raw=run(public+['inspect','--format','{{.Id}} {{.State.StartedAt}} {{.State.Health.Status}}','luojia-b02-28e4378a-'+s+'-1']).split()
 platform[s]={'id':raw[0],'started_at':raw[1],'health':raw[2]}
info=json.loads(run(private+['info','--format','{{json .}}']))
mount=json.loads(run(['findmnt','-J','--mountpoint','/var/lib/luojia-b04','-o','TARGET,SOURCE,FSTYPE,OPTIONS']))['filesystems']
pool=dict(x.split('=',1) for x in run(['systemctl','show','luojia-b04.slice','-p','MemoryLimit','-p','CPUQuotaPerSecUSec','-p','TasksMax']).splitlines())
import os
fs=os.statvfs('/var/lib/luojia-b04')
memory=dict((x.split(':',1)[0],int(x.split()[1])*1024) for x in pathlib.Path('/proc/meminfo').read_text().splitlines())
print(json.dumps({'source_files':files,'collector_sha256':hashlib.sha256((b/'docs/acceptance/evidence/T-B05/collect_server.py').read_bytes()).hexdigest(),
 'runtime_identity':{k:info.get(k) for k in ['ID','DockerRootDir','Containerd','SecurityOptions']},
 'pool':pool,'mount':mount,'backing_file':run(['losetup','--noheadings','--output','BACK-FILE',mount[0]['source']]) if len(mount)==1 else None,
 'disk_capacity_bytes':pathlib.Path('/var/lib/luojia-b04.ext4').stat().st_size,
 'disk_available_bytes':fs.f_bavail*fs.f_frsize,'memory_available_bytes':memory['MemAvailable'],
 'platform':platform,'private_containers':run(private+['ps','-aq']).split(),
 'private_volumes':run(private+['volume','ls','-q']).split(),
 'fixture_containers':run(public+['ps','-aq','--filter','label=org.luojia.task=T-B05']).split(),
 'fixture_networks':run(public+['network','ls','-q','--filter','label=org.luojia.task=T-B05']).split(),
 'units':run(['systemctl','is-active','luojia-b04-docker.service','luojia-b04-containerd.service','luojia-b04-recover.service']).splitlines(),
 'b04_paused':pathlib.Path('/var/lib/luojia-b04-controller/paused.json').exists(),
 'private_run_directories':sorted(str(p) for p in (b/'.local').glob('run-*'))}))''')


def validate_observation(facts):
    import ci_demo
    manifest = ci_demo.read_json(ci_demo.MANIFEST)
    expected = ci_demo.expected_tool_lock(manifest, True)['files']
    if facts['source_files'] != expected or any(
            digest(ROOT / 'infra/runner' / name) != value for name, value in expected.items()):
        raise RuntimeError('REVIEWED_SOURCE_DRIFT')
    if facts['collector_sha256'] != digest(ROOT / 'docs/acceptance/evidence/T-B05/collect_server.py'):
        raise RuntimeError('COLLECTOR_SOURCE_DRIFT')
    receipt = json.loads((ROOT / 'docs/acceptance/evidence/T-B04/shared-demo/runtime-receipt.json').read_text())
    identity = facts.get('runtime_identity', {})
    if (identity.get('ID') != receipt['daemon_id'] or identity.get('DockerRootDir') != receipt['data_root']
            or identity.get('Containerd') != receipt['containerd']
            or not any('seccomp' in x for x in identity.get('SecurityOptions', []))):
        raise RuntimeError('RUNTIME_IDENTITY_DRIFT')
    platform = json.loads((ROOT / 'docs/acceptance/evidence/T-B04/shared-demo/platform-receipt.json').read_text())
    expected_platform = {x['service']: x['id'] for x in platform['containers']}
    if set(facts['platform']) != set(expected_platform) or any(
            facts['platform'][s]['id'] != identifier for s, identifier in expected_platform.items()):
        raise RuntimeError('PLATFORM_IDENTITY_DRIFT')
    pool = facts.get('pool', {})
    if (str(pool.get('MemoryLimit')) != '1073741824' or str(pool.get('TasksMax')) != '256'
            or pool.get('CPUQuotaPerSecUSec') not in ('750ms', '750000us')):
        raise RuntimeError('RESOURCE_POOL_DRIFT')
    mounts = facts.get('mount', [])
    if (len(mounts) != 1 or mounts[0].get('target') != '/var/lib/luojia-b04'
            or mounts[0].get('fstype') != 'ext4' or not mounts[0].get('source', '').startswith('/dev/loop')
            or not {'nodev', 'nosuid'} <= set(mounts[0].get('options', '').split(','))
            or facts.get('backing_file') != '/var/lib/luojia-b04.ext4'
            or facts.get('disk_capacity_bytes') != 2147483648):
        raise RuntimeError('RUNTIME_MOUNT_DRIFT')
    # Operator admission headroom for the tiny fixed build/test, not a product capacity claim.
    if facts.get('disk_available_bytes', 0) < 256 * 1024**2 or facts.get('memory_available_bytes', 0) < 512 * 1024**2:
        raise RuntimeError('INSUFFICIENT_DEMO_HEADROOM')
    if (facts['private_containers'] or facts['private_volumes'] or facts['fixture_containers']
            or facts.get('fixture_networks') != []
            or facts['b04_paused'] or facts['units'] != ['active'] * 3
            or any(x['health'] != 'healthy' for x in facts['platform'].values())):
        raise RuntimeError('RUNTIME_NOT_ADMISSIBLE')


def run_remote_suite(folder, deadline_seconds=900):
    """Start once with detached I/O, then use short read-only status requests.

    A lost transport completion never restarts the operation. The exact folder
    is already in the durable local receipt for operator reconciliation.
    """
    suite = [PYTHON, str(BASE / 'infra/runner/actions_suite.py'), '--report', str(folder / 'suite.json')]
    after = [PYTHON, str(BASE / 'docs/acceptance/evidence/T-B05/collect_server.py'),
             '--suite-report', str(folder / 'suite.json'), '--output', str(folder / 'after.json')]
    payload = '''import json,pathlib,subprocess,time,os
os.umask(0o077)
p=pathlib.Path(FOLDER)
result={'version':'ta06-background-ci-status-v1','suite_exit_code':None,'after_exit_code':None}
try:
 with (p/'stdout').open('wb') as out,(p/'stderr').open('wb') as err:
  result['suite_exit_code']=subprocess.run(SUITE,stdout=out,stderr=err).returncode
  result['after_exit_code']=subprocess.run(AFTER,stdout=out,stderr=err).returncode
finally:
 result['finished_at_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
 temp=p/'status.partial';temp.write_text(json.dumps(result));temp.replace(p/'status.json')
'''.replace('FOLDER', repr(str(folder))).replace('SUITE', repr(suite)).replace('AFTER', repr(after))
    launch = '''import json,pathlib,subprocess,os
os.umask(0o077)
p=pathlib.Path(FOLDER);p.mkdir(mode=0o700)
with (p/'launcher.stdout').open('wb') as out,(p/'launcher.stderr').open('wb') as err:
 child=subprocess.Popen([PYTHON,'-c',PAYLOAD],start_new_session=True,stdin=subprocess.DEVNULL,stdout=out,stderr=err)
record={'version':'ta06-background-ci-launch-v1','pid':child.pid}
(p/'launch.json').write_text(json.dumps(record));print(json.dumps(record))
'''.replace('FOLDER', repr(str(folder))).replace('PYTHON', repr(PYTHON)).replace('PAYLOAD', repr(payload))
    launched = remote_json(launch)
    if launched.get('version') != 'ta06-background-ci-launch-v1' or type(launched.get('pid')) is not int or launched['pid'] <= 0:
        raise RemoteExecutionUnknown('REMOTE_LAUNCH_UNCONFIRMED')
    deadline = time.monotonic() + deadline_seconds
    status_read = ('import pathlib,json;p=pathlib.Path(' + repr(str(folder / 'status.json')) + ');'
                   'print(p.read_text() if p.exists() else json.dumps({"running":True}))')
    while time.monotonic() < deadline:
        status = remote_json(status_read)
        if status.get('version') == 'ta06-background-ci-status-v1':
            if any(type(status.get(key)) is not int for key in ('suite_exit_code', 'after_exit_code')):
                raise RemoteExecutionUnknown('REMOTE_EXECUTION_RESULT_INCOMPLETE')
            return status, launched
        if status != {'running': True}:
            raise RemoteExecutionUnknown('REMOTE_STATUS_INVALID')
        time.sleep(5)
    raise RemoteExecutionUnknown('REMOTE_EXECUTION_MAY_STILL_RUN')


def collect(output):
    if output.exists():
        raise RuntimeError('REPORT_DIRECTORY_EXISTS')
    output.mkdir(parents=True)
    receipt_path = output / 'ci-collection.json'
    initial = {'version': 'ta06-ci-collection-v1', 'transport': 'workbench', 'source_commit': UPSTREAM,
               'started_at_utc': utc(), 'result': 'FAIL', 'suite_exit_code': None,
               'after_exit_code': None, 'post_observation': 'NOT_RUN', 'remote_started': False}
    receipt_path.write_text(json.dumps(initial, indent=2) + '\n')
    try:
        return collect_inner(output, initial)
    except (Exception, KeyboardInterrupt) as exc:
        current = json.loads(receipt_path.read_text())
        current['result'] = 'FAIL'
        current['error_type'] = type(exc).__name__
        current['collected_at_utc'] = utc()
        # A transport timeout may leave its remote process alive: do not reuse that
        # shell or claim cleanup. The exact directory remains in the failure receipt.
        if isinstance(exc, (subprocess.TimeoutExpired, RemoteExecutionUnknown)):
            current['post_observation'] = 'NOT_RUN_REMOTE_EXECUTION_MAY_STILL_RUN'
        elif current.get('remote_started') is False:
            current['post_observation'] = 'NOT_RUN_LOCAL_PREREQUISITE_REFUSED'
        elif current.get('post_observation') != 'PASS':
            try:
                after = observe()
                (output / 'ci-observation-after.json').write_text(json.dumps(after, indent=2) + '\n')
                current['post_observation'] = 'RECORDED_SEE_REPORT'
            except Exception:
                current['post_observation'] = 'NOT_RUN_OBSERVATION_FAILED'
        receipt_path.write_text(json.dumps(current, indent=2) + '\n')
        raise


def collect_inner(output, initial):
    import ci_demo
    manifest = ci_demo.read_json(ci_demo.MANIFEST)
    ci_demo.check_prerequisites(ROOT, manifest)
    initial['remote_started'] = True
    (output / 'ci-collection.json').write_text(json.dumps(initial, indent=2) + '\n')
    before = observe()
    validate_observation(before)
    (output / 'ci-before.json').write_text(json.dumps(before, indent=2) + '\n')
    folder = BASE / '.local' / ('ta06-' + secrets.token_hex(6))
    started = utc()
    command = shlex.join([PYTHON, str(BASE / 'infra/runner/actions_suite.py'), '--report', str(folder / 'suite.json')])
    initial.update(remote_output_directory=str(folder), command_or_step=command)
    (output / 'ci-collection.json').write_text(json.dumps(initial, indent=2) + '\n')
    after_command = shlex.join([PYTHON, str(BASE / 'docs/acceptance/evidence/T-B05/collect_server.py'),
                               '--suite-report', str(folder / 'suite.json'), '--output', str(folder / 'after.json')])
    status, launch = run_remote_suite(folder)
    suite_code, after_code = status['suite_exit_code'], status['after_exit_code']
    # Only B05's deliberately sanitized public reports are transferred.
    reports = remote_json('import json,pathlib; p=pathlib.Path(' + repr(str(folder)) + '); '
                          'print(json.dumps({n:json.loads((p/n).read_text()) for n in ["suite.json","after.json"]}))')
    for name, value in reports.items():
        (output / ('ci-' + name)).write_text(json.dumps(value, indent=2) + '\n')
    after = observe()
    (output / 'ci-observation-after.json').write_text(json.dumps(after, indent=2) + '\n')
    receipt = {'version': 'ta06-ci-collection-v1', 'transport': 'workbench', 'instance_id': INSTANCE,
               'source_commit': UPSTREAM, 'command_or_step': command + '; ' + after_command,
               'source_role': 'upstream_base; current source revision separately bound',
               'source_revision': manifest.get('current_revision', {}).get('version'),
               'source_manifest_sha256': digest(ci_demo.MANIFEST),
               'execution_mode': 'start once detached; short read-only status polling',
               'remote_launch': launch, 'remote_status': status,
               'suite_exit_code': suite_code, 'after_exit_code': after_code,
               'suite_report_sha256': digest(output / 'ci-suite.json'),
               'after_report_sha256': digest(output / 'ci-after.json'),
               'started_at_utc': started, 'collected_at_utc': utc(),
               'runtime_source_files': after['source_files'], 'remote_output_directory': str(folder),
               'fixture_networks_after': after['fixture_networks'],
               'new_private_run_directories': sorted(set(after['private_run_directories']) - set(before['private_run_directories'])),
               'original_platform_unchanged': before['platform'] == after['platform'],
               'post_observation': 'PASS',
               'result': 'FAIL'}
    (output / 'ci-collection.json').write_text(json.dumps(receipt, indent=2) + '\n')
    validate_observation(after)
    if suite_code or after_code or not receipt['original_platform_unchanged']:
        raise RuntimeError('CI_REPLAY_FAILED_SEE_PUBLIC_REPORTS')
    if reports['suite.json'].get('result') != 'PASS' or reports['after.json'].get('ok') is not True:
        raise RuntimeError('CI_REPORT_NOT_PASS')
    import ci_demo
    # Exit zero alone is insufficient: check every fixed case, native binding,
    # identity revocation, scan NOT_RUN and cleanup using the independent reader.
    ci_demo.audit(suite_path=output / 'ci-suite.json', after_path=output / 'ci-after.json',
                  receipt_path=output / 'ci-collection.json')
    receipt['result'] = 'PASS'
    (output / 'ci-collection.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-disposable-write', action='store_true')
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args()
    if not args.allow_disposable_write:
        parser.error('requires --allow-disposable-write; run ci_demo.py for a read-only audit')
    try:
        destination = args.output_dir.resolve()
        destination.relative_to(Path(__file__).resolve().parent / 'runs')
        result = collect(destination)
        print(json.dumps({'result': result['result'], 'output': str(destination)}))
        return 0
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as exc:
        # Only fixed operator diagnostic codes, never remote output or secrets.
        reason = str(exc) if isinstance(exc, RuntimeError) and re.fullmatch('[A-Z_]+', str(exc)) else type(exc).__name__
        print(json.dumps({'result': 'FAIL', 'reason': reason}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
