"""Observe exact PR fields around fixed, temporary ref state changes; no CI job."""
from pathlib import Path
import sys
ROOT = Path('/tmp/luojia-c08-native-d09-f28171e-gate-confirmed')
sys.path.insert(0, str(ROOT / 'tests/integration/security_bypass'))
import bootstrap
import verify_native_candidate as native
import json
import os
import subprocess
import tempfile
import time

SOURCE = 'f28171ecc73574cc8a6a8e333b9e1cb935366566'
REPORT = Path('/tmp/luojia-d09-real-f28171e/ref-diagnostic.json')
assert os.getuid() == 0 and not REPORT.exists()
assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() == SOURCE
assert not subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT).strip()
os.umask(0o077)
native.ci.DEPLOY = native.ci.demo.DEPLOY = ROOT
result = {'source_commit': SOURCE, 'kind': 'real_gitea_ref_diagnostic_no_ci', 'observations': []}
with tempfile.TemporaryDirectory(prefix='luojia-d09-ref-diagnostic-') as folder:
    local = Path(folder)
    fixture = native.ci.Fixture(local)
    try:
        fixture.start()
        repo = local / 'gitea-data/git/repositories/b05-owner/reviewed-fixed.git'
        candidate = native.ci.new_pr_candidate(fixture, prepare_head=lambda base: native.signed_head(fixture, repo, local, base))
        def record(label):
            pull = fixture.api.call('GET', fixture.base + '/pulls/' + str(candidate['pr_id']))
            result['observations'].append({'label': label, 'actual_refs': native.git(repo, 'for-each-ref', '--format=%(refname) %(objectname)').decode().splitlines(),
                'state': pull.get('state'), 'draft': pull.get('draft'), 'merged': pull.get('merged'),
                'author': pull['user']['id'],
                'head': {k: pull['head'].get(k) for k in ('sha', 'ref', 'repo_id')},
                'base': {k: pull['base'].get(k) for k in ('sha', 'ref', 'repo_id')}})
            return pull
        original = record('initial')
        head, base = original['head']['sha'], original['base']['sha']
        for ref, old, replacement in [('refs/heads/pr-success', head, base), ('refs/heads/main', base, head)]:
            native.git(repo, 'update-ref', ref, replacement, old)
            try:
                record('temporarily-moved-' + ref)
            finally:
                native.git(repo, 'update-ref', ref, old, replacement)
            record('restored-' + ref)
        container = fixture.checked_container(fixture.containers()[0])['Id']
        native.ci.demo.command(native.ci.DOCKER + ['restart', container])
        native.ci.wait_for(lambda: fixture.api.call('GET', '/version'))
        record('after-restart')
        result['diagnostic_completed'] = True
    finally:
        result['fixture_cleanup'] = fixture.close()
        REPORT.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
