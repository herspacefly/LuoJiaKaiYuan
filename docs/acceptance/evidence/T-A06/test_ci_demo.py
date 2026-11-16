"""Synthetic evidence adversaries; these tests do not execute Gitea or CI."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("ta06_ci_demo", HERE / "ci_demo.py")
ci = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ci)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.manifest = ci.read_json(ci.MANIFEST)
        self.suite = ci.read_json(ci.ROOT / (ci.PREFIX + "real-results.json"))
        self.after = ci.read_json(ci.ROOT / (ci.PREFIX + "server-after.json"))

    def rejects(self, mutate, message):
        mutate(self.suite, self.after)
        with self.assertRaisesRegex(ci.Refused, message):
            ci.verify_suite(self.suite, self.after, self.manifest)

    def test_archival_audit_does_not_claim_current_execution(self):
        result = ci.audit()
        self.assertEqual(result["result"], "PASS")
        self.assertEqual(result["mode"], "archived_evidence_audit")
        self.assertEqual(result["current_ci_execution"], "NOT_RUN")
        self.assertEqual(result["full_ac_ci"], "NOT_RUN")
        self.assertEqual(len(result["cases"]), 6)

    def test_unknown_archived_candidate_refused(self):
        self.rejects(lambda s, a: s["cases"][0]["binding"].update(head_sha="0" * 40),
                     "unknown archived candidate")

    def test_native_sha_mismatch(self):
        self.rejects(lambda s, a: s["cases"][0]["native_run"].update(head_sha="1" * 40),
                     "native/controller")

    def test_missing_coverage(self):
        self.rejects(lambda s, a: s["cases"].pop(), "coverage")

    def test_duplicate_case(self):
        self.rejects(lambda s, a: s["cases"].__setitem__(5, deepcopy(s["cases"][0])), "coverage")

    def test_workflow_content_drift(self):
        self.rejects(lambda s, a: s["cases"][0]["binding"].update(workflow_sha256="0" * 64),
                     "candidate/workflow")

    def test_tool_source_drift(self):
        self.rejects(lambda s, a: s["tool_lock"]["files"].update({"actions_suite.py": "0" * 64}),
                     "tool/source")

    def test_successful_execution_cannot_hide_cleanup_failure(self):
        self.rejects(lambda s, a: s["cases"][4].update(policy_status="pass"), "execution/cleanup/policy")

    def test_cleanup_fault_must_pause_new_jobs(self):
        self.rejects(lambda s, a: s["cases"][4].update(new_job_while_paused="ACCEPTED"), "pause/refuse/recover")

    def test_cleanup_fault_must_recover_same_environment(self):
        self.rejects(lambda s, a: s["cases"][4]["recovery"][0].update(environment_id="different"),
                     "pause/refuse/recover")

    def test_residual_container_blocks(self):
        self.rejects(lambda s, a: a.update(private_containers=["container"]), "cleanup or health")

    def test_platform_health_and_identity_required(self):
        self.rejects(lambda s, a: a["platform"]["gitea"].update(id="replaced"), "platform identity")

    def test_runner_identity_must_be_revoked(self):
        self.rejects(lambda s, a: s["cases"][0]["runner_credential_revocation"].update(result="PROCESS_EXITED"),
                     "identity not revoked")

    def test_native_logs_bound_to_exact_sha(self):
        self.rejects(lambda s, a: s["cases"][0]["native_log"].update(contains_head_sha=False), "log binding")

    def test_scan_cannot_be_marked_green(self):
        self.rejects(lambda s, a: s["cases"][0]["scanners"].update(secret="PASS"), "scan/model/gate")

    def test_container_cannot_get_forbidden_path(self):
        self.rejects(lambda s, a: s["cases"][0].update(sample_log=json.dumps({"identity": {"uid": 0, "gid": 0}})),
                     "sample isolation")

    def test_admission_denial_must_precede_execution(self):
        self.rejects(lambda s, a: s["admission_negatives"][0].update(containers_created=1), "before execution")

    def test_two_job_queue_required(self):
        self.rejects(lambda s, a: s.update(two_job_queue=[]), "two-job queue")

    def test_offline_runner_proof_required(self):
        self.rejects(lambda s, a: s["cases"][0]["runner_before_start"][0].update(status="online"),
                     "queue/offline")

    def test_partial_this_run_inputs_refused(self):
        with self.assertRaisesRegex(ci.Refused, "all current"):
            ci.audit(suite_path=ci.ROOT / (ci.PREFIX + "real-results.json"))

    def receipt_fixture(self, folder):
        now = datetime.now(timezone.utc)
        stamp = lambda minutes: (now - timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")
        self.suite["finished_at_utc"] = stamp(2)
        self.after["recorded_at_utc"] = stamp(1)
        self.suite['tool_lock'] = deepcopy(ci.expected_tool_lock(self.manifest, True))
        self.after['source_files'] = deepcopy(self.suite['tool_lock']['files'])
        self.suite['fixture']['name'] = 'luojia-tb05-fixture-' + 'a' * 10
        self.suite['fixture']['network'] = {'id': 'b' * 64,
                                          'name': self.suite['fixture']['name'] + '-network',
                                          'driver': 'bridge', 'internal': False,
                                          'role': 'trusted-fixture-control-plane-ingress',
                                          'host_binding_ipv4': '127.0.0.1'}
        self.suite['fixture_cleanup']['network_removed'] = True
        pr = next(case for case in self.suite['cases'] if case['case'] == 'pull-request-success')
        pr['pre_pr_queue_flush'] = {'stage': 'head-push-before-pr-create', 'result': 'PASS',
                                    'timeout_seconds': 30, 'blocking': True,
                                    'head_sha': pr['binding']['head_sha'],
                                    'command': ['manager', 'flush-queues', '--timeout', '30s']}
        suite_path, after_path = folder / "suite.json", folder / "after.json"
        suite_path.write_text(json.dumps(self.suite))
        after_path.write_text(json.dumps(self.after))
        receipt = {"version": "ta06-ci-collection-v1", "transport": "workbench",
                   "source_commit": self.manifest["dependency_sources"]["T-B05"],
                   "command_or_step": "actions_suite.py --report /tmp/suite; collect_server.py --suite-report /tmp/suite --output /tmp/after",
                   "suite_exit_code": 0, "after_exit_code": 0,
                   "suite_report_sha256": ci.digest(suite_path), "after_report_sha256": ci.digest(after_path),
                   "runtime_source_files": self.suite['tool_lock']['files'],
                   'source_revision': self.manifest['current_revision']['version'],
                   'source_manifest_sha256': ci.digest(ci.MANIFEST),
                   'fixture_networks_after': [],
                   "started_at_utc": stamp(3), "collected_at_utc": stamp(.5)}
        receipt_path = folder / "receipt.json"
        receipt_path.write_text(json.dumps(receipt))
        return receipt, suite_path, after_path, receipt_path

    def test_fresh_control_plane_report_accepted_as_evidence(self):
        # Synthetic trusted-collector protocol test, not real this-run execution.
        with tempfile.TemporaryDirectory() as folder:
            _, suite, after, receipt = self.receipt_fixture(Path(folder))
            with patch.object(ci, 'check_revision_review'):
                result = ci.audit(suite_path=suite, after_path=after, receipt_path=receipt)
            self.assertEqual(result["mode"], "this_run_control_plane_report_audit")
            self.assertEqual(result["current_ci_execution"], "PASS")
            self.assertEqual(result["full_ac_ci"], "NOT_RUN")

    def test_stale_report_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            receipt, suite, after, _ = self.receipt_fixture(Path(folder))
            receipt["started_at_utc"] = "2020-01-01T00:00:00Z"
            with self.assertRaisesRegex(ci.Refused, "stale"):
                ci.check_current_receipt(receipt, suite, after, self.suite, self.after, self.manifest)

    def test_receipt_hash_mismatch_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            receipt, suite, after, _ = self.receipt_fixture(Path(folder))
            receipt["suite_report_sha256"] = "0" * 64
            with self.assertRaisesRegex(ci.Refused, "bytes mismatch"):
                ci.check_current_receipt(receipt, suite, after, self.suite, self.after, self.manifest)

    def test_failed_collector_exit_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            receipt, suite, after, _ = self.receipt_fixture(Path(folder))
            receipt["after_exit_code"] = 1
            with self.assertRaisesRegex(ci.Refused, "bytes mismatch"):
                ci.check_current_receipt(receipt, suite, after, self.suite, self.after, self.manifest)

    def test_current_fixture_network_must_be_identified_loopback_bound_and_removed(self):
        with tempfile.TemporaryDirectory() as folder:
            self.receipt_fixture(Path(folder))
            for mutate in (
                lambda: self.suite['fixture_cleanup'].update(network_removed=False),
                lambda: self.suite['fixture']['network'].update(internal=True),
                lambda: self.suite['fixture']['network'].update(name='bridge'),
                lambda: self.suite['fixture']['network'].update(host_binding_ipv4='0.0.0.0'),
            ):
                original = deepcopy(self.suite)
                mutate()
                with self.assertRaises(ci.Refused):
                    ci.verify_suite(self.suite, self.after, self.manifest, current=True)
                self.suite = original

    def test_current_receipt_cannot_hide_retained_fixture_network(self):
        with tempfile.TemporaryDirectory() as folder:
            receipt, suite, after, _ = self.receipt_fixture(Path(folder))
            receipt['fixture_networks_after'] = ['leftover-network']
            with self.assertRaisesRegex(ci.Refused, 'manifest not bound'):
                ci.check_current_receipt(receipt, suite, after, self.suite, self.after, self.manifest)

    def test_current_pr_requires_the_precise_positive_blocking_preparation_barrier(self):
        with tempfile.TemporaryDirectory() as folder:
            self.receipt_fixture(Path(folder))
            pr = next(case for case in self.suite['cases'] if case['case'] == 'pull-request-success')
            original = deepcopy(pr['pre_pr_queue_flush'])
            for mutation in ({'blocking': False}, {'timeout_seconds': -1}, {'head_sha': '0' * 40},
                             {'command': ['manager', 'flush-queues', '--non-blocking']}):
                with self.subTest(mutation=mutation):
                    pr['pre_pr_queue_flush'] = {**original, **mutation}
                    with self.assertRaisesRegex(ci.Refused, 'preparation queue barrier'):
                        ci.verify_suite(self.suite, self.after, self.manifest, current=True)

    def test_source_drift_detected_from_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for category in ("sources", "evidence"):
                for relative in self.manifest[category]:
                    destination = root / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes((ci.ROOT / relative).read_bytes())
            historical = root / self.manifest['historical_manifest']['path']
            historical.parent.mkdir(parents=True, exist_ok=True)
            historical.write_bytes((ci.ROOT / self.manifest['historical_manifest']['path']).read_bytes())
            (root / "infra/runner/actions_suite.py").write_text("changed")
            with self.assertRaisesRegex(ci.Refused, "bytes changed"):
                ci.check_prerequisites(root, self.manifest)

    def test_missing_non_author_review_blocks(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for category in ("sources", "evidence"):
                for relative in self.manifest[category]:
                    destination = root / relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes((ci.ROOT / relative).read_bytes())
            historical = root / self.manifest['historical_manifest']['path']
            historical.parent.mkdir(parents=True, exist_ok=True)
            historical.write_bytes((ci.ROOT / self.manifest['historical_manifest']['path']).read_bytes())
            handoff_path = root / ci.B04
            handoff = ci.read_json(handoff_path)
            handoff["reviews"] = []
            handoff_path.write_text(json.dumps(handoff))
            self.manifest["evidence"][ci.B04] = ci.digest(handoff_path)
            # V2 also binds the complete immutable historical manifest: replacing
            # a dependency approval cannot be legitimized by changing one hash.
            with self.assertRaisesRegex(ci.Refused, "historical fixture fields changed|non-author"):
                ci.check_prerequisites(root, self.manifest)

    def test_historical_manifest_is_preserved_with_exact_original_lock(self):
        old = ci.read_json(ci.ROOT / self.manifest['historical_manifest']['path'])
        self.assertEqual(ci.digest(ci.ROOT / self.manifest['historical_manifest']['path']),
                         self.manifest['historical_manifest']['sha256'])
        self.assertEqual(old['tool_lock'], self.manifest['tool_lock'])
        self.assertNotEqual(ci.expected_tool_lock(self.manifest, True)['files']['actions_suite.py'],
                            old['tool_lock']['files']['actions_suite.py'])

    def test_current_revision_needs_non_author_manifest_and_source_bound_review(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            relatives = set(ci.revision_sources(self.manifest)) | {
                'docs/acceptance/evidence/T-A06/ci_demo.py', 'docs/acceptance/evidence/T-A06/collect_ci.py',
                str(ci.MANIFEST.relative_to(ci.ROOT))}
            for relative in relatives:
                destination = root / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes((ci.ROOT / relative).read_bytes())
            record = root / self.manifest['current_revision']['review_path']
            record.write_text(json.dumps({'decision': 'pending'}))
            with self.assertRaisesRegex(ci.Refused, 'non-author review'):
                ci.check_revision_review(root, self.manifest)
            review = {'version': 'ta06-ci-revision-review-v1', 'revision': self.manifest['current_revision']['version'],
                      'decision': 'approved', 'non_author': True, 'reviewer': 'synthetic protocol reviewer',
                      'manifest_sha256': ci.digest(root / ci.MANIFEST.relative_to(ci.ROOT)),
                      'source_sha256': ci.revision_review_sources(root, self.manifest)}
            record.write_text(json.dumps(review))
            ci.check_revision_review(root, self.manifest)
            for change in [{'non_author': False}, {'manifest_sha256': '0' * 64}, {'source_sha256': {}}]:
                record.write_text(json.dumps({**review, **change}))
                with self.assertRaisesRegex(ci.Refused, 'non-author review'):
                    ci.check_revision_review(root, self.manifest)

    def test_extra_unreviewed_source_delta_is_refused(self):
        changed = deepcopy(self.manifest)
        changed['current_revision']['source_deltas']['infra/runner/actions_demo.py'] = {
            'before_sha256': changed['sources']['infra/runner/actions_demo.py'], 'after_sha256': '0' * 64}
        with self.assertRaisesRegex(ci.Refused, 'revision scope'):
            ci.check_prerequisites(ci.ROOT, changed, current=False)

    def test_duplicate_json_keys_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "duplicate.json"
            source.write_text('{"result":"PASS","result":"FAIL"}')
            with self.assertRaisesRegex(ci.Refused, "duplicate"):
                ci.read_json(source)

    def test_native_page_must_match_repository_and_run(self):
        self.rejects(lambda s, a: s["cases"][0]["native_run"].update(html_url="http://example.invalid"), "page")

    def test_reused_environment_refused(self):
        self.rejects(lambda s, a: s["cases"][1].update(environment_id=s["cases"][0]["environment_id"]),
                     "environment or candidate reused")


if __name__ == "__main__":
    unittest.main()
