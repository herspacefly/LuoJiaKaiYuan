"""Typed chat actions for the local publish-review workflow."""
from http.client import HTTPConnection, HTTPException
import json
import os
import re
import socket
import time
from urllib.parse import quote, urlsplit
from uuid import UUID

from c03.app import BoundaryError

PREFIX = '/_internal/review'
MAX_RESPONSE = 256 * 1024
REVIEW_FIELDS = {
    'list_publish_requests': set(),
    'list_pending_publish_requests': set(),
    'get_publish_request': {'request_id'},
    'get_publish_analysis': {'request_id'},
    'retry_publish_analysis': {'request_id'},
    'submit_publish_request': {'repository', 'summary'},
    'decide_publish_request': {'request_id', 'decision'},
}
REVIEW_OPTIONAL = {
    'submit_publish_request': {'ai_review'},
    'decide_publish_request': {'note'},
}
REVIEW_NAMES = {
    'list_publish_requests': '列出我的发布申请',
    'list_pending_publish_requests': '列出待审核发布申请',
    'get_publish_request': '查看发布申请',
    'get_publish_analysis': '查看静态审查',
    'retry_publish_analysis': '重试静态审查',
    'submit_publish_request': '提交仓库发布申请',
    'decide_publish_request': '处理仓库发布申请',
}
REVIEW_MUTATIONS = {'submit_publish_request', 'decide_publish_request', 'retry_publish_analysis'}
REVIEW_GUIDE = """发布审核可用以下动作。读取时只列出当前账号有权查看的记录。
list_publish_requests {}，list_pending_publish_requests {}（审核员），get_publish_request {request_id}。
审核员可用 get_publish_analysis {request_id} 或 retry_publish_analysis {request_id}。
submit_publish_request {repository,summary,ai_review?}。只有用户明确同意按预览将源码发送给审核模型时，才填 ai_review:true。
decide_publish_request {request_id,decision,note?}。decision 是 approved 或 rejected，驳回必须写明用户给出的理由。
审批前读取申请，必须用真实的 request_id，写操作按预览等待用户确认。"""


class UnixHTTPConnection(HTTPConnection):
    def __init__(self, path, host):
        super().__init__(host, timeout=10)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


def validate_review_action(action):
    if 'request_id' in action:
        value = action['request_id']
        if not isinstance(value, str) or str(UUID(value)) != value:
            raise ValueError('invalid request ID')
    for field in ('summary', 'note'):
        if field in action and (not isinstance(action[field], str) or len(action[field]) > 2000):
            raise ValueError('invalid review text')
    if 'ai_review' in action and type(action['ai_review']) is not bool:
        raise ValueError('invalid static review consent')
    if action['type'] == 'decide_publish_request':
        if action['decision'] not in ('approved', 'rejected'):
            raise ValueError('invalid publication decision')
        if action['decision'] == 'rejected' and not action.get('note', '').strip():
            raise ValueError('publication rejection requires a note')


def review_call(client, method, path, payload=None):
    key = os.environ.get('CHAT_REVIEW_LINK_KEY', '')
    target = os.environ.get('CHAT_REVIEW_SOCKET', '/run/luojia-review/review.sock')
    if not re.fullmatch(r'[a-f0-9]{64}', key) or not os.path.isabs(target):
        raise BoundaryError('REVIEW_LINK_DISABLED', 503)
    expires = getattr(client, 'grant_expires', 0)
    token = client._token_provider()
    if expires <= time.time() or not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', token):
        raise BoundaryError('UNAUTHENTICATED', 401)
    host = urlsplit(client.base).netloc
    connection = UnixHTTPConnection(target, host)
    try:
        body = json.dumps(payload, ensure_ascii=False).encode() if payload is not None else None
        connection.request(method, PREFIX + path, body=body, headers={
            'Accept': 'application/json', 'Content-Type': 'application/json',
            'X-Forwarded-Proto': 'https', 'X-Review-Link': key,
            'X-Review-Grant-Expires': str(expires), 'Authorization': 'Bearer ' + token,
        })
        response = connection.getresponse()
        raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE or response.getheader('Content-Type', '').split(';', 1)[0] != 'application/json':
            raise ValueError('invalid review response')
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError('invalid review response')
    except (OSError, HTTPException, ValueError, RecursionError):
        code = 'REVIEW_WRITE_UNVERIFIED' if method == 'POST' else 'REVIEW_LINK_UNAVAILABLE'
        raise BoundaryError(code, 503) from None
    finally:
        connection.close()
    if response.status >= 400:
        error = value.get('error')
        code = error.get('code') if isinstance(error, dict) else None
        if not isinstance(code, str) or not re.fullmatch(r'[A-Z0-9_]{1,64}', code):
            code = 'REVIEW_LINK_UNAVAILABLE'
        raise BoundaryError(code, response.status)
    return value


def prepare_review_action(client, action, repo=None):
    if action['type'] == 'submit_publish_request':
        name = '/'.join(quote(repo[key], safe='') for key in ('owner', 'name'))
        preview = review_call(client, 'GET', f'/repositories/{name}/submission-preview')
        if preview['repo']['id'] != repo['id']:
            raise BoundaryError('REPOSITORY_APPROVAL_STALE', 409)
        settings = preview.get('ai_review') if action.get('ai_review') else None
        if action.get('ai_review') and not settings:
            raise BoundaryError('REVIEW_MODEL_UNAVAILABLE', 409)
        return {'commit_sha': preview['commit_sha'], 'ai_review': settings}
    if client.get('/user').get('is_admin') is not True:
        raise BoundaryError('REVIEWER_REQUIRED', 403)
    path = '/requests/' + action['request_id']
    row = review_call(client, 'GET', path)
    if action['type'] == 'retry_publish_analysis':
        report = review_call(client, 'GET', path + '/ai-review')
        if not report.get('retryable'):
            raise BoundaryError('REVIEW_RETRY_UNAVAILABLE', 409)
        return {'repository': row['repo'], 'commit_sha': report.get('commit'),
                'review_updated_at': report.get('updated_at')}
    if row['status'] != 'pending':
        raise BoundaryError('REQUEST_STATE_CHANGED', 409)
    return {'version': row.get('version', row['updated_at']), 'repository': row['repo'],
            'commit_sha': row.get('commit_sha')}


def review_read(client, action):
    kind = action['type']
    if kind == 'get_publish_request':
        return [review_call(client, 'GET', '/requests/' + action['request_id'])]
    path = '/pending' if kind == 'list_pending_publish_requests' else '/requests'
    return review_call(client, 'GET', path)['requests'][:25]


def review_write(client, action, expected, repo=None):
    kind = action['type']
    if kind == 'submit_publish_request':
        payload = {'owner': repo['owner'], 'name': repo['name'], 'summary': action['summary'],
                   'expected_commit_sha': expected['commit_sha']}
        if expected['ai_review']:
            payload['ai_review_consent'] = expected['ai_review']['consent_id']
        return review_call(client, 'POST', '/requests', payload)['request']
    payload = {'decision': action['decision'], 'version': expected['version'], 'note': action.get('note', '')}
    return review_call(client, 'POST', '/requests/' + action['request_id'] + '/decision', payload)['request']


def review_analysis(client, action):
    path = '/requests/' + action['request_id']
    row = review_call(client, 'GET', path)
    method = 'POST' if action['type'] == 'retry_publish_analysis' else 'GET'
    report = review_call(client, method, path + '/ai-review', {} if method == 'POST' else None)
    return row['repo'], report


def review_entry(row):
    return {'id': row['id'], 'repository': row['repo'], 'status': row['status'],
            'commit_sha': row.get('commit_sha'), 'published': row['published'],
            'analysis_status': (row.get('ai_review') or {}).get('status')}
