#!/usr/bin/env python3
"""Real SSH auth on a disposable Gitea/PG project; the maintenance stack stays closed."""
import argparse
import base64
import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import sys
import tempfile

import manage


def require_success(result, step):
    if result.returncode:
        raise manage.Refused(step + ' failed; raw output withheld')
    return result.stdout


def ssh_outcome(result, expected_user=None):
    output = result.stdout + result.stderr
    if expected_user is not None:
        if (result.returncode not in (0, 1) or expected_user not in output
                or 'successfully authenticated' not in output or 'does not provide shell access' not in output):
            raise manage.Refused('expected authenticated Gitea SSH greeting was not established')
    elif result.returncode != 255 or 'Permission denied (publickey)' not in output:
        raise manage.Refused('wrong-key rejection not established; connection failure is not an auth rejection')


def guard_profile(profile, folder, project, main_project):
    if (project == main_project or not re.fullmatch(r'luojia-b02-ssh-[0-9a-f]{12}', project)
            or profile.get('name') != project):
        raise manage.Refused('SSH probe cannot operate the maintenance or an unrelated project')
    if folder.is_symlink() or folder.parent.resolve() != manage.LOCAL.resolve() or not folder.name.startswith('ssh-probe-'):
        raise manage.Refused('SSH probe directory outside owned local workspace')
    manage.secure_path(folder, True)
    if set(profile['services']) != {'gitea', 'postgres'}:
        raise manage.Refused('unexpected SSH probe services')
    expected_networks = {'data': {'name': project + '_data', 'internal': True},
                         'ssh_ingress': {'name': project + '_ssh_ingress', 'internal': False}}
    if profile['networks'] != expected_networks:
        raise manage.Refused('SSH probe cannot join external or maintenance networks')
    for service, expected in {'postgres': {'data'}, 'gitea': {'data', 'ssh_ingress'}}.items():
        if set(profile['services'][service]['networks']) != expected:
            raise manage.Refused('SSH probe network membership changed')
    for name, volume in profile['volumes'].items():
        if volume != {'name': project + '_' + name}:
            raise manage.Refused('SSH probe cannot use external or shared data volumes')
    if set(profile['volumes']) != {'postgres_data', 'gitea_data', 'gitea_config'}:
        raise manage.Refused('unexpected SSH probe volume set')
    if set(profile['secrets']) != set(manage.SECRET_NAMES):
        raise manage.Refused('SSH probe secret set changed')
    for item in profile['secrets'].values():
        if Path(item['file']).parent != folder / 'secrets':
            raise manage.Refused('SSH probe must not reuse platform credentials')
    for service, config in profile['services'].items():
        if config['image'] != manage.image_refs(manage.load_lock())[service]:
            raise manage.Refused('SSH probe image drift')
        for mount in config.get('volumes', []):
            if mount['type'] == 'volume' and mount['source'] not in profile['volumes']:
                raise manage.Refused('SSH probe volume not task-owned')
            if mount['type'] == 'bind' and (not mount.get('read_only') or Path(mount['source']) not in {
                    manage.ROOT / 'postgres-init.sh', folder / 'app.ini'}):
                raise manage.Refused('SSH probe host mount not approved')
    ports = profile['services']['gitea'].get('ports', [])
    if (profile['services']['postgres'].get('ports') or len(ports) != 1
            or ports[0]['host_ip'] != '127.0.0.1' or ports[0]['target'] != 2222):
        raise manage.Refused('SSH probe may publish only loopback SSH')


def make_profile(folder, project, port):
    base = require_success(manage.compose(['config', '--format', 'json']), 'baseline config')
    model = json.loads(base)
    manage.validate_model(model, manage.image_refs(manage.load_lock()))
    profile = copy.deepcopy(model)
    profile['name'] = project
    profile['services'] = {name: profile['services'][name] for name in ('postgres', 'gitea')}
    profile['services']['gitea']['volumes'] = [mount for mount in profile['services']['gitea']['volumes']
        if mount.get('target') not in ('/var/lib/gitea/custom/templates/custom/footer.tmpl',
                                     '/var/lib/gitea/custom/public/assets/luojia-repositories.js')]
    profile['volumes'] = {name: {'name': project + '_' + name} for name in ('postgres_data', 'gitea_data', 'gitea_config')}
    profile['networks'] = {'data': {'name': project + '_data', 'internal': True},
                           'ssh_ingress': {'name': project + '_ssh_ingress', 'internal': False}}
    profile['services']['gitea']['networks'] = {'data': {}, 'ssh_ingress': {}}
    profile['services']['gitea']['ports'] = [{'host_ip': '127.0.0.1', 'published': str(port), 'target': 2222, 'protocol': 'tcp'}]
    (folder / 'secrets').mkdir(mode=0o700)
    values = {name: secrets.token_hex(32) for name in manage.SECRET_NAMES}
    values['oauth2_jwt_secret'] = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b'=').decode()
    for name, value in values.items():
        manage.private_file(folder / 'secrets' / name, value + '\n')
    for name, entry in profile['secrets'].items():
        entry['file'] = str(folder / 'secrets' / name)
        entry['name'] = project + '_' + name
    text = (manage.ROOT / 'gitea.app.ini').read_text()
    for key, value in {'__PLATFORM_HOST__': 'localhost', '__ROOT_URL__': 'http://localhost/',
                       '__GITEA_DB_PASSWORD__': values['gitea_db_password']}.items():
        text = text.replace(key, value)
    text = text.replace('DISABLE_SSH = true', 'DISABLE_SSH = false')
    text = text.replace('START_SSH_SERVER = false', 'START_SSH_SERVER = true')
    text = text.replace('SSH_PORT = 2222', f'SSH_PORT = {port}\nSSH_LISTEN_PORT = 2222\nSSH_SERVER_HOST_KEYS = /var/lib/gitea/ssh/gitea.ed25519')
    manage.private_file(folder / 'app.ini', text)
    for mount in profile['services']['gitea']['volumes']:
        if mount['type'] == 'bind' and mount['target'] == '/etc/gitea/app.ini':
            mount['source'] = str(folder / 'app.ini')
    return profile


def probe():
    manage.check()
    manage.require_engine()
    main_project = manage.settings()['COMPOSE_PROJECT_NAME']
    folder = Path(tempfile.mkdtemp(prefix='ssh-probe-', dir=manage.LOCAL))
    project = 'luojia-b02-ssh-' + secrets.token_hex(6)
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        port = listener.getsockname()[1]
    try:
        profile = make_profile(folder, project, port)
        guard_profile(profile, folder, project, main_project)
        config = folder / 'compose.json'
        manage.private_file(config, json.dumps(profile))
    except (manage.Refused, OSError, ValueError, KeyError):
        shutil.rmtree(folder)
        raise

    def compose(args, **kwargs):
        guard_profile(profile, folder, project, main_project)
        manage.secure_path(config)
        if json.loads(config.read_text()) != profile:
            raise manage.Refused('SSH probe configuration changed after creation')
        return manage.run(['docker', 'compose', '--project-name', project, '--env-file', '/dev/null', '-f', str(config), *args], **kwargs)

    report = {'kind': 'real_ssh_transport_authentication', 'checked_at': datetime.now(timezone.utc).isoformat(),
              'result': 'FAIL', 'project': project, 'checks': [], 'limits': [
                  'Disposable official Gitea/PostgreSQL stack with independent credentials/volumes',
                  'No repository created or clone/push performed; no repository code or CI/scanner executed',
                  'Maintenance SSH/login/write settings and volumes unchanged; this is transport/auth evidence only']}
    attempted_start = False
    try:
        for kind in ('container', 'network', 'volume'):
            selector = 'label=com.docker.compose.project=' + project if kind == 'container' else 'name=' + project
            args = ['docker', kind, 'ls', '-q', '--filter', selector]
            if kind == 'container':
                args.insert(3, '--all')
            if require_success(manage.run(args), 'fresh probe project inspection').strip():
                raise manage.Refused('probe project already exists; existing resources preserved')
        attempted_start = True
        require_success(compose(['up', '-d', '--wait', '--wait-timeout', '180'], timeout=240), 'SSH probe startup')
        user_cli = ['exec', '-T', 'gitea', '/usr/local/bin/gitea', '-c', '/etc/gitea/app.ini', 'admin', 'user']
        require_success(compose(user_cli + ['create', '--username', 'b02-ssh-probe', '--email', 'ssh-probe@example.invalid',
                          '--random-password', '--random-password-length', '40', '--must-change-password=false', '--restricted']), 'probe account creation')
        token = require_success(compose(user_cli + ['generate-access-token', '--username', 'b02-ssh-probe',
                                '--token-name', 'b02-own-ssh-key', '--scopes', 'write:user', '--raw']), 'probe key-registration token').strip()
        if not re.fullmatch(r'[A-Za-z0-9_-]{20,128}', token):
            raise manage.Refused('unexpected probe token format; value withheld')
        key = folder / 'id_ed25519'
        wrong_key = folder / 'wrong_ed25519'
        for target in (key, wrong_key):
            require_success(manage.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(target)]), 'ephemeral SSH key generation')
        public_key = key.with_suffix('.pub').read_text().strip()
        # Fixed internal provisioning of this disposable instance only. Token is
        # sent on stdin, never exposed in process arguments, logs or reports.
        body = json.dumps({'title': 'b02-probe-key', 'key': public_key})
        curl_config = '\n'.join(['url = "http://127.0.0.1:3000/api/v1/user/keys"', 'request = "POST"',
                                  'header = ' + json.dumps('Authorization: token ' + token),
                                  'header = "Content-Type: application/json"', 'data = ' + json.dumps(body)])
        require_success(compose(['exec', '-T', 'gitea', 'curl', '--fail', '--silent', '--show-error', '--config', '-'], input=curl_config), 'own SSH public-key registration')
        host_key = require_success(compose(['exec', '-T', 'gitea', 'cat', '/var/lib/gitea/ssh/gitea.ed25519.pub']), 'owned host-key extraction').strip()
        if not host_key.startswith('ssh-ed25519 '):
            raise manage.Refused('unexpected SSH host-key algorithm')
        known_hosts = folder / 'known_hosts'
        manage.private_file(known_hosts, f'[127.0.0.1]:{port} {host_key}\n')
        fingerprint = require_success(manage.run(['ssh-keygen', '-lf', str(known_hosts)]), 'host-key fingerprint').strip()
        common = ['ssh', '-F', '/dev/null', '-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes',
                  '-o', 'HostKeyAlgorithms=ssh-ed25519',
                  '-o', 'StrictHostKeyChecking=yes', '-o', 'GlobalKnownHostsFile=/dev/null',
                  '-o', 'UserKnownHostsFile=' + str(known_hosts), '-o', 'ConnectTimeout=8', '-p', str(port), '-T']
        ssh_outcome(manage.run(common + ['-i', str(key), 'git@127.0.0.1'], timeout=15), expected_user='b02-ssh-probe')
        report['checks'].append('own key authenticates to Gitea, with no shell access and pinned server host key')
        ssh_outcome(manage.run(common + ['-i', str(wrong_key), 'git@127.0.0.1'], timeout=15))
        report['checks'].append('unregistered key rejected by SSH public-key authentication, not a transport timeout')
        wrong_hosts = folder / 'wrong_known_hosts'
        manage.private_file(wrong_hosts, f'[127.0.0.1]:{port} {wrong_key.with_suffix(".pub").read_text().strip()}\n')
        wrong_pin = ['UserKnownHostsFile=' + str(wrong_hosts) if arg == 'UserKnownHostsFile=' + str(known_hosts) else arg for arg in common]
        result = manage.run(wrong_pin + ['-i', str(key), 'git@127.0.0.1'], timeout=15)
        if result.returncode != 255 or 'Host key verification failed' not in result.stderr:
            raise manage.Refused('changed host-key rejection not established')
        report['checks'].append('mismatched pinned server host key rejected without disabling host-key verification')
        report['host_key_fingerprint'] = fingerprint
        report['result'] = 'PASS'
    except (manage.Refused, OSError, ValueError, KeyError) as error:
        report['reason'] = str(error) if isinstance(error, manage.Refused) else type(error).__name__
    finally:
        if attempted_start:
            try:
                require_success(compose(['down', '--volumes', '--remove-orphans', '--timeout', '30'], timeout=90), 'own disposable project cleanup')
                remaining = manage.run(['docker', 'volume', 'ls', '-q', '--filter', 'label=com.docker.compose.project=' + project])
                if remaining.returncode or remaining.stdout.strip():
                    raise manage.Refused('disposable volumes remain')
                report['cleanup'] = 'PASS: only this disposable project containers/networks/volumes removed'
                shutil.rmtree(folder)
            except (manage.Refused, OSError, ValueError):
                report.update(result='FAIL', cleanup='FAIL: retained ' + str(folder))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    try:
        report = probe()
    except (manage.Refused, OSError, ValueError, KeyError, manage.configparser.Error) as error:
        report = {'kind': 'real_ssh_transport_authentication', 'result': 'FAIL',
                  'reason': str(error) if isinstance(error, manage.Refused) else type(error).__name__}
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
