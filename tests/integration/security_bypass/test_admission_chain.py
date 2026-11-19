"""Reuse the D04 RPC -> fixed-task gate -> HTTP bridge adversarial suite.

Only local trusted wire builders and a controller double execute. No job runs.
"""
import importlib.util
import bootstrap

spec = importlib.util.spec_from_file_location(
    'd09_admission_composition', bootstrap.ROOT / 'tests/integration/ci_isolation/test_admission.py')
admission = importlib.util.module_from_spec(spec)
spec.loader.exec_module(admission)


class AdmissionChainTests(admission.AdmissionCompositionTests):
    """D09-23..29: scope, fork, workflow/cache/artifacts, wire secrets and replay."""
