"""Small, reviewable set of repository administration operations."""

from urllib.parse import urlsplit

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, repository_segment, segment

from .gitea import repo_path
from .git_operations import branch_state, git_branch


ADMIN_FIELDS = {
    'update_repository_settings': {'repository', 'settings'},
    'set_repository_collaborator': {'repository', 'user', 'permission'},
}
ADMIN_NAMES = {
    'update_repository_settings': '更新仓库设置',
    'set_repository_collaborator': '修改仓库协作者权限',
}
SHARE_PERMISSIONS = {'read', 'write', 'remove'}
SETTINGS_FIELDS = {'description', 'website', 'name', 'archived', 'default_branch'}


def validate_admin_action(action):
    if action['type'] == 'set_repository_collaborator':
        segment(action['user'])
        if action['permission'] not in SHARE_PERMISSIONS:
            raise ValueError('invalid permission')
        return
    settings = action['settings']
    if not isinstance(settings, dict) or not settings or not settings.keys() <= SETTINGS_FIELDS:
        raise ValueError('invalid settings')
    for field, value in settings.items():
        if field == 'name':
            repository_segment(value)
            continue
        if field == 'archived':
            if type(value) is not bool:
                raise ValueError('invalid archived state')
            continue
        if field == 'default_branch':
            if not git_branch(value):
                raise ValueError('invalid default branch')
            continue
        if not isinstance(value, str) or len(value) > 255 or (value and not value.isprintable()):
            raise ValueError('invalid setting value')
        if field == 'website' and value:
            parsed = urlsplit(value)
            if (parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None
                    or parsed.password is not None or any(c.isspace() or c == '\\' for c in value)):
                raise ValueError('invalid website')


def repository_admin_view(client, repo):
    raw = client.get('/repositories/' + str(repo['id']))
    current = client.allowed_repo(raw)
    if current != repo or raw['permissions'].get('admin') is not True:
        raise BoundaryError('REPOSITORY_ADMIN_REQUIRED', 403)
    return raw


def collaborator_info(client, repo, login):
    identity = client.get('/users/' + login)
    if (not isinstance(identity, dict) or type(identity.get('id')) is not int or identity['id'] <= 0
            or segment(identity.get('login')).casefold() != login.casefold()):
        raise GiteaError('INVALID_COLLABORATOR')
    path = repo_path(repo) + '/collaborators/' + segment(identity['login'])
    result = client.get(path + '/permission')
    if not isinstance(result, dict) or result.get('permission') not in ('none', 'read', 'write', 'admin', 'owner'):
        raise GiteaError('INVALID_COLLABORATOR_PERMISSION')
    direct = True
    try:
        client.get(path)
    except GiteaError as exc:
        # Gitea's direct collaborator check returns 204 with an empty body.
        if exc.code == 'INVALID_CONTENT_TYPE' and exc.status == 204:
            pass
        elif exc.status == 404:
            direct = False
        else:
            raise
    return {'user': identity['login'], 'id': identity['id'], 'permission': result['permission'], 'direct': direct}


def prepare_admin_action(client, repo, action):
    raw = repository_admin_view(client, repo)
    if action['type'] == 'update_repository_settings':
        settings = action['settings']
        before = {field: raw.get(field, '') for field in settings}
        if 'archived' in settings and type(before['archived']) is not bool:
            raise GiteaError('INVALID_REPOSITORY')
        if 'default_branch' in settings and before['default_branch'] != settings['default_branch']:
            current = before['default_branch']
            if not git_branch(current):
                raise GiteaError('INVALID_REPOSITORY')
            path = repo_path(repo)
            _, current_protected = branch_state(client, path, current)
            destination_sha, destination_protected = branch_state(client, path, settings['default_branch'])
            if current_protected and not destination_protected:
                raise BoundaryError('DEFAULT_BRANCH_PROTECTION_REQUIRED', 409)
            before['target_branch_sha'] = destination_sha
            before['target_branch_protected'] = destination_protected
        return before
    current = collaborator_info(client, repo, action['user'])
    if current['permission'] in ('admin', 'owner'):
        raise BoundaryError('REPOSITORY_ADMIN_PERMISSION_PROTECTED', 409)
    if action['permission'] == 'remove' and not current['direct']:
        raise BoundaryError('REPOSITORY_COLLABORATOR_NOT_DIRECT', 409)
    return current


def perform_admin_action(client, repo, action, expected):
    kind = action['type']
    current = prepare_admin_action(client, repo, action)
    if current != expected:
        raise BoundaryError('REPOSITORY_APPROVAL_STALE', 409)
    path = repo_path(repo)
    if kind == 'update_repository_settings':
        method, value = 'PATCH', action['settings']
    else:
        path += '/collaborators/' + segment(current['user'])
        remove = action['permission'] == 'remove'
        method, value = ('DELETE', None) if remove else ('PUT', {'permission': action['permission']})
    try:
        client.repo_mutation(method, path, value)
        result_repo = repo
        if kind == 'update_repository_settings':
            result_repo = {**repo, 'name': value.get('name', repo['name'])}
            actual = repository_admin_view(client, result_repo)
            verified = all(actual.get(field, '') == setting for field, setting in value.items())
        else:
            actual = collaborator_info(client, repo, current['user'])
            verified = actual['id'] == current['id'] and (
                not actual['direct'] if remove else actual['direct'] and actual['permission'] == action['permission'])
        if verified:
            details = {'settings': value} if kind == 'update_repository_settings' else {
                'collaborator': actual['user'], 'effective_permission': actual['permission'],
                'direct_access': actual['direct'],
            }
            return {'type': kind, 'status': 'succeeded', 'summary': '已应用并核实仓库设置。',
                    'repository': result_repo, **details}
    except GiteaError as exc:
        if exc.code == 'REPOSITORY_MUTATION_REJECTED' and exc.status in (400, 401, 403, 404, 409, 422):
            raise
    except BoundaryError:
        pass
    return {'type': kind, 'status': 'unknown', 'summary': '暂时无法核实仓库设置是否已变更。',
            'repository': repo, 'code': 'REPOSITORY_MUTATION_UNVERIFIED'}
