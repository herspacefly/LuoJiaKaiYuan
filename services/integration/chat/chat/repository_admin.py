"""Small, reviewable set of repository administration operations."""

from urllib.parse import urlsplit

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, segment

from .gitea import repo_path


ADMIN_FIELDS = {
    'update_repository_settings': {'repository', 'settings'},
    'set_repository_collaborator': {'repository', 'user', 'permission'},
}
ADMIN_NAMES = {
    'update_repository_settings': '更新仓库资料',
    'set_repository_collaborator': '修改仓库协作者权限',
}
SHARE_PERMISSIONS = {'read', 'write', 'remove'}


def validate_admin_action(action):
    if action['type'] == 'set_repository_collaborator':
        segment(action['user'])
        if action['permission'] not in SHARE_PERMISSIONS:
            raise ValueError('invalid permission')
        return
    settings = action['settings']
    if not isinstance(settings, dict) or not settings or not settings.keys() <= {'description', 'website'}:
        raise ValueError('invalid settings')
    for field, value in settings.items():
        if not isinstance(value, str) or len(value) > 255 or (value and not value.isprintable()):
            raise ValueError('invalid setting value')
        if field == 'website' and value:
            parsed = urlsplit(value)
            if (parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None
                    or parsed.password is not None or any(c.isspace() or c == '\\' for c in value)):
                raise ValueError('invalid website')


def repository_admin_view(client, repo):
    raw = client.get('/repositories/' + str(repo['id']))
    current = client.allowed_repo(raw, write=True)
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
        return {field: raw.get(field, '') for field in action['settings']}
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
        if kind == 'update_repository_settings':
            actual = repository_admin_view(client, repo)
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
                    'repository': repo, **details}
    except GiteaError as exc:
        if exc.code == 'REPOSITORY_MUTATION_REJECTED' and exc.status in (400, 401, 403, 404, 409, 422):
            raise
    except BoundaryError:
        pass
    return {'type': kind, 'status': 'unknown', 'summary': '暂时无法核实仓库设置是否已变更。',
            'repository': repo, 'code': 'REPOSITORY_MUTATION_UNVERIFIED'}
