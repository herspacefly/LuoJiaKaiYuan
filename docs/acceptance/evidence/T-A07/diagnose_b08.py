"""One harmless positive push diagnostic, preserving only bounded error codes."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

TREE = Path('/tmp/luojia-d04-a07-20261119-r2')
OUT = Path('/tmp/luojia-a07-r2-20261119/b08-diagnostic.json')
sys.path.insert(0, str(TREE / 'infra/platform'))
from verify_b08_receive import Demo

assert os.getuid() == 0 and not OUT.exists()
demo = Demo(Path('/tmp/luojia-a07-r2-20261119/b08-current-policy.json'), TREE / '.local/b08.pack',
            TREE / '.local/b08-fixture.json', TREE / 'infra/scanner',
            Path('/tmp/luojia-a07-20261119/.venv/bin/python'), OUT)
result = {'source_commit': '984350b65f8ad968462025eb996284e2ca93b434', 'result': 'FAIL',
          'kind': 'one-fixed-clean-push-diagnostic-not-acceptance'}
try:
    demo.preflight(); demo.start(); demo.bootstrap(); demo.create_scenarios()
    demo.start_controller(); demo.install_hooks(); demo.start_gateway(); demo.watchdog()
    before = demo.refs('b08-http-clean')
    pushed = demo.push('b08-http-clean', 'clean-first-scan', transport='http')
    result.update(exit_code=pushed.returncode, refs_before=before, refs_after=demo.refs('b08-http-clean'),
        hook_codes=sorted(set(code.decode('ascii') for code in re.findall(
            rb'LJ-B08: receive rejected \(([A-Z0-9_]{1,96})\)', pushed.stderr)))[:8],
        stdout_sha256=hashlib.sha256(pushed.stdout).hexdigest(),
        stderr_sha256=hashlib.sha256(pushed.stderr).hexdigest())
    result['result'] = 'PASS' if pushed.returncode == 0 else 'FAIL'
except Exception as exc:
    result['error_type'] = type(exc).__name__
finally:
    result['cleanup_errors'] = demo.cleanup()
    OUT.write_text(json.dumps(result, indent=2) + '\n')
    OUT.chmod(0o600)
print(json.dumps(result))
