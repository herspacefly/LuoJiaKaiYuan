"""Bounded tool calls before the deterministic repository action plan."""
import json
import re
import time

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, repository_segment, segment

from .attachments import MAX_TEXT, extract_text
from .collaboration import COLLAB_READ_FIELDS
from .repository_jobs import repository_check_status, repository_diff_check
from .store import QuotaExceeded
from .turns import validate_plan

MAX_STEPS = 4
ROUND_SECONDS = 70
READ_ACTIONS = {'list_repositories', 'list_branches', 'list_commits', 'compare_versions', 'list_ci_workflows'}
READ_ACTIONS |= set(COLLAB_READ_FIELDS)
WEB_MODES = ('auto', 'on', 'off')
TOOL_LABELS = {'web_search': '联网搜索', 'web_fetch': '读取网页', 'read_attachment': '读取附件',
               'inspect_repository': '查询仓库', 'read_repository': '读取仓库文件', 'draft_file': '生成文件',
               'search_public_repositories': '搜索 GitHub 公开仓库', 'repository_check_status': '查询检查记录',
               'search_repository_code': '检索仓库代码',
               'repository_diff_check': '检查变更文本'}
TOOL_ERRORS = {
    'ATTACHMENT_UNSUPPORTED': '这个附件格式或编码暂时无法读取正文。',
    'ATTACHMENT_CONTENT_TOO_LARGE': '附件正文超过了单个文件的读取上限。',
    'ATTACHMENT_INVALID_OFFSET': '附件正文的读取位置无效。',
    'ATTACHMENT_NOT_SHARED': '本轮没有授权读取这个附件的正文。',
    'ATTACHMENT_NOT_FOUND': '附件已过期或被移除。',
    'WEB_KEY_REQUIRED': '请在模型设置中选择搜索服务并检查其 API Key。',
    'WEB_KEY_REJECTED': '搜索服务拒绝了当前 API Key。',
    'WEB_BALANCE_REQUIRED': '搜索服务账户余额不足。',
    'WEB_RATE_LIMITED': '搜索服务请求太频繁。',
    'WEB_INVALID_QUERY': '搜索词应取自本轮输入。请在消息中写明要搜索的主题。',
    'WEB_INVALID_URL': '请提供公开网页链接，或选择搜索结果中的链接。',
    'WEB_FETCH_DENIED': '搜索服务无法读取这个网页。',
    'WEB_TIMEOUT': '联网操作超时。',
    'REPOSITORY_REFERENCE_REQUIRED': '请在本轮消息中写明要读取的所有者/仓库。',
    'REPOSITORY_CONTENT_DENIED': '这个路径可能包含敏感配置。',
    'REPOSITORY_CONTENT_UNSUPPORTED': '这个路径没有可读取的文本。',
    'REPOSITORY_CONTENT_TOO_LARGE': '文件或目录超过了读取上限。',
    'REPOSITORY_SEARCH_INVALID_QUERY': '代码检索关键词应取自本轮消息，长度不超过 80 个字符。',
    'ATTACHMENT_QUOTA': '暂存空间已满，无法生成文件。',
    'TOOL_ALREADY_USED': '本轮已经执行了这一步。',
    'PUBLIC_REPOSITORY_SEARCH_INVALID_QUERY': '请在本轮消息里写明要公开搜索的关键词。',
    'PUBLIC_REPOSITORY_SEARCH_TIMEOUT': 'GitHub 公开仓库搜索超时。',
    'PUBLIC_REPOSITORY_SEARCH_RATE_LIMITED': 'GitHub 暂时限制了公开仓库搜索频率。',
}


def compact(text):
    return ' '.join(text.split())


class Agent:
    def __init__(self, model, web, runner, *, config, key, web_key, mode, shared,
                 repository_content=False, on_usage=None, emit=None, public_search=None):
        self.model = model
        self.web = web
        self.runner = runner
        self.config = config
        self.key = key
        self.web_key = web_key
        self.mode = mode
        self.shared = shared
        self.on_usage = on_usage
        self.public_search = public_search
        self.emit = emit
        self.trace = runner.receipt['tools']
        self.observations = []
        self.seen = set()
        self.message = ''
        self.urls = set()
        self.available = {'inspect_repository', 'draft_file'}
        if repository_content:
            self.available.update(('read_repository', 'repository_check_status', 'repository_diff_check',
                                   'search_repository_code'))
        if shared:
            self.available.add('read_attachment')
        if mode != 'off':
            self.available.add('web_search')
            if public_search is not None:
                self.available.add('search_public_repositories')
            if web is not None and getattr(web, 'can_fetch', True) is not False:
                self.available.add('web_fetch')

    def run(self, context, payload, allowed):
        deadline = time.monotonic() + ROUND_SECONDS
        self.message = compact(payload['message'])
        if 'web_fetch' in self.available:
            for url in re.findall(r'https?://[^\s<>"\u3000，。；）】]+', self.message)[:8]:
                try:
                    self.urls.add(self.web.url(url.rstrip(').,;!?')))
                except ValueError:
                    continue
        if self.mode == 'on':
            self.observe({'type': 'web_search', 'query': self.message[:128]})
        while time.monotonic() < deadline:
            self.runner.check_active()
            request = {**payload, 'available_tools': sorted(self.available) if len(self.trace) < MAX_STEPS else [],
                       'observations': self.observations}
            options = {'timeout': min(18, max(0.2, deadline - time.monotonic()))}
            if self.on_usage is not None:
                options['on_usage'] = self.on_usage
            if self.emit is not None:
                options['on_delta'] = self.on_delta
            proposal = self.model.propose(self.config, self.key, context, request, **options)
            self.runner.check_active()
            if set(proposal) != {'tool'}:
                return validate_plan(proposal, allowed)
            tool = proposal['tool']
            timeout = getattr(self.web, 'request_timeout', 8) if (
                isinstance(tool, dict) and tool.get('type') in ('web_search', 'web_fetch')) else 8
            needed = timeout if type(timeout) is int else 8
            if len(self.trace) >= MAX_STEPS or deadline - time.monotonic() < needed:
                break
            self.observe(tool)
        raise BoundaryError('AGENT_STEP_LIMIT', 422)

    def on_delta(self, text):
        self.runner.check_active(delta=True)
        if text:
            self.emit('delta', {'text': text})

    def observe(self, tool):
        if not isinstance(tool, dict) or not isinstance(tool.get('type'), str) or tool['type'] not in self.available:
            raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
        kind = tool['type']
        signature = json.dumps(tool, ensure_ascii=False, sort_keys=True)
        if self.emit is not None:
            self.emit('tool', {'type': kind, 'status': 'processing', 'summary': f'正在{TOOL_LABELS[kind]}。'})
        self.runner.check_active()
        try:
            if signature in self.seen:
                raise BoundaryError('TOOL_ALREADY_USED', 422)
            self.seen.add(signature)
            result, public = self.perform(tool)
        except (BoundaryError, GiteaError, QuotaExceeded) as exc:
            code = 'ATTACHMENT_QUOTA' if isinstance(exc, QuotaExceeded) else exc.code
            result = public = {'type': kind, 'status': 'failed', 'code': code,
                              'summary': TOOL_ERRORS.get(code, TOOL_LABELS[kind] + '暂时无法完成。')}
        self.trace.append(public)
        self.observations.append(result)
        self.runner.save('processing', public['summary'])
        if self.emit is not None:
            self.emit('tool', public)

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
            file = self.runner.store.download(self.runner.user['id'], identifier,
                                              authorize=self.runner.authorize_attachment_source)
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
            if result['status'] == 'succeeded':
                if 'repository' in result:
                    self.runner.note_repository(result['repository'])
                for repo in result.get('repositories', []):
                    self.runner.note_repository(repo)
            summary = '已读取仓库信息。' if result['status'] == 'succeeded' else result['summary']
            return {'type': kind, 'result': result}, {'type': kind, 'status': result['status'], 'summary': summary}
        if kind == 'search_repository_code':
            return self.search_repository_code(tool)
        if kind == 'read_repository':
            return self.read_repository(tool, fields)
        if kind in ('repository_check_status', 'repository_diff_check'):
            return self.repository_check(tool)
        if kind == 'search_public_repositories':
            return self.search_public_repositories(tool)
        if kind == 'draft_file':
            if fields != {'type', 'name', 'content'}:
                raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
            name, content = tool['name'], tool['content']
            if (not isinstance(name, str) or not 0 < len(name) <= 160 or name in ('.', '..')
                    or any(not char.isprintable() or char in '/\\' for char in name)
                    or not isinstance(content, str) or not 0 < len(content.encode()) <= 16 * 1024):
                raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
            item, = self.runner.store.upload(
                self.runner.user['id'], [(name, content.encode())],
                source_repository_ids=self.runner.receipt.get('_source_repositories', ()),
            )
            public = {'type': kind, 'status': 'succeeded', 'summary': '已暂存生成的文件。',
                      'artifact': {**item, 'state': 'staged', 'available': True, 'content_shared': True}}
            return public, public
        if kind == 'web_search':
            value = tool.get('query')
            query = compact(value) if isinstance(value, str) else ''
            if fields != {'type', 'query'} or not 0 < len(query) <= 128 or query.casefold() not in self.message.casefold():
                raise BoundaryError('WEB_INVALID_QUERY', 422)
            if self.web is None or not self.web_key:
                raise BoundaryError('WEB_KEY_REQUIRED', 409)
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

    def search_public_repositories(self, tool):
        required = {'type', 'query'}
        if not required <= tool.keys() <= required | {'match', 'sort', 'minimum_stars', 'limit', 'language'}:
            raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
        for value in (tool['query'], tool.get('language', '')):
            if not isinstance(value, str) or compact(value).casefold() not in self.message.casefold():
                raise BoundaryError('PUBLIC_REPOSITORY_SEARCH_INVALID_QUERY', 422)
        result = self.public_search.search(tool['query'], **{key: tool[key] for key in tool.keys() - required})
        return result, result

    def search_repository_code(self, tool):
        required = {'type', 'repository', 'query'}
        target = tool.get('repository')
        if (not required <= tool.keys() <= required | {'ref', 'path', 'limit'}
                or not isinstance(target, str)):
            raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
        query = compact(tool['query']) if isinstance(tool['query'], str) else ''
        if (not 0 < len(query) <= 80 or not query.isprintable()
                or query.casefold() not in self.message.casefold()):
            raise BoundaryError('REPOSITORY_SEARCH_INVALID_QUERY', 422)
        path = tool.get('path', '')
        limit = tool.get('limit', 10)
        if not isinstance(path, str) or type(limit) is not int or not 1 <= limit <= 20:
            raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
        repo = self.read_target(target)
        result = self.runner.client.search_code(repo, tool.get('ref', 'HEAD'), query,
                                                path=path, limit=limit)
        self.runner.note_repository(repo)
        summary = '已检索 %d 个文件，找到 %d 处匹配。' % (
            result['files_scanned'], len(result['matches']))
        public = {'type': 'search_repository_code', 'status': 'succeeded', 'summary': summary,
                  'repository': repo, 'commit': result['commit'],
                  'matches': result['matches'], 'truncated': result['truncated']}
        return {**public, 'result': result}, public

    def read_repository(self, tool, fields):
        required = {'type', 'repository', 'path'}
        target = tool.get('repository')
        if not required <= fields <= required | {'ref', 'offset'} or not isinstance(target, str):
            raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
        repo = self.read_target(target)
        contents = self.runner.client.read_repository(repo, tool.get('ref', 'HEAD'), tool['path'], tool.get('offset', 0))
        self.runner.note_repository(repo)
        public = {'type': 'read_repository', 'status': 'succeeded', 'summary': '已读取指定仓库的内容。', 'repository': repo}
        return {**public, 'result': contents}, public

    def repository_check(self, tool):
        kind = tool['type']
        required = {'type', 'repository'}
        if kind == 'repository_diff_check':
            if set(tool) != required | {'base', 'head'}:
                raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
            repo = self.read_target(tool['repository'])
            result = repository_diff_check(self.runner.client, repo, tool['base'], tool['head'])
            summary = f'变更文本静态检查发现 {result["total_findings"]} 项问题。'
        else:
            if not required <= set(tool) <= required | {'ref'}:
                raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
            repo = self.read_target(tool['repository'])
            result = repository_check_status(self.runner.client, repo, tool.get('ref', 'HEAD'))
            summary = f'已查询该提交的 {result["total_count"]} 项检查记录。'
        self.runner.note_repository(repo)
        public = {'type': kind, 'status': 'succeeded', 'summary': summary, 'repository': repo, 'result': result}
        return public, public

    def read_target(self, target):
        if not isinstance(target, str):
            raise BoundaryError('MODEL_INVALID_RESPONSE', 502)
        client = self.runner.client
        if target == 'workspace' and self.runner.workspace is not None:
            return client.repo_by_id(self.runner.workspace)
        if target == 'previous' and self.runner.previous is not None and (
                self.runner.agent_mode is not None or re.search(r'刚才|上一轮|之前的仓库|previous repo', self.message, re.I)):
            return client.repo_by_id(self.runner.previous)
        if re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', target) and (
                self.runner.agent_mode is not None or re.search(
                    rf'(?<![\w./-]){re.escape(target)}(?![\w.-])', self.message, re.I | re.ASCII)):
            owner, name = target.split('/')
            return client.allowed_repo(client.repository(segment(owner), repository_segment(name)))
        raise BoundaryError('REPOSITORY_REFERENCE_REQUIRED', 422)
