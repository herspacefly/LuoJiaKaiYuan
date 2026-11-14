"""Safety regressions for the operator harness; no real service is contacted."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

import run


class HarnessSafetyTests(unittest.TestCase):
    def test_startup_diagnostics_include_safe_state_and_errno_without_exception_text(self):
        message = ('disposable collaboration stack startup failed; category=container-unhealthy; '
                   'service states=[{"Service":"caddy","State":"running","Health":"unhealthy",'
                   '"ExitCode":0,"private":"SYNTHETIC_SECRET"}]; diagnostic=SYNTHETIC_SECRET')
        errors = [run.b03.manage.Refused(message), urllib.error.URLError(OSError(111, 'SYNTHETIC_SECRET'))]
        with tempfile.TemporaryDirectory() as folder:
            for error in errors:
                report = Path(folder) / 'result.json'
                def fail(fresh):
                    fresh['phase'] = 'startup'
                    raise error
                with patch.object(run, 'git_value', side_effect=['a' * 40, '']), \
                     patch.object(run, 'input_hashes', return_value={}), \
                     patch.object(run, 'execute', side_effect=fail), redirect_stdout(io.StringIO()):
                    self.assertEqual(run.main(['--allow-disposable-write', '--report', str(report)]), 1)
                data = json.loads(report.read_text())
                self.assertNotIn('SYNTHETIC_SECRET', report.read_text())
                if isinstance(error, run.b03.manage.Refused):
                    self.assertEqual(data['startup_category'], 'container-unhealthy')
                    self.assertEqual(data['startup_service_states'][0]['Health'], 'unhealthy')
                else:
                    self.assertEqual(data['transport_errno'], 111)

    def test_failure_invalidates_old_success_without_exporting_exception_text(self):
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / 'result.json'
            report.write_text('{"result":"PASS","checks":[{"id":"old"}]}')
            def fail(fresh):
                self.assertEqual(json.loads(report.read_text())['result'], 'FAIL')
                raise ValueError('SYNTHETIC_SECRET_MUST_NOT_BE_REPORTED')
            with patch.object(run, 'git_value', side_effect=['a' * 40, '']), \
                 patch.object(run, 'input_hashes', return_value={}), \
                 patch.object(run, 'execute', side_effect=fail), redirect_stdout(io.StringIO()):
                self.assertEqual(run.main(['--allow-disposable-write', '--report', str(report)]), 1)
            text = report.read_text()
            data = json.loads(text)
            self.assertEqual(data['result'], 'FAIL')
            self.assertEqual(data['checks'], [])
            self.assertEqual(data['error_type'], 'ValueError')
            self.assertNotIn('SYNTHETIC_SECRET', text)

    def test_only_fixed_error_codes_are_exported(self):
        with tempfile.TemporaryDirectory() as folder:
            for message, expected in [('D02_FIXTURE_INVALID', 'D02_FIXTURE_INVALID'),
                                      ('HTTP /token/SYNTHETIC_SECRET', None)]:
                report = Path(folder) / 'result.json'
                with patch.object(run, 'git_value', side_effect=['a' * 40, '']), \
                     patch.object(run, 'input_hashes', return_value={}), \
                     patch.object(run, 'execute', side_effect=run.b03.manage.Refused(message)), redirect_stdout(io.StringIO()):
                    self.assertEqual(run.main(['--allow-disposable-write', '--report', str(report)]), 1)
                self.assertEqual(json.loads(report.read_text()).get('error_code'), expected)

    def test_cli_cannot_target_an_existing_server(self):
        with patch.object(run, 'execute') as execute:
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                run.main(['--report', '/unused', '--url', 'https://example.invalid'])
            execute.assert_not_called()

    def test_report_symlink_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'preserve.json'
            target.write_text('preserve existing evidence')
            link = Path(folder) / 'report.json'
            link.symlink_to(target)
            with self.assertRaises(run.b03.manage.Refused):
                run.b03.write_report(link, {'result': 'FAIL'})
            self.assertEqual(target.read_text(), 'preserve existing evidence')


if __name__ == '__main__':
    unittest.main()
