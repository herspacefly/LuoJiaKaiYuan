"""Native Office navigation and approved LFS commits with current-user permissions."""

import base64
from hashlib import sha256
import json
from uuid import UUID

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError

from .gitea import repo_path, repository_content_path
from .git_operations import (MAX_FILE_BYTES, branch_state, check_ref, git_branch, git_json, git_result,
                             perform_git_action, read_repository_file_bytes, repository_file_metadata,
                             unknown_write, valid_sha, validate_file_bytes)


OFFICE_FIELDS = {'open_office_document': {'repository', 'path'}, 'open_lfs_upload': {'repository'},
                 'upload_lfs_attachment': {'repository', 'path', 'attachment_id'}}
OFFICE_OPTIONAL = {'open_office_document': {'branch'}, 'open_lfs_upload': {'branch', 'directory'},
                   'upload_lfs_attachment': {'branch'}}
OFFICE_MUTATIONS = {'upload_lfs_attachment'}
OFFICE_NAMES = {'open_office_document': '定位 Office 文档', 'open_lfs_upload': '定位 LFS 上传页',
                'upload_lfs_attachment': '将附件提交到 Git LFS'}
OFFICE_GUIDE = (
    'open_office_document {repository,path,branch?} 定位仓库里的 DOCX、XLSX 或 PPTX，可进入原生编辑器。'
    'open_lfs_upload {repository,branch?,directory?} 定位 Office 文档的原生 LFS 上传页。'
    'upload_lfs_attachment {repository,path,attachment_id,branch?} 将本轮选中的 DOCX、XLSX 或 PPTX 附件新增到 LFS。'
    '只有用户要求 LFS 上传且选中附件时才用该操作。提交需确认，默认分支已有提交时创建合并请求。'
    '省略 branch 时使用仓库默认分支，省略 directory 时使用根目录。'
)
OFFICE_ERROR_SUMMARIES = {
    'OFFICE_UNSUPPORTED_FILE_TYPE': '在线 Office 支持 DOCX、XLSX 和 PPTX 文档。',
    'OFFICE_FILE_TOO_LARGE': 'Office 编辑器支持最大 100 MB 的文档。',
    'LFS_UNAVAILABLE': '站点的大文件服务当前无法使用。',
    'LFS_INVALID_PATH': '请为 LFS 文件使用没有通配符的路径。',
    'LFS_ATTRIBUTES_TOO_LARGE': '目标目录的 .gitattributes 超过本次操作可处理的大小。',
    'LFS_EMPTY_ATTACHMENT': '请选择有内容的 Office 附件。',
}
OFFICE_SUFFIXES = ('.docx', '.xlsx', '.pptx')
OFFICE_MAX_SIZE = 100_000_000
KNOWN_WRITE_ERRORS = (400, 401, 403, 404, 409, 413, 422, 423, 429)


def validate_office_action(action):
    if 'branch' in action and not git_branch(action['branch']):
        raise ValueError('invalid Office branch')
    try:
        if action['type'] != 'open_lfs_upload':
            if not repository_content_path(action['path']):
                raise ValueError('missing Office path')
            if not action['path'].lower().endswith(OFFICE_SUFFIXES):
                raise BoundaryError('OFFICE_UNSUPPORTED_FILE_TYPE', 422)
        elif 'directory' in action:
            repository_content_path(action['directory'])
    except BoundaryError as exc:
        if exc.code == 'OFFICE_UNSUPPORTED_FILE_TYPE':
            raise
        raise ValueError('invalid Office path') from None
    if action['type'] in OFFICE_MUTATIONS:
        identifier = action['attachment_id']
        if not isinstance(identifier, str) or str(UUID(identifier)) != identifier:
            raise ValueError('invalid attachment id')
        if any(char in action['path'] for char in '*?[]'):
            raise BoundaryError('LFS_INVALID_PATH', 422)


def office_target(client, repo, action, *, write):
    metadata = client.repository(repo['owner'], repo['name'])
    if client.allowed_repo(metadata, write=write) != repo:
        raise BoundaryError('NOT_FOUND', 404)
    default = metadata.get('default_branch')
    if not git_branch(default) or type(metadata.get('empty')) is not bool:
        raise GiteaError('INVALID_REPOSITORY')
    if write and (metadata.get('archived') is not False or metadata.get('mirror') is not False):
        raise BoundaryError('GIT_REPOSITORY_READ_ONLY', 403)
    branch = action.get('branch', default)
    if metadata['empty']:
        if not write:
            raise BoundaryError('NOT_FOUND', 404)
        if branch != default:
            raise BoundaryError('GIT_INITIAL_BRANCH_REQUIRED', 409)
        return default, branch, None, False
    head, protected = branch_state(client, repo_path(repo), branch)
    return default, branch, head, protected


def office_blob(client, repo, commit, path):
    result = git_json(client, repo_path(repo) + '/contents-ext',
                      query={'ref': commit, 'includes': 'lfs_metadata'}, parts=repository_content_path(path))
    blob = result.get('file_contents') if isinstance(result, dict) else None
    if (not isinstance(blob, dict) or blob.get('path') != path or blob.get('type') != 'file'
            or blob.get('mode') not in ('100644', '100755') or not valid_sha(blob.get('sha'))):
        raise BoundaryError('REPOSITORY_CONTENT_UNSUPPORTED', 422)
    return blob


def office_page(client, repo, action):
    validate_office_action(action)
    uploading = action['type'] == 'open_lfs_upload'
    _, branch, head, _ = office_target(client, repo, action, write=uploading)
    if uploading:
        return {'branch': branch, 'directory': action.get('directory', '')}

    path = action['path']
    blob = office_blob(client, repo, head, path)
    size = blob.get('lfs_size') if blob.get('lfs_oid') else blob.get('size')
    if type(size) is not int or size < 0:
        raise GiteaError('INVALID_REPOSITORY_CONTENT')
    if size > OFFICE_MAX_SIZE:
        raise BoundaryError('OFFICE_FILE_TOO_LARGE', 413)
    return {'branch': branch, 'path': path}


def require_lfs(client):
    settings = client.get('/settings/repository')
    if not isinstance(settings, dict) or settings.get('lfs_disabled') is not False:
        raise BoundaryError('LFS_UNAVAILABLE', 503)


def lfs_attributes(client, repo, head, path):
    directory, _, name = path.rpartition('/')
    target = f'{directory}/.gitattributes' if directory else '.gitattributes'
    # Rooted in the file's own directory. The deepest attributes file takes
    # precedence over repository-wide patterns, and the exact rule goes last.
    rule = (json.dumps('/' + name, ensure_ascii=False) + ' filter=lfs diff=lfs merge=lfs -text').encode()
    if head is not None:
        try:
            metadata = repository_file_metadata(client, repo, head, target)
        except BoundaryError as exc:
            if exc.status != 404:
                raise
        else:
            if metadata['size'] > MAX_FILE_BYTES:
                raise BoundaryError('LFS_ATTRIBUTES_TOO_LARGE', 422)
            existing = read_repository_file_bytes(client, repo, head, target)
            lines = [line.strip() for line in existing.splitlines() if line.strip() and not line.lstrip().startswith(b'#')]
            if lines and lines[-1] == rule:
                return None
            separator = b'' if not existing or existing.endswith(b'\n') else b'\n'
            return {'operation': 'update', 'path': target, 'sha': metadata['blob_sha'],
                    'content': existing + separator + rule + b'\n'}
    return {'operation': 'create', 'path': target, 'content': rule + b'\n'}


def prepare_lfs_upload(client, repo, action, turn_id, *, attachment):
    validate_office_action(action)
    if attachment is None:
        raise BoundaryError('ATTACHMENT_NOT_FOUND', 404)
    require_lfs(client)
    name, content = attachment
    validate_file_bytes(content)
    if not content:
        raise BoundaryError('LFS_EMPTY_ATTACHMENT', 422)
    default, selected, head, protected = office_target(client, repo, action, write=True)
    if protected and selected != default:
        raise BoundaryError('GIT_BRANCH_PROTECTED', 403)
    path = action['path']
    if head is not None:
        try:
            office_blob(client, repo, head, path)
        except BoundaryError as exc:
            if exc.status != 404:
                raise
        else:
            raise BoundaryError('GIT_FILE_ALREADY_EXISTS', 409)
    attributes = lfs_attributes(client, repo, head, path)
    opens_pull = head is not None and selected == default
    branch = 'chat/lfs-upload-' + UUID(turn_id).hex[:12] if opens_pull else selected
    message = 'docs: 上传 Office 文档'
    return {'branch': branch, 'base_branch': selected, 'expected_head': head, 'opens_pull_request': opens_pull,
            'message': message, 'file': {'path': path, 'attachment': {
                'id': action['attachment_id'], 'name': name, 'size': len(content), 'sha256': sha256(content).hexdigest(),
            }},
            'lfs_attributes': attributes['path'] if attributes is not None else None}


def commit_lfs_file(client, repo, action, expected, content):
    branch, head, path = expected['branch'], expected['expected_head'], action['path']
    if head is not None and check_ref(client, repo_path(repo), branch, head):
        raise BoundaryError('GIT_BRANCH_PROTECTED', 403)
    require_lfs(client)
    attributes = lfs_attributes(client, repo, head, path)
    if (attributes['path'] if attributes is not None else None) != expected['lfs_attributes']:
        raise BoundaryError('REPOSITORY_APPROVAL_STALE', 409)
    files = ([attributes] if attributes is not None else []) + [
        {'operation': 'create', 'path': path, 'content': content},
    ]
    payload = {'branch': branch, 'message': expected['message'], 'files': [
        {**file, 'content': base64.b64encode(file['content']).decode('ascii')} for file in files
    ]}
    try:
        response = client.post_file_changes(repo, payload)
    except GiteaError as exc:
        if exc.status in KNOWN_WRITE_ERRORS:
            raise BoundaryError('GIT_WRITE_REJECTED', exc.status) from None
        return unknown_write(action, repo, 'LFS_COMMIT_UNVERIFIED', branch=branch, path=path)

    try:
        commit = response['commit']
        sha = commit['sha']
        if not valid_sha(sha) or branch_state(client, repo_path(repo), branch)[0] != sha:
            raise GiteaError('COMMIT_READBACK_MISMATCH')
        if [parent['sha'] for parent in commit['parents']] != ([] if head is None else [head]):
            return unknown_write(action, repo, 'GIT_COMMIT_PARENT_CHANGED', branch=branch, path=path, commit_sha=sha)
        found = office_blob(client, repo, sha, path)
        if (found.get('lfs_oid') != sha256(content).hexdigest() or found.get('lfs_size') != len(content)
                or attributes is not None
                and read_repository_file_bytes(client, repo, sha, attributes['path']) != attributes['content']):
            return unknown_write(action, repo, 'LFS_COMMIT_UNVERIFIED', branch=branch, path=path, commit_sha=sha)
    except (BoundaryError, GiteaError, KeyError, TypeError):
        return unknown_write(action, repo, 'LFS_COMMIT_UNVERIFIED', branch=branch, path=path)
    return git_result(action, repo, 'succeeded', '已提交并核实 LFS 对象。', branch=branch, path=path, commit_sha=sha)


def perform_lfs_upload(client, repo, action, expected, *, attachment):
    _, content = attachment
    branch, base = expected['branch'], expected['base_branch']
    if not expected['opens_pull_request']:
        return commit_lfs_file(client, repo, action, expected, content)
    target = {'repository': action['repository']}
    created = perform_git_action(client, repo, {'type': 'create_branch', **target, 'branch': branch,
                                                 'base': base, 'base_sha': expected['expected_head']})
    if created['status'] != 'succeeded':
        return git_result(action, repo, created['status'], created['summary'], code=created.get('code'),
                          branch=branch, steps=[created])
    try:
        committed = commit_lfs_file(client, repo, action, expected, content)
    except (BoundaryError, GiteaError) as exc:
        return git_result(action, repo, 'partial', '已创建功能分支。LFS 提交失败。', branch=branch,
                          code=exc.code, steps=[created])
    committed['steps'] = [created]
    if committed['status'] != 'succeeded':
        return committed
    try:
        check_ref(client, repo_path(repo), base, expected['expected_head'])
        check_ref(client, repo_path(repo), branch, committed['commit_sha'])
        pull = perform_git_action(client, repo, {'type': 'create_pull_request', **target,
                                                 'head': branch, 'base': base, 'title': expected['message']})
    except (BoundaryError, GiteaError) as exc:
        pull = {'type': 'create_pull_request', 'status': 'failed', 'code': exc.code}
    committed['steps'].append(pull)
    if pull['status'] == 'succeeded':
        committed['summary'] = '已提交并核实 LFS 对象，已创建合并请求。'
        committed['pull_request'] = pull['pull_request']
    else:
        committed.update(status='partial', summary='LFS 对象已提交。合并请求未能确认。', code=pull.get('code'))
    return committed
