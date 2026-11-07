#!/usr/bin/env python3
"""Read public official metadata/docs only; never download binaries, packages or run tools."""
import base64
import concurrent.futures
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import urllib.request
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
COLLECTED_ON = dt.datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()

def api(endpoint):
    return json.loads(subprocess.run(['gh', 'api', endpoint], check=True,
                                    capture_output=True, text=True, timeout=40).stdout)

def component(args):
    name, repo, ref, license_path = args
    commit = api(f'repos/{repo}/commits/{ref}')
    sha = commit['sha']
    lic = api(f'repos/{repo}/contents/{license_path}?ref={sha}')
    content = base64.b64decode(lic['content'])
    result = dict(id=name, repository=repo, ref=ref, commit=sha,
                  committed_at=commit['commit']['committer']['date'],
                  license_url=lic['html_url'], license_sha256=hashlib.sha256(content).hexdigest())
    if name != 'malicious-packages':
        release = api(f'repos/{repo}/releases/tags/{ref}')
        result.update(release_url=release['html_url'], published_at=release['published_at'])
    return result

URLS = {
    'gitleaks': 'https://github.com/gitleaks/gitleaks',
    'semgrep-license': 'https://docs.semgrep.dev/licensing',
    'semgrep-ignore': 'https://docs.semgrep.dev/ignore-oss',
    'semgrep-cli': 'https://docs.semgrep.dev/cli-reference',
    'osv-support': 'https://google.github.io/osv-scanner/supported-languages-and-lockfiles/',
    'osv-offline': 'https://google.github.io/osv-scanner/usage/',
    'osv-api': 'https://google.github.io/osv.dev/api/',
    'osv-data': 'https://google.github.io/osv.dev/data/',
    'malware-scope': 'https://github.com/ossf/malicious-packages',
    'openai-model': 'https://developers.openai.com/api/docs/models/gpt-4.1-mini',
    'openai-data': 'https://developers.openai.com/api/docs/guides/your-data',
    'openai-regions': 'https://developers.openai.com/api/docs/supported-countries',
    'anthropic-price': 'https://platform.claude.com/docs/en/about-claude/pricing',
    'anthropic-data': 'https://platform.claude.com/docs/en/manage-claude/api-and-data-retention',
    'anthropic-regions': 'https://www.anthropic.com/supported-countries',
}

def page(item):
    key, url = item
    row = dict(id=key, url=url, reviewed_on=COLLECTED_ON)
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Luojia-W1-readonly/1.0'})
        with urllib.request.urlopen(req, timeout=30) as response:
            body = response.read(5_000_001)
            if len(body) > 5_000_000:
                raise ValueError('document exceeds collection budget')
            row.update(status='FETCHED', http=response.status, final_url=response.url,
                       content_sha256=hashlib.sha256(body).hexdigest(), bytes=len(body))
    except Exception as exc:
        row.update(status='UNAVAILABLE', error=f'{type(exc).__name__}: {exc}')
    return row

def main():
    specs = [('gitleaks', 'gitleaks/gitleaks', 'v8.30.1', 'LICENSE'),
             ('semgrep-ce', 'semgrep/semgrep', 'v1.184.0', 'LICENSE'),
             ('osv-scanner', 'google/osv-scanner', 'v2.7.0', 'LICENSE'),
             ('malicious-packages', 'ossf/malicious-packages',
              'e39cb5053ace9f276ccacd176f12cd7e3d1330e3', 'LICENSE')]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        components = list(pool.map(component, specs))
        sources = list(pool.map(page, URLS.items()))
    config = api('repos/gitleaks/gitleaks/contents/config/gitleaks.toml?ref=' + components[0]['commit'])
    config_body = base64.b64decode(config['content'])
    selected = ['aws-access-token', 'github-pat', 'github-fine-grained-pat', 'gitlab-pat',
                'private-key', 'openai-api-key', 'anthropic-api-key']
    if not all(('id = \"' + rule + '\"').encode() in config_body for rule in selected):
        raise ValueError('selected upstream rule ID missing')
    output = dict(gitleaks_config=dict(url=config['html_url'], sha256=hashlib.sha256(config_body).hexdigest(),
                                      selected_ids_verified=selected), checked_on=COLLECTED_ON, fetched_at=dt.datetime.now(dt.timezone.utc).isoformat(),
                  evidence_kind='official_metadata_only', components=components, sources=sources,
                  binary_verification='NOT_RUN', scanner_execution='NOT_RUN', model_calls='NOT_RUN')
    (HERE/'sources.json').write_text(json.dumps(output, indent=2, ensure_ascii=False)+'\n')
    print(json.dumps(dict(components=len(components), fetched=sum(s['status']=='FETCHED' for s in sources),
                         unavailable=[s['id'] for s in sources if s['status']!='FETCHED'])))
    return 0 if all(s['status'] == 'FETCHED' for s in sources) else 1

if __name__ == '__main__':
    raise SystemExit(main())
