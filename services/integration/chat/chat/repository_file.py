"""Create or update a regular repository file with a single approval."""

import base64
from hashlib import sha256
from uuid import UUID

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError

from .gitea import repo_path, repository_content_path
from .git_operations import (GIT_ERROR_SUMMARIES, MAX_BINARY_COMMIT_BYTES, branch_state, check_ref,
                             git_branch, git_result, git_text, perform_git_action, perform_git_bytes_action,
                             read_repository_file_bytes, repository_file_metadata, validate_file_bytes, validate_files)

FILE_ACTION_FIELDS = {'create_repository_file': {'repository', 'path'},
                      'update_repository_file': {'repository', 'path'}}
FILE_CONTENT_FIELDS = {'content', 'attachment_id', 'content_base64', 'byte_patch'}
MAX_INLINE_BINARY_BYTES = 16 * 1024
FILE_ERROR_SUMMARIES = {
    'GIT_FILE_ALREADY_EXISTS': '这个文件已存在。请改用其他文件名，或明确要求修改该文件。',
    'GIT_FILE_NOT_FOUND': '目标文件不存在。请核对文件路径，或要求创建文件。',
    'GIT_INITIAL_BRANCH_REQUIRED': '空仓库的首次提交需要使用默认分支。',
    'GIT_INVALID_BYTE_PATCH': '字节修改范围超出原文件大小。请核对位置和长度。',
}


def decode_inline_binary(value):
    if not isinstance(value, str) or len(value) > 4 * ((MAX_INLINE_BINARY_BYTES + 2) // 3):
        raise ValueError('invalid inline file')
    data = base64.b64decode(value, validate=True)
    if len(data) > MAX_INLINE_BINARY_BYTES or base64.b64encode(data).decode() != value:
        raise ValueError('invalid inline file')
    return data


def validate_file_action(action):
    try:
        kind = action['type']
        required = FILE_ACTION_FIELDS[kind] | {'type'}
        sources = action.keys() & FILE_CONTENT_FIELDS
        if (not required <= action.keys() <= required | FILE_CONTENT_FIELDS | {'branch'} or len(sources) != 1
                or ('branch' in action and not git_branch(action['branch']))
                or not repository_content_path(action['path'])):
            raise ValueError('invalid file action')
        if 'content' in action:
            validate_files([{'operation': 'create', 'path': action['path'], 'content': action['content']}], initial=True)
        elif 'attachment_id' in action:
            if not isinstance(action['attachment_id'], str) or str(UUID(action['attachment_id'])) != action['attachment_id']:
                raise ValueError('invalid attachment id')
        elif 'content_base64' in action:
            decode_inline_binary(action['content_base64'])
        else:
            patch = action['byte_patch']
            if (kind != 'update_repository_file' or not isinstance(patch, dict)
                    or set(patch) != {'offset', 'remove', 'content_base64'}
                    or any(type(patch[key]) is not int or not 0 <= patch[key] <= MAX_BINARY_COMMIT_BYTES
                           for key in ('offset', 'remove'))):
                raise ValueError('invalid byte patch')
            data = decode_inline_binary(patch['content_base64'])
            if not data and not patch['remove']:
                raise ValueError('empty byte patch')
    except (BoundaryError, KeyError, TypeError, ValueError, UnicodeError):
        raise BoundaryError('MODEL_INVALID_RESPONSE', 502) from None


def binary_details(data):
    validate_file_bytes(data)
    return {'size': len(data), 'sha256': sha256(data).hexdigest()}


def file_payload(client, repo, action, head, attachment):
    if 'content' in action:
        return action['content'], {'content': action['content']}
    if 'attachment_id' in action:
        if attachment is None:
            raise BoundaryError('ATTACHMENT_NOT_FOUND', 404)
        name, data = attachment
        return data, {'attachment': {'id': action['attachment_id'], 'name': name, **binary_details(data)}}
    if 'content_base64' in action:
        data = decode_inline_binary(action['content_base64'])
        return data, {'binary': binary_details(data)}
    patch = action['byte_patch']
    original = read_repository_file_bytes(client, repo, head, action['path'])
    offset, end = patch['offset'], patch['offset'] + patch['remove']
    if end > len(original):
        raise BoundaryError('GIT_INVALID_BYTE_PATCH', 422)
    insert = decode_inline_binary(patch['content_base64'])
    data = original[:offset] + insert + original[end:]
    return data, {'binary': binary_details(data),
                  'byte_patch': {'offset': offset, 'remove': patch['remove'], 'insert': len(insert)}}


def prepare_file_action(client, repo, action, turn_id, *, attachment=None):
    validate_file_action(action)
    metadata = client.repository(repo['owner'], repo['name'])
    if client.allowed_repo(metadata, write=True) != repo:
        raise BoundaryError('NOT_FOUND', 404)
    if metadata.get('archived') is not False or metadata.get('mirror') is not False:
        raise BoundaryError('GIT_REPOSITORY_READ_ONLY', 403)
    default, empty = metadata.get('default_branch'), metadata.get('empty')
    if type(empty) is not bool or not git_branch(default):
        raise GiteaError('INVALID_REPOSITORY')
    selected = action.get('branch', default)
    if empty and selected != default:
        raise BoundaryError('GIT_INITIAL_BRANCH_REQUIRED', 409)
    creating = action['type'] == 'create_repository_file'
    expected_head = previous = None
    if not empty:
        expected_head, protected = branch_state(client, repo_path(repo), selected)
        if selected != default and protected:
            raise BoundaryError('GIT_BRANCH_PROTECTED', 403)
        try:
            previous = repository_file_metadata(client, repo, expected_head, action['path'])
        except BoundaryError as exc:
            if exc.status != 404:
                raise
    if creating and previous is not None:
        raise BoundaryError('GIT_FILE_ALREADY_EXISTS', 409)
    if not creating and previous is None:
        raise BoundaryError('GIT_FILE_NOT_FOUND', 404)
    _, source = file_payload(client, repo, action, expected_head, attachment)
    opens_pull_request = not empty and selected == default
    feature = 'create-file' if creating else 'update-file'
    branch = f'chat/{feature}-{UUID(turn_id).hex[:12]}' if opens_pull_request else selected
    command = 'Create' if creating else 'Update'
    message = f"{command} {action['path']}"
    if not git_text(message, 200):
        message = f'{command} repository file'
    steps = ['create_branch', 'commit_files', 'create_pull_request'] if opens_pull_request else ['commit_files']
    preview = {'branch': branch, 'expected_head': expected_head, 'message': message, 'base_branch': selected,
               'file': {'path': action['path'], **source}, 'opens_pull_request': opens_pull_request, 'steps': steps}
    if previous is not None:
        preview['previous_sha'] = previous['blob_sha']
    return preview


def perform_file_action(client, repo, action, expected, *, attachment=None):
    base, branch = expected['base_branch'], expected['branch']
    path = repo_path(repo)
    old_sha = expected.get('previous_sha')
    content, source = file_payload(client, repo, action, expected['expected_head'], attachment)
    if expected['file'] != {'path': action['path'], **source}:
        raise BoundaryError('REPOSITORY_APPROVAL_STALE', 409)
    payload = {'operation': 'update' if old_sha else 'create', 'path': action['path'], 'content': content}
    if old_sha:
        payload['sha'] = old_sha
    execute_commit = perform_git_action
    if old_sha or isinstance(content, bytes):
        payload['content'] = content.encode('utf-8') if isinstance(content, str) else content
        execute_commit = perform_git_bytes_action
    touched = []
    detail = {'branch': branch, 'path': action['path']}
    if old_sha:
        detail['previous_sha'] = old_sha
    if isinstance(content, bytes):
        metadata = source.get('attachment') or source['binary']
        detail.update(size=metadata['size'], sha256=metadata['sha256'])
    for step in expected['steps']:
        execute = perform_git_action
        try:
            if step == 'create_branch':
                extra = {'branch': branch, 'base': base, 'base_sha': expected['expected_head']}
            elif step == 'commit_files':
                execute = execute_commit
                extra = {'branch': branch, 'expected_head': expected['expected_head'], 'message': expected['message'],
                         'files': [payload]}
            else:
                check_ref(client, path, branch, detail['commit_sha'])
                check_ref(client, path, base, expected['expected_head'])
                extra = {'head': branch, 'base': base, 'title': expected['message']}
            result = execute(client, repo, {'type': step, 'repository': action['repository'], **extra})
        except (BoundaryError, GiteaError) as exc:
            if not touched:
                raise
            result = {'type': step, 'status': 'failed', 'code': exc.code,
                      'summary': GIT_ERROR_SUMMARIES.get(exc.code, '后续 Git 操作失败。')}
        touched.append(result)
        for field in ('pull_request', 'pull_request_number'):
            if field in result:
                detail[field] = result[field]
        if step == 'commit_files' and 'commit_sha' in result:
            detail['commit_sha'] = result['commit_sha']
        if result['status'] != 'succeeded':
            status = 'partial' if len(touched) > 1 and result['status'] == 'failed' else result['status']
            if 'commit_sha' in detail and step == 'create_pull_request':
                summary = '文件已提交并推送。合并请求未能确认，请查看操作回执。'
            elif status == 'partial':
                summary = '已创建功能分支。文件提交未完成，请查看操作回执。'
            else:
                summary = result['summary']
            return git_result(action, repo, status, summary, steps=touched, code=result.get('code'), **detail)
    summary = '文件已提交并推送，合并请求已创建。' if expected['opens_pull_request'] else '文件已提交并推送。'
    return git_result(action, repo, 'succeeded', summary, steps=touched, **detail)
