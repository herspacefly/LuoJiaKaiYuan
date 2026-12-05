'use strict';

const API = '/platform/api/v1/review';
const STAGE_TEXT = {
  submitted: '提交申请',
  resubmitted: '修改后重新提交',
  league_approved: '分团委审核通过',
  party_approved: '分党委审核通过',
  originator_approved: '原创者审核通过',
  originator_confirmed: '原作者本人提交时确认',
  campus_approved: '智慧校园部审核通过',
  approved: '审核通过',
  published: '公开发布',
  merged: '已合入默认分支',
  rejected: '审核驳回',
  withdrawn: '提交人撤回',
};
const STAGE_LABEL = {
  league: '分团委审核',
  party: '分党委审核',
  originator: '原创者审核',
  campus: '智慧校园部审核',
};
const KIND_TEXT = { publish: '新仓库发布', branch_update: '分支更新' };
const STATUS_TEXT = { pending: '待审核', approved: '已通过', rejected: '已驳回', withdrawn: '已撤回' };
const ERROR_TEXT = {
  REQUEST_STATE_CHANGED: '这条申请已更新。请刷新后查看最新进度。',
  REVIEW_REPOSITORY_CHANGED: '代码分支已更新。请联系提交人撤回本轮申请并提交最新版本。',
  REVIEW_ROUND_NEEDS_RESUBMIT: '这条旧申请需要由提交人撤回，再按新版流程提交。',
  REPOSITORY_CONTENT_DENIED: '这个文件含有受保护的内容。',
  REPOSITORY_CONTENT_UNSUPPORTED: '这个文件格式无法在线预览。',
  REPOSITORY_CONTENT_TOO_LARGE: '这个文件超出了在线预览大小。',
  ROLE_LOCKED: '站点管理员固定为智慧校园部。',
  USER_NOT_FOUND: '找不到此用户，请核对用户名。',
  DESCRIPTION_REQUIRED: '仓库简介为空。请先到仓库设置补全简介，再提交发布申请。',
  BRANCH_PROTECTION_FAILED: '未能为默认分支建立保护。请确认当前是站点管理员账号后重试。',
  BRANCH_PROTECTION_WEAK: '默认分支已有一条较弱的保护规则，请先在仓库设置中停用后重试。',
  PUBLICATION_FAILED: '公开切换失败，仓库仍是私有状态。可稍后在审核记录中重试。',
  PUBLICATION_UNVERIFIED: '已请求公开，但回读仍为私有。可稍后在审核记录中重试。',
  MERGE_FAILED: '分支合入失败。可稍后在审核记录中重试。',
};

let csrf = '';
let user = null;
let repos = [];
let submitTarget = null;
let submitKind = 'publish';
let submitBranch = '';
let aiProfile = null;
let aiPreview = null;
let detailRequestId = null;
let candidateLoad = 0;
let selectedClaim = null;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (key === 'class') node.className = value;
    else if (key === 'dataset') Object.assign(node.dataset, value);
    else if (key.startsWith('on')) node.addEventListener(key.slice(2).toLowerCase(), value);
    else node.setAttribute(key, value);
  }
  for (const child of children) {
    if (child === null || child === undefined) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function stamp(seconds) {
  if (!seconds) return '—';
  const date = new Date(seconds * 1000);
  const pad = (n) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ` +
         `${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function showState(node, text, kind) {
  node.hidden = false;
  node.className = 'state' + (kind ? ' ' + kind : '');
  node.textContent = text;
}

function hideState(node) {
  node.hidden = true;
  node.textContent = '';
}

async function call(path, options = {}) {
  const init = { credentials: 'same-origin', headers: {}, ...options };
  if (init.body !== undefined) {
    if (!user || await window.LuojiaAssistant.readAccount() !== String(user.id)) {
      reconnect();
      throw new Error('ACCOUNT_CHANGED');
    }
    init.headers['Content-Type'] = 'application/json';
    init.headers['X-CSRF-Token'] = csrf;
  }
  const response = await fetch(path, init);
  if (response.status === 401) {
    reconnect();
    throw new Error('UNAUTHENTICATED');
  }
  let payload = null;
  try { payload = await response.json(); } catch (error) { payload = null; }
  if (!response.ok) {
    const code = payload && payload.error ? payload.error.code : 'HTTP_' + response.status;
    const error = new Error(code);
    error.code = code;
    throw error;
  }
  return payload;
}

function reconnect() {
  const state = document.getElementById('whoami');
  state.textContent = '正在重新连接珞珈开源账号…';
  document.querySelector('.review-layout').inert = true;
  try {
    const key = 'luojia-review:reconnect';
    if (Number(sessionStorage.getItem(key)) > Date.now()) {
      state.textContent = '暂时无法核对账号，请返回工作台后重试。';
      return;
    }
    sessionStorage.setItem(key, String(Date.now() + 120_000));
  } catch {
    state.textContent = '暂时无法核对账号，请返回工作台后重试。';
    return;
  }
  window.location.replace('/review/');
}

function fail(node, error) {
  const message = ERROR_TEXT[error.code] ||
    '操作失败：' + (error.code || error.message || '未知错误') + '。请刷新后重试。';
  showState(node, message, 'error');
}

function badge(status) {
  if (!status) return el('span', { class: 'badge none' }, '未提交');
  return el('span', { class: 'badge ' + status }, STATUS_TEXT[status] || status);
}

function resumeRepositorySubmission(user) {
  const key = 'luojia-review:repository-submission';
  let target;
  try {
    target = JSON.parse(sessionStorage.getItem(key) || 'null');
    sessionStorage.removeItem(key);
  } catch {
    return false;
  }
  const name = /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;
  if (!target || target.account !== String(user.id) || !Number.isSafeInteger(target.until) ||
      target.until <= Date.now() || target.until > Date.now() + 5 * 60_000 ||
      typeof target.owner !== 'string' || typeof target.name !== 'string' ||
      !name.test(target.owner) || !name.test(target.name)) return false;

  const location = '/' + encodeURIComponent(target.owner) + '/' + encodeURIComponent(target.name);
  window.location.replace(location + '?review=prepare-publication');
  return true;
}

async function boot() {
  try {
    const [payload, account] = await Promise.all([call(`${API}/session`), window.LuojiaAssistant.readAccount()]);
    if (account !== String(payload.user.id)) {
      reconnect();
      return;
    }
    try { sessionStorage.removeItem('luojia-review:reconnect'); }
    catch { /* The verified session remains usable when tab storage is disabled. */ }
    user = payload.user;
    csrf = payload.csrf_token;
    aiProfile = payload.ai_review;
    if (resumeRepositorySubmission(user)) return;
    document.dispatchEvent(new CustomEvent('luojia:review-session', { detail: payload }));
  } catch (error) {
    if (error.message !== 'UNAUTHENTICATED') {
      document.getElementById('whoami').textContent = '暂时无法核对当前账号，请刷新页面重试。';
    }
    return;
  }
  const roleText = user.role === 'campus' ? '智慧校园部（站点管理员）' :
    (user.role === 'league' ? '分团委审核人' : (user.role === 'party' ? '分党委审核人' : '普通用户'));
  document.getElementById('whoami').textContent = '当前账号：' + user.login + ' · ' + roleText;
  const canReview = user.can_review === true || user.is_admin ||
    user.role === 'league' || user.role === 'party';
  if (canReview) {
    document.getElementById('tab-publish').hidden = false;
    document.getElementById('tab-branch').hidden = false;
    document.getElementById('reviewer-name-publish').textContent = user.login + '（' + roleText + '）';
  }
  if (user.is_admin) {
    document.getElementById('tab-members').hidden = false;
    document.getElementById('review-model-settings').hidden = false;
    document.getElementById('backfill-protection').hidden = false;
    void loadMembers();
  }
  await loadRepos();
}

async function verifyVisibleAccount() {
  if (!user) return;
  try {
    if (await window.LuojiaAssistant.readAccount() !== String(user.id)) reconnect();
  } catch {
    document.getElementById('whoami').textContent = '暂时无法核对当前账号，请刷新页面重试。';
  }
}

window.addEventListener('pageshow', event => { if (event.persisted) void verifyVisibleAccount(); });
window.addEventListener('focus', () => void verifyVisibleAccount());

async function loadRepos() {
  const state = document.getElementById('mine-state');
  const table = document.getElementById('mine-table');
  table.hidden = true;
  showState(state, '加载中…');
  try {
    const payload = await call(`${API}/repositories`);
    repos = payload.repositories;
  } catch (error) {
    return fail(state, error);
  }
  if (!repos.length) {
    return showState(state, '你还没有仓库。先在首页新建仓库，再回来提交发布申请。', 'empty');
  }
  hideState(state);
  const body = table.querySelector('tbody');
  body.replaceChildren();
  for (const repo of repos) {
    const status = repo.review ? repo.review.status : null;
    const actions = el('td');
    if (repo.private && repo.can_submit && (status === null || ['rejected', 'withdrawn'].includes(status))) {
      actions.append(el('button', {
        class: 'primary', type: 'button',
        onClick: () => openSubmit(repo, 'publish'),
      }, repo.review ? '重新提交' : '申请发布'));
    }
    if (!repo.private && repo.can_update && status !== 'pending') {
      actions.append(el('button', {
        class: 'primary', type: 'button',
        onClick: () => openSubmit(repo, 'branch_update'),
      }, '申请分支更新'));
    }
    if (repo.review && repo.review.request_id) {
      actions.append(el('button', {
        class: 'ghost', type: 'button',
        onClick: () => openDetail(repo.review.request_id),
      }, '查看进度'));
    }
    body.append(el('tr', {},
      el('td', {}, el('a', { href: `/${repo.owner}/${repo.name}` }, `${repo.owner}/${repo.name}`)),
      el('td', {}, repo.private ? '私有' : '公开'),
      el('td', {}, badge(status)),
      actions));
  }
  table.hidden = false;
}

async function openSubmit(repo, kind) {
  submitTarget = repo;
  submitKind = kind;
  submitBranch = '';
  const branchField = document.getElementById('submit-branch-field');
  const select = document.getElementById('submit-branch');
  document.getElementById('submit-title').textContent =
    (kind === 'branch_update' ? '申请分支更新：' : '提交发布申请：') + `${repo.owner}/${repo.name}`;
  document.getElementById('submit-summary').value = '';
  document.getElementById('submit-hint').textContent = '';
  document.getElementById('submit-form').hidden = false;
  branchField.hidden = kind !== 'branch_update';
  select.replaceChildren();
  if (kind === 'branch_update') {
    document.getElementById('submit-hint').textContent = '正在读取分支…';
    try {
      const payload = await call(`${API}/repositories/${encodeURIComponent(repo.owner)}/` +
        `${encodeURIComponent(repo.name)}/branches`);
      const options = payload.branches.filter((branch) => branch.name !== payload.default);
      if (!options.length) {
        document.getElementById('submit-hint').textContent = '没有可合入的非默认分支，请先在仓库中创建分支。';
      }
      for (const branch of options) {
        select.append(el('option', { value: branch.name }, branch.name));
      }
      submitBranch = options.length ? options[0].name : '';
    } catch (error) {
      document.getElementById('submit-hint').textContent = '读取分支失败：' + (error.code || error.message);
    }
    select.onchange = () => { submitBranch = select.value; };
  }
  document.getElementById('submit-summary').focus();
  loadSubmissionPreview(repo, kind);
}

async function loadSubmissionPreview(repo, kind) {
  const scope = document.getElementById('submit-ai-scope');
  scope.hidden = true;
  document.getElementById('submit-ai-consent').checked = false;
  aiPreview = null;
  if (kind !== 'publish' || !aiProfile) return;
  try {
    const path = '/repositories/' + encodeURIComponent(repo.owner) + '/' +
      encodeURIComponent(repo.name) + '/submission-preview';
    const preview = await call(API + path);
    if (submitTarget !== repo || submitKind !== 'publish' || !preview.ai_review || !preview.commit_sha) return;
    aiPreview = preview;
    const { destination, model } = preview.ai_review;
    document.getElementById('submit-ai-disclosure').textContent =
      '允许将提交 ' + preview.commit_sha.slice(0, 12) + ' 中符合规则且通过本地预检的源码发送给 ' +
      model + '（' + destination + '）做静态审查。范围包括源码、代码相关配置和文档，总大小上限 192 KiB。审查建议仅审核员可见。';
    scope.hidden = false;
  } catch (error) {
    if (submitTarget === repo) {
      document.getElementById('submit-hint').textContent = '暂时无法准备 AI 审查，仍可提交发布申请。';
    }
  }
}

async function submitRequest() {
  if (!submitTarget) return;
  const hint = document.getElementById('submit-hint');
  const summary = document.getElementById('submit-summary').value.trim();
  if (submitKind === 'branch_update' && !submitBranch) {
    hint.textContent = '请选择要提交审核的更新分支。';
    return;
  }
  if (!summary) {
    hint.textContent = '请填写发布说明，便于审核员判断。';
    return;
  }
  const button = document.getElementById('submit-confirm');
  button.disabled = true;
  hint.textContent = '提交中…';
  try {
    const payloadBody = { owner: submitTarget.owner, name: submitTarget.name, summary };
    if (submitKind === 'branch_update') {
      payloadBody.kind = 'branch_update';
      payloadBody.branch = submitBranch;
    }
    if (submitKind === 'publish' && aiPreview && document.getElementById('submit-ai-consent').checked) {
      payloadBody.expected_commit_sha = aiPreview.commit_sha;
      payloadBody.ai_review_consent = aiPreview.ai_review.consent_id;
    }
    const payload = await call(`${API}/requests`, {
      method: 'POST',
      body: JSON.stringify(payloadBody),
    });
    document.getElementById('submit-form').hidden = true;
    hint.className = 'hint success';
    hint.textContent = '申请已提交，已进入分团委审核环节。可在下方审核记录中查看进度。';
    await loadRepos();
    openDetail(payload.request.id);
  } catch (error) {
    if (submitTarget && ['REVIEW_REPOSITORY_CHANGED', 'REVIEW_AI_CONSENT_CHANGED'].includes(error.code)) {
      await loadSubmissionPreview(submitTarget, submitKind);
    }
    hint.textContent = '提交失败：' + (error.code || error.message);
  } finally {
    button.disabled = false;
  }
}

function renderStages(request) {
  const node = document.getElementById('detail-stages');
  const sequence = request.kind === 'branch_update'
    ? [['submitted', '提交申请'], ['league', '分团委'], ['party', '分党委'],
       ['originator', '原创者'], ['campus', '智慧校园部'], ['done', '合入']]
    : [['submitted', '提交申请'], ['league', '分团委'], ['party', '分党委'],
       ['campus', '智慧校园部'], ['done', '公开发布']];
  const current = request.status === 'approved' ? 'done' :
    (request.status === 'pending' && !request.needs_resubmit ? request.stage : null);
  const currentIndex = current ? sequence.findIndex(([key]) => key === current) : -1;
  const completed = new Set(request.events.map((event) => event.stage));
  const confirmed = completed.has('originator_confirmed');
  node.replaceChildren();
  sequence.forEach(([key, label], index) => {
    const passed = key === 'submitted' ? completed.has('submitted') || completed.has('resubmitted') :
      completed.has(key + '_approved') || (key === 'originator' && confirmed);
    const state = current === 'done' || passed || (currentIndex >= 0 && index < currentIndex) ? 'done' :
      (index === currentIndex ? 'active' : '');
    node.append(el('li', { class: state, dataset: { stage: key } },
      key === 'originator' && confirmed ? '原作者本人已确认' : label));
  });
}

async function openDetail(requestId) {
  const panel = document.getElementById('detail');
  const timeline = document.getElementById('detail-timeline');
  detailRequestId = requestId;
  candidateLoad += 1;
  document.getElementById('detail-ai-review').hidden = true;
  for (const id of ['detail-actions', 'detail-action-state', 'detail-candidate']) {
    document.getElementById(id).hidden = true;
  }
  panel.hidden = false;
  timeline.replaceChildren(el('li', {}, el('span', { class: 'meta' }, '加载中…')));
  try {
    const request = await call(`${API}/requests/${requestId}`);
    if (detailRequestId !== requestId) return;
    document.getElementById('detail-title').textContent =
      `审核记录：${request.repo.owner}/${request.repo.name}`;
    const stageText = request.needs_resubmit ? '旧版申请，需按新流程重提' :
      (request.status === 'pending' ? (STAGE_LABEL[request.stage] || request.stage) :
        (STATUS_TEXT[request.status] || request.status));
    document.getElementById('detail-meta').textContent =
      `提交人 ${request.submitter.login} · ${KIND_TEXT[request.kind] || request.kind} · ${stageText}` +
      (request.branch ? ` · 分支 ${request.branch} → ${request.base_branch}` : '') +
      (request.originator ? ` · 原创者 ${request.originator}` : '') +
      (request.decided_by ? ` · 最终处理人 ${request.decided_by}` : '') +
      (request.attempts > 1 ? ` · 第 ${request.attempts} 次提交` : '');
    renderStages(request);
    renderRoundActions(request);
    timeline.replaceChildren();
    for (const event of request.events) {
      timeline.append(el('li', {},
        el('div', { class: 'stage' }, STAGE_TEXT[event.stage] || event.stage),
        el('div', { class: 'meta' }, `${event.actor} · ${stamp(event.created_at)}`),
        event.note ? el('div', { class: 'note' }, event.note) : null));
    }
    if (!request.events.length) {
      timeline.append(el('li', {}, el('span', { class: 'meta' }, '暂无记录')));
    }
    panel.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' });
    if (user.is_admin && request.kind === 'publish') loadStaticReview(requestId);
  } catch (error) {
    if (detailRequestId === requestId) {
      timeline.replaceChildren(el('li', {}, el('span', { class: 'meta' }, '读取失败：' + error.code)));
    }
  }
}

function renderRoundActions(request) {
  const actions = document.getElementById('detail-actions');
  actions.replaceChildren();
  if (request.can_view_candidate) {
    actions.append(el('button', { type: 'button', class: 'ghost',
      onClick: () => loadCandidate(request.id, '') }, '查看待审版本'));
  }
  if (request.previous_request_id) {
    actions.append(el('button', { type: 'button', class: 'ghost',
      onClick: () => openDetail(request.previous_request_id) }, '查看上一轮记录'));
  }
  if (user.is_admin && request.effect && request.effect.status !== 'applied') {
    const retry = el('button', { type: 'button', class: 'primary',
      onClick: () => retryEffect(request, retry) }, '重试发布/合入');
    actions.append(retry);
  }
  if (request.can_withdraw) {
    const button = el('button', { type: 'button', class: 'danger',
      onClick: () => withdrawRound(request, button) }, '撤回申请');
    actions.append(button);
  }
  actions.hidden = !actions.childElementCount;
}

async function retryEffect(request, button) {
  const state = document.getElementById('detail-action-state');
  button.disabled = true;
  showState(state, '正在重试…');
  try {
    await call(`${API}/requests/${request.id}/effect`, { method: 'POST', body: '{}' });
    await loadRepos();
    if (detailRequestId === request.id) {
      await openDetail(request.id);
      showState(state, '已完成发布/合入，审核记录已补齐。', 'success');
    }
  } catch (error) {
    if (detailRequestId === request.id) fail(state, error);
  } finally {
    button.disabled = false;
  }
}

async function withdrawRound(request, button) {
  if (!window.confirm('撤回后，本轮的版本和审核历史会保留。确认撤回？')) return;
  const state = document.getElementById('detail-action-state');
  button.disabled = true;
  showState(state, '正在撤回…');
  try {
    await call(`${API}/requests/${request.id}/withdraw`, {
      method: 'POST', body: JSON.stringify({version: request.updated_at}),
    });
    await loadRepos();
    if (detailRequestId === request.id) {
      await openDetail(request.id);
      showState(state, '已撤回。你可以在我的发布里重新提交。', 'success');
    }
  } catch (error) {
    if (detailRequestId === request.id) fail(state, error);
  } finally {
    button.disabled = false;
  }
}

async function loadCandidate(requestId, path, offset = 0) {
  const load = ++candidateLoad;
  const panel = document.getElementById('detail-candidate');
  showState(panel, '正在读取提交版本…');
  const params = new URLSearchParams({path, offset});
  try {
    const content = await call(`${API}/requests/${requestId}/candidate?${params}`);
    if (detailRequestId !== requestId || candidateLoad !== load) return;
    const heading = el('p', {class: 'hint'}, '待审版本 ', el('code', {}, content.commit),
      content.path ? ' · ' + content.path : '');
    panel.className = '';
    panel.replaceChildren(heading);
    if (path) panel.append(el('button', {type: 'button', class: 'ghost',
      onClick: () => loadCandidate(requestId, path.split('/').slice(0, -1).join('/'))}, '返回上一级'));
    if (content.type === 'directory') {
      const entries = content.entries.map((entry) => el('li', {}, el('button', {
        type: 'button', class: 'ghost',
        onClick: () => loadCandidate(requestId, path ? path + '/' + entry.name : entry.name),
      }, entry.name + (entry.type === 'dir' ? '/' : ''))));
      panel.append(entries.length ? el('ul', {}, ...entries) :
        el('p', {class: 'hint'}, '这个目录中没有可预览的文件。'));
    } else {
      panel.append(el('pre', {}, content.content));
    }
    if (content.next_offset != null) panel.append(el('button', {type: 'button', class: 'ghost',
      onClick: () => loadCandidate(requestId, path, content.next_offset)}, '下一页'));
  } catch (error) {
    if (detailRequestId !== requestId || candidateLoad !== load) return;
    if (error.code === 'NOT_FOUND') {
      showState(panel, '当前账号无法读取这个仓库的待审文件。', 'error');
    } else {
      fail(panel, error);
    }
  }
}

const AI_STATUS = {
  not_requested: '本次申请未授权 AI 审查',
  queued: '等待 AI 审查',
  running: '正在生成审查建议',
  skipped: '没有可审查的源码',
  failed: 'AI 审查未完成',
  partial: 'AI 审查完成部分批次',
  succeeded: 'AI 审查建议',
};
const AI_SEVERITY = { high: '高', medium: '中', low: '低' };

async function loadStaticReview(requestId, retry = false) {
  const box = document.getElementById('detail-ai-review');
  const path = API + '/requests/' + requestId + '/ai-review';
  box.hidden = false;
  box.className = '';
  box.replaceChildren(el('p', { class: 'hint' }, '读取 AI 审查…'));
  try {
    const status = await call(path, retry ? { method: 'POST', body: '{}' } : {});
    if (detailRequestId !== requestId) return;
    const content = [el('h3', {}, AI_STATUS[status.status] || 'AI 审查状态未知')];
    if (status.commit) content.push(el('p', { class: 'hint' }, '源提交 ', el('code', {}, status.commit)));
    if (status.error) content.push(el('p', { class: 'hint' }, status.error));
    if (status.result) {
      const { coverage, findings, model } = status.result;
      content.push(el('p', { class: 'hint' }, (model || '静态检查') + ' · 预检 ' +
        coverage.files + ' 个源码文件 · 完成 ' + coverage.batches_completed + '/' +
        coverage.batches_total + ' 批 · 排除 ' + coverage.excluded_entries + ' 项 · 供人工审核参考'));
      for (const finding of findings) {
        content.push(el('div', { class: 'review-ai-finding' },
          el('strong', {}, finding.title + ' · ' + AI_SEVERITY[finding.severity]),
          el('p', {}, el('code', {}, finding.path + ':' + finding.line)),
          el('p', {}, finding.recommendation)));
      }
      if (!findings.length && status.status === 'succeeded') {
        content.push(el('p', { class: 'hint' }, '模型未在此次审查范围内报告问题。'));
      }
      if (status.result.findings_truncated) {
        content.push(el('p', { class: 'hint' }, '报告已达到建议条数上限。'));
      }
    }
    if (status.retryable) content.push(el('button', { type: 'button', class: 'ghost',
      onClick: () => loadStaticReview(requestId, true) }, '重试审查'));
    if (status.status === 'queued' || status.status === 'running') {
      content.push(el('button', { type: 'button', class: 'ghost',
        onClick: () => loadStaticReview(requestId) }, '刷新审查状态'));
    }
    box.replaceChildren(...content);
  } catch (error) {
    if (detailRequestId === requestId) fail(box, error);
  }
}

let currentPendingKind = 'publish';

function pendingElements(kind) {
  return kind === 'branch'
    ? { state: 'branch-state', table: 'branch-table' }
    : { state: 'publish-state', table: 'publish-table' };
}

async function loadPending(kind = 'publish') {
  currentPendingKind = kind;
  const ids = pendingElements(kind);
  const state = document.getElementById(ids.state);
  const table = document.getElementById(ids.table);
  table.hidden = true;
  showState(state, '加载中…');
  let payload;
  try {
    payload = await call(`${API}/pending`);
  } catch (error) {
    return fail(state, error);
  }
  const requests = payload.requests.filter((request) =>
    kind === 'branch' ? request.kind === 'branch_update' : request.kind !== 'branch_update');
  if (!requests.length) {
    return showState(state, kind === 'branch'
      ? '当前没有待你处理的分支更新申请。'
      : '当前没有待你处理的新仓库发布申请。', 'empty');
  }
  hideState(state);
  const body = table.querySelector('tbody');
  body.replaceChildren();
  for (const request of requests) {
    const actions = el('td');
    actions.append(el('button', {
      class: 'ghost', type: 'button',
      onClick: () => openDetail(request.id),
    }, '查看'));
    const canAct = request.can_act === true ||
      (request.can_act === undefined && user.is_admin === true);
    if (canAct) {
      actions.append(' ');
      actions.append(el('button', {
        class: 'primary', type: 'button',
        onClick: () => decide(request, 'approved'),
      }, kind === 'branch' ? (request.stage === 'campus' ? '通过并合入' : '通过') : '通过'));
      actions.append(' ');
      actions.append(el('button', {
        class: 'danger', type: 'button',
        onClick: () => decide(request, 'rejected'),
      }, '驳回'));
    } else {
      actions.append(el('span', { class: 'hint' }, '等待' + (STAGE_LABEL[request.stage] || request.stage)));
    }
    const cells = [el('td', {}, `${request.repo.owner}/${request.repo.name}`)];
    if (kind === 'branch') cells.push(el('td', {}, request.branch || '—'));
    cells.push(
      el('td', {}, STAGE_LABEL[request.stage] || request.stage || '—'),
      el('td', {}, request.submitter.login),
      actions);
    body.append(el('tr', {}, ...cells));
  }
  table.hidden = false;
}

async function loadMembers() {
  const state = document.getElementById('members-state');
  const list = document.getElementById('member-claims');
  list.replaceChildren(el('p', { class: 'hint' }, '加载中…'));
  hideState(state);
  let payload;
  try {
    payload = await call(`${API}/roles`);
  } catch (error) {
    list.replaceChildren();
    return fail(state, error);
  }
  const claims = payload.pending_claims || [];
  if (!claims.length) {
    list.replaceChildren(el('p', { class: 'hint' }, '没有待核验的成员申请。'));
    return;
  }
  list.replaceChildren(...claims.map((entry) => el('div', { class: 'role-row' },
    el('span', {}, `${entry.login} · 申请${entry.role_label}`),
    el('span', { class: 'role-actions' },
      el('button', {
        class: 'primary', type: 'button',
        onClick: () => saveRole({ user_id: entry.user_id, role: entry.role }, entry.login),
      }, '授予' + entry.role_label),
      el('button', {
        class: 'ghost', type: 'button',
        onClick: () => {
          selectedClaim = entry;
          document.getElementById('role-login').value = entry.login;
          document.getElementById('role-kind').value = entry.role;
          document.getElementById('role-status').textContent = '已选中申请人，可调整审核级别。编辑用户名后将按填写的账号授予。';
        },
      }, '手动处理')))));
}

async function saveRole(grant, login) {
  const status = document.getElementById('role-status');
  status.textContent = `正在授予 ${login}…`;
  try {
    const { role } = await call(`${API}/roles`, { method: 'POST', body: JSON.stringify(grant) });
    status.textContent = `已授予 ${role.login} ${role.role_label}。`;
    await loadMembers();
    return true;
  } catch (error) {
    status.textContent = '授予失败：' + (ERROR_TEXT[error.code] || error.code || error.message);
    return false;
  }
}

async function decide(request, decision) {
  const final = request.stage === 'campus';
  const label = decision === 'rejected' ? '驳回申请' :
    (final ? (request.kind === 'branch_update' ? '通过并合入默认分支' : '通过并公开发布') : '通过并进入下一环节');
  const note = window.prompt(`${label}：${request.repo.owner}/${request.repo.name}\n` +
    (decision === 'rejected' ? '请填写驳回意见（必填，作者可见）：' : '审核意见（可选）：'), '');
  if (note === null) return;
  if (decision === 'rejected' && !note.trim()) {
    window.alert('驳回必须填写意见。');
    return;
  }
  try {
    const payload = await call(`${API}/requests/${request.id}/decision`, {
      method: 'POST',
      body: JSON.stringify({ decision, note: note.trim(), version: request.updated_at }),
    });
    await loadPending(currentPendingKind);
    await loadRepos();
    await openDetail(payload.request.id);
    if (payload.request.next_stage) {
      window.alert('已通过，当前进入：' + (STAGE_LABEL[payload.request.next_stage] || payload.request.next_stage));
    }
  } catch (error) {
    window.alert('操作失败：' + (error.code || error.message));
  }
}

async function grantRole(event) {
  event.preventDefault();
  const input = document.getElementById('role-login');
  const login = input.value.trim();
  const role = document.getElementById('role-kind').value;
  if (!login) return;
  const claim = selectedClaim;
  const target = claim?.login === login ? { user_id: claim.user_id } : { login };
  if (await saveRole({ ...target, role }, login) && selectedClaim === claim && input.value.trim() === login) {
    input.value = '';
    selectedClaim = null;
  }
}

async function queryRecords(event) {
  event.preventDefault();
  const owner = document.getElementById('records-owner').value.trim();
  const name = document.getElementById('records-name').value.trim();
  const state = document.getElementById('records-state');
  const list = document.getElementById('records-list');
  list.replaceChildren();
  if (!owner || !name) {
    showState(state, '请填写仓库所有者和仓库名。', 'error');
    return;
  }
  showState(state, '查询中…');
  let payload;
  try {
    payload = await call(`${API}/repositories/${encodeURIComponent(owner)}/${encodeURIComponent(name)}/history`);
  } catch (error) {
    return fail(state, error);
  }
  if (!payload.requests.length) {
    return showState(state, '该仓库还没有发布审核记录。', 'empty');
  }
  hideState(state);
  for (const request of payload.requests) {
    const node = el('div', { class: 'detail' },
      el('div', { class: 'panel-head' },
        el('h2', {}, `${request.repo.owner}/${request.repo.name} · ${STATUS_TEXT[request.status] || request.status}`),
        el('span', { class: 'meta' }, `提交人 ${request.submitter.login} · ${stamp(request.created_at)}`),
        el('button', {type: 'button', class: 'ghost', onClick: () => openDetail(request.id)}, '查看本轮')),
      el('ol', { class: 'timeline' },
        ...request.events.map((entry) => el('li', {},
          el('div', { class: 'stage' }, STAGE_TEXT[entry.stage] || entry.stage),
          el('div', { class: 'meta' }, `${entry.actor} · ${stamp(entry.created_at)}`),
          entry.note ? el('div', { class: 'note' }, entry.note) : null))));
    list.append(node);
  }
}

function bindTabs() {
  const tabs = [...document.querySelectorAll('.tab')];
  for (const tab of tabs) {
    tab.addEventListener('click', () => {
      for (const other of tabs) {
        const selected = other === tab;
        other.classList.toggle('active', selected);
        other.setAttribute('aria-selected', String(selected));
        other.tabIndex = selected ? 0 : -1;
      }
      for (const panel of document.querySelectorAll('.panel')) {
        panel.classList.toggle('active', panel.dataset.panel === tab.dataset.tab);
        panel.hidden = panel.dataset.panel !== tab.dataset.tab;
      }
      if (tab.dataset.tab === 'publish') loadPending('publish');
      if (tab.dataset.tab === 'branch') loadPending('branch');
      if (tab.dataset.tab === 'members') loadMembers();
    });
    tab.addEventListener('keydown', (event) => {
      const visible = tabs.filter((item) => !item.hidden);
      const current = visible.indexOf(tab);
      const next = { ArrowLeft: current - 1, ArrowRight: current + 1, Home: 0, End: visible.length - 1 }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      const target = visible[(next + visible.length) % visible.length];
      target.focus();
      if (target !== tab) target.click();
    });
  }
}

async function backfillProtection() {
  const button = document.getElementById('backfill-protection');
  const state = document.getElementById('publish-state');
  button.disabled = true;
  showState(state, '正在为已发布仓库补建分支保护…');
  try {
    const result = await call(`${API}/effects/backfill`, { method: 'POST', body: '{}' });
    showState(state, `已检查 ${result.checked} 个仓库，补建 ${result.protected} 个，失败 ${result.failed} 个。`,
      result.failed ? 'error' : 'success');
  } catch (error) {
    fail(state, error);
  } finally {
    button.disabled = false;
  }
}

document.addEventListener('DOMContentLoaded', () => {
  bindTabs();
  document.getElementById('reload-mine').addEventListener('click', loadRepos);
  document.getElementById('reload-publish').addEventListener('click', () => loadPending('publish'));
  document.getElementById('backfill-protection').addEventListener('click', backfillProtection);
  document.getElementById('reload-branch').addEventListener('click', () => loadPending('branch'));
  document.getElementById('reload-members').addEventListener('click', loadMembers);
  document.getElementById('submit-confirm').addEventListener('click', submitRequest);
  document.getElementById('submit-cancel').addEventListener('click', () => {
    submitTarget = null;
    document.getElementById('submit-form').hidden = true;
  });
  document.getElementById('detail-close').addEventListener('click', () => {
    detailRequestId = null;
    document.getElementById('detail').hidden = true;
  });
  document.getElementById('records-form').addEventListener('submit', queryRecords);
  document.getElementById('role-form').addEventListener('submit', grantRole);
  document.getElementById('role-login').addEventListener('input', () => { selectedClaim = null; });
  document.addEventListener('luojia:review-model-saved', async () => {
    try {
      const payload = await call(API + '/session');
      aiProfile = payload.ai_review;
      if (submitTarget) loadSubmissionPreview(submitTarget, submitKind);
    } catch (error) {
      aiProfile = null;
    }
  });
  boot();
});
