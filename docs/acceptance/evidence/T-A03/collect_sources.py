#!/usr/bin/env python3
"""Read fixed public official URLs; save metadata only, never install or execute downloads."""
import concurrent.futures
import datetime as dt
import hashlib
import json
from pathlib import Path
import urllib.request

HERE = Path(__file__).resolve().parent
CATALOG = [
 ('A03-S01','https://blog.gitea.com/release-of-28.3.0/','Gitea release/security'),
 ('A03-S02','https://blog.gitea.com/release-of-28.0.0/','Gitea migration/outbound policy'),
 ('A03-S03','https://www.postgresql.org/support/versioning/','PostgreSQL support window'),
 ('A03-S04','https://www.postgresql.org/support/security/','PostgreSQL security notices'),
 ('A03-S05','https://github.com/caddyserver/caddy/releases/tag/v2.11.9','Caddy release/security'),
 ('A03-S06','https://docs.docker.com/engine/release-notes/29/','Engine security fixes'),
 ('A03-S07','https://github.com/docker/compose/releases/tag/v5.7.0','Compose release'),
 ('A03-S08','https://blog.gitea.com/release-of-runner-5.0.0/','Runner breaking changes'),
 ('A03-S09','https://www.python.org/downloads/release/python-31216/','Python runtime/security'),
 ('A03-S10','https://pypi.org/pypi/fastapi/0.162.0/json','FastAPI exact metadata'),
 ('A03-S11','https://pypi.org/pypi/uvicorn/0.54.0/json','Uvicorn exact metadata'),
 ('A03-S12','https://pypi.org/pypi/Authlib/1.9.5/json','OAuth library exact metadata'),
 ('A03-S13','https://pypi.org/pypi/psycopg/3.3.8/json','DB driver exact metadata'),
 ('A03-S14','https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1','Gitleaks release'),
 ('A03-S15','https://github.com/semgrep/semgrep/releases/tag/v1.184.0','Semgrep release'),
 ('A03-S16','https://github.com/google/osv-scanner/releases/tag/v2.7.0','OSV-Scanner release'),
 ('A03-S17','https://docs.semgrep.dev/licensing','Engine and rules licenses differ'),
 ('A03-S18','https://google.github.io/osv.dev/data/','Per-source data licenses'),
 ('A03-S19','https://docs.gitlab.com/install/requirements/','Mature alternative sizing'),
 ('A03-S20','https://docs.gitlab.com/install/docker/','Mature alternative deployment'),
 ('A03-S21','https://fastapi.tiangolo.com/release-notes/','Framework release/security review input'),
 ('A03-S22','https://docs.gitea.com/runner/jobs/','Job daemon exposure requires explicit rejection'),
 ('A03-S23','https://docs.gitea.com/installation/database-prep/','Gitea PostgreSQL compatibility documentation'),
]


def fetch(entry):
    sid, url, purpose = entry
    row = dict(id=sid, url=url, purpose=purpose,
               checked_at_utc=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
               result='UNAVAILABLE', http_status=None, response_sha256=None, metadata=None)
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Luojia-W1-document-check/1.0'})
        with urllib.request.urlopen(req, timeout=25) as response:
            body = response.read(4 * 1024 * 1024 + 1)
            if len(body) > 4 * 1024 * 1024:
                raise ValueError('response exceeds metadata fetch cap')
            row.update(http_status=response.status, final_url=response.url,
                       response_sha256=hashlib.sha256(body).hexdigest(), bytes=len(body), result='FETCHED')
        if 'pypi.org/pypi/' in url:
            data = json.loads(body)
            info = data['info']
            row['metadata'] = {k: info.get(k) for k in ('name','version','requires_python','license_expression','license','requires_dist')}
            row['metadata']['published_vulnerabilities'] = data.get('vulnerabilities', [])
    except Exception as error:
        row.update(result='UNAVAILABLE', metadata=None,
                   http_status=getattr(error, 'code', row['http_status']))
        row['error_type'] = type(error).__name__  # no raw URL/token/error bodies
    return row


def main():
    path = HERE / 'sources.json'
    old = json.loads(path.read_text()) if path.exists() else None
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        records = list(pool.map(fetch, CATALOG))
    result = dict(checked_on='2026-11-07', scope='public official metadata only; no binary, image or dependency audit', sources=records)
    if old:
        result['previous_attempts'] = old.get('previous_attempts', []) + [old['sources']]
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    missing = [r['id'] for r in records if r['result'] != 'FETCHED']
    print(json.dumps(dict(fetched=len(records)-len(missing), total=len(records), unavailable=missing)))
    return bool(missing)


if __name__ == '__main__':
    raise SystemExit(main())
