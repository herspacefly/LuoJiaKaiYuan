"""Chat actions backed by the configured same-origin awards service."""
import json
import os
import re
import time
from urllib.parse import urlsplit

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, validate_json_value

AWARD_FIELDS = {
    'list_award_catalog': set(),
    'list_repository_awards': {'repository'},
    'list_award_review_cases': set(),
    'get_award_review_case': {'case_id'},
    'submit_award_claim': {'repository', 'award_id', 'display_name'},
    'decide_award_case': {'case_id', 'decision'},
}
AWARD_OPTIONAL = {'list_award_catalog': {'page'}, 'submit_award_claim': {'listed', 'public'},
                  'decide_award_case': {'reason'}}
AWARD_NAMES = {
    'list_award_catalog': '查询可申报奖项',
    'list_repository_awards': '查看仓库获奖申报',
    'list_award_review_cases': '列出我的获奖审核待办',
    'get_award_review_case': '查看获奖审核待办',
    'submit_award_claim': '申报项目奖项',
    'decide_award_case': '处理获奖审核待办',
}
AWARD_MUTATIONS = {'submit_award_claim', 'decide_award_case'}
AWARD_CASES = {'list_award_review_cases', 'get_award_review_case', 'decide_award_case'}
AWARD_DECISIONS = ('take', 'release', 'verified', 'supplement', 'removed', 'dismissed')
AWARD_GUIDE = """获奖操作：
list_award_catalog {page?} 列出可申报的奖项，list_repository_awards {repository} 查看仓库申报。
submit_award_claim {repository,award_id,display_name,listed?,public?} 提交申报。仅用户明确要求后才将 listed 或 public 设置为 true。
list_award_review_cases {}、get_award_review_case {case_id} 读取分配给当前账号的核验待办。
decide_award_case {case_id,decision,reason?}。decision：take 领取，release 退回，verified 核验通过，
supplement 要求补材料，removed 确认不实下架，dismissed 举报结案。supplement 或 removed 必须有用户提供的理由。"""


def validate_award_action(action):
    for name in ('award_id', 'case_id'):
        if name in action and (type(action[name]) is not int or not 0 < action[name] < 2**53):
            raise ValueError('invalid award identifier')
    for field, limit in (('display_name', 100), ('reason', 1600)):
        if field in action and (not isinstance(action[field], str) or len(action[field]) > limit):
            raise ValueError('invalid award text')
    for field in ('listed', 'public'):
        if field in action and type(action[field]) is not bool:
            raise ValueError('invalid award visibility')
    if action['type'] == 'submit_award_claim' and not action['display_name'].strip():
        raise ValueError('award display name required')
    if action['type'] == 'decide_award_case':
        if action['decision'] not in AWARD_DECISIONS:
            raise ValueError('invalid award decision')
        if action['decision'] in ('supplement', 'removed') and not action.get('reason', '').strip():
            raise ValueError('award decision reason required')


def awards_call(client, path, payload=None):
    key = os.environ.get('CHAT_AWARDS_LINK_KEY', '')
    if not re.fullmatch(r'[a-f0-9]{64}', key):
        raise BoundaryError('AWARDS_LINK_DISABLED', 503)
    token = client._token_provider()
    if (getattr(client, 'grant_expires', 0) <= time.time()
            or not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_.-]{1,4096}', token)):
        raise BoundaryError('UNAUTHENTICATED', 401)
    gitea = urlsplit(client.base)
    origin = f'{gitea.scheme}://{gitea.netloc}'
    body = json.dumps(payload, ensure_ascii=False).encode() if payload is not None else None
    method = 'POST' if payload is not None else 'GET'
    try:
        response = client._transport(method, origin + '/awards/assistant' + path, {
            'Accept': 'application/json', 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token,
            'Origin': origin, 'X-Awards-Link': key,
        }, body, 8, 128 * 1024)
    except GiteaError:
        code = 'AWARDS_WRITE_UNVERIFIED' if method == 'POST' else 'AWARDS_UNAVAILABLE'
        raise BoundaryError(code, 503) from None
    if response.status in (400, 401, 403, 404, 409, 422, 429):
        code = {400: 'AWARDS_REJECTED', 401: 'UNAUTHENTICATED', 403: 'AWARDS_ACCESS_REQUIRED',
                404: 'NOT_FOUND', 409: 'AWARDS_STATE_CHANGED', 422: 'AWARDS_REJECTED',
                429: 'AWARDS_RATE_LIMITED'}[response.status]
        raise BoundaryError(code, response.status)
    try:
        media = next((value for name, value in response.headers.items() if name.lower() == 'content-type'), '')
        if response.status not in (200, 201) or media.split(';', 1)[0] != 'application/json':
            raise ValueError('invalid awards response')
        data = validate_json_value(json.loads(response.body))
        if not isinstance(data, dict):
            raise ValueError('invalid awards response')
        return data
    except (TypeError, ValueError, RecursionError):
        code = 'AWARDS_WRITE_UNVERIFIED' if method == 'POST' else 'AWARDS_UNAVAILABLE'
        raise BoundaryError(code, 503) from None


def prepare_award_action(client, action, repo=None):
    if action['type'] == 'submit_award_claim':
        return awards_call(client, f"/repository/{repo['id']}/award/{action['award_id']}.json")
    return awards_call(client, f"/case/{action['case_id']}.json")


def read_award_action(client, action, repo=None):
    kind = action['type']
    if kind == 'list_award_catalog':
        return awards_call(client, f"/catalog.json?page={action.get('page', 1)}")
    if kind == 'list_repository_awards':
        return awards_call(client, f"/repository/{repo['id']}.json")
    if kind == 'list_award_review_cases':
        return awards_call(client, '/cases.json')
    return {'cases': [awards_call(client, f"/case/{action['case_id']}.json")]}


def write_award_action(client, action, expected, repo=None):
    if action['type'] == 'submit_award_claim':
        return awards_call(client, f"/repository/{repo['id']}/award/{action['award_id']}.json", {
            'display_name': action['display_name'], 'listed': action.get('listed', False),
            'public': action.get('public', False), 'expected': expected,
        })
    return {'cases': [awards_call(client, f"/case/{action['case_id']}.json", {
        'action': action['decision'], 'reason': action.get('reason', ''), 'expected': expected,
    })]}
