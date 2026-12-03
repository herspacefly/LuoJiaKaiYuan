"""Issues, pull requests, releases and bounded repository API operations.

Every write is prepared from a recorded snapshot, confirmed by the account and
re-read before it is applied. Results that cannot be verified are reported as
``unknown`` instead of being retried.
"""

import json
import re

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, repository_segment, segment

from .ci_workflows import read_ci_runs, workflow_run_id
from .gitea import MAX_REPOSITORY_RESPONSE, SHA, repo_path, valid_ref
from .git_operations import git_text

MAX_TITLE = 200
MAX_BODY = 8000
MAX_ISSUE_BODY = 4000
MAX_COMMENT_VIEW = 1000
MAX_SUMMARY_ITEMS = 20
MAX_API_RECEIPT = 12000
API_METHODS = ('POST', 'PATCH', 'PUT', 'DELETE')
ISSUE_STATES = ('open', 'closed')
LIST_STATES = ('open', 'closed', 'all')
REVIEW_EVENTS = {'approve': 'APPROVED', 'request_changes': 'REQUEST_CHANGES', 'comment': 'COMMENT'}
REVIEW_STATES = ('APPROVED', 'REQUEST_CHANGES', 'COMMENT', 'PENDING')
DENIED_API_ROOTS = ('contents', 'git')

COLLAB_READ_FIELDS = {
    'list_issues': {'repository'},
    'get_issue': {'repository', 'number'},
    'list_pull_requests': {'repository'},
    'get_pull_request': {'repository', 'number'},
    'list_releases': {'repository'},
    'list_labels': {'repository'},
    'list_ci_runs': {'repository'},
    'get_ci_run': {'repository', 'run_id'},
    'read_api': {'repository', 'path'},
}
COLLAB_WRITE_FIELDS = {
    'create_issue': {'repository', 'title'},
    'comment_issue': {'repository', 'number', 'body'},
    'update_issue': {'repository', 'number', 'state'},
    'comment_pull_request': {'repository', 'number', 'body'},
    'review_pull_request': {'repository', 'number', 'event'},
    'update_pull_request': {'repository', 'number', 'state'},
    'create_release': {'repository', 'tag', 'title'},
    'fork_repository': {'repository'},
    'delete_repository': {'repository'},
    'star_repository': {'repository'},
    'unstar_repository': {'repository'},
    'call_api': {'repository', 'method', 'path'},
}
COLLAB_ACTION_FIELDS = {**COLLAB_READ_FIELDS, **COLLAB_WRITE_FIELDS}
COLLAB_OPTIONAL = {
    'list_issues': {'state', 'page'},
    'list_pull_requests': {'state', 'page'},
    'list_ci_runs': {'page'},
    'create_issue': {'body', 'labels'},
    'update_issue': {'labels'},
    'review_pull_request': {'body'},
    'create_release': {'body', 'draft'},
    'read_api': {'query'},
    'call_api': {'query', 'body'},
}
COLLAB_MUTATIONS = set(COLLAB_WRITE_FIELDS)
COLLAB_ADMIN_ONLY = {'fork_repository', 'delete_repository', 'call_api'}
COLLAB_PULL_ACCESS = {'fork_repository', 'star_repository', 'unstar_repository',
                      'comment_issue', 'comment_pull_request', 'update_issue', 'update_pull_request',
                      'create_issue', 'review_pull_request'}
COLLAB_ACTION_NAMES = {
    'list_issues': '议题列表', 'get_issue': '读取议题', 'create_issue': '创建议题',
    'comment_issue': '评论议题', 'update_issue': '更新议题',
    'list_pull_requests': '合并请求列表', 'get_pull_request': '读取合并请求',
    'comment_pull_request': '评论合并请求', 'review_pull_request': '评审合并请求',
    'update_pull_request': '关闭或重开合并请求',
    'list_releases': '发布列表', 'create_release': '创建发布',
    'list_labels': '标签列表', 'fork_repository': '派生仓库', 'delete_repository': '删除仓库',
    'list_ci_runs': '工作流运行记录', 'get_ci_run': '查看工作流运行',
    'star_repository': '加星标', 'unstar_repository': '取消星标',
    'read_api': '读取仓库接口', 'call_api': '调用仓库接口',
}
COLLAB_GUIDE = {
    'list_issues': '{repository, state?, page?}。列出仓库议题，state 为 open（默认）或 closed。',
    'get_issue': '{repository, number}。读取议题正文和最近评论。编号来自议题列表或链接。',
    'create_issue': '{repository, title, body?, labels?}。labels 是仓库已有的标签名数组。',
    'comment_issue': '{repository, number, body}。在议题下追加一条评论。',
    'update_issue': '{repository, number, state, labels?}。state 为 open 或 closed，用于关闭或重开；'
                    'labels 会整体替换现有标签。',
    'list_pull_requests': '{repository, state?, page?}。列出合并请求。',
    'get_pull_request': '{repository, number}。读取合并请求状态、分支和最近评审。',
    'comment_pull_request': '{repository, number, body}。在合并请求的讨论里追加评论。',
    'review_pull_request': '{repository, number, event, body?}。event 为 approve、request_changes 或 comment；'
                           '不能评审自己发起的合并请求。',
    'update_pull_request': '{repository, number, state}。state 为 closed 或 open，用于关闭或重开。',
    'list_releases': '{repository}。列出最近发布。',
    'create_release': '{repository, tag, title, body?, draft?}。标签必须已在仓库中存在。',
    'list_labels': '{repository}。列出标签名称，创建议题前可先查询。',
    'list_ci_runs': '{repository, page?}。读取近期仓库 Actions 运行的状态和链接。',
    'get_ci_run': '{repository, run_id}。读取指定运行。run_id 取自运行列表中的 id 或派发回执。',
    'fork_repository': '{repository}。把仓库派生到当前账号下。',
    'delete_repository': '{repository}。永久删除整个仓库；只在用户明确要求删除时提出。',
    'star_repository': '{repository}。把仓库加为当前账号的星标。',
    'unstar_repository': '{repository}。取消当前账号对仓库的星标。',
    'read_api': '{repository, path, query?}。只读调用仓库内其他接口，path 形如 issues 或 releases；'
                '不能读取 contents 和 git 路径（文件内容用 read_repository）。',
    'call_api': '{repository, method, path, body?, query?}。调用仓库内其他写接口，method 为 POST、PATCH、'
                'PUT 或 DELETE，path 用一个接口分支名，例如 labels 或 milestones。需要一次确认。',
}
COLLAB_ERROR_SUMMARIES = {
    'ISSUE_IS_PULL_REQUEST': '这个编号是合并请求，请按合并请求处理。',
    'ISSUE_STATE_UNCHANGED': '议题已经是这个状态。',
    'ISSUE_CHANGED': '议题在确认后又有变化，请重新读取后再操作。',
    'ISSUE_LABEL_UNKNOWN': '仓库里没有这些标签，请先查询标签列表。',
    'PULL_REQUEST_CLOSED': '这个合并请求已关闭。',
    'PULL_REQUEST_STATE_UNCHANGED': '合并请求已经是这个状态。',
    'PULL_REQUEST_CHANGED': '合并请求在确认后又有更新，请重新读取后再操作。',
    'RELEASE_TAG_EXISTS': '这个标签已经有发布了。',
    'RELEASE_REJECTED': '平台拒绝了发布请求，请核对标签和仓库权限。',
    'REVIEW_REJECTED': '平台拒绝了这次评审，通常是文中的合并请求由自己发起，或当前账号没有评审权限。',
    'FORK_REJECTED': '平台拒绝了派生请求，请核对账号权限或同名仓库。',
    'DELETE_REJECTED': '平台拒绝了删除请求，请核对仓库管理员权限。',
    'API_PATH_INVALID': '只能调用仓库内的相对接口路径，例如 issues 或 issues/3/comments。',
    'API_REJECTED': '平台拒绝了这次接口调用，请核对方法、路径、请求体和权限。',
    'API_CREATE_UNVERIFIED': '暂时无法核实这次接口调用的结果，请先读取目标状态再决定是否重试。',
    'FORK_UNVERIFIED': '暂时无法核实派生结果，请先查看当前账号下的仓库。',
    'DELETE_UNVERIFIED': '暂时无法核实仓库是否已删除，请先查询仓库状态。',
    'STAR_EXISTS': '这个仓库已经在星标里。',
    'STAR_MISSING': '这个仓库还没有加星标。',
    'STAR_REJECTED': '平台拒绝了星标操作，请核对仓库访问权限。',
    'STAR_UNVERIFIED': '暂时无法核实星标状态，请先查询星标仓库。',
}
SEGMENT = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}\Z')


def issue_number(value):
    if type(value) is not int or not 0 < value < 2**63:
        raise ValueError('invalid issue number')
    return value


def label_text(value):
    if (not isinstance(value, str) or not 0 < len(value.encode()) <= 100
            or not value.isprintable() or value != value.strip()):
        raise ValueError('invalid label')
    return value


def api_segments(value):
    if not isinstance(value, str) or not 0 < len(value) <= 200:
        raise BoundaryError('API_PATH_INVALID', 422)
    parts = value.split('/')
    if not 1 <= len(parts) <= 5 or any(not SEGMENT.fullmatch(part) for part in parts):
        raise BoundaryError('API_PATH_INVALID', 422)
    if parts[0].casefold() in DENIED_API_ROOTS:
        raise BoundaryError('API_PATH_INVALID', 422)
    return parts


def write_api_path(value):
    parts = api_segments(value)
    if parts[0].casefold() == 'branch_protections':
        raise BoundaryError('MERGE_GATE_UNAVAILABLE', 409)
    if parts[0].lower() == 'pulls' and 'merge' in (part.lower() for part in parts[1:]):
        raise BoundaryError('MERGE_GATE_UNAVAILABLE', 409)
    return '/'.join(parts)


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
        text = json.dumps(value, allow_nan=False, ensure_ascii=False)
    except (TypeError, ValueError, RecursionError):
        return False
    return len(text.encode()) <= 8 * 1024


def validate_collab_action(action):
    kind = action['type']
    try:
        required = COLLAB_ACTION_FIELDS[kind]
        actual = set(action) - {'type'}
        if not required <= actual <= required | COLLAB_OPTIONAL.get(kind, set()):
            raise ValueError()
        if 'number' in action:
            issue_number(action['number'])
        if 'run_id' in action and not workflow_run_id(action['run_id']):
            raise ValueError()
        states = LIST_STATES if kind in ('list_issues', 'list_pull_requests') else ISSUE_STATES
        if 'state' in action and action['state'] not in states:
            raise ValueError()
        if 'event' in action and action['event'] not in REVIEW_EVENTS:
            raise ValueError()
        if 'title' in action and not git_text(action['title'], MAX_TITLE, multiline=False):
            raise ValueError()
        if 'body' in action and not isinstance(action['body'], dict):
            if not git_text(action['body'], MAX_BODY):
                raise ValueError()
        if 'labels' in action:
            names = action['labels']
            if not isinstance(names, list) or not 1 <= len(names) <= 10 or len(set(names)) != len(names):
                raise ValueError()
            for name in names:
                label_text(name)
        if 'page' in action and (type(action['page']) is not int or not 1 <= action['page'] <= 1000):
            raise ValueError()
        if kind == 'create_release':
            if not valid_ref(action['tag']):
                raise ValueError()
            if 'draft' in action and type(action['draft']) is not bool:
                raise ValueError()
        if kind in ('read_api', 'call_api'):
            api_segments(action['path'])
            if 'query' in action and not valid_query(action['query']):
                raise ValueError()
            if kind == 'call_api' and (action['method'] not in API_METHODS
                                      or 'body' in action and not valid_body(action['body'])):
                raise ValueError()
    except (KeyError, TypeError, ValueError, UnicodeError):
        raise BoundaryError('MODEL_INVALID_RESPONSE', 502) from None


def call(client, repo, suffix, *, query=None, payload=None, method='GET', limit=MAX_REPOSITORY_RESPONSE):
    return client.api_json(method, repo_path(repo) + suffix, query=query, payload=payload, limit=limit)


def bounded(value, limit=MAX_API_RECEIPT):
    try:
        text = json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError, RecursionError):
        return 'unavailable'
    return text if len(text) <= limit else text[:limit] + '…'


def collab_result(action, status, summary, **detail):
    return {'type': action['type'], 'status': status, 'summary': summary, **detail}


def unverified(repo, action, code, summary, **detail):
    return collab_result(action, 'unknown', summary, repository=repo, code=code, **detail)


def label_view(raw):
    if not isinstance(raw, dict):
        raise GiteaError('INVALID_LABEL')
    identifier, name = raw.get('id'), raw.get('name')
    if type(identifier) is not int or identifier <= 0 or not isinstance(name, str) or not name:
        raise GiteaError('INVALID_LABEL')
    color = raw.get('color') if isinstance(raw.get('color'), str) else ''
    return {'id': identifier, 'name': name[:100],
            'color': '#' + color.strip('#') if re.fullmatch(r'#?[0-9a-fA-F]{6}', color) else ''}


def issue_view(raw):
    if not isinstance(raw, dict):
        raise GiteaError('INVALID_ISSUE')
    number, title, state = raw.get('number'), raw.get('title'), raw.get('state')
    if type(number) is not int or number <= 0 or state not in ISSUE_STATES or not isinstance(title, str):
        raise GiteaError('INVALID_ISSUE')
    labels = []
    for item in raw.get('labels') or []:
        if isinstance(item, dict) and isinstance(item.get('name'), str) and item['name']:
            labels.append(item['name'][:100])
    user = raw.get('user') if isinstance(raw.get('user'), dict) else {}
    comments = raw.get('comments')
    body = raw.get('body') if isinstance(raw.get('body'), str) else ''
    return {'number': number, 'title': title[:MAX_TITLE], 'state': state, 'labels': labels[:10],
            'author': user.get('login') if isinstance(user.get('login'), str) else None,
            'comments': comments if type(comments) is int and comments >= 0 else 0,
            'body': body[:MAX_ISSUE_BODY], 'is_pull': isinstance(raw.get('pull_request'), dict)}


def comment_view(raw):
    if not isinstance(raw, dict):
        raise GiteaError('INVALID_COMMENT')
    identifier, body = raw.get('id'), raw.get('body')
    if type(identifier) is not int or identifier <= 0 or not isinstance(body, str):
        raise GiteaError('INVALID_COMMENT')
    user = raw.get('user') if isinstance(raw.get('user'), dict) else {}
    return {'id': identifier, 'author': user.get('login') if isinstance(user.get('login'), str) else None,
            'body': body[:MAX_COMMENT_VIEW]}


def pull_view(raw):
    if not isinstance(raw, dict):
        raise GiteaError('INVALID_PULL_REQUEST')
    number, title, state = raw.get('number'), raw.get('title'), raw.get('state')
    head, base = raw.get('head'), raw.get('base')
    if (type(number) is not int or number <= 0 or state not in ISSUE_STATES or not isinstance(title, str)
            or not isinstance(head, dict) or not isinstance(base, dict)
            or not isinstance(head.get('ref'), str) or not isinstance(base.get('ref'), str)
            or not isinstance(head.get('sha'), str) or not SHA.fullmatch(head['sha'])
            or not isinstance(base.get('sha'), str) or not SHA.fullmatch(base['sha'])):
        raise GiteaError('INVALID_PULL_REQUEST')
    user = raw.get('user') if isinstance(raw.get('user'), dict) else {}
    return {'number': number, 'title': title[:MAX_TITLE], 'state': state,
            'merged': raw.get('merged') is True, 'draft': raw.get('draft') is True,
            'head': head['ref'][:200], 'base': base['ref'][:200],
            'head_sha': head['sha'], 'base_sha': base['sha'],
            'author': user.get('login') if isinstance(user.get('login'), str) else None}


def release_view(raw):
    if not isinstance(raw, dict):
        raise GiteaError('INVALID_RELEASE')
    tag = raw.get('tag_name')
    if not isinstance(tag, str) or not tag or len(tag) > 200:
        raise GiteaError('INVALID_RELEASE')
    name = raw.get('name') if isinstance(raw.get('name'), str) else ''
    body = raw.get('body') if isinstance(raw.get('body'), str) else ''
    created = raw.get('created_at') if isinstance(raw.get('created_at'), str) else ''
    return {'tag': tag, 'name': name[:MAX_TITLE], 'body': body[:MAX_ISSUE_BODY],
            'draft': raw.get('draft') is True, 'prerelease': raw.get('prerelease') is True,
            'created_at': created[:32]}


def review_view(raw):
    if not isinstance(raw, dict):
        raise GiteaError('INVALID_REVIEW')
    identifier, state = raw.get('id'), raw.get('state')
    if type(identifier) is not int or identifier <= 0 or state not in REVIEW_STATES:
        raise GiteaError('INVALID_REVIEW')
    user = raw.get('user') if isinstance(raw.get('user'), dict) else {}
    body = raw.get('body') if isinstance(raw.get('body'), str) else ''
    return {'id': identifier, 'state': state, 'author': user.get('login') if isinstance(user.get('login'), str) else None,
            'body': body[:MAX_COMMENT_VIEW]}


def issue_page(client, repo, action):
    state = action.get('state', 'open')
    page = action.get('page', 1)
    data, headers = call(client, repo, '/issues', query={
        'state': state, 'type': 'issues', 'sort': 'recentupdate', 'limit': MAX_SUMMARY_ITEMS, 'page': page})
    if not isinstance(data, list) or len(data) > MAX_SUMMARY_ITEMS:
        raise GiteaError('INVALID_ISSUE_LIST')
    issues = []
    for item in data:
        view = issue_view(item)
        if not view['is_pull']:
            view.pop('is_pull')
            view.pop('body')
            issues.append(view)
    more = 'rel="next"' in headers.get('link', '') or len(issues) == MAX_SUMMARY_ITEMS
    return issues, more


def current_issue(client, repo, number):
    data, _ = call(client, repo, f'/issues/{number}')
    return issue_view(data)


def current_pull(client, repo, number):
    data, _ = call(client, repo, f'/pulls/{number}')
    return pull_view(data)


def release_by_tag(client, repo, tag):
    data, _ = call(client, repo, '/releases', query={'limit': 50, 'page': 1})
    if not isinstance(data, list) or len(data) > 50:
        raise GiteaError('INVALID_RELEASE_LIST')
    for item in data:
        view = release_view(item)
        if view['tag'] == tag:
            return view
    return None


def resolve_labels(client, repo, names):
    if not names:
        return []
    data, _ = call(client, repo, '/labels', query={'limit': 50, 'page': 1})
    if not isinstance(data, list) or len(data) > 50:
        raise GiteaError('INVALID_LABEL_LIST')
    table = {}
    for item in data:
        view = label_view(item)
        table.setdefault(view['name'].casefold(), view)
    resolved = []
    for name in names:
        found = table.get(name.casefold())
        if found is None:
            raise BoundaryError('ISSUE_LABEL_UNKNOWN', 409)
        resolved.append({'id': found['id'], 'name': found['name']})
    return resolved


def read_collab_action(client, repo, action):
    kind = action['type']
    if kind in ('list_ci_runs', 'get_ci_run'):
        summary, result = read_ci_runs(client, repo, action)
        return collab_result(action, 'succeeded', summary, repository=repo, **result)
    if kind == 'list_issues':
        issues, more = issue_page(client, repo, action)
        return collab_result(action, 'succeeded', f'找到 {len(issues)} 个议题。', repository=repo,
                             issues=issues, state=action.get('state', 'open'), page=action.get('page', 1), more=more)
    if kind == 'get_issue':
        issue = current_issue(client, repo, action['number'])
        if issue['is_pull']:
            raise BoundaryError('ISSUE_IS_PULL_REQUEST', 422)
        data, _ = call(client, repo, f"/issues/{action['number']}/comments",
                       query={'limit': 10, 'page': 1})
        if not isinstance(data, list) or len(data) > 10:
            raise GiteaError('INVALID_COMMENT_LIST')
        comments = [comment_view(item) for item in data][-5:]
        issue.pop('is_pull')
        return collab_result(action, 'succeeded', f"已读取议题 #{issue['number']} 和 {len(comments)} 条评论。",
                             repository=repo, issue=issue, comments=comments)
    if kind == 'list_pull_requests':
        state = action.get('state', 'open')
        page = action.get('page', 1)
        data, headers = call(client, repo, '/pulls', query={
            'state': state, 'sort': 'recentupdate', 'limit': MAX_SUMMARY_ITEMS, 'page': page})
        if not isinstance(data, list) or len(data) > MAX_SUMMARY_ITEMS:
            raise GiteaError('INVALID_PULL_LIST')
        pulls = [pull_view(item) for item in data]
        more = 'rel="next"' in headers.get('link', '') or len(pulls) == MAX_SUMMARY_ITEMS
        return collab_result(action, 'succeeded', f'找到 {len(pulls)} 个合并请求。', repository=repo,
                             pull_requests=pulls, state=state, page=page, more=more)
    if kind == 'get_pull_request':
        pull = current_pull(client, repo, action['number'])
        data, _ = call(client, repo, f"/pulls/{action['number']}/reviews", query={'limit': 20, 'page': 1})
        if not isinstance(data, list) or len(data) > 20:
            raise GiteaError('INVALID_REVIEW_LIST')
        reviews = [review_view(item) for item in data][-5:]
        return collab_result(action, 'succeeded',
                             f"已读取合并请求 #{pull['number']} 和 {len(reviews)} 条评审。",
                             repository=repo, pull_request=pull, reviews=reviews)
    if kind == 'list_releases':
        data, _ = call(client, repo, '/releases', query={'limit': MAX_SUMMARY_ITEMS, 'page': 1})
        if not isinstance(data, list) or len(data) > MAX_SUMMARY_ITEMS:
            raise GiteaError('INVALID_RELEASE_LIST')
        releases = [release_view(item) for item in data]
        for item in releases:
            item.pop('body')
        return collab_result(action, 'succeeded', f'找到 {len(releases)} 个发布。', repository=repo,
                             releases=releases)
    if kind == 'list_labels':
        data, _ = call(client, repo, '/labels', query={'limit': 50, 'page': 1})
        if not isinstance(data, list) or len(data) > 50:
            raise GiteaError('INVALID_LABEL_LIST')
        labels = [label_view(item) for item in data]
        return collab_result(action, 'succeeded', f'找到 {len(labels)} 个标签。', repository=repo, labels=labels)
    data, _ = call(client, repo, '/' + action['path'], query=action.get('query'))
    return collab_result(action, 'succeeded', f"已读取仓库接口 {action['path']}。", repository=repo,
                         api={'method': 'GET', 'path': action['path'], 'detail': bounded(data)})


def prepare_collab_action(client, repo, action):
    kind = action['type']
    if kind == 'call_api':
        write_api_path(action['path'])
    if kind == 'delete_repository':
        info = client.repository(repo['owner'], repo['name'])
        if client.allowed_repo(info, write=True) != repo:
            raise BoundaryError('NOT_FOUND', 404)
        permissions = info.get('permissions') if isinstance(info.get('permissions'), dict) else {}
        if permissions.get('admin') is not True:
            raise BoundaryError('REPOSITORY_ADMIN_REQUIRED', 403)
        if type(info.get('archived')) is not bool or type(info.get('mirror')) is not bool:
            raise GiteaError('INVALID_REPOSITORY')
        return {'owner': repo['owner'], 'name': repo['name'], 'private': repo['private'],
                'archived': info['archived'], 'mirror': info['mirror']}
    if kind == 'fork_repository':
        return {'owner': repo['owner'], 'name': repo['name']}
    if kind in ('star_repository', 'unstar_repository'):
        starred = is_starred(client, repo)
        if kind == 'star_repository' and starred:
            raise BoundaryError('STAR_EXISTS', 409)
        if kind == 'unstar_repository' and not starred:
            raise BoundaryError('STAR_MISSING', 409)
        return {'owner': repo['owner'], 'name': repo['name'], 'starred': starred}
    if kind == 'create_issue':
        return {'labels': resolve_labels(client, repo, action.get('labels', []))}
    if kind == 'create_release':
        if release_by_tag(client, repo, action['tag']) is not None:
            raise BoundaryError('RELEASE_TAG_EXISTS', 409)
        return {'tag': action['tag']}
    if kind in ('comment_issue', 'comment_pull_request'):
        issue = current_issue(client, repo, action['number'])
        if kind == 'comment_issue' and issue['is_pull']:
            raise BoundaryError('ISSUE_IS_PULL_REQUEST', 422)
        if kind == 'comment_pull_request' and not issue['is_pull']:
            raise BoundaryError('ISSUE_IS_PULL_REQUEST', 422)
        return {'number': issue['number'], 'state': issue['state'], 'comments': issue['comments']}
    if kind == 'update_issue':
        issue = current_issue(client, repo, action['number'])
        if issue['is_pull']:
            raise BoundaryError('ISSUE_IS_PULL_REQUEST', 422)
        expected = {'number': issue['number'], 'state': issue['state'], 'comments': issue['comments']}
        if 'labels' in action:
            expected['labels'] = resolve_labels(client, repo, action['labels'])
            if sorted(issue['labels']) == sorted(item['name'] for item in expected['labels']) \
                    and action['state'] == issue['state']:
                raise BoundaryError('ISSUE_STATE_UNCHANGED', 409)
        elif action['state'] == issue['state']:
            raise BoundaryError('ISSUE_STATE_UNCHANGED', 409)
        return expected
    if kind in ('update_pull_request', 'review_pull_request'):
        pull = current_pull(client, repo, action['number'])
        if pull['merged'] or (kind == 'review_pull_request' and pull['state'] != 'open'):
            raise BoundaryError('PULL_REQUEST_CLOSED', 409)
        if kind == 'update_pull_request' and action['state'] == pull['state']:
            raise BoundaryError('PULL_REQUEST_STATE_UNCHANGED', 409)
        return {'number': pull['number'], 'state': pull['state'], 'head_sha': pull['head_sha']}
    return {}


def perform_collab_action(client, repo, action, expected, *, login=None):
    kind = action['type']
    if kind == 'delete_repository':
        return delete_repository(client, repo, action, expected)
    if kind == 'fork_repository':
        return fork_repository(client, repo, action, login)
    if kind in ('star_repository', 'unstar_repository'):
        return set_star(client, repo, action, expected)
    if kind == 'create_issue':
        return create_issue(client, repo, action, expected)
    if kind in ('comment_issue', 'comment_pull_request'):
        return comment_target(client, repo, action, expected)
    if kind == 'update_issue':
        return update_issue(client, repo, action, expected)
    if kind == 'update_pull_request':
        return update_pull_request(client, repo, action, expected)
    if kind == 'review_pull_request':
        return review_pull_request(client, repo, action, expected)
    if kind == 'create_release':
        return create_release(client, repo, action, expected)
    return call_api(client, repo, action)


def delete_repository(client, repo, action, expected):
    current = prepare_collab_action(client, repo, action)
    if current != expected:
        raise BoundaryError('REPOSITORY_APPROVAL_STALE', 409)
    target = f"{repo['owner']}/{repo['name']}"
    try:
        client.api_json('DELETE', repo_path(repo))
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422):
            raise BoundaryError('DELETE_REJECTED', exc.status) from None
        return unverified(repo, action, 'DELETE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['DELETE_UNVERIFIED'], target=target)
    try:
        client.repository(repo['owner'], repo['name'])
    except GiteaError as exc:
        if exc.status == 404:
            return collab_result(action, 'succeeded', '已删除并核实该仓库无法再访问。', target=target)
    return unverified(repo, action, 'DELETE_UNVERIFIED',
                      COLLAB_ERROR_SUMMARIES['DELETE_UNVERIFIED'], target=target)


def fork_repository(client, repo, action, login):
    try:
        data, _ = client.api_json('POST', repo_path(repo) + '/forks', payload={})
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422, 429):
            raise BoundaryError('FORK_REJECTED', exc.status) from None
        return unverified(repo, action, 'FORK_UNVERIFIED', COLLAB_ERROR_SUMMARIES['FORK_UNVERIFIED'])
    try:
        fork = client.repo_info(data)
        parent = data.get('parent') if isinstance(data, dict) else None
        if (data.get('fork') is not True or not isinstance(parent, dict) or parent.get('id') != repo['id']
                or login is None or fork['owner'].casefold() != login.casefold()):
            raise GiteaError('INVALID_FORK')
        found, _ = client.api_json('GET', '/repositories/' + str(fork['id']))
        if client.repo_info(found) != fork:
            raise GiteaError('INVALID_FORK')
    except (GiteaError, KeyError, TypeError):
        return unverified(repo, action, 'FORK_UNVERIFIED', COLLAB_ERROR_SUMMARIES['FORK_UNVERIFIED'])
    return collab_result(action, 'succeeded', '已派生仓库并核实。', repository=repo, fork=fork)


def star_path(repo):
    return '/user/starred/' + segment(repo['owner']) + '/' + repository_segment(repo['name'])


def is_starred(client, repo):
    try:
        client.api_json('GET', star_path(repo))
    except GiteaError as exc:
        if exc.status == 404:
            return False
        raise
    return True


def set_star(client, repo, action, expected):
    if is_starred(client, repo) != expected['starred']:
        raise BoundaryError('REPOSITORY_APPROVAL_STALE', 409)
    method = 'PUT' if action['type'] == 'star_repository' else 'DELETE'
    try:
        client.api_json(method, star_path(repo))
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422, 429):
            raise BoundaryError('STAR_REJECTED', exc.status) from None
        return unverified(repo, action, 'STAR_UNVERIFIED', COLLAB_ERROR_SUMMARIES['STAR_UNVERIFIED'])
    if is_starred(client, repo) != (action['type'] == 'star_repository'):
        return unverified(repo, action, 'STAR_UNVERIFIED', COLLAB_ERROR_SUMMARIES['STAR_UNVERIFIED'])
    summary = '已加为星标并核实。' if action['type'] == 'star_repository' else '已取消星标并核实。'
    return collab_result(action, 'succeeded', summary, repository=repo)


def create_issue(client, repo, action, expected):
    labels = resolve_labels(client, repo, action.get('labels', []))
    if labels != expected.get('labels', []):
        raise BoundaryError('ISSUE_CHANGED', 409)
    payload = {'title': action['title']}
    if 'body' in action:
        payload['body'] = action['body']
    if labels:
        payload['labels'] = [item['id'] for item in labels]
    data, _ = call(client, repo, '/issues', payload=payload, method='POST')
    view = issue_view(data)
    if view['is_pull'] or view['title'] != action['title'] or view['state'] != 'open':
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'])
    found = current_issue(client, repo, view['number'])
    if found['is_pull'] or found['title'] != action['title'] or found['state'] != 'open':
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'])
    if labels and sorted(found['labels']) != sorted(item['name'] for item in labels):
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'], issue=_issue_detail(found))
    found.pop('is_pull')
    return collab_result(action, 'succeeded', f"已创建议题 #{found['number']} 并核实正文。",
                         repository=repo, issue=_issue_detail(found))


def _issue_detail(view):
    return {key: view[key] for key in ('number', 'title', 'state', 'labels', 'author', 'comments')}


def comment_target(client, repo, action, expected):
    issue = current_issue(client, repo, action['number'])
    if issue['state'] != expected['state'] or issue['comments'] != expected['comments']:
        raise BoundaryError('ISSUE_CHANGED', 409)
    data, _ = call(client, repo, f"/issues/{action['number']}/comments",
                   payload={'body': action['body']}, method='POST')
    created = comment_view(data)
    found, _ = client.api_json('GET', repo_path(repo) + '/issues/comments/' + str(created['id']))
    if not isinstance(found, dict) or found.get('id') != created['id'] or found.get('body') != action['body']:
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'])
    comment = comment_view(found)
    return collab_result(action, 'succeeded', f"已发表评论并核实（#{action['number']}）。",
                         repository=repo, comment=comment, target_number=action['number'])


def update_issue(client, repo, action, expected):
    issue = current_issue(client, repo, action['number'])
    if issue['state'] != expected['state'] or issue['comments'] != expected['comments']:
        raise BoundaryError('ISSUE_CHANGED', 409)
    payload = {'state': action['state']}
    labels = None
    if 'labels' in action:
        labels = resolve_labels(client, repo, action['labels'])
        if labels != expected.get('labels', []):
            raise BoundaryError('ISSUE_CHANGED', 409)
        payload['labels'] = [item['id'] for item in labels]
    call(client, repo, f"/issues/{action['number']}", payload=payload, method='PATCH')
    found = current_issue(client, repo, action['number'])
    if found['state'] != action['state']:
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'])
    if labels is not None and sorted(found['labels']) != sorted(item['name'] for item in labels):
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'])
    found.pop('is_pull')
    verb = '关闭' if action['state'] == 'closed' else '重开'
    return collab_result(action, 'succeeded', f"已{verb}并核实议题 #{found['number']}。",
                         repository=repo, issue=_issue_detail(found))


def update_pull_request(client, repo, action, expected):
    pull = current_pull(client, repo, action['number'])
    if pull['merged'] or pull['state'] != expected['state'] or pull['head_sha'] != expected['head_sha']:
        raise BoundaryError('PULL_REQUEST_CHANGED', 409)
    call(client, repo, f"/pulls/{action['number']}", payload={'state': action['state']}, method='PATCH')
    found = current_pull(client, repo, action['number'])
    if found['state'] != action['state']:
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'])
    verb = '关闭' if action['state'] == 'closed' else '重开'
    return collab_result(action, 'succeeded', f"已{verb}并核实合并请求 #{found['number']}。",
                         repository=repo, pull_request=found)


def review_pull_request(client, repo, action, expected):
    pull = current_pull(client, repo, action['number'])
    if pull['state'] != 'open' or pull['head_sha'] != expected['head_sha']:
        raise BoundaryError('PULL_REQUEST_CHANGED', 409)
    event = REVIEW_EVENTS[action['event']]
    payload = {'event': event}
    if 'body' in action:
        payload['body'] = action['body']
    try:
        data, _ = call(client, repo, f"/pulls/{action['number']}/reviews", payload=payload, method='POST')
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 409, 422, 429):
            raise BoundaryError('REVIEW_REJECTED', exc.status) from None
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'])
    review = review_view(data)
    if review['state'] != event:
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'])
    data, _ = call(client, repo, f"/pulls/{action['number']}/reviews", query={'limit': 20, 'page': 1})
    if not isinstance(data, list) or not any(
            isinstance(item, dict) and item.get('id') == review['id'] and item.get('state') == event
            for item in data):
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'])
    names = {'APPROVED': '批准', 'REQUEST_CHANGES': '请求修改', 'COMMENT': '评论'}
    return collab_result(action, 'succeeded', f"已提交评审（{names.get(event, event)}）并核实。",
                         repository=repo, review=review, pull_request=pull)


def create_release(client, repo, action, expected):
    if release_by_tag(client, repo, expected['tag']) is not None:
        raise BoundaryError('RELEASE_TAG_EXISTS', 409)
    payload = {'tag_name': action['tag'], 'name': action['title'], 'prerelease': False,
               'draft': action.get('draft', False)}
    if 'body' in action:
        payload['body'] = action['body']
    try:
        data, _ = call(client, repo, '/releases', payload=payload, method='POST')
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422, 429):
            raise BoundaryError('RELEASE_REJECTED', exc.status) from None
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'])
    created = release_view(data)
    found = release_by_tag(client, repo, action['tag'])
    if created['tag'] != action['tag'] or found is None or found['name'] != action['title']:
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'])
    return collab_result(action, 'succeeded', f"已创建发布 {found['tag']} 并核实。",
                         repository=repo, release=found)


def call_api(client, repo, action):
    method, path = action['method'], write_api_path(action['path'])
    query = action.get('query')
    body = action.get('body')
    try:
        client.api_json(method, repo_path(repo) + '/' + path, query=query, payload=body)
    except GiteaError as exc:
        if exc.status in (400, 401, 403, 404, 409, 422, 429):
            raise BoundaryError('API_REJECTED', exc.status) from None
        return unverified(repo, action, 'API_CREATE_UNVERIFIED',
                          COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'],
                          api={'method': method, 'path': path})
    try:
        found, _ = client.api_json('GET', repo_path(repo) + '/' + path, query=query)
        detail = bounded(found)
    except GiteaError as exc:
        if method != 'DELETE' or exc.status != 404:
            return unverified(repo, action, 'API_CREATE_UNVERIFIED', COLLAB_ERROR_SUMMARIES['API_CREATE_UNVERIFIED'],
                              api={'method': method, 'path': path})
        detail = 'gone'
    return collab_result(action, 'succeeded', 'Gitea 已受理接口请求，已返回当前可观察的状态。', repository=repo,
                         api={'method': method, 'path': path, 'detail': detail})
