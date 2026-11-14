#!/usr/bin/env python3
"""Install the one locked controller wheel into a task-private pip-free venv.

Use only on the T-B05 demo host with Python 3.12/amd64. No setup.py, build hook,
network request or system Python modification is performed.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import sysconfig
import zipfile


def install():
    deployment = Path('/opt/luojia/b05-demo')
    if (os.geteuid() != 0 or sys.version_info[:2] != (3, 12)
            or Path(sys.prefix) != deployment / '.local/venv'):
        raise RuntimeError('requires private T-B05 Python 3.12 venv and root')
    lock = json.loads((deployment / 'infra/runner/controller-dependency.lock.json').read_text())
    wheel = deployment / '.local/PyYAML.whl'
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != lock['sha256']:
        raise RuntimeError('controller wheel digest mismatch')
    target = Path(sysconfig.get_path('purelib'))
    with zipfile.ZipFile(wheel) as archive:
        entries = archive.infolist()
        if sum(v.file_size for v in entries) > 8 * 1024**2:
            raise RuntimeError('wheel size bound')
        for entry in entries:
            path = Path(entry.filename)
            if (path.is_absolute() or '..' in path.parts
                    or stat.S_ISLNK(entry.external_attr >> 16)
                    or not path.parts or path.parts[0] not in {'yaml', '_yaml', 'pyyaml-6.0.3.dist-info'}):
                raise RuntimeError('unexpected wheel path')
        archive.extractall(target)
    import yaml
    if yaml.__version__ != '6.0.3':
        raise RuntimeError('controller parser version mismatch')
    print(json.dumps({'installed': 'PyYAML', 'version': yaml.__version__, 'sha256': lock['sha256']}))


if __name__ == '__main__':
    install()
