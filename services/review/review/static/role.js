'use strict';

(() => {
  const API = '/platform/api/v1/review';
  const ROLE_TEXT = { student: '学生', league: '分团委审核员', party: '分党委审核员', campus: '智慧校园部（站点管理员）' };
  const state = document.getElementById('role-state');
  const options = document.getElementById('role-options');
  const hint = document.getElementById('role-hint');
  const save = document.getElementById('role-save');
  const account = document.getElementById('role-account');
  const buttons = [...document.querySelectorAll('[data-role]')];
  const requested = new URLSearchParams(location.search).get('role');
  let csrf = '';
  let editable = false;
  let selected = 'student';

  function show(message, error = false) {
    state.hidden = false;
    state.className = 'state' + (error ? ' error' : '');
    state.textContent = message;
  }

  function selectedRole() {
    return buttons.find((button) => button.getAttribute('aria-pressed') === 'true')?.dataset.role || selected;
  }

  function render(role) {
    selected = role;
    for (const button of buttons) {
      const active = button.dataset.role === role;
      button.setAttribute('aria-pressed', String(active));
      button.disabled = !editable;
    }
    save.disabled = !editable;
  }

  function pending(role) {
    const value = ['student', 'league', 'party'].includes(role) ? role : 'student';
    document.cookie = 'review_role_pending=' + value + '; path=/review; max-age=300; Secure; SameSite=Lax';
    location.replace('/review/');
  }

  async function request(path, options = {}) {
    const response = await fetch(path, { credentials: 'same-origin', ...options });
    if (response.status === 401) {
      pending(requested || selected);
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

  async function boot() {
    let session;
    try {
      session = await request(API + '/session');
    } catch (error) {
      return;
    }
    csrf = session.csrf_token;
    const user = session.user;
    account.textContent = '当前账号：' + user.login;
    try {
      const status = await request(API + '/self-role');
      if (status.is_admin || status.role === 'campus') {
        show('当前账号是智慧校园部站点管理员，无需选择中间审核身份。');
        hint.textContent = '你仍可在“发布审核 → 审核角色管理”里给其他账号授予分团委或分党委角色。';
        return;
      }
      if (status.pending_approval) {
        show('已申请' + ROLE_TEXT[status.claimed_role] + '，等待智慧校园部确认。');
        hint.textContent = '等待期间，你可以使用学生功能。';
        options.hidden = false;
        render(status.claimed_role);
        return;
      }
      if (!status.editable) {
        show('当前身份：' + (ROLE_TEXT[status.role] || status.role) + '。');
        hint.textContent = status.claimed ? '身份已确认，如需调整请联系智慧校园部管理员。' :
          '当前身份由管理员分配，如需调整请联系智慧校园部管理员。';
        options.hidden = false;
        render(status.role);
        return;
      }
      state.hidden = true;
      options.hidden = false;
      editable = true;
      const initial = status.claimed_role || requested || 'student';
      render(['student', 'league', 'party'].includes(initial) ? initial : 'student');
      hint.textContent = '选择审核员后，由智慧校园部核验并授予权限。';
    } catch (error) {
      show('读取身份失败：' + (error.code || error.message), true);
    }
  }

  for (const button of buttons) {
    button.addEventListener('click', () => {
      if (!editable) return;
      render(button.dataset.role);
    });
  }

  save.addEventListener('click', async () => {
    const role = selectedRole();
    save.disabled = true;
    hint.textContent = '正在保存…';
    try {
      const status = await request(API + '/self-role', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
        body: JSON.stringify({ role }),
      });
      hint.textContent = status.pending_approval
        ? '已提交审核员资格申请，正在返回工作台…' : '学生身份已确认，正在返回工作台…';
      window.setTimeout(() => location.replace('/'), 900);
    } catch (error) {
      hint.textContent = error.code === 'ROLE_ALREADY_CLAIMED' ?
        '身份已确认，不能自行修改。' : '保存失败：' + (error.code || error.message);
      save.disabled = false;
    }
  });

  boot();
})();
