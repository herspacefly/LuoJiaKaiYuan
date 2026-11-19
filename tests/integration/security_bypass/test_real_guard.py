"""Guard regression: a low execution disk must stop before fixture startup."""
from contextlib import redirect_stderr
import io
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import run_real


class RealGuardTests(unittest.TestCase):
    def test_D09_32_low_disk_refuses_both_gate_modes_before_fixture(self):
        for mode in ('gate-confirmed', 'gate-unknown'):
            with self.subTest(mode=mode), patch.object(run_real, 'ROOT', Path('/tmp/luojia-c08-native-guard')), \
                    patch.object(run_real.os, 'getuid', return_value=0), \
                    patch.object(run_real.subprocess, 'run', return_value=SimpleNamespace(returncode=0)), \
                    patch.object(run_real.os, 'statvfs', return_value=SimpleNamespace(f_bavail=255, f_frsize=1024**2)), \
                    patch.object(run_real, 'gate_suite') as suite, \
                    patch('sys.argv', ['run_real.py', '--allow-disposable-write', '--suite', mode,
                                       '--official', '/synthetic-metadata', '--official-pins', '/synthetic-pins',
                                       '--report', '/tmp/d09-guard-does-not-create-report.json']), \
                    redirect_stderr(io.StringIO()) as error:
                with self.assertRaises(SystemExit) as caught:
                    run_real.main()
                self.assertEqual(caught.exception.code, 2)
                self.assertIn('less than 256 MiB', error.getvalue())
                suite.assert_not_called()
