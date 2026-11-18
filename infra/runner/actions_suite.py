#!/usr/bin/env python3
"""Disposable real Gitea/official Runner exercise for T-B05, root control plane.

Uses a separate loopback-only SQLite Gitea fixture, never changes B04 platform.
Only the locked Gitea image and fixed repository contents are installed.
"""
import argparse
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import signal
import shutil
import subprocess
import sys
import threading
import tempfile
import time
import urllib.error
import urllib.request

import actions_demo as demo
from actions_rpc import RpcProxy
from actions_samples import ActionsSampleController, Refused as LifecycleRefused
import actions_policy

ROOT = Path(__file__).resolve().parent
DEPLOY = demo.DEPLOY
DOCKER = ['docker', '--host', 'unix:///var/run/docker.sock']
PRIVATE = ['docker', '--host', 'unix:///run/luojia-b04/docker.sock']
RUNNER_SHA = '62ecab223535968ba3fa46cf32f8f50279f0664ba14c6d3848c2f02210f9828e'
RUNNER_URL = 'https://dl.gitea.com/gitea-runner/6.0.0/gitea-runner-6.0.0-linux-amd64'


def wait_for(callback, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = callback()
        if value:
            return value
        time.sleep(.3)
    raise demo.Refused('bounded wait expired')


class API:
    def __init__(self, url, token=None):
        self.url, self.token = url, token
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(self, method, path, value=None, expected=(200, 201, 202, 204), *, timeout=15):
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = 'token ' + self.token
        request = urllib.request.Request(self.url + '/api/v1' + path, method=method, headers=headers,
                                         data=json.dumps(value).encode() if value is not None else None)
        try:
            response = self.opener.open(request, timeout=timeout)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            raw = response.read(2 * 1024**2)
            demo.require(response.status in expected, 'fixture API unexpected status ' + str(response.status) + ' ' + method + ' ' + path.split('?')[0])
            return json.loads(raw) if raw else None


def wait_queued_run(fixture, candidate, event, *, timeout=60, clock=time.monotonic, sleeper=time.sleep):
    """Wait within the existing queue budget for one exact, still-pending run."""
    demo.require(type(timeout) in {int, float} and 0 < timeout <= 60, 'native queue wait budget invalid')
    observation = {'head_sha': candidate['head'], 'event': event, 'polls': 0,
                   'total_runs': 0, 'matching_count': 0, 'matching_runs': []}
    statuses = {'queued', 'waiting', 'in_progress', 'completed', 'unknown', 'blocked'}
    conclusions = {None, '', 'success', 'failure', 'cancelled', 'skipped', 'stale', 'timed_out'}
    deadline = clock() + timeout
    while clock() < deadline:
        response = fixture.api.call('GET', fixture.base + '/actions/runs',
                                    timeout=min(15, deadline - clock()))
        demo.require(type(response) is dict and type(response.get('workflow_runs')) is list,
                     'native run inventory missing')
        runs = response['workflow_runs']
        demo.require(all(type(run) is dict for run in runs), 'native run inventory invalid')
        matching = [run for run in runs if run.get('head_sha') == candidate['head'] and run.get('event') == event]
        observation.update(polls=observation['polls'] + 1, total_runs=len(runs),
            matching_count=len(matching), matching_runs=[{
                'id': r.get('id') if type(r.get('id')) is int else None,
                'status': r.get('status') if type(r.get('status')) is str and r['status'] in statuses else 'unrecognized',
                'conclusion': r.get('conclusion') if (r.get('conclusion') is None or
                    type(r.get('conclusion')) is str and r['conclusion'] in conclusions) else 'unrecognized',
            } for r in matching[:20]])
        candidate['queue_observation'] = copy.deepcopy(observation)
        if len(matching) > 1:
            raise QueueRefused('ambiguous native candidate runs', observation)
        if matching:
            run = matching[0]
            if not (type(run.get('id')) is int and run['id'] > 0
                    and run.get('status') in {'queued', 'waiting'} and run.get('conclusion') in {None, ''}):
                raise QueueRefused('native job not queued before runner start', observation)
            return run
        remaining = deadline - clock()
        if remaining > 0:
            sleeper(min(.3, remaining))
    raise QueueRefused('exact native job did not queue within budget', observation)


def read_native_run(fixture, binding):
    """Only the trusted API client supplies state for the bound fixture/run."""
    repository = binding['repository']
    demo.require(repository['instance_url'] == fixture.url
                 and repository['id'] == fixture.repo['id']
                 and repository['full_name'] == fixture.repo['full_name']
                 and type(binding['run_id']) is str
                 and re.fullmatch(r'[1-9][0-9]*', binding['run_id']), 'native cancellation repository mismatch')
    return fixture.api.call('GET', fixture.base + '/actions/runs/' + binding['run_id'], timeout=.5)


def recover_interrupted_native_run(fixture, binding, report, runner_exit_code, *,
                                   cancel_wait=2, force_wait=2, clock=time.monotonic, sleeper=time.sleep):
    """Reconcile only a proved-clean, denied task after its Runner exits badly.

    This control-plane operation never changes execution/cleanup evidence. A
    finished native run is never cancelled; force-cancel is used only after a
    bounded ordinary cancel failed to obtain acknowledgement from the old job.
    """
    demo.require(type(runner_exit_code) is int and runner_exit_code != 0,
                 'native recovery requires abnormal Runner exit')
    demo.require(type(binding) is dict and type(report) is dict, 'native recovery binding missing')
    core = {key: binding[key] for key in actions_policy.BINDING_FIELDS if key in binding}
    demo.require(actions_policy._valid_binding(core) and type(binding.get('task_id')) is int
                 and binding['task_id'] > 0 and type(report.get('task_id')) is int
                 and report['task_id'] == binding['task_id'] and report.get('run_id') == binding.get('run_id')
                 and report.get('binding') == core and fixture.base == '/repos/' + core['repository']['full_name'],
                 'native recovery task provenance mismatch')
    cleanup = report.get('cleanup')
    demo.require(type(cleanup) is dict and cleanup.get('status') == 'clean' and cleanup.get('residue') is False
                 and report.get('policy_status') == 'deny', 'native recovery cleanup or denial unproven')
    demo.require(all(type(value) in {int, float} and 0 < value <= 2 for value in (cancel_wait, force_wait)),
                 'native recovery wait budget invalid')

    def checked():
        run = read_native_run(fixture, binding)
        demo.require(type(run) is dict and type(run.get('id')) is int
                     and str(run['id']) == binding['run_id'] and run.get('head_sha') == binding['head_sha']
                     and run.get('event') == binding['event'], 'native recovery run identity mismatch')
        demo.require(run.get('status') in {'queued', 'waiting', 'in_progress', 'completed'},
                     'native recovery state unknown')
        if run['status'] != 'completed':
            demo.require(run.get('conclusion') in {None, ''}, 'native recovery state inconsistent')
        return run

    def summary(run):
        return {key: run.get(key) for key in ('id', 'head_sha', 'event', 'status', 'conclusion')}

    def wait_terminal(budget):
        deadline = clock() + budget
        while True:
            run = checked()
            remaining = deadline - clock()
            if run['status'] == 'completed' or remaining <= 0:
                return run
            sleeper(min(.2, remaining))

    run = checked()
    receipt = {'version': 'tb05-interrupted-native-recovery-v1', 'run_id': binding['run_id'],
               'head_sha': binding['head_sha'], 'event': binding['event'],
               'runner_exit_code': runner_exit_code, 'before': summary(run), 'method': 'already_completed',
               'cancel_wait_seconds': cancel_wait, 'force_wait_seconds': force_wait, 'api_timeout_seconds': .5}
    if run['status'] != 'completed':
        path = fixture.base + '/actions/runs/' + binding['run_id']
        # A 409 can mean the run finished between GET and POST. Confirm by GET;
        # it never authorizes selecting or changing a different native run.
        fixture.api.call('POST', path + '/cancel', {}, expected=(200, 409), timeout=.5)
        receipt['method'] = 'cancel'
        run = wait_terminal(cancel_wait)
        if run['status'] != 'completed':
            fixture.api.call('POST', path + '/force-cancel', {}, expected=(200, 409), timeout=.5)
            receipt['method'] = 'force-cancel'
            run = wait_terminal(force_wait)
        demo.require(run['status'] == 'completed', 'native recovery did not reach terminal state')
    receipt['after'] = summary(run)
    receipt['result'] = ('PASS' if run.get('conclusion') in {'cancelled', 'failure'}
                         else 'NOT_MODIFIED_COMPLETED')
    return receipt


class Fixture:
    def __init__(self, local, *, network_mode='dedicated'):
        demo.require(network_mode in {'dedicated', 'bridge'}, 'unreviewed fixture network mode')
        self.network_mode = network_mode
        self.local = local
        self.name = 'luojia-tb05-fixture-' + secrets.token_hex(5)
        self.port = demo.free_port()
        self.url = f'http://127.0.0.1:{self.port}'
        self.container_id = None
        self.network_name = self.name + '-network'
        self.network_id = None
        self.ownership_started = False
        self.repository_read_only = False

    def containers(self):
        identifiers = demo.command(DOCKER + ['ps', '-aq', '--no-trunc', '--filter', 'name=^/' + re.escape(self.name) + '$']).split()
        if self.container_id is not None:
            identifiers += demo.command(DOCKER + ['ps', '-aq', '--no-trunc', '--filter', 'id=' + self.container_id]).split()
        identifiers = set(identifiers)
        demo.require(len(identifiers) <= 1 and all(re.fullmatch(r'[a-f0-9]{64}', identifier)
                     for identifier in identifiers), 'ambiguous fixture container identity')
        actual = []
        for identifier in identifiers:
            records = json.loads(demo.command(DOCKER + ['inspect', identifier]))
            demo.require(type(records) is list and len(records) == 1 and type(records[0]) is dict
                         and records[0].get('Id') == identifier, 'fixture inspect identity drift')
            actual.append(records[0])
        return actual

    def networks(self):
        identifiers = demo.command(DOCKER + ['network', 'ls', '-q', '--filter',
                                             'name=^' + re.escape(self.network_name) + '$']).split()
        if self.network_id is not None:
            identifiers += demo.command(DOCKER + ['network', 'ls', '-q', '--filter', 'id=' + self.network_id]).split()
        actual = {item['Id']: item for item in
                  (json.loads(demo.command(DOCKER + ['network', 'inspect', identifier]))[0]
                   for identifier in set(identifiers))}
        demo.require(len(actual) <= 1, 'ambiguous fixture network identity')
        return list(actual.values())

    def checked_container(self, actual):
        labels = actual.get('Config', {}).get('Labels') or {}
        demo.require(actual.get('Name') == '/' + self.name and
                     labels.get('org.luojia.task') == 'T-B05' and
                     labels.get('org.luojia.fixture') == self.name and
                     re.fullmatch(r'[a-f0-9]{64}', actual.get('Id', '')) and
                     (self.container_id is None or actual['Id'] == self.container_id),
                     'fixture container ownership drift')
        mounts = actual.get('Mounts')
        demo.require(type(mounts) is list and all(type(mount) is dict for mount in mounts),
                     'fixture mounts unavailable')
        expected = {(str(self.local / 'gitea-data'), '/var/lib/gitea'),
                    (str(self.local / 'gitea-config'), '/etc/gitea')}
        if self.repository_read_only:
            expected.add((str(self.local / 'gitea-data/git/repositories'), '/var/lib/gitea/git/repositories'))
            sealed = [mount for mount in mounts if mount.get('Destination') == '/var/lib/gitea/git/repositories']
            demo.require(len(sealed) == 1 and sealed[0].get('RW') is False
                         and sealed[0].get('Propagation') == 'rprivate', 'fixture repository mount is writable')
        binds = [(mount.get('Source'), mount.get('Destination')) for mount in mounts if mount.get('Type') == 'bind']
        demo.require(len(binds) == len(expected) and set(binds) == expected
                     and all(mount.get('Type') == 'bind' or (mount.get('Type') == 'tmpfs'
                         and mount.get('Destination') == '/tmp') for mount in mounts), 'fixture ownership drift')
        if self.container_id is None:
            state = actual.get('State', {})
            demo.require(state.get('Status') == 'created' and state.get('Running') is False,
                         'unrecorded fixture is not a partial create')
        return actual

    def checked_network(self, actual):
        labels = actual.get('Labels') or {}
        demo.require(actual.get('Name') == self.network_name and
                     labels.get('org.luojia.task') == 'T-B05' and
                     labels.get('org.luojia.fixture') == self.name and
                     actual.get('Driver') == 'bridge' and actual.get('Internal') is False and
                     (actual.get('Options') or {}).get('com.docker.network.bridge.host_binding_ipv4') == '127.0.0.1' and
                     re.fullmatch(r'[a-f0-9]{64}', actual.get('Id', '')) and
                     (self.network_id is None or actual['Id'] == self.network_id),
                     'fixture network ownership or loopback binding drift')
        return actual

    def start(self):
        demo.require(not self.containers() and not self.networks(), 'fixture resources already exist')
        # A failed/unknown create can still leave an owned object. Once the exact
        # names were proven fresh, close() may recover it by name and both labels.
        self.ownership_started = True
        lock = json.loads((DEPLOY / 'infra/platform/images.lock.json').read_text())
        self.image = lock['images']['gitea']['ref']
        data, config = self.local / 'gitea-data', self.local / 'gitea-config'
        for folder in (data, config):
            folder.mkdir(mode=0o700)
            os.chown(folder, 1000, 1000)
        ini = f'''APP_NAME = Luojia T-B05 fixed harmless fixture
RUN_USER = git
RUN_MODE = prod
WORK_PATH = /var/lib/gitea
[server]
PROTOCOL = http
HTTP_ADDR = 0.0.0.0
HTTP_PORT = 3000
ROOT_URL = {self.url}/
DISABLE_SSH = true
START_SSH_SERVER = false
APP_DATA_PATH = /var/lib/gitea/data
[database]
DB_TYPE = sqlite3
PATH = /var/lib/gitea/data/gitea.db
[repository]
ROOT = /var/lib/gitea/git/repositories
DEFAULT_BRANCH = main
DISABLE_HTTP_GIT = true
DISABLE_DOWNLOAD_SOURCE_ARCHIVES = true
MAX_CREATION_LIMIT = 2
[security]
INSTALL_LOCK = true
SECRET_KEY = {secrets.token_hex(32)}
INTERNAL_TOKEN = {secrets.token_hex(32)}
DISABLE_GIT_HOOKS = true
DISABLE_WEBHOOKS = true
[service]
DISABLE_REGISTRATION = true
REQUIRE_SIGNIN_VIEW = true
[actions]
ENABLED = true
DEFAULT_ACTIONS_URL = self
[packages]
ENABLED = false
[indexer]
REPO_INDEXER_ENABLED = false
[log]
MODE = console
LEVEL = error
'''
        config_file = config / 'app.ini'
        config_file.write_text(ini)
        os.chown(config_file, 1000, 1000)
        config_file.chmod(0o600)
        # This is the trusted temporary Gitea control plane, not the job network.
        # A dedicated ingress bridge preserves loopback publishing even when the
        # platform's default bridge is unavailable. B04 jobs remain network=none.
        if self.network_mode == 'dedicated':
            created_network = demo.command(DOCKER + ['network', 'create', '--driver', 'bridge',
                '--opt', 'com.docker.network.bridge.host_binding_ipv4=127.0.0.1',
                '--label', 'org.luojia.task=T-B05', '--label', 'org.luojia.fixture=' + self.name,
                self.network_name]).strip()
            demo.require(re.fullmatch(r'[a-f0-9]{64}', created_network), 'invalid fixture network identity')
            self.network_id = created_network
            networks = self.networks()
            demo.require(len(networks) == 1, 'created fixture network missing')
            self.checked_network(networks[0])
        self._start_container()
        self.cli(['admin', 'user', 'create', '--username', 'b05-owner', '--email', 'b05@example.invalid',
                  '--password', secrets.token_hex(32), '--admin', '--must-change-password=false'])
        token = self.cli(['admin', 'user', 'generate-access-token', '--username', 'b05-owner',
                          '--token-name', 'tb05-bootstrap', '--scopes', 'all', '--raw']).strip()
        demo.require(re.fullmatch(r'[a-zA-Z0-9_-]{20,128}', token), 'invalid fixture token')
        self.api = API(self.url, token)
        self.actual_version = self.api.call('GET', '/version')['version']
        demo.require(self.actual_version == '28.3.0', 'actual Gitea version mismatch')
        self.actor = self.api.call('GET', '/user')
        self.repo = self.api.call('POST', '/user/repos', {'name': 'reviewed-fixed', 'private': True,
                                                       'auto_init': True, 'default_branch': 'main'})
        self.base = '/repos/b05-owner/reviewed-fixed'
        self.api.call('PATCH', self.base, {'has_actions': True})
        return self

    def _start_container(self):
        data, config = self.local / 'gitea-data', self.local / 'gitea-config'
        storage = []
        if self.repository_read_only:
            storage = ['-v', str(data / 'git/repositories') + ':/var/lib/gitea/git/repositories:ro']
        result = demo.command(DOCKER + ['create', '--name', self.name, '--label', 'org.luojia.task=T-B05',
            '--label', 'org.luojia.fixture=' + self.name, '--user=1000:1000', '--read-only',
            '--cap-drop=ALL', '--security-opt=no-new-privileges:true', '--memory=512m', '--memory-swap=512m',
            '--cpus=.5', '--pids-limit=192', '--restart=no', '--log-opt=max-size=512k', '--log-opt=max-file=1',
            '--network', self.network_id or 'bridge', '-p', f'127.0.0.1:{self.port}:3000', '--tmpfs', '/tmp:rw,nosuid,nodev,size=128m',
            '-v', str(data) + ':/var/lib/gitea', '-v', str(config) + ':/etc/gitea', *storage,
            '--entrypoint', '/bin/sh', self.image, '-ec',
            'umask 077; mkdir -p /var/lib/gitea/data /var/lib/gitea/git; exec /usr/local/bin/gitea -c /etc/gitea/app.ini web'])
        created_container = result.strip()
        demo.require(re.fullmatch(r'[a-f0-9]{64}', created_container), 'invalid fixture container identity')
        self.container_id = created_container
        # Record the identity before start: a network/start failure must not hide
        # an already-created container from the cleanup path.
        demo.command(DOCKER + ['start', self.container_id])
        def healthy():
            try:
                with urllib.request.urlopen(self.url + '/api/healthz', timeout=2) as response:
                    return response.status == 200
            except (OSError, urllib.error.URLError):
                return False
        wait_for(healthy)

    def seal_repository_storage(self):
        containers = self.containers()
        demo.require(not self.repository_read_only and self.container_id is not None
                     and len(containers) == 1, 'only an active writable fixture can be sealed')
        previous = self.checked_container(containers[0])['Id']
        demo.command(DOCKER + ['stop', previous])
        demo.command(DOCKER + ['rm', '-v', previous])
        demo.require(not self.containers(), 'writable fixture container residue')
        self.container_id = None
        self.repository_read_only = True
        self._start_container()
        containers = self.containers()
        demo.require(len(containers) == 1 and containers[0].get('Id') != previous,
                     'sealed fixture did not replace its writable container')
        self.checked_container(containers[0])

    def cli(self, args):
        return demo.command(DOCKER + ['exec', '--user=1000:1000', self.name,
                                      '/usr/local/bin/gitea', '-c', '/etc/gitea/app.ini', *args])

    def close(self):
        partial = self.container_id is None
        containers, networks = self.containers(), self.networks()
        demo.require(self.ownership_started or not (containers or networks), 'fixture creation ownership unknown')
        # Validate all identities before the first mutation. The default bridge
        # and every object with a foreign name/label/ID remain untouched.
        for actual in containers:
            self.checked_container(actual)
        for actual in networks:
            self.checked_network(actual)
        for actual in containers:
            self.container_id = actual['Id']
            demo.command(DOCKER + ['rm', '-f', '-v', self.container_id])
        demo.require(not self.containers(), 'fixture container residue')
        for actual in self.networks():
            self.checked_network(actual)
            demo.require(not actual.get('Containers'), 'fixture network has remaining endpoints')
            self.network_id = actual['Id']
            demo.command(DOCKER + ['network', 'rm', self.network_id])
        demo.require(not self.networks(), 'fixture network residue')
        result = {'container_removed': bool(self.container_id), 'network_removed': bool(self.network_id),
                  'residue': False}
        if partial and self.container_id:
            result['partial_create_recovered'] = True
        return result


def prepare_sample(local):
    original = json.loads(Path('/opt/luojia/b04-demo/infra/runner/controller.json').read_text())
    # B04 receipt binds the official base manifest to its immutable local ID.
    receipt = json.loads(Path('/opt/luojia/b04-demo/image-receipt.json').read_text())
    base = receipt['base_content_id']
    base_lock = json.loads((ROOT / 'base-image.lock.json').read_text())['image']
    demo.require(receipt['base_image'] == base_lock['repository'] + '@' + base_lock['platform_digest'],
                 'B04 base image provenance drift')
    source_hash = demo.sha((ROOT / 'actions_samples.py').read_bytes())
    policy_hash = demo.sha((ROOT / 'isolation-policy.json').read_bytes())
    tag = 'luojia-tb05-sample:' + source_hash[:16]
    # B04's root .dockerignore deliberately excludes every other input. Build a
    # separate two-file context instead of widening that established allowlist.
    with tempfile.TemporaryDirectory(prefix='fixed-build-', dir=local) as folder:
        for name in ('Dockerfile.actions-sample', 'actions_samples.py'):
            target = Path(folder) / name
            shutil.copyfile(ROOT / name, target)
            # Fixed non-secret source only: normalize COPY metadata independently of
            # the operator's umask. The context directory remains private 0700.
            target.chmod(0o644)
        demo.command(PRIVATE + ['build', '--network=none', '--pull=false', '--build-arg', 'BASE_IMAGE=' + base,
                               '--build-arg', 'POLICY_SHA256=' + policy_hash,
                               '--build-arg', 'SAMPLE_SHA256=' + source_hash,
                               '-f', str(Path(folder) / 'Dockerfile.actions-sample'), '-t', tag, folder], timeout=120,
                     env={'PATH': '/usr/local/bin:/usr/bin:/bin', 'HOME': str(local), 'DOCKER_BUILDKIT': '0'})
    image = json.loads(demo.command(PRIVATE + ['image', 'inspect', tag]))[0]['Id']
    config = {**original, 'image_id': image, 'probe_sha256': source_hash, 'policy_sha256': policy_hash}
    demo.private_json(local / 'controller.json', config)
    return config


def tool_lock(config, runner):
    demo.require(demo.sha(runner.read_bytes()) == RUNNER_SHA, 'official Runner binary digest mismatch')
    names = ['actions_demo.py', 'actions_suite.py', 'actions_policy.py', 'actions_rpc.py',
             'actions_samples.py', 'Dockerfile.actions-sample', 'requirements-actions.lock',
             'lifecycle.py', 'isolation-policy.json', 'admission.py', 'manage.py',
             'controller-dependency.lock.json', 'actions_install.py']
    images_lock = (DEPLOY / 'infra/platform/images.lock.json').read_bytes()
    return {'version': 'tb05-tool-lock-v1', 'runner': {'version': '6.0.0', 'sha256': RUNNER_SHA,
             'url': RUNNER_URL}, 'gitea': '28.3.0', 'sample_image': config['image_id'],
            'platform_images_lock_sha256': demo.sha(images_lock),
            'gitea_image': json.loads(images_lock)['images']['gitea']['ref'],
            'files': {name: demo.sha((ROOT / name).read_bytes()) for name in names},
            'yaml_version': demo.yaml.__version__, 'third_party_actions': []}


def new_candidate(fixture, branch, mode, *, server_workflow=None):
    api, base = fixture.api, fixture.base
    if branch != 'main':
        api.call('POST', base + '/branches', {'old_branch_name': 'main', 'new_branch_name': branch})
    # A reviewable source snapshot is in the exact candidate as well as the image.
    source = (ROOT / 'actions_samples.py').read_bytes()
    api.call('POST', base + '/contents/sample.py', {'branch': branch, 'message': 'Add reviewed fixed sample',
             'content': base64.b64encode(source).decode()})
    content = demo.workflow(mode)
    change = api.call('POST', base + '/contents/' + demo.WORKFLOW,
                     {'branch': branch, 'message': 'Run reviewed fixed ' + mode,
                      'content': base64.b64encode(content if server_workflow is None else server_workflow).decode()})
    head = change['commit']['sha']
    return {'head': head, 'mode': mode, 'workflow': content, 'workflow_commit': head, 'branch': branch}


def new_pr_candidate(fixture, *, prepare_head=None):
    api, base = fixture.api, fixture.base
    content = demo.workflow('success', pull_only=True)
    api.call('POST', base + '/contents/sample.py', {'branch': 'main', 'message': 'Reviewed source for PR',
             'content': base64.b64encode((ROOT / 'actions_samples.py').read_bytes()).decode()})
    changed = api.call('POST', base + '/contents/' + demo.WORKFLOW, {'branch': 'main',
             'message': 'Install fixed PR-only workflow', 'content': base64.b64encode(content).decode()})
    base_sha = changed['commit']['sha']
    if prepare_head is None:
        api.call('POST', base + '/branches', {'old_branch_name': 'main', 'new_branch_name': 'pr-success'})
        changed = api.call('POST', base + '/contents/pr-data.txt', {'branch': 'pr-success',
                 'message': 'Harmless reviewed PR data', 'content': base64.b64encode(b'reviewed harmless PR\n').decode()})
        head = changed['commit']['sha']
    else:
        head = prepare_head(base_sha)
        demo.require(re.fullmatch(r'[a-f0-9]{40}', head), 'invalid fixture head')
    # Gitea processes push actions asynchronously. Drain preparation events while
    # this PR does not exist, so a delayed head push cannot create an additional
    # synchronized run after the real opened event. Positive timeout is blocking.
    flush_command = ['manager', 'flush-queues', '--timeout', '30s']
    fixture.cli(flush_command)
    pre_pr_queue_flush = {'stage': 'head-push-before-pr-create', 'result': 'PASS',
                          'timeout_seconds': 30, 'blocking': True, 'head_sha': head,
                          'command': flush_command}
    pr = api.call('POST', base + '/pulls', {'head': 'pr-success', 'base': 'main', 'title': 'Reviewed harmless T-B05 PR'})
    return {'head': head, 'mode': 'success', 'workflow': content, 'workflow_commit': [base_sha, head],
            'branch': 'pr-success', 'pr_id': pr['number'], 'pre_pr_queue_flush': pre_pr_queue_flush,
            'preparation': {'head_sha': head, 'stage': 'head_push_queues_flushed_before_pr_creation',
                            'timeout': '30s', 'blocking': True, 'result': 'COMPLETED'}}


def runner_config(path, registration, bridge_port, workdir, bridge_nonce):
    # host label means the *trusted bridge only*. No checkout or repository shell
    # command can pass TaskGate. Actual sample execution is always in B04.
    config = {'log': {'level': 'warn'}, 'runner': {
        'file': str(registration), 'capacity': 1, 'timeout': '45s', 'shutdown_timeout': '5s',
        'fetch_timeout': '2s', 'fetch_interval': '500ms', 'fetch_interval_max': '500ms',
        'labels': [demo.LABEL + ':host'], 'envs': {'LJ_B05_BRIDGE_PORT': str(bridge_port),
                                                   'LJ_B05_BRIDGE_TOKEN': bridge_nonce},
        'env_file': '', 'tool_cache_mode': 'none', 'idle_cleanup_interval': '0s',
        'log_report_interval': '500ms', 'log_report_max_latency': '100ms', 'state_report_interval': '500ms'},
        'cache': {'enabled': False}, 'host': {'workdir_parent': str(workdir)},
        'container': {'privileged': False, 'valid_volumes': [], 'docker_host': '-'}}
    path.write_text(json.dumps(config))
    path.chmod(0o600)


class QueueRefused(demo.Refused):
    """Fixed queue failure plus allowlisted control-plane observations."""
    def __init__(self, reason, observation):
        super().__init__(reason)
        self.queue_observation = copy.deepcopy(observation)


def wait_candidate_queued(fixture, candidate, event, timeout=60, *, clock=time.monotonic, sleeper=time.sleep):
    """Compatibility list interface backed by the single strict queue wait."""
    return [wait_queued_run(fixture, candidate, event, timeout=timeout, clock=clock, sleeper=sleeper)]


def terminate_runner(process):
    """Stop only the owned process group and reap it, including exit races."""
    if process is None:
        return
    if process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass  # Exited after poll; wait must still reap the child.
        try:
            process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=5)


def candidate_policy(fixture, candidate, event, lock, *, unknown_sha=False):
    repo = {'instance_url': fixture.url, 'id': fixture.repo['id'], 'owner': 'b05-owner',
            'name': 'reviewed-fixed', 'full_name': 'b05-owner/reviewed-fixed'}
    return {'version': actions_policy.VERSION, 'repository': repo,
            'lock_sha256': actions_policy.lock_sha256(lock), 'candidates': [{
                'head_sha': '0' * 40 if unknown_sha else candidate['head'], 'event': event,
                'fixture_mode': candidate['mode'], 'workflow_sha256': demo.sha(candidate['workflow']),
                'runs_on': [demo.LABEL], 'command': demo.bridge_command(candidate['mode'])}]}


def run_candidate(fixture, candidate, event, config, lock, local, runner, *, cancel=False, cleanup_fault=False,
                  expect_refusal=False, unknown_sha=False, controller_class=None):
    mode = candidate['mode']
    stored_source = fixture.api.call('GET', fixture.base + '/contents/sample.py?ref=' + candidate['head'])
    demo.require(demo.sha(base64.b64decode(stored_source['content'])) == config['probe_sha256'],
                 'candidate source differs from locked sample image')
    policy = candidate_policy(fixture, candidate, event, lock, unknown_sha=unknown_sha)
    key = candidate['head'], event
    gate = demo.TaskGate(policy, {key: candidate['workflow']}, {key: candidate['workflow_commit']}, lock, fixture.actor['id'])
    def admitted(binding, requested_mode):
        demo.require(binding == gate.bindings.get(binding.get('task_id')) and
                     binding['fixture_mode'] == requested_mode, 'unadmitted lifecycle invocation')
        demo.require(lock == tool_lock(config, runner), 'runtime tool lock drift')
        return {'admitted': True, 'binding': binding}
    state = local / 'controller-state'
    registration = local / ('runner-' + secrets.token_hex(4) + '.json')
    cfg = local / (registration.stem + '.config.json')
    scratch = local / (registration.stem + '-work')
    log_path = local / (registration.stem + '.private.log')
    controller = bridge = proxy = None
    bridge_started = proxy_started = False
    process = None
    registration_data = None
    negative_report = None
    try:
        controller = (controller_class or ActionsSampleController)(
            local / 'controller.json', state, admission_gate=admitted, bundle_root=ROOT)
        controller.startup_recover()
        injected = {'failed': False}
        if cleanup_fault:
            def fault(argv, **kwargs):
                if argv[3:5] == ['rm', '-f'] and not injected['failed']:
                    injected['failed'] = True
                    return subprocess.CompletedProcess(argv, 1, '', 'controlled removal failure')
                return subprocess.run(argv, **kwargs)
            controller.runner = fault
        bridge = demo.BridgeServer(('127.0.0.1', 0), gate, controller, local,
                                   cancellation_source=lambda binding: read_native_run(fixture, binding))
        bridge_thread = threading.Thread(target=bridge.serve_forever, daemon=True)
        bridge_thread.start()
        bridge_started = True
        proxy = RpcProxy(fixture.url, gate)
        proxy_thread = threading.Thread(target=proxy.serve_forever, daemon=True)
        proxy_thread.start()
        proxy_started = True
        scratch.mkdir(mode=0o700)
        runner_config(cfg, registration, bridge.server_address[1], scratch, bridge.nonce)
        token = fixture.api.call('POST', fixture.base + '/actions/runners/registration-token', {})['token']
        # Ephemeral registration and UUID/token stay in the trusted controller only.
        demo.command([str(runner), '--config', str(cfg), 'register', '--no-interactive', '--instance', proxy.url,
                      '--token', token, '--name', registration.stem, '--labels', demo.LABEL + ':host', '--ephemeral'])
        registration_data = json.loads(registration.read_text())
        queued = [wait_queued_run(fixture, candidate, event)]
        offline_runners = fixture.api.call('GET', fixture.base + '/actions/runners').get('runners', [])
        offline = [{k: r.get(k) for k in ('id', 'name', 'version', 'status', 'busy', 'ephemeral')}
                   for r in offline_runners if r.get('name') == registration.stem]
        with log_path.open('wb') as log:
            log_path.chmod(0o600)
            process = subprocess.Popen([str(runner), '--config', str(cfg), 'daemon', '--once'],
                cwd=local, stdout=log, stderr=log,
                env={'PATH': '/usr/local/bin:/usr/bin:/bin', 'HOME': str(local), 'LANG': 'C.UTF-8'},
                start_new_session=True)
            deadline = time.monotonic() + 65
            cancelled = False
            while process.poll() is None and time.monotonic() < deadline:
                if proxy.paused:
                    if expect_refusal:
                        demo.require(not bridge.reports and not gate.bindings and not controller._inventory(),
                                     'refused task reached execution')
                        fixture.api.call('POST', fixture.base + '/actions/runs/' + str(queued[0]['id']) + '/cancel', {})
                        negative_report = {'result': 'PASS_REFUSED_BEFORE_EXECUTION', 'head_sha': candidate['head'],
                                'workflow_sha256': demo.sha(candidate['workflow']),
                                'native_run_id': queued[0]['id'], 'reason': gate.last_rejection or proxy.refusal,
                                'containers_created': 0, 'runner_report_accepted': False}
                        return negative_report
                    raise demo.Refused('native runner RPC gate paused: ' + str(proxy.refusal) + '; ' + str(gate.last_rejection))
                if cancel and gate.bindings and not cancelled:
                    task_id, binding = next(iter(gate.bindings.items()))
                    journal_path = state / 'journal.json'
                    if journal_path.exists() and json.loads(journal_path.read_text()).get('phase') == 'running':
                        from actions_samples import validate_sample_log
                        journal = json.loads(journal_path.read_text())
                        initial = controller._docker('logs', '--tail', '10', journal['name']).stdout
                        try:
                            validate_sample_log(initial, mode)
                        except LifecycleRefused:
                            time.sleep(.1)
                            continue  # Cancel after fixed sample has actually started.
                        fixture.api.call('POST', fixture.base + '/actions/runs/' + binding['run_id'] + '/cancel', {})
                        # Bridge observes the exact native run; do not inject a second cancellation signal.
                        cancelled = True
                time.sleep(.2)
            demo.require(process.poll() is not None, 'native runner did not finish within deadline')
        # Native cancellation terminates the bridge HTTP client first. The
        # trusted handler still completes B04 stop/log/destroy independently.
        wait_for(lambda: bridge.reports, timeout=15)
        report = next(iter(bridge.reports.values()))
        from actions_samples import validate_sample_log
        validate_sample_log(report['sample_log'], mode)
        report['queue_before_start'] = {k: queued[0].get(k) for k in ('id', 'head_sha', 'event', 'status', 'conclusion')}
        report['queue_observation'] = candidate['queue_observation']
        report['runner_before_start'] = offline
        runs = fixture.api.call('GET', fixture.base + '/actions/runs')['workflow_runs']
        run = next(r for r in runs if str(r['id']) == report['run_id'])
        report['native_run'] = {k: run.get(k) for k in ('id', 'head_sha', 'event', 'status', 'conclusion', 'html_url')}
        demo.private_json(local / ('native-' + str(report['task_id']) + '.json'), report)
        demo.require(run.get('head_sha') == candidate['head'] and run.get('event') == event, 'native result candidate mismatch')
        expected_conclusion = 'cancelled' if cancel else ('success' if mode == 'success' and not cleanup_fault else 'failure')
        demo.require(run.get('status') == 'completed' and run.get('conclusion') == expected_conclusion,
                     'native conclusion did not reflect execution and cleanup')
        jobs_response = fixture.api.call('GET', fixture.base + '/actions/runs/' + report['run_id'] + '/jobs')
        jobs = jobs_response['jobs']
        demo.require(len(jobs) == 1, 'native job coverage mismatch')
        job = jobs[0]
        headers = {'Authorization': 'token ' + fixture.api.token}
        request = urllib.request.Request(fixture.url + '/api/v1' + fixture.base + '/actions/jobs/' + str(job['id']) + '/logs', headers=headers)
        with fixture.api.opener.open(request, timeout=10) as response:
            log_bytes = response.read(1024**2 + 1)
        demo.require(len(log_bytes) <= 1024**2 and candidate['head'].encode() in log_bytes,
                     'native log missing precise candidate')
        demo.require(not any(v.encode() in log_bytes for v in (fixture.api.token, registration_data['token'], bridge.nonce)),
                     'control credential appeared in native log')
        report['native_job'] = {k: job.get(k) for k in ('id', 'run_id', 'head_sha', 'status', 'conclusion')}
        report['native_log'] = {'sha256': demo.sha(log_bytes), 'bytes': len(log_bytes), 'contains_head_sha': True,
                                 'contains_environment_id': report['environment_id'].encode() in log_bytes}
        report['runner_exit_code'] = process.returncode
        report['runner_ephemeral'] = registration_data.get('ephemeral') is True
        report['sample_source_sha256'] = config['probe_sha256']
        demo.require(not list(scratch.iterdir()), 'native bridge workspace residue')
        report['native_workspace_cleanup'] = {'residue': False}
        if cleanup_fault:
            report['fault_injection'] = 'trusted controller refuses first exact-owned docker rm; container really retained'
            report['paused_after_fault'] = (state / 'paused.json').exists()
            # A second real invocation must refuse before any new container.
            try:
                controller.run_sample('must-remain-paused', 'success', next(iter(gate.bindings.values())))
                raise demo.Refused('cleanup pause allowed a new job')
            except LifecycleRefused:
                demo.require((state / 'paused.json').exists(), 'pause state lost')
                report['new_job_while_paused'] = 'REFUSED'
            controller.runner = subprocess.run
            report['recovery'] = controller.startup_recover()
        return report
    finally:
        pending_error = sys.exc_info()[0]
        failures = []

        def attempt(stage, operation):
            try:
                operation()
                return True
            except Exception as error:
                # Upstream errors can contain credentials. Keep only fixed
                # stage names and exception classes, never exception messages.
                failures.append({'stage': stage, 'error_class': type(error).__name__})
                return False

        if bridge is not None:
            attempt('close_admission', bridge.close_admission)
        attempt('terminate_runner', lambda: terminate_runner(process))
        if controller is not None:
            attempt('cancel_controller', controller.cancel)
        for event_flag in tuple(gate.cancel_events.values()):
            attempt('cancel_task', event_flag.set)
        # Recovery must not race an undrained lifecycle handler. Independent
        # revocation and socket closure are still attempted if draining fails.
        drained = not bridge_started
        if bridge_started:
            drained = attempt('drain_bridge', lambda: bridge.wait_drained(timeout=20))
        def reclaim():
            if controller._inventory():
                controller.startup_recover()
        if drained and controller is not None:
            attempt('recover_containers', reclaim)

        def revoke_runners():
            runners = fixture.api.call('GET', fixture.base + '/actions/runners').get('runners', [])
            for record in runners:
                if record['name'] == registration.stem:
                    attempt('revoke_runner', lambda record=record: fixture.api.call(
                        'DELETE', fixture.base + '/actions/runners/' + str(record['id'])))
        attempt('list_runners', revoke_runners)
        # HTTPServer.shutdown waits for serve_forever. An unstarted server
        # still owns a bound socket, but must only have server_close called.
        if proxy_started:
            attempt('shutdown_proxy', proxy.shutdown)
        if proxy is not None:
            attempt('close_proxy', proxy.server_close)
        if bridge_started:
            attempt('shutdown_bridge', bridge.shutdown)
        if bridge is not None:
            attempt('close_bridge', bridge.server_close)

        reports = bridge.reports if bridge is not None else {}

        if drained and process is not None and type(process.returncode) is int and process.returncode != 0:
            for task_id, report in tuple(reports.items()):
                cleanup = report.get('cleanup')
                binding = gate.bindings.get(task_id)
                if (type(binding) is dict and type(cleanup) is dict and cleanup.get('status') == 'clean'
                        and cleanup.get('residue') is False and report.get('policy_status') == 'deny'):
                    try:
                        recovery = recover_interrupted_native_run(fixture, binding, report, process.returncode)
                        if recovery['result'] != 'PASS':
                            failures.append({'stage': 'recover_native_run', 'error_class': 'UnconfirmedRecovery'})
                    except Exception as error:
                        recovery = {'version': 'tb05-interrupted-native-recovery-v1', 'result': 'FAIL',
                                    'error_class': type(error).__name__}
                        failures.append({'stage': 'recover_native_run', 'error_class': type(error).__name__})
                    recovery['original_error_class'] = pending_error.__name__ if pending_error is not None else None
                    report['runner_native_recovery'] = recovery

        def verify_revocation():
            request = urllib.request.Request(fixture.url + '/api/actions/runner.v1.RunnerService/FetchTask', data=b'',
                headers={'Content-Type': 'application/proto', 'Connect-Protocol-Version': '1',
                         'X-Runner-UUID': registration_data['uuid'], 'X-Runner-Token': registration_data['token']})
            try:
                with urllib.request.urlopen(request, timeout=5) as response:
                    revoke_status = response.status
                    body = json.load(response)
            except urllib.error.HTTPError as error:
                revoke_status = error.code
                body = json.loads(error.read(4096))
            code = body.get('code')
            revoked = (revoke_status in {401, 500} and code in {'unauthenticated', 'unknown'} and
                       body.get('message') in {'unregistered runner',
                           'rpc error: code = Unauthenticated desc = unregistered runner'})
            demo.require(revoked, 'runner identity not revoked server-side')
            receipt = {'result': 'PASS_SERVER_REJECTED', 'http_status': revoke_status, 'code': code}
            for report in tuple(reports.values()):
                report['runner_credential_revocation'] = dict(receipt)
            if negative_report is not None:
                negative_report['runner_credential_revocation'] = dict(receipt)
        if registration_data is not None:
            attempt('verify_revocation', verify_revocation)

        summary = {'version': 'tb05-session-cleanup-v1',
                   'original_error_class': pending_error.__name__ if pending_error is not None else None,
                   'errors': failures, 'result': 'FAIL' if failures else 'PASS'}
        for task_id, report in tuple(reports.items()):
            report['session_cleanup'] = summary
            if failures:
                report['policy_status'] = 'deny'
            attempt('write_task_receipt', lambda task_id=task_id, report=report: demo.private_json(
                local / ('final-task-' + str(task_id) + '.json'), report))
        if negative_report is not None:
            negative_report['session_cleanup'] = summary
        summary['result'] = 'FAIL' if failures else 'PASS'
        # Receipt-write failures must also deny the in-memory report returned
        # by the try body. Execution/container cleanup facts are not rewritten.
        if failures:
            for report in tuple(reports.values()):
                report['policy_status'] = 'deny'
        attempt('write_cleanup_receipt', lambda: demo.private_json(local / 'session-cleanup.json', summary))
        summary['result'] = 'FAIL' if failures else 'PASS'
        if failures:
            for report in tuple(reports.values()):
                report['policy_status'] = 'deny'
        if failures and pending_error is None:
            raise demo.Refused('session cleanup failed; cleanup evidence retained')


def suite(report_path):
    demo.require(os.geteuid() == 0 and ROOT == DEPLOY / 'infra/runner', 'run only from reviewed demo deployment as root')
    local = DEPLOY / '.local' / ('run-' + secrets.token_hex(5))
    local.mkdir(mode=0o700, parents=True)
    runner = DEPLOY / '.local/gitea-runner-6.0.0'
    fixture = Fixture(local)
    result = {'version': 'tb05-real-actions-suite-v1', 'scope': 'single-server fixed harmless samples',
              'cases': [], 'result': 'FAIL'}
    try:
        config = prepare_sample(local)
        lock = tool_lock(config, runner)
        result['tool_lock'] = lock
        demo.private_json(local / 'tool-lock.json', lock)
        fixture.start()
        result['fixture'] = {'name': fixture.name, 'url': fixture.url, 'repository_id': fixture.repo['id'],
                              'repository': fixture.repo['full_name'], 'image': fixture.image,
                              'actual_version': fixture.actual_version,
                              'network': {'id': fixture.network_id, 'name': fixture.network_name,
                                          'driver': 'bridge', 'internal': False,
                                          'role': 'trusted-fixture-control-plane-ingress',
                                          'host_binding_ipv4': '127.0.0.1'}}
        # Two real native runs wait while no runner daemon is online. A single
        # capacity-one ephemeral runner consumes one; the second stays queued.
        precreated = {name: new_candidate(fixture, name, mode) for name, mode in
                      [('success', 'success'), ('failure', 'failure')]}
        pending = wait_for(lambda: [r for r in fixture.api.call('GET', fixture.base + '/actions/runs')['workflow_runs']
                                    if r.get('head_sha') in {v['head'] for v in precreated.values()}]
                                    if len(fixture.api.call('GET', fixture.base + '/actions/runs')['workflow_runs']) >= 2 else None)
        demo.require(len(pending) == 2 and all(r['status'] == 'queued' for r in pending), 'two native jobs did not queue')
        result['two_job_queue'] = [{k: r.get(k) for k in ('id', 'head_sha', 'status', 'conclusion')} for r in pending]
        for name, mode, cancel, fault in [('success', 'success', False, False),
                                           ('failure', 'failure', False, False),
                                           ('timeout', 'sleep', False, False),
                                           ('cancel', 'sleep', True, False),
                                           ('cleanup-failure', 'success', False, True)]:
            candidate = precreated[name] if name in precreated else new_candidate(fixture, name, mode)
            wait_for(lambda: fixture.api.call('GET', fixture.base + '/actions/runs').get('workflow_runs'))
            report = run_candidate(fixture, candidate, 'push', config, lock, local, runner,
                                   cancel=cancel, cleanup_fault=fault)
            report['case'] = name
            result['cases'].append(report)
            demo.private_json(report_path, result)
        result['admission_negatives'] = []
        candidate = new_candidate(fixture, 'unknown-sha', 'success')
        refused = run_candidate(fixture, candidate, 'push', config, lock, local, runner,
                                expect_refusal=True, unknown_sha=True)
        result['admission_negatives'].append({'case': 'unknown-sha', **refused})
        tampered = json.loads(demo.workflow('success'))
        tampered['jobs']['sample']['steps'][0]['run'] = 'printf harmless-unreviewed-workflow'
        candidate = new_candidate(fixture, 'workflow-tamper', 'success', server_workflow=json.dumps(tampered).encode())
        refused = run_candidate(fixture, candidate, 'push', config, lock, local, runner, expect_refusal=True)
        result['admission_negatives'].append({'case': 'workflow-tamper', **refused})
        candidate = new_pr_candidate(fixture)
        wait_for(lambda: [r for r in fixture.api.call('GET', fixture.base + '/actions/runs')['workflow_runs']
                           if r['event'] == 'pull_request' and r['head_sha'] == candidate['head']])
        pr_report = run_candidate(fixture, candidate, 'pull_request', config, lock, local, runner)
        pr_report.update({'case': 'pull-request-success', 'pr_id': candidate['pr_id'],
                          'pre_pr_queue_flush': candidate['pre_pr_queue_flush']})
        result['cases'].append(pr_report)
        expected = ['succeeded', 'failed', 'timed_out', 'cancelled', 'succeeded', 'succeeded']
        demo.require([r['execution']['status'] for r in result['cases']] == expected, 'execution matrix mismatch')
        demo.require(result['cases'][4]['cleanup']['status'] == 'failed' and
                     result['cases'][4]['policy_status'] == 'deny', 'cleanup failure falsely passed')
        result['result'] = 'PASS'
    except Exception as exc:
        result['error'] = {'class': type(exc).__name__, 'reason': str(exc) if isinstance(exc, demo.Refused) else 'private diagnostic retained'}
        if isinstance(exc, QueueRefused):
            result['queue_observation'] = exc.queue_observation
        raise
    finally:
        cleanup_error = None
        try:
            result['fixture_cleanup'] = fixture.close()
        except Exception as exc:
            cleanup_error = exc
            result['result'] = 'FAIL'
            result['fixture_cleanup'] = {'container_removed': None, 'network_removed': None,
                                         'residue': None, 'status': 'failed', 'error_class': type(exc).__name__}
        result['finished_at_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        demo.private_json(report_path, result)
        if cleanup_error is not None:
            raise cleanup_error
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    try:
        outcome = suite(args.report)
        print(json.dumps({'result': outcome['result'], 'cases': len(outcome['cases'])}))
    except Exception as exc:
        print(json.dumps({'result': 'FAIL', 'error_class': type(exc).__name__}))
        sys.exit(2)
