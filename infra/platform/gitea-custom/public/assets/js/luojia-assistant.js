(() => {
  'use strict';

  const origin = location.origin;
  const accountMarker = 'meta[name="luojia-assistant-account"]';
  const api = '/platform/api/v1/chat';
  const returnKey = 'luojia-assistant:return';
  const openKey = 'luojia-assistant:open';
  const greetingKey = 'luojia-assistant:greeted';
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
  const workbench = mount.hasAttribute('data-assistant-workbench');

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
  trigger.append(launcherAvatar, element('span', 'lj-assistant-caption', 'AI 助手'));
  if (!workbench) {
    trigger.setAttribute('aria-expanded', 'false');
    trigger.setAttribute('aria-controls', 'lj-assistant-drawer');
  }
  trigger.hidden = true;

  const tools = element('button', 'lj-assistant-tools', '···');
  tools.type = 'button';
  tools.title = '助手互动与设置';
  tools.setAttribute('aria-label', tools.title);
  tools.setAttribute('aria-expanded', 'false');
  tools.setAttribute('aria-controls', 'lj-assistant-actions');
  tools.hidden = true;
  const actions = element('div', 'lj-assistant-actions');
  actions.id = 'lj-assistant-actions';
  actions.setAttribute('popover', 'auto');
  actions.setAttribute('role', 'group');
  actions.setAttribute('aria-label', '助手互动与设置');
  const bubble = element('span', 'lj-assistant-bubble');
  bubble.setAttribute('role', 'status');
  bubble.hidden = true;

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
  const signIn = element('a', 'lj-assistant-login', visitor ? '授权 AI 工作台' : '连接当前账号');
  signIn.href = '/chat/login';
  signIn.hidden = true;
  const retry = element('button', 'lj-assistant-login', '重新连接');
  retry.type = 'button';
  retry.hidden = true;
  notice.append(status, signIn, retry);
  const panel = element('div', 'lj-assistant-panel');
  panel.hidden = true;
  drawer.append(header, notice, panel);
  if (!visitor) mount.append(trigger, tools, actions, bubble);
  else mount.append(trigger);
  if (!workbench) mount.append(drawer);

  const narrow = matchMedia('(max-width: 700px)');
  let frame;
  let frameAccount = '';
  let check = 0;
  let expressionTimer;
  let bubbleTimer;
  let restTimer;
  let lastInteraction = 0;
  let resting = false;
  const restingAfter = 10_000;

  function say(text, duration = 0) {
    if (visitor) return;
    clearTimeout(bubbleTimer);
    if (!text) {
      bubble.hidden = true;
      bubble.textContent = '';
      return;
    }
    bubble.textContent = text;
    updateCompanionAnchors();
    bubble.hidden = false;
    if (duration) bubbleTimer = setTimeout(() => say(''), duration);
  }

  function express(expression, duration = 0) {
    if (visitor) return;
    if (resting && expression !== 'sleep') return;
    if (launcherAvatar.dataset.aiExpression === expression && !duration) return;
    clearTimeout(expressionTimer);
    for (const avatar of [launcherAvatar, panelAvatar]) avatar.dataset.aiExpression = expression;
    if (duration) expressionTimer = setTimeout(() => express('idle'), duration);
  }

  let activity = 'idle';
  function showActivity(state) {
    if (!['thinking', 'working', 'done', 'error', 'idle'].includes(state) || activity === state) return;
    activity = state;
    registerInteraction(false);
    if (state === 'thinking' || state === 'working') {
      express('working');
      say('正在处理你的请求…');
    } else if (state === 'done' || state === 'error') {
      express(state === 'done' ? 'land' : 'error', 2250);
      say(state === 'done' ? '回复准备好了' : '遇到一点问题，打开对话查看', 3200);
    } else if (launcherAvatar.dataset.aiExpression === 'working') {
      express('idle');
      say('');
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
    if (visitor || trigger.hidden) return;
    if (position) {
      const limit = bounds();
      trigger.style.setProperty('--lj-floating-x', `${8 + position.x * limit.x}px`);
      trigger.style.setProperty('--lj-floating-y', `${8 + position.y * limit.y}px`);
      trigger.dataset.floatingPosition = '';
    } else delete trigger.dataset.floatingPosition;
    updateCompanionAnchors();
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
    try {
      if (position) localStorage.setItem(positionKey, JSON.stringify(position));
      else localStorage.removeItem(positionKey);
    }
    catch { /* Position is still applied on the current page. */ }
  }

  function updateCompanionAnchors() {
    if (visitor || trigger.hidden) return;
    const box = trigger.getBoundingClientRect();
    const center = box.left + box.width / 2;
    const margin = 10;
    const clamp = (value, start, end) => Math.max(start, Math.min(value, end));
    const caption = trigger.lastElementChild.getBoundingClientRect();
    tools.style.left = `${caption.right - tools.offsetWidth - 4}px`;
    tools.style.top = `${caption.top + (caption.height - tools.offsetHeight) / 2}px`;
    bubble.style.left = `${clamp(center, 115, innerWidth - 115)}px`;
    bubble.style.top = `${box.top < 75 ? box.bottom + 8 : box.top - 8}px`;
    bubble.dataset.below = String(box.top < 75);
    if (actions.matches(':popover-open')) {
      actions.style.left = `${clamp(center - actions.offsetWidth / 2, margin, innerWidth - actions.offsetWidth - margin)}px`;
      actions.style.top = `${box.top >= actions.offsetHeight + 16
        ? box.top - actions.offsetHeight - 8 : clamp(box.bottom + 8, margin, innerHeight - actions.offsetHeight - margin)}px`;
    }
  }

  function addAction(label, run) {
    const button = element('button', 'lj-assistant-action', label);
    button.type = 'button';
    button.addEventListener('click', () => {
      actions.hidePopover();
      trigger.focus({preventScroll: true});
      run();
    });
    actions.append(button);
    return button;
  }

  function checkRest() {
    restTimer = undefined;
    const delay = restingAfter - (performance.now() - lastInteraction);
    if (delay > 0) {
      restTimer = setTimeout(checkRest, delay);
    } else if (activity !== 'thinking' && activity !== 'working' && !drag && document.visibilityState === 'visible') {
      resting = true;
      express('sleep');
      say('');
    }
  }

  function registerInteraction(animate = true) {
    if (visitor || trigger.hidden) return;
    lastInteraction = performance.now();
    if (resting) {
      resting = false;
      express(animate ? 'wave' : 'idle', animate ? 1300 : 0);
    }
    if (restTimer === undefined) restTimer = setTimeout(checkRest, restingAfter);
  }

  const talkButton = addAction('打开对话', startTalking);
  for (const [label, path] of [['查看我的问题', '/issues?type=assigned'], ['查看合并请求', '/pulls']]) {
    const link = element('a', 'lj-assistant-action', label);
    link.href = path;
    actions.append(link);
  }
  addAction('还原位置', () => {
    position = undefined;
    savePosition();
    applyPosition();
    if (!resting) express('land', 1200);
  });
  function toggleActions() {
    if (visitor || drawer.open) return;
    if (actions.matches(':popover-open')) actions.hidePopover();
    else {
      say('');
      actions.showPopover();
      updateCompanionAnchors();
      talkButton.focus({preventScroll: true});
    }
  }
  tools.addEventListener('click', toggleActions);
  actions.addEventListener('toggle', () => {
    tools.setAttribute('aria-expanded', String(actions.matches(':popover-open')));
    if (!actions.matches(':popover-open') && actions.contains(document.activeElement)) trigger.focus();
  });
  trigger.addEventListener('contextmenu', (event) => {
    if (visitor) return;
    event.preventDefault();
    toggleActions();
  });
  trigger.addEventListener('keydown', (event) => {
    if (!visitor && (event.key === 'ContextMenu' || (event.shiftKey && event.key === 'F10'))) {
      event.preventDefault();
      toggleActions();
    }
  });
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
    if (!drag.moved) {
      express('lift');
      say('');
    }
    drag.moved = true;
    trigger.dataset.dragging = '';
    place(drag.left + dx, drag.top + dy);
  });
  function finishDrag(event) {
    if (drag?.id !== event.pointerId) return;
    suppressClick = Boolean(drag.moved);
    if (drag.moved) {
      savePosition();
      express('land', 1250);
      say('就待在这儿吧', 1550);
    }
    drag = undefined;
    delete trigger.dataset.dragging;
  }
  trigger.addEventListener('pointerup', finishDrag);
  trigger.addEventListener('pointercancel', finishDrag);
  trigger.addEventListener('lostpointercapture', finishDrag);
  trigger.addEventListener('pointerenter', () => {
    if (!drawer.open && activity === 'idle') express('wink', 950);
  });
  // React only when the pointer approaches the character, to keep normal browsing quiet.
  if (!visitor) document.addEventListener('pointermove', (event) => {
    if (event.pointerType !== 'mouse' || trigger.hidden || drawer.open || resting || drag ||
        activity !== 'idle' || actions.matches(':popover-open')) return;
    const expression = launcherAvatar.dataset.aiExpression;
    if (expression && !['idle', 'look-left', 'look-right'].includes(expression)) return;
    const box = trigger.getBoundingClientRect();
    const dx = event.clientX - (box.left + box.width / 2);
    const dy = event.clientY - (box.top + box.height / 2);
    if (Math.hypot(dx, dy) < 165 && Math.abs(dx) > 45) express(dx < 0 ? 'look-left' : 'look-right');
    else if (expression?.startsWith('look')) express('idle');
  }, {passive: true});
  window.addEventListener('resize', applyPosition, {passive: true});
  const interactionEvents = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'scroll', 'focusin'];
  for (const type of interactionEvents) {
    document.addEventListener(type, () => registerInteraction(), {passive: true, capture: true});
  }
  window.addEventListener('luojia:assistant-activity', () => registerInteraction());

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
        if (startAuthorization) {
          const path = relativePage(location.pathname + location.search + location.hash);
          if (path) {
            saveState(returnKey, path);
            location.assign(signIn.href);
            return;
          }
        }
        showStatus('请连接当前账号以继续对话。', 'login');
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
        frame.addEventListener('load', () => {
          for (const type of interactionEvents) {
            frame?.contentDocument?.addEventListener(type, () => registerInteraction(), {passive: true, capture: true});
          }
        });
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
    tools.hidden = true;
    say('');
    express('greet', 1350);
    close.focus();
    void connect(startAuthorization);
  }

  function startTalking() {
    if (!workbench) {
      open(true);
      return;
    }
    express('wave', 1600);
    const composer = document.querySelector('#message');
    const welcomeLink = document.querySelector('#sign-in:not([hidden])');
    if (composer?.getClientRects().length) composer.focus();
    else welcomeLink?.focus();
  }

  trigger.addEventListener('click', (event) => {
    if (suppressClick && event.detail > 0) {
      suppressClick = false;
      return;
    }
    startTalking();
  });
  close.addEventListener('click', () => drawer.close());
  drawer.addEventListener('close', () => {
    ++check;
    trigger.setAttribute('aria-expanded', 'false');
    tools.hidden = visitor;
    express('idle');
    trigger.focus();
    updateCompanionAnchors();
  });
  drawer.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !event.defaultPrevented && drawer.open) drawer.close();
  });
  window.addEventListener('message', (event) => {
    if (event.origin !== origin || event.source !== frame?.contentWindow) return;
    if (event.data?.type === 'luojia-assistant:mascot') showActivity(event.data.state);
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
  window.addEventListener('luojia:assistant-expression', (event) => showActivity(event.detail));
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') {
      registerInteraction(false);
      greetOnce();
    }
    if (!drawer.open) return;
    if (document.visibilityState === 'hidden') panel.inert = true;
    else void connect();
  });

  function greetOnce() {
    if (visitor || trigger.hidden || document.visibilityState !== 'visible') return;
    try {
      if (sessionStorage.getItem(greetingKey)) return;
      sessionStorage.setItem(greetingKey, '1');
    } catch { /* Storage restrictions limit the greeting to the current page. */ }
    express('greet', 1750);
    say('你好！需要帮忙就点我', 2450);
  }

  async function enable() {
    try {
      const response = await fetch('/chat/healthz', {cache: 'no-store', redirect: 'error'});
      if (response.status === 404) return;
    } catch { /* Keep the entry available so an unavailable service can be retried. */ }
    if (!visitor && !identifier(document.querySelector(accountMarker)?.content)) {
      // Separate product services share the platform's login rather than guessing from their page.
      try { if (!await readAccount()) return; }
      catch { return; }
    }
    trigger.hidden = false;
    tools.hidden = visitor;
    applyPosition();
    registerInteraction(false);
    if (takeState(openKey) === location.pathname + location.search + location.hash) open();
    else greetOnce();
  }

  void enable();
})();
