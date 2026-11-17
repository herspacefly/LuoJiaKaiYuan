"""Offline projection helpers for a separate trusted intelligence updater.

No worker network and no registry/package downloads. Transports are injected;
production activation requires upstream receipt/allowlist/domain review. Unsupported
range semantics, incomplete pagination or missing classification fail closed.
"""
from datetime import timedelta
from .common import clock, digest, require, utc
from .dependencies import name, version
from .intelligence import ORIGINS, severity


def affected(raw, dep):
    """Exact versions or OSV ordered SEMVER/PyPI-ECOSYSTEM event intervals."""
    require(type(raw) is dict and type(raw.get('affected')) is list, 'INVALID_OSV')
    found = False
    for item in raw['affected']:
        package = item.get('package', {})
        if package.get('ecosystem') != dep.ecosystem or name(dep.ecosystem, package.get('name')) != dep.name:
            continue
        versions = item.get('versions', [])
        require(type(versions) is list, 'INVALID_OSV')
        from .dependencies import Dependency
        if dep.key in {Dependency(dep.ecosystem, dep.name, version(dep.ecosystem, v), dep.source).key for v in versions}:
            found = True
        for interval in item.get('ranges', []):
            require(interval.get('type') == ('SEMVER' if dep.ecosystem == 'npm' else 'ECOSYSTEM'), 'UNSUPPORTED_OSV_RANGE')
            from packaging.version import Version as PyVersion
            from semantic_version import Version as NpmVersion
            cls = NpmVersion if dep.ecosystem == 'npm' else PyVersion
            current = cls(dep.version)
            events = interval.get('events')
            require(type(events) is list and 0 < len(events) <= 1000, 'INVALID_OSV')
            opened = None; last = None; included = False; limits = []; introduced = False
            for event in events:
                require(type(event) is dict and len(event) == 1, 'INVALID_OSV')
                key, val = next(iter(event.items()))
                require(key in ('introduced', 'fixed', 'last_affected', 'limit'), 'UNSUPPORTED_OSV_RANGE')
                # OSV limits form a union of ceilings, not closing transitions.
                if key == 'limit':
                    limits.append(None if val == '*' else cls(version(dep.ecosystem, val)))
                    continue
                is_zero = key == 'introduced' and val == '0'
                boundary = None if is_zero else cls(version(dep.ecosystem, val))
                require(last is None or boundary is not None and boundary >= last, 'INVALID_OSV')
                if key == 'introduced':
                    require(opened is None, 'INVALID_OSV')
                    opened = (True, boundary)
                    introduced = True
                else:
                    require(opened is not None, 'INVALID_OSV')
                    above = opened[1] is None or current >= opened[1]
                    below = current <= boundary if key == 'last_affected' else current < boundary
                    included = included or above and below
                    opened = None
                if boundary is not None: last = boundary
            if opened is not None:
                included = included or opened[1] is None or current >= opened[1]
            require(introduced, 'INVALID_OSV')
            found = found or included and (not limits or any(v is None or current < v for v in limits))
    return bool(found)


def collect_query(dep, transport):
    """transport receives only an operator-approved public exact dependency.

    It returns decoded official OSV JSON and a trusted HTTP receipt. Bounded 16
    pages; repeated tokens and duplicates rejected. No raw exception/log echo.
    """
    result, receipts, tokens, ids = [], [], set(), set()
    token = None
    for _ in range(16):
        request = {'package': {'ecosystem': dep.ecosystem, 'name': dep.name}, 'version': dep.version}
        if token is not None: request['page_token'] = token
        response, receipt = transport(request)
        require(type(response) is dict and set(response) <= {'vulns', 'next_page_token'}
                and type(receipt) is dict, 'INVALID_OSV')
        rows = response.get('vulns', [])
        require(type(rows) is list and len(result) + len(rows) <= 10000, 'INTELLIGENCE_LIMIT')
        for row in rows:
            require(type(row) is dict and type(row.get('id')) is str and row['id'] not in ids, 'INVALID_OSV')
            ids.add(row['id']); result.append(row)
        receipts.append(receipt)
        token = response.get('next_page_token')
        if token is None:
            return result, receipts
        require(type(token) is str and 0 < len(token) <= 4096 and token not in tokens, 'INCOMPLETE_OSV_PAGES')
        tokens.add(token)
    require(False, 'INCOMPLETE_OSV_PAGES')


def project(kind, dependencies, records_by_key, *, revision, checked_at, classifications=None):
    """Project verified full per-package metadata; never infer missing packages clean.

    For malicious_package, records_by_key must come from a complete OpenSSF tree
    at revision (including all package records), NOT from the OSV vulnerability
    response. Caller supplies review of each MAL record as malicious/research/
    unclassified; default unclassified blocks clean eligibility via review.
    """
    require(kind in ORIGINS, 'INVALID_INTELLIGENCE')
    checked = clock(checked_at)
    require(set(records_by_key) == {d.key for d in dependencies}, 'INTELLIGENCE_COVERAGE_GAP')
    projected = {}; modified = []
    for dep in dependencies:
        raw_records = records_by_key[dep.key]
        require(type(raw_records) is list and len(raw_records) <= 10000, 'INTELLIGENCE_LIMIT')
        for raw in raw_records:
            id = raw.get('id')
            require(type(id) is str, 'INVALID_OSV')
            require((kind == 'malicious_package') == id.startswith('MAL-'), 'INTELLIGENCE_KIND_MISMATCH')
            modified.append(utc(raw.get('modified')))
            require(modified[-1] <= checked, 'INVALID_TIME')
            withdrawn = raw.get('withdrawn') is not None
            if withdrawn:
                require(utc(raw['withdrawn']) <= checked, 'INVALID_TIME')
            if not affected(raw, dep):
                continue
            classification = 'vulnerability' if kind == 'vulnerability' else (classifications or {}).get(id, 'unclassified')
            scores = []
            if kind == 'vulnerability':
                # OSV permits record-wide OR package-specific severity, not both.
                require(not raw.get('severity') or not any('severity' in i for i in raw['affected']), 'CONFLICTING_SEVERITY')
                for item in raw['affected']:
                    if affected({'affected': [item]}, dep):
                        values = item.get('severity', raw.get('severity', []))
                        require(type(values) is list, 'UNKNOWN_SEVERITY')
                        for s in values:
                            require(type(s) is dict, 'UNKNOWN_SEVERITY')
                            score = {'type': s.get('type'), 'vector': s.get('score'),
                                     'source': s.get('source', 'https://osv.dev/vulnerability/' + id)}
                            if score not in scores: scores.append(score)
            if kind == 'vulnerability' and not withdrawn:
                severity(scores)  # Missing or conflicting ratings never become low.
            key = (id, dep.ecosystem, dep.name, dep.source)
            entry = {'id': id, 'ecosystem': dep.ecosystem, 'name': dep.name, 'source': dep.source,
                     'versions': [], 'withdrawn': withdrawn, 'classification': classification,
                     'severity': scores, 'raw_digest': digest(raw)}
            if key in projected:
                require(projected[key]['raw_digest'] == entry['raw_digest']
                        and projected[key]['severity'] == scores, 'INTELLIGENCE_CONFLICT')
                entry = projected[key]
            if dep.version not in entry['versions']: entry['versions'].append(dep.version)
            projected[key] = entry
    return {'version': 'd05-intelligence-v1', 'kind': kind, 'data_class': 'OFFICIAL_EXACT_PROJECTION',
            'origin': ORIGINS[kind], 'revision': revision,
            'source_modified_at': (max(modified) if modified else checked).isoformat(),
            'source_checked_at': checked.isoformat(), 'fetched_at': checked.isoformat(),
            'expires_at': (checked + timedelta(hours=48)).isoformat(),
            'coverage': [d.as_dict() for d in sorted(set(dependencies))],
            'records': [dict(r, versions=sorted(r['versions'])) for _, r in sorted(projected.items())]}
