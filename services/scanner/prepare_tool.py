"""Prepare pinned Gitleaks release bytes; NEVER execute the binary.

Run outside the input repository. No pip/install hooks or tar extraction.
"""
import hashlib
import io
import json
from pathlib import Path
import tarfile
import urllib.request

HERE = Path(__file__).resolve().parent
LOCK = HERE / 'luojia_scanner/profiles/profile.lock.json'
TARGET = HERE / '.local/tools/gitleaks-8.30.1-linux-amd64'
LIMIT = 24 * 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def download(url):
    with urllib.request.urlopen(url, timeout=30) as response:
        data = response.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError('DOWNLOAD_LIMIT')
    return data


def unpack(archive):
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:gz') as stream:
        members = [m for m in stream.getmembers() if m.name == 'gitleaks']
        if len(members) != 1 or not members[0].isfile() or members[0].size > 32 * 1024 * 1024:
            raise ValueError('ARCHIVE_CONTENT')
        return stream.extractfile(members[0]).read()  # read ONLY, never extract to filesystem


def prepare():
    lock = json.loads(LOCK.read_bytes())['tool']
    if TARGET.is_symlink():
        raise ValueError('LOCAL_TARGET')
    if TARGET.exists():
        if sha(TARGET.read_bytes()) != lock['binary_sha256']:
            raise ValueError('LOCAL_INTEGRITY')
        return 'ALREADY_PREPARED_NOT_EXECUTED'
    official = 'https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/'
    if (lock['archive_url'] != official + 'gitleaks_8.30.1_linux_x64.tar.gz' or
        lock['checksums_url'] != official + 'gitleaks_8.30.1_checksums.txt'):
        raise ValueError('UNAPPROVED_SOURCE')
    checksums = download(lock['checksums_url'])
    archive = download(lock['archive_url'])
    if sha(checksums) != lock['checksums_sha256'] or sha(archive) != lock['archive_sha256']:
        raise ValueError('RELEASE_INTEGRITY')
    binary = unpack(archive)
    if sha(binary) != lock['binary_sha256']:
        raise ValueError('BINARY_INTEGRITY')
    TARGET.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with TARGET.open('xb') as out:
        out.write(binary)
    TARGET.chmod(0o400)
    return 'PREPARED_NOT_EXECUTED'


if __name__ == '__main__':
    try:
        print(prepare())
    except Exception:
        raise SystemExit('TOOL_PREPARATION_FAILED; no tool executed') from None
