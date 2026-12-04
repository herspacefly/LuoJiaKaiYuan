"""Validate model plans and persist outcomes from actual platform operations."""
import re
import time
from uuid import uuid4

from c03.app import BoundaryError
from luojia_gitea.client import GiteaError, repository_segment, segment

from .account import (ACCOUNT_ACTION_FIELDS, ACCOUNT_ACTION_NAMES, ACCOUNT_ERROR_SUMMARIES,
                      ACCOUNT_MUTATIONS, ACCOUNT_OPTIONAL, ACCOUNT_READ_FIELDS, perform_account_action,
                      prepare_account_action, read_account_action, validate_account_action)
from .ci_workflows import (CI_ACTION_FIELDS, CI_ACTION_NAMES, CI_ERROR_SUMMARIES, CI_RUN_MUTATIONS,
                           list_ci_workflows, perform_ci_action, prepare_ci_action, validate_ci_action)
from .award_actions import (AWARD_FIELDS, AWARD_MUTATIONS, AWARD_NAMES, AWARD_OPTIONAL,
                            prepare_award_action, read_award_action, validate_award_action, write_award_action)
from .collaboration import (COLLAB_ACTION_FIELDS, COLLAB_ACTION_NAMES, COLLAB_ADMIN_ONLY,
                            COLLAB_ERROR_SUMMARIES, COLLAB_MUTATIONS, COLLAB_OPTIONAL, COLLAB_PULL_ACCESS,
                            COLLAB_READ_FIELDS,
                            perform_collab_action, prepare_collab_action, read_collab_action,
                            validate_collab_action)
from .gitea import SHA, repo_path, repository_readable, summarize_diff, valid_ref
from .git_operations import GIT_ACTION_FIELDS, GIT_ACTION_NAMES, GIT_ERROR_SUMMARIES, perform_git_action, prepare_merge, validate_git_action
from .publish_review import (REVIEW_FIELDS, REVIEW_MUTATIONS, REVIEW_NAMES, REVIEW_OPTIONAL,
                             prepare_review_action, review_analysis, review_entry, review_read, review_write,
                             validate_review_action)
from .repository_admin import ADMIN_FIELDS, ADMIN_NAMES, perform_admin_action, prepare_admin_action, validate_admin_action
from .repository_file import (FILE_ACTION_FIELDS, FILE_CONTENT_FIELDS, FILE_ERROR_SUMMARIES, perform_file_action,
                              prepare_file_action, validate_file_action)
from .store import MissingAttachment
from .site_admin import (SITE_ADMIN_FIELDS, SITE_ADMIN_MUTATIONS, SITE_ADMIN_NAMES, prepare_site_admin,
                         read_site_admin, validate_site_admin_action, write_site_admin)
from .upstream_actions import (SYNC_ERRORS, SYNC_FIELDS, SYNC_MUTATIONS, SYNC_NAMES, prepare_sync,
                               start_sync, sync_status, validate_sync_action)
from .office_actions import (OFFICE_ERROR_SUMMARIES, OFFICE_FIELDS, OFFICE_MUTATIONS, OFFICE_NAMES,
                             OFFICE_OPTIONAL, office_page, perform_lfs_upload, prepare_lfs_upload,
                             validate_office_action)

ACTION_FIELDS = {
    'list_repositories': set(),
    'list_branches': {'repository'},
    'list_commits': {'repository'},
    'create_repository': {'name'},
    'associate_attachments': {'repository'},
    'compare_versions': {'repository', 'base', 'head'},
    **FILE_ACTION_FIELDS,
    'list_ci_workflows': {'repository'},
    **GIT_ACTION_FIELDS,
    **ADMIN_FIELDS,
    **CI_ACTION_FIELDS,
    **COLLAB_ACTION_FIELDS,
    **ACCOUNT_ACTION_FIELDS,
    **REVIEW_FIELDS,
    **AWARD_FIELDS,
    **SITE_ADMIN_FIELDS,
    **SYNC_FIELDS,
    **OFFICE_FIELDS,
}
ACTION_NAMES = {
    'list_repositories': '查询仓库', 'list_branches': '查询分支', 'list_commits': '查询提交',
    'create_repository': '创建私有仓库', 'associate_attachments': '关联附件', 'compare_versions': '比较版本',
    'create_repository_file': '在仓库创建文件', 'update_repository_file': '更新仓库文件',
    'list_ci_workflows': '列出仓库工作流',
    **GIT_ACTION_NAMES,
    **ADMIN_NAMES,
    **CI_ACTION_NAMES,
    **COLLAB_ACTION_NAMES,
    **ACCOUNT_ACTION_NAMES,
    **REVIEW_NAMES,
    **AWARD_NAMES,
    **SITE_ADMIN_NAMES,
    **SYNC_NAMES,
    **OFFICE_NAMES,
}
AGENT_MODES = ('read_only', 'workspace', 'full')
MUTATIONS = {'create_repository', 'associate_attachments', *FILE_ACTION_FIELDS, *OFFICE_MUTATIONS,
             *GIT_ACTION_FIELDS, *ADMIN_FIELDS,
             *CI_ACTION_FIELDS, *COLLAB_MUTATIONS, *ACCOUNT_MUTATIONS, *REVIEW_MUTATIONS, *SITE_ADMIN_MUTATIONS,
             *SYNC_MUTATIONS, *AWARD_MUTATIONS}
FULL_ONLY = {'create_repository', *ADMIN_FIELDS, *COLLAB_ADMIN_ONLY, *ACCOUNT_MUTATIONS,
             'decide_publish_request', 'retry_publish_analysis', 'decide_award_case', *SITE_ADMIN_MUTATIONS}
ERROR_SUMMARIES = {
    **SYNC_ERRORS,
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
    'AGENT_PERMISSION_DENIED': '当前权限模式不允许这项操作。',
    'WORKSPACE_WRITE_REQUIRED': '工作区模式下只能修改本对话选中的仓库。',
    'REPOSITORY_ADMIN_REQUIRED': '当前账号需要仓库管理员权限。',
    'DEFAULT_BRANCH_PROTECTION_REQUIRED': '当前默认分支受保护。新的默认分支必须具备分支保护。',
    'REPOSITORY_ADMIN_PERMISSION_PROTECTED': '该用户已有所有者或管理员权限。',
    'REPOSITORY_COLLABORATOR_NOT_DIRECT': '该用户没有可以撤销的直接协作者权限。',
    'REPOSITORY_APPROVAL_STALE': '目标状态已改变，请重新生成并检查操作。',
    'REVIEW_LINK_DISABLED': '发布审核暂未接入此工作台。',
    'REVIEW_LINK_UNAVAILABLE': '暂时无法连接发布审核服务。',
    'REVIEW_WRITE_UNVERIFIED': '审核服务未返回可核实的结果，请查询申请后再重试。',
    'PUBLICATION_UNVERIFIED': '暂时无法核实发布结果，请先查询仓库可见性和审核状态。',
    'REVIEW_MODEL_UNAVAILABLE': '管理员尚未配置自动静态审查模型。',
    'REVIEW_RETRY_UNAVAILABLE': '这份静态审查当前无法重试。',
    'REVIEW_REPOSITORY_CHANGED': '仓库提交已更新，请重新预览申请。',
    'REQUEST_STATE_CHANGED': '申请已更新，请重新读取审核记录。',
    'REVIEWER_REQUIRED': '当前操作需要站点审核员权限。',
    'SELF_REVIEW_FORBIDDEN': '审核员不能处理自己提交的申请。',
    'ALREADY_PENDING': '该仓库已有待审核申请。',
    'ALREADY_PUBLIC': '该仓库已公开。',
    'AWARDS_LINK_DISABLED': '获奖操作尚未接入此工作台。',
    'AWARDS_UNAVAILABLE': '暂时无法连接获奖服务。',
    'AWARDS_ACCESS_REQUIRED': '当前账号无权管理该仓库或处理这项获奖待办。',
    'AWARDS_STATE_CHANGED': '奖项或待办状态已改变，请重新读取。',
    'AWARDS_REJECTED': '获奖服务拒绝了操作，请核对奖项、说明与展示范围。',
    'AWARDS_RATE_LIMITED': '获奖操作过于频繁，请稍后重试。',
    'AWARDS_WRITE_UNVERIFIED': '获奖服务未返回可核实的结果，请查询状态后再重试。',
    'SITE_ADMIN_REQUIRED': '当前操作需要站点管理员权限。',
    'SITE_ADMIN_UNCONFIGURED': '工作台暂未接入站点管理 OAuth 应用。',
    'SITE_ADMIN_AUTH_REQUIRED': '请先连接站点管理权限，再重新发送指令。',
    'SITE_ADMIN_SELF_CHANGE': '请由另一位管理员处理当前账号。',
    'SITE_ADMIN_UNVERIFIED': '站点返回的账号状态还无法核实，请查询后再重试。',
    **COLLAB_ERROR_SUMMARIES,
    **ACCOUNT_ERROR_SUMMARIES,
    **GIT_ERROR_SUMMARIES,
    **FILE_ERROR_SUMMARIES,
    **CI_ERROR_SUMMARIES,
    **OFFICE_ERROR_SUMMARIES,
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
FILE_REQUEST_TARGET = (
    r'^[“"「]?\s*(?:(?:请(?:帮我)?|帮我)\s*)?在\s*'
    r'(?P<repo>我的仓库|当前仓库|当前工作区|这个仓库|所选仓库|`?[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+`?(?:\s*仓库)?)'
    r'\s*(?:里|中|内)?\s*'
)
FILE_REQUEST_PATH = r'(?P<path>`[^`\r\n]+`|[\w./-]+?)'
CREATE_FILE_REQUEST = re.compile(
    FILE_REQUEST_TARGET + r'(?:创建|新建|添加)\s*(?:一个\s*)?内容(?:为|是)\s*'
    r'(?P<content>.+)的\s*' + FILE_REQUEST_PATH + r'\s*文件\s*[。！!]?[”"“」]?$', re.S,
)
UPDATE_FILE_REQUEST = re.compile(
    FILE_REQUEST_TARGET + r'(?:将|把)\s*' + FILE_REQUEST_PATH +
    r'\s*(?:文件\s*)?(?:的内容\s*)?(?:改成|改为|修改为)\s*(?P<content>.*)$', re.S,
)
ATTACHMENT_FILE_REQUEST = re.compile(
    FILE_REQUEST_TARGET + r'用\s*(?:这个|所选|已选|上传的)?\s*附件\s*'
    r'(?P<operation>创建|新建|替换|更新)\s*' + FILE_REQUEST_PATH + r'\s*(?:文件)?[。！!]?\s*$',
)


def is_explicit_create(message, name):
    message = message.strip()
    return any((match := pattern.match(message)) and match[1] == name and CREATE_END.fullmatch(message[match.end():])
               for pattern in EXPLICIT_CREATE)


def explicit_file_action(message, *, workspace=None, previous=None, mode=None, attachments=()):
    for opening, closing in (('“', '”'), ('「', '」'), ('"', '"')):
        if len(message) >= 2 and message.startswith(opening) and message.endswith(closing):
            message = message[1:-1].strip()
            break
    match = CREATE_FILE_REQUEST.fullmatch(message)
    kind = 'create_repository_file'
    if match is None:
        kind = 'update_repository_file'
        match = UPDATE_FILE_REQUEST.fullmatch(message)
    if match is None and len(attachments) == 1:
        match = ATTACHMENT_FILE_REQUEST.fullmatch(message)
        if match is not None and match['operation'] in ('创建', '新建'):
            kind = 'create_repository_file'
    if match is None:
        return None
    target, path = match.group('repo', 'path')
    if '/' in target:
        target = target.removesuffix('仓库').strip().strip('`')
    elif target == '我的仓库' and workspace is None:
        target = 'previous' if previous is not None else 'mine' if mode == 'full' else 'workspace'
    else:
        target = 'workspace'
    action = {'type': kind, 'repository': target, 'path': path.strip('`')}
    if 'operation' in match.groupdict():
        if path in ('文件', '这个文件', '附件'):
            return None
        return {**action, 'attachment_id': attachments[0]}
    content = match['content'].strip()
    for opening, closing in (('“', '”'), ('「', '」'), ('"', '"'), ('`', '`')):
        if content.startswith(opening) and content.endswith(closing) and len(content) >= 2:
            content = content[1:-1]
            break
    return {**action, 'content': content}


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
            if kind in FILE_ACTION_FIELDS:
                optional = FILE_CONTENT_FIELDS | {'branch'}
            else:
                optional = ({'associate_attachments': {'attachment_ids'}, 'create_repository': {'initialize'},
                             'list_repositories': {'page'}, 'list_site_users': {'page'},
                             'run_workflow': {'inputs'}}.get(kind, set())
                            | COLLAB_OPTIONAL.get(kind, set()) | ACCOUNT_OPTIONAL.get(kind, set())
                            | REVIEW_OPTIONAL.get(kind, set()) | OFFICE_OPTIONAL.get(kind, set())
                            | AWARD_OPTIONAL.get(kind, set()))
            actual = set(action) - {'type'}
            if not fields <= actual <= fields | optional:
                raise ValueError()
            if kind == 'create_repository':
                if created:
                    raise ValueError()
                repository_segment(action['name'])
                if 'initialize' in action and type(action['initialize']) is not bool:
                    raise ValueError()
                created = True
            if 'page' in action and (type(action['page']) is not int or not 1 <= action['page'] <= 1000):
                raise ValueError()
            if 'repository' in fields:
                target = action['repository']
                if target == 'created' and not created:
                    raise ValueError()
                reserved = ('created', 'previous', 'workspace', 'mine') if kind in FILE_ACTION_FIELDS else (
                    'created', 'previous', 'workspace')
                if target not in reserved:
                    owner, name = target.split('/')
                    segment(owner)
                    repository_segment(name)
            if kind == 'compare_versions' and not all(valid_ref(action[field]) for field in ('base', 'head')):
                raise ValueError()
            if kind in GIT_ACTION_FIELDS:
                validate_git_action(action)
            if kind in ADMIN_FIELDS:
                validate_admin_action(action)
            if kind in FILE_ACTION_FIELDS:
                validate_file_action(action)
                if 'attachment_id' in action and action['attachment_id'] not in attachment_ids:
                    raise ValueError('unselected file attachment')
            if kind in CI_ACTION_FIELDS:
                validate_ci_action(action)
            if kind in COLLAB_ACTION_FIELDS:
                validate_collab_action(action)
            if kind in ACCOUNT_ACTION_FIELDS:
                validate_account_action(action)
            if kind in REVIEW_FIELDS:
                validate_review_action(action)
            if kind in AWARD_FIELDS:
                validate_award_action(action)
            if kind in SITE_ADMIN_FIELDS:
                validate_site_admin_action(action)
            if kind in SYNC_FIELDS:
                validate_sync_action(action)
            if kind in OFFICE_FIELDS:
                validate_office_action(action)
                if kind in OFFICE_MUTATIONS and action['attachment_id'] not in attachment_ids:
                    raise ValueError('unselected file attachment')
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
    if 'succeeded' in states or 'partial' in states:
        return 'partial', '已完成部分操作，请查看逐项回执。'
    if 'clarify' in states:
        return 'needs_input', '需要补充仓库名称。'
    return 'failed', '本轮操作未完成，请查看逐项回执。'


class TurnStopped(Exception):
    """The account requested a stop before the next step."""


class TurnRunner:
    def __init__(self, store, user, client, receipt, attachment_ids, previous, *, workspace=None, emit=None,
                 agent_mode=None):
        self.store = store
        self.user = user
        self.client = client
        self.receipt = receipt
        self.attachment_ids = attachment_ids
        self.previous = previous
        self.workspace = workspace
        self.agent_mode = agent_mode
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

    def note_repository(self, repo):
        repos = self.receipt.setdefault('_source_repositories', [])
        if repo['id'] not in repos:
            repos.append(repo['id'])

    def authorize_attachment_source(self, repository_id):
        if not repository_readable(self.client, repository_id):
            return False
        self.note_repository({'id': repository_id})
        return True

    def file_attachment(self, action):
        identifier = action.get('attachment_id')
        if identifier is None:
            return None
        if identifier not in self.attachment_ids:
            raise MissingAttachment()
        attachment = self.store.download(self.user['id'], identifier, authorize=self.authorize_attachment_source)
        if attachment is None:
            raise MissingAttachment()
        return attachment

    def prepare_mutation(self, action, *, attachment=None):
        kind = action['type']
        if self.agent_mode == 'read_only' or (kind in FULL_ONLY and self.agent_mode != 'full'):
            raise BoundaryError('AGENT_PERMISSION_DENIED', 403)
        if kind == 'create_repository':
            return None, None
        if kind in ACCOUNT_MUTATIONS:
            return None, prepare_account_action(self.client, action, self.user['login'])
        if kind in SITE_ADMIN_MUTATIONS:
            return None, prepare_site_admin(self.client, action)
        if kind in ('decide_publish_request', 'retry_publish_analysis'):
            expected = prepare_review_action(self.client, action)
            return expected['repository'], expected
        if kind == 'decide_award_case':
            return None, prepare_award_action(self.client, action)
        repo = self.action_repository(action, write=kind not in COLLAB_PULL_ACCESS and kind not in ADMIN_FIELDS)
        if repo is None:
            raise BoundaryError('REPOSITORY_REFERENCE_REQUIRED', 400)
        if self.agent_mode == 'workspace' and repo['id'] != self.workspace:
            raise BoundaryError('WORKSPACE_WRITE_REQUIRED', 403)
        expected = None
        if kind == 'merge_pull_request':
            expected = prepare_merge(self.client, repo, action)
        elif kind in COLLAB_MUTATIONS:
            expected = prepare_collab_action(self.client, repo, action)
        elif kind in ADMIN_FIELDS:
            expected = prepare_admin_action(self.client, repo, action)
        elif kind == 'submit_publish_request':
            expected = prepare_review_action(self.client, action, repo)
        elif kind == 'submit_award_claim':
            expected = prepare_award_action(self.client, action, repo)
        elif kind == 'start_upstream_sync':
            expected = prepare_sync(self.client, repo)
        elif kind in CI_RUN_MUTATIONS:
            expected = prepare_ci_action(self.client, repo, action)
        elif kind in OFFICE_MUTATIONS:
            source = self.file_attachment(action) if attachment is None else attachment
            expected = prepare_lfs_upload(self.client, repo, action, self.receipt['turn_id'], attachment=source)
        elif kind in FILE_ACTION_FIELDS:
            source = self.file_attachment(action) if attachment is None else attachment
            options = {'attachment': source} if source is not None else {}
            expected = prepare_file_action(self.client, repo, action, self.receipt['turn_id'], **options)
        return repo, expected

    def approval_preview(self, action, repo, expected):
        kind = action['type']
        details = {key: value for key, value in action.items() if key not in ('type', 'repository')}
        if kind == 'create_repository':
            details = {'owner': self.user['login'], 'private': True, **details}
        elif kind == 'associate_attachments':
            details = {'attachment_ids': action.get('attachment_ids', self.attachment_ids)}
        elif kind in FILE_ACTION_FIELDS or kind in OFFICE_MUTATIONS:
            details = expected
        elif kind == 'submit_publish_request':
            settings = expected['ai_review'] or {}
            details = {'summary': action['summary'], 'commit_sha': expected['commit_sha'],
                       'ai_review': bool(settings)}
            if settings:
                details.update(review_destination=settings['destination'], review_model=settings['model'])
        elif kind in SITE_ADMIN_MUTATIONS:
            details['before'] = {key: expected[key] for key in ('login', 'active', 'prohibit_login', 'is_admin')}
        elif kind == 'start_upstream_sync':
            details = {key: expected[key] for key in ('upstream_url', 'upstream_branch', 'target_branch')}
        elif expected is not None:
            details['before'] = expected
        return {'type': kind, 'summary': ACTION_NAMES[kind], 'details': details,
                **({'repository': repo} if repo is not None else {})}

    def run_in_mode(self, actions, *, approved=None):
        for index, action in enumerate(actions):
            self.check_active()
            kind = action['type']
            if kind in MUTATIONS:
                try:
                    if approved is None:
                        repo, expected = self.prepare_mutation(action)
                        approval_id = str(uuid4())
                        return self.save('needs_confirmation', '请核对并确认此项操作。',
                                         {'type': 'approve_action', 'approval_id': approval_id,
                                          'action': self.approval_preview(action, repo, expected)},
                                         {'approval_id': approval_id, 'action': action, 'remaining': actions[index + 1:],
                                          'repository': repo, 'expected': expected, 'agent_mode': self.agent_mode,
                                          'attachment_ids': self.attachment_ids, 'previous': self.previous,
                                          'workspace': self.workspace})
                    else:
                        result = self.execute_approved(action, approved)
                except (BoundaryError, GiteaError, MissingAttachment) as exc:
                    result = self.action_failure(kind, exc)
            else:
                result = self.perform(action)
            approved = None
            self.receipt['actions'].append(result)
            self.save('processing', '正在处理。')
            if self.emit is not None:
                self.emit('tool', {key: result[key] for key in ('type', 'status', 'summary')})
            if kind in MUTATIONS and result['status'] != 'succeeded':
                break
        return self.finish()

    def execute_approved(self, action, approved):
        kind = action['type']
        attachment = self.file_attachment(action) if kind in FILE_ACTION_FIELDS or kind in OFFICE_MUTATIONS else None
        options = {'attachment': attachment} if attachment is not None else {}
        repo, expected = self.prepare_mutation(action, **options)
        if repo != approved['repository'] or expected != approved['expected']:
            raise BoundaryError('REPOSITORY_APPROVAL_STALE', 409)
        self.check_active()
        if kind in ACCOUNT_MUTATIONS:
            return perform_account_action(self.client, action, expected, self.user['login'])
        if kind in SITE_ADMIN_MUTATIONS:
            user = write_site_admin(self.client, action, expected)
            return action_result(kind, 'succeeded', '已更新并核实账号状态。', site_users=[user])
        if kind == 'start_upstream_sync':
            task = start_sync(self.client, repo, expected, approved['approval_id'])
            return action_result(kind, 'succeeded', '已提交并排队，等待上游同步结果。', repository=repo,
                                 upstream_sync=task)
        if kind == 'retry_publish_analysis':
            repo, report = review_analysis(self.client, action)
            return action_result(kind, 'succeeded', '已重新排队，等待静态审查。', repository=repo,
                                 publish_analysis=report)
        if kind in REVIEW_MUTATIONS:
            entry = review_entry(review_write(self.client, action, expected, repo))
            return action_result(kind, 'succeeded', '已保存发布审核记录。', repository=repo, publish_requests=[entry])
        if kind in AWARD_MUTATIONS:
            result = write_award_action(self.client, action, expected, repo)
            return action_result(kind, 'succeeded', '已保存获奖记录。', awards_data=result,
                                 **({'repository': repo} if repo else {}))
        if kind in COLLAB_MUTATIONS:
            return perform_collab_action(self.client, repo, action, expected, login=self.user['login'])
        if kind in GIT_ACTION_FIELDS:
            return perform_git_action(self.client, repo, action, expected=expected)
        if kind in ADMIN_FIELDS:
            return perform_admin_action(self.client, repo, action, expected)
        if kind in FILE_ACTION_FIELDS:
            return perform_file_action(self.client, repo, action, expected, **options)
        if kind in OFFICE_MUTATIONS:
            return perform_lfs_upload(self.client, repo, action, expected, attachment=attachment)
        if kind in CI_ACTION_FIELDS:
            return perform_ci_action(self.client, repo, action, expected=expected)
        if kind == 'create_repository':
            return self.create(action['name'], initialize=action.get('initialize', False))
        return self.associate(action, repo)

    def run(self, actions, *, explicit_name=None, confirmed_name=None):
        if any(action['type'] in MUTATIONS - {'create_repository', 'associate_attachments'} or action.get('initialize')
               for action in actions):
            raise BoundaryError('AGENT_PERMISSION_DENIED', 403)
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
        return self.finish()

    def finish(self):
        status, summary = completed_status(self.receipt['actions'])
        if status == 'succeeded' and any(tool['status'] != 'succeeded' for tool in self.receipt.get('tools', [])):
            status, summary = 'partial', '平台操作已完成，部分工具未完成。'
        next_step = None
        if status == 'unknown':
            next_step = {'type': 'check_repository', 'message': '请先查询目标仓库，核对结果后再重试。'}
        elif any(result.get('code') == 'REPOSITORY_REFERENCE_REQUIRED' for result in self.receipt['actions']):
            next_step = {'type': 'clarify', 'message': '请选择工作区，或在完整权限模式下提供所有者/仓库。'}
        elif any(result.get('code') == 'AGENT_PERMISSION_DENIED' for result in self.receipt['actions']):
            if self.receipt.get('plan_mode'):
                next_step = {'type': 'agent_permission', 'message': '本轮采用计划模式，操作未执行。可继续询问计划步骤。'}
            else:
                next_step = {'type': 'agent_permission', 'message': '可在指令前加「执行：」，或在输入框下方选择操作权限。'}
        elif any(result.get('code') == 'WORKSPACE_WRITE_REQUIRED' for result in self.receipt['actions']):
            next_step = {'type': 'clarify', 'message': '请选择要修改的仓库作为工作区，再发一次。'}
        return self.save(status, summary, next_step)

    def perform(self, action):
        kind = action['type']
        try:
            return self.execute(action)
        except (MissingAttachment, BoundaryError, GiteaError) as exc:
            return self.action_failure(kind, exc)

    def action_failure(self, kind, exc):
        if isinstance(exc, MissingAttachment):
            code = 'ATTACHMENT_NOT_FOUND'
        elif isinstance(exc, BoundaryError):
            code = exc.code
        else:
            code = exc.code if exc.status not in (403, 404) else 'NOT_FOUND'
            if code == 'RESPONSE_TOO_LARGE' and kind == 'compare_versions':
                code = 'DIFF_TOO_LARGE'
        if code in ('REVIEW_WRITE_UNVERIFIED', 'PUBLICATION_UNVERIFIED', 'SITE_ADMIN_UNVERIFIED',
                    'SYNC_SUBMISSION_UNKNOWN', 'AWARDS_WRITE_UNVERIFIED'):
            status = 'unknown'
        else:
            status = 'clarify' if code == 'REPOSITORY_REFERENCE_REQUIRED' else 'failed'
        return action_result(kind, status, ACTION_NAMES[kind] + '：' + error_message(code), code=code)

    def execute(self, action):
        kind = action['type']
        if kind == 'create_repository':
            return self.create(action['name'])
        if kind == 'list_repositories':
            page = action.get('page', 1)
            raw, headers = self.client.request('GET', '/user/repos', params={'limit': 20, 'page': page})
            if not isinstance(raw, list) or len(raw) > 20:
                raise GiteaError('INVALID_REPOSITORY_LIST')
            repos = [self.client.repo_info(item) for item in raw]
            return action_result(kind, 'succeeded', f'找到 {len(repos)} 个可访问的仓库。', page=page,
                                 repositories=repos, more='rel="next"' in headers.get('link', '') or len(raw) == 20)
        if kind in ACCOUNT_READ_FIELDS:
            return read_account_action(self.client, action, self.user['login'])
        if kind in SITE_ADMIN_FIELDS and kind not in SITE_ADMIN_MUTATIONS:
            users = read_site_admin(self.client, action)
            return action_result(kind, 'succeeded', f'找到 {len(users)} 个站点账号。', site_users=users)
        if kind == 'get_upstream_sync':
            task = sync_status(self.client, action['task_id'])
            return action_result(kind, 'succeeded', '已查询上游同步任务。', upstream_sync=task)
        if kind == 'get_publish_analysis':
            repo, report = review_analysis(self.client, action)
            return action_result(kind, 'succeeded', '已读取静态审查状态。', repository=repo,
                                 publish_analysis=report)
        if kind in REVIEW_FIELDS and kind not in REVIEW_MUTATIONS:
            entries = [review_entry(row) for row in review_read(self.client, action)]
            return action_result(kind, 'succeeded', f'找到 {len(entries)} 条发布审核记录。', publish_requests=entries)
        if kind in AWARD_FIELDS and kind not in AWARD_MUTATIONS:
            repo = self.action_repository(action) if 'repository' in action else None
            if repo is None and 'repository' in action:
                raise BoundaryError('REPOSITORY_REFERENCE_REQUIRED', 400)
            result = read_award_action(self.client, action, repo)
            return action_result(kind, 'succeeded', '已读取获奖记录。', awards_data=result,
                                 **({'repository': repo} if repo else {}))
        repo = self.action_repository(action, write=kind == 'associate_attachments')
        if repo is None:
            return action_result(kind, 'skipped', '建库尚未确认完成，已跳过这一步。', code='DEPENDENCY_INCOMPLETE')
        if kind in OFFICE_FIELDS and kind not in OFFICE_MUTATIONS:
            page = office_page(self.client, repo, action)
            summary = '已核对目标分支和上传权限。' if kind == 'open_lfs_upload' else '已找到文档。'
            return action_result(kind, 'succeeded', summary, repository=repo, **page)
        if kind in COLLAB_READ_FIELDS:
            return read_collab_action(self.client, repo, action)
        path = repo_path(repo)
        if kind == 'list_ci_workflows':
            return action_result(kind, 'succeeded', '已列出仓库的工作流。', repository=repo,
                                 **list_ci_workflows(self.client, repo))
        if kind == 'associate_attachments':
            return self.associate(action, repo)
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

    def action_repository(self, action, *, write=False):
        source = action['repository']
        if source == 'mine':
            if self.agent_mode == 'full' and action['type'] in FILE_ACTION_FIELDS:
                rows, headers = self.client.request('GET', '/user/repos', params={'limit': 2, 'page': 1})
                if not isinstance(rows, list) or len(rows) > 2:
                    raise GiteaError('INVALID_REPOSITORY_LIST')
                if (len(rows) == 1 and headers.get('x-total-count', '1') == '1'
                        and 'rel="next"' not in headers.get('link', '')):
                    repo = self.client.allowed_repo(rows[0], write=write)
                    if repo['owner'].casefold() == self.user['login'].casefold():
                        return self.client.repo_by_id(repo['id'], write=write)
            raise BoundaryError('REPOSITORY_REFERENCE_REQUIRED', 400)
        if source == 'created':
            created = next((r.get('repository') for r in self.receipt['actions']
                            if r['type'] == 'create_repository' and r['status'] == 'succeeded'), None)
            if created is None:
                return None
            return self.client.repo_by_id(created['id'], write=write)
        elif source in ('previous', 'workspace'):
            repository_id = self.previous if source == 'previous' else self.workspace
            if repository_id is None:
                raise BoundaryError('REPOSITORY_REFERENCE_REQUIRED', 400)
            return self.client.repo_by_id(repository_id, write=write)
        else:
            owner, name = source.split('/')
            return self.client.allowed_repo(self.client.repository(owner, name), write=write)

    def associate(self, action, repo):
        ids = action.get('attachment_ids', self.attachment_ids)
        if not ids:
            raise MissingAttachment()
        metadata = self.store.associate(self.user['id'], ids, repo['id'], authorize=self.authorize_attachment_source)
        attachments = [{**item, 'state': 'staged', 'available': True} for item in metadata]
        return action_result(action['type'], 'succeeded', f'{len(attachments)} 个附件已暂存，未提交到仓库。',
                             repository=repo, attachments=attachments)

    def create(self, name, *, initialize=False):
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
                                      payload={'name': name, 'private': True, 'auto_init': initialize})[0]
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
                    or raw.get('empty') is not (not initialize) or (returned_id is not None and returned_id != repo['id'])):
                raise GiteaError('CREATE_READBACK_MISMATCH')
        except (BoundaryError, GiteaError):
            return action_result(kind, 'unknown', f'暂时无法核实私有仓库 {name} 的创建结果。',
                                 name=name, code='CREATE_UNVERIFIED')
        if returned_id is None:
            return action_result(kind, 'unknown', '已查到同名私有空仓库，暂时无法确认它是否由本次操作创建。',
                                 name=name, repository=repo, code='CREATE_UNVERIFIED', verification='observed')
        summary = '已创建并初始化私有仓库。' if initialize else '已创建并核实私有空仓库。'
        return action_result(kind, 'succeeded', summary, repository=repo,
                             verification='confirmed')
