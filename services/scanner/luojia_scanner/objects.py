"""Immutable, bounded Git object protocol. Never accesses a repository path.

The caller is a trusted controller, responsible for authentication, admission,
complete authoritative refs, quarantine object extraction and final ref CAS.
No field in a snapshot establishes that trust.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
import hashlib
import json
import re

VERSION = 'd08-objects-v1'
ZERO = '0' * 40
OID = re.compile(r'[0-9a-f]{40}\Z')
MAX_WIRE = 8 * 1024 * 1024


class Rejected(ValueError):
    """Constant error code only; never include untrusted input in messages."""


@dataclass(frozen=True)
class Budget:
    objects: int = 5000
    total_bytes: int = 4 * 1024 * 1024
    object_bytes: int = 1024 * 1024
    refs: int = 128
    edges: int = 20000
    seconds: float = 10.0
    findings: int = 1000


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=True).encode()).hexdigest()


def oid_for(kind, body):
    return hashlib.sha1(f'{kind} {len(body)}\0'.encode() + body).hexdigest()


def valid_oid(value, zero=False):
    if not isinstance(value, str) or not OID.fullmatch(value) or (not zero and value == ZERO):
        raise Rejected('INVALID_OID')
    return value


def valid_ref(ref):
    if (not isinstance(ref, str) or len(ref) > 255 or
        not ref.startswith(('refs/heads/', 'refs/tags/')) or
        any(ord(c) <= 32 or ord(c) == 127 or c in '~^:?*[\\' for c in ref) or
        '..' in ref or '@{' in ref or
        any(not p or p.startswith('.') or p.endswith(('.', '.lock')) for p in ref.split('/'))):
        raise Rejected('INVALID_REF')
    return ref


def exact(value, keys):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise Rejected('INVALID_PROTOCOL')


def _unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise Rejected('DUPLICATE_FIELD')
        out[k] = v
    return out


def load_wire(raw):
    if not isinstance(raw, bytes) or len(raw) > MAX_WIRE:
        raise Rejected('WIRE_LIMIT')
    try:
        return json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, UnicodeError, RecursionError):
        raise Rejected('INVALID_JSON') from None


@dataclass(frozen=True)
class Item:
    oid: str
    kind: str
    body: bytes
    path_sha256: tuple[str, ...] = ()


@dataclass(frozen=True)
class Plan:
    binding_digest: str
    snapshot_digest: str
    mode: str
    roots: tuple[str, ...]
    covered_objects: tuple[str, ...]
    items: tuple[Item, ...]
    updates_digest: str


def plan(snapshot, updates=(), mode='initial', budget=Budget()):
    """Incremental/push inspect ALL ancestry of updated refs, never --not --all.

    Initial/rules/reconcile inspect the complete supplied authoritative ref set.
    No scan cache/baseline is accepted: deletion cannot erase historical findings.
    Extra supplied objects are bounded/hashed but excluded from coverage claims.
    """
    exact(snapshot, ('version', 'instance_id', 'repository_id', 'refs', 'objects'))
    if snapshot['version'] != VERSION:
        raise Rejected('PROTOCOL_VERSION')
    for name in ('instance_id', 'repository_id'):
        if not isinstance(snapshot[name], str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', snapshot[name]):
            raise Rejected('INVALID_BINDING')
    refs, encoded = snapshot['refs'], snapshot['objects']
    if not isinstance(refs, dict) or not isinstance(encoded, dict):
        raise Rejected('INVALID_PROTOCOL')
    if len(refs) > budget.refs or len(encoded) > budget.objects:
        raise Rejected('COUNT_LIMIT')
    for ref, oid in refs.items():
        valid_ref(ref); valid_oid(oid)
    objects, total = {}, 0
    for oid, row in encoded.items():
        valid_oid(oid); exact(row, ('type', 'data'))
        kind, data = row['type'], row['data']
        if kind not in ('commit', 'tree', 'blob', 'tag') or not isinstance(data, str):
            raise Rejected('INVALID_OBJECT')
        if len(data) > ((budget.object_bytes + 2) // 3) * 4:
            raise Rejected('OBJECT_LIMIT')
        try:
            body = base64.b64decode(data, validate=True)
        except ValueError:
            raise Rejected('INVALID_OBJECT') from None
        total += len(body)
        if len(body) > budget.object_bytes:
            raise Rejected('OBJECT_LIMIT')
        if total > budget.total_bytes:
            raise Rejected('BYTE_LIMIT')
        if oid_for(kind, body) != oid:
            raise Rejected('OBJECT_HASH')
        objects[oid] = (kind, body)
    if mode not in ('initial', 'incremental', 'push', 'rules', 'reconcile'):
        raise Rejected('INVALID_MODE')
    if not isinstance(updates, (list, tuple)) or len(updates) > budget.refs:
        raise Rejected('INVALID_BATCH')
    changed, after = set(), dict(refs)
    for row in updates:
        exact(row, ('ref', 'old_oid', 'new_oid'))
        ref = valid_ref(row['ref'])
        old, new = valid_oid(row['old_oid'], True), valid_oid(row['new_oid'], True)
        if ref in changed or (old == ZERO and new == ZERO):
            raise Rejected('INVALID_BATCH')
        changed.add(ref)
        if refs.get(ref, ZERO) != old:
            raise Rejected('STALE_OLD')
        if new == ZERO:
            after.pop(ref, None)
        else:
            after[ref] = new
    if len(after) > budget.refs:
        raise Rejected('COUNT_LIMIT')
    if mode in ('push', 'incremental') and not updates:
        raise Rejected('EMPTY_BATCH')
    selected = after if mode in ('initial', 'rules', 'reconcile') else {r: after[r] for r in changed if r in after}
    for ref, root in selected.items():
        if root not in objects:
            raise Rejected('MISSING_OBJECT')
        if ref.startswith('refs/heads/') and objects[root][0] != 'commit':
            raise Rejected('OBJECT_TYPE')
    stack = [(oid, None) for oid in selected.values()]
    seen, content, paths = set(), {}, {}
    steps = 0
    while stack:
        steps += 1
        if steps > budget.edges:
            raise Rejected('GRAPH_LIMIT')
        oid, expected = stack.pop()
        if oid not in objects:
            raise Rejected('MISSING_OBJECT')
        kind, body = objects[oid]
        if expected is not None and kind != expected:
            raise Rejected('OBJECT_TYPE')
        if oid in seen:
            continue
        seen.add(oid)
        if kind == 'tree':
            pos, names = 0, set()
            path_text = []
            while pos < len(body):
                end = body.find(b'\0', pos)
                if end < 0 or end + 21 > len(body):
                    raise Rejected('INVALID_TREE')
                head = body[pos:end].split(b' ', 1)
                if len(head) != 2:
                    raise Rejected('INVALID_TREE')
                mode_bits, name = head
                if (not name or name in (b'.', b'..') or name in names or b'/' in name or
                    b'\\' in name or any(c < 32 for c in name)):
                    raise Rejected('INVALID_PATH')
                names.add(name)
                child = body[end+1:end+21].hex()
                if mode_bits not in (b'40000', b'100644', b'100755'):
                    raise Rejected('UNSUPPORTED_MODE')
                stack.append((child, 'tree' if mode_bits == b'40000' else 'blob'))
                paths.setdefault(child, set()).add(hashlib.sha256(oid.encode()+b'\0'+name).hexdigest())
                path_text.append(name)
                pos = end + 21
            content[oid] = b'\n'.join(path_text)
        elif kind in ('commit', 'tag'):
            headers, sep, _ = body.partition(b'\n\n')
            if not sep:
                raise Rejected('INVALID_HEADERS')
            lines = headers.split(b'\n')
            try:
                if kind == 'commit':
                    trees = [line[5:].decode('ascii') for line in lines if line.startswith(b'tree ')]
                    if len(trees) != 1 or not lines[0].startswith(b'tree '):
                        raise Rejected('INVALID_HEADERS')
                    stack.append((valid_oid(trees[0]), 'tree'))
                    for line in lines:
                        if line.startswith(b'parent '):
                            stack.append((valid_oid(line[7:].decode('ascii')), 'commit'))
                else:
                    if len(lines) < 3 or not lines[0].startswith(b'object ') or not lines[1].startswith(b'type '):
                        raise Rejected('INVALID_HEADERS')
                    target = valid_oid(lines[0][7:].decode('ascii'))
                    typ = lines[1][5:].decode('ascii')
                    if typ not in ('commit', 'tree', 'blob', 'tag'):
                        raise Rejected('OBJECT_TYPE')
                    stack.append((target, typ))
            except UnicodeError:
                raise Rejected('INVALID_HEADERS') from None
            content[oid] = body
        else:
            content[oid] = body
    items = []
    for oid, body in sorted(content.items()):
        try:
            body.decode('utf-8', errors='strict')
        except UnicodeError:
            raise Rejected('UNSUPPORTED_ENCODING') from None
        if b'\0' in body or body.startswith((b'PK\x03\x04', b'\x1f\x8b', b'7z\xbc\xaf', b'\xfd7zXZ')) or (len(body) > 262 and body[257:262] == b'ustar'):
            raise Rejected('UNSUPPORTED_CONTENT')
        items.append(Item(oid, objects[oid][0], body, tuple(sorted(paths.get(oid, ())))))
    scope = {'version': VERSION, 'instance_id': snapshot['instance_id'],
             'repository_id': snapshot['repository_id'], 'refs': refs,
             'objects': {o: {'type': k, 'sha256': hashlib.sha256(b).hexdigest()} for o, (k, b) in objects.items()}}
    sd, ud = digest(scope), digest(list(updates))
    binding = digest({'snapshot': sd, 'updates': ud, 'mode': mode})
    return Plan(binding, sd, mode, tuple(sorted(set(selected.values()))),
                tuple(sorted(seen)), tuple(items), ud)
