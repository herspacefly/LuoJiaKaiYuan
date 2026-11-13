"""Operator-harness safety regressions; no daemon, network, or fixture execution."""
import importlib.util
import json
from pathlib import Path
import subprocess
import hashlib
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('c07_server', Path(__file__).resolve().parents[1]/'server_experiment.py')
s = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(s)


def completed(out, code=0):
    return subprocess.CompletedProcess([], code, out, b'')

class ServerExperimentTests(unittest.TestCase):
    def test_wrong_daemon_rejected_before_mutation(self):
        task = s.Experiment('expected', '/missing')
        with patch.object(task, 'validate_admission'), patch.object(task, 'docker', return_value=completed(json.dumps({'ID':'other'}).encode())) as command:
            with self.assertRaisesRegex(s.Refused, 'WRONG_DAEMON_ID'):
                task.preflight()
            self.assertEqual(command.call_count, 1)
            self.assertEqual(command.call_args.args[0][0], 'info')

    def test_wrong_runtime_root_rejected(self):
        task = s.Experiment('expected', '/missing')
        info = {'ID':'expected', 'DockerRootDir':'/var/lib/docker'}
        with patch.object(task, 'validate_admission'), patch.object(task, 'docker', return_value=completed(json.dumps(info).encode())):
            with self.assertRaisesRegex(s.Refused, 'WRONG_DAEMON_ROOT'):
                task.preflight()

    def test_finally_cleans_even_after_test_failure(self):
        task = s.Experiment('expected', '/missing')
        def cleanup():
            task.report['cleanup']={'result':'PASS'}
        with patch.object(task, 'preflight'), patch.object(task, 'start', side_effect=s.Refused('TEST_FAILURE')), patch.object(task, 'cleanup', side_effect=cleanup) as clean:
            report = task.run()
        clean.assert_called_once()
        self.assertEqual(report['result'], 'FAIL')
        self.assertEqual(report['code'], 'TEST_FAILURE')
        self.assertEqual(report['cleanup']['result'], 'PASS')

    def test_cleanup_never_removes_wrong_owner(self):
        task = s.Experiment('expected', '/missing')
        task.created=True
        task.creation_attempted=True
        inspect=[{'Config':{'Labels':{s.LABEL:'foreign'}}, 'Image':s.IMAGE}]
        with patch.object(task, 'docker', side_effect=[completed((task.name+'\n').encode()),completed(json.dumps(inspect).encode())]) as command:
            with self.assertRaisesRegex(s.Refused, 'CLEANUP_OWNER_MISMATCH'):
                task.cleanup()
            self.assertEqual(command.call_count, 2)
            self.assertEqual(command.call_args.args[0][0], 'inspect')

    def test_curl_credentials_use_stdin_config_not_args(self):
        task=s.Experiment('expected','/missing')
        with patch.object(task, 'execute', return_value=completed(b'{"id":7}\n200')) as command:
            self.assertEqual(task.api('GET','/api/v1/user'), (200,{'id':7}))
        args=command.call_args
        self.assertEqual(args.args[0], ['curl','--config','-'])
        password=task.passwords['c07-writer']
        self.assertNotIn(password, repr(args.args))
        self.assertIn(password.encode(), args.kwargs['data'])

    def test_probe_hook_and_race_are_fixed_and_bounded(self):
        self.assertIn(s.DENY, s.fixed_hook())
        self.assertIn('merge-base --is-ancestor', s.fixed_hook())
        self.assertIn('"$count" -le 100', s.race_hook())
        self.assertNotIn('eval ', s.fixed_hook()+s.race_hook())
        self.assertNotIn('curl ', s.fixed_hook()+s.race_hook())


    def test_missing_external_admission_blocks_even_before_info(self):
        task = s.Experiment('expected', '/missing')
        with patch.object(task, 'docker') as docker:
            with self.assertRaisesRegex(s.Refused,'ADMISSION_REQUIRED'):
                task.preflight()
            docker.assert_not_called()

    def test_create_timeout_still_checks_and_cleans_exact_owned_container(self):
        task=s.Experiment('expected','/missing')
        with patch.object(task,'docker',side_effect=s.Refused('SIMULATED_CREATE_TIMEOUT')):
            with self.assertRaises(s.Refused):
                task.start()
        self.assertTrue(task.creation_attempted)
        self.assertFalse(task.created)
        details=[{'Config':{'Labels':{s.LABEL:s.OWNER}},'Image':s.IMAGE}]
        with patch.object(task,'docker',side_effect=[completed((task.name+'\n').encode()),completed(json.dumps(details).encode()),completed(b''),completed(b'')]) as docker:
            task.cleanup()
        self.assertEqual(task.report['cleanup']['result'],'PASS')
        self.assertEqual(docker.call_args_list[2].args[0], ['rm','--force',task.name])

    def test_external_admission_binds_source_fixture_and_review_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            temp=Path(temp);pack=temp/'fixture.pack';pack.write_bytes(b'trusted synthetic pack')
            review=temp/'review.md';review.write_text('Independent source review, test-only')
            admission=temp/'admission.json'
            value={'version':'c07-server-admission.1','approved':True,
                   'scope':'single-server-fixed-inert-capability-experiment', 'daemon_id':'expected',
                   'image_id':s.IMAGE,'source_sha256':hashlib.sha256(Path(s.__file__).read_bytes()).hexdigest(),
                   'fixture_pack_sha256':hashlib.sha256(pack.read_bytes()).hexdigest(),
                   'reviewer':'test-only independent reviewer','review_record':str(review),
                   'review_record_sha256':hashlib.sha256(review.read_bytes()).hexdigest()}
            admission.write_text(json.dumps(value));admission.chmod(0o600)
            task=s.Experiment('expected',pack,admission);task.validate_admission()
            pack.write_bytes(b'different')
            with self.assertRaisesRegex(s.Refused,'ADMISSION_FIXTURE_DRIFT'):
                task.validate_admission()

    def test_api_path_newline_rejected(self):
        with self.assertRaisesRegex(s.Refused,'BAD_API_PATH'):
            s.curl_config('GET','/api/v1/user\nurl=evil','user','synthetic')

if __name__=='__main__':
    unittest.main()
