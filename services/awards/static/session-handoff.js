(() => {
  'use strict';

  const login = document.currentScript?.dataset.awardsLogin;
  const handoffKey = 'luojia-awards:session-handoff';
  if (!login || window.top !== window || document.visibilityState === 'prerender') return;

  async function handoff() {
    const account = await window.LuojiaAssistant?.readAccount();
    if (!account) return;
    const now = Date.now();
    const previous = JSON.parse(sessionStorage.getItem(handoffKey) || 'null');
    if (previous?.account === account && previous.until > now) return;

    const url = new URL(login, location.origin);
    if (url.origin !== location.origin || url.pathname !== '/awards/auth/login') return;
    url.searchParams.set('account', account);
    sessionStorage.setItem(handoffKey, JSON.stringify({account, until: now + 5 * 60_000}));
    location.assign(url.pathname + url.search);
  }

  handoff().catch(() => { /* Keep the page and its manual login link available. */ });
})();
