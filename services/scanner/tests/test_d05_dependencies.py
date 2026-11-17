import json
import unittest
from luojia_scanner.objects import Rejected
from luojia_scanner.supply.dependencies import inventory, delta, name, NPM
from luojia_scanner.supply.input import tree
from supply_helpers import make_tree, pypi, npm, declared


def inv(value): return inventory(tree(value), value['declarations'])
def lock(value): return make_tree({'package-lock.json': json.dumps(value)})


class DependencyTests(unittest.TestCase):
    def test_pypi_normalized_exact_version_and_direct(self):
        value = pypi('De_mo==1.0.0\n')
        value['declarations']['requirements.txt']['direct'] = ['de-mo']
        result = inv(value)
        self.assertEqual(result.nodes[0].name, 'de-mo')
        self.assertEqual(result.nodes[0].version, '1.0.0')
        self.assertEqual(result.manifests[0]['graph'], 'flat_inventory_direct_edges_only')
        self.assertEqual(len(result.edges), 1)

    def test_pypi_declaration_missing_mismatch_private(self):
        for mutate in (lambda d: d.clear(), lambda d: d['requirements.txt'].update(complete=False),
                       lambda d: d['requirements.txt'].update(manifest_sha256='0' * 64),
                       lambda d: d['requirements.txt'].update(source='https://private.invalid')):
            value = pypi(); mutate(value['declarations'])
            with self.assertRaises(Rejected): inv(value)

    def test_pypi_ranges_extras_markers_include_url_duplicates(self):
        for body in ('demo>=1\n', 'demo==1.*\n', 'demo[extra]==1.0\n', 'demo==1.0;python_version>"3"\n',
                     '-r https://example.invalid/x\n', 'demo @ https://example.invalid/x\n',
                     'demo==1.0\ndemo==2.0\n', 'demo==1.0 # comment\n', '--index-url https://private.invalid\n'):
            with self.subTest(body=body), self.assertRaises(Rejected): inv(pypi(body))

    def test_npm_v2_v3_scoped_transitive_nested_and_peer(self):
        for v in (2, 3):
            value = npm(package='@scope/wrapper'); value['lockfileVersion'] = v
            value['packages']['node_modules/@scope/wrapper']['dependencies'] = {'child': '^1.0.0'}
            value['packages']['node_modules/@scope/wrapper/node_modules/child'] = {
                'version': '1.0.1', 'resolved': NPM + '/child/-/child-1.0.1.tgz'}
            result = inv(lock(value))
            self.assertEqual(len(result.nodes), 2)
            self.assertEqual(len(result.edges), 2)
            self.assertIn('package-lock.json:node_modules/@scope/wrapper/node_modules/child', [e[1] for e in result.edges])

    def test_npm_missing_root_requires_controller_declaration(self):
        value = npm(); del value['packages']['']
        raw = json.dumps(value); input = make_tree({'package-lock.json': raw})
        with self.assertRaises(Rejected): inv(input)
        input['declarations']['package-lock.json'] = declared(raw, NPM, ['demo'])
        self.assertEqual(len(inv(input).nodes), 1)

    def test_npm_source_exact_host_path_no_alias_redirect(self):
        for url in ('https://private.invalid/demo/-/demo-1.0.0.tgz', 'https://registry.npmjs.org.evil/demo/-/demo-1.0.0.tgz',
                    'https://registry.npmjs.org/demo/-/demo-1.0.1.tgz', 'http://registry.npmjs.org/demo/-/demo-1.0.0.tgz',
                    'https://registry.npmjs.org/demo/-/demo-1.0.0.tgz?q=1'):
            value = npm(); value['packages']['node_modules/demo']['resolved'] = url
            with self.subTest(url=url), self.assertRaisesRegex(Rejected, 'UNSUPPORTED_SOURCE'): inv(lock(value))

    def test_npm_missing_nested_optional_peer_is_gap(self):
        for kind in ('dependencies', 'optionalDependencies', 'peerDependencies'):
            value = npm(); value['packages']['node_modules/demo'][kind] = {'absent': '*'}
            with self.assertRaisesRegex(Rejected, 'DEPENDENCY_GRAPH_GAP'): inv(lock(value))

    def test_npm_unsupported_link_git_alias_range_and_v1(self):
        for update in ({'link': True}, {'version': '1.x'}, {'name': 'alias'}, {'inBundle': True}, {'resolved': None}):
            value = npm(); value['packages']['node_modules/demo'].update(update)
            with self.assertRaises(Rejected): inv(lock(value))
        value = npm(); value['lockfileVersion'] = 1
        with self.assertRaisesRegex(Rejected, 'UNSUPPORTED_LOCKFILE'): inv(lock(value))
        value = npm(); value['packages']['']['dependencies']['demo'] = 'git+https://example.invalid/x'
        with self.assertRaises(Rejected): inv(lock(value))

    def test_manifest_lock_mismatch_and_unsupported(self):
        value = lock(npm())
        value = make_tree({'package-lock.json': json.dumps(npm()), 'package.json': '{"dependencies":{"demo":"2.0.0"}}'})
        with self.assertRaisesRegex(Rejected, 'MANIFEST_LOCK_MISMATCH'): inv(value)
        for filename in ('yarn.lock', 'pyproject.toml', 'requirements-dev.txt', 'Cargo.toml', 'package.json'):
            with self.assertRaises(Rejected): inv(make_tree({filename: '{}'}))

    def test_base_head_candidate_removal_and_upgrade(self):
        base = inv(pypi('demo==1.0.0\n')); head = inv(pypi('demo==1.0.1\n')); candidate = inv(make_tree())
        change = delta(base, head, candidate)
        self.assertEqual(len(change['head']['added']), 1)
        self.assertEqual(len(change['head']['removed']), 1)
        self.assertEqual(change['candidate']['added'], [])
        self.assertEqual(len(change['candidate']['removed']), 1)
