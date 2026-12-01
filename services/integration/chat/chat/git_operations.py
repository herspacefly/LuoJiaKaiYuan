"""Gitea Git writes using the current user's repository permissions."""
import base64
import codecs
import hashlib
import json
import re

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, validate_json_value

from .gitea import (MAX_BINARY_COMMIT_BYTES, MAX_BINARY_JSON_BYTES, MAX_REPOSITORY_RESPONSE, SHA, _SECRET_CONTENT, repo_path,
                    repository_content_path, repository_text, valid_ref)

GIT_ACTION_FIELDS = {
    'create_branch': {'repository', 'branch', 'base', 'base_sha'},
    'commit_files': {'repository', 'branch', 'expected_head', 'message', 'files'},
    'create_pull_request': {'repository', 'head', 'base', 'title'},
    'merge_pull_request': {'repository', 'number'},
}
GIT_ACTION_NAMES = {
    'create_branch': '创建分支', 'commit_files': '提交并推送文件',
    'create_pull_request': '创建合并请求', 'merge_pull_request': '合并请求',
}
GIT_ACTION_GUIDE = {
    'create_branch': '{repository, branch, base, base_sha}。base_sha 必须来自 base 分支的当前提交。',
    'commit_files': '{repository, branch, expected_head, message, files}。'
                    '已有仓库须用非默认分支和已读到的分支提交。空仓库首次提交用默认分支和 expected_head=null。'
                    'files 中每项用 {operation:"create",path,content} 或 '
                    '{operation:"update",path,sha,content} 或 {operation:"delete",path,sha}。'
                    'sha 是已读到的文件 blob SHA，content 用未编码的 UTF-8 文本。最多 6 个文件。',
    'create_pull_request': '{repository, head, base, title}。在同一仓库的两个分支间创建合并请求。',
    'merge_pull_request': '{repository, number}。以当前账号申请压缩合并，执行前需要确认。',
}
GIT_ERROR_SUMMARIES = {
    'GIT_BRANCH_EXISTS': '同名分支已存在。',
    'GIT_BRANCH_CHANGED': '分支已更新。请重新读取分支和文件后提交。',
    'GIT_FILE_CHANGED': '待修改文件与确认时读取的版本不一致。请重新读取文件。',
    'GIT_BRANCH_PROTECTED': '此分支受保护。请提交到功能分支并创建合并请求。',
    'GIT_REPOSITORY_READ_ONLY': '归档或镜像仓库只允许读取。',
    'GIT_WRITE_REJECTED': '平台拒绝了写入。请核对分支、文件版本和当前权限。',
    'GIT_FILE_BYTES_TOO_LARGE': '单次提交的文件内容最多为 10 MiB。',
    'MERGE_REJECTED': '平台拒绝合并，通常是存在冲突、审批或分支保护限制。',
    'MERGE_GATE_UNAVAILABLE': '受保护分支需要可信合并门禁，合并请求保持原状。',
    'MERGE_REJECTED': '平台拒绝了合并，请检查目标分支的规则以及合并请求状态。',
    'MERGE_UNVERIFIED': '暂时无法核实合并，请先查询合并请求和目标分支。',
}
MAX_FILES = 6
MAX_FILE_BYTES = 24 * 1024


def git_text(value, limit, *, multiline=False, empty=False):
    if not isinstance(value, str) or len(value.encode('utf-8')) > limit:
        return False
    if not empty and not value.strip():
        return False
    controls = r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f-\x9f]' if multiline else r'[\x00-\x1f\x7f-\x9f]'
    return not re.search(controls, value) and not _SECRET_CONTENT.search(value)


def git_branch(value):
    return (valid_ref(value) and len(value.encode('utf-8')) <= 100 and value != 'HEAD'
            and not value.startswith('refs/') and not SHA.fullmatch(value))


def valid_sha(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def validate_git_action(action, *, byte_content=False):
    try:
        kind = action['type']
        if set(action) != GIT_ACTION_FIELDS[kind] | {'type'}:
            raise ValueError()
        if not all(git_branch(action[key]) for key in ('base', 'branch', 'head') if key in action):
            raise ValueError()
        if kind == 'create_branch' and (action['branch'] == action['base'] or not valid_sha(action['base_sha'])):
            raise ValueError()
        if kind == 'create_pull_request' and (action['head'] == action['base']
                                             or not git_text(action['title'], 200)):
            raise ValueError()
        if kind == 'merge_pull_request' and (type(action['number']) is not int
                                             or not 0 < action['number'] < 2**63):
            raise ValueError()
        if kind == 'commit_files':
            expected = action['expected_head']
            if (expected is not None and not valid_sha(expected)) or not git_text(action['message'], 400, multiline=True):
                raise ValueError()
            validate_files(action['files'], initial=expected is None, byte_content=byte_content)
    except BoundaryError as exc:
        if byte_content and exc.code == 'GIT_FILE_BYTES_TOO_LARGE':
            raise
        raise BoundaryError('MODEL_INVALID_RESPONSE', 502) from None
    except (KeyError, TypeError, ValueError, UnicodeError):
        raise BoundaryError('MODEL_INVALID_RESPONSE', 502) from None


def validate_files(files, *, initial, byte_content=False):
    fields = {'create': {'content'}, 'update': {'sha', 'content'}, 'delete': {'sha'}}
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_FILES:
        raise ValueError()
    paths = set()
    total = 0
    for file in files:
        operation, path = file['operation'], file['path']
        if (set(file) != {'operation', 'path'} | fields[operation]
                or (initial and operation != 'create') or not repository_content_path(path)):
            raise ValueError()
        if any(path == other or path.startswith(other + '/') or other.startswith(path + '/') for other in paths):
            raise ValueError()
        paths.add(path)
        if 'sha' in file and not valid_sha(file['sha']):
            raise ValueError()
        if 'content' in file:
            content = file['content']
            if byte_content and isinstance(content, bytes):
                total += len(content)
            elif not byte_content and git_text(content, MAX_FILE_BYTES, multiline=True, empty=True):
                total += len(content.encode('utf-8'))
            else:
                raise ValueError()
    if byte_content and total > MAX_BINARY_COMMIT_BYTES:
        raise BoundaryError('GIT_FILE_BYTES_TOO_LARGE', 413)
    if not byte_content and total > MAX_FILE_BYTES:
        raise ValueError()


def validate_file_bytes(data):
    if not isinstance(data, bytes):
        raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
    if len(data) > MAX_BINARY_COMMIT_BYTES:
        raise BoundaryError('GIT_FILE_BYTES_TOO_LARGE', 413)
    if data.startswith((b'version https://git-lfs.github.com/spec/v1\n',
                        b'version https://git-lfs.github.com/spec/v1\r\n')):
        raise BoundaryError('REPOSITORY_CONTENT_UNSUPPORTED', 422)
    if _SECRET_CONTENT.search(data.decode('latin-1')):
        raise BoundaryError('REPOSITORY_CONTENT_DENIED', 403)
    for bom, encoding in ((codecs.BOM_UTF32_LE, 'utf-32'), (codecs.BOM_UTF32_BE, 'utf-32'),
                          (codecs.BOM_UTF16_LE, 'utf-16'), (codecs.BOM_UTF16_BE, 'utf-16')):
        if data.startswith(bom):
            if _SECRET_CONTENT.search(data.decode(encoding, errors='replace')):
                raise BoundaryError('REPOSITORY_CONTENT_DENIED', 403)
            break


def git_result(action, repo, status, summary, **detail):
    return {'type': action['type'], 'status': status, 'summary': summary, 'repository': repo, **detail}


def git_json(client, path, *, query=None, parts=(), limit=MAX_REPOSITORY_RESPONSE):
    raw = client._git_read(path, query=query or {}, path_segments=parts, accept='application/json', limit=limit)
    try:
        return validate_json_value(json.loads(raw))
    except (ValueError, RecursionError):
        raise GiteaError('INVALID_GIT_RESPONSE') from None


def _repository_file(client, repo, commit, path, *, with_bytes=False):
    parts = repository_content_path(path)
    if not parts:
        raise BoundaryError('REPOSITORY_INVALID_PATH', 422)
    if not valid_sha(commit):
        raise BoundaryError('INVALID_REF', 400)
    includes = 'file_content,lfs_metadata' if with_bytes else 'lfs_metadata'
    try:
        found = git_json(client, repo_path(repo) + '/contents-ext', parts=parts,
                         query={'ref': commit, 'includes': includes},
                         limit=MAX_BINARY_JSON_BYTES if with_bytes else MAX_REPOSITORY_RESPONSE)
    except GiteaError as exc:
        if with_bytes and exc.code == 'RESPONSE_TOO_LARGE':
            raise BoundaryError('GIT_FILE_BYTES_TOO_LARGE', 413) from None
        raise
    if not isinstance(found, dict):
        raise GiteaError('INVALID_REPOSITORY_CONTENT')
    if found.get('dir_contents') is not None:
        raise BoundaryError('REPOSITORY_CONTENT_UNSUPPORTED', 422)
    value = found.get('file_contents')
    if not isinstance(value, dict) or value.get('path') != path:
        raise GiteaError('INVALID_REPOSITORY_CONTENT')
    if (value.get('type') != 'file' or value.get('mode') not in ('100644', '100755')
            or value.get('target') or value.get('submodule_git_url') or value.get('lfs_oid')):
        raise BoundaryError('REPOSITORY_CONTENT_UNSUPPORTED', 422)
    size, blob = value.get('size'), value.get('sha')
    if type(size) is not int or not 0 <= size <= 2**63 - 1 or not valid_sha(blob):
        raise GiteaError('INVALID_REPOSITORY_CONTENT')
    return value


def repository_file_metadata(client, repo, commit, path):
    """Read size, mode and blob ID at a pinned commit with no file content."""
    value = _repository_file(client, repo, commit, path)
    return {'path': value['path'], 'blob_sha': value['sha'], 'size': value['size'], 'mode': value['mode']}


def _blob_sha(data, object_id):
    digest = hashlib.sha1(usedforsecurity=False) if len(object_id) == 40 else hashlib.sha256()
    digest.update(f'blob {len(data)}\0'.encode('ascii'))
    digest.update(data)
    return digest.hexdigest()


def read_repository_file_bytes(client, repo, commit, path):
    """Read checked bytes of a regular Git blob for a server-side edit."""
    value = _repository_file(client, repo, commit, path, with_bytes=True)
    if value['size'] > MAX_BINARY_COMMIT_BYTES:
        raise BoundaryError('GIT_FILE_BYTES_TOO_LARGE', 413)
    encoded = value.get('content')
    if value.get('encoding') != 'base64' or not isinstance(encoded, str):
        raise GiteaError('INVALID_REPOSITORY_CONTENT')
    try:
        data = base64.b64decode(encoded, validate=True)
    except ValueError:
        raise GiteaError('INVALID_REPOSITORY_CONTENT') from None
    if len(data) != value['size'] or _blob_sha(data, value['sha']) != value['sha']:
        raise GiteaError('INVALID_REPOSITORY_CONTENT')
    validate_file_bytes(data)
    return data


def branch_value(value, name):
    if (not isinstance(value, dict) or value.get('name') != name
            or type(value.get('protected')) is not bool or not isinstance(value.get('commit'), dict)
            or not valid_sha(value['commit'].get('id'))):
        raise GiteaError('INVALID_GIT_BRANCH')
    return value['commit']['id'], value['protected']


def branch_state(client, path, name):
    return branch_value(git_json(client, path + '/branches', parts=(name,)), name)


def check_ref(client, path, branch, expected):
    actual, protected = branch_state(client, path, branch)
    if actual != expected:
        raise BoundaryError('GIT_BRANCH_CHANGED', 409)
    return protected


def unknown_write(action, repo, code, **detail):
    return git_result(action, repo, 'unknown', '暂时无法核实写入结果。请先查询目标再重试。', code=code, **detail)


def create_branch(client, repo, path, action):
    check_ref(client, path, action['base'], action['base_sha'])
    name = action['branch']
    try:
        branch_state(client, path, name)
    except BoundaryError as exc:
        if exc.status != 404:
            raise
    else:
        raise BoundaryError('GIT_BRANCH_EXISTS', 409)
    try:
        raw, _ = client.request('POST', path + '/branches', payload={
            'new_branch_name': name, 'old_ref_name': action['base_sha'],
        })
    except GiteaError as exc:
        if exc.status == 409:
            raise BoundaryError('GIT_BRANCH_EXISTS', 409) from None
        if exc.status in (400, 401, 403, 404, 422, 429):
            raise BoundaryError('GIT_WRITE_REJECTED', exc.status) from None
        return unknown_write(action, repo, 'GIT_BRANCH_UNVERIFIED', branch=name)
    try:
        sha, _ = branch_value(raw, name)
        if sha != action['base_sha'] or branch_state(client, path, name)[0] != sha:
            raise GiteaError('CREATE_BRANCH_READBACK_MISMATCH')
    except (BoundaryError, GiteaError):
        return unknown_write(action, repo, 'GIT_BRANCH_UNVERIFIED', branch=name)
    return git_result(action, repo, 'succeeded', '已创建并核实分支。', branch=name, commit_sha=sha)


def commit_files(client, repo, path, action, metadata, *, byte_content=False):
    name, expected = action['branch'], action['expected_head']
    if expected is None:
        if not metadata['empty'] or name != metadata['default_branch']:
            raise BoundaryError('GIT_BRANCH_CHANGED', 409)
    elif metadata['empty']:
        raise BoundaryError('GIT_BRANCH_CHANGED', 409)
    elif name == metadata['default_branch'] or check_ref(client, path, name, expected):
        raise BoundaryError('GIT_BRANCH_PROTECTED', 403)

    files = []
    binary_modes = {}
    for file in action['files']:
        if file['operation'] != 'create':
            if byte_content:
                current = repository_file_metadata(client, repo, expected, file['path'])
                blob = current['blob_sha']
                binary_modes[file['path']] = current['mode']
            else:
                parts = repository_content_path(file['path'])
                current = git_json(client, path + '/contents', query={'ref': expected}, parts=parts)
                repository_text(current, file['path'], 0)
                blob = current.get('sha')
            if blob != file['sha']:
                raise BoundaryError('GIT_FILE_CHANGED', 409)
        payload = file.copy()
        if 'content' in payload:
            data = payload['content'] if byte_content else payload['content'].encode('utf-8')
            payload['content'] = base64.b64encode(data).decode('ascii')
        files.append(payload)

    # Gitea validates per-file create/update/delete preconditions against its
    # captured tree and performs a non-forced push. Its batch REST endpoint
    # has no branch-head compare-and-swap. Check the returned parent as well.
    try:
        payload = {'branch': name, 'message': action['message'], 'files': files}
        if byte_content:
            raw = client.post_file_changes(repo, payload)
        else:
            raw, _ = client.request('POST', path + '/contents', payload=payload)
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 413, 422, 423, 429):
            raise BoundaryError('GIT_WRITE_REJECTED', exc.status) from None
        return unknown_write(action, repo, 'GIT_COMMIT_UNVERIFIED', branch=name)
    confirmed_sha = None
    try:
        commit = raw['commit']
        sha = commit['sha']
        if not valid_sha(sha) or branch_state(client, path, name)[0] != sha:
            raise GiteaError('COMMIT_READBACK_MISMATCH')
        confirmed_sha = sha
        parents = [parent['sha'] for parent in commit['parents']]
        if parents != ([] if expected is None else [expected]):
            return unknown_write(action, repo, 'GIT_COMMIT_PARENT_CHANGED', branch=name, commit_sha=sha)
        if byte_content:
            for file in action['files']:
                _verify_committed_file(client, repo, sha, file, binary_modes.get(file['path'], '100644'))
    except (BoundaryError, GiteaError, KeyError, TypeError):
        details = {'commit_sha': confirmed_sha} if confirmed_sha is not None else {}
        return unknown_write(action, repo, 'GIT_COMMIT_UNVERIFIED', branch=name, **details)
    return git_result(action, repo, 'succeeded', '文件已提交并推送，已核对分支指向。',
                      branch=name, commit_sha=sha, file_count=len(files))


def _verify_committed_file(client, repo, commit, file, mode):
    try:
        metadata = repository_file_metadata(client, repo, commit, file['path'])
    except BoundaryError as exc:
        if exc.status == 404 and file['operation'] == 'delete':
            return
        raise
    if file['operation'] == 'delete':
        raise GiteaError('COMMIT_READBACK_MISMATCH')
    data, blob = file['content'], metadata['blob_sha']
    if metadata['size'] != len(data) or metadata['mode'] != mode or blob != _blob_sha(data, blob):
        raise GiteaError('COMMIT_READBACK_MISMATCH')


def pull_value(value, repo, number=None):
    try:
        index, head, base = value['number'], value['head'], value['base']
        if (type(index) is not int or not 0 < index < 2**63 or (number is not None and index != number)
                or type(base['repo']['id']) is not int or base['repo']['id'] != repo['id']
                or type(value['merged']) is not bool
                or value['state'] not in ('open', 'closed')
                or not all(git_branch(ref['ref']) and valid_sha(ref['sha']) for ref in (head, base))):
            raise ValueError()
        return {'number': index, 'head': head['ref'], 'base': base['ref'],
                'head_sha': head['sha'], 'base_sha': base['sha'], 'state': value['state'], 'merged': value['merged']}
    except (KeyError, TypeError, ValueError):
        raise GiteaError('INVALID_PULL_REQUEST') from None


def create_pull_request(client, repo, path, action):
    fields = {key: action[key] for key in ('head', 'base', 'title')}
    unresolved = {'head': action['head'], 'base': action['base']}
    try:
        raw, _ = client.request('POST', path + '/pulls', payload=fields)
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422, 429):
            raise BoundaryError('GIT_WRITE_REJECTED', exc.status) from None
        return unknown_write(action, repo, 'GIT_PULL_UNVERIFIED', **unresolved)
    try:
        pull = pull_value(raw, repo)
        if (pull['merged'] or pull['state'] != 'open' or pull['head'] != fields['head'] or pull['base'] != fields['base']
                or raw['head']['repo']['id'] != repo['id'] or raw['title'] != fields['title']):
            raise GiteaError('PULL_READBACK_MISMATCH')
        unresolved['pull_request_number'] = pull['number']
        found = client.get(path + '/pulls/' + str(pull['number']))
        if pull_value(found, repo, pull['number']) != pull or found['title'] != fields['title']:
            raise GiteaError('PULL_READBACK_MISMATCH')
    except (GiteaError, TypeError, KeyError):
        return unknown_write(action, repo, 'GIT_PULL_UNVERIFIED', **unresolved)
    return git_result(action, repo, 'succeeded', '已创建并核实合并请求。', pull_request=pull)


def prepare_merge(client, repo, action):
    path = repo_path(repo)
    number = action['number']
    pull = pull_value(client.get(path + '/pulls/' + str(number)), repo, number)
    if pull['merged'] or pull['state'] != 'open':
        raise BoundaryError('MERGE_REJECTED', 409)
    base_sha, protected = branch_state(client, path, pull['base'])
    if protected:
        raise BoundaryError('MERGE_GATE_UNAVAILABLE', 409)
    return {**pull, 'base_sha': base_sha}


def merge_pull_request(client, repo, action, expected):
    if expected is None or prepare_merge(client, repo, action) != expected:
        raise BoundaryError('REPOSITORY_APPROVAL_STALE', 409)
    path = repo_path(repo)
    resource = path + '/pulls/' + str(action['number'])
    try:
        client.api_json('POST', resource + '/merge', payload={
            'Do': 'squash', 'head_commit_id': expected['head_sha'],
            'force_merge': False, 'merge_when_checks_succeed': False,
        })
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 405, 409, 422, 423, 429):
            raise BoundaryError('MERGE_REJECTED', exc.status) from None
        return unknown_write(action, repo, 'MERGE_UNVERIFIED')
    try:
        raw = client.get(resource)
        pull = pull_value(raw, repo, action['number'])
        merged_sha = raw.get('merge_commit_sha')
        head, _ = branch_state(client, path, expected['base'])
        if (not pull['merged'] or pull['state'] != 'closed' or pull['base'] != expected['base']
                or not valid_sha(merged_sha) or head != merged_sha):
            return unknown_write(action, repo, 'MERGE_UNVERIFIED', pull_request=pull)
    except (BoundaryError, GiteaError):
        return unknown_write(action, repo, 'MERGE_UNVERIFIED')
    return git_result(action, repo, 'succeeded', '已压缩合并并核实目标分支。',
                      pull_request=pull, method='squash', commit_sha=merged_sha)


def perform_git_action(client, repo, action, *, expected=None):
    """Execute one authorized, validated action and retain safe readback details."""
    validate_git_action(action)
    path = repo_path(repo)
    kind = action['type']
    if kind == 'merge_pull_request':
        return merge_pull_request(client, repo, action, expected)
    if kind == 'create_pull_request':
        return create_pull_request(client, repo, path, action)
    raw = _writable_repo_state(client, repo)
    if kind == 'create_branch':
        return create_branch(client, repo, path, action)
    return commit_files(client, repo, path, action, raw)


def _writable_repo_state(client, repo):
    raw = client.repository(repo['owner'], repo['name'])
    if client.allowed_repo(raw, write=True) != repo:
        raise BoundaryError('NOT_FOUND', 404)
    if raw.get('archived') is not False or raw.get('mirror') is not False:
        raise BoundaryError('GIT_REPOSITORY_READ_ONLY', 403)
    if type(raw.get('empty')) is not bool or not git_branch(raw.get('default_branch')):
        raise GiteaError('INVALID_REPOSITORY')
    return raw


def perform_git_bytes_action(client, repo, action):
    """Write a commit using server-resolved bytes."""
    if not isinstance(action, dict) or action.get('type') != 'commit_files':
        raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
    validate_git_action(action, byte_content=True)
    for file in action['files']:
        if 'content' in file:
            validate_file_bytes(file['content'])
    return commit_files(client, repo, repo_path(repo), action, _writable_repo_state(client, repo), byte_content=True)
