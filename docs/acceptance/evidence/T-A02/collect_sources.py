"""Read official documentation only; no services, tools, or repository code run.

From repository root: python3 docs/acceptance/evidence/T-A02/collect_sources.py --checked-on YYYY-MM-DD
Writes source-checks.json; exits 1 on unavailable or non-versioned Gitea pages.
Uses Python standard library. Network access is optional for offline validation.
"""

import argparse
import concurrent.futures
from datetime import date
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
ALLOWED = {
    "docs.github.com", "docs.gitea.com", "github.com", "git-scm.com",
    "docs.semgrep.dev", "google.github.io", "docs.renovatebot.com",
}


def safe_url(url):
    p = urllib.parse.urlsplit(url)
    if (p.scheme != "https" or p.hostname not in ALLOWED or p.username
            or p.password or p.port not in (None, 443)):
        raise ValueError("Only allowlisted HTTPS official documentation is allowed")


class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        safe_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class PageText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.titles = []
        self.skip = 0
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        if tag == "title":
            self.in_title = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.parts.append(data.strip())
        if self.in_title:
            self.titles.append(data.strip())


def source_rows():
    rows = []
    for name in ("sources.md", "security-sources.md"):
        for line in (ROOT / "docs/research" / name).read_text().splitlines():
            m = re.match(r"\| ((?:GH|GT|S)\d+) \| \[([^]]+)\]\((https://[^)]+)\)", line)
            if m:
                rows.append(m.groups())
    return rows


def fetch(row, checked_on):
    sid, label, url = row
    record = {"id": sid, "url": url, "checked_on": checked_on,
              "date_basis": "Asia/Shanghai; task review date, not upstream publication date",
              "label": label}
    try:
        safe_url(url)
        opener = urllib.request.build_opener(Redirects())
        req = urllib.request.Request(url, headers={"User-Agent": "Luojia-T-A02-doc-audit/1.0"})
        with opener.open(req, timeout=30) as response:
            data = response.read(5_000_001)
            if len(data) > 5_000_000:
                raise ValueError("Documentation exceeds 5 MB read limit")
            record.update(http_status=response.status, final_url=response.url,
                          sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
        parser = PageText()
        parser.feed(data.decode("utf-8"))
        content = " ".join(parser.parts)
        version = re.search(r"This is the documentation of ([0-9.]+)", content)
        if urllib.parse.urlsplit(url).hostname == "docs.gitea.com":
            if not version or not version[1].startswith("1.25.") or "/1.25/" not in record["final_url"]:
                raise ValueError("Gitea page does not establish the 1.25 documentation line")
            record["version"] = "Gitea documentation " + version[1]
        elif "enterprise-server@3.19" in url:
            record["version"] = "GHES 3.19 documentation"
        elif "enterprise-cloud@latest" in url:
            record["version"] = "GitHub Enterprise Cloud rolling documentation"
        else:
            record["version"] = "rolling documentation/default branch; no deployment version locked"
        record["page_title"] = " ".join(parser.titles)
        if not record["page_title"] or re.search(r"page not found|^404", record["page_title"], re.I):
            raise ValueError("Missing title or soft 404")
        record["result"] = "FETCHED"
    except Exception as error:
        record.update(result="UNAVAILABLE", error=str(error))
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checked-on", required=True, type=lambda value: date.fromisoformat(value).isoformat())
    args = parser.parse_args()
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        records = list(pool.map(lambda row: fetch(row, args.checked_on), source_rows()))
    (HERE / "source-checks.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n")
    failed = [r["id"] for r in records if r["result"] != "FETCHED"]
    print(json.dumps({"sources": len(records), "unavailable": failed}, ensure_ascii=False))
    raise SystemExit(bool(failed))
