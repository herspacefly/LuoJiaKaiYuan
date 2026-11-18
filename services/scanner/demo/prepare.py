"""Package only committed scanner code and the fixed reviewed D03 data.

No Docker/tool execution here. SCA intelligence is a labelled synthetic test
projection; its dates use a fixed simulation clock, never claim upstream freshness.
"""
import argparse
import base64
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import shutil
import stat
import os
import subprocess
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / 'services/scanner'))
from luojia_scanner.objects import oid_for
from luojia_scanner.supply.common import digest, sha
from luojia_scanner.supply.input import packet, tree
from luojia_scanner.supply.dependencies import Inventory, PYPI, NPM, Dependency, delta, inventory
from luojia_scanner.supply.intelligence import ORIGINS, snapshot, match
from luojia_scanner.supply.sast import profile, targets

FIXED_CLOCK = '2026-11-08T00:00:00+00:00'


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True) + '\n').encode()


def source_files():
    names = ['infra/scanner/worker.py', 'infra/runner/lifecycle.py', 'infra/runner/admission.py', 'infra/runner/manage.py',
             'infra/runner/probe.py', 'infra/runner/isolation-policy.json', 'infra/runner/base-image.lock.json',
             'infra/runner/admission-policy.json', 'tests/fixtures/luojia_safe/generate.py',
             'tests/fixtures/luojia_safe/expected-manifest.json', 'docs/acceptance/evidence/T-D01/fixtures.json',
             'tests/fixtures/luojia_safe/native-rule-shapes.json',
             'services/scanner/requirements-supply-musl.lock']
    names += [str(p.relative_to(ROOT)) for parent in (HERE, ROOT / 'services/scanner/luojia_scanner')
              for p in parent.rglob('*') if p.is_file() and '.local' not in p.parts and '__pycache__' not in p.parts]
    return {n: sha((ROOT / n).read_bytes()) for n in sorted(set(names))}


def fixed_packets():
    spec = importlib.util.spec_from_file_location('d05_fixed_d03', ROOT / 'tests/fixtures/luojia_safe/generate.py')
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    values, expected = {}, {}
    empty = {'tree_oid': oid_for('tree', b''), 'files': [], 'declarations': {}}
    with tempfile.TemporaryDirectory(prefix='luojia-d05-d03-') as folder:
        dest = Path(folder) / 'fixtures'
        manifest = mod.generate(dest)
        if manifest != json.loads((ROOT / 'tests/fixtures/luojia_safe/expected-manifest.json').read_bytes()):
            raise ValueError('D03_MANIFEST_DRIFT')
        selected = [c for c in manifest['cases'] if c['category'] in ('sast', 'sca', 'path_probe')]
        for case in selected:
            files, declarations = [], {}
            for name, metadata in case['files'].items():
                oid = metadata['blob_oid']
                raw = zlib.decompress((dest / 'fixtures.git/objects' / oid[:2] / oid[2:]).read_bytes()).split(b'\0', 1)[1]
                if oid_for('commit' if metadata['mode'] == '160000' else 'blob', raw) != oid: raise ValueError('D03_BLOB_DRIFT')
                files.append({'path': name, 'mode': metadata['mode'], 'oid': oid, 'data': base64.b64encode(raw).decode()})
                if name in ('requirements.txt', 'package-lock.json'):
                    declarations[name] = {'complete': True, 'source': PYPI if name == 'requirements.txt' else NPM,
                        'environment': 'D03 fixed synthetic complete inventory', 'manifest_sha256': sha(raw),
                        'direct': [] if case['id'] == 'LJ-SCA-MALWARE-negative' else ['luojia-wrapper'] if case['id'] == 'sca-npm-v2-transitive' else ['luojia-fixture']}
            candidate = {'tree_oid': case['tree_oid'], 'files': files, 'declarations': declarations}
            value = {'version': 'd05-input-v1', 'binding': {'instance_id': 'd05-fixed-demo', 'repository_id': 1,
                'pr_number': None, 'head_sha': case['commit_sha'], 'base_sha': None,
                'candidate_tree_oid': case['tree_oid'], 'policy_digest': profile()[1]},
                'base': empty, 'head': candidate, 'candidate': candidate, 'reason': 'initial'}
            snaps = synthetic()
            key = case['id'].lower()
            values[key] = {'version': 'd05-fixed-packet-v1', 'value': value, 'snapshots': snaps,
                           'pins': {k: digest(v) for k, v in snaps.items()}, 'test_clock': FIXED_CLOCK}
            error = {'unsupported-language': 'UNSUPPORTED_LANGUAGE', 'path-and-hook-probes': 'UNSUPPORTED_MODE',
                     'sca-range': 'UNSUPPORTED_DEPENDENCY', 'sca-remote-include': 'UNSUPPORTED_DEPENDENCY',
                     'sca-npm-private-source': 'UNSUPPORTED_SOURCE', 'sca-npm-missing-source': 'UNSUPPORTED_SOURCE',
                     'sca-npm-unsupported-v1': 'UNSUPPORTED_LOCKFILE'}.get(case['id'])
            expected[key] = {'source_case_id': case['id'], 'source_commit': case['commit_sha'],
                'tree_oid': case['tree_oid'], 'rule_id': case.get('rule_id'), 'error_code': error,
                'positive': case.get('polarity') == 'positive' or case['id'] in ('sca-npm-v2-transitive', 'sca-normalized-name'),
                'category': case['category'], 'input_digest': digest(value), 'operation': 'scan', 'mode': 'initial'}
    for key, fixed in values.items():
        value=fixed['value']; deps=[]
        if key in ('lj-sca-vuln-positive','sca-normalized-name'):
            deps=[Dependency('PyPI','luojia-fixture','1.0.0',PYPI)]
        elif key=='lj-sca-vuln-negative':deps=[Dependency('PyPI','luojia-fixture','1.0.1',PYPI)]
        elif key=='lj-sca-malware-positive':deps=[Dependency('npm','luojia-fixture','1.0.0',NPM)]
        elif key=='sca-npm-fixed':deps=[Dependency('npm','luojia-fixture','1.0.1',NPM)]
        elif key=='sca-npm-v2-transitive':deps=[Dependency('npm','luojia-fixture','1.0.0',NPM),Dependency('npm','luojia-wrapper','1.0.0',NPM)]
        nodes=[d.as_dict()|{'key':d.key} for d in sorted(deps)]
        files=[{'path_digest':sha(f['path'].encode()),'oid':f['oid'],
                'lines':max(1,len(base64.b64decode(f['data']).splitlines()))} for f in value['candidate']['files']]
        expected[key]['report_expectation']={
            'binding_digest':digest(value['binding']),'input_digest':digest(value),'profile_digest':profile()[1],
            'intelligence_evaluated_at':FIXED_CLOCK,'files':files,
            'sast_paths':sorted(sha(f['path'].encode()) for f in value['candidate']['files'] if Path(f['path']).suffix in ('.py','.js','.jsx','.ts','.tsx')),
            'snapshots':{k:{'kind':k,'digest':fixed['pins'][k],'source_checked_at':v['source_checked_at'],
                           'expires_at':v['expires_at'],'status':'test_double'} for k,v in fixed['snapshots'].items()},
            'advisory_ids':['LJ-TEST-VULN-0001','LJ-TEST-MAL-0001'],
            'dependency_keys':[d.key for d in deps],
            'dependencies':{'base':[],'head':nodes,'candidate':nodes}}
    for key, fixed in values.items():
        e=expected[key]['report_expectation']; value=fixed['value']
        nodes=e['dependencies']['candidate']; dep_objs=[Dependency(d['ecosystem'],d['name'],d['version'],d['source']) for d in nodes]
        e['supply_findings']={}
        for kind, check in [('vulnerability','sca'),('malicious_package','malicious_package')]:
            snap=snapshot(fixed['snapshots'][kind],kind,trusted_pin=fixed['pins'][kind],test_mode=True,
                          now=datetime.fromisoformat(FIXED_CLOCK))
            findings=match(Inventory(tuple(dep_objs),(),(),()),snap)
            e['supply_findings'][check]={'base':[],'head':findings,'candidate':findings}
        manifests=[]; locations=[]; edges=[]
        for file in value['candidate']['files']:
            if file['path'] not in ('requirements.txt','package-lock.json'):continue
            py=file['path']=='requirements.txt'; prefix=file['path']+':'
            manifests.append({'path_digest':sha(file['path'].encode()),'oid':file['oid'],
                'sha256':sha(base64.b64decode(file['data'])),
                'graph':'flat_inventory_direct_edges_only' if py else 'resolved_locations'})
            for d in nodes:
                location=d['name'] if py else 'node_modules/'+d['name']
                locations.append([prefix+location,d['key']])
            if py:
                if nodes:edges.append([prefix+'$root',prefix+'luojia-fixture','direct'])
            elif key=='sca-npm-v2-transitive':
                edges += [[prefix+'$root',prefix+'node_modules/luojia-wrapper','dependencies'],
                          [prefix+'node_modules/luojia-wrapper',prefix+'node_modules/luojia-fixture','dependencies']]
            elif nodes:edges.append([prefix+'$root',prefix+'node_modules/luojia-fixture','dependencies'])
        empty_inv={'nodes':[],'locations':[],'edges':[],'manifests':[]}
        candidate_inv={'nodes':nodes,'locations':sorted(locations),'edges':sorted(edges),'manifests':manifests}
        e['inventory']={'base':empty_inv,'head':candidate_inv,'candidate':candidate_inv}
        e['dependency_review']={scope:{'added':sorted(e['dependency_keys']),'removed':[],'retained':[]} for scope in ('head','candidate')}
    return values, expected


def synthetic():
    now = datetime.fromisoformat(FIXED_CLOCK)
    # Coverage includes known fixed comparison versions; not an upstream mirror.
    all_deps = {}
    for eco, source in [('PyPI', PYPI), ('npm', NPM)]:
        for name, v in [('luojia-fixture', '1.0.0'), ('luojia-fixture', '1.0.1')] + ([('luojia-wrapper', '1.0.0')] if eco == 'npm' else []):
            dep = Dependency(eco, name, v, source).as_dict()
            all_deps[digest(dep)] = dep
    out = {}
    for kind, eco, source in (('vulnerability', 'PyPI', PYPI), ('malicious_package', 'npm', NPM)):
        out[kind] = {'version': 'd05-intelligence-v1', 'kind': kind, 'data_class': 'SYNTHETIC_TEST_DOUBLE',
            'origin': ORIGINS[kind], 'revision': 'D03-artificial-records-NOT-OFFICIAL',
            'source_modified_at': now.isoformat(), 'source_checked_at': now.isoformat(), 'fetched_at': now.isoformat(),
            'expires_at': (now + timedelta(hours=48)).isoformat(), 'coverage': list(all_deps.values()),
            'records': [{'id': 'LJ-TEST-VULN-0001' if kind == 'vulnerability' else 'LJ-TEST-MAL-0001',
                'ecosystem': eco, 'name': 'luojia-fixture', 'source': source, 'versions': ['1.0.0'], 'withdrawn': False,
                'classification': 'vulnerability' if kind == 'vulnerability' else 'malicious',
                'severity': [{'type': 'CVSS_V3', 'vector': 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H',
                              'source': 'https://example.invalid/D03-SYNTHETIC'}] if kind == 'vulnerability' else [],
                'raw_digest': sha((ROOT / 'docs/acceptance/evidence/T-D01/fixtures.json').read_bytes())}]}
    return out


def assigned_packet(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('UNPROTECTED_ASSIGNED_PACKET')
    fixed = json.loads(path.read_bytes())
    if set(fixed) != {'value', 'snapshots', 'pins'} or set(fixed['snapshots']) != set(ORIGINS) or set(fixed['pins']) != set(ORIGINS):
        raise ValueError('INVALID_ASSIGNED_PACKET')
    lock, profile_digest = profile()
    if lock['state'] != 'APPROVED':
        raise ValueError('PROFILE_NOT_APPROVED')
    value = fixed['value']
    trees = packet(value)
    if value['binding']['pr_number'] is None or value['binding']['base_sha'] is None:
        raise ValueError('PRIVATE_ASSIGNMENT_REQUIRED')
    now = datetime.now(timezone.utc)
    snapshots = {kind: snapshot(fixed['snapshots'][kind], kind, trusted_pin=fixed['pins'][kind],
                                source_verified=True, now=now) for kind in ORIGINS}
    inventories = {scope: inventory(files, value[scope]['declarations']) for scope, files in trees.items()}
    selected = targets(trees['candidate'])
    findings = {
        check: {scope: match(items, snapshots[kind]) for scope, items in inventories.items()}
        for kind, check in [('vulnerability', 'sca'), ('malicious_package', 'malicious_package')]
    }
    return fixed, {
        'category': 'assigned', 'mode': 'candidate', 'report_expectation': {
            'binding_digest': digest(value['binding']),
            'input_digest': digest(value),
            'profile_digest': profile_digest,
            'files': [{'path_digest': f.path_digest, 'oid': f.oid, 'lines': max(1, len(f.body.splitlines()))}
                      for f in trees['candidate']],
            'sast_paths': sorted(f.path_digest for f in selected.values()),
            'snapshots': {kind: item.summary() for kind, item in snapshots.items()},
            'advisory_ids': sorted({row['rule_id'] for checks in findings.values()
                                    for rows in checks.values() for row in rows}),
            'dependency_keys': sorted({node.key for item in inventories.values() for node in item.nodes}),
            'supply_findings': findings,
            'inventory': {scope: item.as_dict() for scope, item in inventories.items()},
            'dependency_review': delta(inventories['base'], inventories['head'], inventories['candidate']),
        },
    }


def prepare(destination, source_commit, *, require_committed=True, wheels=None, assignment=None):
    destination = Path(destination)
    if destination.exists(): raise ValueError('DESTINATION_EXISTS')
    sources = source_files()
    if require_committed:
        for name, expected in sources.items():
            raw = subprocess.check_output(['git', 'show', source_commit + ':' + name], cwd=ROOT)
            if sha(raw) != expected: raise ValueError('UNCOMMITTED_SOURCE')
    if assignment is None:
        packets, expected = fixed_packets()
    else:
        fixed, case = assigned_packet(assignment)
        packets, expected = {'c08-assigned': fixed}, {'c08-assigned': case}
    destination.mkdir(mode=0o700)
    for relative in ('luojia_scanner', 'packets', 'wheels'): (destination / relative).mkdir()
    for file in (ROOT / 'services/scanner/luojia_scanner').rglob('*'):
        if file.is_file() and '__pycache__' not in file.parts:
            target = destination / 'luojia_scanner' / file.relative_to(ROOT / 'services/scanner/luojia_scanner')
            target.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(file, target)
    for name in ('worker.py', 'Dockerfile', 'installed_manifest.py'):
        shutil.copyfile(HERE / name, destination / name)
    shutil.copyfile(ROOT / 'infra/scanner/worker.py', destination / 'd08_isolation.py')
    shutil.copyfile(ROOT / 'services/scanner/requirements-supply-musl.lock', destination / 'requirements.lock')
    for key, value in packets.items(): (destination / 'packets' / (key + '.json')).write_bytes(encoded(value))
    for wheel in Path(wheels or ROOT / 'services/scanner/.local/musl-wheels').glob('*.whl'):
        shutil.copyfile(wheel, destination / 'wheels' / wheel.name)
    files = {str(p.relative_to(destination)): sha(p.read_bytes()) for p in destination.rglob('*') if p.is_file()}
    manifest = {'version': 'd05-fixed-bundle-v1', 'source_commit': source_commit, 'source_files': sources,
                'files': files, 'cases': expected, 'profile_digest': profile()[1],
                'intelligence_class': 'SYNTHETIC_TEST_DOUBLE', 'profile_approved': False,
                'clock_semantics': 'fixed simulation clock for test intelligence; real wall clock in report'}
    if assignment is not None:
        manifest.update(intelligence_class='OFFICIAL_EXACT_PROJECTION', profile_approved=True,
                        clock_semantics='real wall clock')
    (destination / 'manifest.json').write_bytes(encoded(manifest))
    return manifest


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('destination'); p.add_argument('--source-commit', required=True)
    p.add_argument('--assignment', type=Path)
    args = p.parse_args(); prepare(args.destination, args.source_commit, assignment=args.assignment)
