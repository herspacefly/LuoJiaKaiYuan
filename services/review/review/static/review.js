'use strict';

const API = '/platform/api/v1/review';
const STAGE_TEXT = {
  submitted: '提交申请',
  resubmitted: '修改后重新提交',
  approved: '审核通过',
  published: '公开发布',
  rejected: '审核驳回',
};
const STATUS_TEXT = { pending: '待审核', approved: '已通过', rejected: '已驳回' };

let csrf = '';
let user = null;
let repos = [];
let submitTarget = null;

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
    init.headers['Content-Type'] = 'application/json';
    init.headers['X-CSRF-Token'] = csrf;
  }
  const response = await fetch(path, init);
  if (response.status === 401) {
    window.location.assign('/review/login');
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

function fail(node, error) {
  showState(node, '操作失败：' + (error.code || error.message || '未知错误') + '。请刷新后重试。', 'error');
}

function badge(status) {
  if (!status) return el('span', { class: 'badge none' }, '未提交');
  return el('span', { class: 'badge ' + status }, STATUS_TEXT[status] || status);
}

async function boot() {
  try {
    const payload = await call(`${API}/session`);
    user = payload.user;
    csrf = payload.csrf_token;
  } catch (error) {
    return;
  }
  document.getElementById('whoami').textContent = '当前账号：' + user.login + (user.is_admin ? '（审核员）' : '');
  if (user.is_admin) {
    document.getElementById('tab-review').hidden = false;
    document.getElementById('reviewer-name').textContent = user.login;
  }
  await loadRepos();
}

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
    if (repo.private && (!repo.review || repo.review.status === 'rejected')) {
      actions.append(el('button', {
        class: 'primary', type: 'button',
        onClick: () => openSubmit(repo),
      }, repo.review ? '重新提交' : '申请发布'));
    }
    if (repo.review) {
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
    const payload = await call(`${API}/requests`, {
      method: 'POST',
      body: JSON.stringify({ owner: submitTarget.owner, name: submitTarget.name, summary }),
    });
    document.getElementById('submit-form').hidden = true;
    hint.textContent = '';
    await loadRepos();
    openDetail(payload.request.id);
  } catch (error) {
    hint.textContent = '提交失败：' + (error.code || error.message);
  } finally {
    button.disabled = false;
  }
}

async function openDetail(requestId) {
  const panel = document.getElementById('detail');
  const timeline = document.getElementById('detail-timeline');
  panel.hidden = false;
  timeline.replaceChildren(el('li', {}, el('span', { class: 'meta' }, '加载中…')));
  try {
    const payload = await call(`${API}/requests/${requestId}`);
    const request = payload;
    document.getElementById('detail-title').textContent =
      `审核记录：${request.repo.owner}/${request.repo.name}`;
    document.getElementById('detail-meta').textContent =
      `提交人 ${request.submitter.login} · 当前状态 ${STATUS_TEXT[request.status] || request.status}` +
      (request.decided_by ? ` · 处理人 ${request.decided_by}` : '') +
      (request.attempts > 1 ? ` · 第 ${request.attempts} 次提交` : '');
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
    panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  } catch (error) {
    timeline.replaceChildren(el('li', {}, el('span', { class: 'meta' }, '读取失败：' + error.code)));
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
      el('td', {}, request.summary || '—'),
      el('td', {},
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
  const label = decision === 'approved' ? '审核通过并公开发布' : '驳回申请';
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
  } catch (error) {
    window.alert('操作失败：' + (error.code || error.message));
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
        el('span', { class: 'meta' }, `提交人 ${request.submitter.login} · ${stamp(request.created_at)}`)),
      el('ol', { class: 'timeline' },
        ...request.events.map((entry) => el('li', {},
          el('div', { class: 'stage' }, STAGE_TEXT[entry.stage] || entry.stage),
          el('div', { class: 'meta' }, `${entry.actor} · ${stamp(entry.created_at)}`),
          entry.note ? el('div', { class: 'note' }, entry.note) : null))));
    list.append(node);
  }
}

function bindTabs() {
  for (const tab of document.querySelectorAll('.tab')) {
    tab.addEventListener('click', () => {
      for (const other of document.querySelectorAll('.tab')) other.classList.toggle('active', other === tab);
      for (const panel of document.querySelectorAll('.panel')) {
        panel.classList.toggle('active', panel.dataset.panel === tab.dataset.tab);
      }
      if (tab.dataset.tab === 'review') loadPending();
    });
  }
}

document.addEventListener('DOMContentLoaded', () => {
  bindTabs();
  document.getElementById('reload-mine').addEventListener('click', loadRepos);
  document.getElementById('reload-pending').addEventListener('click', loadPending);
  document.getElementById('submit-confirm').addEventListener('click', submitRequest);
  document.getElementById('submit-cancel').addEventListener('click', () => {
    document.getElementById('submit-form').hidden = true;
  });
  document.getElementById('detail-close').addEventListener('click', () => {
    document.getElementById('detail').hidden = true;
  });
  document.getElementById('records-form').addEventListener('submit', queryRecords);
  boot();
});