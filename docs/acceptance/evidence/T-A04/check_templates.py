"""Offline T-A04 document validation; no service, model or remote mutation.

Uses existing PyYAML and jsonschema. Synthetic negative cases are in memory.
This is a constrained project check, not either platform's template/CODEOWNERS parser.
"""

import argparse
import copy
from datetime import date
from fnmatch import fnmatchcase
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

import yaml
from jsonschema import Draft202012Validator, FormatChecker, ValidationError

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
NAMES = ("bug_report", "feature_request", "task")
ACCOUNTS = dict(zip("ABCD", ("herspacefly", "qwqwq397", "PYbCu", "JJLR7")))
EXPECTED_TITLES = dict(zip(NAMES, ("[Bug] ", "[Feature] ", "[Task] ")))
TEMPLATE_PATHS = [f"{p}/ISSUE_TEMPLATE/{n}.md" for p in (".github", ".gitea") for n in NAMES]
TEMPLATE_PATHS += [f"{p}/PULL_REQUEST_TEMPLATE.md" for p in (".github", ".gitea")]


def require(value, message):
    if not value:
        raise ValueError(message)


class UniqueLoader(yaml.SafeLoader):
    pass


def unique_mapping(loader, node):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        require(key not in result, f"duplicate YAML key: {key}")
        result[key] = loader.construct_object(value_node)
    return result


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)


def parse_issue(text, name):
    match = re.fullmatch(r"---\n(.*?)\n---\n(.*)", text, re.S)
    require(match, "missing frontmatter delimiters")
    metadata = yaml.load(match[1], Loader=UniqueLoader)
    require(isinstance(metadata, dict), "metadata must be a mapping")
    require(set(metadata) == {"name", "about", "title", "labels", "assignees"}, "unexpected metadata keys")
    for key in ("name", "about", "title"):
        require(isinstance(metadata[key], str) and metadata[key].strip(), f"invalid {key}")
    require(len(metadata["name"]) > 3, "short template name")
    require(metadata["title"] == EXPECTED_TITLES[name], "wrong title prefix")
    require(metadata["labels"] == [] and metadata["assignees"] == [], "unverified metadata assignment")
    require(len(re.findall(r"^## ", match[2], re.M)) >= 3, "missing issue sections")
    require("NOT_RUN" in match[2], "missing honest check status")
    return metadata, match[2]


def check_pair(left, right):
    require(left == right, "platform pair drift")


def check_plan(plan, schema, facts):
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(plan)
    require({x["role"]: x["github"] for x in plan["accounts"]} == ACCOUNTS, "account mapping drift")
    require(len({x["role"] for x in plan["accounts"]}) == 4, "duplicate role")
    require(all(x["gitea"] is None for x in plan["accounts"]), "unverified Gitea identity")
    for account in plan["accounts"]:
        require(account["github_permission"] == facts["permissions"][account["github"]], "permission evidence drift")
    for field in ("labels", "milestones"):
        require(len({x["name"] for x in plan[field]}) == len(plan[field]), f"duplicate {field}")
    previous = None
    for milestone in plan["milestones"]:
        start, end = [date.fromisoformat(milestone[k]) for k in ("starts_on", "ends_on")]
        require(start <= end and (previous is None or (start - previous).days == 1), "milestone date order")
        previous = end
    rows = re.findall(r"^\| (?:W[1-4] / M[1-4]|交付缓冲 / M5) \| (\d\d-\d\d)[–](\d\d-\d\d) \|", (ROOT / "docs/planning/milestones.md").read_text(), re.M)
    require(rows == [(x["starts_on"][5:], x["ends_on"][5:]) for x in plan["milestones"]], "milestone source drift")


def check_owners(text, facts):
    rules = []
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        pattern, *owners = line.split()
        require(pattern == "*" or pattern.startswith("/"), "unsupported draft glob")
        require(owners, "ownerless rule")
        require(all(o.startswith("@") and facts["permissions"].get(o[1:]) in ("admin", "maintain", "write") for o in owners), "unverified code owner")
        rules.append((pattern, owners))

    def owner(path):
        matches = [owners for pattern, owners in rules if pattern == "*" or (path.startswith(pattern) if pattern.endswith("/") else fnmatchcase(path, pattern))]
        require(matches, f"unowned path: {path}")
        return matches[-1]

    for path, expected in {
        "/AGENTS.md": "herspacefly", "/infra/README.md": "qwqwq397",
        "/services/integration/README.md": "PYbCu", "/services/scanner/README.md": "JJLR7",
        "/tests/README.md": "JJLR7", "/.github/workflows/future.yml": "qwqwq397",
        "/.github/CODEOWNERS": "herspacefly", "/.gitea/CODEOWNERS": "herspacefly",
    }.items():
        require("@" + expected in owner(path), f"wrong draft routing: {path}")
    return len(rules)


def check_links(path):
    count = 0
    text = (ROOT / path).read_text()
    # Local Markdown file targets; anchors are browser follow-up, not HTML rendering validation.
    for target in re.findall(r"\[[^\]\n]+\]\(([^)\s]+)\)", text):
        if target.startswith(("http:", "https:", "mailto:", "#")):
            continue
        target = unquote(target.split("#", 1)[0])
        require(((ROOT / path).parent / target).is_file(), f"broken local link in {path}: {target}")
        count += 1
    return count


def negative_cases(texts, plan, schema, facts):
    outcomes = []

    def rejects(name, action):
        try:
            action()
        except (ValueError, ValidationError, yaml.YAMLError):
            outcomes.append({"case": name, "result": "PASS", "expected": "reject"})
        else:
            raise ValueError(f"negative case accepted: {name}")

    sample = texts[".github/ISSUE_TEMPLATE/task.md"]
    rejects("missing-about", lambda: parse_issue(sample.replace('about:', 'description:'), "task"))
    rejects("duplicate-yaml-key", lambda: parse_issue(sample.replace('labels: []', 'labels: []\nlabels: []'), "task"))
    rejects("wrong-title-type", lambda: parse_issue(sample.replace('title: "[Task] "', 'title: 7'), "task"))
    rejects("unknown-label", lambda: parse_issue(sample.replace('labels: []', 'labels: [unknown]'), "task"))
    rejects("unknown-assignee", lambda: parse_issue(sample.replace('assignees: []', 'assignees: [unknown]'), "task"))
    rejects("pair-content-drift", lambda: check_pair(sample, sample + '\nchanged\n'))
    for name, change in [
        ("false-applied-claim", lambda x: x.update(applied=True)),
        ("wrong-default-branch", lambda x: x.update(github_default_branch="main")),
        ("unverified-gitea-account", lambda x: x["accounts"][1].update(gitea="not-confirmed")),
        ("duplicate-role", lambda x: x["accounts"][1].update(role="A")),
        ("invalid-color", lambda x: x["labels"][0].update(color="red")),
        ("reversed-milestone", lambda x: x["milestones"][0].update(ends_on="2026-10-01")),
        ("invented-ci-producer", lambda x: x["protection"].update(gitea_context_producers_ready=True)),
    ]:
        bad = copy.deepcopy(plan)
        change(bad)
        rejects(name, lambda bad=bad: check_plan(bad, schema, facts))
    rejects("unverified-codeowner", lambda: check_owners('* @unknown\n', facts))
    return outcomes


def run(self_test):
    texts = {p: (ROOT / p).read_text() for p in TEMPLATE_PATHS}
    metadata = []
    for name in NAMES:
        for platform in (".github", ".gitea"):
            meta, _ = parse_issue(texts[f"{platform}/ISSUE_TEMPLATE/{name}.md"], name)
            if platform == ".github":
                metadata.append(meta)
        check_pair(texts[f".github/ISSUE_TEMPLATE/{name}.md"], texts[f".gitea/ISSUE_TEMPLATE/{name}.md"])
    require(len({x["name"] for x in metadata}) == 3, "duplicate template name")
    check_pair(texts[".github/PULL_REQUEST_TEMPLATE.md"], texts[".gitea/PULL_REQUEST_TEMPLATE.md"])
    pr = texts[".github/PULL_REQUEST_TEMPLATE.md"]
    require(not pr.startswith("---"), "PR must be plain Markdown")
    for term in ("implementation_ready", "integration_ready", "acceptance_ready", "NOT_RUN", "非作者评审", "handoff.json"):
        require(term in pr and term in texts[".github/ISSUE_TEMPLATE/task.md"], f"missing handoff field: {term}")
    plan = json.loads((HERE / "remote-plan.example.json").read_text())
    schema = json.loads((HERE / "remote-plan.schema.json").read_text())
    facts = json.loads((HERE / "remote-facts.json").read_text())
    check_plan(plan, schema, facts)
    owner_rules = check_owners((HERE / "github.CODEOWNERS.draft").read_text(), facts)
    handoff = ROOT / "docs/planning/ai-handoffs/T-A04/handoff.json"
    handoff_schema = ROOT / "docs/planning/ai-prompts/handoff.schema.json"
    Draft202012Validator(json.loads(handoff_schema.read_text())).validate(json.loads(handoff.read_text()))
    link_paths = ["docs/governance/workflow.md", "docs/governance/team.md", "docs/acceptance/evidence/T-A04/README.md", "docs/planning/ai-handoffs/T-A04/PROGRESS.md", "docs/planning/ai-handoffs/T-A04/BLOCKED.md"]
    links = sum(check_links(path) for path in link_paths)
    inputs = TEMPLATE_PATHS + link_paths + [str(p.relative_to(ROOT)) for p in (HERE / "remote-plan.example.json", HERE / "remote-plan.schema.json", HERE / "remote-facts.json", HERE / "github.CODEOWNERS.draft", handoff, handoff_schema, Path(__file__).resolve())]
    return {"result": "PASS", "kind": "document", "template_pairs": 4, "issue_metadata_records": 6, "local_file_links": links, "draft_owner_rules": owner_rules, "plan_schema": "PASS", "handoff_schema": "PASS", "negative_cases": negative_cases(texts, plan, schema, facts) if self_test else [], "tool_versions": {"python": sys.version.split()[0], "PyYAML": version("PyYAML"), "jsonschema": version("jsonschema")}, "observed_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(), "inputs_sha256": {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in inputs}, "remote_ui": "NOT_RUN", "protection_dynamic": "NOT_RUN", "independent_review": "NOT_RUN"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--report", type=Path, help="optional JSON evidence output")
    args = parser.parse_args()
    try:
        report = run(args.self_test)
    except (ValueError, ValidationError, yaml.YAMLError, OSError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(f"PASS: {report['template_pairs']} pairs, 6 metadata records, plan/handoff schemas, {len(report['negative_cases'])} rejected negative cases; remote UI/protection/review NOT_RUN")
