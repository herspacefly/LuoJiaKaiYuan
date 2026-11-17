"""Trusted synthetic data and explicit process doubles, never external services."""
import base64
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from luojia_scanner.objects import oid_for
from luojia_scanner.supply.common import digest, sha
from luojia_scanner.supply.dependencies import NPM, PYPI, inventory
from luojia_scanner.supply.input import tree
from luojia_scanner.supply.intelligence import ORIGINS
from luojia_scanner.supply.sast import profile

NOW = datetime(2026, 11, 16, 0, 0, tzinfo=timezone.utc)
VECTOR = 'CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H'


def make_tree(files=None, declarations=None):
    files = files or {}
    rows, nodes = [], {}
    for name, body in files.items():
        raw = body.encode() if isinstance(body, str) else body
        oid = oid_for('blob', raw)
        rows.append({'path': name, 'mode': '100644', 'oid': oid, 'data': base64.b64encode(raw).decode()})
        node = nodes
        for part in name.split('/')[:-1]:
            node = node.setdefault(part, {})
        node[name.split('/')[-1]] = ('100644', oid)

    def h(node):
        rows = []
        for name, item in node.items():
            mode, oid = ('40000', h(item)) if type(item) is dict else item
            rows.append((name.encode() + (b'/' if mode == '40000' else b''),
                         mode.encode() + b' ' + name.encode() + b'\0' + bytes.fromhex(oid)))
        return oid_for('tree', b''.join(v for _, v in sorted(rows)))
    return {'tree_oid': h(nodes), 'files': rows, 'declarations': declarations or {}}


def declared(body, source=PYPI, direct=None):
    return {'complete': True, 'source': source, 'environment': 'synthetic-linux-python312',
            'manifest_sha256': sha(body.encode()), 'direct': direct or []}


def pypi(body='demo==1.0.0\n'):
    return make_tree({'requirements.txt': body}, {'requirements.txt': declared(body, direct=['demo'])})


def npm(v='1.0.0', package='demo'):
    return {'lockfileVersion': 3, 'packages': {
        '': {'dependencies': {package: v}},
        'node_modules/' + package: {'version': v, 'resolved': f'{NPM}/{package}/-/{package.split("/")[-1]}-{v}.tgz'}}}


def packet(base=None, head=None, candidate=None):
    base = base or make_tree(); head = head or make_tree(); candidate = candidate or head
    return {'version': 'd05-input-v1', 'binding': {
        'instance_id': 'synthetic-instance', 'repository_id': 1, 'pr_number': 2,
        'head_sha': '1' * 40, 'base_sha': '2' * 40, 'candidate_tree_oid': candidate['tree_oid'],
        'policy_digest': '3' * 64}, 'base': deepcopy(base), 'head': deepcopy(head),
        'candidate': deepcopy(candidate), 'reason': 'pull_request'}


def snapshots(value, records=None, official=False):
    deps = {}
    for key in ('base', 'head', 'candidate'):
        for dep in inventory(tree(value[key]), value[key]['declarations']).nodes:
            deps[dep.key] = dep.as_dict()
    out = {}
    for kind in ORIGINS:
        out[kind] = {'version': 'd05-intelligence-v1', 'kind': kind,
            'data_class': 'OFFICIAL_EXACT_PROJECTION' if official else 'SYNTHETIC_TEST_DOUBLE',
            'origin': ORIGINS[kind], 'revision': 'test-only-not-an-official-revision',
            'source_modified_at': (NOW - timedelta(hours=2)).isoformat(),
            'source_checked_at': (NOW - timedelta(hours=1)).isoformat(),
            'fetched_at': NOW.isoformat(), 'expires_at': (NOW + timedelta(hours=47)).isoformat(),
            'coverage': list(deps.values()), 'records': (records or {}).get(kind, [])}
    return out


def advisory(kind='vulnerability', package='demo', v='1.0.0', ecosystem='PyPI', classification=None):
    return {'id': 'LJ-TEST-VULN-0001' if kind == 'vulnerability' else 'LJ-TEST-MAL-0001',
            'ecosystem': ecosystem, 'name': package, 'source': PYPI if ecosystem == 'PyPI' else NPM,
            'versions': [v], 'withdrawn': False, 'classification': classification or kind.replace('_package', ''),
            'severity': [{'type': 'CVSS_V3', 'vector': VECTOR, 'source': 'https://example.invalid/test-only'}] if kind == 'vulnerability' else [],
            'raw_digest': '5' * 64}


class SastDouble:
    test_double = True
    def __init__(self, findings=(), mutate=None):
        self.findings = findings
        self.mutate = mutate
        self.calls = []
    def run(self, selected, *, timeout):
        self.calls.append(selected)
        result = {'version': profile()[0]['semgrep_version'], 'errors': [],
                  'paths': {'scanned': list(selected)}, 'results': []}
        for name, file in selected.items():
            for rule in self.findings:
                result['results'].append({'check_id': rule, 'path': name,
                                         'start': {'line': 1}, 'end': {'line': 1},
                                         'extra': {'lines': 'DO_NOT_ECHO_RAW_SOURCE', 'message': 'UNTRUSTED'}})
        if self.mutate:
            self.mutate(result)
        return result, 0
