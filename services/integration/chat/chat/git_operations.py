"""Gitea Git writes using the current user's repository permissions."""
import base64
import json
import re

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, validate_json_value

from .gitea import (MAX_REPOSITORY_RESPONSE, SHA, _SECRET_CONTENT, repo_path,
                    repository_content_path, repository_text, valid_ref)

GIT_ACTION_FIELDS = {
    'create_branch': {'repository', 'branch', 'base', 'base_sha'},
    'commit_files': {'repository', 'branch', 'expected_head', 'message', 'files'},
    'create_pull_request': {'repository', 'head', 'base', 'title'},
    'merge_pull_request': {'repository', 'number'},
}
GIT_ACTION_NAMES = {
    'create_branch': '创建分支', 'commit_files': '提交并推送文件',
    'create_pull_request': '创建合并请求', 'merge_pull_request': '检查合并门禁',
}
GIT_ACTION_GUIDE = {
    'create_branch': '{repository, branch, base, base_sha}。base_sha 必须来自 base 分支的当前提交。',
    'commit_files': '{repository, branch, expected_head, message, files}。'
                    '已有仓库须用非默认分支和已读到的分支提交。空仓库首次提交用默认分支和 expected_head=null。'
                    'files 中每项用 {operation:"create",path,content} 或 '
                    '{operation:"update",path,sha,content} 或 {operation:"delete",path,sha}。'
                    'sha 是已读到的文件 blob SHA，content 用未编码的 UTF-8 文本。最多 6 个文件。',
    'create_pull_request': '{repository, head, base, title}。在同一仓库的两个分支间创建合并请求。',
    'merge_pull_request': '{repository, number}。检查合并请求和平台门禁状态。',
}
GIT_ERROR_SUMMARIES = {
    'GIT_BRANCH_EXISTS': '同名分支已存在。',
    'GIT_BRANCH_CHANGED': '分支已更新。请重新读取分支和文件后提交。',
    'GIT_FILE_CHANGED': '待修改文件与确认时读取的版本不一致。请重新读取文件。',
    'GIT_BRANCH_PROTECTED': '此分支受保护。请提交到功能分支并创建合并请求。',
    'GIT_REPOSITORY_READ_ONLY': '归档或镜像仓库只允许读取。',
    'GIT_WRITE_REJECTED': '平台拒绝了写入。请核对分支、文件版本和当前权限。',
    'MERGE_GATE_UNAVAILABLE': '平台尚未启用最终合并门禁，本次合并请求未执行。',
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


def validate_git_action(action):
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
            validate_files(action['files'], initial=expected is None)
    except (BoundaryError, KeyError, TypeError, ValueError, UnicodeError):
        raise BoundaryError('MODEL_INVALID_RESPONSE', 502) from None


def validate_files(files, *, initial):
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
            if not git_text(file['content'], MAX_FILE_BYTES, multiline=True, empty=True):
                raise ValueError()
            total += len(file['content'].encode('utf-8'))
    if total > MAX_FILE_BYTES:
        raise ValueError()


def git_result(action, repo, status, summary, **detail):
    return {'type': action['type'], 'status': status, 'summary': summary, 'repository': repo, **detail}


def git_json(client, path, *, query=None, parts=(), limit=MAX_REPOSITORY_RESPONSE):
    raw = client._git_read(path, query=query or {}, path_segments=parts, accept='application/json', limit=limit)
    try:
        return validate_json_value(json.loads(raw))
    except (ValueError, RecursionError):
        raise GiteaError('INVALID_GIT_RESPONSE') from None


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


def commit_files(client, repo, path, action, metadata):
    name, expected = action['branch'], action['expected_head']
    if expected is None:
        if not metadata['empty'] or name != metadata['default_branch']:
            raise BoundaryError('GIT_BRANCH_CHANGED', 409)
    elif metadata['empty']:
        raise BoundaryError('GIT_BRANCH_CHANGED', 409)
    elif name == metadata['default_branch'] or check_ref(client, path, name, expected):
        raise BoundaryError('GIT_BRANCH_PROTECTED', 403)

    files = []
    for file in action['files']:
        if file['operation'] != 'create':
            parts = repository_content_path(file['path'])
            current = git_json(client, path + '/contents', query={'ref': expected}, parts=parts)
            repository_text(current, file['path'], 0)
            if current.get('sha') != file['sha']:
                raise BoundaryError('GIT_FILE_CHANGED', 409)
        payload = file.copy()
        if 'content' in payload:
            payload['content'] = base64.b64encode(payload['content'].encode()).decode('ascii')
        files.append(payload)

    # Gitea validates per-file create/update/delete preconditions against its
    # captured tree and performs a non-forced push. Its batch REST endpoint
    # has no branch-head compare-and-swap. Check the returned parent as well.
    try:
        raw, _ = client.request('POST', path + '/contents', payload={
            'branch': name, 'message': action['message'], 'files': files,
        })
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422, 429):
            raise BoundaryError('GIT_WRITE_REJECTED', exc.status) from None
        return unknown_write(action, repo, 'GIT_COMMIT_UNVERIFIED', branch=name)
    try:
        commit = raw['commit']
        sha = commit['sha']
        if not valid_sha(sha) or branch_state(client, path, name)[0] != sha:
            raise GiteaError('COMMIT_READBACK_MISMATCH')
        parents = [parent['sha'] for parent in commit['parents']]
        if parents != ([] if expected is None else [expected]):
            return unknown_write(action, repo, 'GIT_COMMIT_PARENT_CHANGED', branch=name, commit_sha=sha)
    except (BoundaryError, GiteaError, KeyError, TypeError):
        return unknown_write(action, repo, 'GIT_COMMIT_UNVERIFIED', branch=name)
    return git_result(action, repo, 'succeeded', '文件已提交并推送，已核对分支指向。',
                      branch=name, commit_sha=sha, file_count=len(files))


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


def perform_git_action(client, repo, action):
    """Execute one authorized, validated action and retain safe readback details."""
    validate_git_action(action)
    path = repo_path(repo)
    kind = action['type']
    if kind == 'merge_pull_request':
        number = action['number']
        pull = pull_value(client.get(path + '/pulls/' + str(number)), repo, number)
        # Native Gitea merge does not confer a C08 permit. The deployed
        # production service has no trusted atomic merge adapter.
        return git_result(action, repo, 'failed', GIT_ERROR_SUMMARIES['MERGE_GATE_UNAVAILABLE'],
                          code='MERGE_GATE_UNAVAILABLE', pull_request=pull)
    if kind == 'create_pull_request':
        return create_pull_request(client, repo, path, action)
    raw = client.repository(repo['owner'], repo['name'])
    if client.allowed_repo(raw, write=True) != repo:
        raise BoundaryError('NOT_FOUND', 404)
    if raw.get('archived') is not False or raw.get('mirror') is not False:
        raise BoundaryError('GIT_REPOSITORY_READ_ONLY', 403)
    if type(raw.get('empty')) is not bool or not git_branch(raw.get('default_branch')):
        raise GiteaError('INVALID_REPOSITORY')
    if kind == 'create_branch':
        return create_branch(client, repo, path, action)
    return commit_files(client, repo, path, action, raw)
