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
  const visitor = mount.hasAttribute('data-assistant-visitor');

  function element(tag, className, text) {
    const node = document.createElement(tag);
    node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  const trigger = element('button', 'lj-assistant-trigger');
  trigger.type = 'button';
  if (!visitor) trigger.title = '打开珞珈 AI 助手，可拖动位置';
  const launcherAvatar = visitor ? element('span', 'lj-assistant-mark', '✦') : element('span', 'lj-ai-avatar');
  launcherAvatar.setAttribute('aria-hidden', 'true');
  trigger.append(launcherAvatar, element('span', '', 'AI 助手'));
  trigger.setAttribute('aria-expanded', 'false');
  trigger.setAttribute('aria-controls', 'lj-assistant-drawer');
  trigger.hidden = true;

  const drawer = element('dialog', 'lj-assistant-drawer');
  drawer.id = 'lj-assistant-drawer';
  drawer.setAttribute('aria-labelledby', 'lj-assistant-title');
  const header = element('header', 'lj-assistant-header');
  const title = element('h2', '', 'AI 助手');
  title.id = 'lj-assistant-title';
  const panelAvatar = element('span', 'lj-ai-avatar');
  panelAvatar.setAttribute('aria-hidden', 'true');
  const expand = element('a', 'lj-assistant-expand', '打开完整工作台');
  expand.href = '/chat/';
  expand.target = '_blank';
  expand.rel = 'noopener';
  const close = element('button', 'lj-assistant-close', mount.hasAttribute('data-assistant-dock') ? '收起' : '×');
  close.type = 'button';
  close.setAttribute('aria-label', '关闭 AI 助手');
  if (!visitor) header.append(panelAvatar);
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
  let expressionTimer;

  function express(expression) {
    if (visitor) return;
    clearTimeout(expressionTimer);
    for (const avatar of [launcherAvatar, panelAvatar]) avatar.dataset.aiExpression = expression;
    if (expression === 'greet' || expression === 'done') {
      expressionTimer = setTimeout(() => express('idle'), 1350);
    }
  }

  const positionKey = 'luojia-assistant:position:v1';
  let position;
  let drag;
  let suppressClick = false;
  function bounds() {
    return {
      x: Math.max(1, window.innerWidth - trigger.offsetWidth - 16),
      y: Math.max(1, window.innerHeight - trigger.offsetHeight - 16),
    };
  }
  function applyPosition() {
    if (visitor || !position || trigger.hidden) return;
    const limit = bounds();
    trigger.style.setProperty('--lj-floating-x', `${8 + position.x * limit.x}px`);
    trigger.style.setProperty('--lj-floating-y', `${8 + position.y * limit.y}px`);
    trigger.dataset.floatingPosition = '';
  }
  try {
    const saved = JSON.parse(localStorage.getItem(positionKey) || 'null');
    if (saved && [saved.x, saved.y].every((value) => Number.isFinite(value) && value >= 0 && value <= 1)) position = saved;
  } catch { /* A blocked store still allows dragging in the current page. */ }
  function place(left, top) {
    const limit = bounds();
    position = {
      x: Math.min(1, Math.max(0, (left - 8) / limit.x)),
      y: Math.min(1, Math.max(0, (top - 8) / limit.y)),
    };
    applyPosition();
  }
  function savePosition() {
    try { localStorage.setItem(positionKey, JSON.stringify(position)); }
    catch { /* Position is still applied on the current page. */ }
  }
  trigger.addEventListener('pointerdown', (event) => {
    if (visitor || !event.isPrimary || event.button !== 0) return;
    suppressClick = false;
    const box = trigger.getBoundingClientRect();
    drag = {id: event.pointerId, x: event.clientX, y: event.clientY, left: box.left, top: box.top};
    trigger.setPointerCapture(event.pointerId);
  });
  trigger.addEventListener('pointermove', (event) => {
    if (drag?.id !== event.pointerId) return;
    const dx = event.clientX - drag.x;
    const dy = event.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 6) return;
    drag.moved = true;
    trigger.dataset.dragging = '';
    place(drag.left + dx, drag.top + dy);
  });
  function finishDrag(event) {
    if (drag?.id !== event.pointerId) return;
    suppressClick = Boolean(drag.moved);
    if (drag.moved) savePosition();
    drag = undefined;
    delete trigger.dataset.dragging;
  }
  trigger.addEventListener('pointerup', finishDrag);
  trigger.addEventListener('pointercancel', finishDrag);
  trigger.addEventListener('lostpointercapture', finishDrag);
  trigger.addEventListener('pointerenter', () => { if (!drawer.open) express('welcome'); });
  trigger.addEventListener('pointerleave', () => { if (!drawer.open) express('idle'); });
  window.addEventListener('resize', applyPosition, {passive: true});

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

  async function connect(startAuthorization = false) {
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
        if (startAuthorization && response.status === 401) {
          const path = relativePage(location.pathname + location.search + location.hash);
          if (path) {
            saveState(returnKey, path);
            location.assign(signIn.href);
            return;
          }
        }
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

  function open(startAuthorization = false) {
    if (drawer.open || trigger.hidden) return;
    if (narrow.matches) drawer.showModal();
    else drawer.show();
    trigger.setAttribute('aria-expanded', 'true');
    express('greet');
    close.focus();
    void connect(startAuthorization);
  }

  trigger.addEventListener('click', (event) => {
    if (suppressClick && event.detail > 0) {
      suppressClick = false;
      return;
    }
    open(true);
  });
  close.addEventListener('click', () => drawer.close());
  drawer.addEventListener('close', () => {
    ++check;
    trigger.setAttribute('aria-expanded', 'false');
    express('idle');
    trigger.focus();
  });
  drawer.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !event.defaultPrevented && drawer.open) drawer.close();
  });
  window.addEventListener('message', (event) => {
    if (event.origin !== origin || event.source !== frame?.contentWindow) return;
    if (event.data?.type === 'luojia-assistant:mascot' && ['thinking', 'done', 'idle'].includes(event.data.state)) {
      express(event.data.state);
    }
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
  window.addEventListener('luojia:assistant-open', () => open(true));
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
    applyPosition();
    if (takeState(openKey) === location.pathname + location.search + location.hash) open();
  }

  void enable();
})();
