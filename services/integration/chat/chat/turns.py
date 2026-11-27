"""Validate model plans and persist outcomes from actual platform operations."""
import re
import time

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, repository_segment, segment

from .gitea import SHA, repo_path, summarize_diff, valid_ref
from .store import MissingAttachment

ACTION_FIELDS = {
    'list_repositories': set(),
    'list_branches': {'repository'},
    'list_commits': {'repository'},
    'create_repository': {'name'},
    'associate_attachments': {'repository'},
    'compare_versions': {'repository', 'base', 'head'},
}
ACTION_NAMES = {
    'list_repositories': '查询仓库', 'list_branches': '查询分支', 'list_commits': '查询提交',
    'create_repository': '创建私有仓库', 'associate_attachments': '关联附件', 'compare_versions': '比较版本',
}
ERROR_SUMMARIES = {
    'MODEL_UNAVAILABLE': '模型暂时无法响应，请稍后再试。',
    'MODEL_KEY_REJECTED': '模型服务拒绝了 API Key，请在模型设置里检查。',
    'MODEL_RATE_LIMITED': '模型请求达到限额，请稍后再试。',
    'MODEL_INVALID_RESPONSE': '模型没有返回可执行的结果，请换一种说法再试。',
    'MODEL_PROVIDER_UNAVAILABLE': '当前模型提供方不可用，请更新模型设置。',
    'MODEL_ENDPOINT_REJECTED': '模型地址必须可通过公开 HTTPS 访问。',
    'MODEL_ENDPOINT_REDIRECT': '模型地址发生跳转，请填写最终的 API 地址。',
    'AGENT_STEP_LIMIT': '本轮已达到工具步骤或时间上限。请缩小任务范围后继续。',
    'MODEL_NOT_CONFIGURED': '请先配置模型。',
    'ATTACHMENT_NOT_FOUND': '附件已过期、被移除或不可访问。',
    'REPOSITORY_EXISTS': '同名仓库已存在。',
    'CREATE_REJECTED': '平台拒绝了建库请求，请核对名称和账号的建库权限。',
    'NOT_FOUND': '目标不存在或当前账号无权访问。',
    'WORKSPACE_UNAVAILABLE': '当前工作区不可访问。请选择可访问的仓库并开启新对话。',
    'DIFF_TOO_LARGE': '本次变更超出了可显示的大小。',
    'REPOSITORY_REFERENCE_REQUIRED': '请提供明确的仓库名称。',
}
NAME = r'([A-Za-z0-9_.-]{1,100})'
CREATE_PREFIX = r'^(?:请(?:帮我)?|帮我)?\s*(?:创建|新建|建)\s*'
EXPLICIT_CREATE = (
    re.compile(CREATE_PREFIX + r'(?:一个\s*)?私有仓库\s*[“"`：:「]?\s*' + NAME + r'(?![A-Za-z0-9_.-])(?=$|\s|[”"`」，。；,;])'),
    re.compile(CREATE_PREFIX + r'(?:一个\s*)?(?:叫|名为)\s*[“"`「]?\s*' + NAME + r'\s*[”"`」]?\s*的?\s*私有仓库'),
    re.compile(r'^\s*(?:please\s+)?create\s+(?:a\s+)?private\s+(?:repository|repo)\s+(?:named\s+)?' + NAME + r'(?=$|\s|[,;])', re.I),
)
ATTACHMENTS = r'(?:(?:这|那)?(?:些|[0-9一二两三四五]+个)?|所选|已选)附件'
ASSOCIATION_COMMAND = fr'(?:关联{ATTACHMENTS}|把{ATTACHMENTS}关联(?:上|起来)?)'
CREATE_END = re.compile(fr'\s*[”"`」]?\s*(?:[，,；;]\s*(?:并(?:且)?\s*)?{ASSOCIATION_COMMAND})?[。！!]?')


def is_explicit_create(message, name):
    message = message.strip()
    return any((match := pattern.match(message)) and match[1] == name and CREATE_END.fullmatch(message[match.end():])
               for pattern in EXPLICIT_CREATE)


def error_message(code):
    return ERROR_SUMMARIES.get(code, '操作暂时无法完成。')


def version_list(raw, kind, limit):
    try:
        if not isinstance(raw, list) or len(raw) > limit:
            raise ValueError()
        if kind == 'branches':
            items = [{'name': item['name'], 'sha': item['commit']['id']} for item in raw]
            if not all(isinstance(item['name'], str) and 0 < len(item['name']) <= 1024 for item in items):
                raise ValueError()
        else:
            items = [{'sha': item['sha'], 'subject': item['commit']['message'].split('\n', 1)[0][:200]}
                     for item in raw]
        if not all(isinstance(item['sha'], str) and SHA.fullmatch(item['sha']) for item in items):
            raise ValueError()
    except (KeyError, TypeError, AttributeError, ValueError):
        raise GiteaError('INVALID_VERSION_LIST') from None
    return items


def validate_plan(plan, attachment_ids):
    try:
        if set(plan) in ({'reply'}, {'question'}):
            field = next(iter(plan))
            value = plan[field]
            if not isinstance(value, str) or not 0 < len(value.strip()) <= (260 if field == 'question' else 4000):
                raise ValueError()
            return plan
        actions = plan.get('actions')
        if set(plan) != {'actions'} or not isinstance(actions, list) or not 1 <= len(actions) <= 4:
            raise ValueError()
        created = False
        for action in actions:
            if not isinstance(action, dict) or not isinstance(action.get('type'), str):
                raise ValueError()
            kind = action['type']
            fields = ACTION_FIELDS[kind]
            optional = {'attachment_ids'} if kind == 'associate_attachments' else set()
            actual = set(action) - {'type'}
            if not fields <= actual <= fields | optional:
                raise ValueError()
            if kind == 'create_repository':
                if created:
                    raise ValueError()
                repository_segment(action['name'])
                created = True
            if 'repository' in fields:
                target = action['repository']
                if target == 'created' and not created:
                    raise ValueError()
                if target not in ('created', 'previous', 'workspace'):
                    owner, name = target.split('/')
                    segment(owner)
                    repository_segment(name)
            if kind == 'compare_versions' and not all(valid_ref(action[field]) for field in ('base', 'head')):
                raise ValueError()
            if 'attachment_ids' in action:
                ids = action['attachment_ids']
                if (not isinstance(ids, list) or not 1 <= len(ids) <= 5
                        or not all(isinstance(i, str) and i in attachment_ids for i in ids)
                        or len(set(ids)) != len(ids)):
                    raise ValueError()
    except (KeyError, AttributeError, TypeError, ValueError, GiteaError):
        raise BoundaryError('MODEL_INVALID_RESPONSE', 502) from None
    return plan


def action_result(kind, status, summary, **data):
    return {'type': kind, 'status': status, 'summary': summary, **data}


def completed_status(actions):
    states = {action['status'] for action in actions}
    if 'unknown' in states:
        return 'unknown', '有操作结果未知，请查看逐项回执。'
    if states == {'succeeded'}:
        return 'succeeded', f'已完成 {len(actions)} 项操作。'
    if 'succeeded' in states:
        return 'partial', '已完成部分操作，请查看逐项回执。'
    if 'clarify' in states:
        return 'needs_input', '需要补充仓库名称。'
    return 'failed', '本轮操作未完成，请查看逐项回执。'


class TurnStopped(Exception):
    """The account requested a stop before the next step."""


class TurnRunner:
    def __init__(self, store, user, client, receipt, attachment_ids, previous, *, workspace=None, emit=None):
        self.store = store
        self.user = user
        self.client = client
        self.receipt = receipt
        self.attachment_ids = attachment_ids
        self.previous = previous
        self.workspace = workspace
        self.emit = emit
        self.next_stop_check = 0

    def check_active(self, *, delta=False):
        now = time.monotonic()
        if delta and now < self.next_stop_check:
            return
        if self.store.stop_requested(self.user['id'], self.receipt['turn_id']) is True:
            raise TurnStopped
        self.next_stop_check = now + 0.5

    def stop(self):
        actions = self.receipt['actions']
        statuses = {item['status'] for item in actions + self.receipt.get('tools', [])}
        if 'unknown' in statuses:
            return self.save('unknown', '已停止后续步骤，存在尚未核实的操作。',
                             {'type': 'check_repository', 'message': '请先查询目标仓库核实结果。'})
        if 'succeeded' in statuses:
            return self.save('partial', '已停止后续步骤。已完成的操作保留在回执中。')
        return self.save('stopped', '已停止。')

    def save(self, status, summary, next_step=None, pending=None):
        self.receipt.update(status=status, summary=summary, next_step=next_step)
        self.store.save_turn(self.user['id'], self.receipt, pending)
        return self.receipt

    def run(self, actions, *, explicit_name=None, confirmed_name=None):
        creation = next((action['name'] for action in actions if action['type'] == 'create_repository'), None)
        created_target = (self.user['login'] + '/' + creation).casefold() if creation else None
        for index, action in enumerate(actions):
            self.check_active()
            kind = action['type']
            if kind == 'create_repository' and action['name'] not in (explicit_name, confirmed_name):
                name = action['name']
                return self.save('needs_confirmation', '请确认要创建的私有仓库。',
                                 {'type': 'confirm_create', 'name': name, 'message': f'创建私有仓库 {name}？'},
                                 {'name': name, 'actions': actions[index:], 'attachment_ids': self.attachment_ids,
                                  'previous': self.previous,
                                  **({'workspace': self.workspace} if self.workspace is not None else {})})
            if created_target and action.get('repository', '').casefold() == created_target:
                action = {**action, 'repository': 'created'}
            self.save('processing', '正在处理。')
            if self.emit is not None:
                self.emit('tool', action_result(kind, 'processing', f'正在{ACTION_NAMES[kind]}。'))
            self.check_active()
            result = self.perform(action)
            self.receipt['actions'].append(result)
            self.save('processing', '正在处理。')
            if self.emit is not None:
                self.emit('tool', {key: result[key] for key in ('type', 'status', 'summary')})
        status, summary = completed_status(self.receipt['actions'])
        if status == 'succeeded' and any(tool['status'] != 'succeeded' for tool in self.receipt.get('tools', [])):
            status, summary = 'partial', '平台操作已完成，部分工具未完成。'
        next_step = None
        if status == 'unknown':
            next_step = {'type': 'check_repository', 'message': '请先查询仓库，核对结果后再发送新的建库指令。'}
        elif any(result.get('code') == 'REPOSITORY_REFERENCE_REQUIRED' for result in self.receipt['actions']):
            next_step = {'type': 'clarify', 'message': '你想操作哪个仓库？请提供所有者和仓库名称。'}
        return self.save(status, summary, next_step)

    def perform(self, action):
        kind = action['type']
        try:
            return self.execute(action)
        except MissingAttachment:
            code = 'ATTACHMENT_NOT_FOUND'
        except BoundaryError as exc:
            code = exc.code
        except GiteaError as exc:
            code = exc.code if exc.status not in (403, 404) else 'NOT_FOUND'
            if code == 'RESPONSE_TOO_LARGE' and kind == 'compare_versions':
                code = 'DIFF_TOO_LARGE'
        status = 'clarify' if code == 'REPOSITORY_REFERENCE_REQUIRED' else 'failed'
        return action_result(kind, status, ACTION_NAMES[kind] + '：' + error_message(code), code=code)

    def execute(self, action):
        kind = action['type']
        if kind == 'create_repository':
            return self.create(action['name'])
        if kind == 'list_repositories':
            raw, headers = self.client.request('GET', '/user/repos', params={'limit': 20, 'page': 1})
            if not isinstance(raw, list) or len(raw) > 20:
                raise GiteaError('INVALID_REPOSITORY_LIST')
            repos = [self.client.repo_info(item) for item in raw]
            return action_result(kind, 'succeeded', f'找到 {len(repos)} 个可访问的仓库。',
                                 repositories=repos, more='rel="next"' in headers.get('link', ''))
        source = action['repository']
        if source == 'created':
            created = next((r.get('repository') for r in self.receipt['actions']
                            if r['type'] == 'create_repository' and r['status'] == 'succeeded'), None)
            if created is None:
                return action_result(kind, 'skipped', '建库尚未确认完成，已跳过这一步。', code='DEPENDENCY_INCOMPLETE')
            repo = self.client.repo_by_id(created['id'], write=kind == 'associate_attachments')
        elif source in ('previous', 'workspace'):
            repository_id = self.previous if source == 'previous' else self.workspace
            if repository_id is None:
                raise BoundaryError('REPOSITORY_REFERENCE_REQUIRED', 400)
            repo = self.client.repo_by_id(repository_id, write=kind == 'associate_attachments')
        else:
            owner, name = source.split('/')
            repo = self.client.allowed_repo(self.client.repository(owner, name), write=kind == 'associate_attachments')
        path = repo_path(repo)
        if kind == 'associate_attachments':
            ids = action.get('attachment_ids', self.attachment_ids)
            if not ids:
                raise MissingAttachment()
            metadata = self.store.associate(self.user['id'], ids, repo['id'])
            attachments = [{**item, 'state': 'staged', 'available': True} for item in metadata]
            return action_result(kind, 'succeeded', f'{len(attachments)} 个附件已暂存，未提交到仓库。',
                                 repository=repo, attachments=attachments)
        if kind == 'list_branches':
            raw = self.client.get(path + '/branches', limit=20, page=1)
            branches = version_list(raw, 'branches', 20)
            return action_result(kind, 'succeeded', f'找到 {len(branches)} 个分支。',
                                 repository=repo, branches=branches)
        if kind == 'list_commits':
            raw = self.client.get(path + '/commits', limit=10, page=1)
            commits = version_list(raw, 'commits', 10)
            return action_result(kind, 'succeeded', f'找到 {len(commits)} 条近期提交。',
                                 repository=repo, commits=commits)
        base = self.client.resolve(repo, action['base'])
        head = self.client.resolve(repo, action['head'])
        comparison = summarize_diff(self.client.diff(repo, base, head))
        comparison.update(base_sha=base, head_sha=head)
        return action_result(kind, 'succeeded', f'已比较两个版本，共 {len(comparison["files"])} 个变更文件。',
                             repository=repo, comparison=comparison)

    def create(self, name):
        kind = 'create_repository'
        login = self.user['login']
        try:
            self.client.repository(login, name)
        except GiteaError as exc:
            if exc.status != 404:
                raise
        else:
            raise BoundaryError('REPOSITORY_EXISTS', 409)
        returned_id = None
        try:
            raw = self.client.request('POST', '/user/repos',
                                      payload={'name': name, 'private': True, 'auto_init': False})[0]
            returned_id = self.client.repo_info(raw)['id']
        except GiteaError as exc:
            if exc.status == 409:
                raise BoundaryError('REPOSITORY_EXISTS', 409) from None
            if exc.status in (400, 401, 403, 404, 422, 429):
                raise BoundaryError('CREATE_REJECTED', exc.status) from None
        try:
            raw = self.client.repository(login, name)
            repo = self.client.allowed_repo(raw, write=True)
            if (repo['private'] is not True or raw['owner'].get('id') != self.user['id']
                    or repo['owner'].casefold() != login.casefold() or repo['name'].casefold() != name.casefold()
                    or raw.get('empty') is not True or (returned_id is not None and returned_id != repo['id'])):
                raise GiteaError('CREATE_READBACK_MISMATCH')
        except (BoundaryError, GiteaError):
            return action_result(kind, 'unknown', f'暂时无法核实私有仓库 {name} 的创建结果。',
                                 name=name, code='CREATE_UNVERIFIED')
        if returned_id is None:
            return action_result(kind, 'unknown', '已查到同名私有空仓库，暂时无法确认它是否由本次操作创建。',
                                 name=name, repository=repo, code='CREATE_UNVERIFIED', verification='observed')
        return action_result(kind, 'succeeded', '已创建并核实私有空仓库。', repository=repo,
                             verification='confirmed')
