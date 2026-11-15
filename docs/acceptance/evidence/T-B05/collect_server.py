#!/usr/bin/env python3
"""Read-only post-run evidence. Never emit inspect Env/config or credentials."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time


def run(args):
    r = subprocess.run(args, capture_output=True, text=True, timeout=20)
    if r.returncode:
        raise RuntimeError('read-only observation failed: ' + args[0])
    return r.stdout.strip()


def collect(report):
    deployment = Path('/opt/luojia/b05-demo')
    root = deployment / 'infra/runner'
    actual = json.loads(report.read_text())
    files = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
             for name in actual['tool_lock']['files']}
    public = ['docker', '--host', 'unix:///var/run/docker.sock']
    private = ['docker', '--host', 'unix:///run/luojia-b04/docker.sock']
    platform = {}
    for service in ('gitea', 'postgres', 'caddy'):
        name = 'luojia-b02-28e4378a-' + service + '-1'
        raw = run(public + ['inspect', '--format', '{{.Id}} {{.State.StartedAt}} {{.State.Health.Status}}', name]).split()
        if len(raw) != 3 or not re.fullmatch(r'[a-f0-9]{64}', raw[0]):
            raise RuntimeError('platform observation incomplete')
        platform[service] = {'id': raw[0], 'started_at': raw[1], 'health': raw[2]}
    private_containers = run(private + ['ps', '-aq']).split()
    private_volumes = run(private + ['volume', 'ls', '-q']).split()
    fixture_containers = run(public + ['ps', '-aq', '--filter', 'label=org.luojia.task=T-B05']).split()
    units = run(['systemctl', 'is-active', 'luojia-b04-docker.service', 'luojia-b04-containerd.service',
                 'luojia-b04-recover.service']).splitlines()
    results = {'recorded_at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
               'source_files': files, 'matches_real_suite_source': files == actual['tool_lock']['files'],
               'platform': platform, 'private_containers': private_containers, 'private_volumes': private_volumes,
               'fixture_containers': fixture_containers, 'units': units,
               'b04_paused': Path('/var/lib/luojia-b04-controller/paused.json').exists()}
    results['ok'] = (results['matches_real_suite_source'] and not private_containers and not private_volumes
                     and not fixture_containers and units == ['active'] * 3 and not results['b04_paused']
                     and all(v['health'] == 'healthy' for v in platform.values()))
    return results


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--suite-report', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    result = collect(args.suite_report)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'ok': result['ok']}))
    raise SystemExit(0 if result['ok'] else 2)
