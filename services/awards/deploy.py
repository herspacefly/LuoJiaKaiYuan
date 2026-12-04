"""Deploy an awards release and merge only its proxy and footer fragments.

This script runs on the platform host. The original bind-mounted inode is kept
when changing the Caddyfile. Backups persist independently of the release.
"""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parent


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def replace_contents(path, content):
    with path.open("r+b") as target:
        target.write(content)
        target.truncate()
        target.flush()
        os.fsync(target.fileno())


def install_caddy(source):
    fragment = (ROOT / "Caddy.fragment").read_bytes()
    if b"@luojia_awards" in source:
        if fragment in source.replace(b"\n\t", b"\n"):
            return source
        raise RuntimeError("An awards route already exists; review the current Caddyfile")
    anchor = b"\t@office path "
    if source.count(anchor) != 1:
        raise RuntimeError("Cannot identify the current platform TLS site")
    section = b"".join(b"\t" + row + b"\n" if row else b"\n" for row in fragment.splitlines())
    return source.replace(anchor, section + b"\n" + anchor, 1)


def probe(args, path, needle=None):
    hostname = urlsplit(args.origin).hostname
    port = urlsplit(args.origin).port or 443
    raw = run("curl", "--silent", "--show-error", "--fail", "--max-time", "3", "--noproxy", "*",
              "--cacert", args.ca, "--connect-to", "{}:{}:127.0.0.1:{}".format(hostname, port, port),
              args.origin + path, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout
    if needle and needle not in raw:
        raise RuntimeError("Unexpected response from " + path)


def wait_for(args, checks):
    for _ in range(25):
        try:
            for path, needle in checks:
                probe(args, path, needle)
            return
        except (subprocess.CalledProcessError, RuntimeError):
            time.sleep(1)
    raise RuntimeError("Deployment health checks did not pass")


def deploy(args):
    caddyfile = Path(args.caddyfile)
    footer = Path(args.footer)
    before = {path: path.read_bytes() for path in (caddyfile, footer)}
    after_caddy = install_caddy(before[caddyfile])
    fragment = (ROOT / "footer.fragment").read_bytes()
    after_footer = before[footer]
    if fragment not in after_footer:
        old = fragment.replace(b" data-repository-account=\"{{.SignedUser.ID}}\"", b"")
        old_matches = [entry for entry in (old.replace(b"?v=2", b"?v=1"), old.replace(b"?v=2", b""))
                       if after_footer.count(entry) == 1]
        if len(old_matches) == 1 and after_footer.count(b"/awards/static/native.js") == 1:
            after_footer = after_footer.replace(old_matches[0], fragment)
        elif b"/awards/static/native.js" in after_footer:
            raise RuntimeError("The live footer contains a different awards entry")
        else:
            after_footer = after_footer.rstrip(b"\n") + b"\n" + fragment
    backup = Path(tempfile.mkdtemp(prefix="awards-", dir=args.backups))
    for path, content in before.items():
        saved = backup / path.name
        saved.write_bytes(content)
        saved.chmod(0o600)
    (backup / "sha256").write_text("".join("{}  {}\n".format(hashlib.sha256(data).hexdigest(), path.name)
                                         for path, data in before.items()))
    candidate = backup / "candidate.Caddyfile"
    candidate.write_bytes(after_caddy)
    print("Backup:", backup, flush=True)
    run("docker", "exec", "-i", args.caddy, "caddy", "validate", "--config", "-", "--adapter", "caddyfile",
        input=after_caddy)
    if any(path.read_bytes() != content for path, content in before.items()):
        raise RuntimeError("Platform files changed during deployment; retry from the new baseline")
    try:
        replace_contents(caddyfile, after_caddy)
        replace_contents(footer, after_footer)
        run("docker", "restart", args.caddy, args.gitea)
        wait_for(args, [("/", b"/awards/static/native.js"), ("/api/healthz", None),
                        ("/awards/health.json", b"ready"), ("/awards/?demo=1", None),
                        ("/awards/static/dist/scene.js", None)])
    except BaseException:
        replace_contents(caddyfile, before[caddyfile])
        replace_contents(footer, before[footer])
        run("docker", "restart", args.caddy, args.gitea)
        wait_for(args, [("/", None), ("/api/healthz", None)])
        raise
    print("Public route, landing page, Gitea health and 3D bundle verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("caddyfile", "footer", "backups", "caddy", "gitea", "origin", "ca"):
        parser.add_argument("--" + name, required=True)
    deploy(parser.parse_args())
