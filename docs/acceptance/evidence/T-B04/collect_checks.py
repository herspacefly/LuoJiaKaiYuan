"""Repeatable local checks only; never launches a VM or runs guest_probe.main."""
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "infra/runner"))
import isolation  # noqa: E402


def main():
    runs = [
        ("document", ["python3", "infra/runner/manage.py", "plan", "--inventory", "infra/runner/node.example.json"], 0),
        ("unit_and_protocol_double", ["python3", "-m", "unittest", "discover", "-s", "infra/runner", "-p", "test_*.py", "-v"], 0),
        ("document", ["systemd-analyze", "verify", "infra/runner/luojia-b04-probe@.service"], 0),
        ("local_gate_denial", ["python3", "infra/runner/launch.py", "baseline-a"], 2),
        ("local_gate_denial", ["python3", "infra/runner/manage.py", "gate", "--inventory", "infra/runner/node.example.json"], 2),
        ("document", ["git", "diff", "--check"], 0),
    ]
    report = {"version": isolation.VERSION, "timestamp_utc": datetime.now(timezone.utc).isoformat(),
              "python": sys.version.split()[0], "execution": "local trusted synthetic inputs only",
              "source_hashes": {}, "checks": [],
              "dynamic": {"result": "NOT_RUN", "reason": "No confirmed independent execution node or D probe approval"},
              "independent_review": "pending"}
    files = list((ROOT / "infra/runner").glob("*.py"))
    files += list((ROOT / "infra/runner").glob("*.json"))
    files += list((ROOT / "infra/runner").glob("*.service"))
    files.append(Path(__file__).resolve())
    for path in sorted(files):
        report["source_hashes"][str(path.relative_to(ROOT))] = isolation.digest(path)
    for kind, argv, expected in runs:
        try:
            result = subprocess.run(argv, cwd=ROOT, text=True, capture_output=True, timeout=60)
            item = {"kind": kind, "argv": argv, "expected_exit_code": expected,
                    "exit_code": result.returncode, "stdout": result.stdout, "stderr": result.stderr,
                    "result": "PASS" if result.returncode == expected else "FAIL"}
            if kind == "local_gate_denial":
                item["scope"] = "local execution gate refusal, NOT VM/network denial evidence"
        except (OSError, subprocess.TimeoutExpired) as error:
            item = {"kind": kind, "argv": argv, "exit_code": None, "result": "NOT_RUN",
                    "reason": type(error).__name__}
        report["checks"].append(item)
    report["result"] = "PASS" if all(c["result"] == "PASS" for c in report["checks"]) else "FAIL"
    (HERE / "local-checks.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"result": report["result"], "checks": len(report["checks"]), "dynamic": "NOT_RUN"}))
    return 0 if report["result"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
