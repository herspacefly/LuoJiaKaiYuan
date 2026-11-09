"""Signature policy regressions; no network, real keys or external tool execution."""
from pathlib import Path
import subprocess
import unittest

import verify_caddy_release as release


class ReleaseSignatureTest(unittest.TestCase):
    def test_exact_identity_and_issuer_are_required_without_insecure_flags(self):
        args = release.verify_args(Path('/tool'), Path('/bundle'), Path('/artifact'))
        self.assertEqual(args[args.index('--certificate-identity') + 1], release.IDENTITY)
        self.assertEqual(args[args.index('--certificate-oidc-issuer') + 1], release.ISSUER)
        self.assertFalse(any('insecure' in arg or 'regexp' in arg for arg in args))

    def test_connection_or_tool_failure_is_not_a_valid_negative_signature_result(self):
        for error in ('connection refused', 'timeout obtaining trusted root', 'unknown command'):
            for kind in ('identity', 'signature'):
                with self.subTest(error=error, kind=kind), self.assertRaises(release.manage.Refused):
                    release.require_rejection(subprocess.CompletedProcess([], 1, '', error), kind)

    def test_actual_identity_and_invalid_signature_diagnostics_are_accepted(self):
        release.require_rejection(subprocess.CompletedProcess([], 1, '',
            'failed to verify certificate identity: no matching CertificateIdentity found'), 'identity')
        release.require_rejection(subprocess.CompletedProcess([], 1, '',
            'failed to verify signature: invalid signature when validating ASN.1 encoded signature'), 'signature')


if __name__ == '__main__':
    unittest.main()
