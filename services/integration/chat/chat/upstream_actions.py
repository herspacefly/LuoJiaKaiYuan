"""Typed workbench operations for the same-origin repository sync service."""
import json
import re
import time
from urllib.parse import urlsplit

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, validate_json_value

SYNC_FIELDS = {
    'start_upstream_sync': {'repository'},
    'get_upstream_sync': {'task_id'},
}
SYNC_NAMES = {
    'start_upstream_sync': '发起上游同步',
    'get_upstream_sync': '查询上游同步状态',
}
SYNC_MUTATIONS = {'start_upstream_sync'}
SYNC_GUIDE = """
start_upstream_sync {repository} 同步仓库当前登记的公开上游，提交前会预览来源和目标分支、等待确认。
get_upstream_sync {task_id} 查询已有同步任务的阶段和结果。使用上一步回执或用户提供的任务 ID。
上游地址由平台仓库设置决定。需要私有上游凭据时，引导用户在仓库的一键同步入口使用专用凭据表单。
"""
SYNC_ERRORS = {
    'SYNC_UNAVAILABLE': '暂时无法连接上游同步服务。',
    'SYNC_SUBMISSION_UNKNOWN': '暂时无法核实是否已经提交同步，请先在仓库页检查任务。',
    'SYNC_AUTH_EXPIRED': '当前平台授权已失效，请重新登录工作台。',
    'SYNC_INACCESSIBLE': '任务或仓库不存在，或当前账号没有同步权限。',
    'SYNC_REPO_BUSY': '该仓库已有同步任务，请稍后再试。',
    'SYNC_POLICY_CHANGED': '登记的来源或默认分支已改变，请重新预览同步。',
    'SYNC_UPSTREAM_NOT_CONFIGURED': '该仓库尚未登记可同步的上游。',
    'SYNC_RATE_LIMITED': '同步请求过于频繁，请稍后再试。',
    'SYNC_QUEUE_FULL': '同步队列已满，请稍后再试。',
    'SYNC_IDEMPOTENCY_CONFLICT': '该审批已有不同的同步任务，请先核对状态。',
}
TASK = re.compile(r'[A-Za-z0-9_-]{20,100}')
VALID_TASK_STATES = ('Queued', 'Running', 'Succeeded', 'Failed')
MAX_RESPONSE = 256 * 1024


def validate_sync_action(action):
    if 'task_id' in action and (not isinstance(action['task_id'], str) or not TASK.fullmatch(action['task_id'])):
        raise ValueError('invalid upstream sync task ID')


def sync_call(client, method, path, *, payload=None, key=None):
    token = client._token_provider()
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', token):
        raise BoundaryError('SYNC_AUTH_EXPIRED', 401)
    base = client.base.removesuffix('/api/v1')
    headers = {'Authorization': 'Bearer ' + token, 'Accept': 'application/json', 'Origin': base}
    data = None
    if payload is not None:
        headers['Content-Type'] = 'application/json'
        headers['Idempotency-Key'] = key
        data = json.dumps(payload).encode()
    unavailable = 'SYNC_SUBMISSION_UNKNOWN' if method == 'POST' else 'SYNC_UNAVAILABLE'
    try:
        response = client._transport(method, base + path, headers, data, client.timeout, MAX_RESPONSE)
        if len(response.body) > MAX_RESPONSE:
            raise ValueError('oversize sync response')
        response_headers = {field.lower(): value for field, value in response.headers.items()}
        if response_headers.get('content-type', '').split(';', 1)[0] != 'application/json':
            raise ValueError('invalid sync content type')
        result = validate_json_value(json.loads(response.body))
        if not isinstance(result, dict):
            raise ValueError('invalid sync response')
    except (GiteaError, ValueError, UnicodeError, RecursionError):
        raise BoundaryError(unavailable, 503) from None
    if response.status == (202 if method == 'POST' else 200):
        return result
    code = 'SYNC_' + str(result.get('code', ''))
    if code in SYNC_ERRORS:
        raise BoundaryError(code, response.status)
    if response.status in (401, 403, 404):
        raise BoundaryError('SYNC_AUTH_EXPIRED' if response.status == 401 else 'SYNC_INACCESSIBLE', response.status)
    if response.status == 429:
        raise BoundaryError('SYNC_RATE_LIMITED', 429)
    raise BoundaryError(unavailable, 503)


def prepare_sync(client, repo):
    result = sync_call(client, 'GET', f'/api/repos/{repo["id"]}/sync')
    source = result.get('upstream_url')
    target = result.get('target_branch')
    upstream_branch = result.get('upstream_branch')
    fingerprint = result.get('expected_config')
    try:
        bits = urlsplit(source)
        valid = (type(result.get('repository_id')) is int and result['repository_id'] == repo['id']
                 and bits.scheme == 'https' and bits.hostname and not (bits.username or bits.query or bits.fragment)
                 and type(target) is str and 0 < len(target) <= 1024
                 and (upstream_branch is None or type(upstream_branch) is str and 0 < len(upstream_branch) <= 1024)
                 and type(fingerprint) is str and re.fullmatch(r'[a-f0-9]{64}', fingerprint))
    except (ValueError, TypeError, AttributeError):
        valid = False
    if not valid:
        raise BoundaryError('SYNC_UNAVAILABLE', 503)
    return {key: result[key] for key in ('upstream_url', 'upstream_branch', 'target_branch', 'expected_config')}


def sync_status(client, identifier):
    if not isinstance(identifier, str) or not TASK.fullmatch(identifier):
        raise BoundaryError('SYNC_INACCESSIBLE', 404)
    result = sync_call(client, 'GET', f'/api/tasks/{identifier}/status')
    if result.get('task_id') != identifier or result.get('status') not in VALID_TASK_STATES:
        raise BoundaryError('SYNC_UNAVAILABLE', 503)
    phase, code = result.get('phase'), result.get('code')
    if (phase is not None and (not isinstance(phase, str) or not re.fullmatch(r'[a-z_]{1,48}', phase))
            or code is not None and (not isinstance(code, str) or not re.fullmatch(r'[A-Z_]{0,48}', code))):
        raise BoundaryError('SYNC_UNAVAILABLE', 503)
    return {'task_id': identifier, 'status': result['status'], 'phase': phase, 'code': code or None,
            'target_may_have_changed': result.get('target_may_have_changed') is True}


def start_sync(client, repo, expected, approval_id):
    expires = getattr(client, 'grant_expires', None)
    if type(expires) is not int or expires <= int(time.time()):
        raise BoundaryError('SYNC_AUTH_EXPIRED', 401)
    result = sync_call(client, 'POST', f'/api/repos/{repo["id"]}/sync', key=approval_id,
                       payload={'expected_config': expected['expected_config'], 'grant_expires': expires})
    identifier = result.get('task_id')
    if not isinstance(identifier, str) or not TASK.fullmatch(identifier) or result.get('status') != 'Queued':
        raise BoundaryError('SYNC_SUBMISSION_UNKNOWN', 503)
    return {'task_id': identifier, 'status': 'Queued'}
