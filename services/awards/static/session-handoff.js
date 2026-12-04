(() => {
  'use strict';

  const {awardsLogin: login, awardsAccount: signedIn, awardsLogout: logout, awardsCsrf: csrf} =
    document.currentScript?.dataset || {};
  const handoffKey = 'luojia-awards:session-handoff';
  if (!login || window.top !== window || document.visibilityState === 'prerender') return;
  const content = signedIn && document.querySelector('[data-awards-session-check]');
  let checking = false;

  async function handoff() {
    if (checking) return;
    checking = true;
    try {
      const account = await window.LuojiaAssistant?.readAccount();
      if (signedIn && account === signedIn) {
        sessionStorage.removeItem(handoffKey);
        content?.removeAttribute('inert');
        return;
      }
      if (signedIn) content?.setAttribute('inert', '');
      if (!account) {
        if (!signedIn || account !== '') return;
        const url = new URL(logout, location.origin);
        if (url.origin !== location.origin || url.pathname !== '/awards/auth/logout' || !csrf) return;
        const response = await fetch(url.pathname, {
          method: 'POST',
          credentials: 'same-origin',
          referrerPolicy: 'same-origin',
          body: new URLSearchParams({csrf}),
        });
        if (response.ok) location.replace('/awards/');
        return;
      }
      const now = Date.now();
      const previous = JSON.parse(sessionStorage.getItem(handoffKey) || 'null');
      if (previous?.account === account && previous.until > now) return;

      const url = new URL(login, location.origin);
      if (url.origin !== location.origin || url.pathname !== '/awards/auth/login') return;
      url.searchParams.set('account', account);
      sessionStorage.setItem(handoffKey, JSON.stringify({account, until: now + 2 * 60_000}));
      location.assign(url.pathname + url.search);
    } finally {
      checking = false;
    }
  }

  function sync() {
    void handoff().catch(() => { /* Setbacks can be retried by returning to the same page. */ });
  }
  sync();
  if (content) window.addEventListener('pageshow', (event) => { if (event.persisted) sync(); });
  if (content) window.addEventListener('focus', sync);
})();
