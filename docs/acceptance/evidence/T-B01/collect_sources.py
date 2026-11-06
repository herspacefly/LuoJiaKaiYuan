#!/usr/bin/env python3
"""Fetch public official documentation metadata only; never execute downloaded content."""
import argparse
import concurrent.futures
import datetime
import hashlib
import html
import json
import pathlib
import re
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

HERE = pathlib.Path(__file__).resolve().parent

def fetch(source):
    result = dict(source)
    result["fetched_at"] = datetime.datetime.now(ZoneInfo("Asia/Shanghai")).isoformat()
    try:
        request = urllib.request.Request(source["url"], headers={"User-Agent": "Luojia-T-B01-doc-review/1.0"})
        with urllib.request.urlopen(request, timeout=20) as response:
            data = response.read(4 * 1024 * 1024 + 1)
            if len(data) > 4 * 1024 * 1024:
                raise ValueError("document exceeds metadata collector limit")
            result.update(http_status=response.status, final_url=response.url,
                          response_sha256=hashlib.sha256(data).hexdigest())
            body = data.decode("utf-8", errors="replace")
            title = re.search(r"<title[^>]*>(.*?)</title>", body, re.S | re.I)
            result["title"] = html.unescape(re.sub(r"\s+", " ", title.group(1))).strip() if title else None
            result["fetch_result"] = "FETCHED"
    except (OSError, ValueError, urllib.error.URLError) as exc:
        result.update(fetch_result="UNAVAILABLE", error=str(exc), http_status=getattr(exc, "code", None))
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ids", nargs="*", help="Refresh selected source IDs while retaining others")
    args = parser.parse_args()
    catalog = json.loads((HERE / "sources.json").read_text())
    previous_path = HERE / "source-checks.json"
    previous = {r["id"]: r for r in json.loads(previous_path.read_text())} if previous_path.exists() else {}
    selected = [r for r in catalog if args.ids is None or r["id"] in args.ids]
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        refreshed = list(pool.map(fetch, selected))
    for record in refreshed:
        old = previous.get(record["id"])
        if old:
            record["previous_attempts"] = old.get("previous_attempts", []) + [
                {k: old[k] for k in ("url", "fetched_at", "fetch_result", "http_status", "error") if k in old}]
        previous[record["id"]] = record
    records = [previous[r["id"]] for r in catalog]
    (HERE / "source-checks.json").write_text(json.dumps(records, ensure_ascii=False, indent=2)+"\n")
    missing = [r["id"] for r in records if r["fetch_result"] != "FETCHED"]
    print(json.dumps(dict(total=len(records), fetched=len(records)-len(missing), unavailable=missing)))
    # Fetch availability is separate from manual factual review and deployment acceptance.
    return 1 if missing else 0

if __name__ == "__main__":
    raise SystemExit(main())
