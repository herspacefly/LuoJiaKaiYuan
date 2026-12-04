#!/usr/bin/env python3
"""T-B02 unit/protocol-double checks using trusted synthetic input only.

No test starts Docker, executes repository content, or contacts a service.
Run from the repository root: python3 -m unittest discover -s infra/platform -p 'test_*.py' -v
"""
import base64
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import tarfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location('b02_platform', Path(__file__).with_name('manage.py'))
platform = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(platform)


def candidate_lock():
    # Synthetic manifests are never used to start or pull images.
    return {'images': {
        'gitea': {'repository': 'docker.gitea.com/gitea', 'platform_digest': 'sha256:' + '1' * 64},
        'postgres': {'repository': 'docker.io/library/postgres', 'platform_digest': 'sha256:' + '2' * 64},
        'caddy': {'repository': 'docker.io/library/caddy', 'platform_digest': 'sha256:' + '3' * 64},
    }}


def safe_model(root, local):
    refs = platform.image_refs(candidate_lock())
    services = {name: {'image': refs[name], 'platform': 'linux/amd64',
                       'healthcheck': {'test': ['CMD', 'trusted-probe']},
                       'read_only': True, 'cap_drop': ['ALL'],
                       'security_opt': ['no-new-privileges:true'], 'user': '1000:1000',
                       'mem_limit': 128 * 1024**2, 'cpus': .5, 'pids_limit': 64,
                       'networks': {'data': {}} if name == 'postgres' else {'edge': {}},
                       'volumes': []}
                for name in refs}
    services['gitea']['networks']['data'] = {}
    services['gitea']['networks']['ingress'] = {}
    services['caddy']['networks']['ingress'] = {}
    services['gitea']['volumes'].append({'type': 'bind', 'source': str(local / 'app.ini'),
                                       'target': '/etc/gitea/app.ini', 'read_only': True})
    services['caddy']['ports'] = [{'host_ip': '127.0.0.1', 'published': '8443', 'target': 8443}]
    services['postgres']['environment'] = {'POSTGRES_PASSWORD_FILE': '/run/secrets/postgres_admin_password'}
    project = 'luojia-b02-12345678'
    return {'name': project, 'services': services,
            'networks': {name: {'internal': name != 'ingress', 'name': project + '_' + name}
                         for name in ('ingress', 'edge', 'data')},
            'volumes': {name: {'name': project + '_' + name}
                        for name in ('postgres_data', 'gitea_data', 'gitea_config', 'caddy_data', 'caddy_config')},
            'secrets': {name: {'file': str(local / 'secrets' / name)}
                        for name in platform.SECRET_NAMES}}


class IsolatedLocalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='b02-unit-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.local = self.root / '.local'
        self.root_patch = mock.patch.multiple(platform, ROOT=self.root, LOCAL=self.local)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)

    def initialize(self):
        (self.root / 'images.lock.json').write_text(json.dumps(candidate_lock()))
        (self.root / 'gitea.app.ini').write_text(
            '[database]\nPASSWD=__GITEA_DB_PASSWORD__\n'
            '[oauth2]\nJWT_SECRET=__OAUTH2_JWT_SECRET__\n'
            '[server]\nROOT_URL=__ROOT_URL__\n')
        output = io.StringIO()
        with mock.patch.object(platform.os, 'getuid', return_value=1000), contextlib.redirect_stdout(output):
            platform.init()
        return output.getvalue()

    def test_init_creates_independent_private_credentials_without_output(self):
        output = self.initialize()
        values = [(self.local / 'secrets' / name).read_text().strip() for name in platform.SECRET_NAMES]
        self.assertEqual(len(values), len(set(values)))
        for value in values:
            self.assertGreaterEqual(len(value), 43)
            self.assertNotIn(value, output)
        for directory in (self.local, self.local / 'secrets'):
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
        for file in (self.local / 'app.ini', self.local / 'platform.env',
                     *(self.local / 'secrets' / name for name in platform.SECRET_NAMES)):
            self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)

    def test_oauth_jwt_secret_is_unpadded_base64url_for_32_bytes(self):
        self.initialize()
        value = (self.local / 'secrets/oauth2_jwt_secret').read_text().strip()
        self.assertNotIn('=', value)
        decoded = base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))
        self.assertEqual(len(decoded), 32)

    def test_lfs_jwt_secret_is_independent_unpadded_base64url_for_32_bytes(self):
        self.initialize()
        value = (self.local / 'secrets/lfs_jwt_secret').read_text().strip()
        oauth = (self.local / 'secrets/oauth2_jwt_secret').read_text().strip()
        self.assertNotEqual(value, oauth)
        self.assertNotIn('=', value)
        decoded = base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))
        self.assertEqual(len(decoded), 32)

    def test_repeated_init_refuses_and_preserves_every_existing_byte(self):
        self.initialize()
        before = {p.relative_to(self.local): p.read_bytes() for p in self.local.rglob('*') if p.is_file()}
        with mock.patch.object(platform.os, 'getuid', return_value=1000), self.assertRaises(platform.Refused):
            platform.init()
        self.assertEqual(before, {p.relative_to(self.local): p.read_bytes()
                                  for p in self.local.rglob('*') if p.is_file()})

    def test_init_refuses_unresolved_manifest_before_creating_secret_directory(self):
        lock = candidate_lock()
        lock['images']['gitea']['platform_digest'] = None
        (self.root / 'images.lock.json').write_text(json.dumps(lock))
        with mock.patch.object(platform.os, 'getuid', return_value=1000), self.assertRaises(platform.Refused):
            platform.init()
        self.assertFalse(self.local.exists())

    def test_init_refuses_other_uid_without_creating_files(self):
        with mock.patch.object(platform.os, 'getuid', return_value=2000), self.assertRaises(platform.Refused):
            platform.init()
        self.assertFalse(self.local.exists())

    def test_private_file_will_not_follow_symlink_or_overwrite_credentials(self):
        target = self.root / 'original'
        target.write_text('existing-value')
        link = self.root / 'link'
        link.symlink_to(target)
        with self.assertRaises(FileExistsError):
            platform.private_file(link, 'replacement')
        self.assertEqual(target.read_text(), 'existing-value')

    def test_secure_path_accepts_owner_private_file_but_rejects_world_readable_and_symlink(self):
        target = self.root / 'secret'
        platform.private_file(target, 'unit-only')
        platform.secure_path(target)
        target.chmod(0o644)
        with self.assertRaises(platform.Refused):
            platform.secure_path(target)
        target.chmod(0o600)
        link = self.root / 'link'
        link.symlink_to(target)
        with self.assertRaises(platform.Refused):
            platform.secure_path(link)

    def test_settings_rejects_disagreeing_app_and_database_password(self):
        self.initialize()
        (self.local / 'app.ini').write_text('[database]\nPASSWD=synthetic-mismatch\n')
        with self.assertRaises(platform.Refused):
            platform.settings()

    def test_settings_rejects_oauth_secret_with_wrong_decoded_length(self):
        self.initialize()
        (self.local / 'secrets/oauth2_jwt_secret').write_text('a' * 64 + '\n')
        with self.assertRaises(platform.Refused):
            platform.settings()

    def test_settings_rejects_lfs_secret_with_wrong_decoded_length(self):
        self.initialize()
        (self.local / 'secrets/lfs_jwt_secret').write_text('a' * 64 + '\n')
        with self.assertRaises(platform.Refused):
            platform.settings()

    def test_lfs_configuration_has_exact_simple_limits(self):
        cfg = platform.configparser.ConfigParser(interpolation=None)
        cfg.read_string('[DEFAULT]\n' + (Path(__file__).with_name('gitea.app.ini')).read_text())
        platform.validate_lfs_config(cfg)
        cfg.set('server', 'LFS_MAX_FILE_SIZE', '100000001')
        with self.assertRaises(platform.Refused):
            platform.validate_lfs_config(cfg)

    def test_image_lock_rejects_unreviewed_repository_even_with_valid_digest(self):
        lock = candidate_lock()
        lock['images']['gitea']['repository'] = 'unreviewed.invalid/gitea'
        with self.assertRaises(platform.Refused):
            platform.image_refs(lock)

    def test_settings_rejects_local_image_drift(self):
        self.initialize()
        path = self.local / 'platform.env'
        path.write_text(path.read_text().replace('sha256:' + '1' * 64, 'sha256:' + '9' * 64))
        with self.assertRaises(platform.Refused):
            platform.settings()

    def test_settings_rejects_engine_or_compose_target_override(self):
        self.initialize()
        path = self.local / 'platform.env'
        original = path.read_text()
        for key in ('DOCKER_HOST', 'DOCKER_CONTEXT', 'COMPOSE_FILE'):
            path.write_text(original + key + '=synthetic-foreign-target\n')
            with self.subTest(key=key), self.assertRaises(platform.Refused):
                platform.settings()

    def test_standalone_compose_refuses_operations_and_changed_binary(self):
        self.initialize()
        tool = self.local / 'tools/docker-compose'
        tool.parent.mkdir(mode=0o700)
        tool.write_bytes(b'unit-only-tool')
        (self.root / 'tools.lock.json').write_text(json.dumps({'compose_native': {'binary_sha256': '0' * 64}}))
        with mock.patch.object(platform, 'run') as run:
            for args in (['up'], ['down'], ['config', '--format', 'json']):
                with self.subTest(args=args), self.assertRaises(platform.Refused):
                    platform.compose(args, standalone=True)
            run.assert_not_called()

    def test_standalone_compose_uses_pinned_binary_for_config_only(self):
        self.initialize()
        tool = self.local / 'tools/docker-compose'
        tool.parent.mkdir(mode=0o700)
        tool.write_bytes(b'unit-only-tool')
        (self.root / 'tools.lock.json').write_text(json.dumps({'compose_native': {
            'binary_sha256': hashlib.sha256(tool.read_bytes()).hexdigest()}}))
        with mock.patch.object(platform, 'run') as run:
            platform.compose(['config', '--format', 'json'], standalone=True)
        self.assertEqual(run.call_args.args[0][0], str(tool))
        self.assertEqual(run.call_args.args[0][-3:], ['config', '--format', 'json'])

    def test_model_allows_only_the_closed_local_platform(self):
        platform.validate_model(safe_model(self.root, self.local), platform.image_refs(candidate_lock()))

    def test_alternate_port_stays_on_loopback(self):
        model = safe_model(self.root, self.local)
        port = model['services']['caddy']['ports'][0]
        port['published'] = '18443'
        refs = platform.image_refs(candidate_lock())
        platform.validate_model(model, refs, '18443')
        with self.assertRaises(platform.Refused):
            platform.validate_model(model, refs)

    def test_model_rejects_removed_container_limits_and_network_isolation(self):
        model = safe_model(self.root, self.local)
        mutations = {
            'writable root': lambda m: m['services']['gitea'].update(read_only=False),
            'retained capabilities': lambda m: m['services']['postgres'].update(cap_drop=[]),
            'privilege escalation': lambda m: m['services']['gitea'].update(security_opt=[]),
            'unbounded memory': lambda m: m['services']['gitea'].update(mem_limit=0),
            'unbounded CPU': lambda m: m['services']['postgres'].update(cpus=0),
            'unbounded processes': lambda m: m['services']['caddy'].update(pids_limit=-1),
            'root database': lambda m: m['services']['postgres'].update(user='0:0'),
            'public edge': lambda m: m['networks'].setdefault('edge', {}).update(internal=False),
            'host IPC': lambda m: m['services']['gitea'].update(ipc='host'),
            'host device': lambda m: m['services']['gitea'].update(devices=['/dev/sda:/dev/sda']),
            'foreign volume': lambda m: m['volumes']['postgres_data'].update(name='another-project-data'),
            'external volume': lambda m: m['volumes']['gitea_data'].update(external=True),
            'host-backed volume': lambda m: m['volumes']['gitea_data'].update(driver_opts={'device': '/home'}),
            'foreign network': lambda m: m['networks']['edge'].update(name='another-project-edge'),
            'application missing migration egress': lambda m: m['services']['gitea']['networks'].pop('ingress'),
            'database on ingress': lambda m: m['services']['postgres']['networks'].update(ingress={}),
            'unpublishable proxy': lambda m: m['networks']['ingress'].update(internal=True),
            'wrong TLS target': lambda m: m['services']['caddy']['ports'][0].update(target=2019),
            'extra volume': lambda m: m['volumes'].update(other={'name': 'foreign'}),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name):
                changed = copy.deepcopy(model)
                mutate(changed)
                with self.assertRaises(platform.Refused):
                    platform.validate_model(changed, platform.image_refs(candidate_lock()))

    def test_model_rejects_exposure_privilege_and_trust_boundary_regressions(self):
        model = safe_model(self.root, self.local)
        mutations = {
            'published database': lambda m: m['services']['postgres'].update(ports=[{'published': '5432'}]),
            'direct Gitea port': lambda m: m['services']['gitea'].update(ports=[{'published': '3000'}]),
            'extra proxy port': lambda m: m['services']['caddy']['ports'].append({'published': '2019'}),
            'host Docker socket': lambda m: m['services']['gitea']['volumes'].append(
                {'type': 'bind', 'source': '/var/run/docker.sock', 'target': '/var/run/docker.sock', 'read_only': True}),
            'writable config': lambda m: m['services']['gitea']['volumes'][0].update(read_only=False),
            'privileged container': lambda m: m['services']['gitea'].update(privileged=True),
            'host networking': lambda m: m['services']['gitea'].update(network_mode='host'),
            'host PID namespace': lambda m: m['services']['gitea'].update(pid='host'),
            'added capability': lambda m: m['services']['gitea'].update(cap_add=['SYS_ADMIN']),
            'image drift': lambda m: m['services']['gitea'].update(image='gitea:latest'),
            'architecture drift': lambda m: m['services']['gitea'].update(platform='linux/arm64'),
            'disabled healthcheck': lambda m: m['services']['postgres']['healthcheck'].update(disable=True),
            'proxy on database network': lambda m: m['services']['caddy']['networks'].update(data={}),
            'public database network': lambda m: m['networks']['data'].update(internal=False),
            'secret outside ignored directory': lambda m: m['secrets']['postgres_admin_password'].update(file='/tmp/password'),
            'plaintext environment secret': lambda m: m['services']['postgres']['environment'].update(POSTGRES_PASSWORD='synthetic-unit-only'),
            'extra runner service': lambda m: m['services'].update(runner=copy.deepcopy(m['services']['gitea'])),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name):
                changed = copy.deepcopy(model)
                mutate(changed)
                with self.assertRaises(platform.Refused):
                    platform.validate_model(changed, platform.image_refs(candidate_lock()))

    def test_image_lock_rejects_tag_only_or_malformed_digest(self):
        for digest in (None, 'latest', 'sha256:' + '0' * 63, 'sha256:' + 'z' * 64):
            with self.subTest(digest=digest):
                lock = candidate_lock()
                lock['images']['postgres']['platform_digest'] = digest
                with self.assertRaises(platform.Refused):
                    platform.image_refs(lock)


class OperatorFailureTest(unittest.TestCase):
    def test_reload_proxy_recreates_only_caddy_after_preflight(self):
        with mock.patch.object(platform, 'check') as check, mock.patch.object(platform, 'require_engine') as engine, \
             mock.patch.object(platform, 'successful') as operation:
            self.assertEqual(platform.main(['reload-proxy']), 0)
        check.assert_called_once()
        engine.assert_called_once()
        args = operation.call_args.args[0]
        self.assertIn('--no-deps', args)
        self.assertIn('--force-recreate', args)
        self.assertEqual(args[-1], 'caddy')

    def test_untrusted_ca_probe_accepts_only_certificate_verification_failure(self):
        certificate_error = platform.ssl.SSLCertVerificationError(1, 'unit-only untrusted certificate')
        with mock.patch.object(platform, 'request', side_effect=platform.urllib.error.URLError(certificate_error)):
            platform.verify_untrusted_ca()
        for error in (ConnectionRefusedError(), TimeoutError(), 'connection reset'):
            with self.subTest(error=error), \
                 mock.patch.object(platform, 'request', side_effect=platform.urllib.error.URLError(error)), \
                 self.assertRaises(platform.Refused):
                platform.verify_untrusted_ca()
        with mock.patch.object(platform, 'request', return_value=(200, b'')), self.assertRaises(platform.Refused):
            platform.verify_untrusted_ca()

    def engine_result(self, version='29.9.3', os_name='linux', arch='amd64', code=0):
        return subprocess.CompletedProcess(['docker'], code,
                                           json.dumps({'Version': version, 'Os': os_name, 'Arch': arch, 'ApiVersion': '1.56'}), '')

    def info_result(self, version='29.9.3', **changes):
        info = {'ServerVersion': version, 'MemoryLimit': True, 'CpuCfsPeriod': True,
                'CpuCfsQuota': True, 'PidsLimit': True, 'SecurityOptions': ['name=seccomp,profile=builtin'],
                'Swarm': {'LocalNodeState': 'inactive'}}
        info.update(changes)
        return subprocess.CompletedProcess(['docker'], 0, json.dumps(info), '')

    def test_required_patched_engine_accepted(self):
        for version in ('29.9.2', '29.9.3'):
            with self.subTest(version=version), mock.patch.object(platform, 'run', side_effect=[
                    self.engine_result(version=version), self.info_result(version=version)]):
                platform.require_engine()

    def test_engine_rejects_missing_runtime_controls_swarm_or_identity_change(self):
        for result in (self.info_result(MemoryLimit=False), self.info_result(PidsLimit=False),
                       self.info_result(CpuCfsQuota=False), self.info_result(CpuCfsPeriod=False),
                       self.info_result(SecurityOptions=[]), self.info_result(version='29.9.2'),
                       self.info_result(Swarm={'LocalNodeState': 'active'})):
            with self.subTest(info=result.stdout), mock.patch.object(platform, 'run', side_effect=[
                    self.engine_result(), result]), self.assertRaises(platform.Refused):
                platform.require_engine()

    def test_engine_rejects_insufficient_or_unknown_api_before_runtime_query(self):
        for api in ('1.43', '', None, 'unrecognized'):
            result = self.engine_result(version='29.9.2')
            data = json.loads(result.stdout)
            data['ApiVersion'] = api
            result.stdout = json.dumps(data)
            with self.subTest(api=api), mock.patch.object(platform, 'run', return_value=result) as run, \
                 self.assertRaises(platform.Refused):
                platform.require_engine()
            self.assertEqual(run.call_count, 1)

    def test_outdated_unavailable_or_wrong_platform_engine_refused(self):
        for result in (self.engine_result(version='29.9.1'), self.engine_result(version='29.9.3-rc.1'), self.engine_result(os_name='windows'),
                       self.engine_result(arch='arm64'), self.engine_result(code=1),
                       subprocess.CompletedProcess(['docker'], 0, '', '')):
            with self.subTest(result=result):
                with mock.patch.object(platform, 'run', return_value=result), self.assertRaises(platform.Refused):
                    platform.require_engine()

    def test_up_cannot_reach_compose_mutation_when_engine_is_outdated(self):
        stderr = io.StringIO()
        with mock.patch.object(platform, 'check'), \
             mock.patch.object(platform, 'run', return_value=self.engine_result(version='29.9.1')), \
             mock.patch.object(platform, 'successful') as mutation, contextlib.redirect_stderr(stderr):
            self.assertEqual(platform.main(['up']), 1)
        mutation.assert_not_called()
        self.assertIn('BLOCKED', stderr.getvalue())

    def test_failed_compose_does_not_echo_secret_bearing_tool_output(self):
        sentinel = 'unit-only-secret-sentinel'
        failed = subprocess.CompletedProcess(['docker'], 1, sentinel, sentinel)
        stderr = io.StringIO()
        with mock.patch.object(platform, 'compose', return_value=failed), contextlib.redirect_stderr(stderr):
            self.assertEqual(platform.main(['stop']), 1)
        self.assertNotIn(sentinel, stderr.getvalue())
        self.assertIn('BLOCKED', stderr.getvalue())

    def test_configuration_errors_are_redacted_at_operator_boundary(self):
        sentinel = 'unit-only-secret-sentinel'
        for error in (ValueError(sentinel), OSError(sentinel),
                      platform.configparser.Error(sentinel)):
            with self.subTest(error=type(error).__name__):
                stderr = io.StringIO()
                with mock.patch.object(platform, 'compose', side_effect=error), contextlib.redirect_stderr(stderr):
                    self.assertEqual(platform.main(['stop']), 1)
                self.assertNotIn(sentinel, stderr.getvalue())
                self.assertIn('BLOCKED', stderr.getvalue())

    def test_run_reports_missing_tool_without_echoing_command_arguments(self):
        sentinel = 'unit-only-secret-sentinel'
        with mock.patch.object(platform.subprocess, 'run', side_effect=FileNotFoundError(sentinel)):
            with self.assertRaises(platform.Refused) as result:
                platform.run(['docker', sentinel])
        self.assertNotIn(sentinel, str(result.exception))


RUNTIME_SPEC = importlib.util.spec_from_file_location('b02_runtime', Path(__file__).with_name('verify_runtime.py'))
runtime = importlib.util.module_from_spec(RUNTIME_SPEC)
RUNTIME_SPEC.loader.exec_module(runtime)


class EffectiveRuntimeProtocolTest(unittest.TestCase):
    def inventory(self):
        project = 'luojia-b02-12345678'
        refs = platform.image_refs(candidate_lock())
        containers = []
        for service, networks in {'postgres': ['data'], 'gitea': ['edge', 'data'], 'caddy': ['ingress', 'edge']}.items():
            containers.append({
                'Config': {'Image': refs[service], 'User': '1000:1000', 'Labels': {
                    'com.docker.compose.project': project, 'com.docker.compose.service': service}},
                'State': {'Health': {'Status': 'healthy'}},
                'HostConfig': {'ReadonlyRootfs': True, 'Privileged': False, 'CapDrop': ['ALL'],
                               'SecurityOpt': ['no-new-privileges:true'], 'Memory': 128 * 1024**2,
                               'NanoCpus': 500000000, 'PidsLimit': 64, 'IpcMode': 'private',
                               'Tmpfs': {'postgres': {'/tmp': 'size=64m,mode=1777', '/var/run/postgresql': 'size=16m,mode=1777'},
                                         'gitea': {'/tmp': 'size=256m,mode=1777'}, 'caddy': {'/tmp': 'size=32m,mode=1777'}}[service]},
                'Mounts': [dict(Type=m['type'], Destination=target, RW=m['rw'],
                                **({'Name': m['name'], 'Driver': 'local'} if m['type']=='volume' else {'Source': m['source']}))
                           for target, m in runtime.expected_mounts(service, project).items()],
                'NetworkSettings': {'Networks': {project + '_' + name: {} for name in networks},
                                    'Ports': {'8443/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '8443'}]}
                                             if service == 'caddy' else {'5432/tcp': None}},
            })
        return containers

    def inspect(self, containers, mutate_resource=None):
        project = 'luojia-b02-12345678'
        def run(args, **kwargs):
            if args[:3] == ['docker', 'volume', 'inspect']:
                result = [{'Name': name, 'Driver': 'local', 'Options': {}, 'Labels': {
                    'com.docker.compose.project': project, 'com.docker.compose.volume': name[len(project)+1:]}}
                          for name in args[3:]]
                kind = 'volume'
            elif args[:3] == ['docker', 'network', 'inspect']:
                result = [{'Name': name, 'Driver': 'bridge', 'Internal': not name.endswith('_ingress'), 'Labels': {
                    'com.docker.compose.project': project, 'com.docker.compose.network': name[len(project)+1:]}}
                          for name in args[3:]]
                kind = 'network'
            else:
                result, kind = containers, 'container'
            if mutate_resource:
                mutate_resource(kind, result)
            return subprocess.CompletedProcess([], 0, json.dumps(result), '')
        with mock.patch.object(runtime.operator, 'settings', return_value={'COMPOSE_PROJECT_NAME': project}), \
             mock.patch.object(runtime.operator, 'load_lock', return_value=candidate_lock()), \
             mock.patch.object(runtime.operator, 'compose', return_value=subprocess.CompletedProcess([], 0, 'id1\nid2\nid3\n', '')), \
             mock.patch.object(runtime.operator, 'run', side_effect=run):
            return runtime.inspect_runtime()

    def test_effective_inventory_excludes_environment_and_records_all_services(self):
        containers = self.inventory()
        for container in containers:
            container['Config']['Env'] = ['UNIT_ONLY_SECRET=do-not-export']
        summary = self.inspect(containers)
        self.assertEqual(set(summary), {'postgres', 'gitea', 'caddy'})
        self.assertNotIn('do-not-export', json.dumps(summary))

    def test_actual_foreign_mount_is_rejected_even_when_static_profile_is_safe(self):
        containers = self.inventory()
        containers[0]['Mounts'] = [{'Type': 'bind', 'Source': '/unrelated/host/data', 'Destination': '/host', 'RW': True}]
        with self.assertRaises(runtime.operator.Refused):
            self.inspect(containers)

    def test_actual_mount_drift_never_passes(self):
        mutations = {
            'foreign volume': lambda c: c[0]['Mounts'][0].update(Name='another-project_data'),
            'writable credential': lambda c: next(m for m in c[1]['Mounts'] if m['Destination'].startswith('/run/secrets/')).update(RW=True),
            'foreign config file': lambda c: next(m for m in c[2]['Mounts'] if m['Type']=='bind').update(Source='/another/Caddyfile'),
            'unbounded tmpfs': lambda c: c[0]['HostConfig']['Tmpfs'].update({'/tmp':'size=9g'}),
            'host IPC': lambda c: c[0]['HostConfig'].update(IpcMode='host'),
        }
        for name, mutate in mutations.items():
            containers = self.inventory(); mutate(containers)
            with self.subTest(name=name), self.assertRaises(runtime.operator.Refused):
                self.inspect(containers)

    def test_same_named_foreign_resources_or_public_data_network_never_pass(self):
        def corrupt(kind, values):
            if kind == self.bad_kind:
                self.bad_mutation(values[0])
        for kind, mutation in [('volume', lambda v: v['Labels'].update({'com.docker.compose.project':'foreign'})),
                               ('volume', lambda v: v.update(Options={'device':'/host/data','type':'none','o':'bind'})),
                               ('network', lambda n: n['Labels'].update({'com.docker.compose.project':'foreign'})),
                               ('network', lambda n: n.update(Internal=True))]:
            self.bad_kind, self.bad_mutation = kind, mutation
            with self.subTest(kind=kind), self.assertRaises(runtime.operator.Refused):
                self.inspect(self.inventory(), corrupt)

    def test_desktop_file_alias_requires_matching_bytes_and_readonly_mount(self):
        container = self.inventory()[0]
        mount = next(m for m in container['Mounts'] if m['Type']=='bind')
        mount['Source'] = '/run/desktop/mnt/host/wsl/docker-desktop-bind-mounts/Ubuntu-24.04/' + 'a'*64
        expected = hashlib.sha256((runtime.operator.ROOT/'postgres-init.sh').read_bytes()).hexdigest()
        for digest in (expected, '0'*64):
            with mock.patch.object(runtime.operator, 'compose', return_value=subprocess.CompletedProcess([],0,digest+'  file\n','')):
                if digest == expected:
                    checked = runtime.verify_mounts(container, 'postgres', 'luojia-b02-12345678')
                    self.assertNotIn(expected, json.dumps(checked))
                else:
                    with self.assertRaises(runtime.operator.Refused):
                        runtime.verify_mounts(container, 'postgres', 'luojia-b02-12345678')

    def test_effective_port_or_resource_drift_cannot_be_hidden_by_valid_compose(self):
        mutations = {
            'unpublished HTTPS': lambda c: c[2]['NetworkSettings'].update(Ports={'8443/tcp': []}),
            'public HTTPS': lambda c: c[2]['NetworkSettings']['Ports']['8443/tcp'][0].update(HostIp='0.0.0.0'),
            'unbounded memory': lambda c: c[0]['HostConfig'].update(Memory=0),
            'writable root': lambda c: c[1]['HostConfig'].update(ReadonlyRootfs=False),
            'foreign project': lambda c: c[0]['Config']['Labels'].update({'com.docker.compose.project': 'another-project'}),
            'missing service': lambda c: c.pop(),
        }
        for name, mutate in mutations.items():
            containers = self.inventory()
            mutate(containers)
            with self.subTest(name=name), self.assertRaises(runtime.operator.Refused):
                self.inspect(containers)


class RuntimeProtocolDoubleTest(unittest.TestCase):
    """Operator-authored probe protocol only; no claim of actual DB/TLS/persistence."""

    def test_probe_configuration_parse_error_returns_redacted_json(self):
        sentinel = 'unit-only-secret-sentinel'
        failure = platform.configparser.ParsingError('unit-only-app.ini')
        failure.append(1, 'PASSWD = ' + sentinel)
        output = io.StringIO()
        with mock.patch.object(runtime.operator, 'require_engine'), \
             mock.patch.object(runtime.operator, 'verify', side_effect=failure), contextlib.redirect_stdout(output):
            self.assertEqual(runtime.main(), 1)
        self.assertNotIn(sentinel, output.getvalue())
        report = json.loads(output.getvalue())
        self.assertEqual(report['result'], 'FAIL')
        self.assertIn('ParsingError', report['reason'])

    def test_db_rejects_unrecognized_identity_without_executing(self):
        with mock.patch.object(runtime.operator, 'compose') as compose:
            for role, database in (('admin-from-input', 'gitea'), ('gitea', 'another-project')):
                with self.subTest(role=role, database=database), self.assertRaises(runtime.operator.Refused):
                    runtime.db('SELECT 1;', role, database)
            compose.assert_not_called()

    def test_db_probe_sends_sql_on_stdin_and_uses_service_secret_file(self):
        sql = 'SELECT current_user;'
        result = subprocess.CompletedProcess(['docker'], 0, 'integration\n', '')
        with mock.patch.object(runtime.operator, 'compose', return_value=result) as compose:
            self.assertEqual(runtime.db(sql, 'integration', 'integration'), 'integration')
        args, kwargs = compose.call_args
        self.assertEqual(kwargs['input'], sql)
        self.assertNotIn(sql, args[0])
        self.assertIn('/run/secrets/integration_db_password', args[0][-1])
        self.assertNotIn('/run/secrets/postgres_admin_password', args[0][-1])

    def test_db_probe_failure_does_not_reveal_stdout_or_credentials(self):
        sentinel = 'unit-only-db-secret'
        result = subprocess.CompletedProcess(['docker'], 1, sentinel, sentinel)
        with mock.patch.object(runtime.operator, 'compose', return_value=result):
            with self.assertRaises(runtime.operator.Refused) as failure:
                runtime.db('SELECT 1;', 'integration', 'integration')
        self.assertNotIn(sentinel, str(failure.exception))

    def test_cross_database_negative_requires_actual_postgres_permission_error(self):
        for code, error in ((1, 'Cannot connect to Docker daemon'), (127, 'psql: not found'),
                            (2, 'connection refused'), (2, 'password authentication failed for user "gitea"')):
            with self.subTest(error=error):
                result = subprocess.CompletedProcess(['docker'], code, '', error)
                with mock.patch.object(runtime.operator, 'compose', return_value=result), \
                     self.assertRaises(runtime.operator.Refused):
                    runtime.db('SELECT 1;', 'gitea', 'integration', expect=False)

    def test_bad_password_probe_rejects_transport_errors_and_wrong_diagnostics(self):
        for code, error in ((0, ''), (1, 'Cannot connect to Docker daemon'),
                            (127, 'psql: not found'), (2, 'connection refused'),
                            (2, 'FATAL:  password authentication failed for user "integration"')):
            with self.subTest(error=error), self.assertRaises(runtime.operator.Refused):
                runtime.require_db_denial(subprocess.CompletedProcess(['docker'], code, '', error),
                                          'password authentication failed for user "gitea"')

    def test_bad_password_probe_accepts_psql_authentication_denial(self):
        result = subprocess.CompletedProcess(['docker'], 2, '',
                    'psql: error: connection failed: FATAL:  password authentication failed for user "gitea"\n')
        runtime.require_db_denial(result, 'password authentication failed for user "gitea"')

    def test_cross_database_negative_accepts_only_target_database_denial(self):
        error = 'psql: error: connection to server failed: FATAL:  permission denied for database "integration"\n'
        result = subprocess.CompletedProcess(['docker'], 2, '', error)
        with mock.patch.object(runtime.operator, 'compose', return_value=result):
            runtime.db('SELECT 1;', 'gitea', 'integration', expect=False)
        with mock.patch.object(runtime.operator, 'compose', return_value=result), \
             self.assertRaises(runtime.operator.Refused):
            runtime.db('SELECT 1;', 'integration', 'gitea', expect=False)

    def exercise_probe(self, *, restart_failure=False, cleanup_failure=False,
                       db_write_transport_failure=False, file_write_transport_failure=False):
        marker = 'b02_' + 'a' * 24
        sql_calls = []
        compose_calls = []

        def db_double(sql, role='postgres', database='postgres', expect=True):
            sql_calls.append((sql, role, database, expect))
            if 'FROM pg_roles' in sql:
                return 'gitea:false:false:false\nintegration:false:false:false'
            if sql == 'SELECT current_user;':
                return role
            if 'CREATE TABLE ' in sql and db_write_transport_failure:
                raise runtime.operator.Refused('synthetic DB response lost after write')
            if sql.startswith('SELECT value FROM '):
                return marker
            return ''

        def compose_double(args, **kwargs):
            compose_calls.append(args)
            if 'printf %s' in str(args) and file_write_transport_failure:
                raise runtime.operator.Refused('synthetic file response lost after write')
            if 'deliberately_wrong' in str(args):
                return subprocess.CompletedProcess(args, 2, '',
                    'psql: error: connection failed: FATAL:  password authentication failed for user "gitea"\n')
            if 'rm' in args and cleanup_failure:
                return subprocess.CompletedProcess(args, 1, '', '')
            return subprocess.CompletedProcess(args, 0, marker if 'cat' in args else '', '')

        def lifecycle_double(args, **kwargs):
            if restart_failure and args[0] == 'up':
                raise runtime.operator.Refused('synthetic restart failure')

        output = io.StringIO()
        with mock.patch.object(runtime.secrets, 'token_hex', return_value='a' * 24), \
             mock.patch.object(runtime, 'inspect_runtime', return_value={}), \
             mock.patch.object(runtime.operator, 'require_engine'), \
             mock.patch.object(runtime.operator, 'verify'), \
             mock.patch.object(runtime.operator, 'compose', side_effect=compose_double), \
             mock.patch.object(runtime.operator, 'successful', side_effect=lifecycle_double), \
             mock.patch.object(runtime, 'db', side_effect=db_double), contextlib.redirect_stdout(output):
            code = runtime.main()
        return code, json.loads(output.getvalue()), sql_calls, compose_calls, marker

    def test_probe_protocol_success_removes_only_its_own_synthetic_markers(self):
        code, report, sql_calls, compose_calls, marker = self.exercise_probe()
        self.assertEqual(code, 0)
        self.assertEqual(report['result'], 'PASS')
        self.assertIn(('DROP TABLE IF EXISTS ' + marker + ';', 'integration', 'integration', True), sql_calls)
        self.assertIn(['exec', '-T', 'gitea', 'rm', '-f', '/var/lib/gitea/' + marker], compose_calls)
        self.assertTrue(any('SSH' in limitation and 'NOT_RUN' in limitation for limitation in report['limitations']))

    def test_probe_protocol_restart_failure_still_cleans_both_own_markers(self):
        code, report, sql_calls, compose_calls, marker = self.exercise_probe(restart_failure=True)
        self.assertEqual(code, 1)
        self.assertNotEqual(report['result'], 'PASS')
        self.assertIn(('DROP TABLE IF EXISTS ' + marker + ';', 'integration', 'integration', True), sql_calls)
        self.assertIn(['exec', '-T', 'gitea', 'rm', '-f', '/var/lib/gitea/' + marker], compose_calls)

    def test_db_response_lost_after_write_still_attempts_own_table_cleanup(self):
        code, report, sql_calls, compose_calls, marker = self.exercise_probe(db_write_transport_failure=True)
        self.assertEqual(code, 1)
        self.assertNotEqual(report['result'], 'PASS')
        self.assertIn(('DROP TABLE IF EXISTS ' + marker + ';', 'integration', 'integration', True), sql_calls)
        self.assertFalse(any('printf %s' in str(command) for command in compose_calls))

    def test_file_response_lost_after_write_still_attempts_both_marker_cleanups(self):
        code, report, sql_calls, compose_calls, marker = self.exercise_probe(file_write_transport_failure=True)
        self.assertEqual(code, 1)
        self.assertNotEqual(report['result'], 'PASS')
        self.assertIn(('DROP TABLE IF EXISTS ' + marker + ';', 'integration', 'integration', True), sql_calls)
        self.assertIn(['exec', '-T', 'gitea', 'rm', '-f', '/var/lib/gitea/' + marker], compose_calls)

    def test_probe_protocol_cleanup_failure_cannot_report_pass(self):
        code, report, _, _, marker = self.exercise_probe(cleanup_failure=True)
        self.assertEqual(code, 1)
        self.assertEqual(report['result'], 'FAIL')
        self.assertEqual(report['cleanup_file'], '/var/lib/gitea/' + marker)


IMAGE_SPEC = importlib.util.spec_from_file_location('b02_images', Path(__file__).with_name('check_images.py'))
images = importlib.util.module_from_spec(IMAGE_SPEC)
IMAGE_SPEC.loader.exec_module(images)


class ImageManifestProtocolDoubleTest(unittest.TestCase):
    """Official-registry response protocol; no actual registry or Docker calls."""

    def fixture(self):
        locked = {'tag': images.EXPECTED_TAGS['gitea'],
                  'index_digest': 'sha256:' + '4' * 64,
                  'platform_digest': 'sha256:' + '1' * 64}
        manifest = {'digest': locked['index_digest'], 'manifests': [
            {'platform': {'os': 'linux', 'architecture': 'amd64'}, 'digest': locked['platform_digest']}]}
        return locked, manifest

    def inspect_double(self, locked, manifest):
        completed = subprocess.CompletedProcess(['docker'], 0, json.dumps(manifest), '')
        with mock.patch.object(images.subprocess, 'run', return_value=completed):
            return images.inspect(('gitea', locked))

    def test_official_tag_index_and_unique_amd64_digest_match(self):
        locked, manifest = self.fixture()
        result = self.inspect_double(locked, manifest)
        self.assertEqual(result['result'], 'PASS')
        self.assertEqual(result['observed_index_digest'], locked['index_digest'])
        self.assertEqual(result['observed_platform_digest'], locked['platform_digest'])

    def test_manifest_drift_or_missing_ambiguous_architecture_never_passes(self):
        locked, original = self.fixture()
        variants = []
        changed = copy.deepcopy(original)
        changed['digest'] = 'sha256:' + '5' * 64
        variants.append(('index drift', changed))
        changed = copy.deepcopy(original)
        changed['manifests'][0]['digest'] = 'sha256:' + '6' * 64
        variants.append(('platform drift', changed))
        changed = copy.deepcopy(original)
        changed['manifests'][0]['platform']['architecture'] = 'arm64'
        variants.append(('missing amd64', changed))
        changed = copy.deepcopy(original)
        changed['manifests'].append(copy.deepcopy(changed['manifests'][0]))
        variants.append(('duplicate amd64', changed))
        for name, manifest in variants:
            with self.subTest(name=name):
                result = self.inspect_double(locked, manifest)
                self.assertEqual(result['result'], 'FAIL')
        self.assertEqual(locked, self.fixture()[0], 'read-only inspector must preserve the input lock')

    def test_unreviewed_tag_refused_before_running_a_command(self):
        locked, _ = self.fixture()
        locked['tag'] = 'unreviewed.invalid/gitea:latest'
        with mock.patch.object(images.subprocess, 'run') as command:
            result = images.inspect(('gitea', locked))
        command.assert_not_called()
        self.assertEqual(result['result'], 'FAIL')

    def test_failed_registry_query_withholds_raw_tool_output(self):
        sentinel = 'unit-only-registry-secret-sentinel'
        locked, _ = self.fixture()
        completed = subprocess.CompletedProcess(['docker'], 1, sentinel, sentinel)
        with mock.patch.object(images.subprocess, 'run', return_value=completed):
            result = images.inspect(('gitea', locked))
        self.assertEqual(result['result'], 'FAIL')
        self.assertNotIn(sentinel, json.dumps(result))


PROXY_SPEC = importlib.util.spec_from_file_location('b02_proxy', Path(__file__).with_name('check_proxy.py'))
proxy = importlib.util.module_from_spec(PROXY_SPEC)
PROXY_SPEC.loader.exec_module(proxy)


class NativeToolInstallUnitTest(unittest.TestCase):
    """Tiny synthetic tar archives only; downloaded files are never executed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='b02-native-unit-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / '.local').mkdir(mode=0o700)
        root_patch = mock.patch.object(proxy, 'ROOT', self.root)
        root_patch.start()
        self.addCleanup(root_patch.stop)
        self.binary = b'unit-only synthetic native binary; never execute'
        self.tool = self.root / '.local/tools/caddy'

    def archive(self, *, nonregular=False):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w:gz') as bundle:
            member = tarfile.TarInfo('caddy')
            if nonregular:
                member.type = tarfile.SYMTYPE
                member.linkname = '/outside-target'
                bundle.addfile(member)
            else:
                member.size = len(self.binary)
                bundle.addfile(member, io.BytesIO(self.binary))
        return buffer.getvalue()

    def lock(self, archive):
        return {'asset_url': 'https://github.com/caddyserver/caddy/releases/download/v2.11.9/caddy_2.11.9_linux_amd64.tar.gz',
                'archive_sha512': hashlib.sha512(archive).hexdigest(),
                'binary_sha256': hashlib.sha256(self.binary).hexdigest()}

    def test_wrong_archive_digest_refuses_without_writing_executable(self):
        archive = self.archive()
        lock = self.lock(archive)
        lock['archive_sha512'] = '0' * 128
        with mock.patch.object(proxy.urllib.request, 'urlopen', return_value=io.BytesIO(archive)):
            with self.assertRaises(RuntimeError):
                proxy.install_tool(lock)
        self.assertFalse(self.tool.exists())

    def test_wrong_extracted_binary_digest_refuses_without_writing_executable(self):
        archive = self.archive()
        lock = self.lock(archive)
        lock['binary_sha256'] = '0' * 64
        with mock.patch.object(proxy.urllib.request, 'urlopen', return_value=io.BytesIO(archive)):
            with self.assertRaises(RuntimeError):
                proxy.install_tool(lock)
        self.assertFalse(self.tool.exists())

    def test_archive_symlink_member_is_never_extracted(self):
        archive = self.archive(nonregular=True)
        with mock.patch.object(proxy.urllib.request, 'urlopen', return_value=io.BytesIO(archive)):
            with self.assertRaises(RuntimeError):
                proxy.install_tool(self.lock(archive))
        self.assertFalse(self.tool.exists())

    def test_symlink_tool_target_is_refused_before_download_and_preserves_original(self):
        outside = self.root / 'outside'
        outside.write_bytes(self.binary)
        self.tool.parent.mkdir(mode=0o700)
        self.tool.symlink_to(outside)
        with mock.patch.object(proxy.urllib.request, 'urlopen') as download:
            with self.assertRaises(RuntimeError):
                proxy.install_tool(self.lock(self.archive()))
        download.assert_not_called()
        self.assertEqual(outside.read_bytes(), self.binary)
        self.assertTrue(self.tool.is_symlink())

    def test_symlink_tool_directory_is_refused_before_download(self):
        outside = self.root / 'outside-directory'
        outside.mkdir()
        self.tool.parent.symlink_to(outside, target_is_directory=True)
        with mock.patch.object(proxy.urllib.request, 'urlopen') as download:
            with self.assertRaises(RuntimeError):
                proxy.install_tool(self.lock(self.archive()))
        download.assert_not_called()
        self.assertEqual(list(outside.iterdir()), [])

    def test_matching_existing_binary_is_idempotent_without_network(self):
        self.tool.parent.mkdir(mode=0o700)
        self.tool.write_bytes(self.binary)
        self.tool.chmod(0o700)
        before = self.tool.stat().st_mtime_ns
        with mock.patch.object(proxy.urllib.request, 'urlopen') as download:
            proxy.install_tool(self.lock(self.archive()))
        download.assert_not_called()
        self.assertEqual(self.tool.read_bytes(), self.binary)
        self.assertEqual(self.tool.stat().st_mtime_ns, before)

    def test_matching_archive_installs_only_regular_binary_with_private_mode(self):
        archive = self.archive()
        with mock.patch.object(proxy.urllib.request, 'urlopen', return_value=io.BytesIO(archive)):
            proxy.install_tool(self.lock(archive))
        self.assertEqual(self.tool.read_bytes(), self.binary)
        self.assertEqual(stat.S_IMODE(self.tool.stat().st_mode), 0o700)
        self.assertEqual([p.name for p in self.tool.parent.iterdir()], ['caddy'])


if __name__ == '__main__':
    unittest.main()
