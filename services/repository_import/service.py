"""POSIX/Python 3.11+ mirror worker with create-only, atomic target updates."""
import base64
import os
from pathlib import Path
import re
import selectors
import shutil
import signal
import subprocess
import tempfile
import time
from urllib.parse import quote, urlsplit

MAX_OUTPUT = 256 * 1024
COMPONENT = r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}'


class _Failure(Exception):
    def __init__(self, code, detail=''):
        self.code, self.detail = code, detail


def redact(text, secrets=()):
    """Remove raw, URL-encoded and Basic-auth forms before returning diagnostics."""
    for secret in sorted((s for s in secrets if isinstance(s, str) and s), key=len, reverse=True):
        for value in (secret, quote(secret, safe=''),
                      base64.b64encode(secret.encode()).decode()):
            text = text.replace(value, '***')
    text = re.sub(r'https?://[^\s/@]+@', lambda m: m.group().split('://')[0] + '://***@', text)
    text = re.sub(r'(?i)(authorization\s*:\s*)(?:basic|bearer)\s+\S+', r'\1***', text)
    text = re.sub(r'\b(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+)\b', '***', text)
    return text


def _run(command, env, timeout):
    """Bound both output and wall time; kill Git and its subprocess group on failure."""
    chunks = {1: bytearray(), 2: bytearray()}
    with subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          start_new_session=True) as process:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ, 1)
                selector.register(process.stderr, selectors.EVENT_READ, 2)
                deadline = time.monotonic() + timeout
                while selector.get_map():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise _Failure('TIMEOUT')
                    for key, _ in selector.select(min(remaining, 0.2)):
                        data = os.read(key.fileobj.fileno(), 16384)
                        if not data:
                            selector.unregister(key.fileobj)
                        else:
                            chunks[key.data].extend(data)
                            if sum(map(len, chunks.values())) > MAX_OUTPUT:
                                raise _Failure('OUTPUT_LIMIT')
                try:
                    process.wait(timeout=max(0.001, deadline - time.monotonic()))
                except subprocess.TimeoutExpired:
                    raise _Failure('TIMEOUT') from None
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            raise
    return process.returncode, chunks[1].decode(errors='replace'), chunks[2].decode(errors='replace')


def _classify(detail, stage):
    text = detail.lower()
    # A URL/ref/OID can contain 401/403/404 without being an HTTP status.
    status = re.search(r'(?:\bhttp(?:/[0-9.]+)?(?:\s+(?:error|status(?: code)?))?[\s:]+|\breturned error:\s*)(401|403|404)\b', text)
    status = status.group(1) if status else None
    if status == '401' or 'authentication failed' in text or 'invalid username or token' in text:
        return 'AUTH_FAILED'
    if status == '403' or 'permission denied' in text or 'write access' in text:
        return 'PERMISSION_DENIED'
    if status == '404' or re.search(r'''\brepository\s+(?:['"][^\r\n]*?['"]\s+)?not found\b''', text):
        return 'NOT_FOUND_OR_NO_ACCESS'
    if 'timed out' in text or 'timeout' in text:
        return 'TIMEOUT'
    if any(s in text for s in ('could not resolve', 'unable to access', 'ssl_', 'ssl ', 'connection reset', 'unexpected eof')):
        return 'NETWORK_ERROR'
    if stage == 'push' and 'stale info' in text:
        return 'TARGET_CHANGED'
    return 'PUSH_REJECTED' if stage == 'push' else 'GIT_ERROR'


MESSAGES = {
    'OK': '代码及全部 Git 引用导入并校验成功。',
    'INVALID_INPUT': '仓库地址、目标路径或凭据格式不正确。',
    'GIT_NOT_INSTALLED': '服务器未安装 Git。',
    'AUTH_FAILED': '认证失败，请检查令牌是否有效或已过期。',
    'PERMISSION_DENIED': '权限不足，请检查源库读取权限或目标库写入权限。',
    'NOT_FOUND_OR_NO_ACCESS': '仓库不存在或当前令牌无权访问；GitHub 私库未授权也可能返回 404。',
    'TARGET_NOT_EMPTY': '目标仓库不是空库，已停止以免覆盖现有数据。',
    'TARGET_CHANGED': '目标在导入期间发生变化，已拒绝覆盖；请检查并发写入。',
    'TIMEOUT': 'Git 操作超时，请检查网络或调整任务时限。',
    'NETWORK_ERROR': '网络、DNS 或 TLS 连接失败。',
    'OUTPUT_LIMIT': 'Git 输出超过任务限制，已终止。',
    'GIT_ERROR': 'Git 操作失败，请查看已脱敏的诊断。',
    'PUSH_REJECTED': '目标拒绝镜像推送，请检查分支保护、隐藏引用及写入权限。',
    'VERIFY_FAILED': '目标引用与镜像不一致，不计为导入成功。',
    'CLEANUP_FAILED': '临时文件删除失败，请由维护者清理隔离任务目录。',
    'INTERNAL_ERROR': '导入服务内部错误。',
}


def _validate(source, target_path, platform_url, credentials, timeout):
    if not isinstance(timeout, (int, float)) or not 0 < timeout <= 3600:
        raise _Failure('INVALID_INPUT')
    for value in (source, target_path, platform_url, *credentials):
        if not isinstance(value, str) or not value or len(value) > 8192 or any(c.isspace() or ord(c) < 32 for c in value):
            raise _Failure('INVALID_INPUT')
    # Input URLs can never contain credentials, query strings, arbitrary hosts or ports.
    if not re.fullmatch(r'https://github\.com/(' + COMPONENT + r')/(' + COMPONENT + r')', source):
        raise _Failure('INVALID_INPUT')
    if not re.fullmatch(COMPONENT + '/' + COMPONENT, target_path):
        raise _Failure('INVALID_INPUT')
    if any(s in source + '/' + target_path for s in ('..', '\\', '%')):
        raise _Failure('INVALID_INPUT')
    base = urlsplit(platform_url)
    if (base.scheme != 'https' or not base.hostname or base.username or base.password
            or base.query or base.fragment or '%' in platform_url or '..' in base.path
            or '\\' in platform_url):
        raise _Failure('INVALID_INPUT')
    try:
        base.port
    except ValueError:
        raise _Failure('INVALID_INPUT') from None
    return source if source.endswith('.git') else source + '.git', platform_url.rstrip('/') + '/' + target_path.removesuffix('.git') + '.git'


def import_repository(source_url, github_pat, target_path, *, platform_url,
                      target_username, target_token, timeout=300, work_root=None,
                      ca_file=None):
    """Synchronous worker, not an HTTP route. platform_url/work_root are server config.

    Target must be created and authorized by the caller; existing refs are never overwritten.
    Each Git command has its own timeout. Never log function arguments or env.
    """
    stage, code, detail, temporary, changed = 'validate', 'OK', '', None, False
    secrets = (github_pat, target_token,
               'x-access-token:' + github_pat if isinstance(github_pat, str) else '',
               target_username + ':' + target_token if isinstance(target_username, str) and isinstance(target_token, str) else '')
    try:
        source, target = _validate(source_url, target_path, platform_url,
                                   (github_pat, target_username, target_token), timeout)
        if ca_file is not None and not Path(ca_file).is_file():
            raise _Failure('INVALID_INPUT')
        git = shutil.which('git')
        if not git:
            raise _Failure('GIT_NOT_INSTALLED')
        temporary = tempfile.TemporaryDirectory(prefix='luojia-import-', dir=work_root)
        root = Path(temporary.name)
        home = root / 'home'
        home.mkdir(mode=0o700)
        mirror = root / 'mirror.git'
        # Ignore inherited Git config/proxies/trace variables and credential stores.
        environment = {'PATH': os.defpath, 'HOME': str(home), 'LC_ALL': 'C',
                       'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
                       'GIT_TERMINAL_PROMPT': '0',
                       'GIT_ASKPASS': str(Path(__file__).with_name('askpass.py'))}
        flags = ['-c', 'credential.helper=', '-c', 'core.hooksPath=/dev/null',
                 '-c', 'protocol.allow=never', '-c', 'protocol.https.allow=always',
                 '-c', 'http.followRedirects=false', '-c', 'http.sslVerify=true',
                 '-c', 'fetch.fsckObjects=true', '-c', 'transfer.fsckObjects=true']
        if ca_file is not None:
            flags += ['-c', 'http.sslCAInfo=' + str(Path(ca_file).resolve())]

        def run(args, username='', token=''):
            env = dict(environment, LJ_GIT_USERNAME=username, LJ_GIT_TOKEN=token)
            status, out, err = _run([git, *flags, *args], env, timeout)
            if status:
                raise _Failure(_classify(err, stage), err)
            return out

        stage = 'target_preflight'
        if run(['ls-remote', '--refs', target], target_username, target_token).strip():
            raise _Failure('TARGET_NOT_EMPTY')
        stage = 'clone'
        run(['clone', '--mirror', '--quiet', '--', source, str(mirror)], 'x-access-token', github_pat)
        stage = 'integrity'
        run(['--git-dir=' + str(mirror), 'fsck', '--full', '--strict'])
        refs = run(['--git-dir=' + str(mirror), 'for-each-ref', '--format=%(objectname) %(refname)'])
        stage = 'remote'
        run(['--git-dir=' + str(mirror), 'remote', 'set-url', 'origin', target])
        stage = 'push'
        # A raw --mirror push deletes refs created after the empty preflight,
        # even when combined with --force-with-lease. For an initially empty
        # target, explicit create-only refspecs produce the same complete ref
        # set without deletion. The receive side atomically checks each zero
        # old-OID lease; no process-local lock or advisory caller flag is needed.
        source_refs = [line.split() for line in refs.splitlines() if line.strip()]
        if source_refs:
            changed = True  # A timeout may happen after the remote accepted it.
            leases = ['--force-with-lease=' + ref + ':' for oid, ref in source_refs]
            refspecs = [oid + ':' + ref for oid, ref in source_refs]
            run(['-c', 'remote.origin.mirror=false', '--git-dir=' + str(mirror),
                 'push', '--atomic', '--no-mirror', '--quiet',
                 *leases, 'origin', *refspecs], target_username, target_token)
        stage = 'verify'
        remote = run(['ls-remote', '--refs', target], target_username, target_token)
        normalize = lambda text: {tuple(line.split()) for line in text.splitlines() if line.strip()}
        if normalize(refs) != normalize(remote):
            raise _Failure('VERIFY_FAILED')
        stage = 'done'
    except _Failure as error:
        code, detail = error.code, error.detail
    except Exception:
        code = 'INTERNAL_ERROR'  # Do not return exception repr/traceback with secrets.
    finally:
        if temporary is not None:
            try:
                temporary.cleanup()
            except Exception:
                code, detail = 'CLEANUP_FAILED', ''
    return {'ok': code == 'OK', 'code': code, 'stage': stage, 'message': MESSAGES[code],
            'error_log': redact(detail, secrets)[-2000:],
            'target_may_have_changed': changed}
