"""Read-only T-A08 source/package check, never deployment or release approval.

Default: exit 0 for a consistent preparation package, 1 for source/format drift.
--require-prerequisites: also exit 3 when B07 metadata is incomplete.
Even exit 0 does not verify report authenticity, freshness, or AC-RELEASE.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess


ROOT = Path(__file__).resolve().parents[4]
PACKAGE = "docs/releases/single-server-demo/package.json"
RUNTIME_PATHS = ["apps", "infra", "scripts", "services", "tests"]


def git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                            timeout=30, check=False)
    if result.returncode:
        raise ValueError("Git source check failed: " + args[0])
    return result.stdout


def safe_file(root, relative):
    if not isinstance(relative, str) or not relative or "\\" in relative:
        raise ValueError("Invalid package path")
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts or re.match(r"^[A-Za-z]:", relative):
        raise ValueError("Unsafe package path")
    current = root
    for part in path.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError("Linked package input refused: " + relative)
    if not current.is_file():
        raise ValueError("Missing package input: " + relative)
    return current


def check_source(root, package):
    source = package["candidate"]["commit"]
    if not isinstance(source, str) or not re.fullmatch(r"[0-9a-f]{40}", source):
        raise ValueError("Exact candidate commit required")
    if package["candidate"]["runtime_paths"] != RUNTIME_PATHS:
        raise ValueError("Runtime source coverage changed")
    if git(root, "rev-parse", source + "^{tree}").decode().strip() != package["candidate"]["tree"]:
        raise ValueError("Candidate tree mismatch")
    git(root, "merge-base", "--is-ancestor", source, "HEAD")
    # Compare both staged and unstaged tracked bytes, file modes and deletions.
    # Never include diff content: runtime files could contain accidental secrets.
    changed = git(root, "diff", "--no-ext-diff", "--no-renames", "--name-only",
                  source, "--", *RUNTIME_PATHS).decode().splitlines()
    untracked = git(root, "ls-files", "--others", "--exclude-standard", "--",
                    *RUNTIME_PATHS).decode().splitlines()
    if changed or untracked:
        raise ValueError("Runtime differs from candidate: " + ", ".join(changed + untracked))
    bindings = package["bindings"]
    if not bindings or len({item["path"] for item in bindings}) != len(bindings):
        raise ValueError("Empty or duplicate source bindings")
    for item in bindings:
        path = safe_file(root, item["path"])
        expected = item["sha256"]
        committed = git(root, "show", source + ":" + item["path"])
        if not re.fullmatch(r"[0-9a-f]{64}", expected) or any(
            hashlib.sha256(data).hexdigest() != expected
            for data in (committed, path.read_bytes())
        ):
            raise ValueError("Source binding mismatch: " + item["path"])
    if "platform_images" in package:
        images = json.loads(safe_file(root, "infra/platform/images.lock.json").read_text())["images"]
        identities = {name: {key: item[key] for key in ("tag", "ref", "platform_digest")}
                      for name, item in images.items()}
        if identities != package["platform_images"]:
            raise ValueError("Image inventory differs from bound lock")
    return {"result": "PASS", "commit": source, "bound_files": len(bindings),
            "runtime_paths": RUNTIME_PATHS, "deployment_verified": False}


def dependency_metadata(root, task_id):
    """Detect missing evidence; a metadata match cannot authenticate an approval."""
    path = f"docs/planning/ai-handoffs/{task_id}/handoff.json"
    result = {"task_id": task_id, "record_path": path, "result": "BLOCKED",
              "source_commit": None, "limitations": "metadata only; independent review required"}
    try:
        handoff = json.loads(safe_file(root, path).read_text())
        source = handoff.get("source_commit")
        result["source_commit"] = source
        if (handoff.get("task_id") != task_id or handoff.get("status") != "done"
                or not isinstance(source, str) or not re.fullmatch(r"[0-9a-f]{40}", source)
                or any(handoff.get("readiness", {}).get(key) is not True for key in
                       ("implementation_ready", "integration_ready", "acceptance_ready"))):
            raise ValueError("Task metadata is not done/ready")
        git(root, "merge-base", "--is-ancestor", source, "HEAD")
        passed = [check for check in handoff.get("checks", [])
                  if check.get("result") == "PASS" and check.get("exit_code") == 0
                  and check.get("kind") in {"real_integration", "deployment"}]
        reviews = [review for review in handoff.get("reviews", [])
                   if review.get("decision") == "approved" and review.get("source_commit") == source]
        if not passed or not reviews:
            raise ValueError("No matching real checks or review records")
        for item in passed:
            safe_file(root, item.get("evidence_path"))
        for review in reviews:
            record = review.get("record")
            if isinstance(record, str) and record.startswith("https://github.com/herspacefly/LuoJiaKaiYuan/"):
                raise ValueError("Remote review record requires explicit live verification")
            safe_file(root, record)
        result.update(result="METADATA_PRESENT", reason="Inspect original checks and reviewer provenance")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        result["reason"] = str(error)
    return result


def check_documents(root, package):
    paths = package["documents"]
    if not paths:
        raise ValueError("Missing handoff documents")
    for path in paths:
        raw = safe_file(root, path).read_bytes()
        if not raw.endswith(b"\n") or b"\r" in raw:
            raise ValueError("Document newline error: " + path)
        content = raw.decode()
        if any(line.rstrip() != line for line in content.splitlines()):
            raise ValueError("Document whitespace error: " + path)
        for dest in re.findall(r"(?<!!)\[[^\]\n]+\]\(([^\s)]+)\)", content):
            if re.match(r"^[A-Za-z]+:", dest) or dest.startswith("#"):
                continue
            target = (root / path).parent / dest.split("#")[0]
            if not target.exists():
                raise ValueError("Broken document target: " + path + " -> " + dest)
    return {"result": "PASS", "documents": len(paths), "anchors_verified": False}


def inspect(root, package, require_prerequisites=False):
    report = {"task_id": "T-A08", "kind": "document",
              "checked_at": datetime.now(timezone.utc).isoformat(),
              "scope": "single-server reviewed fixed harmless demo preparation",
              "result": "FAIL", "ac_release": "NOT_RUN", "errors": []}
    try:
        if package["format"] != "ta08-package-v1":
            raise ValueError("Unknown package format")
        report["source"] = check_source(root, package)
        report["documents"] = check_documents(root, package)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        report["errors"].append(str(error))
        return report, 1
    # T-D07 removed by user direction 2026-11-24: audit task skipped.
    report["dependencies"] = [dependency_metadata(root, task) for task in ("T-B07",)]
    report["d07_decision"] = "User skipped T-D07; not a blocking dependency"
    missing = any(item["result"] != "METADATA_PRESENT" for item in report["dependencies"])
    report["ac_release"] = "NOT_RUN" if not missing else "BLOCKED"
    report["result"] = "BLOCKED" if require_prerequisites and missing else "PASS_PREPARATION_ONLY"
    report["not_run"] = ["T-A08 clean environment deployment and recovery",
                         "T-A08 real CI positive/negative and destruction checks",
                         "T-A08 independent member reproduction and review"]
    return report, 3 if require_prerequisites and missing else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-prerequisites", action="store_true")
    args = parser.parse_args()
    try:
        package = json.loads(safe_file(ROOT, PACKAGE).read_text())
        report, code = inspect(ROOT, package, args.require_prerequisites)
    except (OSError, ValueError) as error:
        report, code = {"result": "FAIL", "error": str(error), "ac_release": "NOT_RUN"}, 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
