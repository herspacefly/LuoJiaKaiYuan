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
  const title = document.getElementById('role-title');
  const intro = document.getElementById('role-intro');
  const optionsSection = document.getElementById('role-options-section');
  const adminSection = document.getElementById('admin-identity');
  const identityState = document.getElementById('identity-state');
  const identityGroups = document.getElementById('identity-groups');
  let csrf = '';
  let editable = false;
  let selected = 'student';


  function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (key === 'class') node.className = value;
      else if (key === 'onClick') node.addEventListener('click', value);
      else node.setAttribute(key, value);
    }
    for (const child of children) {
      if (child == null) continue;
      node.append(typeof child === 'string' ? document.createTextNode(child) : child);
    }
    return node;
  }

  const IDENTITY_GROUPS = [
    { role: 'league', title: '分团委', hint: '第一道审核' },
    { role: 'party', title: '分党委', hint: '第二道审核' },
    { role: 'student', title: '学生（未授予审核身份）', hint: '可在此直接设为审核员' },
    { role: 'campus', title: '智慧校园部（站点管理员）', hint: '固定为站点管理员' },
  ];

  async function setIdentity(login, userId, role) {
    identityState.hidden = false;
    identityState.className = 'state';
    identityState.textContent = `正在更新 ${login}…`;
    let updatedLogin = login;
    try {
      if (role === 'student') {
        await request(`${API}/roles/${userId}`, { method: 'DELETE', headers: { 'X-CSRF-Token': csrf } });
      } else {
        const result = await request(API + '/roles', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
          body: JSON.stringify({ user_id: userId, role }),
        });
        updatedLogin = result.role.login;
      }
      identityState.textContent = `已把 ${updatedLogin} 设为${ROLE_TEXT[role] || role}。`;
      await loadIdentity();
    } catch (error) {
      identityState.className = 'state error';
      identityState.textContent = '更新失败：' + (error.code || error.message);
    }
  }

  function identityRow(user) {
    const person = el('div', { class: 'identity-person' },
      el('strong', {}, user.login),
      el('span', {}, user.full_name || (user.site_admin ? '站点管理员' : '未填写姓名')));
    const actions = el('div', { class: 'identity-actions' });
    if (user.role === 'campus') {
      actions.append(el('span', { class: 'identity-role' }, user.role_label));
    } else {
      if (user.role !== 'league') {
        actions.append(el('button', {
          class: 'ghost', type: 'button',
          onClick: () => setIdentity(user.login, user.user_id, 'league'),
        }, '设为分团委'));
      }
      if (user.role !== 'party') {
        actions.append(el('button', {
          class: 'ghost', type: 'button',
          onClick: () => setIdentity(user.login, user.user_id, 'party'),
        }, '设为分党委'));
      }
      if (user.role !== 'student') {
        actions.append(el('button', {
          class: 'danger', type: 'button',
          onClick: () => setIdentity(user.login, user.user_id, 'student'),
        }, '撤销审核身份'));
      }
    }
    return el('div', { class: 'identity-row' }, person, actions);
  }

  async function loadIdentity() {
    identityGroups.replaceChildren(el('p', { class: 'hint' }, '正在读取全部账号…'));
    let payload;
    try {
      payload = await request(API + '/roles/users');
    } catch (error) {
      identityGroups.replaceChildren();
      identityState.hidden = false;
      identityState.className = 'state error';
      identityState.textContent = '读取账号失败：' + (error.code || error.message);
      return;
    }
    const users = payload.users || [];
    if (!users.length) {
      identityGroups.replaceChildren(el('p', { class: 'hint' }, '平台还没有可管理的账号。'));
      return;
    }
    const groups = IDENTITY_GROUPS.map((group) => {
      const members = users.filter((user) => user.role === group.role);
      if (!members.length) return null;
      return el('section', { class: 'identity-group' },
        el('h3', {}, group.title,
          el('span', { class: 'count' }, `${members.length} 人`),
          group.hint ? el('span', { class: 'hint' }, group.hint) : null),
        el('div', { class: 'identity-list' }, ...members.map(identityRow)));
    }).filter(Boolean);
    identityGroups.replaceChildren(...groups);
  }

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
        title.textContent = '审核身份设置';
        intro.textContent = '这里按分团委、分党委、学生的顺序列出全部账号，可直接设置或撤销审核身份。';
        account.textContent = '当前账号：' + user.login + '（智慧校园部站点管理员）';
        optionsSection.hidden = true;
        adminSection.hidden = false;
        await loadIdentity();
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
