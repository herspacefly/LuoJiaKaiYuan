#!/usr/bin/env python3
"""Reviewed, offline B04 probe orchestration on the cohosted demonstration."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import threading
import urllib.request
from contextlib import contextmanager

import admission
import lifecycle
import manage

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / '.local'
SOCKET = 'unix:///run/luojia-b04/docker.sock'
STATE = Path('/var/lib/luojia-b04-controller')
ENV = {'PATH': '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
       'HOME': '/root', 'DOCKER_CONFIG': '/run/luojia-b04/client'}


def run(args, timeout=60):
    r = subprocess.run(args, capture_output=True, text=True, timeout=timeout, env=ENV)
    if r.returncode:
        raise RuntimeError('trusted controller command failed: ' + args[0] + ' ' + r.stderr[-1000:])
    return r.stdout.strip()


def docker(*args):
    return run(['docker', '--host', SOCKET, *args])


def current_admission():
    policy = admission.load_policy(root=ROOT)
    descriptor = json.loads((LOCAL / 'submission.json').read_text())
    return admission.admit(descriptor, root=ROOT), policy


def prepare():
    """Build trusted fixed code only; image ingress remains outside every job."""
    policy = admission.load_policy(root=ROOT)
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    (LOCAL / 'submission.json').write_text(json.dumps(admission.reviewed_descriptor(policy)))
    current_admission()
    manage.check(require_resolved=True)
    base = manage.base_image_ref(manage.load_json(manage.LOCK_PATH))
    # Import the already verified digest from the maintenance daemon. No job is
    # created there; both daemons verify the same immutable image manifest.
    run(['docker', '--host', 'unix:///var/run/docker.sock', 'pull', base], timeout=180)
    base_id = run(['docker', '--host', 'unix:///var/run/docker.sock', 'image', 'inspect', '--format', '{{.Id}}', base])
    if not lifecycle.SHA.fullmatch(base_id):
        raise RuntimeError('official base image did not resolve to an immutable local ID')
    archive = LOCAL / 'base-image.tar'
    try:
        run(['docker', '--host', 'unix:///var/run/docker.sock', 'save', '-o', str(archive), base])
        docker('load', '-i', str(archive))
        if docker('image', 'inspect', '--format', '{{.Id}}', base_id) != base_id:
            raise RuntimeError('imported base content ID mismatch')
    finally:
        archive.unlink(missing_ok=True)
    policy_hash = manage.sha256_file(ROOT / 'isolation-policy.json')
    probe_hash = manage.sha256_file(ROOT / 'probe.py')
    env = dict(ENV, DOCKER_BUILDKIT='0')
    command = ['docker', '--host', SOCKET, 'build', '--network=none', '--pull=false',
               '--build-arg', 'BASE_IMAGE=' + base_id, '--label', 'org.luojia.policy-sha256=' + policy_hash,
               '--label', 'org.luojia.probe-sha256=' + probe_hash,
               '-f', str(ROOT / 'Dockerfile.probe'), '-t', 'luojia/b04-demo:reviewed', str(ROOT)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=120, env=env)
    if result.returncode:
        raise RuntimeError('fixed image build failed: ' + result.stderr[-1000:])
    image_id = docker('image', 'inspect', '--format', '{{.Id}}', 'luojia/b04-demo:reviewed')
    info = json.loads(docker('info', '--format', '{{json .}}'))
    config = {'schema_version': 1, 'owner': 'luojia-b04-shared-demo', 'docker_socket': SOCKET,
              'docker_data_root': '/var/lib/luojia-b04', 'daemon_id': info['ID'],
              'image_id': image_id, 'policy_sha256': policy_hash, 'probe_sha256': probe_hash}
    target = ROOT / 'controller.json'
    target.write_text(json.dumps(config, indent=2) + '\n')
    target.chmod(0o600)
    return {'prepared': True, 'image_id': image_id, 'base_image': base, 'base_content_id': base_id,
            'daemon_id': info['ID'], 'policy_sha256': policy_hash, 'probe_sha256': probe_hash}


@contextmanager
def canary():
    # Non-loopback address avoids mistaking a job's own loopback for the host.
    interface = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        interface.connect(('100.100.100.200', 80))
        address = interface.getsockname()[0]
    finally:
        interface.close()
    server = manage._CanaryServer((address, 0), manage._CanaryHandler)
    thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .05}, daemon=True)
    thread.start()
    target = {'name': 'non_allowlisted_network', 'host': address, 'port': server.server_address[1]}
    try:
        yield target
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        if thread.is_alive():
            raise RuntimeError('canary listener did not stop')


def platform_snapshot():
    receipt = json.loads(Path('/opt/luojia/b04-platform/b04-platform-receipt.json').read_text())
    # Only task-owned project names returned by the installer are accepted.
    project = receipt['project']
    import re
    if not re.fullmatch(r'luojia-b02-[0-9a-f]{8}', project):
        raise RuntimeError('platform project is not B02-owned')
    ids = run(['docker', '--host', 'unix:///var/run/docker.sock', 'ps', '-q',
               '--filter', 'label=com.docker.compose.project=' + project]).split()
    if len(ids) != 3:
        raise RuntimeError('three healthy cohosted platform services required')
    result = {}
    for identifier in ids:
        item = json.loads(run(['docker', '--host', 'unix:///var/run/docker.sock', 'inspect', identifier]))[0]
        service = item['Config']['Labels']['com.docker.compose.service']
        if item['State'].get('Health', {}).get('Status') != 'healthy':
            raise RuntimeError('cohosted platform service unhealthy')
        result[service] = {'id': item['Id'], 'image': item['Image'], 'healthy': True,
                           'networks': {k: v['IPAddress'] for k, v in item['NetworkSettings']['Networks'].items()}}
    return project, result


def suite():
    accepted, policy = current_admission()
    controller = lifecycle.Controller(ROOT / 'controller.json', STATE)
    controller.startup_recover()
    project, before = platform_snapshot()
    data_net = project + '_data'
    targets = [{'name': 'platform_database', 'host': before['postgres']['networks'][data_net], 'port': 5432},
               {'name': 'platform_admin', 'host': before['gitea']['networks'][data_net], 'port': 3000},
               {'name': 'instance_metadata', 'host': '100.100.100.200', 'port': 80}]
    reports = []
    def execute(mode='probe', profile='reviewed_probe', cancel=None):
        current_admission()
        report = controller.run_probe('fixed-' + secrets.token_hex(6), 'marker-' + secrets.token_hex(8),
                                      targets if mode == 'probe' else [], mode=mode, profile=profile,
                                      cancel_event=cancel)
        if report['cleanup']['status'] != 'clean':
            raise RuntimeError('probe cleanup failed')
        reports.append(report)
        return report
    with canary() as extra:
        targets.append(extra)
        reachability = manage.control_plane_reachability(targets)
        # Only a fixed health endpoint, with no credentials or proxy inheritance.
        health_url = 'http://' + targets[1]['host'] + ':3000/api/healthz'
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(health_url, timeout=5) as response:
            if response.status != 200:
                raise RuntimeError('controller Gitea health path unavailable')
        for _ in range(2):
            report = execute()
            if report['policy_status'] != 'pass':
                raise RuntimeError('fixed isolation probe failed')
            manage.verify_probe_report(json.loads(report['logs'].splitlines()[-1]), targets,
                                       lifecycle.PROFILES['reviewed_probe'])
        report = execute('resource', 'limit_probe')
        if report['policy_status'] != 'pass':
            raise RuntimeError('fixed resource probe failed')
        manage.verify_resource_report(json.loads(report['logs'].splitlines()[-1]), lifecycle.PROFILES['limit_probe'])
        timeout = execute('sleep', 'timeout_probe')
        if timeout['execution']['status'] != 'timed_out':
            raise RuntimeError('wall timeout was not enforced')
        event = threading.Event()
        timer = threading.Timer(.5, event.set)
        timer.start()
        try:
            cancel = execute('sleep', 'timeout_probe', event)
        finally:
            timer.cancel()
        if cancel['execution']['status'] != 'cancelled':
            raise RuntimeError('cancellation was not enforced')
    _, after = platform_snapshot()
    if after != before:
        raise RuntimeError('cohosted platform identity changed during probes')
    if controller.startup_recover():
        raise RuntimeError('unexpected residue after probe suite')
    return {'version': 'b04-cohost-dynamic-v2', 'ok': True, 'admission': accepted,
            'source_commit': policy['source_commit'], 'platform': after,
            'controller_gitea_health_path': 'PASS', 'control_plane_targets': reachability,
            'runs': reports, 'canary_listener_closed': True, 'remaining_owned_containers': 0,
            'platform_unchanged_and_healthy': True,
            'scope': 'Fixed harmless probe only; no B05 workflow or uploaded code executed'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'suite', 'recover'])
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if os.geteuid() != 0:
        parser.error('trusted root controller required; never give this access to jobs')
    if args.action == 'prepare':
        result = prepare()
    elif args.action == 'suite':
        result = suite()
    else:
        result = {'recovered': lifecycle.Controller(ROOT / 'controller.json', STATE).startup_recover()}
    data = json.dumps(result, indent=2, sort_keys=True) + '\n'
    if args.report:
        args.report.write_text(data)
    print(data)


if __name__ == '__main__':
    # SIGTERM runs the same finally cleanup as Ctrl-C; SIGKILL is handled by the
    # durable journal and startup recovery, exercised with a controlled child.
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    main()
