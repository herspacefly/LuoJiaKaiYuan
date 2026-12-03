(() => {
  'use strict';

  const origin = location.origin;
  const accountMarker = 'meta[name="luojia-assistant-account"]';
  const api = '/platform/api/v1/chat';
  const returnKey = 'luojia-assistant:return';
  const openKey = 'luojia-assistant:open';
  const accountNumber = /^[1-9]\d{0,15}$/;

  function identifier(value) {
    return typeof value === 'string' && accountNumber.test(value) && Number.isSafeInteger(Number(value)) ? value : '';
  }

  async function readAccount() {
    const response = await fetch('/', {credentials: 'same-origin', cache: 'no-store', redirect: 'error'});
    if (!response.ok || !response.headers.get('content-type')?.includes('text/html')) throw new Error('account_unavailable');
    const html = new DOMParser().parseFromString(await response.text(), 'text/html');
    const marker = html.querySelector(accountMarker);
    if (!marker) throw new Error('account_unavailable');
    return identifier(marker.content);
  }

  function relativePage(value) {
    if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//') || value.includes('\\') || value.length > 4096) return '';
    const url = new URL(value, origin);
    if (url.origin !== origin || /^\/(?:chat|api|assets)(?:\/|$)/.test(url.pathname)
        || url.pathname.startsWith('/platform/api/') || /^(?:\/user\/(?:login|logout|sign_up)|\/login\/oauth)(?:\/|$)/.test(url.pathname)) return '';
    return url.pathname + url.search + url.hash;
  }

  function takeState(key) {
    try {
      const state = JSON.parse(sessionStorage.getItem(key) || 'null');
      sessionStorage.removeItem(key);
      if (state && state.until > Date.now()) return relativePage(state.path);
    } catch { /* OAuth still works when tab-local storage is disabled. */ }
    return '';
  }

  function saveState(key, path) {
    try { sessionStorage.setItem(key, JSON.stringify({path, until: Date.now() + 5 * 60_000})); }
    catch { /* OAuth still works when tab-local storage is disabled. */ }
  }

  function resume() {
    const path = takeState(returnKey);
    if (!path) return false;
    saveState(openKey, path);
    location.replace(path);
    return true;
  }

  window.LuojiaAssistant = Object.freeze({readAccount, resume});

  const mount = document.querySelector('[data-luojia-assistant]');
  if (!mount) return;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  const trigger = element('button', 'lj-assistant-trigger');
  trigger.type = 'button';
  trigger.append(element('span', 'lj-assistant-mark', '✦'), element('span', '', 'AI 助手'));
  trigger.firstElementChild.setAttribute('aria-hidden', 'true');
  trigger.setAttribute('aria-expanded', 'false');
  trigger.setAttribute('aria-controls', 'lj-assistant-drawer');
  trigger.hidden = true;

  const drawer = element('dialog', 'lj-assistant-drawer');
  drawer.id = 'lj-assistant-drawer';
  drawer.setAttribute('aria-labelledby', 'lj-assistant-title');
  const header = element('header', 'lj-assistant-header');
  const title = element('h2', '', 'AI 助手');
  title.id = 'lj-assistant-title';
  const expand = element('a', 'lj-assistant-expand', '打开完整工作台');
  expand.href = '/chat/';
  expand.target = '_blank';
  expand.rel = 'noopener';
  const close = element('button', 'lj-assistant-close', mount.hasAttribute('data-assistant-dock') ? '收起' : '×');
  close.type = 'button';
  close.setAttribute('aria-label', '关闭 AI 助手');
  header.append(title, expand, close);

  const notice = element('section', 'lj-assistant-notice');
  const status = element('p', '', '正在连接 AI 助手…');
  status.setAttribute('role', 'status');
  const signIn = element('a', 'lj-assistant-login', '授权 AI 工作台');
  signIn.href = '/chat/login';
  signIn.hidden = true;
  const retry = element('button', 'lj-assistant-login', '重新连接');
  retry.type = 'button';
  retry.hidden = true;
  notice.append(status, signIn, retry);
  const panel = element('div', 'lj-assistant-panel');
  panel.hidden = true;
  drawer.append(header, notice, panel);
  mount.replaceChildren(trigger, drawer);

  const narrow = matchMedia('(max-width: 700px)');
  let frame;
  let frameAccount = '';
  let check = 0;

  function clearFrame() {
    frame?.remove();
    frame = undefined;
    frameAccount = '';
    expand.href = '/chat/';
    panel.hidden = true;
  }

  function showStatus(text, action) {
    panel.hidden = true;
    status.textContent = text;
    signIn.hidden = action !== 'login';
    retry.hidden = action !== 'retry';
    notice.hidden = false;
  }

  async function connect() {
    const current = ++check;
    showStatus('正在连接 AI 助手…');
    try {
      const account = await readAccount();
      if (current !== check || !drawer.open) return;
      if (!account) {
        clearFrame();
        showStatus('使用珞珈开源账号登录后即可使用。', 'login');
        return;
      }
      const response = await fetch(api + '/session', {credentials: 'same-origin', cache: 'no-store', redirect: 'error'});
      if (current !== check || !drawer.open) return;
      const session = response.ok ? await response.json() : null;
      if (current !== check || !drawer.open) return;
      if (response.status === 401 || (session && String(session.user?.id) !== account)) {
        clearFrame();
        showStatus('请授权当前账号使用 AI 助手。', 'login');
        return;
      }
      if (!session) throw new Error('assistant_unavailable');
      if (!frame || frameAccount !== account) {
        clearFrame();
        frame = element('iframe', 'lj-assistant-frame');
        frame.title = 'AI 助手对话';
        frame.referrerPolicy = 'no-referrer';
        const params = new URLSearchParams({account});
        const repository = identifier(mount.dataset.assistantRepositoryId);
        if (repository) params.set('repository', repository);
        frame.src = '/chat/panel/?' + params;
        frameAccount = account;
        panel.append(frame);
      }
      panel.inert = false;
      panel.hidden = false;
      notice.hidden = true;
    } catch {
      if (current !== check || !drawer.open) return;
      clearFrame();
      showStatus('暂时无法连接 AI 助手。', 'retry');
    }
  }

  function open() {
    if (drawer.open || trigger.hidden) return;
    if (narrow.matches) drawer.showModal();
    else drawer.show();
    trigger.setAttribute('aria-expanded', 'true');
    close.focus();
    void connect();
  }

  trigger.addEventListener('click', open);
  close.addEventListener('click', () => drawer.close());
  drawer.addEventListener('close', () => {
    ++check;
    trigger.setAttribute('aria-expanded', 'false');
    trigger.focus();
  });
  drawer.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !event.defaultPrevented && drawer.open) drawer.close();
  });
  window.addEventListener('message', (event) => {
    if (event.origin !== origin || event.source !== frame?.contentWindow) return;
    if (event.data?.type === 'luojia-assistant:close' && drawer.open) drawer.close();
    if (event.data?.type === 'luojia-assistant:reauth') void connect();
    if (event.data?.type === 'luojia-assistant:conversation') {
      const id = event.data.id;
      expand.href = typeof id === 'string' && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(id)
        ? `/chat/?conversation=${id}` : '/chat/';
    }
  });
  signIn.addEventListener('click', () => {
    const path = relativePage(location.pathname + location.search + location.hash);
    if (path) saveState(returnKey, path);
  });
  retry.addEventListener('click', () => void connect());
  window.addEventListener('pageshow', (event) => { if (event.persisted && drawer.open) void connect(); });
  window.addEventListener('focus', () => { if (drawer.open && document.visibilityState === 'visible') void connect(); });
  window.addEventListener('luojia:assistant-open', open);
  document.addEventListener('visibilitychange', () => {
    if (!drawer.open) return;
    if (document.visibilityState === 'hidden') panel.inert = true;
    else void connect();
  });

  async function enable() {
    try {
      const response = await fetch('/chat/healthz', {cache: 'no-store', redirect: 'error'});
      if (response.status === 404) return;
    } catch { /* Keep the entry available so an unavailable service can be retried. */ }
    trigger.hidden = false;
    if (takeState(openKey) === location.pathname + location.search + location.hash) open();
  }

  void enable();
})();
