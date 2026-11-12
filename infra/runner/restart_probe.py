#!/usr/bin/env python3
"""Bounded crash/restart test of only the B04 controller/runtime component."""
import argparse
import json
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import time

import demo
import lifecycle


def exercise():
    admitted, policy = demo.current_admission()
    _, before = demo.platform_snapshot()
    controller = lifecycle.Controller(demo.ROOT / 'controller.json', demo.STATE)
    controller.startup_recover()
    command = [sys.executable, str(demo.ROOT / 'lifecycle.py'), '--config',
               str(demo.ROOT / 'controller.json'), '--state', str(demo.STATE), 'timeout']
    child = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, env=demo.ENV)
    killed = False
    try:
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            journal = json.loads((demo.STATE / 'journal.json').read_text())
            if journal.get('phase') == 'running':
                child.send_signal(signal.SIGKILL)
                killed = True
                break
            if child.poll() is not None:
                raise RuntimeError('controlled probe exited before crash point')
            time.sleep(.05)
        if not killed:
            raise RuntimeError('fixed sleep probe did not reach running state')
        child.communicate(timeout=5)
        inventory = controller._inventory()
        if len(inventory) != 1:
            raise RuntimeError('crash probe did not leave exactly one owned environment')
        # Only this project's execution daemon is restarted. Platform services
        # continue on their original daemon, networks and resource group.
        demo.run(['systemctl', 'restart', 'luojia-b04-docker.service'], timeout=45)
        demo.run(['systemctl', 'is-active', 'luojia-b04-recover.service'])
        recovered = json.loads((demo.STATE / 'journal.json').read_text())
        if (recovered.get('phase') != 'idle' or len(recovered.get('recovered', [])) != 1
                or controller._inventory() or (demo.STATE / 'paused.json').exists()):
            raise RuntimeError('automatic component startup recovery incomplete')
        _, after = demo.platform_snapshot()
        if before != after:
            raise RuntimeError('platform identity/health changed during execution component restart')
        return {'version': 'b04-controlled-component-restart-v1', 'ok': True,
                'source_commit': policy['source_commit'], 'admission': admitted,
                'controller_killed_only': True, 'orphan_count_before_restart': len(inventory),
                'daemon_restarted': 'luojia-b04-docker.service',
                'automatic_recovery': recovered, 'remaining_owned_containers': 0,
                'platform_unchanged_and_healthy': True,
                'host_crash': 'NOT_RUN; service-internal synthetic interruption tests cover this boundary'}
    finally:
        if child.poll() is None:
            child.kill()
            child.communicate(timeout=5)
        # On any interrupted experiment explicitly recover only exact ownership.
        # Failure retains the controller's pause marker and audit for diagnosis.
        controller.startup_recover()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args()
    result = exercise()
    args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'ok': result['ok'], 'remaining_owned_containers': 0}))


if __name__ == '__main__':
    main()
