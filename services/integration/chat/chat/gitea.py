"""Repository operations for chat's current-user Gitea credential."""
import codecs
import json
import re
from urllib.parse import urlencode

from c03.app import BoundaryError
from luojia_gitea.client import Client, GiteaError, repository_segment, segment, validate_json_value

SHA = re.compile(r'[a-f0-9]{40}(?:[a-f0-9]{24})?')
MAX_DIFF = 1024 * 1024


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

    def _git_read(self, path, *, query, accept, limit):
        url = self._url(path, {}) + '?' + urlencode(query)
        response = self._transport('GET', url, {
            'Authorization': 'Bearer ' + self._token_provider(), 'Accept': accept,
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


def valid_ref(ref):
    return (isinstance(ref, str) and 0 < len(ref) <= 254 and ref != '@'
            and not ref.startswith('-') and not ref.endswith('.') and '..' not in ref and '@{' not in ref
            and not any(ord(c) <= 32 or ord(c) == 127 or c in '~^:?*[\\%#' for c in ref)
            and all(part and not part.startswith('.') and not part.endswith('.lock') for part in ref.split('/')))


def repo_path(repo):
    return f"/repos/{segment(repo['owner'])}/{repository_segment(repo['name'])}"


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
