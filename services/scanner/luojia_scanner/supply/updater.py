"""Operator-only official metadata updater. Never runs in a scanning job.

Only explicitly approved public package identities leave this process. HTTPS
origins are fixed, redirects are disabled, and every response is bounded.
OpenSSF queries read exact package directories at one commit, verify blob hashes,
and refuse directory-size caps instead of trusting truncated ecosystem trees;
neither package distributions nor analysis scripts are downloaded or executed.
"""
import base64
from datetime import datetime, timezone
import json
import re
import time
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError
from urllib.parse import quote

from ..objects import oid_for
from .common import OID, clock, digest, loads, require, sha
from .collector import collect_query, project
from .intelligence import identity, snapshot

GITHUB = 'https://api.github.com/repos/ossf/malicious-packages/'
OSV = 'https://api.osv.dev/v1/query'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class OfficialHTTP:
    def __init__(self, *, seconds=180, use_operator_proxy=False):
        # Explicitly opt in to the operator environment's CONNECT proxy. No
        # repository input or worker field can choose the proxy or target URL.
        self.opener = build_opener(ProxyHandler(None if use_operator_proxy else {}), NoRedirect())
        self.deadline = time.monotonic() + seconds
        self.responses = []
        self.received_bytes = 0
        self.proxy_mode = 'operator_environment' if use_operator_proxy else 'direct'

    def __call__(self, url, payload=None):
        directory = re.fullmatch(re.escape(GITHUB) + r'contents/osv/(?:malicious|withdrawn|unmergable)/(?:npm|pypi)/[A-Za-z0-9._%-]+\?ref=[0-9a-f]{40}', url)
        require(url == OSV or directory or re.fullmatch(re.escape(GITHUB) + r'(?:commits/main|git/blobs/[0-9a-f]{40})', url), 'UNAPPROVED_ORIGIN')
        left = self.deadline - time.monotonic()
        require(left > 0 and len(self.responses) < 96, 'UPDATER_LIMIT')
        body = json.dumps(payload).encode() if payload is not None else None
        request = Request(url, data=body, headers={'User-Agent': 'Luojia-D05-metadata-updater',
                          'Accept': 'application/json', 'Content-Type': 'application/json'})
        status = 200
        try:
            with self.opener.open(request, timeout=min(25, left)) as response:
                require(response.status == 200 and response.geturl() == url, 'UPSTREAM_HTTP')
                raw = response.read(32 * 1024 * 1024 + 1)
        except HTTPError as error:
            # Only the exact immutable package path can establish absence. All
            # other HTTP failures (including rate limits) invalidate the refresh.
            require(directory and error.code == 404 and error.geturl() == url, 'UPSTREAM_HTTP')
            raw = b'null'; status = 404
        value = loads(raw, 32 * 1024 * 1024)
        self.received_bytes += len(raw)
        require(self.received_bytes <= 64 * 1024 * 1024, 'UPDATER_LIMIT')
        receipt = {'url': url, 'request_digest': digest(payload), 'sha256': sha(raw),
                   'body_digest': digest(value),
                   'checked_at': datetime.now(timezone.utc).isoformat(), 'bytes': len(raw), 'status': status}
        # Retain official metadata and attribution for reproducible projection.
        self.responses.append({'receipt': receipt, 'body': value})
        return value, receipt


class OpenSSF:
    def __init__(self, transport):
        self.http = transport
        commit, _ = transport(GITHUB + 'commits/main')
        require(type(commit) is dict and OID.fullmatch(commit.get('sha', '')), 'INVALID_UPSTREAM_COMMIT')
        self.revision = commit['sha']
        self.cache = {}

    def records(self, dep):
        # Directories encode scoped names; no guess may establish clean coverage.
        require('/' not in dep.name and dep.ecosystem in ('npm', 'PyPI'), 'UNSUPPORTED_UPDATER_PACKAGE')
        result = []
        for state in ('malicious', 'withdrawn', 'unmergable'):
            path = '/'.join(['osv', state, dep.ecosystem.lower(), dep.name])
            url = GITHUB + 'contents/' + quote(path, safe='/') + '?ref=' + self.revision
            if url not in self.cache: self.cache[url] = self.http(url)
            rows, receipt = self.cache[url]
            if rows is None:
                require(receipt.get('status') == 404 and receipt.get('url') == url, 'INCOMPLETE_UPSTREAM_DIRECTORY')
                continue
            # GitHub Contents caps directories at 1000 entries. At the cap,
            # refuse rather than infer that the last page was complete.
            require(type(rows) is list and 0 < len(rows) < 1000, 'INCOMPLETE_UPSTREAM_DIRECTORY')
            seen = set()
            for row in rows:
                n = row.get('name')
                require(type(n) is str and n not in seen and row.get('type') == 'file'
                        and row.get('path') == path + '/' + n and OID.fullmatch(row.get('sha', ''))
                        and re.fullmatch(r'MAL-[A-Za-z0-9-]+\.json', n), 'INVALID_UPSTREAM_RECORD')
                seen.add(n)
                value, _ = self.http(GITHUB + 'git/blobs/' + row['sha'])
                require(value.get('encoding') == 'base64' and type(value.get('content')) is str
                        and len(value['content']) < 2 * 1024 * 1024, 'INVALID_UPSTREAM_RECORD')
                raw = base64.b64decode(value['content'].replace('\n', ''), validate=True)
                require(oid_for('blob', raw) == row['sha'], 'UPSTREAM_BLOB_HASH')
                record = loads(raw)
                require(record.get('id') + '.json' == n, 'INVALID_UPSTREAM_RECORD')
                # A withdrawn tree without an explicit withdrawn timestamp cannot
                # silently suppress a prior malicious finding.
                require(state != 'withdrawn' or record.get('withdrawn') is not None, 'INVALID_UPSTREAM_RECORD')
                result.append(record)
        return result


def update(public_dependencies, transport, *, checked_at=None, classifications=None):
    """Called with an operator-owned public allowlist, never task/worker input.

    Exact projections cover ONLY the named coordinates; no whole-ecosystem claim.
    A failed refresh leaves previous snapshots untouched; callers publish a new
    immutable directory atomically and separately register its pins/provenance.
    """
    require(type(public_dependencies) is list and 0 < len(public_dependencies) <= 16, 'UPDATER_LIMIT')
    deps = tuple(sorted({identity(v) for v in public_dependencies}))
    require(all('/' not in d.name for d in deps), 'UNSUPPORTED_UPDATER_PACKAGE')
    osv, malicious = {}, {}
    source = OpenSSF(transport)
    for dep in deps:
        rows, _ = collect_query(dep, lambda request: transport(OSV, request))
        # OSV also aggregates MAL advisories. They never replace OpenSSF coverage.
        osv[dep.key] = [r for r in rows if not r['id'].startswith('MAL-')]
        malicious[dep.key] = source.records(dep)
    # Checking is measured after every page/tree completed, never on file copy.
    stamp = clock(checked_at)
    snapshots = {
        'vulnerability': project('vulnerability', deps, osv,
                                 revision=digest(osv), checked_at=stamp),
        'malicious_package': project('malicious_package', deps, malicious,
                                     revision=source.revision, checked_at=stamp,
                                     classifications=classifications)}
    for kind, value in snapshots.items():
        snapshot(value, kind, trusted_pin=digest(value), source_verified=True, now=stamp)
    return {'snapshots': snapshots, 'pins': {k: digest(v) for k, v in snapshots.items()},
            'public_dependencies': [d.as_dict() for d in deps],
            'source_checked_at': stamp.isoformat(), 'openssf_commit': source.revision,
            'scope': 'exact approved public coordinates only; metadata, no package download',
            'authorization': 'NOT_A_PERMIT'}
