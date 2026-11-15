#!/usr/bin/env python3
"""Read-only T-A06 CI evidence verification; never executes a job or opens a service.

The default verifies archived B04/B05 evidence and explicitly leaves this-run CI
NOT_RUN. Current results require all three reports collected from the reviewed
suite by the trusted Workbench operator. A receipt is an audit record, not a
signature or an authorization token. Do not accept arbitrary uploaded reports.
"""
import argparse
import copy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "approved-fixtures.json"
B04 = "docs/planning/ai-handoffs/T-B04/handoff.json"
B05 = "docs/planning/ai-handoffs/T-B05/handoff.json"
PREFIX = "docs/acceptance/evidence/T-B05/"
HEX40 = re.compile(r"[a-f0-9]{40}\Z")
HEX64 = re.compile(r"[a-f0-9]{64}\Z")
EXPECTED = {
    "success": ("success", "push", "succeeded", "clean", "success", "pass"),
    "failure": ("failure", "push", "failed", "clean", "failure", "deny"),
    "timeout": ("sleep", "push", "timed_out", "clean", "failure", "deny"),
    "cancel": ("sleep", "push", "cancelled", "clean", "cancelled", "deny"),
    "cleanup-failure": ("success", "push", "succeeded", "failed", "failure", "deny"),
    "pull-request-success": ("success", "pull_request", "succeeded", "clean", "success", "pass"),
}


class Refused(ValueError):
    """Missing or inconsistent evidence must not produce a pass."""


def require(value, message):
    if not value:
        raise Refused(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    path = Path(path)
    require(path.is_file() and path.stat().st_size <= 16 * 1024**2,
            "missing or oversized JSON input")
    def unique_pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    try:
        result = json.loads(path.read_text(), object_pairs_hook=unique_pairs)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise Refused("unreadable JSON input") from exc
    require(isinstance(result, dict), "JSON object required")
    return result


def utc(value):
    require(isinstance(value, str) and value.endswith("Z"), "UTC Z timestamp required")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise Refused("invalid UTC timestamp") from exc


def repository_file(root, relative):
    require(isinstance(relative, str), "invalid path")
    path = Path(relative)
    require(not path.is_absolute() and ".." not in path.parts, "unsafe repository path")
    resolved = (root / path).resolve()
    require(resolved.is_relative_to(root.resolve()) and resolved.is_file(), "missing source or evidence")
    return resolved


def revision_sources(manifest):
    if manifest.get('version') == 'ta06-ci-fixtures-v2':
        return manifest['current_revision']['sources']
    return manifest['sources']


def expected_tool_lock(manifest, current=False):
    if current and manifest.get('version') == 'ta06-ci-fixtures-v2':
        return manifest['current_revision']['tool_lock']
    return manifest['tool_lock']


def revision_review_sources(root, manifest):
    result = dict(revision_sources(manifest))
    for relative in ('docs/acceptance/evidence/T-A06/ci_demo.py',
                     'docs/acceptance/evidence/T-A06/collect_ci.py'):
        result[relative] = digest(repository_file(root, relative))
    return result


def check_revision_review(root, manifest):
    if manifest.get('version') != 'ta06-ci-fixtures-v2':
        return
    revision = manifest['current_revision']
    review = read_json(repository_file(root, revision['review_path']))
    require(review.get('version') == 'ta06-ci-revision-review-v1' and
            review.get('decision') == 'approved' and review.get('non_author') is True and
            isinstance(review.get('reviewer'), str) and bool(review['reviewer']) and
            review.get('revision') == revision['version'] and
            review.get('manifest_sha256') == digest(repository_file(root, str(MANIFEST.relative_to(ROOT)))) and
            review.get('source_sha256') == revision_review_sources(root, manifest),
            'missing matching non-author review for current CI revision')


def check_prerequisites(root, manifest, *, current=True):
    require(manifest.get("version") in {"ta06-ci-fixtures-v1", "ta06-ci-fixtures-v2"}, "unknown fixture manifest")
    if manifest['version'] == 'ta06-ci-fixtures-v2':
        historical_path = repository_file(root, manifest['historical_manifest']['path'])
        require(digest(historical_path) == manifest['historical_manifest']['sha256'], 'historical fixture manifest changed')
        historical = read_json(historical_path)
        require(historical.get('version') == 'ta06-ci-fixtures-v1' and
                all(manifest.get(key) == value for key, value in historical.items() if key != 'version'),
                'historical fixture fields changed')
        revision = manifest['current_revision']
        require(revision.get('version') == 'ta06-ci-lifecycle-fix-v1' and
                set(revision['sources']) == set(manifest['sources']) and
                set(revision['source_deltas']) == {'infra/runner/actions_suite.py'},
                'unrecognized current CI revision scope')
        for relative, previous in manifest['sources'].items():
            delta = revision['source_deltas'].get(relative)
            require(revision['sources'][relative] == (delta['after_sha256'] if delta else previous) and
                    (delta is None or delta['before_sha256'] == previous), 'current source delta mismatch')
        lock = copy.deepcopy(manifest['tool_lock'])
        lock['files']['actions_suite.py'] = revision['sources']['infra/runner/actions_suite.py']
        require(revision['tool_lock'] == lock, 'unrecognized current tool lock changes')
    for category in ("sources", "evidence"):
        require(manifest.get(category), "empty fixture manifest")
        values = revision_sources(manifest) if category == 'sources' else manifest[category]
        for relative, sha in values.items():
            require(HEX64.fullmatch(sha) and digest(repository_file(root, relative)) == sha,
                    "reviewed " + category + " bytes changed: " + relative)
    for task, path in (("T-B04", B04), ("T-B05", B05)):
        handoff = read_json(repository_file(root, path))
        source = manifest["dependency_sources"][task]
        require(handoff["task_id"] == task and handoff["source_commit"] == source,
                "dependency source mismatch")
        require(handoff["status"] == "done" and
                all(handoff["readiness"].get(x) is True for x in
                    ("implementation_ready", "integration_ready", "acceptance_ready")),
                "dependency not ready: " + task)
        approved = [review for review in handoff["reviews"]
                    if review.get("decision") == "approved" and
                    review.get("source_commit") == source and
                    "AI" in review.get("reviewer", "") and
                    review.get("record") in manifest["evidence"]]
        require(approved, "missing recorded non-author technical review: " + task)
    basic = read_json(repository_file(root, "docs/acceptance/evidence/T-B04/shared-demo/cohost-suite.json"))
    require(basic.get("ok") is True and basic.get("platform_unchanged_and_healthy") is True and
            basic.get("remaining_owned_containers") == 0 and
            basic.get("source_commit") == manifest["dependency_sources"]["T-B04"] and
            basic.get("admission", {}).get("admitted") is True,
            "B04 fixed harmless probe not complete")
    require(len(basic.get("runs", [])) == 5 and
            all(run.get("cleanup", {}).get("status") == "clean" and
                run["cleanup"].get("residue") is False for run in basic["runs"]),
            "B04 cleanup not complete")
    if current:
        check_revision_review(root, manifest)


def verify_suite(suite, after, manifest, *, current=False):
    require(suite.get("version") == "tb05-real-actions-suite-v1" and suite.get("result") == "PASS",
            "suite incomplete or failed")
    require(suite.get("scope") == "single-server fixed harmless samples", "scope drift")
    tool_lock = expected_tool_lock(manifest, current)
    require(suite.get("tool_lock") == tool_lock, "reviewed tool/source lock changed")
    require(after.get("source_files") == tool_lock["files"] and
            after.get("matches_real_suite_source") is True, "runtime source mismatch")
    require(after.get("ok") is True and after.get("b04_paused") is False and
            after.get("private_containers") == [] and after.get("private_volumes") == [] and
            after.get("fixture_containers") == [] and after.get("units") == ["active"] * 3,
            "runtime cleanup or health not verified")
    require(set(after.get("platform", {})) == {"gitea", "postgres", "caddy"} and
            all(value.get("health") == "healthy" and value.get("id") ==
                manifest["platform_container_ids"][name]
                for name, value in after["platform"].items()), "platform identity or health drift")
    expected_fixture_cleanup = {"container_removed": True, "residue": False}
    if current and manifest.get('version') == 'ta06-ci-fixtures-v2':
        expected_fixture_cleanup['network_removed'] = True
    require(suite.get("fixture_cleanup") == expected_fixture_cleanup,
            "temporary Gitea not removed")
    fixture = suite["fixture"]
    if current and manifest.get('version') == 'ta06-ci-fixtures-v2':
        name, network = fixture.get('name', ''), fixture.get('network', {})
        require(re.fullmatch(r'luojia-tb05-fixture-[a-f0-9]{10}', name) and
                network.get('name') == name + '-network' and HEX64.fullmatch(network.get('id', '')) and
                network.get('driver') == 'bridge' and network.get('internal') is False and
                network.get('role') == 'trusted-fixture-control-plane-ingress' and
                network.get('host_binding_ipv4') == '127.0.0.1',
                'fixture dedicated network identity or loopback binding missing')
    require(fixture.get("repository") == "b05-owner/reviewed-fixed" and
            fixture.get("repository_id") == 1 and fixture.get("actual_version") == "28.3.0" and
            fixture.get("image") == tool_lock["gitea_image"] and
            re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}", fixture.get("url", "")),
            "unexpected disposable fixture identity")
    cases = suite.get("cases", [])
    require(len(cases) == len(EXPECTED) and {x.get("case") for x in cases} == set(EXPECTED),
            "case coverage missing or duplicated")
    environments, heads, rows = set(), set(), []
    for case in cases:
        name = case["case"]
        mode, event, execution, cleanup, conclusion, policy = EXPECTED[name]
        binding, run, job = case["binding"], case["native_run"], case["native_job"]
        head = binding.get("head_sha", "")
        require(HEX40.fullmatch(head), "missing exact candidate SHA")
        if current and manifest.get('version') == 'ta06-ci-fixtures-v2' and name == 'pull-request-success':
            require(case.get('pre_pr_queue_flush') == {
                'stage': 'head-push-before-pr-create', 'result': 'PASS', 'timeout_seconds': 30,
                'blocking': True, 'head_sha': head,
                'command': ['manager', 'flush-queues', '--timeout', '30s']},
                'pre-PR preparation queue barrier not verified')
        if not current:
            require(head == manifest["historical_candidates"][name], "unknown archived candidate SHA")
        require(binding.get("fixture_mode") == mode and binding.get("event") == event and
                binding.get("fork") is False and
                binding.get("workflow_sha256") == manifest["workflow_sha256"][name] and
                binding.get("command") == manifest["commands"][mode] and
                binding.get("runs_on") == ["luojia-b05-reviewed"], "candidate/workflow drift")
        repo = binding.get("repository", {})
        require(repo.get("full_name") == fixture["repository"] and repo.get("id") == 1 and
                repo.get("instance_url") == fixture["url"], "candidate repository mismatch")
        require(case.get("workflow_commit") == head and run.get("head_sha") == head and
                job.get("head_sha") == head and run.get("event") == event and
                run.get("status") == job.get("status") == "completed" and
                run.get("conclusion") == job.get("conclusion") == conclusion and
                str(case.get("run_id")) == str(run.get("id")) == str(job.get("run_id")),
                "native/controller candidate or result mismatch")
        expected_url = fixture["url"] + "/" + fixture["repository"] + "/actions/runs/" + str(run["id"])
        require(run.get("html_url") == expected_url, "native page does not match run")
        require(case.get("execution", {}).get("status") == execution and
                case.get("cleanup", {}).get("status") == cleanup and
                case.get("policy_status") == policy, "execution/cleanup/policy mismatch")
        if execution == "succeeded":
            require(case["execution"].get("exit_code") == 0, "successful execution missing zero code")
        if name == "failure":
            require(case["execution"].get("exit_code") == 1, "intentional failure code missing")
        if cleanup == "clean":
            require(case["cleanup"].get("residue") is False, "job residue")
        else:
            require(case.get("paused_after_fault") is True and case.get("new_job_while_paused") == "REFUSED" and
                    any(item.get("environment_id") == case.get("environment_id") and
                        item.get("cleanup", {}).get("container_removed") is True and
                        item["cleanup"].get("status") == "clean" and
                        item["cleanup"].get("residue") is False for item in case.get("recovery", [])),
                    "cleanup failure did not pause/refuse/recover")
        queue = case.get("queue_before_start", {})
        require(queue.get("status") == "queued" and queue.get("head_sha") == head and
                queue.get("id") == run["id"] and queue.get("conclusion") is None and
                len(case.get("runner_before_start", [])) == 1 and
                all(r.get("status") == "offline" and r.get("busy") is False and r.get("ephemeral") is True
                    for r in case["runner_before_start"]), "queue/offline proof missing")
        log = case.get("native_log", {})
        require(HEX64.fullmatch(log.get("sha256", "")) and log.get("bytes", 0) > 0 and
                log.get("contains_head_sha") is True and
                (name == "cancel" or log.get("contains_environment_id") is True), "native log binding missing")
        sample = json.loads(case.get("sample_log", ""))
        require(sample.get("identity") == {"uid": 65532, "gid": 65532} and
                sample.get("forbidden_environment_present") == [] and
                sample.get("forbidden_paths_present") and
                all(value is False for value in sample["forbidden_paths_present"].values()) and
                sample.get("marker", {}).get("existed_before") is False and
                sample["marker"].get("written_and_read_back") is True and
                sample.get("mode") == mode, "sample isolation material inconsistent")
        require(case.get("runner_ephemeral") is True and
                case.get("runner_credential_revocation", {}).get("result") == "PASS_SERVER_REJECTED" and
                case.get("native_workspace_cleanup", {}).get("residue") is False,
                "native workspace or Runner identity not revoked")
        require(case.get("scanners") == dict.fromkeys(("secret", "sast", "sca", "malicious_package"), "NOT_RUN") and
                case.get("ai") == "NOT_RUN" and case.get("trusted_luojia_ci") == "NOT_ISSUED",
                "unreviewed scan/model/gate assertion")
        require(case.get("sample_source_sha256") == tool_lock["files"]["actions_samples.py"] and
                HEX64.fullmatch(case.get("payload_sha256", "")), "sample/payload source mismatch")
        require(case.get("environment_id") and case["environment_id"] not in environments and head not in heads,
                "container environment or candidate reused")
        environments.add(case["environment_id"])
        heads.add(head)
        rows.append({"case": name, "head_sha": head, "event": event, "run_id": run["id"],
                     "page": expected_url, "page_currently_available": False,
                     "execution": execution, "cleanup": cleanup, "native_conclusion": conclusion,
                     "policy_status": policy, "environment_id": case["environment_id"]})
    two = suite.get("two_job_queue", [])
    require(len(two) == 2 and len({item.get("id") for item in two}) == 2 and
            all(item.get("status") == "queued" and item.get("head_sha") in heads and
                item.get("conclusion") is None for item in two), "two-job queue proof missing")
    negatives = suite.get("admission_negatives", [])
    require(len(negatives) == 2 and {x.get("case") for x in negatives} == {"unknown-sha", "workflow-tamper"} and
            all(x.get("result") == "PASS_REFUSED_BEFORE_EXECUTION" and x.get("containers_created") == 0 and
                x.get("runner_report_accepted") is False and
                x.get("runner_credential_revocation", {}).get("result") == "PASS_SERVER_REJECTED"
                for x in negatives), "unknown candidate/workflow not refused before execution")
    utc(suite["finished_at_utc"])
    return rows


def check_current_receipt(receipt, suite_path, after_path, suite, after, manifest):
    require(receipt.get("version") == "ta06-ci-collection-v1" and receipt.get("transport") == "workbench",
            "trusted Workbench collection receipt required")
    require(receipt.get("source_commit") == manifest["dependency_sources"]["T-B05"] and
            receipt.get("suite_exit_code") == 0 and receipt.get("after_exit_code") == 0 and
            receipt.get("suite_report_sha256") == digest(suite_path) and
            receipt.get("after_report_sha256") == digest(after_path) and
            receipt.get("runtime_source_files") == expected_tool_lock(manifest, True)["files"],
            "collection source, result or bytes mismatch")
    if manifest.get('version') == 'ta06-ci-fixtures-v2':
        require(receipt.get('source_revision') == manifest['current_revision']['version'] and
                receipt.get('source_manifest_sha256') == digest(MANIFEST) and
                receipt.get('fixture_networks_after') == [],
                'current revision manifest not bound to collection')
    command = receipt.get("command_or_step", "")
    require("actions_suite.py --report " in command and "collect_server.py --suite-report " in command and
            " --output " in command, "unrecorded suite/collector operation")
    start, finish = utc(receipt["started_at_utc"]), utc(receipt["collected_at_utc"])
    suite_time, after_time = utc(suite["finished_at_utc"]), utc(after["recorded_at_utc"])
    now = datetime.now(timezone.utc)
    require(start <= suite_time <= after_time <= finish <= now and (now - start).total_seconds() <= 86400,
            "stale or inconsistent this-run collection window")
    require(suite["finished_at_utc"] != manifest["historical_finished_at_utc"], "archived suite reused as current")


def audit(root=ROOT, *, suite_path=None, after_path=None, receipt_path=None):
    manifest = read_json(root / MANIFEST.relative_to(ROOT))
    supplied = [suite_path is not None, after_path is not None, receipt_path is not None]
    require(not any(supplied) or all(supplied), "all current report/receipt inputs required")
    current = all(supplied)
    check_prerequisites(root, manifest, current=current)
    suite_path = Path(suite_path) if current else root / (PREFIX + "real-results.json")
    after_path = Path(after_path) if current else root / (PREFIX + "server-after.json")
    suite, after = read_json(suite_path), read_json(after_path)
    if current:
        check_current_receipt(read_json(receipt_path), suite_path, after_path, suite, after, manifest)
    rows = verify_suite(suite, after, manifest, current=current)
    return {"version": "ta06-ci-audit-v1", "result": "PASS", "kind": "document",
            "mode": "this_run_control_plane_report_audit" if current else "archived_evidence_audit",
            "checked_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "suite_finished_at_utc": suite["finished_at_utc"],
            "current_ci_execution": "PASS" if current else "NOT_RUN",
            "live_pages": "NOT_RUN; disposable instance destroyed",
            "full_ac_ci": "NOT_RUN", "trusted_merge": "NOT_RUN; C08 unavailable",
            "scanners": dict.fromkeys(("secret", "sast", "sca", "malicious_package"), "NOT_RUN"),
            "ai": "NOT_RUN", "source_commit": manifest["dependency_sources"]["T-B05"],
            "source_role": "upstream_base; current revision separately bound" if current else "historical B05 source",
            "source_revision": manifest.get('current_revision', {}).get('version') if current else None,
            "suite_report_sha256": digest(suite_path), "after_report_sha256": digest(after_path),
            "cases": rows, "cleanup": "PASS; fault case recovered and fixture removed",
            "origin_limit": "operator-collected trusted control-plane evidence; receipt is not a signature"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--suite-report", type=Path)
    parser.add_argument("--after-report", type=Path)
    parser.add_argument("--collection-receipt", type=Path)
    args = parser.parse_args(argv)
    manifest = read_json(MANIFEST)
    inputs = [MANIFEST, args.suite_report, args.after_report, args.collection_receipt]
    inputs += [ROOT / path for category in ("sources", "evidence") for path in manifest[category]]
    require(all(path is None or path.resolve() != args.report.resolve() for path in inputs),
            "output would overwrite input")
    try:
        report = audit(suite_path=args.suite_report, after_path=args.after_report,
                       receipt_path=args.collection_receipt)
    except (Refused, KeyError, TypeError, ValueError, OSError) as exc:
        # No raw report/log body is printed on failure.
        report = {"version": "ta06-ci-audit-v1", "result": "FAIL", "current_ci_execution": "NOT_RUN",
                  "error_type": type(exc).__name__, "reason": str(exc) if isinstance(exc, Refused) else "malformed or missing evidence"}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(report["result"] + ": " + report.get("mode", report.get("reason", "refused")))
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
