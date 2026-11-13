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


class AutomaticRecoveryFailed(RuntimeError):
    """The automatic recovery unit reached a failed terminal state."""


class AutomaticRecoveryTimedOut(RuntimeError):
    """The automatic unit remains pending; another recovery must not race it."""


def wait_for_automatic_recovery(run=None, clock=None, sleeper=None, timeout=20, interval=.2):
    """Observe the already scheduled unit, without starting a replacement.

    The bounded wait includes each ``systemctl show`` call. Dependency arguments
    support trusted service doubles; production uses demo.run and monotonic time.
    An activating unit is pending, rather than evidence of failed recovery.
    """
    if not 0 < timeout <= 20 or not 0 < interval <= 1:
        raise ValueError('automatic recovery wait must be bounded to twenty seconds')
    run = demo.run if run is None else run
    clock = time.monotonic if clock is None else clock
    sleeper = time.sleep if sleeper is None else sleeper
    started = clock()
    deadline = started + timeout
    snapshot = {}
    while True:
        remaining = deadline - clock()
        if remaining <= 0:
            raise AutomaticRecoveryTimedOut('automatic recovery unit still pending: ' + json.dumps(snapshot, sort_keys=True))
        output = run(['systemctl', 'show', 'luojia-b04-recover.service',
                      '--property=ActiveState', '--property=SubState', '--property=Result'],
                     timeout=min(2, remaining))
        properties = {}
        for line in output.splitlines():
            if not line:
                continue
            key, separator, value = line.partition('=')
            if not separator or key in properties:
                raise RuntimeError('invalid automatic recovery unit status')
            properties[key] = value
        if set(properties) != {'ActiveState', 'SubState', 'Result'}:
            raise RuntimeError('automatic recovery unit status is incomplete')
        snapshot = properties
        if properties['ActiveState'] == 'failed':
            raise AutomaticRecoveryFailed('automatic recovery unit failed: ' + json.dumps(snapshot, sort_keys=True))
        if properties['ActiveState'] == 'active':
            if properties['Result'] != 'success' or properties['SubState'] != 'exited':
                raise AutomaticRecoveryFailed('automatic recovery oneshot did not finish successfully: ' + json.dumps(snapshot, sort_keys=True))
            if clock() > deadline:
                raise AutomaticRecoveryTimedOut('automatic recovery was not observed within its deadline')
            return {**snapshot, 'elapsed_seconds': round(clock() - started, 3)}
        sleeper(min(interval, max(0, deadline - clock())))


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
    restart_requested = False
    automatic_finished = False
    automatic_verified = False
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
        restart_requested = True
        demo.run(['systemctl', 'restart', 'luojia-b04-docker.service'], timeout=45)
        try:
            recovery_unit = wait_for_automatic_recovery()
            automatic_finished = True
        except AutomaticRecoveryFailed:
            # A terminal failed unit no longer holds the controller lock; a
            # later manual rescue remains a failure of automatic recovery.
            automatic_finished = True
            raise
        recovered = json.loads((demo.STATE / 'journal.json').read_text())
        if (recovered.get('phase') != 'idle' or len(recovered.get('recovered', [])) != 1
                or controller._inventory() or (demo.STATE / 'paused.json').exists()):
            raise RuntimeError('automatic component startup recovery incomplete')
        _, after = demo.platform_snapshot()
        if before != after:
            raise RuntimeError('platform identity/health changed during execution component restart')
        automatic_verified = True
        return {'version': 'b04-controlled-component-restart-v1', 'ok': True,
                'source_commit': policy['source_commit'], 'admission': admitted,
                'controller_killed_only': True, 'orphan_count_before_restart': len(inventory),
                'daemon_restarted': 'luojia-b04-docker.service',
                'automatic_recovery_unit': recovery_unit,
                'automatic_recovery': recovered, 'remaining_owned_containers': 0,
                'platform_unchanged_and_healthy': True,
                'host_crash': 'NOT_RUN; service-internal synthetic interruption tests cover this boundary'}
    finally:
        if child.poll() is None:
            child.kill()
            child.communicate(timeout=5)
        # Rescue only when no automatic restart was requested, or after the
        # automatic unit reached a terminal state and verification failed.
        # Never race a still-activating unit for its runtime lock, and never
        # replace its successful journal with a manual empty recovery record.
        if not restart_requested or (automatic_finished and not automatic_verified):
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
