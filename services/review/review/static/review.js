'use strict';

const API = '/platform/api/v1/review';
const STAGE_TEXT = {
  submitted: '提交申请',
  resubmitted: '修改后重新提交',
  approved: '审核通过',
  published: '公开发布',
  rejected: '审核驳回',
  author_submission: '原作者本人提交',
};
const PHASE_TEXT = { branch_youth: '分团委', branch_party: '分党委', original_author: '原创者',
  campus_final: '智慧校园部' };
const STATUS_TEXT = { pending: '待审核', approved: '已通过', rejected: '已驳回',
  awaiting_publication: '审核通过 · 待系统发布', withdrawn: '已撤回', needs_resubmit: '需按新流程重新提交' };

function eventLabel(stage) {
  const phase = stage.replace(/_(pass|reject)$/, '');
  if (PHASE_TEXT[phase]) return PHASE_TEXT[phase] + (stage.endsWith('_pass') ? '通过' : '驳回');
  return STAGE_TEXT[stage] || STATUS_TEXT[stage] || stage;
}

function requestStatus(item) {
  return PHASE_TEXT[item.phase] && item.status === 'pending'
    ? '待' + PHASE_TEXT[item.phase] + '审核' : STATUS_TEXT[item.status] || item.status;
}

let csrf = '';
let user = null;
let repos = [];
let submitTarget = null;
let aiProfile = null;
let aiPreview = null;
let detailRequestId = null;
let staged = false;
let stagedPreview = null;
let canReview = false;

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

const REVIEW_ERRORS = {
  REVIEW_TARGET_UNASSIGNED: '这个仓库尚未配置多级审核。',
  REVIEW_AUTHOR_REQUIRED: '请先登记原作者并由本人确认。',
  REVIEW_PRIVATE_SOURCE_REQUIRED: '请选择独立的私有候选仓库。',
  REVIEW_CANDIDATE_UNAVAILABLE: '无法读取已绑定的待审版本，请检查仓库和访问权限。',
  REVIEW_REPOSITORY_CHANGED: '版本发生了变化，请重新核对。',
  REVIEW_TARGET_CHANGED: '已发布版本发生了变化，请重新提交。',
  REVIEW_STAGE_REQUIRED: '当前账号无法处理这一环节。',
  REVIEW_AUTHOR_SCHOOL_ROLE: '请选择没有承担本仓库学校审核职责的原作者。',
  REVIEW_DISTINCT_REVIEWER_REQUIRED: '该账号已处理过前面的审核环节。',
  ALREADY_PENDING: '该仓库已有一轮审核在进行。',
};

function reviewError(error) {
  const code = error.code || error.message;
  return REVIEW_ERRORS[code] || code || '未知错误';
}

function fail(node, error) {
  showState(node, '操作失败：' + reviewError(error), 'error');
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
    staged = payload.staged === true;
    canReview = payload.can_review === true;
    if (staged) showStagedStart();
    if (resumeRepositorySubmission(user)) return;
    document.dispatchEvent(new CustomEvent('luojia:review-session', { detail: payload }));
  } catch (error) {
    if (error.message !== 'UNAUTHENTICATED') {
      document.getElementById('whoami').textContent = '暂时无法核对当前账号，请刷新页面重试。';
    }
    return;
  }
  document.getElementById('whoami').textContent = '当前账号：' + user.login + (user.is_admin ? '（审核员）' : '');
  if (staged ? canReview : user.is_admin) {
    document.getElementById('tab-review').hidden = false;
    document.getElementById('reviewer-name').textContent = user.login;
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
  if (staged) void loadMyRequests();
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
    const maySubmit = staged
      ? repo.staged && ((!repo.private) || repo.can_admin)
      : repo.private && repo.can_submit;
    if (maySubmit && (!repo.review || !['pending', 'awaiting_publication'].includes(status))) {
      actions.append(el('button', {
        class: 'primary', type: 'button',
        onClick: () => openSubmit(repo),
      }, repo.review && ['rejected', 'withdrawn', 'needs_resubmit'].includes(status) ? '重新提交' : (repo.private ? '申请发布' : '申请更新')));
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

function openSubmit(repo) {
  submitTarget = repo;
  document.getElementById('submit-title').textContent = `提交发布申请：${repo.owner}/${repo.name}`;
  document.getElementById('submit-summary').value = '';
  document.getElementById('submit-hint').textContent = '';
  document.getElementById('submit-form').hidden = false;
  document.getElementById('submit-summary').focus();
  if (staged) {
    stagedPreview = null;
    const source = document.getElementById('candidate-source');
    source.value = '';
    document.getElementById('staged-source').hidden = repo.private;
    document.getElementById('candidate-reference').textContent = repo.private ? '正在核对当前提交…' : '请填写私有候选仓库，再核对版本。';
    document.getElementById('submit-confirm').disabled = true;
    if (repo.private) void previewStagedCandidate();
  } else {
    loadSubmissionPreview(repo);
  }
}

async function loadSubmissionPreview(repo) {
  const scope = document.getElementById('submit-ai-scope');
  scope.hidden = true;
  document.getElementById('submit-ai-consent').checked = false;
  aiPreview = null;
  if (!aiProfile) return;
  try {
    const path = '/repositories/' + encodeURIComponent(repo.owner) + '/' +
      encodeURIComponent(repo.name) + '/submission-preview';
    const preview = await call(API + path);
    if (submitTarget !== repo || !preview.ai_review || !preview.commit_sha) return;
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
  if (!summary) {
    hint.textContent = '请填写发布说明，便于审核员判断。';
    return;
  }
  const button = document.getElementById('submit-confirm');
  button.disabled = true;
  hint.textContent = '提交中…';
  try {
    const payloadBody = { owner: submitTarget.owner, name: submitTarget.name, summary };
    if (staged) {
      if (!stagedPreview) return;
      Object.assign(payloadBody, stagedPreview);
    } else if (aiPreview && document.getElementById('submit-ai-consent').checked) {
      payloadBody.expected_commit_sha = aiPreview.commit_sha;
      payloadBody.ai_review_consent = aiPreview.ai_review.consent_id;
    }
    const payload = await call(`${API}/requests`, {
      method: 'POST',
      body: JSON.stringify(payloadBody),
    });
    document.getElementById('submit-form').hidden = true;
    hint.textContent = '';
    await loadRepos();
    openDetail(payload.request.id);
  } catch (error) {
    if (submitTarget && ['REVIEW_REPOSITORY_CHANGED', 'REVIEW_AI_CONSENT_CHANGED'].includes(error.code)) {
      if (staged) await previewStagedCandidate();
      else await loadSubmissionPreview(submitTarget);
    }
    hint.textContent = '提交失败：' + reviewError(error);
  } finally {
    button.disabled = staged && !stagedPreview;
  }
}

async function openDetail(requestId) {
  const panel = document.getElementById('detail');
  const timeline = document.getElementById('detail-timeline');
  detailRequestId = requestId;
  document.getElementById('detail-ai-review').hidden = true;
  if (staged) {
    document.getElementById('detail-actions').hidden = true;
    document.getElementById('detail-candidate').hidden = true;
  }
  panel.hidden = false;
  timeline.replaceChildren(el('li', {}, el('span', { class: 'meta' }, '加载中…')));
  try {
    const payload = await call(`${API}/requests/${requestId}`);
    const request = payload;
    if (detailRequestId !== requestId) return;
    document.getElementById('detail-title').textContent =
      `审核记录：${request.repo.owner}/${request.repo.name}`;
    document.getElementById('detail-meta').textContent =
      `提交人 ${request.submitter.login} · 当前状态 ${requestStatus(request)}` +
      (request.decided_by ? ` · 处理人 ${request.decided_by}` : '') +
      (request.attempts > 1 ? ` · 第 ${request.attempts} 次提交` : '') +
      (request.phase && request.commit_sha ? ` · 待审版本 ${request.commit_sha.slice(0, 12)}` : '');
    timeline.replaceChildren();
    for (const event of request.events) {
      timeline.append(el('li', {},
        el('div', { class: 'stage' }, eventLabel(event.stage)),
        el('div', { class: 'meta' }, `${event.actor} · ${stamp(event.created_at)}`),
        event.note ? el('div', { class: 'note' }, event.note) : null));
    }
    if (!request.events.length) {
      timeline.append(el('li', {}, el('span', { class: 'meta' }, '暂无记录')));
    }
    panel.scrollIntoView?.({ behavior: 'smooth', block: 'nearest' });
    if (staged) showCandidateActions(request);
    else if (user.is_admin) loadStaticReview(requestId);
  } catch (error) {
    if (detailRequestId === requestId) {
      timeline.replaceChildren(el('li', {}, el('span', { class: 'meta' }, '读取失败：' + error.code)));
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

async function loadPending() {
  const state = document.getElementById('pending-state');
  const table = document.getElementById('pending-table');
  table.hidden = true;
  showState(state, '加载中…');
  let payload;
  try {
    payload = await call(`${API}/pending`);
  } catch (error) {
    return fail(state, error);
  }
  if (!payload.requests.length) {
    return showState(state, '当前没有待审核的申请。', 'empty');
  }
  hideState(state);
  const body = table.querySelector('tbody');
  body.replaceChildren();
  for (const request of payload.requests) {
    body.append(el('tr', {},
      el('td', {}, `${request.repo.owner}/${request.repo.name}`),
      el('td', {}, request.submitter.login),
      el('td', {}, stamp(request.created_at)),
      el('td', {}, request.phase ? requestStatus(request) + ' · ' + (request.summary || '—') : request.summary || '—'),
      el('td', {},
        el('button', {
          class: 'ghost', type: 'button',
          onClick: () => openDetail(request.id),
        }, '查看审查'),
        ' ',
        el('button', {
          class: 'primary', type: 'button',
          onClick: () => decide(request, 'approved'),
        }, '通过'),
        ' ',
        el('button', {
          class: 'danger', type: 'button',
          onClick: () => decide(request, 'rejected'),
        }, '驳回'))));
  }
  table.hidden = false;
}

async function decide(request, decision) {
  const label = decision === 'approved' ? (staged ? '通过本环节' : '审核通过并公开发布') : '驳回申请';
  const note = window.prompt(`${label}：${request.repo.owner}/${request.repo.name}\n` +
    (decision === 'rejected' ? '请填写驳回意见（必填，作者可见）：' : '审核意见（可选）：'), '');
  if (note === null) return;
  if (decision === 'rejected' && !note.trim()) {
    window.alert('驳回必须填写意见。');
    return;
  }
  try {
    await call(`${API}/requests/${request.id}/decision`, {
      method: 'POST',
      body: JSON.stringify({ decision, note: note.trim(), version: request.updated_at }),
    });
    await loadPending();
    await loadRepos();
    if (staged) await openDetail(request.id);
  } catch (error) {
    window.alert('操作失败：' + reviewError(error));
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
        el('h2', {}, `${request.repo.owner}/${request.repo.name} · ${requestStatus(request)}`),
        el('span', { class: 'meta' }, `提交人 ${request.submitter.login} · ${stamp(request.created_at)}`)),
      el('ol', { class: 'timeline' },
        ...request.events.map((entry) => el('li', {},
          el('div', { class: 'stage' }, eventLabel(entry.stage)),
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
      if (tab.dataset.tab === 'review') loadPending();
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

document.addEventListener('DOMContentLoaded', () => {
  bindTabs();
  document.getElementById('reload-mine').addEventListener('click', loadRepos);
  document.getElementById('reload-pending').addEventListener('click', loadPending);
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
  document.addEventListener('luojia:review-model-saved', async () => {
    try {
      const payload = await call(API + '/session');
      aiProfile = payload.ai_review;
      if (submitTarget) loadSubmissionPreview(submitTarget);
    } catch (error) {
      aiProfile = null;
    }
  });
  boot();
});

function splitRepo(value) {
  const parts = value?.trim().split('/');
  const name = /^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/;
  return parts?.length === 2 && parts.every(part => name.test(part)) ? parts : null;
}

function repoPath(owner, name) {
  return API + '/repositories/' + encodeURIComponent(owner) + '/' + encodeURIComponent(name);
}

function showStagedStart() {
  document.getElementById('staged-start').hidden = false;
  document.getElementById('staged-my-requests').hidden = false;
  document.getElementById('staged-version').hidden = false;
  document.getElementById('review-intro').textContent =
    '首发依次由分团委、分党委和智慧校园部审核。其他同学提交更新时，在终审前由原作者审核。审核通过后等待系统发布。';
  document.getElementById('stage-pending').textContent = '分团委 → 分党委';
  document.getElementById('stage-decision').textContent = '原创者（适用时）→ 智慧校园部';
  document.getElementById('start-update').addEventListener('click', () => {
    const target = splitRepo(window.prompt('填写要更新的已发布仓库（所有者/仓库名）', ''));
    if (target) openSubmit({owner: target[0], name: target[1], private: false});
  });
  document.getElementById('manage-author').addEventListener('click', manageAuthor);
  document.getElementById('check-candidate').addEventListener('click', previewStagedCandidate);
  document.getElementById('candidate-source').addEventListener('input', () => {
    stagedPreview = null;
    document.getElementById('candidate-reference').textContent = '候选仓库已更改，请重新核对版本。';
    document.getElementById('submit-confirm').disabled = true;
  });
}

async function manageAuthor() {
  const target = splitRepo(window.prompt('填写已发布仓库（所有者/仓库名）', ''));
  if (!target) return;
  const path = repoPath(...target) + '/author';
  try {
    const info = await call(path);
    if (info.can_confirm && window.confirm('以当前账号确认你是这个仓库的首发原作者？')) {
      await call(path + '/confirm', {method: 'POST', body: JSON.stringify({version: info.author.version})});
      window.alert('已确认原作者。');
    } else if (info.author?.confirmed) {
      window.alert('首发原作者：' + info.author.login);
    } else if (info.can_nominate && !info.can_confirm) {
      const login = window.prompt('填写被提名人的登录名', info.author?.login || '');
      if (!login?.trim()) return;
      await call(path, {method: 'POST', body: JSON.stringify({login: login.trim()})});
      window.alert('提名已登记，请被提名人登录并确认。');
    } else {
      window.alert(info.author ? '当前提名：' + info.author.login + '，待本人确认。' : '暂无原作者登记。');
    }
  } catch (error) {
    fail(document.getElementById('mine-state'), error);
  }
}

async function previewStagedCandidate() {
  const target = submitTarget;
  if (!target) return;
  const sourceInput = document.getElementById('candidate-source');
  const entered = sourceInput.value;
  const state = document.getElementById('candidate-reference');
  const submit = document.getElementById('submit-confirm');
  const candidate = target.private ? null : splitRepo(entered);
  stagedPreview = null;
  submit.disabled = true;
  if (!target.private && !candidate) {
    state.textContent = '请填写私有候选仓库，格式为「所有者/仓库名」。';
    return;
  }
  state.textContent = '正在核对版本…';
  const query = candidate ? '?' + new URLSearchParams({source_owner: candidate[0], source_name: candidate[1]}) : '';
  try {
    const preview = await call(repoPath(target.owner, target.name) + '/submission-preview' + query);
    if (submitTarget !== target || sourceInput.value !== entered) return;
    stagedPreview = {expected_commit_sha: preview.commit_sha, expected_base_sha: preview.base_sha};
    if (candidate) Object.assign(stagedPreview, {source_owner: candidate[0], source_name: candidate[1]});
    state.textContent = '待审版本 ' + preview.commit_sha + (preview.base_sha ? ' · 已发布版本 ' + preview.base_sha : '');
    submit.disabled = false;
  } catch (error) {
    if (submitTarget === target && sourceInput.value === entered) state.textContent = '无法核对版本：' + reviewError(error);
  }
}

async function loadMyRequests() {
  const list = document.getElementById('staged-request-list');
  showState(list, '正在加载申请…');
  try {
    const payload = await call(API + '/requests');
    if (!payload.requests.length) return showState(list, '你还没有提交过发布申请。', 'empty');
    list.className = '';
    list.replaceChildren(el('ul', {}, ...payload.requests.map(item =>
      el('li', {}, el('button', {type: 'button', class: 'ghost', onClick: () => openDetail(item.id)},
        item.repo.owner + '/' + item.repo.name + ' · ' + requestStatus(item))))));
  } catch (error) {
    fail(list, error);
  }
}

function showCandidateActions(item) {
  const actions = document.getElementById('detail-actions');
  const candidate = document.getElementById('detail-candidate');
  actions.replaceChildren();
  candidate.hidden = true;
  actions.hidden = !item.phase;
  if (!item.phase) return;
  actions.append(el('button', {type: 'button', class: 'ghost',
    onClick: () => loadCandidate(item.id, {path: ''})}, '查看待审文件'));
  if (item.base_sha) actions.append(el('button', {type: 'button', class: 'ghost',
    onClick: () => loadCandidate(item.id, {view: 'diff'})}, '查看改动'));
  if (item.can_withdraw) actions.append(el('button', {type: 'button', class: 'danger', onClick: async () => {
    if (!window.confirm('撤回这次申请？旧审核记录会保留。')) return;
    try {
      await call(API + '/requests/' + item.id + '/withdraw', {
        method: 'POST', body: JSON.stringify({version: item.updated_at}),
      });
      await loadRepos();
      await openDetail(item.id);
    } catch (error) {
      fail(candidate, error);
    }
  }}, '撤回申请'));
}

async function loadCandidate(id, query) {
  const candidate = document.getElementById('detail-candidate');
  showState(candidate, '正在读取待审版本…');
  try {
    const data = await call(API + '/requests/' + id + '/candidate?' + new URLSearchParams(query));
    if (detailRequestId !== id) return;
    candidate.className = '';
    const content = [el('p', {class: 'hint'}, '待审版本 ' + (data.commit_sha || data.commit))];
    if (data.path) content.push(el('button', {type: 'button', class: 'ghost', onClick: () => {
      loadCandidate(id, {path: data.path.split('/').slice(0, -1).join('/')});
    }}, '返回上一级'), el('span', {}, ' ' + data.path));
    if (data.type === 'directory') {
      content.push(el('ul', {}, ...data.entries.map(entry => el('li', {}, el('button', {
        type: 'button', class: 'ghost',
        onClick: () => loadCandidate(id, {path: data.path ? data.path + '/' + entry.name : entry.name}),
      }, entry.name + (entry.type === 'directory' ? '/' : ''))))));
    } else {
      content.push(el('pre', {}, data.diff ?? data.content));
    }
    if (data.next_offset != null) content.push(el('button', {
      type: 'button', class: 'ghost', onClick: () => loadCandidate(id, {path: data.path, offset: data.next_offset}),
    }, '查看下一页'));
    candidate.replaceChildren(...content);
  } catch (error) {
    if (detailRequestId === id) fail(candidate, error);
  }
}
