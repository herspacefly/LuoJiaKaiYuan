"""Strict offline lockfile subset, exact identity, dependency edges and deltas.

No install, package-manager invocation, URL fetch, dynamic resolution or hooks.
Unsupported syntax is a gap, including an unresolved optional/peer dependency.
"""
from dataclasses import dataclass
import posixpath
import re
from urllib.parse import urlsplit, unquote
from .common import MAX_DEPS, digest, exact, loads, require, sha, text

PYPI = 'https://pypi.org'
NPM = 'https://registry.npmjs.org'
PY_NAME = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?\Z')
NPM_NAME = re.compile(r'(?:@[a-z0-9._-]+/)?[a-z0-9][a-z0-9._-]*\Z')
SEMVER = re.compile(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?\Z')
# Deliberately excludes markers, extras, hashes, wildcards and local identifiers.
PY_VERSION = re.compile(r'[0-9]+(?:\.[0-9]+)*(?:(?:a|b|rc)[0-9]+)?(?:\.post[0-9]+)?(?:\.dev[0-9]+)?\Z', re.I)


def name(ecosystem, value):
    require(type(value) is str and len(value) <= 214, 'UNSUPPORTED_DEPENDENCY')
    if ecosystem == 'PyPI':
        require(PY_NAME.fullmatch(value), 'UNSUPPORTED_DEPENDENCY')
        return re.sub(r'[-_.]+', '-', value).lower()
    require(ecosystem == 'npm' and NPM_NAME.fullmatch(value), 'UNSUPPORTED_DEPENDENCY')
    return value


def version(ecosystem, value):
    require(type(value) is str and len(value) <= 128
            and (PY_VERSION if ecosystem == 'PyPI' else SEMVER).fullmatch(value), 'UNSUPPORTED_VERSION')
    # PyPI versions are compared via packaging, not lexical/float comparison.
    if ecosystem == 'PyPI':
        from packaging.version import Version
        return str(Version(value))
    from semantic_version import Version
    try:
        return str(Version(value))
    except ValueError:
        require(False, 'UNSUPPORTED_VERSION')


@dataclass(frozen=True, order=True)
class Dependency:
    ecosystem: str
    name: str
    version: str
    source: str

    def as_dict(self):
        return dict(ecosystem=self.ecosystem, name=self.name, version=self.version, source=self.source)

    @property
    def key(self):
        value = self.as_dict()
        if self.ecosystem == 'PyPI':
            from packaging.utils import canonicalize_version
            value['version'] = canonicalize_version(self.version)
        return digest(value)


@dataclass(frozen=True)
class Inventory:
    nodes: tuple
    # Edges use installation locations, preserving nested versions and roots.
    locations: tuple
    edges: tuple
    manifests: tuple

    @property
    def keys(self):
        return {d.key for d in self.nodes}

    def as_dict(self):
        return {'nodes': [d.as_dict() | {'key': d.key} for d in self.nodes],
                'locations': [list(x) for x in self.locations],
                'edges': [list(x) for x in self.edges], 'manifests': list(self.manifests)}


def declaration(value, body):
    exact(value, ('complete', 'source', 'environment', 'manifest_sha256', 'direct'), 'DEPENDENCY_DECLARATION_REQUIRED')
    require(value['complete'] is True and value['manifest_sha256'] == sha(body)
            and type(value['environment']) is str and 0 < len(value['environment']) <= 100
            and type(value['direct']) is list, 'DEPENDENCY_DECLARATION_REQUIRED')
    return value


def parse_pypi(file, declared):
    d = declaration(declared, file.body)
    require(d['source'] == PYPI, 'UNSUPPORTED_SOURCE')
    deps = {}
    for line in text(file.body).splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        match = re.fullmatch(r'([A-Za-z0-9._-]+)==([^\s;]+)', line)
        require(match is not None, 'UNSUPPORTED_DEPENDENCY')
        n = name('PyPI', match[1]); v = version('PyPI', match[2])
        require(n not in deps, 'DUPLICATE_DEPENDENCY')
        deps[n] = Dependency('PyPI', n, v, PYPI)
        require(len(deps) <= MAX_DEPS, 'DEPENDENCY_LIMIT')
    direct = [name('PyPI', x) for x in d['direct']]
    require(len(set(direct)) == len(direct) and set(direct) <= set(deps), 'DEPENDENCY_GRAPH_GAP')
    # Flat complete requirements prove inventory, never a fabricated transitive graph.
    return list(deps.values()), [(n, x.key) for n, x in deps.items()], [('$root', n, 'direct') for n in direct]


def _npm_location(location):
    require(type(location) is str and 0 < len(location) <= 512 and '\\' not in location, 'DEPENDENCY_GRAPH_GAP')
    rest = location
    while rest:
        require(rest.startswith('node_modules/'), 'UNSUPPORTED_DEPENDENCY')
        rest = rest[len('node_modules/'):]
        parts = rest.split('/')
        count = 2 if parts[0].startswith('@') else 1
        name('npm', '/'.join(parts[:count]))
        rest = '/'.join(parts[count:])
    return location.split('node_modules/')[-1]


def _npm_source(url, n, v):
    require(type(url) is str and len(url) <= 2048, 'UNSUPPORTED_SOURCE')
    parts = urlsplit(url)
    require(parts.scheme == 'https' and parts.netloc == 'registry.npmjs.org'
            and not parts.query and not parts.fragment and parts.username is None
            and unquote(parts.path) == f'/{n}/-/{n.split("/")[-1]}-{v}.tgz', 'UNSUPPORTED_SOURCE')
    return NPM


def parse_npm(file, declared):
    value = loads(file.body)
    require(type(value) is dict and type(value.get('lockfileVersion')) is int
            and value['lockfileVersion'] in (2, 3) and type(value.get('packages')) is dict, 'UNSUPPORTED_LOCKFILE')
    packages = value['packages']
    require(len(packages) <= MAX_DEPS + 1, 'DEPENDENCY_LIMIT')
    root = packages.get('')
    if root is None:
        d = declaration(declared, file.body)
        require(d['source'] == NPM, 'UNSUPPORTED_SOURCE')
        # D03 tiny fixtures omit npm root metadata; trusted controller must supply it.
        root = {'dependencies': {n: '*' for n in d['direct']}}
    require(type(root) is dict, 'DEPENDENCY_GRAPH_GAP')
    deps = {}
    for location, row in packages.items():
        if location == '':
            continue
        n = _npm_location(location)
        require(type(row) is dict and row.get('link') in (None, False)
                and not any(row.get(k) for k in ('inBundle', 'bundled')), 'UNSUPPORTED_DEPENDENCY')
        require(row.get('name', n) == n, 'UNSUPPORTED_DEPENDENCY')
        v = version('npm', row.get('version'))
        deps[location] = Dependency('npm', n, v, _npm_source(row.get('resolved'), n, v))
    edges = []
    rows = dict(packages); rows[''] = root
    for location, row in rows.items():
        require(type(row) is dict, 'DEPENDENCY_GRAPH_GAP')
        for kind in ('dependencies', 'optionalDependencies', 'peerDependencies', 'devDependencies'):
            requirements = row.get(kind, {})
            require(type(requirements) is dict, 'DEPENDENCY_GRAPH_GAP')
            for target, spec in requirements.items():
                target = name('npm', target)
                require(type(spec) is str and 0 < len(spec) <= 256
                        and not any(x in spec for x in (':', '/', '\\'))
                        and not spec.startswith(('file', 'workspace', 'git', 'npm')), 'UNSUPPORTED_DEPENDENCY')
                # Node resolution searches current node_modules then each ancestor.
                parent = location
                candidates = []
                while True:
                    candidates.append((parent + '/' if parent else '') + 'node_modules/' + target)
                    if not parent:
                        break
                    parent = posixpath.dirname(parent)
                    if parent.endswith('node_modules'):
                        parent = posixpath.dirname(parent)
                found = next((p for p in candidates if p in deps), None)
                require(found is not None, 'DEPENDENCY_GRAPH_GAP')
                from semantic_version import NpmSpec, Version
                try:
                    satisfied = NpmSpec(spec).match(Version(deps[found].version))
                except ValueError:
                    satisfied = False
                require(satisfied, 'DEPENDENCY_GRAPH_GAP')
                edges.append((location or '$root', found, kind))
    return list(deps.values()), [(loc, d.key) for loc, d in deps.items()], edges


DEPENDENCY_FILES = {'package.json', 'package-lock.json', 'npm-shrinkwrap.json', 'requirements.txt',
                    'pyproject.toml', 'Pipfile', 'Pipfile.lock', 'poetry.lock', 'uv.lock',
                    'yarn.lock', 'pnpm-lock.yaml', 'bun.lock', 'bun.lockb', 'setup.py',
                    'setup.cfg', 'go.mod', 'go.sum', 'Cargo.toml', 'Cargo.lock', 'pom.xml',
                    'Gemfile', 'Gemfile.lock', 'composer.json', 'composer.lock'}


def inventory(files, declarations):
    nodes, locations, edges, manifests = [], [], [], []
    by_path = {f.path: f for f in files}
    for file in files:
        base = file.path.rsplit('/', 1)[-1]
        parent = posixpath.dirname(file.path)
        if base == 'package.json':
            lock = (parent + '/' if parent else '') + 'package-lock.json'
            require(lock in by_path, 'MISSING_LOCKFILE')
            # No scripts are inspected or executed. Exact tree/body remains bound.
            manifest = loads(file.body)
            require(type(manifest) is dict and not manifest.get('workspaces'), 'UNSUPPORTED_DEPENDENCY')
            lock_root = loads(by_path[lock].body).get('packages', {}).get('')
            require(type(lock_root) is dict, 'DEPENDENCY_GRAPH_GAP')
            for key in ('dependencies', 'devDependencies', 'optionalDependencies', 'peerDependencies'):
                require(manifest.get(key, {}) == lock_root.get(key, {}), 'MANIFEST_LOCK_MISMATCH')
        elif base in ('package-lock.json', 'requirements.txt'):
            parser = parse_npm if base == 'package-lock.json' else parse_pypi
            n, l, e = parser(file, declarations.get(file.path))
            nodes.extend(n)
            locations.extend((file.path + ':' + loc, key) for loc, key in l)
            edges.extend((file.path + ':' + a, file.path + ':' + b, kind) for a, b, kind in e)
            manifests.append({'path_digest': file.path_digest, 'oid': file.oid, 'sha256': sha(file.body),
                              'graph': 'flat_inventory_direct_edges_only' if base == 'requirements.txt' else 'resolved_locations'})
        elif base in DEPENDENCY_FILES or base.endswith(('.csproj', '.fsproj', '.lock')) or base.startswith('requirements') and base.endswith('.txt'):
            require(False, 'UNSUPPORTED_LOCKFILE')
    require(len(nodes) <= MAX_DEPS, 'DEPENDENCY_LIMIT')
    return Inventory(tuple(sorted(set(nodes))), tuple(sorted(locations)), tuple(sorted(set(edges))), tuple(manifests))


def delta(base, head, candidate):
    def compare(other):
        return {'added': sorted(other.keys - base.keys), 'removed': sorted(base.keys - other.keys),
                'retained': sorted(other.keys & base.keys)}
    return {'head': compare(head), 'candidate': compare(candidate)}
