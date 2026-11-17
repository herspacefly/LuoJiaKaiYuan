"""Separate offline vulnerability and malicious-package snapshots with trusted pins.

Snapshots are exact-version projections, not complete mirrors of either source.
The control plane must approve the covered package set, freshness proof and SHA.
A copied timestamp/digest or 'verified' field inside a report is not that proof.
"""
from dataclasses import dataclass
from datetime import timedelta
from .common import HEX, clock, digest, exact, require, utc
from .dependencies import Dependency, NPM, PYPI, name, version

KINDS = ('vulnerability', 'malicious_package')
ORIGINS = {'vulnerability': 'https://api.osv.dev',
           'malicious_package': 'https://github.com/ossf/malicious-packages'}


def severity(rows):
    require(type(rows) is list and 0 < len(rows) <= 8, 'UNKNOWN_SEVERITY')
    from cvss import CVSS3, CVSS4
    scores, labels = [], set()
    for row in rows:
        exact(row, ('type', 'vector', 'source'), 'UNKNOWN_SEVERITY')
        require(type(row['vector']) is str and len(row['vector']) <= 512
                and type(row['source']) is str and row['source'].startswith('https://'), 'UNKNOWN_SEVERITY')
        try:
            if row['type'] == 'CVSS_V3' and row['vector'].startswith(('CVSS:3.0/', 'CVSS:3.1/')):
                score = float(CVSS3(row['vector']).scores()[0])
            elif row['type'] == 'CVSS_V4' and row['vector'].startswith('CVSS:4.0/'):
                score = float(CVSS4(row['vector']).scores()[0])
            else:
                require(False, 'UNKNOWN_SEVERITY')
        except Exception:
            require(False, 'UNKNOWN_SEVERITY')
        require(0 <= score <= 10, 'UNKNOWN_SEVERITY')
        labels.add('critical' if score >= 9 else 'high' if score >= 7 else 'medium' if score >= 4 else 'low' if score > 0 else 'none')
        scores.append(score)
    require(len(labels) == 1, 'CONFLICTING_SEVERITY')
    return {'level': labels.pop(), 'scores': scores, 'original': rows, 'mapping': 'd05-cvss-v1'}


@dataclass(frozen=True)
class Snapshot:
    kind: str
    digest: str
    checked_at: str
    expires_at: str
    test_double: bool
    coverage: frozenset
    records: tuple

    def summary(self):
        return {'kind': self.kind, 'digest': self.digest, 'source_checked_at': self.checked_at,
                'expires_at': self.expires_at, 'status': 'test_double' if self.test_double else 'fresh'}


def identity(value):
    exact(value, ('ecosystem', 'name', 'version', 'source'), 'INVALID_INTELLIGENCE')
    eco = value['ecosystem']
    require(eco in ('npm', 'PyPI') and value['source'] == (NPM if eco == 'npm' else PYPI), 'UNSUPPORTED_SOURCE')
    return Dependency(eco, name(eco, value['name']), version(eco, value['version']), value['source'])


def snapshot(value, kind, *, trusted_pin, source_verified=False, now=None, test_mode=False):
    now = clock(now)
    require(kind in KINDS, 'INVALID_INTELLIGENCE')
    exact(value, ('version', 'kind', 'data_class', 'origin', 'revision', 'source_modified_at',
                  'source_checked_at', 'fetched_at', 'expires_at', 'coverage', 'records'), 'INVALID_INTELLIGENCE')
    require(value['version'] == 'd05-intelligence-v1' and value['kind'] == kind, 'INVALID_INTELLIGENCE')
    actual = digest(value)
    require(type(trusted_pin) is str and HEX.fullmatch(trusted_pin) and actual == trusted_pin, 'INTELLIGENCE_INTEGRITY')
    is_test = value['data_class'] == 'SYNTHETIC_TEST_DOUBLE'
    require(value['data_class'] in ('OFFICIAL_EXACT_PROJECTION', 'SYNTHETIC_TEST_DOUBLE'), 'UNTRUSTED_INTELLIGENCE')
    require(source_verified is True or (test_mode is True and is_test), 'UNTRUSTED_INTELLIGENCE')
    require(not is_test or test_mode is True, 'TEST_INTELLIGENCE')
    require(value['origin'] == ORIGINS[kind] and type(value['revision']) is str
            and 0 < len(value['revision']) <= 128, 'INVALID_INTELLIGENCE')
    modified, checked, fetched, expires = [utc(value[k]) for k in ('source_modified_at', 'source_checked_at', 'fetched_at', 'expires_at')]
    require(modified <= checked <= fetched <= now < expires <= checked + timedelta(hours=48), 'STALE_INTELLIGENCE')
    require(type(value['coverage']) is list and len(value['coverage']) <= 30000
            and type(value['records']) is list and len(value['records']) <= 10000, 'INTELLIGENCE_LIMIT')
    keys = [identity(row).key for row in value['coverage']]
    require(len(keys) == len(set(keys)), 'INVALID_INTELLIGENCE')
    ids = set()
    for row in value['records']:
        exact(row, ('id', 'ecosystem', 'name', 'source', 'versions', 'withdrawn',
                    'classification', 'severity', 'raw_digest'), 'INVALID_INTELLIGENCE')
        require(type(row['id']) is str and 0 < len(row['id']) <= 100
                and all(c.isascii() and (c.isalnum() or c in '-_.') for c in row['id'])
                and row['id'] not in ids, 'INVALID_INTELLIGENCE'); ids.add(row['id'])
        require(type(row['raw_digest']) is str and HEX.fullmatch(row['raw_digest'])
                and type(row['withdrawn']) is bool and type(row['versions']) is list
                and 0 < len(row['versions']) <= 10000, 'INVALID_INTELLIGENCE')
        require(row['classification'] in (('vulnerability',) if kind == 'vulnerability' else ('malicious', 'research', 'unclassified')), 'INVALID_INTELLIGENCE')
        normalized = [identity({k: row[k] for k in ('ecosystem', 'name', 'source')} | {'version': v}) for v in row['versions']]
        require(len({d.key for d in normalized}) == len(normalized) and all(d.key in keys for d in normalized), 'INTELLIGENCE_COVERAGE_GAP')
        if kind == 'vulnerability' and not row['withdrawn']:
            severity(row['severity'])
        elif kind == 'malicious_package':
            require(row['severity'] == [], 'INVALID_INTELLIGENCE')
        else:
            require(type(row['severity']) is list, 'INVALID_INTELLIGENCE')
    return Snapshot(kind, actual, value['source_checked_at'], value['expires_at'], is_test, frozenset(keys), tuple(value['records']))


def match(inventory, snap):
    require(inventory.keys <= snap.coverage, 'INTELLIGENCE_COVERAGE_GAP')
    rows = []
    for dep in inventory.nodes:
        for advisory in snap.records:
            if (advisory['withdrawn'] or advisory['ecosystem'] != dep.ecosystem or
                advisory['source'] != dep.source or name(dep.ecosystem, advisory['name']) != dep.name or
                dep.key not in [Dependency(dep.ecosystem, dep.name, version(dep.ecosystem, v), dep.source).key for v in advisory['versions']]):
                continue
            classification = advisory['classification']
            mapped = severity(advisory['severity']) if snap.kind == 'vulnerability' else None
            row = {'rule_id': advisory['id'], 'dependency_key': dep.key, 'snapshot_digest': snap.digest,
                   'classification': classification, 'severity': mapped['level'] if mapped else 'critical' if classification == 'malicious' else 'unknown',
                   'severity_evidence': mapped, 'disposition': 'block' if classification == 'malicious' or mapped and mapped['level'] in ('high', 'critical') else 'review' if not mapped else 'notice'}
            row['fingerprint'] = digest(row)
            rows.append(row)
    return rows


def needs_rescan(previous, expected):
    """Used by C reconciliation: any input/profile/policy/snapshot change invalidates.

    No scheduling/network side effect here. Expected is from the current trusted
    registry, never from previous's self-reported binding.
    """
    fields = ('binding_digest', 'input_digest', 'profile_digest', 'snapshots')
    return type(previous) is not dict or any(previous.get(k) != expected.get(k) for k in fields)
