import base64
from copy import deepcopy
import unittest
from luojia_scanner.objects import Rejected, oid_for
from luojia_scanner.supply.common import loads
from luojia_scanner.supply.input import packet, tree
from supply_helpers import make_tree, packet as fixture


class InputTests(unittest.TestCase):
    def test_nested_tree_hash_and_safe_special_names(self):
        value = make_tree({'nested/空 格;$(data).txt': 'inert', '-option.txt': 'inert'})
        files = tree(value)
        self.assertEqual(len(files), 2)
        self.assertEqual(packet(fixture(head=value))['candidate'], files)

    def test_paths_rejected_before_parser(self):
        for name in ('../x', '/abs', 'a//b', 'a/./b', '.git/config', 'x\\y', 'C:/x', 'a\0b', 'a\nb'):
            with self.subTest(name=name):
                value = make_tree({'safe.txt': 'inert'})
                value['files'][0]['path'] = name
                with self.assertRaisesRegex(Rejected, 'INVALID_PATH'):
                    tree(value)

    def test_symlink_submodule_and_unknown_modes(self):
        for mode in ('120000', '160000', '40000'):
            value = make_tree({'a.txt': 'inert'})
            value['files'][0]['mode'] = mode
            with self.subTest(mode=mode), self.assertRaisesRegex(Rejected, 'UNSUPPORTED_MODE'):
                tree(value)

    def test_content_and_tree_integrity(self):
        for mutation, code in ((lambda x: x['files'][0].update(data=base64.b64encode(b'changed').decode()), 'OBJECT_HASH'),
                               (lambda x: x.update(tree_oid='1' * 40), 'TREE_HASH'),
                               (lambda x: x['files'].append(deepcopy(x['files'][0])), 'DUPLICATE_PATH')):
            value = make_tree({'a.py': 'pass'})
            mutation(value)
            with self.assertRaisesRegex(Rejected, code): tree(value)

    def test_unsupported_binary_large_invalid_utf8(self):
        for raw in (b'\0binary', b'\xff', b'x' * (1048576 + 1)):
            with self.assertRaises(Rejected): tree(make_tree({'a.txt': raw}))

    def test_binding_candidate_and_protocol(self):
        value = fixture()
        value['binding']['candidate_tree_oid'] = '9' * 40
        with self.assertRaisesRegex(Rejected, 'INVALID_BINDING'): packet(value)
        value = fixture(); value['extra'] = True
        with self.assertRaises(Rejected): packet(value)

    def test_duplicate_json_nan_and_bounded_wire(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'"' + b'x' * 1048576):
            with self.assertRaises(Rejected): loads(raw)

    def test_incomplete_declared_paths(self):
        value = make_tree(); value['declarations']['not-in-tree'] = {}
        with self.assertRaisesRegex(Rejected, 'INVALID_DECLARATION'): tree(value)

    def test_c04_initial_scan_has_no_base_and_cannot_fabricate_pr_comparison(self):
        value = fixture(); value['binding'].update(base_sha=None, pr_number=None); value['reason'] = 'initial'
        self.assertEqual(packet(value)['base'], ())
        value['base'] = make_tree({'a.txt': 'inert'})
        with self.assertRaisesRegex(Rejected, 'INVALID_BINDING'): packet(value)
