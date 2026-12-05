(() => {
  'use strict';

  const {awardsLogin: login, awardsAccount: signedIn, awardsLogout: logout, awardsCsrf: csrf} =
    document.currentScript?.dataset || {};
  const handoffKey = 'luojia-awards:session-handoff';
  if (!login || window.top !== window || document.visibilityState === 'prerender') return;

  const content = signedIn && document.querySelector('[data-awards-session-check]');
  const status = content && document.querySelector('[data-awards-session-status]');
  const message = status && status.querySelector('[data-awards-session-message]');
  const retry = status && status.querySelector('[data-awards-session-retry]');
  let checking = false;

  function showStatus(text, canRetry = false) {
    if (!status) return;
    status.hidden = false;
    message.textContent = text;
    retry.hidden = !canRetry;
  }

  async function readAccount() {
    const assistant = window.LuojiaAssistant;
    if (!assistant) throw new Error('account unavailable');
    let timer;
    try {
      return await Promise.race([
        assistant.readAccount(),
        new Promise((_, reject) => {
          timer = window.setTimeout(() => reject(new Error('account check timed out')), 8000);
        }),
      ]);
    } finally {
      window.clearTimeout(timer);
    }
  }

  async function handoff(manual = false) {
    if (checking) return;
    checking = true;
    try {
      content?.setAttribute('inert', '');
      showStatus('正在核对当前登录账号…');
      const account = await readAccount();
      if (typeof account !== 'string') throw new Error('invalid account response');
      if (signedIn && account === signedIn) {
        content?.removeAttribute('inert');
        if (status) status.hidden = true;
        try { sessionStorage.removeItem(handoffKey); } catch { /* The current account already matches. */ }
        return;
      }
      if (!account) {
        if (!signedIn || account !== '') return;
        const url = new URL(logout, location.origin);
        if (url.origin !== location.origin || url.pathname !== '/awards/auth/logout' || !csrf) {
          throw new Error('logout unavailable');
        }
        const response = await fetch(url.pathname, {
          method: 'POST',
          credentials: 'same-origin',
          referrerPolicy: 'same-origin',
          body: new URLSearchParams({csrf}),
        });
        if (!response.ok) throw new Error('logout failed');
        location.replace('/awards/');
        return;
      }

      const url = new URL(login, location.origin);
      if (url.origin !== location.origin || url.pathname !== '/awards/auth/login') throw new Error('login unavailable');
      const now = Date.now();
      const previous = JSON.parse(sessionStorage.getItem(handoffKey) || 'null');
      if (!manual && previous?.account === account && previous.until > now) throw new Error('login already attempted');
      url.searchParams.set('account', account);
      sessionStorage.setItem(handoffKey, JSON.stringify({account, until: now + 2 * 60_000}));
      showStatus('正在连接当前珞珈开源账号…');
      location.assign(url.pathname + url.search);
    } catch {
      showStatus('暂时无法核对当前登录账号。请重试、刷新页面，或重新连接账号。', true);
    } finally {
      checking = false;
    }
  }

  retry?.addEventListener('click', () => { void handoff(true); });
  void handoff();
  if (content) window.addEventListener('pageshow', (event) => { if (event.persisted) void handoff(); });
  if (content) window.addEventListener('focus', () => { void handoff(); });
})();
