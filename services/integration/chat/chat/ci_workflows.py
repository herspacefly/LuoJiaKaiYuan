"""Discover and dispatch a repository's own Gitea Actions workflows."""

import json
import re
from urllib.parse import quote, urlsplit

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, _unique_object, validate_json_value

from .gitea import repo_path, valid_ref


CI_ACTION_FIELDS = {'run_workflow': {'repository', 'workflow', 'ref'}}
CI_ACTION_NAMES = {'run_workflow': '启动仓库工作流'}
CI_ACTION_GUIDE = {
    'run_workflow': '{repository, workflow, ref, inputs?}。运行仓库现有的 CI、测试或部署工作流。'
                    'workflow 是工作流文件名，ref 是分支名或 refs/heads/、refs/tags/ 引用；HEAD 表示默认分支。'
                    'inputs 只传用户明确提供的非敏感字符串参数。提交成功后通过回执中的链接查看实际执行。',
}
CI_ERROR_SUMMARIES = {
    'CI_WORKFLOW_NOT_FOUND': '未找到该工作流。请核对仓库 Actions 和工作流文件名。',
    'CI_WORKFLOW_DENIED': 'Gitea 拒绝了本次工作流请求。请核对仓库 Actions 权限。',
    'CI_WORKFLOW_REJECTED': 'Gitea 拒绝了工作流请求。请核对分支、标签和工作流输入。',
    'CI_WORKFLOW_RATE_LIMITED': '工作流请求过于频繁，请稍后再试。',
}


def _workflow_name(value):
    return (isinstance(value, str) and value.isprintable() and value.strip() == value
            and len(value.encode()) <= 255 and value.endswith(('.yml', '.yaml'))
            and not any(char in value for char in '/\\%?#'))


def _workflow_ref(value):
    if not valid_ref(value):
        raise ValueError('invalid workflow ref')
    if value == 'HEAD':
        return value
    if not value.startswith('refs/'):
        return 'refs/heads/' + value
    namespace, _, name = value.removeprefix('refs/').partition('/')
    if namespace not in ('heads', 'tags') or not valid_ref(name):
        raise ValueError('invalid workflow ref')
    return value


def validate_ci_action(action):
    required = CI_ACTION_FIELDS['run_workflow'] | {'type'}
    if not required <= action.keys() <= required | {'inputs'} or action['type'] != 'run_workflow':
        raise ValueError('invalid workflow action')
    if not _workflow_name(action['workflow']):
        raise ValueError('invalid workflow name')
    _workflow_ref(action['ref'])
    inputs = action.get('inputs', {})
    if (not isinstance(inputs, dict) or not all(isinstance(k, str) and k and isinstance(v, str)
                                               for k, v in inputs.items())
            or len(json.dumps(validate_json_value(inputs)).encode()) > 60 * 1024):
        raise ValueError('invalid workflow inputs')


def _actions_link(repo):
    return repo_path(repo).removeprefix('/repos') + '/actions'


def list_ci_workflows(client, repo):
    path = repo_path(repo) + '/actions/workflows'
    try:
        value = client.get(path)
    except GiteaError as exc:
        if exc.status in (403, 404):
            raise BoundaryError('CI_WORKFLOW_NOT_FOUND', 404) from None
        raise
    rows = value.get('workflows') if isinstance(value, dict) else None
    count = value.get('total_count') if isinstance(value, dict) else None
    if type(count) is not int or count < 0 or not isinstance(rows, list):
        raise GiteaError('INVALID_CI_WORKFLOW_LIST')
    workflows = []
    for row in rows:
        if not isinstance(row, dict) or not _workflow_name(row.get('id')):
            continue
        name, state = row.get('name'), row.get('state')
        workflows.append({'id': row['id'],
                          'name': name[:150] if isinstance(name, str) and name.isprintable() else row['id'],
                          'state': state if state in ('active', 'disabled_manually', 'disabled') else 'unknown'})
        if len(workflows) == 50:
            break
    return {'workflows': workflows, 'total_count': count, 'workflow_url': _actions_link(repo)}


def _dispatch(client, repo, workflow, payload):
    # Used only for the Gitea Actions endpoint on the configured origin. Dispatch
    # may have committed before a transport failure, so send it exactly once.
    path = client._url(repo_path(repo) + '/actions/workflows', {})
    url = path + '/' + quote(workflow, safe='') + '/dispatches?return_run_details=true'
    token = client._token_provider()
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', token):
        raise BoundaryError('CI_WORKFLOW_DENIED', 403)
    return client._transport('POST', url, {
        'Authorization': 'Bearer ' + token, 'Accept': 'application/json',
        'Content-Type': 'application/json', 'User-Agent': 'luojia-chat/1',
    }, json.dumps(payload, allow_nan=False).encode(), client.timeout, 32 * 1024)


def _run_link(client, repo, value):
    if not isinstance(value, str):
        return _actions_link(repo)
    try:
        base, actual = urlsplit(client.base), urlsplit(value)
    except ValueError:
        return _actions_link(repo)
    run_path = re.escape(_actions_link(repo)) + r'/runs/[1-9][0-9]*'
    if ((actual.scheme, actual.netloc) == (base.scheme, base.netloc) and not actual.query and not actual.fragment
            and re.fullmatch(run_path, actual.path)):
        return actual.path
    return _actions_link(repo)


def perform_ci_action(client, repo, action):
    """Submit a named workflow using the repository's current-user credential."""
    validate_ci_action(action)
    workflow, ref = action['workflow'], _workflow_ref(action['ref'])
    if ref == 'HEAD':
        raw = client.repository(repo['owner'], repo['name'])
        if client.allowed_repo(raw, write=True) != repo:
            raise BoundaryError('NOT_FOUND', 404)
        default = raw.get('default_branch')
        if not valid_ref(default):
            raise GiteaError('INVALID_REPOSITORY')
        ref = 'refs/heads/' + default
    payload = {'ref': ref}
    if 'inputs' in action:
        payload['inputs'] = action['inputs']
    info = {'type': 'run_workflow', 'repository': repo, 'workflow': workflow, 'ref': ref,
            'workflow_url': _actions_link(repo)}
    unknown = {**info, 'status': 'unknown', 'code': 'CI_DISPATCH_UNVERIFIED',
               'summary': '未能确认工作流请求结果。请先查看仓库 Actions，再决定是否重试。'}
    try:
        response = _dispatch(client, repo, workflow, payload)
    except GiteaError:
        return unknown
    rejected = {400: 'CI_WORKFLOW_REJECTED', 401: 'CI_WORKFLOW_DENIED', 403: 'CI_WORKFLOW_DENIED',
                404: 'CI_WORKFLOW_NOT_FOUND', 405: 'CI_WORKFLOW_NOT_FOUND', 409: 'CI_WORKFLOW_REJECTED',
                422: 'CI_WORKFLOW_REJECTED', 429: 'CI_WORKFLOW_RATE_LIMITED'}
    if response.status in rejected:
        raise BoundaryError(rejected[response.status], response.status)
    accepted = {**info, 'status': 'succeeded', 'run_state': 'accepted',
                'summary': 'Gitea 已受理工作流请求。请在 Actions 查看执行结果。'}
    if response.status == 204 and not response.body:
        return accepted
    if response.status != 200:
        return unknown
    try:
        data = validate_json_value(json.loads(response.body, object_pairs_hook=_unique_object))
    except (ValueError, RecursionError):
        return unknown
    run_id = data.get('workflow_run_id') if isinstance(data, dict) else None
    if type(run_id) is not int or not 1 <= run_id < 2**63:
        return unknown
    return {**accepted, 'run_id': run_id, 'run_state': 'submitted',
            'workflow_url': _run_link(client, repo, data.get('html_url'))}
