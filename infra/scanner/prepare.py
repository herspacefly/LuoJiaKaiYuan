"""Create a deterministic fixed-fixture build context. Does not run Docker/tool.

Git objects come from the reviewed local D03 generator or the private C08 fixture.
The context is private, ignored and must not exist before preparation.
"""
import argparse
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'services/scanner'))
from luojia_scanner.objects import VERSION, ZERO, plan, oid_for

SOURCE_PATHS = (
    'infra/scanner/Dockerfile.secret', 'infra/scanner/controller.py',
    'infra/scanner/worker.py', 'infra/scanner/prepare.py', 'infra/scanner/demo.py', 'infra/scanner/isolation-profile.json',
    'infra/runner/lifecycle.py', 'infra/runner/admission.py', 'infra/runner/manage.py',
    'infra/runner/probe.py', 'infra/runner/isolation-policy.json',
    'infra/runner/base-image.lock.json', 'infra/runner/admission-policy.json',
    'tests/fixtures/luojia_safe/generate.py', 'tests/fixtures/luojia_safe/expected-manifest.json',
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verified_tool_bytes(binary=None):
    """Read the pinned tool without executing it; tests replace this boundary."""
    lock = json.loads((ROOT/'services/scanner/luojia_scanner/profiles/profile.lock.json').read_bytes())
    if binary is None:
        binary = ROOT/'services/scanner/.local/tools/gitleaks-8.30.1-linux-amd64'
    raw = binary.read_bytes()
    if sha(raw) != lock['tool']['binary_sha256']:
        raise ValueError('TOOL_INTEGRITY')
    return raw


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)+'\n').encode()


def source_files():
    paths = list(SOURCE_PATHS)
    paths += [str(p.relative_to(ROOT)) for p in (ROOT/'services/scanner/luojia_scanner').rglob('*')
              if p.is_file() and '__pycache__' not in p.parts]
    return {name: sha((ROOT/name).read_bytes()) for name in sorted(paths)}


def fixed_packets():
    spec = importlib.util.spec_from_file_location('d08_fixed_d03', ROOT/'tests/fixtures/luojia_safe/generate.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with tempfile.TemporaryDirectory(prefix='luojia-d08-pack-') as temp:
        directory = Path(temp)/'fixed'
        manifest = module.generate(directory)
        if manifest != json.loads((ROOT/'tests/fixtures/luojia_safe/expected-manifest.json').read_bytes()):
            raise ValueError('D03_MANIFEST_DRIFT')
        objects = {}
        for oid, row in manifest['objects'].items():
            if row['bytes'] > 1024*1024:
                continue  # The large-blob cases are not inputs of this small demo profile.
            raw = zlib.decompress((directory/'fixtures.git/objects'/oid[:2]/oid[2:]).read_bytes())
            _, body = raw.split(b'\0',1)
            if sha(body) != row['sha256'] or oid_for(row['type'],body) != oid:
                raise ValueError('D03_OBJECT_DRIFT')
            objects[oid] = {'type':row['type'], 'data':base64.b64encode(body).decode()}
    packets, expectations = {}, {}

    def packet(name, refs, updates=(), mode='initial', expect='pass', rule=None):
        snapshot = {'version':VERSION,'instance_id':'d08-fixed-demo','repository_id':'d03-v1_1',
                    'refs':refs,'objects':objects}
        scope = plan(snapshot, updates, mode)
        # Supply exactly the selected closure, not unrelated objects. Old refs
        # remain authoritative metadata; incremental scans don't dereference them.
        snapshot = dict(snapshot, objects={o:objects[o] for o in scope.covered_objects})
        scope = plan(snapshot, updates, mode)
        value = {'version':'d08-fixed-packet-v1','snapshot':snapshot,
                 'updates':list(updates),'mode':mode}
        packets[name] = value
        expectations[name] = {'verdict':expect,'rule_id':rule,
                              'binding_digest':scope.binding_digest,'snapshot_digest':scope.snapshot_digest,'updates_digest':scope.updates_digest,
                              'covered_objects':list(scope.covered_objects),
                              'roots':list(scope.roots),'mode':mode,'operation':'scan','error_code':None}

    for case in manifest['cases']:
        if case['category'] == 'native_secret':
            packet(case['id'], {case['ref']:case['commit_sha']},
                   expect='block' if case['polarity']=='positive' else 'pass',rule=case['rule_id'])

    def put(kind, body):
        if isinstance(body,str):body=body.encode()
        oid=oid_for(kind,body)
        objects[oid]={'type':kind,'data':base64.b64encode(body).decode()}
        return oid

    def commit(files, parents=()):
        tree=put('tree',b''.join(b'100644 '+name.encode()+b'\0'+bytes.fromhex(oid) for name,oid in sorted(files.items())))
        return put('commit',f'tree {tree}\n'+''.join(f'parent {p}\n' for p in parents)+
                   'author D08 Fixture <fixture@example.invalid> 0 +0000\ncommitter D08 Fixture <fixture@example.invalid> 0 +0000\n\nD08 native history derived from fixed D03 blob\n')

    positive = next(c for c in manifest['cases'] if c['id']=='native-github-pat-positive')
    secret = positive['files']['SYNTHETIC-NO-AUTH.txt']['blob_oid']
    clean = commit({'readme.txt':put('blob','fixed harmless clean text\n')})
    middle = commit({'token.txt':secret},(clean,))
    removed = commit({},(middle,))
    renamed = commit({'renamed.txt':secret},(middle,))
    tag = put('tag', f'object {removed}\ntype commit\ntag d08-fixed\n\nFixed native history tag\n')
    def update(ref, old, new):return {'ref':ref,'old_oid':old,'new_oid':new}
    main='refs/heads/main'
    packet('native-history-removed',{main:removed},expect='block')
    packet('native-history-renamed',{main:renamed},expect='block')
    packet('native-tag',{'refs/tags/fixed':tag},expect='block')
    packet('native-new-ref',{},[update(main,ZERO,removed)],'push','block')
    packet('native-new-tag',{},[update('refs/tags/new',ZERO,tag)],'push','block')
    packet('native-cross-ref',{'refs/heads/old':middle},[update(main,ZERO,removed)],'push','block')
    packet('native-multi-ref',{},[update(main,ZERO,clean),update('refs/heads/other',ZERO,removed)],'push','block')
    packet('native-incremental',{main:clean},[update(main,clean,removed)],'incremental','block')
    packet('native-rule-rescan',{main:clean,'refs/tags/history':removed},mode='rules',expect='block')
    packet('native-reconcile',{main:clean,'refs/tags/history':removed},mode='reconcile',expect='block')
    packet('clean-delete',{main:clean},[update(main,clean,ZERO)],'push','pass')
    packet('clean-first-scan',{main:clean})
    # Demo-only updated profile: seven native rules plus the D03 test marker.
    marker_root=next(c['commit_sha'] for c in manifest['cases'] if c['id']=='history-removed')
    packet('marker-before-rule-update',{main:marker_root})
    packet('marker-after-rule-update',{main:marker_root},mode='rules',expect='block')
    packets['marker-after-rule-update']['operation']='rules_v2'
    expectations['marker-after-rule-update']['operation']='rules_v2'
    for name,operation,error in [('fault-missing-rules','missing_rules','RULE_INTEGRITY'),
                                 ('fault-tool','tool_fault','TOOL_UNAVAILABLE'),
                                 ('fault-tool-exit','invalid_tool_config','TOOL_FAILED'),
                                 ('fault-tool-timeout','tool_timeout','TIMEOUT'),
                                 ('fault-scan-timeout','scan_timeout','TIMEOUT'),
                                 ('lifecycle-timeout','sleep',None)]:
        packet(name,{main:clean})
        packets[name]['operation']=operation
        expectations[name].update(operation=operation,error_code=error,verdict='unknown' if error else 'pass')
    for name in ('fault-incomplete-objects','fault-object-limit'):
        packet(name,{main:middle})
    del packets['fault-incomplete-objects']['snapshot']['objects'][secret]
    expectations['fault-incomplete-objects'].update(error_code='MISSING_OBJECT',verdict='unknown')
    huge=put('blob',b'X'*(1024*1024+1))
    packets['fault-object-limit']['snapshot']['objects'][huge]=objects[huge]
    expectations['fault-object-limit'].update(error_code='OBJECT_LIMIT',verdict='unknown')
    return packets, expectations


def prepare(destination, source_commit, *, require_committed=True, assigned_snapshot=None, tool=None):
    destination=Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError('DESTINATION_EXISTS')
    files=source_files()
    if require_committed:
        head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
        if head!=source_commit:raise ValueError('SOURCE_COMMIT_MISMATCH')
        for name, expected in files.items():
            committed=subprocess.check_output(['git','show',source_commit+':'+name],cwd=ROOT)
            if sha(committed)!=expected:raise ValueError('UNCOMMITTED_SOURCE')
    packets, expected=fixed_packets()
    if assigned_snapshot is not None:
        scope = plan(assigned_snapshot)
        if set(scope.covered_objects) != set(assigned_snapshot['objects']):
            raise ValueError('ASSIGNED_OBJECT_CLOSURE_MISMATCH')
        case = 'c08-assigned'
        packets[case] = {'version': 'd08-fixed-packet-v1', 'snapshot': assigned_snapshot,
                         'updates': [], 'mode': 'initial'}
        expected[case] = {'verdict': 'pass', 'rule_id': None, 'binding_digest': scope.binding_digest,
                          'snapshot_digest': scope.snapshot_digest, 'updates_digest': scope.updates_digest,
                          'covered_objects': list(scope.covered_objects), 'roots': list(scope.roots),
                          'mode': 'initial', 'operation': 'scan', 'error_code': None}
    tool_lock=json.loads((ROOT/'services/scanner/luojia_scanner/profiles/profile.lock.json').read_bytes())
    binary_bytes=verified_tool_bytes() if tool is None else verified_tool_bytes(tool)
    destination.mkdir(mode=0o700,parents=False)
    (destination/'tool').mkdir();(destination/'tool/gitleaks').write_bytes(binary_bytes)
    (destination/'luojia_scanner').mkdir()
    for p in sorted((ROOT/'services/scanner/luojia_scanner').rglob('*')):
        if p.is_file() and '__pycache__' not in p.parts:
            target=destination/'luojia_scanner'/p.relative_to(ROOT/'services/scanner/luojia_scanner')
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,target)
    shutil.copyfile(HERE/'worker.py',destination/'worker.py')
    shutil.copyfile(HERE/'Dockerfile.secret',destination/'Dockerfile')
    original=(ROOT/'services/scanner/luojia_scanner/profiles/secret-v1.toml').read_bytes()
    demo=original+b'\n[[rules]]\nid = \"LJ-SECRET-MARKER\"\nregex = \"LJ_TEST_ONLY_DO_NOT_AUTHENTICATE_[A-Za-z0-9]+\"\n'
    (destination/'demo-rule-update.toml').write_bytes(demo)
    (destination/'packets').mkdir()
    for name,packet in packets.items():(destination/'packets'/f'{name}.json').write_bytes(encoded(packet))
    contents={str(p.relative_to(destination)):sha(p.read_bytes()) for p in sorted(destination.rglob('*')) if p.is_file()}
    manifest={'version':'d08-fixed-bundle-v1','source_commit':source_commit,'source_files':files,
              'files':contents,'cases':expected,'profile_sha256':tool_lock['profile_sha256'],
              'base_manifest':json.loads((ROOT/'infra/runner/base-image.lock.json').read_bytes())['image']['platform_digest'],
              'activation':'AUTHOR_SELF_CHECK_REQUIRED'}
    (destination/'manifest.json').write_bytes(encoded(manifest))
    return manifest


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    try:
        source=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
        result=prepare(args.destination,source)
        print(json.dumps({'prepared':True,'source_commit':source,'cases':len(result['cases']),
                          'manifest_sha256':sha(encoded(result)),'activation':'AUTHOR_SELF_CHECK_REQUIRED'}))
    except Exception:
        raise SystemExit('FIXED_BUNDLE_PREPARATION_FAILED; no scan executed') from None
