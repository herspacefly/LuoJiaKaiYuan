"""Bounded tool calls before the deterministic repository action plan."""
import json
import re
import time

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError

from .attachments import MAX_TEXT, extract_text
from .turns import validate_plan

MAX_STEPS = 4
ROUND_SECONDS = 70
READ_ACTIONS = {'list_repositories', 'list_branches', 'list_commits', 'compare_versions'}
WEB_MODES = ('auto', 'on', 'off')
TOOL_LABELS = {'web_search': '联网搜索', 'web_fetch': '读取网页', 'read_attachment': '读取附件',
               'inspect_repository': '查询仓库'}
TOOL_ERRORS = {
    'ATTACHMENT_UNSUPPORTED': '这个附件格式或编码暂时无法读取正文。',
    'ATTACHMENT_CONTENT_TOO_LARGE': '附件正文超过了单个文件的读取上限。',
    'ATTACHMENT_INVALID_OFFSET': '附件正文的读取位置无效。',
    'ATTACHMENT_NOT_SHARED': '本轮没有授权读取这个附件的正文。',
    'ATTACHMENT_NOT_FOUND': '附件已过期或被移除。',
    'WEB_KEY_REQUIRED': '请在模型设置中配置 DeepSeek 搜索 Key。',
    'WEB_KEY_REJECTED': '搜索服务拒绝了当前 DeepSeek Key。',
    'WEB_BALANCE_REQUIRED': 'DeepSeek 搜索服务账户余额不足。',
    'WEB_RATE_LIMITED': '搜索服务请求太频繁。',
    'WEB_INVALID_QUERY': '搜索词应取自本轮输入。请在消息中写明要搜索的主题。',
    'WEB_INVALID_URL': '请提供公开网页链接，或选择搜索结果中的链接。',
    'WEB_FETCH_DENIED': '搜索服务无法读取这个网页。',
    'WEB_TIMEOUT': '联网操作超时。',
    'TOOL_ALREADY_USED': '本轮已经执行了这一步。',
}


def compact(text):
    return ' '.join(text.split())


class Agent:
    def __init__(self, model, web, runner, *, config, key, web_key, mode, shared):
        self.model = model
        self.web = web
        self.runner = runner
        self.config = config
        self.key = key
        self.web_key = web_key
        self.mode = mode
        self.shared = shared
        self.trace = runner.receipt['tools']
        self.observations = []
        self.seen = set()
        self.message = ''
        self.urls = set()
        self.available = {'inspect_repository'}
        if shared:
            self.available.add('read_attachment')
        if mode != 'off':
            self.available.update(('web_search', 'web_fetch'))

    def run(self, context, payload, allowed):
        deadline = time.monotonic() + ROUND_SECONDS
        self.message = compact(payload['message'])
        if self.mode != 'off':
            for url in re.findall(r'https?://[^\s<>"\u3000，。；）】]+', self.message)[:8]:
                try:
                    self.urls.add(self.web.url(url.rstrip(').,;!?')))
                except ValueError:
                    continue
        if self.mode == 'on':
            self.observe({'type': 'web_search', 'query': self.message[:128]})
        while time.monotonic() < deadline:
            request = {**payload, 'available_tools': sorted(self.available) if len(self.trace) < MAX_STEPS else [],
                       'observations': self.observations}
            proposal = self.model.propose(self.config, self.key, context, request,
                                          timeout=min(18, max(0.2, deadline - time.monotonic())))
            if set(proposal) != {'tool'}:
                return validate_plan(proposal, allowed)
            if len(self.trace) >= MAX_STEPS or deadline - time.monotonic() < 8:
                break
            self.observe(proposal['tool'])
        raise BoundaryError('AGENT_STEP_LIMIT', 422)

    def observe(self, tool):
        if not isinstance(tool, dict) or not isinstance(tool.get('type'), str) or tool['type'] not in self.available:
            raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
        kind = tool['type']
        signature = json.dumps(tool, ensure_ascii=False, sort_keys=True)
        try:
            if signature in self.seen:
                raise BoundaryError('TOOL_ALREADY_USED', 422)
            self.seen.add(signature)
            result, public = self.perform(tool)
        except (BoundaryError, GiteaError) as exc:
            code = exc.code
            result = public = {'type': kind, 'status': 'failed', 'code': code,
                              'summary': TOOL_ERRORS.get(code, TOOL_LABELS[kind] + '暂时无法完成。')}
        self.trace.append(public)
        self.observations.append(result)
        self.runner.save('processing', public['summary'])

    def perform(self, tool):
        kind = tool['type']
        fields = set(tool)
        if kind == 'read_attachment':
            if not {'type', 'attachment_id'} <= fields <= {'type', 'attachment_id', 'offset'}:
                raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
            identifier, offset = tool['attachment_id'], tool.get('offset', 0)
            if not isinstance(identifier, str) or identifier not in self.shared:
                raise BoundaryError('ATTACHMENT_NOT_SHARED', 403)
            if type(offset) is not int or not 0 <= offset <= MAX_TEXT:
                raise BoundaryError('ATTACHMENT_INVALID_OFFSET', 422)
            file = self.runner.store.download(self.runner.user['id'], identifier)
            if file is None:
                raise BoundaryError('ATTACHMENT_NOT_FOUND', 404)
            result = extract_text(file[0], file[1], offset)
            summary = '已读取选定附件正文。' if result['content'] else '选定附件正文为空。'
            public = {'type': kind, 'status': 'succeeded', 'summary': summary, 'attachment_id': identifier}
            return {**public, 'name': file[0], **result}, public
        if kind == 'inspect_repository':
            action = tool.get('action')
            if (fields != {'type', 'action'} or not isinstance(action, dict)
                    or not isinstance(action.get('type'), str) or action['type'] not in READ_ACTIONS):
                raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
            validate_plan({'actions': [action]}, set())
            result = self.runner.perform(action)
            summary = '已读取仓库信息。' if result['status'] == 'succeeded' else result['summary']
            return {'type': kind, 'result': result}, {'type': kind, 'status': result['status'], 'summary': summary}
        if kind == 'web_search':
            value = tool.get('query')
            query = compact(value) if isinstance(value, str) else ''
            if fields != {'type', 'query'} or not 0 < len(query) <= 128 or query.casefold() not in self.message.casefold():
                raise BoundaryError('WEB_INVALID_QUERY', 422)
            result = self.web.search(self.web_key, query)
            self.urls.update(source['url'] for source in result['sources'])
            result = dict(result, query=query)
        else:
            try:
                url = self.web.url(tool.get('url'))
            except ValueError:
                raise BoundaryError('WEB_INVALID_URL', 422) from None
            if fields != {'type', 'url'} or url not in self.urls:
                raise BoundaryError('WEB_INVALID_URL', 422)
            result = self.web.fetch(self.web_key, url)
        public = {key: value for key, value in result.items() if key != 'content'}
        public['sources'] = [{key: value for key, value in source.items() if key != 'excerpt'}
                             for source in result['sources']]
        return result, public
