"""Reject changed retained inputs before any real scanner preparation."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import verify_profile_rescan as rescan


class ProfileRescanTests(unittest.TestCase):
    def test_d05_pass_keeps_separate_secret_aggregate_unknown(self):
        value = {'binding': {'head_sha': 'fixed'}}
        native = {'input_digest': rescan.digest(value), 'binding_digest': rescan.digest(value['binding']),
                  'd05_coverage': 'complete', 'd05_verdict': 'pass', 'verdict': 'unknown',
                  'profile_digest': 'approved-pin', 'profile_approved': True,
                  'checks': {kind: {'verdict': 'pass'} for kind in ('sast', 'sca', 'malicious_package')}}
        outcome = {'execution': {'status': 'succeeded'}, 'cleanup': {'status': 'clean'},
                   'policy_status': 'unknown', 'report': {'report': native}}
        rescan.verify_rescan(outcome, value, 'approved-pin')
        self.assertEqual(native['verdict'], 'unknown')
        for kind in ('sast', 'sca', 'malicious_package'):
            native['checks'][kind]['verdict'] = 'unknown'
            with self.assertRaisesRegex(ValueError, 'did not pass'):
                rescan.verify_rescan(outcome, value, 'approved-pin')
            native['checks'][kind]['verdict'] = 'pass'

    def test_changed_packet_previous_candidate_and_snapshot_pins_refused(self):
        for change in ('packet', 'candidate', 'pins'):
            with self.subTest(change=change), TemporaryDirectory() as folder:
                root = Path(folder)
                value = {'binding': {key: 'fixed' for key in (
                    'instance_id', 'repository_id', 'pr_number', 'head_sha', 'base_sha', 'candidate_tree_oid')}}
                snapshots = {'vulnerability': {'fixed': 1}, 'malicious_package': {'fixed': 2}}
                pins = {key: rescan.digest(item) for key, item in snapshots.items()}
                assignment = {'value': value, 'snapshots': snapshots, 'pins': pins}
                native = {'input_digest': rescan.digest(value), 'binding_digest': rescan.digest(value['binding'])}
                previous = {'candidate': dict(value['binding']), 'd05_jobs': {
                    kind: {'report': {'report': native}} for kind in ('sast', 'sca')}}
                if change == 'packet':
                    value['binding']['head_sha'] = 'changed'
                elif change == 'candidate':
                    previous['candidate']['head_sha'] = 'changed'
                else:
                    pins = {**pins, 'vulnerability': '0' * 64}
                for name, item in [('assignment', assignment), ('previous', previous), ('pins', {'snapshot_pins': pins})]:
                    (root / name).write_text(json.dumps(item))
                with patch.object(rescan, 'git', side_effect=[b'a' * 40, b'']), \
                        patch.object(rescan, 'prepare_d05', side_effect=AssertionError('must not prepare a job')):
                    with self.assertRaisesRegex(ValueError, 'candidate|intelligence'):
                        rescan.verify(root / 'assignment', root / 'previous', root / 'pins', root / 'report')
                self.assertFalse((root / 'report').exists())
