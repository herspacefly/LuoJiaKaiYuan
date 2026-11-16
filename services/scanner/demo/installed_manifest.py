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
        if file.is_symlink():
            files[key] = 'link:' + os.readlink(file)
        else:
            result = hashlib.sha256()
            with file.open('rb') as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b''):result.update(chunk)
            files[key] = result.hexdigest()
    value = {'semgrep_version': '1.184.0', 'files': files}
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()
    (root / 'installed-files.json').write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


if __name__ == '__main__': print(create(sys.argv[1]))
