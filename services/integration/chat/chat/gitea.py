"""Repository operations for chat's current-user Gitea credential."""
import base64
import codecs
import json
import re
from urllib.parse import quote, urlencode

from c03.app import BoundaryError
from luojia_gitea.client import Client, GiteaError, repository_segment, segment, validate_json_value

SHA = re.compile(r'[a-f0-9]{40}(?:[a-f0-9]{24})?')
MAX_DIFF = 1024 * 1024
MAX_REPOSITORY_FILE = 128 * 1024
MAX_REPOSITORY_RESPONSE = 512 * 1024
MAX_CODE_TREE_ENTRIES = 400
MAX_CODE_SEARCH_FILES = 24
MAX_CODE_SEARCH_MATCHES = 20
MAX_CODE_FILE = 96 * 1024
CODE_EXTENSIONS = {'py', 'js', 'jsx', 'ts', 'tsx', 'c', 'h', 'cc', 'cpp', 'hpp', 'cs', 'go', 'rs',
                   'java', 'kt', 'rb', 'php', 'swift', 'm', 'mm', 'sh', 'bash', 'ps1', 'sql',
                   'html', 'htm', 'css', 'scss', 'vue', 'svelte', 'json', 'yaml', 'yml', 'toml',
                   'md', 'txt', 'ini', 'cfg', 'dockerfile', 'makefile'}
SKIP_CODE_DIRS = {'.git', 'node_modules', 'vendor', 'dist', 'build', '__pycache__', '.venv', 'venv'}
MAX_BINARY_COMMIT_BYTES = 10 * 1024 * 1024
MAX_BINARY_JSON_BYTES = 4 * ((MAX_BINARY_COMMIT_BYTES + 2) // 3) + MAX_REPOSITORY_RESPONSE
MAX_API_BODY = 16 * 1024
REPOSITORY_TEXT_WINDOW = 4096
REPOSITORY_DIRECTORY_WINDOW = 30
_SECRET_PATHS = {'.git', '.ssh', '.gnupg', '.aws', '.azure', '.kube', '.docker', '.netrc', '.git-credentials',
                 '.npmrc', '.pypirc', 'credentials.json', 'secrets.json', 'secrets.yml', 'secrets.yaml',
                 'id_rsa', 'id_dsa', 'id_ecdsa', 'id_ed25519'}
_SECRET_EXTENSIONS = ('.pem', '.key', '.p12', '.pfx', '.jks', '.keystore')
_SECRET_CONTENT = re.compile(
    r'-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----'
    r'|\b(?:gh[pousr]_[A-Za-z0-9_]{24,}|github_pat_[A-Za-z0-9_]{24,}|(?:AKIA|ASIA)[0-9A-Z]{16})\b'
    r'|\b(?:sk-(?:proj-|svcacct-|ant-api[0-9]+-|or-v1-)?[A-Za-z0-9_-]{24,}|xox[baprs]-[A-Za-z0-9-]{16,})\b'
    r'|\b(?:[A-Z][A-Z0-9_]*_)?(?:SECRET|TOKEN|API_KEY|PASSWORD)\s*[:=]\s*[\'"][A-Za-z0-9_.+/=-]{24,}[\'"]',
    re.IGNORECASE,
)


def repository_readable(client, repository_id):
    try:
        client.repo_by_id(repository_id)
    except BoundaryError as exc:
        if exc.status != 404:
            raise
        return False
    return True


class RepositoryClient(Client):
    def repo_by_id(self, repo_id, *, write=False):
        try:
            raw = self.get('/repositories/' + str(repo_id))
        except GiteaError as exc:
            if exc.status in (403, 404):
                raise BoundaryError('NOT_FOUND', 404) from None
            raise
        repo = self.allowed_repo(raw, write=write)
        if repo['id'] != repo_id:
            raise GiteaError('INVALID_REPOSITORY')
        return repo

    def repo_mutation(self, method, path, payload=None):
        """Account-bound administrative calls, with no retry after transmission."""
        if method not in ('PATCH', 'PUT', 'DELETE'):
            raise GiteaError('METHOD_NOT_SUPPORTED')
        body = json.dumps(payload, allow_nan=False).encode() if payload is not None else None
        token = self._token_provider()
        if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', token):
            raise GiteaError('INVALID_CREDENTIAL')
        response = self._transport(method, self._url(path, {}), {
            'Authorization': 'Bearer ' + token, 'Accept': 'application/json',
            'Content-Type': 'application/json', 'User-Agent': 'luojia-chat/1',
        }, body, self.timeout, self.max_bytes)
        if response.status == 204 and not response.body:
            return
        if response.status != 200:
            raise GiteaError('REPOSITORY_MUTATION_REJECTED', response.status)
        # The operation is verified with an independent read, not this body.

    def post_file_changes(self, repo, payload):
        """Submit one bounded Gitea contents transaction with this user's grant."""
        try:
            body = json.dumps(payload, allow_nan=False).encode()
        except (TypeError, ValueError, RecursionError):
            raise GiteaError('INVALID_PAYLOAD') from None
        if len(body) > MAX_BINARY_JSON_BYTES:
            raise GiteaError('REQUEST_TOO_LARGE', 413)
        token = self._token_provider()
        if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', token):
            raise GiteaError('INVALID_CREDENTIAL')
        response = self._transport('POST', self._url(repo_path(repo) + '/contents', {}), {
            'Authorization': 'Bearer ' + token, 'Accept': 'application/json',
            'Content-Type': 'application/json', 'User-Agent': 'luojia-chat/1',
        }, body, self.timeout, MAX_BINARY_JSON_BYTES)
        if response.status != 201:
            raise GiteaError('FILE_CHANGES_REJECTED', response.status)
        if len(response.body) > MAX_BINARY_JSON_BYTES:
            raise GiteaError('RESPONSE_TOO_LARGE')
        content_type = next((value for name, value in response.headers.items() if name.lower() == 'content-type'), '')
        if content_type.split(';', 1)[0].lower() != 'application/json':
            raise GiteaError('INVALID_CONTENT_TYPE', response.status)
        try:
            return validate_json_value(json.loads(response.body))
        except (ValueError, RecursionError):
            raise GiteaError('INVALID_GIT_RESPONSE', response.status) from None

    def api_json(self, method, path, *, query=None, payload=None, limit=MAX_REPOSITORY_RESPONSE):
        """One account-bound JSON call with caller-validated path and query.

        Only GET, POST, PATCH, PUT and DELETE are accepted. The caller owns
        path and query validation (constants from this package, never model
        text). Responses stay bounded and must be JSON when non-empty.
        """
        if method not in ('GET', 'POST', 'PATCH', 'PUT', 'DELETE'):
            raise GiteaError('METHOD_NOT_SUPPORTED')
        url = self._url(path, {})
        if query:
            url += '?' + urlencode(query)
        body = None
        if payload is not None:
            if method == 'GET':
                raise GiteaError('INVALID_PAYLOAD')
            try:
                body = json.dumps(payload, allow_nan=False, ensure_ascii=False).encode()
            except (TypeError, ValueError, RecursionError):
                raise GiteaError('INVALID_PAYLOAD') from None
            if len(body) > MAX_API_BODY:
                raise GiteaError('REQUEST_TOO_LARGE', 413)
        token = self._token_provider()
        if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', token):
            raise GiteaError('INVALID_CREDENTIAL')
        headers = {'Authorization': 'Bearer ' + token, 'Accept': 'application/json',
                   'User-Agent': 'luojia-chat/1'}
        if body is not None:
            headers['Content-Type'] = 'application/json'
        response = self._transport(method, url, headers, body, self.timeout, limit)
        normalized = {key.lower(): value for key, value in response.headers.items()}
        status = response.status
        if status in (401, 403, 404, 409, 422, 429) or status >= 500:
            raise GiteaError({401: 'UNAUTHENTICATED', 403: 'FORBIDDEN', 404: 'NOT_FOUND',
                              409: 'CONFLICT', 422: 'REJECTED', 429: 'RATE_LIMITED'}.get(status, 'UPSTREAM_FAILURE'),
                             status)
        if not 200 <= status < 300:
            raise GiteaError('UPSTREAM_FAILURE', status)
        if not response.body:
            return None, normalized
        content_type = normalized.get('content-type', '').split(';')[0].strip().lower()
        if content_type != 'application/json':
            raise GiteaError('INVALID_CONTENT_TYPE', status)
        try:
            data = validate_json_value(json.loads(response.body))
        except (ValueError, UnicodeError, RecursionError):
            raise GiteaError('INVALID_JSON', status) from None
        return data, normalized

    @staticmethod
    def repo_info(raw):
        owner = raw.get('owner', {}) if isinstance(raw, dict) else {}
        if (not isinstance(raw, dict) or not isinstance(owner, dict) or type(raw.get('id')) is not int
                or raw['id'] <= 0 or type(raw.get('private')) is not bool):
            raise GiteaError('INVALID_REPOSITORY')
        return dict(id=raw['id'], owner=segment(owner.get('login')),
                    name=repository_segment(raw.get('name')), private=raw['private'])

    def allowed_repo(self, raw, *, write=False):
        repo = self.repo_info(raw)
        perms = raw.get('permissions')
        if (not isinstance(perms, dict) or perms.get('pull') is not True
                or (write and perms.get('push') is not True)):
            raise BoundaryError('NOT_FOUND', 404)
        return repo

    def _git_read(self, path, *, query, accept, limit, path_segments=()):
        url = self._url(path, {}) + ''.join('/' + quote(part, safe='') for part in path_segments)
        url += '?' + urlencode(query)
        token = self._token_provider()
        if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', token):
            raise GiteaError('INVALID_CREDENTIAL')
        response = self._transport('GET', url, {
            'Authorization': 'Bearer ' + token, 'Accept': accept,
            'User-Agent': 'luojia-chat/1',
        }, None, self.timeout, limit)
        if response.status in (403, 404):
            raise BoundaryError('NOT_FOUND', 404)
        if response.status != 200 or len(response.body) > limit:
            raise GiteaError('GIT_READ_FAILED', response.status)
        content_type = next((v for k, v in response.headers.items()
                             if k.lower() == 'content-type'), '')
        if content_type.split(';', 1)[0].lower() != accept:
            raise GiteaError('INVALID_CONTENT_TYPE', response.status)
        return response.body

    def resolve(self, repo, ref):
        if not valid_ref(ref):
            raise BoundaryError('INVALID_REF', 400)
        raw = self._git_read(repo_path(repo) + '/commits',
                             query={'sha': ref, 'limit': 1, 'stat': 'false', 'verification': 'false', 'files': 'false'},
                             accept='application/json', limit=128 * 1024)
        try:
            value = validate_json_value(json.loads(raw))
            sha = value[0]['sha']
            if not isinstance(sha, str) or not SHA.fullmatch(sha):
                raise ValueError()
        except (KeyError, IndexError, TypeError, ValueError, RecursionError):
            raise GiteaError('INVALID_COMMIT') from None
        return sha

    def diff(self, repo, base, head):
        if not all(isinstance(ref, str) and SHA.fullmatch(ref) for ref in (base, head)):
            raise BoundaryError('INVALID_REF', 400)
        return self._git_read(repo_path(repo) + f'/compare/{base}..{head}',
                              query={'output': 'diff'}, accept='text/plain', limit=MAX_DIFF)

    def repository_tree(self, repo, ref='HEAD'):
        """List blobs of one commit with the recursive Git tree endpoint."""
        commit = self.resolve(repo, ref)
        entries = []
        for page in range(1, 5):
            raw = self._git_read(
                repo_path(repo) + '/git/trees/' + commit,
                query={'recursive': 'true', 'per_page': '100', 'page': str(page)},
                accept='application/json', limit=MAX_REPOSITORY_RESPONSE)
            try:
                value = validate_json_value(json.loads(raw))
            except (ValueError, RecursionError):
                raise GiteaError('INVALID_REPOSITORY_CONTENT') from None
            tree = value.get('tree') if isinstance(value, dict) else None
            if not isinstance(tree, list):
                raise GiteaError('INVALID_REPOSITORY_CONTENT')
            for item in tree:
                if not isinstance(item, dict) or item.get('type') != 'blob':
                    continue
                path, size = item.get('path'), item.get('size')
                if (not isinstance(path, str) or len(path.encode()) > 384
                        or '..' in path.split('/') or not path.isprintable()):
                    continue
                if type(size) is not int or not 0 <= size <= 2**63 - 1:
                    continue
                entries.append({'path': path, 'size': size})
                if len(entries) >= MAX_CODE_TREE_ENTRIES:
                    return commit, entries
            if len(tree) < 100:
                break
        return commit, entries

    def search_code(self, repo, ref, query, *, path='', limit=MAX_CODE_SEARCH_MATCHES):
        """Bounded text search over a repository tree at one resolved commit."""
        if (not isinstance(query, str) or not 0 < len(query) <= 80
                or not query.isprintable()):
            raise BoundaryError('REPOSITORY_SEARCH_INVALID_QUERY', 422)
        if type(limit) is not int or not 1 <= limit <= MAX_CODE_SEARCH_MATCHES:
            raise BoundaryError('REPOSITORY_SEARCH_INVALID_QUERY', 422)
        if path:
            repository_content_path(path)
            base = path.strip('/')
        else:
            base = ''
        commit, entries = self.repository_tree(repo, ref)
        selected = []
        for entry in entries:
            target = entry['path']
            if base and not (target == base or target.startswith(base + '/')):
                continue
            parts = target.split('/')
            if any(part in SKIP_CODE_DIRS for part in parts[:-1]):
                continue
            name = parts[-1].lower()
            extension = name.rsplit('.', 1)[-1] if '.' in name else name
            if extension not in CODE_EXTENSIONS:
                continue
            try:
                repository_content_path(target)
            except BoundaryError:
                continue
            if entry['size'] > MAX_CODE_FILE:
                continue
            selected.append(target)
            if len(selected) >= MAX_CODE_SEARCH_FILES:
                break
        matches = []
        needle = query.casefold()
        for target in selected:
            try:
                raw = self._git_read(repo_path(repo) + '/raw', path_segments=tuple(target.split('/')),
                                     query={'ref': commit}, accept='text/plain', limit=MAX_CODE_FILE)
            except (GiteaError, BoundaryError):
                continue
            try:
                content = raw.decode('utf-8')
            except UnicodeDecodeError:
                continue
            if _SECRET_CONTENT.search(content):
                continue
            for number, line in enumerate(content.splitlines(), 1):
                if needle in line.casefold():
                    matches.append({'path': target, 'line': number, 'text': line.strip()[:200]})
                    if len(matches) >= limit:
                        return {'commit': commit, 'matches': matches,
                                'files_scanned': len(selected), 'truncated': True}
        return {'commit': commit, 'matches': matches, 'files_scanned': len(selected), 'truncated': False}

    def read_repository(self, repo, ref='HEAD', path='', offset=0):
        """Read an authorized repository's Git tree at the resolved commit."""
        segments = repository_content_path(path)
        if type(offset) is not int or not 0 <= offset <= MAX_REPOSITORY_FILE:
            raise BoundaryError('REPOSITORY_INVALID_OFFSET', 422)
        commit = self.resolve(repo, ref)
        if SHA.fullmatch(ref) and commit != ref:
            raise GiteaError('INVALID_COMMIT')
        try:
            raw = self._git_read(repo_path(repo) + '/contents', path_segments=segments,
                                 query={'ref': commit}, accept='application/json', limit=MAX_REPOSITORY_RESPONSE)
        except GiteaError as exc:
            if exc.code == 'RESPONSE_TOO_LARGE':
                raise BoundaryError('REPOSITORY_CONTENT_TOO_LARGE', 422) from None
            raise
        try:
            value = validate_json_value(json.loads(raw))
        except (ValueError, RecursionError):
            raise GiteaError('INVALID_REPOSITORY_CONTENT') from None
        common = {'path': path, 'commit': commit, 'offset': offset}
        if isinstance(value, list):
            return {**common, 'type': 'directory', **repository_directory(value, path, offset)}
        text = repository_text(value, path, offset)
        blob = value.get('sha')
        if isinstance(blob, str) and SHA.fullmatch(blob):
            text['blob_sha'] = blob
        return {**common, 'type': 'file', **text}


def valid_ref(ref):
    return (isinstance(ref, str) and 0 < len(ref) <= 254 and ref != '@'
            and not ref.startswith('-') and not ref.endswith('.') and '..' not in ref and '@{' not in ref
            and not any(ord(c) <= 32 or ord(c) == 127 or c in '~^:?*[\\%#' for c in ref)
            and all(part and not part.startswith('.') and not part.endswith('.lock') for part in ref.split('/')))


def repo_path(repo):
    return f"/repos/{segment(repo['owner'])}/{repository_segment(repo['name'])}"


def repository_content_path(path):
    if path == '':
        return ()
    if (not isinstance(path, str) or not path.isprintable() or '\\' in path or '%' in path
            or len(path.encode()) > 384):
        raise BoundaryError('REPOSITORY_INVALID_PATH', 422)
    parts = path.split('/')
    for part in parts:
        if part in ('', '.', '..') or len(part.encode()) > 128:
            raise BoundaryError('REPOSITORY_INVALID_PATH', 422)
        name = part.casefold()
        if (name in _SECRET_PATHS or name.endswith(_SECRET_EXTENSIONS) or _SECRET_CONTENT.search(part)
                or (name == '.env' or name.startswith('.env.'))
                and not name.endswith(('.example', '.sample', '.template'))):
            raise BoundaryError('REPOSITORY_CONTENT_DENIED', 403)
    return parts


def repository_directory(value, path, offset):
    entries, seen = [], set()
    prefix = path + '/' if path else ''
    for item in value:
        if not isinstance(item, dict):
            raise GiteaError('INVALID_REPOSITORY_CONTENT')
        name, kind, size = item.get('name'), item.get('type'), item.get('size')
        if kind not in ('dir', 'file'):
            continue
        if (not isinstance(name, str) or not name or '/' in name or item.get('path') != prefix + name or name in seen
                or type(size) is not int or not 0 <= size <= 2**63 - 1):
            raise GiteaError('INVALID_REPOSITORY_CONTENT')
        try:
            repository_content_path(prefix + name)
        except BoundaryError:
            continue
        entries.append({'name': name, 'type': kind, 'size': size})
        seen.add(name)
    if offset > len(entries):
        raise BoundaryError('REPOSITORY_INVALID_OFFSET', 422)
    end = offset + REPOSITORY_DIRECTORY_WINDOW
    return {'entries': entries[offset:end], 'next_offset': end if end < len(entries) else None}


def repository_text(value, path, offset):
    if not path or not isinstance(value, dict) or value.get('path') != path:
        raise GiteaError('INVALID_REPOSITORY_CONTENT')
    if (value.get('type') != 'file' or value.get('mode') not in (None, '100644', '100755')
            or value.get('target') or value.get('submodule_git_url') or value.get('lfs_oid')):
        raise BoundaryError('REPOSITORY_CONTENT_UNSUPPORTED', 422)
    size = value.get('size')
    if type(size) is not int or size < 0:
        raise GiteaError('INVALID_REPOSITORY_CONTENT')
    if size > MAX_REPOSITORY_FILE:
        raise BoundaryError('REPOSITORY_CONTENT_TOO_LARGE', 422)
    encoded = value.get('content')
    if value.get('encoding') != 'base64' or not isinstance(encoded, str):
        raise GiteaError('INVALID_REPOSITORY_CONTENT')
    try:
        data = base64.b64decode(encoded, validate=True)
        if len(data) != size:
            raise ValueError()
    except ValueError:
        raise GiteaError('INVALID_REPOSITORY_CONTENT') from None
    try:
        content = data.decode('utf-8-sig')
    except UnicodeError:
        raise BoundaryError('REPOSITORY_CONTENT_UNSUPPORTED', 422) from None
    if (content.startswith('version https://git-lfs.github.com/spec/v1\n')
            or re.search(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f-\x9f]', content)):
        raise BoundaryError('REPOSITORY_CONTENT_UNSUPPORTED', 422)
    if _SECRET_CONTENT.search(content):
        raise BoundaryError('REPOSITORY_CONTENT_DENIED', 403)
    if offset > len(content):
        raise BoundaryError('REPOSITORY_INVALID_OFFSET', 422)
    end = offset + REPOSITORY_TEXT_WINDOW
    return {'content': content[offset:end], 'size': size, 'next_offset': end if end < len(content) else None}


HUNK = re.compile(rb'^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@')


def git_filename(raw):
    if raw.startswith(b'"') and raw.endswith(b'"'):
        raw = codecs.escape_decode(raw[1:-1])[0]
    return raw.decode('utf-8', 'backslashreplace')


def header_filename(line):
    # Git leaves spaces unquoted. In unchanged paths, both sides have equal
    # length, even if a filename itself contains the string " b/".
    pair = line.removeprefix(b'diff --git ')
    middle = len(pair) // 2
    left, right = pair[:middle], pair[middle + 1:]
    lhs, rhs = git_filename(left), git_filename(right)
    if lhs.startswith('a/') and rhs.startswith('b/') and lhs[2:] == rhs[2:]:
        return rhs[2:]
    # Rename/copy metadata supplies the exact destination before any hunks.
    return None


def summarize_diff(data):
    files = []
    current, before, after = None, 0, 0
    for line in data.split(b'\n'):
        if before or after:
            marker = line[:1]
            if marker in (b' ', b'-'):
                before -= 1
            if marker in (b' ', b'+'):
                after -= 1
            if marker == b'+':
                current['additions'] += 1
            elif marker == b'-':
                current['deletions'] += 1
            if (marker not in (b' ', b'+', b'-') and line != b'\\ No newline at end of file') or min(before, after) < 0:
                raise GiteaError('INCOMPLETE_DIFF')
        elif line.startswith(b'diff --git '):
            if len(files) >= 200:
                raise GiteaError('DIFF_TOO_LARGE')
            current = {'name': header_filename(line), 'additions': 0, 'deletions': 0}
            files.append(current)
        elif current is not None:
            hunk = HUNK.match(line)
            if hunk:
                before, after = (int(count) if count is not None else 1 for count in hunk.groups())
            if line.startswith((b'+++ ', b'--- ')):
                path = git_filename(line[4:].split(b'\t', 1)[0])
                if line.startswith(b'+++ ') and path.startswith('b/'):
                    current['name'] = path[2:]
                elif current['name'] is None and path.startswith('a/'):
                    current['name'] = path[2:]
            if line.startswith((b'rename to ', b'copy to ')):
                current['name'] = git_filename(line.split(b' to ', 1)[1])
        elif line:
            raise GiteaError('INVALID_DIFF')
    if before or after or any(not file['name'] for file in files):
        raise GiteaError('INCOMPLETE_DIFF')
    return {'files': files, 'additions': sum(file['additions'] for file in files),
            'deletions': sum(file['deletions'] for file in files)}
