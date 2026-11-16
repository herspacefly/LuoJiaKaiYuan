"""Build-time whole tool environment manifest; no scanned-repo input."""
import hashlib
import json
import os
from pathlib import Path
import sys


def create(root):
    root = Path(root); files = {}
    for file in root.rglob('*'):
        if file.is_dir() or '__pycache__' in file.parts or file.suffix == '.pyc' or file.name == 'installed-files.json': continue
        key = str(file.relative_to(root))
        files[key] = 'link:' + os.readlink(file) if file.is_symlink() else hashlib.sha256(file.read_bytes()).hexdigest()
    value = {'semgrep_version': '1.184.0', 'files': files}
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()
    (root / 'installed-files.json').write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


if __name__ == '__main__': print(create(sys.argv[1]))
