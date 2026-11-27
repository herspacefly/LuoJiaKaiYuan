#!/usr/bin/env python3
"""Apply the reviewed LFS/UI delta to an existing LuoJia test deployment.

This deliberately does not run Docker.  It prepares an atomic, recoverable
configuration change and a Compose override; the operator separately reviews
``docker compose config`` before recreating the Gitea container.
"""
import argparse
import base64
import configparser
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
from urllib.parse import urlsplit

LFS_SETTINGS = {
    'server': {
        'LFS_START_SERVER': 'true',
        'LFS_ALLOW_PURE_SSH': 'false',
        'LFS_JWT_SECRET_URI': 'file:/run/secrets/lfs_jwt_secret',
        'LFS_MAX_FILE_SIZE': '100000000',
    },
    'lfs': {'STORAGE_TYPE': 'local', 'PATH': '/var/lib/gitea/data/lfs'},
    'repository.upload': {'ENABLED': 'true', 'FILE_MAX_SIZE': '100', 'MAX_FILES': '1'},
}
SCRIPT_LINES = (
    '<script nonce="{{ctx.CspScriptNonce}}" src="{{AppSubUrl}}/assets/luojia-lfs.js?v=1" defer></script>',
    '<script nonce="{{ctx.CspScriptNonce}}" src="{{AppSubUrl}}/assets/luojia-file-view.js?v=2" defer></script>',
)
CSS_MARKER = '/* LuoJia LFS and file preview: managed test-server delta */'
CSS_DELTA = CSS_MARKER + '''
.repository.file.editor.upload .lj-lfs-help { margin: 0 0 14px !important; }
.repository.file.editor.upload .lj-lfs-help p { margin: 6px 0 0; }
.repository.file.editor.upload .lj-lfs-status { min-height: 1.5em; margin: 10px 0 0; color: var(--color-text-light-2); }
.repository .file-actions .lj-file-action { white-space: nowrap; }
.repository .lj-pdf-preview { display: block; width: 100%; min-height: min(78vh, 920px); border: 0; background: var(--color-box-body); }
.repository .lj-preview-fallback { margin: 24px !important; }
.repository .lj-office-note { display: block; padding: 10px 14px; color: var(--color-text-light-2); background: var(--color-info-bg); border: 1px solid var(--color-info-border); border-top: 0; }
@media (max-width: 767.98px) {
  .repository .file-actions .lj-file-action { padding-left: 10px; padding-right: 10px; }
  .repository .lj-pdf-preview { min-height: 68vh; }
}
'''


class Refused(RuntimeError):
    pass


def _render(original, settings):
    """Update only owned INI keys while preserving unrelated secrets/comments."""
    checked = configparser.ConfigParser(interpolation=None, strict=True)
    checked.read_string('[DEFAULT]\n' + original)
    lines = original.splitlines(keepends=True)
    for section, values in settings.items():
        section_pattern = re.compile(r'^\s*\[' + re.escape(section) + r'\]\s*$', re.I)
        start = next((index for index, line in enumerate(lines)
                      if section_pattern.match(line.strip())), None)
        if start is None:
            if lines and not lines[-1].endswith('\n'):
                lines[-1] += '\n'
            lines.extend(['\n[' + section + ']\n'])
            start = len(lines) - 1
        end = next((index for index in range(start + 1, len(lines))
                    if lines[index].lstrip().startswith('[')), len(lines))
        body = lines[start + 1:end]
        for key, value in values.items():
            key_pattern = re.compile(r'^\s*' + re.escape(key) + r'\s*=', re.I)
            position = next((index for index, line in enumerate(body)
                             if key_pattern.match(line)), None)
            replacement = key + ' = ' + value + '\n'
            if position is None:
                if body and not body[-1].endswith('\n'):
                    body[-1] += '\n'
                body.append(replacement)
            else:
                body[position] = replacement
        lines[start + 1:end] = body
    result = ''.join(lines)
    verified = configparser.ConfigParser(interpolation=None, strict=True)
    verified.read_string('[DEFAULT]\n' + result)
    for section, values in settings.items():
        for key, value in values.items():
            if verified.get(section, key) != value:
                raise Refused('configuration verification failed')
    return result


def _regular(path, *, private=False):
    if path.is_symlink() or not path.is_file():
        raise Refused('missing or unsafe file: ' + path.name)
    info = path.stat()
    if private:
        parent = path.parent
        if parent.is_symlink() or not parent.is_dir():
            raise Refused('private file parent rejected: ' + path.name)
        allowed_owners = {0, os.getuid(), parent.stat().st_uid}
        if stat.S_IMODE(info.st_mode) & 0o077 or info.st_uid not in allowed_owners:
            raise Refused('private file ownership or mode rejected: ' + path.name)
    return info


def _origin(value):
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except (TypeError, ValueError):
        raise Refused('invalid public origin') from None
    if (parsed.scheme != 'https' or not parsed.hostname or not port
            or parsed.username or parsed.password or parsed.path not in ('', '/')
            or parsed.query or parsed.fragment):
        raise Refused('public origin must be an explicit HTTPS host and port')
    return value.rstrip('/') + '/', parsed.hostname


def _atomic(path, content, *, uid, gid, mode=0o600):
    temporary = path.with_name('.' + path.name + '.new-' + secrets.token_hex(6))
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0)
    descriptor = os.open(temporary, flags, mode)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(content if isinstance(content, bytes) else content.encode())
            stream.flush()
            os.fsync(stream.fileno())
        os.chown(temporary, uid, gid)
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _backup(source, destination):
    if not source.exists():
        return
    if source.is_symlink() or not source.is_file():
        raise Refused('unsafe backup source: ' + source.name)
    target = destination / source.name
    shutil.copy2(source, target, follow_symlinks=False)
    os.chmod(target, 0o600)


def _secret(path, uid, gid):
    if path.exists():
        _regular(path, private=True)
        value = path.read_text().strip()
        try:
            decoded = base64.urlsafe_b64decode(value + '=')
        except ValueError:
            raise Refused('invalid existing LFS secret') from None
        if not re.fullmatch(r'[A-Za-z0-9_-]{43}', value) or len(decoded) != 32:
            raise Refused('invalid existing LFS secret')
        return False
    value = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b'=') + b'\n'
    _atomic(path, value, uid=uid, gid=gid)
    return True


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def apply(platform_root, assets_source, public_origin, *, stamp=None):
    root = platform_root.resolve()
    source = assets_source.resolve()
    if platform_root.is_symlink() or not root.is_dir() or assets_source.is_symlink() or not source.is_dir():
        raise Refused('platform root or asset source rejected')
    app_ini = root / '.local/app.ini'
    app_info = _regular(app_ini, private=True)
    custom = root / 'gitea-custom'
    header = custom / 'templates/custom/header.tmpl'
    footer = custom / 'templates/custom/footer.tmpl'
    css = custom / 'public/assets/css/luojia.css'
    for item in (header, footer, css):
        _regular(item)
    source_assets = source / 'public/assets'
    javascript = tuple(source_assets / name for name in ('luojia-lfs.js', 'luojia-file-view.js'))
    for item in javascript:
        _regular(item)

    origin, hostname = _origin(public_origin)
    timestamp = stamp or datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    backup = root / '.local' / ('lfs-deploy-backup-' + timestamp)
    backup.mkdir(mode=0o700)
    if backup.is_symlink():
        raise Refused('backup directory rejected')
    override = root / 'lfs-test.override.json'
    for item in (app_ini, header, footer, css, override,
                 custom / 'public/assets/luojia-lfs.js',
                 custom / 'public/assets/luojia-file-view.js'):
        _backup(item, backup)

    settings = {section: dict(values) for section, values in LFS_SETTINGS.items()}
    settings['server'].update({'ROOT_URL': origin, 'DOMAIN': hostname, 'SSH_DOMAIN': hostname})
    original = app_ini.read_text()
    candidate = _render(original, settings)
    _atomic(app_ini, candidate, uid=app_info.st_uid, gid=app_info.st_gid)

    secret_file = root / '.local/secrets/lfs_jwt_secret'
    secret_file.parent.mkdir(mode=0o700, exist_ok=True)
    secret_created = _secret(secret_file, app_info.st_uid, app_info.st_gid)
    model = {'services': {'gitea': {'volumes': [{
        'type': 'bind', 'source': str(secret_file),
        'target': '/run/secrets/lfs_jwt_secret', 'read_only': True,
        'bind': {'create_host_path': False},
    }]}}}
    _atomic(override, json.dumps(model, indent=2) + '\n',
            uid=app_info.st_uid, gid=app_info.st_gid, mode=0o600)

    header_text = header.read_text()
    header_text = re.sub(r'(luojia\.css\?v=)[^"\s]+', r'\g<1>20261127-lfs1', header_text, count=1)
    _atomic(header, header_text, uid=header.stat().st_uid, gid=header.stat().st_gid, mode=0o644)
    footer_text = footer.read_text()
    missing = [line for line in SCRIPT_LINES if line not in footer_text]
    if missing:
        footer_text = footer_text.rstrip() + '\n' + '\n'.join(missing) + '\n'
        _atomic(footer, footer_text, uid=footer.stat().st_uid, gid=footer.stat().st_gid, mode=0o644)
    css_text = css.read_text()
    if CSS_MARKER not in css_text:
        css_text = css_text.rstrip() + '\n\n' + CSS_DELTA
        _atomic(css, css_text, uid=css.stat().st_uid, gid=css.stat().st_gid, mode=0o644)
    installed = []
    destination = custom / 'public/assets'
    for item in javascript:
        target = destination / item.name
        _atomic(target, item.read_bytes(), uid=destination.stat().st_uid,
                gid=destination.stat().st_gid, mode=0o644)
        installed.append({'name': item.name, 'sha256': _sha(target)})

    receipt = {
        'status': 'APPLIED_RESTART_REQUIRED', 'public_origin': origin,
        'backup': str(backup), 'override': str(override),
        'secret_created': secret_created, 'max_file_bytes': 100_000_000,
        'assets': installed,
    }
    _atomic(backup / 'receipt.json', json.dumps(receipt, ensure_ascii=False, indent=2) + '\n',
            uid=os.getuid(), gid=os.getgid())
    return receipt


def inspect(platform_root, assets_source, public_origin):
    root = platform_root.resolve()
    source = assets_source.resolve()
    _regular(root / '.local/app.ini', private=True)
    for name in ('luojia-lfs.js', 'luojia-file-view.js'):
        _regular(source / 'public/assets' / name)
    origin, _ = _origin(public_origin)
    return {'status': 'READY_TO_APPLY', 'platform_root': str(root),
            'public_origin': origin, 'max_file_bytes': 100_000_000}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--platform-root', required=True, type=Path)
    parser.add_argument('--assets-source', required=True, type=Path)
    parser.add_argument('--public-origin', required=True)
    parser.add_argument('--allow-test-server-write', action='store_true')
    args = parser.parse_args(argv)
    try:
        result = (apply(args.platform_root, args.assets_source, args.public_origin)
                  if args.allow_test_server_write else
                  inspect(args.platform_root, args.assets_source, args.public_origin))
    except (OSError, ValueError, Refused) as exc:
        print(json.dumps({'status': 'REFUSED', 'reason': type(exc).__name__}))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
