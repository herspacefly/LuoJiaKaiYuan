#!/usr/bin/env python3
"""Collect pinned-image dependency/license evidence without builds or repository scanners."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tarfile
import urllib.request
import urllib.error
import zipfile

import manage


def sha(data):
    return hashlib.sha256(data).hexdigest()


def apk_packages(text):
    packages = []
    for block in text.strip().split('\n\n'):
        fields = dict(line.split(':', 1) for line in block.splitlines() if ':' in line)
        if 'P' in fields:
            packages.append({'name': fields['P'], 'version': fields['V'], 'architecture': fields.get('A'),
                             'license_declared': fields.get('L', 'NOASSERTION'), 'origin': fields.get('o'),
                             'source_commit': fields.get('c')})
    return packages


def deb_packages(text):
    packages = []
    for block in text.strip().split('\n\n'):
        fields = dict(line.split(': ', 1) for line in block.splitlines() if ': ' in line and not line.startswith(' '))
        if fields.get('Status') == 'install ok installed':
            packages.append({'name': fields['Package'], 'version': fields['Version'],
                             'architecture': fields.get('Architecture'), 'source': fields.get('Source'),
                             'license_declared': 'NOASSERTION'})
    return packages


def module_identity(dep):
    effective = dep.get('Replace') or dep
    path, version = effective.get('Path', ''), effective.get('Version', '')
    if (not re.fullmatch(r'[A-Za-z0-9._~/-]+', path) or not path or path.startswith(('/', '.'))
            or '..' in path.split('/') or not re.fullmatch(r'v[0-9][A-Za-z0-9.+-]*', version)):
        raise manage.Refused('unsupported or local Go module identity; never execute it or fetch arbitrary URLs')
    return path, version


def embedded_notices(text):
    chunks = re.split(r'^-{20,}\n([^\n]+)\n-{20,}\n', text, flags=re.MULTILINE)
    return {chunks[i]: chunks[i + 1] for i in range(1, len(chunks) - 1, 2)}


def require_module_sum(dep, downloaded):
    effective = dep.get('Replace') or dep
    expected = effective.get('Sum')
    if not expected or downloaded.get('Sum') != expected:
        raise manage.Refused('downloaded module checksum is not bound to binary build metadata')


def verify_bytes(data, digest):
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', digest) or 'sha256:' + sha(data) != digest:
        raise manage.Refused('registry material digest mismatch')
    return json.loads(data)


def index_reference(image):
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', image.get('index_digest', '')):
        raise manage.Refused('pinned index digest required for attached attestation discovery')
    return image['repository'] + '@' + image['index_digest']


def verify_subject(statement, platform_digest):
    subjects = statement.get('subject', [])
    if (statement.get('predicateType') != 'https://spdx.dev/Document'
            or not any(s.get('digest', {}).get('sha256') == platform_digest.removeprefix('sha256:') for s in subjects)):
        raise manage.Refused('SBOM statement does not bind the locked platform image')
    return statement['predicate']


class Registry:
    """Read-only, anonymous official registry access. Tokens never leave memory."""
    def __init__(self, service):
        if service not in ('postgres', 'caddy', 'gitea'):
            raise manage.Refused('unapproved registry repository')
        self.host = 'https://docker.gitea.com' if service == 'gitea' else 'https://registry-1.docker.io'
        self.repo = 'gitea' if service == 'gitea' else 'library/' + service
        self.headers = {'Accept': 'application/vnd.oci.image.index.v1+json,application/vnd.oci.image.manifest.v1+json,application/vnd.docker.distribution.manifest.v2+json'}
        if service != 'gitea':
            token_url = 'https://auth.docker.io/token?service=registry.docker.io&scope=repository:' + self.repo + ':pull'
            with urllib.request.urlopen(token_url, timeout=25) as response:
                token = json.loads(response.read(65536))['token']
            self.headers['Authorization'] = 'Bearer ' + token

    def get(self, route):
        request = urllib.request.Request(self.host + '/v2/' + self.repo + '/' + route, headers=self.headers)
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read(16 * 1024**2 + 1)
        if len(data) > 16 * 1024**2:
            raise manage.Refused('registry metadata exceeds 16MiB bound')
        return data


def publisher_materials(service, image, work):
    registry = Registry(service)
    summary = {'signature_verification': 'BLOCKED', 'signature_discovery': [], 'bound_sboms': [], 'bound_provenance': []}
    for digest in (image['index_digest'], image['platform_digest']):
        for route in ('referrers/' + digest, 'manifests/' + digest.replace(':', '-') + '.sig'):
            record = {'route': route}
            try:
                data = registry.get(route)
                payload = json.loads(data)
                record.update(status='AVAILABLE', sha256=sha(data),
                              artifact_types=sorted({m.get('artifactType', 'unspecified') for m in payload.get('manifests', [])}))
                (work / (service + '-discovery-' + sha(route.encode())[:12] + '.json')).write_bytes(data)
            except urllib.error.HTTPError as error:
                record.update(status='NOT_FOUND' if error.code == 404 else 'QUERY_FAILED', http_status=error.code)
            summary['signature_discovery'].append(record)
    if service == 'gitea':
        # This registry rejects anonymous HTTP API queries from this client.
        # Buildx metadata above remains useful, but cannot prove signature absence.
        return summary
    index = verify_bytes(registry.get('manifests/' + image['index_digest']), image['index_digest'])
    for descriptor in index.get('manifests', []):
        annotations = descriptor.get('annotations', {})
        if annotations.get('vnd.docker.reference.digest') != image['platform_digest']:
            continue
        manifest = verify_bytes(registry.get('manifests/' + descriptor['digest']), descriptor['digest'])
        for layer in manifest.get('layers', []):
            predicate_type = layer.get('annotations', {}).get('in-toto.io/predicate-type')
            if predicate_type not in ('https://spdx.dev/Document', 'https://slsa.dev/provenance/v0.2', 'https://slsa.dev/provenance/v1'):
                continue
            data = registry.get('blobs/' + layer['digest'])
            statement = verify_bytes(data, layer['digest'])
            if predicate_type != 'https://spdx.dev/Document':
                if statement.get('predicateType') != predicate_type or not any(
                        s.get('digest', {}).get('sha256') == image['platform_digest'].removeprefix('sha256:')
                        for s in statement.get('subject', [])):
                    raise manage.Refused('provenance statement does not bind locked platform image')
                (work / (service + '-bound-provenance.statement.json')).write_bytes(data)
                summary['bound_provenance'].append({'attestation_manifest_digest': descriptor['digest'],
                    'statement_digest': layer['digest'], 'subject_matches_locked_platform': True,
                    'predicate_type': predicate_type, 'publisher_signature_verified': False})
                continue
            spdx = verify_subject(statement, image['platform_digest'])
            (work / (service + '-bound-sbom.statement.json')).write_bytes(data)
            summary['bound_sboms'].append({'attestation_manifest_digest': descriptor['digest'],
                'statement_digest': layer['digest'], 'subject_matches_locked_platform': True,
                'spdx_version': spdx.get('spdxVersion'), 'data_license': spdx.get('dataLicense'),
                'packages': [{'name': p.get('name'), 'version': p.get('versionInfo'),
                              'license_declared': p.get('licenseDeclared', 'NOASSERTION'),
                              'license_concluded': p.get('licenseConcluded', 'NOASSERTION')}
                             for p in spdx.get('packages', [])],
                'publisher_signature_verified': False})
    return summary


def install_go(work, install):
    lock = json.loads((manage.ROOT / 'tools.lock.json').read_text())['go_metadata']
    tool = manage.LOCAL / 'tools/go/bin/go'
    if (manage.LOCAL / 'tools').is_symlink() or (manage.LOCAL / 'tools/go').is_symlink():
        raise manage.Refused('Go tool directory cannot be a symlink')
    if not tool.exists() and install:
        url = 'https://go.dev/dl/go1.27.3.linux-amd64.tar.gz'
        if lock['asset_url'] != url or (manage.LOCAL / 'tools/go').exists():
            raise manage.Refused('unreviewed or partial Go tool installation; preserve it for inspection')
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read(80 * 1024**2 + 1)
        if len(data) > 80 * 1024**2 or sha(data) != lock['archive_sha256']:
            raise manage.Refused('Go tool archive checksum/size mismatch')
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
            if sum(member.size for member in archive.getmembers()) > 600 * 1024**2:
                raise manage.Refused('Go tool archive exceeds extracted size bound')
            archive.extractall(manage.LOCAL / 'tools', filter='data')
    if tool.is_symlink() or not tool.is_file() or sha(tool.read_bytes()) != lock['binary_sha256']:
        raise manage.Refused('install the pinned Go metadata tool; binary hash mismatch or missing')
    env = dict(os.environ, GOENV='off', GOTOOLCHAIN='local', GOWORK='off',
               GOPROXY='https://proxy.golang.org', GOSUMDB='sum.golang.org', GONOSUMDB='', GOPRIVATE='',
               GONOPROXY='', GOINSECURE='', GOFLAGS='', GOAUTH='off', GOVCS='*:off',
               GOMODCACHE=str(work / 'go-modules'), GOPATH=str(work / 'gopath'), GOCACHE=str(work / 'go-cache'),
               GOMAXPROCS='2')
    return tool, env


def collect(report_file, install):
    manage.check()
    manage.require_engine()
    work = manage.LOCAL / 'supply-chain'
    if work.exists() or work.is_symlink():
        manage.secure_path(work, True)
    else:
        work.mkdir(mode=0o700)
    tool, env = install_go(work, install)
    report = {'kind': 'pinned_image_dependency_materials', 'checked_at': datetime.now(timezone.utc).isoformat(),
              'collection_result': 'PASS', 'acceptance_result': 'BLOCKED', 'images': {}, 'unresolved': [],
              'limits': ['No repository scripts/builds/install hooks/scanner jobs executed',
                         'Public Go module download validates sum.golang.org and the binary recorded h1 checksum',
                         'Component/license material inventory is not a vulnerability or legal compliance verdict',
                         'Unsigned metadata is not publisher signature verification; final independent review pending']}
    all_modules = {}
    go_components = {}
    notices = {}
    for service, image in manage.load_lock()['images'].items():
        row = {'ref': manage.image_refs(manage.load_lock())[service], 'components': [], 'material_files': []}
        package_path = '/var/lib/dpkg/status' if service == 'postgres' else '/lib/apk/db/installed'
        package_data = manage.compose(['exec', '-T', service, 'cat', package_path])
        if package_data.returncode:
            raise manage.Refused('cannot read fixed vendor package metadata: ' + service)
        (work / (service + '-packages.txt')).write_text(package_data.stdout)
        packages = deb_packages(package_data.stdout) if service == 'postgres' else apk_packages(package_data.stdout)
        for package in packages:
            package['ecosystem'] = 'deb' if service == 'postgres' else 'apk'
        row['components'].extend(packages)
        row['material_files'].append({'path': package_path, 'sha256': sha(package_data.stdout.encode())})
        if service in ('gitea', 'caddy'):
            binary_path = '/app/gitea/gitea' if service == 'gitea' else '/usr/bin/caddy'
            binary = work / (service + '-elf')
            result = manage.compose(['cp', service + ':' + binary_path, str(binary)])
            if result.returncode:
                raise manage.Refused('cannot copy vendor binary metadata target')
            result = manage.run([str(tool), 'version', '-m', '-json', str(binary)], env=env)
            if result.returncode:
                raise manage.Refused('Go build metadata unavailable')
            build = json.loads(result.stdout)
            (work / (service + '-build.json')).write_text(result.stdout)
            row['binary_sha256'] = sha(binary.read_bytes())
            row['go_version'], row['go_main'], row['go_settings'] = build['GoVersion'], build['Main'], build['Settings']
            go_components[service] = build.get('Deps', [])
            for dep in go_components[service]:
                key = module_identity(dep)
                all_modules.setdefault(key, dep)
        # Buildx reads only public attestation metadata, never starts a scanner.
        for field in ('SBOM', 'Provenance'):
            index_ref = index_reference(image)
            result = manage.run(['docker', 'buildx', 'imagetools', 'inspect', index_ref, '--format', '{{json .' + field + '}}'])
            if result.returncode:
                row[field.lower() + '_query'] = 'FAILED'
            else:
                payload = json.loads(result.stdout)
                row[field.lower() + '_query'] = 'NOT_RETURNED' if not payload else 'AVAILABLE_UNVERIFIED'
                (work / (service + '-' + field.lower() + '.json')).write_text(result.stdout)
        try:
            row['publisher_materials'] = publisher_materials(service, image, work)
            # Preserve failed Buildx observations. Digest-verified raw Registry
            # material can complete collection, never signature acceptance.
            for field, material in (('sbom', 'bound_sboms'), ('provenance', 'bound_provenance')):
                if row[field + '_query'] == 'FAILED':
                    if row['publisher_materials'].get(material):
                        row[field + '_fallback'] = 'DIGEST_AND_SUBJECT_VERIFIED_REGISTRY_MATERIAL'
                    else:
                        report['collection_result'] = 'FAIL'
        except (urllib.error.URLError, OSError, ValueError, KeyError, manage.Refused) as error:
            row['publisher_materials'] = {'result': 'FAIL', 'reason': str(error) if isinstance(error, manage.Refused) else type(error).__name__}
            report['collection_result'] = 'FAIL'
        report['images'][service] = row
    result = manage.compose(['exec', '-T', 'gitea', '/usr/local/bin/gitea', 'embedded', 'view', 'public/assets/licenses.txt'])
    if result.returncode:
        raise manage.Refused('cannot read Gitea embedded third-party notices')
    (work / 'gitea-embedded-licenses.txt').write_text(result.stdout)
    notices = embedded_notices(result.stdout)
    # All Go and frontend notices come from the deployed binary itself, not a
    # different source tag. Versionless Go notice headers are matched by path.
    report['images']['gitea']['embedded_notice_sections'] = len(notices)
    for name, text in notices.items():
        if '@' in name[1:]:
            path, version = name.rsplit('@', 1)
            report['images']['gitea']['components'].append({'ecosystem': 'npm', 'name': path, 'version': version,
                'license_text_sha256': sha(text.encode()), 'license_material': 'deployed embedded licenses.txt'})

    def module_notice(item):
        (path, version), dep = item
        result = manage.run([str(tool), 'mod', 'download', '-json', path + '@' + version], env=env, timeout=120)
        record = {'name': path, 'version': version, 'ecosystem': 'golang', 'result': 'FAIL'}
        if result.returncode:
            record['reason'] = 'public module proxy/sumdb retrieval failed; no direct VCS fallback'
            return record
        downloaded = json.loads(result.stdout)
        try:
            require_module_sum(dep, downloaded)
        except manage.Refused as error:
            record['reason'] = str(error)
            return record
        archive = Path(downloaded['Zip'])
        license_files = []
        with zipfile.ZipFile(archive) as bundle:
            members = bundle.infolist()
            if len(members) > 20000:
                record['reason'] = 'module archive entry count exceeds bounded metadata processing'
                return record
            total_license_bytes = 0
            for member in members:
                relative = member.filename.removeprefix(path + '@' + version + '/')
                # Module root may contain slashes; only include LICENSE/COPYING/
                # NOTICE paths and never extract or run the downloaded source.
                if (re.match(r'(?i)^(?:[A-Z0-9._-]+[-_])?(LICENSE|COPYING|NOTICE)([._-].*)?$', Path(member.filename).name)
                        and member.file_size <= 2 * 1024**2 and not member.is_dir()):
                    content = bundle.read(member)
                    total_license_bytes += len(content)
                    if total_license_bytes > 16 * 1024**2:
                        record['reason'] = 'module notice text exceeds bounded read'
                        return record
                    license_files.append({'path': relative, 'sha256': sha(content), 'bytes': len(content)})
        if not license_files and path in notices:
            license_files.append({'path': 'gitea:embedded:public/assets/licenses.txt#' + path,
                                  'sha256': sha(notices[path].encode()), 'bytes': len(notices[path].encode()),
                                  'source': 'deployed binary notice for this linked module, not a module zip file'})
        record.update(result='PASS' if license_files else 'MISSING_LICENSE', module_sum=downloaded['Sum'],
                      license_files=license_files, license_material='sum-verified module zip in ignored local cache')
        return record

    print('Collecting public module notices:', len(all_modules), flush=True)
    with ThreadPoolExecutor(max_workers=4) as executor:
        module_records = list(executor.map(module_notice, sorted(all_modules.items())))
    records = {(r['name'], r['version']): r for r in module_records}
    for service, deps in go_components.items():
        for dep in deps:
            row = dict(records[module_identity(dep)])
            if service == 'gitea' and row['name'] in notices:
                row['embedded_license_sha256'] = sha(notices[row['name']].encode())
            report['images'][service]['components'].append(row)
    for row in module_records:
        if row['result'] != 'PASS':
            report['unresolved'].append({'component': row['name'] + '@' + row['version'], 'reason': row.get('reason', row['result'])})
    # Debian copyright data is maintained by the image packages. Parse a tar
    # stream in memory without extracting links or touching platform user data.
    result = manage.run(['docker', 'compose', '--project-name', manage.settings()['COMPOSE_PROJECT_NAME'],
        '--env-file', str(manage.LOCAL / 'platform.env'), '-f', str(manage.ROOT / 'compose.yaml'),
        'exec', '-T', 'postgres', 'sh', '-ec',
        'for f in /usr/share/doc/*/copyright; do test ! -f "$f" || { printf "%s " "$f"; sha256sum "$f"; }; done'])
    if result.returncode:
        raise manage.Refused('Debian installed copyright inventory failed')
    (work / 'postgres-copyright-hashes.txt').write_text(result.stdout)
    copyrights = {}
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) == 3:
            copyrights[Path(fields[0]).parent.name] = {'path': fields[0], 'sha256': fields[1]}
    for package in report['images']['postgres']['components']:
        package['copyright_material'] = copyrights.get(package['name'])
        if not package['copyright_material']:
            report['unresolved'].append({'component': package['name'], 'reason': 'installed Debian copyright file not found under same package name'})
    report['unresolved'].extend([
        {'scope': 'publisher_signature', 'reason': 'No image publisher identity has been cryptographically verified; see signature-investigation.json'},
        {'scope': 'completeness', 'reason': 'OS package + linked Go module + embedded frontend inventory; manually vendored files, build-time assets and per-file license obligations need independent review'},
    ])
    report['summary'] = {name: {'components': len(row['components']), 'sbom_query': row['sbom_query'],
                                'provenance_query': row['provenance_query']} for name, row in report['images'].items()}
    report['unresolved_module_notices'] = sum(row['result'] != 'PASS' for row in module_records)
    if report['unresolved_module_notices']:
        report['collection_result'] = 'FAIL'
    report['input_sha256'] = {name: sha((manage.ROOT / name).read_bytes()) for name in ('images.lock.json', 'tools.lock.json', 'collect_supply_chain.py')}
    report_file.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({'collection_result': report['collection_result'], 'acceptance_result': report['acceptance_result'],
                      'summary': report['summary'], 'unresolved_module_notices': report['unresolved_module_notices']}))
    return 0 if report['collection_result'] == 'PASS' and not report['unresolved_module_notices'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--install-go', action='store_true')
    args = parser.parse_args()
    try:
        return collect(args.report, args.install_go)
    except (manage.Refused, OSError, ValueError, KeyError, tarfile.TarError, zipfile.BadZipFile) as error:
        report = {'kind': 'pinned_image_dependency_materials', 'checked_at': datetime.now(timezone.utc).isoformat(),
                  'collection_result': 'FAIL', 'acceptance_result': 'BLOCKED',
                  'reason': str(error) if isinstance(error, manage.Refused) else type(error).__name__}
        args.report.write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps(report))
        return 1


if __name__ == '__main__':
    sys.exit(main())
