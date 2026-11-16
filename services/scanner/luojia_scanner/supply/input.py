"""Verify complete data-only trees; never use repository paths on the filesystem.

The authenticated control plane supplies authoritative trees/ACL and declarations.
A wire hash or a submitter's self-declaration alone cannot establish that trust.
"""
import base64
from dataclasses import dataclass
from .common import MAX_BYTES, MAX_FILES, OID, digest, exact, path, require, sha, text
from ..objects import oid_for

BINDING = ('instance_id', 'repository_id', 'pr_number', 'head_sha', 'base_sha',
           'candidate_tree_oid', 'policy_digest')


@dataclass(frozen=True)
class File:
    path: str
    oid: str
    body: bytes

    @property
    def path_digest(self):
        return sha(self.path.encode())


def valid_binding(value):
    exact(value, BINDING, 'INVALID_BINDING')
    require(type(value['instance_id']) is str and 0 < len(value['instance_id']) <= 80
            and type(value['repository_id']) is int and value['repository_id'] > 0
            and (value['pr_number'] is None or type(value['pr_number']) is int and value['pr_number'] > 0), 'INVALID_BINDING')
    for k in ('head_sha', 'candidate_tree_oid'):
        require(type(value[k]) is str and OID.fullmatch(value[k]) and value[k] != '0' * 40, 'INVALID_BINDING')
    require(value['base_sha'] is None or type(value['base_sha']) is str and OID.fullmatch(value['base_sha']) and value['base_sha'] != '0' * 40, 'INVALID_BINDING')
    require(type(value['policy_digest']) is str and len(value['policy_digest']) == 64
            and all(c in '0123456789abcdef' for c in value['policy_digest']), 'INVALID_BINDING')


def tree(value):
    exact(value, ('tree_oid', 'files', 'declarations'))
    require(type(value['tree_oid']) is str and OID.fullmatch(value['tree_oid']), 'INVALID_TREE')
    require(type(value['files']) is list and len(value['files']) <= MAX_FILES, 'FILE_LIMIT')
    seen = set()
    files = []
    total = 0
    # Validate names/modes before decoding, writing or invoking any parser.
    for row in value['files']:
        exact(row, ('path', 'mode', 'oid', 'data'))
        name = path(row['path'])
        require(name not in seen, 'DUPLICATE_PATH'); seen.add(name)
        require(row['mode'] in ('100644', '100755'), 'UNSUPPORTED_MODE')
        require(type(row['data']) is str and len(row['data']) <= 1398104, 'BYTE_LIMIT')
        try:
            raw = base64.b64decode(row['data'], validate=True)
        except (ValueError, TypeError):
            require(False, 'INVALID_INPUT')
        total += len(raw)
        require(total <= MAX_BYTES, 'BYTE_LIMIT')
        text(raw)
        require(row['oid'] == oid_for('blob', raw), 'OBJECT_HASH')
        files.append(File(name, row['oid'], raw))
    # Reconstruct every nested Git tree from the entire manifest, including modes.
    nodes = {}
    for row in value['files']:
        parts = row['path'].split('/')
        node = nodes
        for part in parts[:-1]:
            require(not isinstance(node.get(part), tuple), 'INVALID_TREE')
            node = node.setdefault(part, {})
        require(parts[-1] not in node, 'INVALID_TREE')
        node[parts[-1]] = (row['mode'], row['oid'])

    def hash_tree(node):
        entries = []
        for name, item in node.items():
            mode, oid = ('40000', hash_tree(item)) if type(item) is dict else item
            entries.append((name.encode() + (b'/' if mode == '40000' else b''),
                            mode.encode() + b' ' + name.encode() + b'\0' + bytes.fromhex(oid)))
        return oid_for('tree', b''.join(raw for _, raw in sorted(entries)))
    require(hash_tree(nodes) == value['tree_oid'], 'TREE_HASH')
    declarations = value['declarations']
    require(type(declarations) is dict, 'INVALID_DECLARATION')
    require(set(declarations) <= seen, 'INVALID_DECLARATION')
    return tuple(sorted(files, key=lambda f: f.path))


def packet(value):
    exact(value, ('version', 'binding', 'base', 'head', 'candidate', 'reason'))
    require(value['version'] == 'd05-input-v1', 'PROTOCOL_VERSION')
    require(value['reason'] in ('initial', 'push', 'pull_request', 'rules', 'intelligence', 'reconcile'), 'INVALID_REASON')
    valid_binding(value['binding'])
    result = {key: tree(value[key]) for key in ('base', 'head', 'candidate')}
    if value['binding']['base_sha'] is None:
        require(value['binding']['pr_number'] is None and value['reason'] != 'pull_request'
                and value['base']['tree_oid'] == oid_for('tree', b'') and not value['base']['files'], 'INVALID_BINDING')
    require(value['candidate']['tree_oid'] == value['binding']['candidate_tree_oid'], 'INVALID_BINDING')
    return result
