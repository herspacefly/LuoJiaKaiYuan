#!/usr/bin/env python3
"""Read final B04 facts and verify deployed admission rejects; no job is started."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = Path('/opt/luojia/b04-demo/infra/runner')
OUT = ROOT.parents[1]
sys.path.insert(0, str(ROOT))
import admission
import demo
import lifecycle
import setup_runtime


def run(args):
    return subprocess.check_output(args, text=True, timeout=15).strip()


def main():
    controller = lifecycle.Controller(ROOT / 'controller.json', demo.STATE)
    info = controller._runtime_identity()
    platform = json.loads(run(['docker', '--host', 'unix:///var/run/docker.sock', 'info', '--format', '{{json .}}']))
    assert info['ID'] != platform['ID']
    assert info['Containerd']['Address'] != platform['Containerd']['Address']
    assert not controller._inventory()
    assert not run(['docker', '--host', demo.SOCKET, 'ps', '-aq'])
    assert not run(['docker', '--host', demo.SOCKET, 'volume', 'ls', '-q'])
    policy = admission.load_policy(root=ROOT)
    descriptor = admission.reviewed_descriptor(policy)
    targets = [{'name': name, 'host': '10.0.0.1', 'port': 12345} for name in sorted(lifecycle.DENIAL_CLASSES)]
    actual = controller.runner
    calls = []
    def tracked(*args, **kwargs):
        calls.append(args[0])
        return actual(*args, **kwargs)
    controller.runner = tracked
    cases = {}
    for name, change in {'unknown_commit': {'source_commit': '0'*40}, 'fork': {'fork': True},
                         'unknown_workflow': {'workflow_sha256': '0'*64},
                         'missing_configuration': {'config_sha256': {}}}.items():
        calls.clear()
        try:
            controller.run_probe('reject-' + name, 'marker-12345678', targets,
                                 descriptor={**descriptor, **change})
        except lifecycle.Refused as error:
            assert not calls
            cases[name] = {'refused': True, 'docker_calls': 0, 'reason': str(error)}
        else:
            raise AssertionError('unexpected admission ' + name)
    calls.clear()
    try:
        controller.run_probe('reject-coverage', 'marker-12345678', [], descriptor=descriptor)
    except lifecycle.Refused as error:
        assert not calls
        cases['missing_denial_coverage'] = {'refused': True, 'docker_calls': 0, 'reason': str(error)}
    else:
        raise AssertionError('missing coverage admitted')
    configuration = {**controller.config, 'image_id': 'python:latest'}
    temporary = ROOT / '.local/mutable-image-test.json'
    temporary.write_text(json.dumps(configuration))
    try:
        try:
            lifecycle.Controller(temporary, controller.state)
        except lifecycle.Refused as error:
            cases['mutable_image'] = {'refused': True, 'docker_calls': 0, 'reason': str(error)}
        else:
            raise AssertionError('mutable image admitted')
    finally:
        temporary.unlink()
    (OUT / 'failure-closed.json').write_text(json.dumps({'source_commit': policy['source_commit'],
        'kind': 'deployed controller admission, no job execution', 'cases': cases,
        'remaining_owned_containers': 0, 'ok': len(cases) == 6}, indent=2) + '\n')
    files = {}
    for path in sorted(ROOT.rglob('*')):
        relative = path.relative_to(ROOT)
        if path.is_file() and '.local' not in relative.parts and '__pycache__' not in relative.parts and path.name != 'controller.json':
            metadata = path.stat()
            assert metadata.st_uid == 0 and not metadata.st_mode & 0o022
            files[str(relative)] = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                                    'uid': metadata.st_uid, 'mode': oct(stat.S_IMODE(metadata.st_mode))}
    units = {}
    for name in ['luojia-b04-containerd.service', 'luojia-b04-docker.service',
                 'luojia-b04-recover.service', r'var-lib-luojia\x2db04.mount']:
        enabled = run(['systemctl', 'is-enabled', name])
        status = dict(line.split('=', 1) for line in run(['systemctl', 'show', name,
            '-p', 'ActiveState', '-p', 'SubState', '-p', 'Result']).splitlines())
        assert enabled == 'enabled' and status['ActiveState'] == 'active'
        units[name] = {'enabled': enabled, **status}
    setup_runtime.verify_mount()
    backing = run(['losetup', '--noheadings', '--output', 'BACK-FILE',
                   json.loads(run(['findmnt', '-J', '--mountpoint', '/var/lib/luojia-b04', '-o', 'SOURCE']))['filesystems'][0]['source']])
    project, services = demo.platform_snapshot()
    suite = json.loads((OUT / 'cohost-suite.json').read_text())
    restart = json.loads((OUT / 'restart.json').read_text())
    assert suite['ok'] and restart['ok'] and suite['source_commit'] == restart['source_commit'] == policy['source_commit']
    assert len(suite['runs']) == 5 and all(item['cleanup']['status'] == 'clean' for item in suite['runs'])
    assert suite['platform'] == services and restart['platform_unchanged_and_healthy']
    initial = json.loads(Path('/opt/luojia/b04-platform/b04-platform-receipt.json').read_text())
    assert {item['service']: item['id'] for item in initial['containers']} == {name: item['id'] for name, item in services.items()}
    result = {'ok': True, 'recorded_at': datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
        'source_commit': policy['source_commit'], 'files': files, 'units': units,
        'runtime': {key: info[key] for key in ['ID', 'ServerVersion', 'DockerRootDir', 'CgroupDriver', 'CgroupVersion', 'Containerd']},
        'platform_daemon': {key: platform[key] for key in ['ID', 'ServerVersion', 'DockerRootDir', 'Containerd']},
        'private_containerd_pid': run(['systemctl', 'show', 'luojia-b04-containerd.service', '-p', 'MainPID', '--value']),
        'runtime_pool': run(['systemctl', 'show', 'luojia-b04.slice', '-p', 'MemoryLimit', '-p', 'CPUQuotaPerSecUSec', '-p', 'TasksMax']),
        'loop_backing_file': backing, 'runtime_disk_bytes': Path('/var/lib/luojia-b04.ext4').stat().st_size,
        'platform': services, 'platform_project': project, 'platform_matches_initial_container_ids': True,
        'remaining_owned_containers': 0, 'remaining_all_private_containers': 0, 'private_volumes': 0,
        'listeners': run(['ss', '-H', '-lnt']), 'paused': (demo.STATE / 'paused.json').exists()}
    assert result['runtime_disk_bytes'] == 2147483648 and not result['paused']
    (OUT / 'after.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'ok': True, 'source_commit': policy['source_commit'], 'verified_files': len(files),
                      'owned_containers': 0, 'platform_healthy': True}))


if __name__ == '__main__':
    main()
