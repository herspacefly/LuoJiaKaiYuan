"""Account-level operations: profile, keys, tokens, notifications and search.

These actions are not bound to a repository. Every write is prepared from a
recorded snapshot, confirmed by the account and re-read before it is applied.
"""

import json
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, segment

from .gitea import MAX_REPOSITORY_RESPONSE
from .git_operations import git_text

MAX_LIST = 20
MAX_QUERY = 100
SSH_PREFIXES = ('ssh-rsa', 'ssh-ed25519', 'ssh-dss', 'ecdsa-sha2-nistp256', 'ecdsa-sha2-nistp384',
                'ecdsa-sha2-nistp521', 'sk-ssh-ed25519@openssh.com', 'sk-ecdsa-sha2-nistp256@openssh.com')
ACCOUNT_ROOTS = ('user', 'users', 'orgs', 'notifications', 'repos')
ACCOUNT_REPO_ROOTS = ('search', 'issues')
PROFILE_FIELDS = {'full_name': 100, 'description': 255, 'location': 100, 'website': 255}
LIST_KINDS = ('repositories', 'users', 'issues')
ACCOUNT_METHODS = ('POST', 'PATCH', 'PUT', 'DELETE')
TEAM_ACTIONS = {'list_organization_teams', 'list_team_members', 'set_team_membership'}

ACCOUNT_READ_FIELDS = {
    'get_profile': set(),
    'list_ssh_keys': set(),
    'list_access_tokens': set(),
    'list_notifications': set(),
    'list_starred': set(),
    'list_organizations': set(),
    'list_organization_teams': {'organization'},
    'list_team_members': {'id'},
    'search_platform': {'query'},
    'read_account_api': {'path'},
}
ACCOUNT_WRITE_FIELDS = {
    'create_ssh_key': {'title', 'key'},
    'delete_ssh_key': {'id'},
    'delete_access_token': {'id'},
    'mark_notifications_read': set(),
    'update_profile': {'settings'},
    'create_organization': {'name'},
    'set_team_membership': {'id', 'user', 'member'},
    'call_account_api': {'method', 'path'},
}
ACCOUNT_ACTION_FIELDS = {**ACCOUNT_READ_FIELDS, **ACCOUNT_WRITE_FIELDS}
ACCOUNT_OPTIONAL = {
    'list_notifications': {'all', 'page'},
    'list_access_tokens': {'page'},
    'list_ssh_keys': {'page'},
    'list_starred': {'page'},
    'list_organizations': {'page'},
    'list_organization_teams': {'page'},
    'list_team_members': {'page'},
    'search_platform': {'kind', 'page'},
    'mark_notifications_read': {'id'},
    'create_organization': {'full_name', 'description'},
    'read_account_api': {'query'},
    'call_account_api': {'query', 'body'},
}
ACCOUNT_MUTATIONS = set(ACCOUNT_WRITE_FIELDS)
ACCOUNT_ACTION_NAMES = {
    'get_profile': '账号资料', 'list_ssh_keys': 'SSH 密钥列表', 'list_access_tokens': '访问令牌列表',
    'list_notifications': '通知列表', 'list_starred': '星标仓库', 'list_organizations': '组织列表',
    'list_organization_teams': '组织团队列表', 'list_team_members': '团队成员列表',
    'search_platform': '站内搜索', 'read_account_api': '读取账号接口',
    'create_ssh_key': '添加 SSH 密钥', 'delete_ssh_key': '删除 SSH 密钥',
    'delete_access_token': '删除访问令牌', 'mark_notifications_read': '标记通知已读',
    'update_profile': '更新账号资料', 'create_organization': '创建组织', 'call_account_api': '调用账号接口',
    'set_team_membership': '变更团队成员',
}
ACCOUNT_GUIDE = {
    'get_profile': '{}。读取当前账号的登录名、昵称、邮箱和网址。',
    'list_ssh_keys': '{}。列出当前账号的 SSH 公钥。',
    'list_access_tokens': '{}。列出当前账号已签发的访问令牌（不含令牌内容）。',
    'list_notifications': '{all?, page?}。all 为 true 时包含已读通知。',
    'list_starred': '{}。列出当前账号星标的仓库。',
    'list_organizations': '{}。列出当前账号所属的组织。',
    'list_organization_teams': '{organization, page?}。列出当前账号可见的组织团队和 ID。',
    'list_team_members': '{id, page?}。按 list_organization_teams 查出的团队 ID 查看成员。',
    'search_platform': '{query, kind?}。站内搜索，kind 为 repositories（默认）、users 或 issues。',
    'read_account_api': '{path, query?}。只读调用账号接口，path 以 user、users、orgs、notifications 或 '
                        'repos/search、repos/issues 开头。',
    'create_ssh_key': '{title, key}。添加一把 SSH 公钥，key 必须是单行 OpenSSH 公钥。',
    'delete_ssh_key': '{id}。删除指定 SSH 密钥，id 来自密钥列表。',
    'delete_access_token': '{id}。删除指定访问令牌，id 来自令牌列表。',
    'mark_notifications_read': '{id?}。给出 id 只标记该通知，否则全部标记为已读。',
    'update_profile': '{settings:{full_name?, description?, location?, website?}}。只改给出的字段。',
    'create_organization': '{name, full_name?, description?}。创建一个组织，name 是组织登录名。',
    'set_team_membership': '{id,user,member}。按团队 ID 和用户登录名修改成员关系。member=true 添加，false 移除。',
    'call_account_api': '{method, path, body?, query?}。调用账号写接口，method 为 POST、PATCH、PUT 或 DELETE。',
}
ACCOUNT_ERROR_SUMMARIES = {
    'ACCOUNT_PATH_INVALID': '只能调用账号级接口，例如 user/keys 或 repos/search。',
    'ACCOUNT_REJECTED': '平台拒绝了这次账号操作，请核对权限或授权范围。',
    'ACCOUNT_CREATE_UNVERIFIED': '暂时无法核实这次账号操作的结果，请先重新读取再决定是否重试。',
    'SSH_KEY_INVALID': '请提供单行 OpenSSH 公钥，例如 ssh-ed25519 开头的一整行。',
    'SSH_KEY_EXISTS': '这个公钥已经添加到账号。',
    'SSH_KEY_NOT_FOUND': '没有找到这把 SSH 密钥，可能已被删除。',
    'TOKEN_NOT_FOUND': '没有找到这个访问令牌，可能已被删除。',
    'ORGANIZATION_EXISTS': '同名组织已存在或不可用。',
    'TEAM_MEMBERSHIP_UNCHANGED': '目标账号已经是请求中的成员状态。',
    'TEAM_MEMBERSHIP_CHANGED': '团队设置或成员状态已变化，请重新核对后确认。',
    'PROFILE_FIELD_INVALID': '资料字段格式不正确，请核对长度和网址。',
    'NOTIFICATION_NOT_FOUND': '没有找到这条通知。',
}
SEGMENT = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}\Z')
NOISE = re.compile(r'[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f-\x9f]')


def text_value(value, limit, *, multiline=False, empty=False):
    if not isinstance(value, str) or len(value.encode('utf-8')) > limit:
        return False
    if not empty and not value.strip():
        return False
    return not NOISE.search(value) and not (not multiline and '\n' in value)


def account_segments(value):
    if not isinstance(value, str) or not 0 < len(value) <= 160:
        raise BoundaryError('ACCOUNT_PATH_INVALID', 422)
    parts = value.split('/')
    if (not 1 <= len(parts) <= 6 or any(not SEGMENT.fullmatch(part) for part in parts)
            or parts[0] not in ACCOUNT_ROOTS):
        raise BoundaryError('ACCOUNT_PATH_INVALID', 422)
    if parts[0] == 'repos' and (len(parts) < 2 or parts[1] not in ACCOUNT_REPO_ROOTS):
        raise BoundaryError('ACCOUNT_PATH_INVALID', 422)
    return parts


def valid_query(value):
    if not isinstance(value, dict) or not 0 < len(value) <= 6:
        return False
    for key, item in value.items():
        if not isinstance(key, str) or not re.fullmatch(r'[a-z][a-z_]{0,23}', key):
            return False
        if type(item) is int:
            if not -(2**31) < item < 2**31:
                return False
        elif isinstance(item, str):
            if not item or len(item) > 100 or not item.isprintable():
                return False
        else:
            return False
    return True


def valid_body(value):
    if not isinstance(value, dict) or not value:
        return False
    try:
        return len(json.dumps(value, allow_nan=False, ensure_ascii=False).encode()) <= 8 * 1024
    except (TypeError, ValueError, RecursionError):
        return False


def identifier(value):
    if type(value) is not int or not 0 < value < 2**63:
        raise ValueError('invalid identifier')
    return value


def page_value(value):
    if type(value) is not int or not 1 <= value <= 1000:
        raise ValueError('invalid page')


def ssh_key_text(value):
    if not isinstance(value, str) or value != value.strip() or '\n' in value or len(value.encode()) > 4000:
        return False
    parts = value.split()
    return len(parts) >= 2 and parts[0] in SSH_PREFIXES


def profile_settings(value):
    if not isinstance(value, dict) or not value or not value.keys() <= set(PROFILE_FIELDS):
        return False
    for key, item in value.items():
        if not isinstance(item, str) or len(item) > PROFILE_FIELDS[key]:
            return False
        if key == 'website' and item:
            parsed = urlsplit(item)
            if (parsed.scheme != 'https' or not parsed.hostname or parsed.username is not None
                    or parsed.password is not None or any(c.isspace() or c == '\\' for c in item)):
                return False
        if key != 'website' and item and (NOISE.search(item) or '\n' in item):
            return False
    return True


def validate_account_action(action):
    kind = action['type']
    try:
        required = ACCOUNT_ACTION_FIELDS[kind]
        actual = set(action) - {'type'}
        if not required <= actual <= required | ACCOUNT_OPTIONAL.get(kind, set()):
            raise ValueError()
        if 'id' in action:
            identifier(action['id'])
        if 'page' in action:
            page_value(action['page'])
        if 'all' in action and type(action['all']) is not bool:
            raise ValueError()
        if kind == 'list_organization_teams':
            segment(action['organization'])
        if kind == 'set_team_membership':
            segment(action['user'])
            if type(action['member']) is not bool:
                raise ValueError()
        if kind == 'search_platform':
            if not text_value(action['query'], MAX_QUERY, multiline=False):
                raise ValueError()
            if 'kind' in action and action['kind'] not in LIST_KINDS:
                raise ValueError()
        if kind == 'create_ssh_key':
            if (not text_value(action['title'], 100, multiline=False) or not ssh_key_text(action['key'])
                    or 'PRIVATE KEY' in action['key']):
                raise ValueError()
        if kind == 'update_profile' and not profile_settings(action['settings']):
            raise ValueError()
        if kind == 'create_organization':
            segment(action['name'])
            for field in ('full_name', 'description'):
                if field in action and not text_value(action[field], 255 if field == 'description' else 100,
                                                      multiline=False):
                    raise ValueError()
        if kind in ('read_account_api', 'call_account_api'):
            account_segments(action['path'])
            if 'query' in action and not valid_query(action['query']):
                raise ValueError()
            if kind == 'call_account_api':
                if action['method'] not in ACCOUNT_METHODS or 'body' in action and not valid_body(action['body']):
                    raise ValueError()
    except (KeyError, TypeError, ValueError, UnicodeError, GiteaError):
        raise BoundaryError('MODEL_INVALID_RESPONSE', 502) from None


def call(client, path, *, query=None, payload=None, method='GET'):
    return client.api_json(method, '/' + path, query=query, payload=payload, limit=MAX_REPOSITORY_RESPONSE)


def account_result(action, status, summary, **detail):
    return {'type': action['type'], 'status': status, 'summary': summary, **detail}


def unverified(action, code, summary, **detail):
    return account_result(action, 'unknown', summary, code=code, **detail)


def bounded(value, limit=12000):
    try:
        text = json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError, RecursionError):
        return 'unavailable'
    return text if len(text) <= limit else text[:limit] + '…'


def repo_view(raw):
    owner = raw.get('owner') if isinstance(raw, dict) and isinstance(raw.get('owner'), dict) else {}
    if (not isinstance(raw, dict) or type(raw.get('id')) is not int or raw['id'] <= 0
            or not isinstance(raw.get('name'), str) or type(raw.get('private')) is not bool):
        raise GiteaError('INVALID_REPOSITORY')
    return {'id': raw['id'], 'owner': segment(owner.get('login')), 'name': raw['name'], 'private': raw['private']}


def key_view(raw):
    if not isinstance(raw, dict):
        raise GiteaError('INVALID_SSH_KEY')
    identifier_value, title = raw.get('id'), raw.get('title')
    if type(identifier_value) is not int or identifier_value <= 0 or not isinstance(title, str):
        raise GiteaError('INVALID_SSH_KEY')
    fingerprint = raw.get('fingerprint') if isinstance(raw.get('fingerprint'), str) else ''
    return {'id': identifier_value, 'title': title[:100], 'fingerprint': fingerprint[:100],
            'created_at': raw.get('created_at') if isinstance(raw.get('created_at'), str) else ''}


def token_view(raw):
    if not isinstance(raw, dict):
        raise GiteaError('INVALID_TOKEN')
    identifier_value, name = raw.get('id'), raw.get('name')
    if type(identifier_value) is not int or identifier_value <= 0 or not isinstance(name, str):
        raise GiteaError('INVALID_TOKEN')
    scopes = [item for item in (raw.get('scopes') or []) if isinstance(item, str)]
    return {'id': identifier_value, 'name': name[:100], 'scopes': scopes[:10],
            'created_at': raw.get('created_at') if isinstance(raw.get('created_at'), str) else '',
            'used_at': raw.get('last_used_at') if isinstance(raw.get('last_used_at'), str) else ''}


def notification_view(raw):
    if not isinstance(raw, dict):
        raise GiteaError('INVALID_NOTIFICATION')
    identifier_value = raw.get('id')
    if type(identifier_value) is not int or identifier_value <= 0:
        raise GiteaError('INVALID_NOTIFICATION')
    subject = raw.get('subject') if isinstance(raw.get('subject'), dict) else {}
    repository = raw.get('repository') if isinstance(raw.get('repository'), dict) else {}
    return {'id': identifier_value, 'unread': raw.get('unread') is True,
            'title': (subject.get('title') if isinstance(subject.get('title'), str) else '')[:200],
            'kind': subject.get('type') if isinstance(subject.get('type'), str) else '',
            'repository': (repository.get('full_name') if isinstance(repository.get('full_name'), str) else '')[:200],
            'updated_at': raw.get('updated_at') if isinstance(raw.get('updated_at'), str) else ''}


def org_view(raw):
    if not isinstance(raw, dict):
        raise GiteaError('INVALID_ORGANIZATION')
    name = raw.get('username')
    if not isinstance(name, str) or not name:
        raise GiteaError('INVALID_ORGANIZATION')
    return {'name': name[:100], 'full_name': (raw.get('full_name') if isinstance(raw.get('full_name'), str) else '')[:100],
            'description': (raw.get('description') if isinstance(raw.get('description'), str) else '')[:200]}


def profile_view(raw):
    if not isinstance(raw, dict) or not isinstance(raw.get('login'), str):
        raise GiteaError('INVALID_PROFILE')
    fields = ('login', 'full_name', 'email', 'website', 'location', 'description')
    return {field: raw[field][:200] for field in fields
            if field == 'login' or isinstance(raw.get(field), str)}


def team_view(raw, *, organization=None):
    if (not isinstance(raw, dict) or type(raw.get('id')) is not int or not 1 <= raw['id'] <= 2**53 - 1
            or not text_value(raw.get('name'), 100)):
        raise GiteaError('INVALID_TEAM')
    org = raw.get('organization')
    if isinstance(org, dict):
        organization = org.get('name') or org.get('username')
    return {'id': raw['id'], 'name': raw['name'], 'organization': segment(organization),
            'permission': raw.get('permission'), 'all_repositories': raw.get('includes_all_repositories') is True,
            'units': raw.get('units_map', {})}


def team_and_path(client, identifier_value):
    path = f'teams/{identifier_value}'
    raw, _ = call(client, path)
    team = team_view(raw)
    if team['id'] != identifier_value:
        raise GiteaError('INVALID_TEAM')
    return team, path


def team_member_view(raw):
    if not isinstance(raw, dict) or type(raw.get('id')) is not int or raw['id'] <= 0:
        raise GiteaError('INVALID_TEAM_MEMBER')
    return {'id': raw['id'], 'login': segment(raw.get('login'))}


def recheck_team_receipt(client, action):
    """A saved team receipt is visible only while its Gitea ACL still holds."""
    if action.get('status') != 'succeeded' or action['type'] not in TEAM_ACTIONS:
        return action
    try:
        if action['type'] == 'list_organization_teams':
            alive = read_account_action(client, {'type': 'list_organization_teams',
                                                 'organization': action['organization_name'],
                                                 'page': action['page']}, None)
            identifiers = {team['id'] for team in alive['teams']}
            teams = [team for team in action['teams'] if team['id'] in identifiers]
            return {**action, 'teams': teams, 'summary': f'当前可查看 {len(teams)} 个团队。'}
        _, path = team_and_path(client, action['team']['id'])
        call(client, path + '/members', query={'limit': 1, 'page': 1})
    except GiteaError as exc:
        if exc.status not in (403, 404):
            raise
        return {'type': action['type'], 'status': 'unavailable', 'summary': '当前账号已无法访问这一项。'}
    return action


def read_account_action(client, action, login):
    kind = action['type']
    if kind == 'get_profile':
        data, _ = call(client, 'user')
        return account_result(action, 'succeeded', '已读取账号资料。', profile=profile_view(data))
    if kind == 'list_ssh_keys':
        data, _ = call(client, 'user/keys', query={'limit': MAX_LIST, 'page': action.get('page', 1)})
        if not isinstance(data, list) or len(data) > MAX_LIST:
            raise GiteaError('INVALID_SSH_KEY')
        keys = [key_view(item) for item in data]
        return account_result(action, 'succeeded', f'账号有 {len(keys)} 把 SSH 密钥。', ssh_keys=keys)
    if kind == 'list_access_tokens':
        data, _ = call(client, f'users/{segment(login)}/tokens',
                       query={'limit': MAX_LIST, 'page': action.get('page', 1)})
        if not isinstance(data, list) or len(data) > MAX_LIST:
            raise GiteaError('INVALID_TOKEN')
        tokens = [token_view(item) for item in data]
        return account_result(action, 'succeeded', f'账号有 {len(tokens)} 个访问令牌。', access_tokens=tokens)
    if kind == 'list_notifications':
        data, _ = call(client, 'notifications', query={
            'all': 'true' if action.get('all') else 'false', 'limit': MAX_LIST, 'page': action.get('page', 1)})
        if not isinstance(data, list) or len(data) > MAX_LIST:
            raise GiteaError('INVALID_NOTIFICATION')
        rows = [notification_view(item) for item in data]
        unread = sum(1 for item in rows if item['unread'])
        return account_result(action, 'succeeded', f'找到 {len(rows)} 条通知，其中 {unread} 条未读。',
                              notifications=rows, unread=unread)
    if kind == 'list_starred':
        data, _ = call(client, 'user/starred', query={'limit': MAX_LIST, 'page': action.get('page', 1)})
        if not isinstance(data, list) or len(data) > MAX_LIST:
            raise GiteaError('INVALID_REPOSITORY')
        repos = [repo_view(item) for item in data]
        return account_result(action, 'succeeded', f'找到 {len(repos)} 个星标仓库。', repositories=repos)
    if kind == 'list_organizations':
        data, _ = call(client, 'user/orgs', query={'limit': MAX_LIST, 'page': action.get('page', 1)})
        if not isinstance(data, list) or len(data) > MAX_LIST:
            raise GiteaError('INVALID_ORGANIZATION')
        rows = [org_view(item) for item in data]
        return account_result(action, 'succeeded', f'找到 {len(rows)} 个组织。', organizations=rows)
    if kind == 'list_organization_teams':
        organization = segment(action['organization'])
        page = action.get('page', 1)
        data, _ = call(client, f'orgs/{organization}/teams', query={'limit': MAX_LIST, 'page': page})
        if not isinstance(data, list) or len(data) > MAX_LIST:
            raise GiteaError('INVALID_TEAM')
        return account_result(action, 'succeeded', f'找到 {len(data)} 个团队。', organization_name=organization,
                              teams=[team_view(row, organization=organization) for row in data], page=page)
    if kind == 'list_team_members':
        team, path = team_and_path(client, action['id'])
        page = action.get('page', 1)
        data, _ = call(client, path + '/members', query={'limit': MAX_LIST, 'page': page})
        if not isinstance(data, list) or len(data) > MAX_LIST:
            raise GiteaError('INVALID_TEAM_MEMBER')
        return account_result(action, 'succeeded', f'找到 {len(data)} 位团队成员。', team=team,
                              members=[team_member_view(row) for row in data], page=page)
    if kind == 'search_platform':
        return search_platform(client, action)
    query = action.get('query')
    data, _ = call(client, action['path'], query=query)
    return account_result(action, 'succeeded', f"已读取账号接口 {action['path']}。",
                          api={'method': 'GET', 'path': action['path'], 'detail': bounded(data)})


def search_platform(client, action):
    kind = action.get('kind', 'repositories')
    query = {'q': action['query'], 'limit': MAX_LIST, 'page': action.get('page', 1)}
    if kind == 'issues':
        data, _ = call(client, 'repos/issues/search', query={**query, 'type': 'issues', 'state': 'all'})
        if not isinstance(data, list) or len(data) > MAX_LIST:
            raise GiteaError('INVALID_ISSUE_LIST')
        rows = []
        for item in data:
            if not isinstance(item, dict) or type(item.get('number')) is not int or not isinstance(item.get('title'), str):
                raise GiteaError('INVALID_ISSUE_LIST')
            repo = item.get('repository') if isinstance(item.get('repository'), dict) else {}
            rows.append({'number': item['number'], 'title': item['title'][:200],
                         'state': item.get('state') if item.get('state') in ('open', 'closed') else 'open',
                         'repository': repo.get('full_name') if isinstance(repo.get('full_name'), str) else '',
                         'labels': [label.get('name') for label in item.get('labels') or []
                                    if isinstance(label, dict) and isinstance(label.get('name'), str)][:10]})
        return account_result(action, 'succeeded', f'找到 {len(rows)} 个问题或合并请求。',
                              kind=kind, query=action['query'], issues=rows)
    data, _ = call(client, 'repos/search' if kind == 'repositories' else 'users/search', query=query)
    if isinstance(data, dict):
        data = data.get('data')
    if not isinstance(data, list) or len(data) > MAX_LIST:
        raise GiteaError('INVALID_SEARCH_RESULT')
    if kind == 'repositories':
        rows = [repo_view(item) for item in data]
        return account_result(action, 'succeeded', f'找到 {len(rows)} 个仓库。', kind=kind,
                              query=action['query'], repositories=rows)
    users = []
    for item in data:
        if not isinstance(item, dict) or not isinstance(item.get('login'), str):
            raise GiteaError('INVALID_SEARCH_RESULT')
        users.append({'login': item['login'][:100],
                      'full_name': (item.get('full_name') if isinstance(item.get('full_name'), str) else '')[:100]})
    return account_result(action, 'succeeded', f'找到 {len(users)} 个账号。', kind=kind,
                          query=action['query'], users=users)


def keys_of(client):
    data, _ = call(client, 'user/keys', query={'limit': 50, 'page': 1})
    if not isinstance(data, list) or len(data) > 50:
        raise GiteaError('INVALID_SSH_KEY')
    return [key_view(item) for item in data]


def tokens_of(client, login):
    data, _ = call(client, f'users/{segment(login)}/tokens', query={'limit': 50, 'page': 1})
    if not isinstance(data, list) or len(data) > 50:
        raise GiteaError('INVALID_TOKEN')
    return [token_view(item) for item in data]


def membership_snapshot(client, action):
    team, path = team_and_path(client, action['id'])
    login = segment(action['user'])
    raw, _ = call(client, f'users/{login}')
    user = team_member_view(raw)
    if user['login'].casefold() != login.casefold():
        raise GiteaError('INVALID_TEAM_MEMBER')
    try:
        raw, _ = call(client, f"{path}/members/{user['login']}")
        member = team_member_view(raw) == user
        if not member:
            raise GiteaError('INVALID_TEAM_MEMBER')
    except GiteaError as exc:
        if exc.status != 404:
            raise
        member = False
    return {'team': team, 'target': user, 'member': member}


def prepare_account_action(client, action, login):
    kind = action['type']
    if kind == 'create_ssh_key':
        return {'keys': [item['id'] for item in keys_of(client)]}
    if kind == 'delete_ssh_key':
        found = next((item for item in keys_of(client) if item['id'] == action['id']), None)
        if found is None:
            raise BoundaryError('SSH_KEY_NOT_FOUND', 404)
        return found
    if kind == 'delete_access_token':
        found = next((item for item in tokens_of(client, login) if item['id'] == action['id']), None)
        if found is None:
            raise BoundaryError('TOKEN_NOT_FOUND', 404)
        return found
    if kind == 'update_profile':
        data, _ = call(client, 'user')
        current = profile_view(data)
        return {field: current.get(field, '') for field in action['settings']}
    if kind == 'set_team_membership':
        snapshot = membership_snapshot(client, action)
        if snapshot['member'] is action['member']:
            raise BoundaryError('TEAM_MEMBERSHIP_UNCHANGED', 409)
        return snapshot
    if kind == 'create_organization':
        data, _ = call(client, 'user/orgs', query={'limit': 50, 'page': 1})
        if not isinstance(data, list) or len(data) > 50:
            raise GiteaError('INVALID_ORGANIZATION')
        names = [org_view(item)['name'].casefold() for item in data]
        if action['name'].casefold() in names:
            raise BoundaryError('ORGANIZATION_EXISTS', 409)
        return {'organizations': names}
    return {}


def perform_account_action(client, action, expected, login):
    kind = action['type']
    if kind == 'create_ssh_key':
        return create_ssh_key(client, action, expected)
    if kind == 'delete_ssh_key':
        return delete_ssh_key(client, action, expected)
    if kind == 'delete_access_token':
        return delete_access_token(client, action, expected, login)
    if kind == 'mark_notifications_read':
        return mark_notifications_read(client, action)
    if kind == 'update_profile':
        return update_profile(client, action, expected)
    if kind == 'set_team_membership':
        return set_team_membership(client, action, expected)
    if kind == 'create_organization':
        return create_organization(client, action, expected)
    return call_account_api(client, action)


def set_team_membership(client, action, expected):
    if membership_snapshot(client, action) != expected:
        raise BoundaryError('TEAM_MEMBERSHIP_CHANGED', 409)
    team, user = expected['team'], expected['target']
    path = f"teams/{team['id']}/members/{user['login']}"
    try:
        call(client, path, method='PUT' if action['member'] else 'DELETE')
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422, 429):
            raise BoundaryError('ACCOUNT_REJECTED', exc.status) from None
    else:
        try:
            snapshot = membership_snapshot(client, action)
        except GiteaError:
            pass
        else:
            if snapshot == {**expected, 'member': action['member']}:
                return account_result(action, 'succeeded', '已更新并核实团队成员。',
                                      team=team, team_member=user, member=action['member'])
    return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED', '暂时无法核实团队成员状态。')


def create_ssh_key(client, action, expected):
    if [item['id'] for item in keys_of(client)] != expected['keys']:
        raise BoundaryError('ACCOUNT_CREATE_UNVERIFIED', 409)
    try:
        data, _ = call(client, 'user/keys', method='POST',
                       payload={'title': action['title'], 'key': action['key']})
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422, 429):
            raise BoundaryError('ACCOUNT_REJECTED', exc.status) from None
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
    try:
        created = key_view(data)
        found = next((item for item in keys_of(client) if item['id'] == created['id']), None)
        if found is None or found['title'] != action['title']:
            raise GiteaError('INVALID_SSH_KEY')
    except (GiteaError, KeyError, TypeError):
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
    return account_result(action, 'succeeded', '已添加并核实 SSH 密钥。', ssh_key=found)


def delete_ssh_key(client, action, expected):
    found = next((item for item in keys_of(client) if item['id'] == action['id']), None)
    if found is None:
        raise BoundaryError('SSH_KEY_NOT_FOUND', 404)
    if found != expected:
        raise BoundaryError('ACCOUNT_CREATE_UNVERIFIED', 409)
    try:
        call(client, 'user/keys/' + str(action['id']), method='DELETE')
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422):
            raise BoundaryError('ACCOUNT_REJECTED', exc.status) from None
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
    remaining = [item['id'] for item in keys_of(client)]
    if action['id'] in remaining:
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
    return account_result(action, 'succeeded', '已删除并核实 SSH 密钥。', ssh_key=expected)


def delete_access_token(client, action, expected, login):
    found = next((item for item in tokens_of(client, login) if item['id'] == action['id']), None)
    if found is None:
        raise BoundaryError('TOKEN_NOT_FOUND', 404)
    if found != expected:
        raise BoundaryError('ACCOUNT_CREATE_UNVERIFIED', 409)
    try:
        call(client, f"users/{segment(login)}/tokens/{action['id']}", method='DELETE')
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422):
            raise BoundaryError('ACCOUNT_REJECTED', exc.status) from None
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
    remaining = [item['id'] for item in tokens_of(client, login)]
    if action['id'] in remaining:
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
    return account_result(action, 'succeeded', '已删除并核实访问令牌。', access_token=expected)


def mark_notifications_read(client, action):
    if 'id' in action:
        try:
            call(client, 'notifications/threads/' + str(action['id']), method='PATCH')
        except GiteaError as exc:
            if exc.status == 404:
                raise BoundaryError('NOTIFICATION_NOT_FOUND', 404) from None
            if exc.status in (400, 401, 403, 409, 422, 429):
                raise BoundaryError('ACCOUNT_REJECTED', exc.status) from None
            return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                              ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
        data, _ = call(client, 'notifications', query={'all': 'true', 'limit': 50, 'page': 1})
        if not isinstance(data, list) or len(data) > 50:
            raise GiteaError('INVALID_NOTIFICATION')
        found = next((item for item in data if isinstance(item, dict) and item.get('id') == action['id']), None)
        if found is not None and notification_view(found)['unread'] is True:
            return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                              ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
        return account_result(action, 'succeeded', '已把这条通知标记为已读。', notification_id=action['id'])
    stamp = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    try:
        call(client, 'notifications', query={'last_read_at': stamp}, method='PUT')
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422, 429):
            raise BoundaryError('ACCOUNT_REJECTED', exc.status) from None
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
    data, _ = call(client, 'notifications', query={'all': 'false', 'limit': 50, 'page': 1})
    if not isinstance(data, list) or len(data) > 50:
        raise GiteaError('INVALID_NOTIFICATION')
    if any(isinstance(item, dict) and item.get('unread') is True for item in data):
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
    return account_result(action, 'succeeded', '已把全部通知标记为已读。')


def update_profile(client, action, expected):
    data, _ = call(client, 'user')
    current = profile_view(data)
    if {field: current.get(field, '') for field in action['settings']} != expected:
        raise BoundaryError('ACCOUNT_CREATE_UNVERIFIED', 409)
    settings = {field: action['settings'][field] for field in action['settings']
                if current.get(field, '') != action['settings'][field]}
    if not settings:
        return account_result(action, 'succeeded', '资料没有变化。', profile=current)
    try:
        data, _ = call(client, 'user', method='PATCH', payload=settings)
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422, 429):
            raise BoundaryError('ACCOUNT_REJECTED', exc.status) from None
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
    try:
        after, _ = call(client, 'user')
        profile = profile_view(after)
        if any(profile.get(field, '') != value for field, value in settings.items()):
            raise GiteaError('INVALID_PROFILE')
    except (GiteaError, KeyError, TypeError):
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
    return account_result(action, 'succeeded', '已更新并核实账号资料。', profile=profile)


def create_organization(client, action, expected):
    data, _ = call(client, 'user/orgs', query={'limit': 50, 'page': 1})
    if not isinstance(data, list) or len(data) > 50:
        raise GiteaError('INVALID_ORGANIZATION')
    names = [org_view(item)['name'].casefold() for item in data]
    if names != expected['organizations']:
        raise BoundaryError('ACCOUNT_CREATE_UNVERIFIED', 409)
    payload = {'username': action['name'], 'visibility': 'private'}
    for field in ('full_name', 'description'):
        if field in action:
            payload[field] = action[field]
    try:
        data, _ = call(client, 'orgs', method='POST', payload=payload)
    except GiteaError as exc:
        if exc.status == 409 or exc.status == 422:
            raise BoundaryError('ORGANIZATION_EXISTS', 409) from None
        if exc.status in (400, 401, 403, 404, 429):
            raise BoundaryError('ACCOUNT_REJECTED', exc.status) from None
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
    try:
        created = org_view(data)
        if created['name'].casefold() != action['name'].casefold():
            raise GiteaError('INVALID_ORGANIZATION')
        after, _ = call(client, 'user/orgs', query={'limit': 50, 'page': 1})
        if not isinstance(after, list) or action['name'].casefold() not in [
                org_view(item)['name'].casefold() for item in after]:
            raise GiteaError('INVALID_ORGANIZATION')
    except (GiteaError, KeyError, TypeError):
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'])
    return account_result(action, 'succeeded', '已创建并核实组织。', organization=created)


def call_account_api(client, action):
    method, path = action['method'], action['path']
    query = action.get('query')
    body = action.get('body')
    try:
        client.api_json(method, '/' + path, query=query, payload=body)
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422, 429):
            raise BoundaryError('ACCOUNT_REJECTED', exc.status) from None
        return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                          ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'],
                          api={'method': method, 'path': path})
    try:
        found, _ = client.api_json('GET', '/' + path, query=query)
        detail = bounded(found)
    except GiteaError as exc:
        if method != 'DELETE' or exc.status != 404:
            return unverified(action, 'ACCOUNT_CREATE_UNVERIFIED',
                              ACCOUNT_ERROR_SUMMARIES['ACCOUNT_CREATE_UNVERIFIED'],
                              api={'method': method, 'path': path})
        detail = 'gone'
    return account_result(action, 'succeeded', 'Gitea 已受理账号接口请求，已返回当前可观察的状态。',
                          api={'method': method, 'path': path, 'detail': detail})
