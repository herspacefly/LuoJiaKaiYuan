#!/usr/bin/env python3
"""Install the existing B05 locked parser into D04's ignored local directory."""
import hashlib
import json
from pathlib import Path
import platform
import stat
import sys
import urllib.request
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def main():
    if sys.version_info[:2] != (3,12) or platform.machine() not in {'x86_64','AMD64'}:
        raise RuntimeError('existing wheel lock requires CPython3.12 amd64')
    lock=json.loads((ROOT/'infra/runner/controller-dependency.lock.json').read_text())
    folder=HERE/'.local'
    folder.mkdir(mode=0o700,exist_ok=True)
    wheel=folder/'PyYAML.whl'
    if not wheel.is_file():
        with urllib.request.urlopen(lock['url'],timeout=30) as response:
            raw=response.read(2*1024*1024+1)
        if len(raw)>2*1024*1024 or hashlib.sha256(raw).hexdigest()!=lock['sha256']:
            raise RuntimeError('locked wheel hash/size mismatch')
        wheel.write_bytes(raw)
    if hashlib.sha256(wheel.read_bytes()).hexdigest()!=lock['sha256']:
        raise RuntimeError('cached wheel hash mismatch')
    target=folder/'controller'
    with zipfile.ZipFile(wheel) as archive:
        if sum(i.file_size for i in archive.infolist())>8*1024*1024:
            raise RuntimeError('wheel unpack bound')
        for i in archive.infolist():
            p=Path(i.filename)
            if (p.is_absolute() or '..' in p.parts or stat.S_ISLNK(i.external_attr>>16)
                    or p.parts[0] not in {'yaml','_yaml','pyyaml-6.0.3.dist-info'}):
                raise RuntimeError('unexpected locked wheel path')
        archive.extractall(target)
    print(json.dumps({'name':lock['name'],'version':lock['version'],'sha256':lock['sha256'],
                      'pythonpath':str(target.relative_to(ROOT))}))


if __name__=='__main__':main()
