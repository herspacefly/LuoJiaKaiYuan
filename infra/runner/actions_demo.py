#!/usr/bin/env python3
"""T-B05 trusted Actions control plane; only fixed bridge commands reach the host.

No repository checkout, action, expression or user command is executed here.
The native runner handles scheduling/logs; all sample computation uses B04.
"""
import argparse
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

import yaml
import actions_policy as policy_module

ROOT = Path(__file__).resolve().parent
DEPLOY = Path('/opt/luojia/b05-demo')
PYTHON = '/opt/luojia/b05-demo/.local/venv/bin/python'
LABEL = 'luojia-b05-reviewed'
WORKFLOW = '.gitea/workflows/reviewed.yaml'
MODES = {'success', 'failure', 'sleep'}


class Refused(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise Refused(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def private_json(path, value):
    path = Path(path)
    require(not path.is_symlink(), 'linked output refused')
    temporary = path.with_name(path.name + '.tmp-' + secrets.token_hex(4))
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def command(argv, *, timeout=60, env=None):
    result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, env=env)
    # Never surface subprocess stderr: CLI errors can contain credentials.
    require(result.returncode == 0, 'trusted command failed: ' + Path(argv[0]).name)
    return result.stdout


def free_port():
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        return listener.getsockname()[1]


def bridge_command(mode):
    require(mode in MODES, 'unknown fixture mode')
    return f'{PYTHON} {DEPLOY}/infra/runner/actions_demo.py bridge {mode}'


def workflow(mode, pull_only=False):
    # JSON is valid YAML and has no ambiguous YAML scalar/alias syntax.
    return (json.dumps({'name': 'T-B05 reviewed fixed sample',
                        'on': ['pull_request'] if pull_only else ['push', 'pull_request'],
                        'jobs': {'sample': {'name': 'sample', 'runs-on': LABEL,
                                            'steps': [{'run': bridge_command(mode)}]}}},
                       indent=2) + '\n').encode()


class StrictLoader(yaml.BaseLoader):
    """Read only strings and exact containers; aliases/duplicates are forbidden."""
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise Refused('workflow aliases refused')
        event = self.peek_event()
        if getattr(event, 'anchor', None) is not None:
            raise Refused('workflow anchors refused')
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        pairs = self.construct_pairs(node, deep=deep)
        result = {}
        for key, value in pairs:
            if type(key) is not str or key in result:
                raise Refused('workflow duplicate or non-string key')
            result[key] = value
        return result


StrictLoader.add_constructor('tag:yaml.org,2002:map', StrictLoader.construct_mapping)


def validate_payload(payload, mode, triggers=None):
    triggers = ['push', 'pull_request'] if triggers is None else triggers
    require(triggers in (['push', 'pull_request'], ['pull_request']), 'unreviewed trigger list')
    require(type(payload) is bytes and len(payload) <= 16384, 'workflow payload bound')
    require(payload.count(b'\n') < 128, 'workflow complexity bound')
    try:
        parsed = yaml.load(payload, Loader=StrictLoader)
    except (yaml.YAMLError, RecursionError, UnicodeError):
        raise Refused('invalid workflow payload') from None
    # Gitea v28.3.0 normalizes each single job and sets if: always().
    expected_job = {'name': 'sample', 'runs-on': LABEL, 'steps': [{'run': bridge_command(mode)}], 'if': 'always()'}
    require(type(parsed) is dict and set(parsed) <= {'name', 'on', 'jobs'}, 'workflow fields refused')
    require(parsed.get('jobs') == {'sample': expected_job}, 'workflow executable content drift')
    if 'name' in parsed:
        require(parsed['name'] == 'T-B05 reviewed fixed sample', 'workflow name drift')
    if 'on' in parsed:
        require(parsed['on'] == triggers, 'workflow triggers drift')


class TaskGate:
    """Filter an authenticated server response BEFORE the native runner sees it."""
    def __init__(self, policy, originals, workflow_commits, lock, actor_id):
        self.policy = policy_module.validate_policy(policy)
        require(policy['lock_sha256'] == policy_module.lock_sha256(lock), 'tool lock drift')
        self.originals = originals
        self.workflow_commits = workflow_commits
        self.actor_id = str(actor_id)
        self.bindings = {}
        self.cancel_events = {}
        self.lock = threading.Lock()
        self.last_rejection = None

    def __call__(self, task):
        try:
            return self._admit_task(task)
        except (Refused, policy_module.AdmissionError) as exc:
            # These exceptions use fixed reasons and never include task data.
            self.last_rejection = str(exc)
            raise

    def _admit_task(self, task):
        c = task['context']
        repo = self.policy['repository']
        require(c.get('server_url', '').rstrip('/') == repo['instance_url'], 'wrong instance')
        require(c.get('repository_id') == str(repo['id']) and c.get('repository') == repo['full_name'], 'wrong repository')
        require(c.get('actor_id') == self.actor_id and c.get('run_attempt') == '1', 'unreviewed actor or replay attempt')
        require(c.get('job') == 'sample' and c.get('workflow') == 'reviewed.yaml', 'wrong workflow or job')
        require(c.get('event_name') in {'push', 'pull_request'}, 'high privilege trigger refused')
        event = c.get('event', {})
        er = event.get('repository', {})
        require(type(er) is dict and er.get('fork') is False, 'fork or missing provenance refused')
        require(type(er.get('id')) in {int, float} and er['id'] == repo['id']
                and er.get('full_name') == repo['full_name'], 'event repository drift')
        head = c.get('sha')
        key = (head, c['event_name'])
        matching = [v for v in self.policy['candidates'] if (v['head_sha'], v['event']) == key]
        require(len(matching) == 1, 'unknown candidate commit')
        candidate = matching[0]
        reviewed_workflow_commits = self.workflow_commits[key]
        if type(reviewed_workflow_commits) is str:
            reviewed_workflow_commits = [reviewed_workflow_commits]
        require(c.get('workflow_sha') in reviewed_workflow_commits, 'workflow source commit drift')
        if c['event_name'] == 'pull_request':
            pr = event.get('pull_request', {})
            for side in ('head', 'base'):
                r = pr.get(side, {}).get('repo', {})
                require(r.get('id') == repo['id'] and r.get('fork') is False, 'external fork PR refused')
            require(pr.get('head', {}).get('sha') == head, 'PR candidate drift')
        else:
            require(event.get('after') == head, 'push candidate drift')
        context = {'instance_url': repo['instance_url'], 'repository_id': repo['id'],
                   'owner': repo['owner'], 'name': repo['name'], 'full_name': repo['full_name'],
                   'head_sha': head, 'event': c['event_name'], 'fork': False,
                   'fixture_mode': candidate['fixture_mode'], 'runs_on': [LABEL],
                   'command': bridge_command(candidate['fixture_mode'])}
        binding = policy_module.admit(context, self.originals[key], self.policy)
        validate_payload(task['workflow_payload'], candidate['fixture_mode'], json.loads(self.originals[key])['on'])
        binding = {**binding, 'task_id': task['id'], 'run_id': c.get('run_id'),
                   'workflow_commit': c['workflow_sha'], 'payload_sha256': sha(task['workflow_payload'])}
        require(type(binding['run_id']) is str and re.fullmatch(r'[1-9][0-9]*', binding['run_id']), 'invalid run id')
        with self.lock:
            require(task['id'] not in self.bindings, 'duplicate task refused')
            self.bindings[task['id']] = binding
            self.cancel_events[task['id']] = threading.Event()
        return binding


class NativeCancellation:
    """Bind cancellation to a bounded, trusted lookup of this exact native run.

    The lookup remains in the control plane and must use a short HTTP timeout.
    Missing, failed or inconsistent native state stops execution and denies the
    report; a client disconnect alone never supplies a cancellation decision.
    """
    def __init__(self, binding, event, source, *, clock=time.monotonic):
        require(callable(source), 'trusted native cancellation source required')
        self.binding, self.event, self.source, self.clock = binding, event, source, clock
        self.next_poll = 0
        self.failed = False
        self.cancelled = False
        self._refresh()
        require(not self.failed and not self.event.is_set(), 'native run not active')

    def _refresh(self):
        if self.failed or self.cancelled:
            return
        self.next_poll = self.clock() + .2
        try:
            run = self.source(self.binding)
            require(type(run) is dict and type(run.get('id')) is int
                    and str(run['id']) == self.binding['run_id']
                    and run.get('head_sha') == self.binding['head_sha']
                    and run.get('event') == self.binding['event'], 'native cancellation identity mismatch')
            status, conclusion = run.get('status'), run.get('conclusion')
            require(status in {'queued', 'waiting', 'in_progress', 'completed'}, 'native cancellation state unknown')
            if status == 'completed':
                require(conclusion == 'cancelled', 'native run completed before bridge result')
                self.cancelled = True
                self.event.set()
            else:
                require(conclusion in {None, ''}, 'native cancellation conclusion inconsistent')
        except Exception:
            # Exceptions may contain upstream material: retain a fixed reason.
            self.failed = True
            self.event.set()

    def is_set(self):
        if self.clock() >= self.next_poll:
            self._refresh()
        return self.event.is_set()

    def finish(self):
        self._refresh()
        return {'source': 'trusted_exact_native_run', 'result': (
            'FAILED_CLOSED' if self.failed else 'CANCELLED' if self.cancelled else 'CHECKED_ACTIVE')}


class BridgeServer(ThreadingHTTPServer):
    """Trusted local control endpoint; it never accepts a command or source."""
    def __init__(self, address, gate, controller, report_dir, *, cancellation_source=None):
        self.gate, self.controller, self.report_dir = gate, controller, Path(report_dir)
        require(cancellation_source is None or callable(cancellation_source),
                'trusted native cancellation source required')
        self.cancellation_source = cancellation_source
        self.reports = {}
        self.used = set()
        self.nonce = secrets.token_urlsafe(32)
        self.guard = threading.Lock()
        self.condition = threading.Condition(self.guard)
        self.closing = False
        self.active_calls = 0
        self.slots = threading.BoundedSemaphore(16)
        super().__init__(address, BridgeHandler)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def close_admission(self):
        with self.condition:
            self.closing = True

    def wait_drained(self, timeout=20):
        deadline = time.monotonic() + timeout
        with self.condition:
            while self.active_calls:
                remaining = deadline - time.monotonic()
                require(remaining > 0, 'bridge lifecycle did not drain')
                self.condition.wait(min(remaining, .2))


class BridgeHandler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def log_message(self, *_):
        pass

    def do_POST(self):
        status, response = 403, {'error': 'bridge refused'}
        active = False
        try:
            self.connection.settimeout(5)
            require(self.path == '/fixed' and self.client_address[0] == '127.0.0.1', 'bridge endpoint refused')
            require(secrets.compare_digest(self.headers.get('X-Luojia-Bridge', ''), self.server.nonce), 'bridge identity refused')
            size = int(self.headers.get('Content-Length', '-1'))
            require(0 < size <= 1024, 'bridge request bound')
            value = json.loads(self.rfile.read(size))
            require(type(value) is dict and set(value) == {'sha', 'run_id', 'mode'}, 'bridge request fields')
            with self.server.guard:
                require(not self.server.closing, 'bridge admission closed')
                matching = [b for b in self.server.gate.bindings.values()
                            if b['head_sha'] == value['sha'] and b['run_id'] == value['run_id']
                            and b['fixture_mode'] == value['mode']]
                require(len(matching) == 1, 'bridge has no admitted task')
                binding = matching[0]
                require(binding['task_id'] not in self.server.used, 'bridge task replay refused')
                self.server.used.add(binding['task_id'])
                self.server.active_calls += 1
                active = True
            task_id = binding['task_id']
            cancel_event = self.server.gate.cancel_events[task_id]
            native_cancel = None
            if self.server.cancellation_source is not None:
                native_cancel = NativeCancellation(binding, cancel_event, self.server.cancellation_source)
                cancel_event = native_cancel
            try:
                outcome = self.server.controller.run_sample(
                    'actions-' + str(task_id), value['mode'], binding,
                    cancel_event=cancel_event)
            except Exception:
                # B04 journals keep the separate execution result on cleanup failure.
                journal = json.loads((self.server.controller.state / 'journal.json').read_text())
                require(journal.get('job_id') == 'actions-' + str(task_id), 'missing matching lifecycle journal')
                outcome = journal.get('outcome', {})
            core = {k: binding[k] for k in policy_module.BINDING_FIELDS}
            cleanup = outcome.get('cleanup')
            if type(cleanup) is dict and cleanup.get('status') == 'failed' and cleanup.get('residue') == 'unknown':
                cleanup = {**cleanup, 'residue': None}
            response = policy_module.reduce_report(core, outcome.get('execution'), cleanup)
            if native_cancel is not None:
                response['native_cancellation'] = native_cancel.finish()
                if native_cancel.failed or native_cancel.cancelled:
                    response['policy_status'] = 'deny'
            response.update({'task_id': task_id, 'run_id': binding['run_id'],
                             'environment_id': outcome.get('environment_id'),
                             'payload_sha256': binding['payload_sha256'],
                             'workflow_commit': binding['workflow_commit'],
                             'sample_log': outcome.get('logs', '')[:16384]})
            self.server.reports[task_id] = response
            private_json(self.server.report_dir / f'task-{task_id}.json', response)
            status = 200
        except Exception:
            pass
        finally:
            if active:
                with self.server.condition:
                    self.server.active_calls -= 1
                    self.server.condition.notify_all()
        raw = json.dumps(response).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass  # Cancellation can close the runner's HTTP client after cleanup.


def bridge(mode):
    # Environment claims are only lookup keys against the authenticated gate.
    port = os.environ.get('LJ_B05_BRIDGE_PORT', '')
    require(re.fullmatch(r'[0-9]{1,5}', port), 'bridge port unavailable')
    value = {'sha': os.environ.get('GITHUB_SHA'), 'run_id': os.environ.get('GITHUB_RUN_ID'), 'mode': mode}
    print(json.dumps({'version': 'tb05-bridge-start-v1', 'head_sha': value['sha'],
                      'run_id': value['run_id'], 'mode': mode}), flush=True)
    request = urllib.request.Request(f'http://127.0.0.1:{port}/fixed',
                                     data=json.dumps(value).encode(), headers={'Content-Type': 'application/json',
                                     'X-Luojia-Bridge': os.environ.get('LJ_B05_BRIDGE_TOKEN', '')})
    with urllib.request.urlopen(request, timeout=40) as result:
        report = json.load(result)
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report['policy_status'] == 'pass' else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='operation', required=True)
    run = sub.add_parser('bridge')
    run.add_argument('mode', choices=sorted(MODES))
    args = parser.parse_args(argv)
    try:
        if args.operation == 'bridge':
            return bridge(args.mode)
    except Exception as exc:
        print(json.dumps({'ok': False, 'error_class': type(exc).__name__}))
        return 2


if __name__ == '__main__':
    sys.exit(main())
