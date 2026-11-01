"""Offline T-A02 document checks. Run from any directory; exits 1 on failure.

Uses Python and the environment's existing jsonschema (no installation performed).
--self-test mutates trusted data in memory, never repository files or services.
This validates document structure/traceability, not factual truth or deployment.
"""

import argparse
from collections import Counter
import copy
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import sys
import urllib.parse

from jsonschema import Draft202012Validator, ValidationError

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
FIELDS = ("id", "github_feature", "gitea_native", "extension_or_config",
          "difficulty", "priority", "future_acceptance", "project_status", "sources")
HEADERS = ("ID", "GitHub 对应功能", "Gitea 原生", "所需扩展/配置", "难度",
           "优先级", "验收方法（未来）", "当前状态", "来源")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text())


def parse_matrix(text):
    rows, headers = [], 0
    for number, line in enumerate(text.splitlines(), 1):
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        require(len(cells) == 9, f"line {number}: expected nine fields")
        if cells[0] == "ID":
            require(tuple(cells) == HEADERS, f"line {number}: changed header")
            headers += 1
        elif all(re.fullmatch(r":?-+:?", c) for c in cells):
            continue
        else:
            row = dict(zip(FIELDS, cells))
            row["sources"] = cells[-1].split("、")
            rows.append(row)
    require(headers == 16, "expected all 16 category tables")
    return rows


def catalog():
    entries = {}
    for file in ("sources.md", "security-sources.md"):
        for line in (ROOT / "docs/research" / file).read_text().splitlines():
            m = re.match(r"\| ((?:GH|GT|S)\d+) \| \[([^]]+)\]\((https://[^)]+)\)", line)
            if m:
                sid, _, url = m.groups()
                require(sid not in entries, f"duplicate source ID: {sid}")
                p = urllib.parse.urlsplit(url)
                require(p.hostname and not p.username and not p.password, f"bad URL: {sid}")
                entries[sid] = url
    return entries


def validate(rows, sources, reviews, links, originals):
    schema = read_json(HERE / "matrix-row.schema.json")
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    for row in rows:
        validator.validate(row)
    ids = [r["id"] for r in rows]
    require(len(ids) == len(set(ids)), "duplicate matrix ID")
    require(set(originals).issubset(ids), "an original ID was removed or renamed")
    require({r["id"] for r in reviews} == set(ids) and len(reviews) == len(ids),
            "missing/duplicate row review")
    by_id = {r["id"]: r for r in reviews}
    require(len(links) == len(sources) and {r["id"] for r in links} == set(sources),
            "missing/duplicate source check")
    for record in links:
        sid = record["id"]
        require(record["url"] == sources[sid], f"source URL drift: {sid}")
        require(record["result"] == "FETCHED" and record["http_status"] == 200,
                f"source unavailable: {sid}")
        require(record["checked_on"] == "2026-11-01", f"source review date drift: {sid}")
        date.fromisoformat(record["checked_on"])
        require(re.fullmatch(r"[a-f0-9]{64}", record["sha256"]), f"missing page digest: {sid}")
        require(record["page_title"] and record["bytes"] > 0, f"empty source page: {sid}")
        if urllib.parse.urlsplit(record["url"]).hostname == "docs.gitea.com":
            require(record["version"].startswith("Gitea documentation 1.25.")
                    and "/1.25/" in record["final_url"], f"Gitea version drift: {sid}")
    for row in rows:
        rid = row["id"]
        review = by_id[rid]
        require(set(row["sources"]).issubset(sources), f"undefined source: {rid}")
        require(review["native_conclusion"] == row["gitea_native"], f"stale row conclusion: {rid}")
        require(review["reviewed_sources"] == row["sources"], f"stale row sources: {rid}")
        require(review["checked_on"] == "2026-11-01" and review["finding"].strip(),
                f"missing dated finding: {rid}")
        require(review["research_version"] and review["runtime_result"] == "NOT_RUN"
                and review["independent_review"] == "pending", f"false acceptance: {rid}")


def local_links():
    files = list((ROOT / "docs/research").glob("*.md"))
    files += list(HERE.glob("*.md"))
    files += list((ROOT / "docs/planning/ai-handoffs/T-A02").glob("*.md"))
    count = 0
    for file in files:
        for dest in re.findall(r"\[[^\]]+\]\(([^)]+)\)", file.read_text()):
            if urllib.parse.urlsplit(dest).scheme or dest.startswith("#"):
                continue
            target = (file.parent / urllib.parse.unquote(dest.split("#")[0])).resolve()
            require(target.is_relative_to(ROOT) and target.exists(),
                    f"missing/outside local link: {file.relative_to(ROOT)} -> {dest}")
            count += 1
    return count


def validate_handoff(record):
    schema = read_json(ROOT / "docs/planning/ai-prompts/handoff.schema.json")
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(record)
    require(record["task_id"] == "T-A02" and record["stage"] == "W1", "wrong handoff task/stage")
    if record["status"] == "done":
        approved = [review for review in record["reviews"] if review["decision"] == "approved"]
        require(not record["blockers"], "completed task still has blockers")
        for review in approved:
            path = (ROOT / review["record"]).resolve()
            require(path.is_relative_to(ROOT) and path.is_file(), "missing approval record")
    else:
        require(not record["readiness"]["acceptance_ready"], "acceptance without completed task")
    for artifact in record["artifacts"]:
        require((ROOT / artifact["path"]).is_file(), f"missing artifact: {artifact['path']}")
    for check in record["checks"]:
        if check["evidence_path"]:
            require((ROOT / check["evidence_path"]).is_file(), "missing check evidence")
        require(check["result"] != "PASS" or check["exit_code"] == 0, "PASS without zero exit")
    return record


def handoff_check():
    return validate_handoff(read_json(ROOT / "docs/planning/ai-handoffs/T-A02/handoff.json"))


def self_test(rows, sources, reviews, links, originals):
    mutations = {
        "duplicate ID": lambda r, s, v, l: r.append(copy.deepcopy(r[0])),
        "missing field": lambda r, s, v, l: r[0].pop("priority"),
        "extra field": lambda r, s, v, l: r[0].update(extra="invalid"),
        "blank field": lambda r, s, v, l: r[0].update(github_feature=""),
        "invalid ID": lambda r, s, v, l: r[0].update(id="REP-1"),
        "undefined source": lambda r, s, v, l: r[0].update(sources=["GH99"]),
        "duplicate source": lambda r, s, v, l: r[0]["sources"].append(r[0]["sources"][0]),
        "false completed status": lambda r, s, v, l: r[0].update(project_status="已验收"),
        "original ID removed": lambda r, s, v, l: r.pop(0),
        "missing review": lambda r, s, v, l: v.pop(),
        "source link drift": lambda r, s, v, l: l[0].update(url="https://example.invalid/"),
        "source fetch failed": lambda r, s, v, l: l[0].update(result="UNAVAILABLE"),
        "stale source date": lambda r, s, v, l: l[0].update(checked_on="2026-10-29"),
        "version drift": lambda r, s, v, l: next(x for x in l if x["id"] == "GT00").update(version="rolling"),
    }
    for name, mutate in mutations.items():
        r, s, v, l = copy.deepcopy((rows, sources, reviews, links))
        mutate(r, s, v, l)
        try:
            validate(r, s, v, l, originals)
        except (ValueError, ValidationError):
            continue
        raise ValueError("negative case incorrectly accepted: " + name)
    bad_table = "| ID | bad |\n"
    try:
        parse_matrix(bad_table)
    except ValueError:
        pass
    else:
        raise ValueError("bad table accepted")
    return list(mutations) + ["malformed nine-field table"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    rows = parse_matrix((ROOT / "docs/research/github-feature-matrix.md").read_text())
    sources = catalog()
    reviews = read_json(HERE / "row-review.json")
    links = read_json(HERE / "source-checks.json")
    originals = read_json(HERE / "original-ids.json")["ids"]
    require(len(originals) == 115 and len(set(originals)) == 115, "original ID snapshot changed")
    validate(rows, sources, reviews, links, originals)
    validator = Draft202012Validator(read_json(HERE / "matrix-row.schema.json"))
    example = read_json(HERE / "matrix-row.example.json")
    validator.validate(example)
    require(example == rows[0], "stale row example")
    handoff = handoff_check()
    negative_cases = self_test(rows, sources, reviews, links, originals) if args.self_test else []
    if args.self_test:
        for name in ("done without approval", "done without acceptance readiness", "done with missing approval record"):
            broken = copy.deepcopy(handoff)
            broken["status"] = "done"
            if name == "done without approval":
                broken["reviews"] = []
            elif name == "done without acceptance readiness":
                broken["readiness"]["acceptance_ready"] = False
            else:
                broken["reviews"] = [{"reviewer": "synthetic", "role": "test",
                    "source_commit": "0" * 40, "decision": "approved",
                    "record": "docs/acceptance/evidence/T-A02/nonexistent-test-record.md"}]
            try:
                validate_handoff(broken)
            except (ValueError, ValidationError):
                negative_cases.append(name)
            else:
                raise ValueError("negative case incorrectly accepted: " + name)
    report = {"result": "PASS", "rows": len(rows), "original_ids_preserved": len(originals),
              "sources": len(sources), "local_links": local_links(),
              "priority_counts": dict(Counter(r["priority"] for r in rows)),
              "native_counts": dict(Counter(r["gitea_native"] for r in rows)),
              "rejected_negative_cases": len(negative_cases), "negative_cases": negative_cases,
              "runtime_acceptance": "NOT_RUN", "task_status": handoff["status"],
              "document_confirmation": "recorded" if handoff["status"] == "done" else "pending"}
    paths = [ROOT / "docs/research" / name for name in
             ("github-feature-matrix.md", "sources.md", "security-sources.md")]
    paths += [HERE / name for name in
              ("matrix-row.schema.json", "matrix-row.example.json", "original-ids.json",
               "row-review.json", "source-checks.json", "check_matrix.py", "collect_sources.py")]
    report["checked_content_sha256"] = {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"FAIL: {error}", file=sys.stderr)
        raise SystemExit(1)
