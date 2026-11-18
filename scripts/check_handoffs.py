"""Validate every task handoff with the shared Schema; no services or writes.

Run in an environment containing the project's pinned jsonschema dependency.
Use --self-test to also exercise rejection of unsupported fields and unsafe paths.
"""

import argparse
import copy
import json
from pathlib import Path

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]


def self_test(validator):
    sample = {
        "task_id": "T-A01", "stage": "W1", "branch": "schema-self-test",
        "base_commit": None, "source_commit": None, "pr_url": None,
        "pr_mode": "none", "status": "planned", "artifacts": [],
        "dependencies": [], "readiness": {
            "implementation_ready": False, "integration_ready": False,
            "acceptance_ready": False,
        },
        "checks": [{"kind": "document", "command_or_step": "schema self-test",
                    "exit_code": None, "result": "NOT_RUN", "evidence_path": None}],
        "reviews": [{"reviewer": "schema self-test", "role": "fixture",
                     "source_commit": None, "record": None, "decision": "pending"}],
        "blockers": [], "collaboration": [], "next": [],
    }
    validator.validate(sample)
    valid_path = copy.deepcopy(sample)
    valid_path["integration_evidence"] = "docs/acceptance/evidence/report.json"
    validator.validate(valid_path)
    mutations = [
        lambda value, path=path: value.update(integration_evidence=path)
        for path in ("/tmp/report.json", "../report.json", "evidence/../report.json",
                     "C:/report.json", "evidence\\report.json", "")
    ]
    mutations.extend([
        lambda value: value.update(unknown_extension=True),
        lambda value: value["checks"][0].update(count=999),
        lambda value: value["reviews"][0].update(independent_human="approved"),
        lambda value: value.update(pr_mode="owner_authorized_merge"),
        lambda value: value["reviews"][0].pop("record"),
    ])
    for index, mutate in enumerate(mutations):
        invalid = copy.deepcopy(sample)
        mutate(invalid)
        if not list(validator.iter_errors(invalid)):
            raise ValueError(f"Schema accepted negative case {index}")
    return len(mutations)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    schema = json.loads((ROOT / "docs/planning/ai-prompts/handoff.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    files = sorted((ROOT / "docs/planning/ai-handoffs").glob("*/handoff.json"))
    errors = []
    if not files:
        errors.append({"error": "No handoffs found"})
    for path in files:
        try:
            value = json.loads(path.read_text())
        except (OSError, ValueError) as error:
            errors.append({"file": str(path.relative_to(ROOT)), "error": str(error)})
            continue
        for error in validator.iter_errors(value):
            errors.append({"file": str(path.relative_to(ROOT)),
                           "field": list(error.absolute_path), "error": error.message})
    rejected = self_test(validator) if args.self_test else 0
    print(json.dumps({"result": "FAIL" if errors else "PASS", "handoffs": len(files),
                      "negative_cases_rejected": rejected, "errors": errors},
                     ensure_ascii=False, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
