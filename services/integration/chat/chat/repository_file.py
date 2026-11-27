"""Create one text file with a single approval for the Git operations."""

from uuid import UUID

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError

from .gitea import repo_path, repository_content_path
from .git_operations import (GIT_ERROR_SUMMARIES, branch_state, check_ref, git_branch, git_json,
                             git_result, git_text, perform_git_action, validate_files)

FILE_ERROR_SUMMARIES = {
    'GIT_FILE_ALREADY_EXISTS': '这个文件已存在。请改用其他文件名，或明确要求修改该文件。',
    'GIT_INITIAL_BRANCH_REQUIRED': '空仓库的首次提交需要使用默认分支。',
}


def validate_file_action(action):
    required = {'type', 'repository', 'path', 'content'}
    try:
        if (not required <= action.keys() <= required | {'branch'}
                or ('branch' in action and not git_branch(action['branch']))):
            raise ValueError()
        validate_files([{'operation': 'create', 'path': action['path'], 'content': action['content']}], initial=True)
    except (BoundaryError, KeyError, TypeError, ValueError, UnicodeError):
        raise BoundaryError('MODEL_INVALID_RESPONSE', 502) from None


def prepare_file_action(client, repo, action, turn_id):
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
    path = repo_path(repo)
    expected_head = None
    if not empty:
        expected_head, protected = branch_state(client, path, selected)
        if selected != default and protected:
            raise BoundaryError('GIT_BRANCH_PROTECTED', 403)
        parts = repository_content_path(action['path'])
        try:
            git_json(client, path + '/contents', query={'ref': expected_head}, parts=parts)
        except BoundaryError as exc:
            if exc.status != 404:
                raise
        else:
            raise BoundaryError('GIT_FILE_ALREADY_EXISTS', 409)
    opens_pull_request = not empty and selected == default
    branch = f'chat/create-file-{UUID(turn_id).hex[:12]}' if opens_pull_request else selected
    message = f"Create {action['path']}"
    if not git_text(message, 200):
        message = 'Create repository file'
    steps = ['create_branch', 'commit_files', 'create_pull_request'] if opens_pull_request else ['commit_files']
    return {'branch': branch, 'expected_head': expected_head, 'message': message,
            'base_branch': selected, 'file': {'path': action['path'], 'content': action['content']},
            'opens_pull_request': opens_pull_request, 'steps': steps}


def perform_file_action(client, repo, action, expected):
    base, branch = expected['base_branch'], expected['branch']
    path = repo_path(repo)
    touched = []
    detail = {'branch': branch, 'path': expected['file']['path']}
    for step in expected['steps']:
        try:
            if step == 'create_branch':
                extra = {'branch': branch, 'base': base, 'base_sha': expected['expected_head']}
            elif step == 'commit_files':
                extra = {'branch': branch, 'expected_head': expected['expected_head'], 'message': expected['message'],
                         'files': [{'operation': 'create', **expected['file']}]}
            else:
                check_ref(client, path, branch, detail['commit_sha'])
                check_ref(client, path, base, expected['expected_head'])
                extra = {'head': branch, 'base': base, 'title': expected['message']}
            result = perform_git_action(client, repo, {'type': step, 'repository': action['repository'], **extra})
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
