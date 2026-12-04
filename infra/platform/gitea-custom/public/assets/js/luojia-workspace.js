(() => {
  const search = document.querySelector('[data-lj-nav-search]');
  const menu = document.getElementById('navbar');
  const toggle = document.getElementById('navbar-expand-toggle');

  if (toggle && menu) {
    const syncExpanded = () => toggle.setAttribute('aria-expanded', String(menu.classList.contains('navbar-menu-open')));
    new MutationObserver(syncExpanded).observe(menu, {attributes: true, attributeFilter: ['class']});
    syncExpanded();
  }

  const awards = document.querySelector('[data-lj-workspace-awards]');
  if (awards && menu?.querySelector('[data-awards-nav]')) awards.hidden = false;

  const assistantLink = document.querySelector('[data-lj-nav-assistant]');
  const dashboardAssistant = document.querySelector('[data-lj-dashboard-assistant]');
  if (assistantLink || dashboardAssistant) {
    document.addEventListener('DOMContentLoaded', () => {
      const trigger = document.querySelector('[data-luojia-assistant] .lj-assistant-trigger');
      if (!trigger) return;
      const enableAssistant = () => {
        if (assistantLink) assistantLink.hidden = false;
        if (dashboardAssistant) mountDashboardAssistant(dashboardAssistant);
      };
      if (!trigger.hidden) {
        enableAssistant();
        return;
      }
      const observer = new MutationObserver(() => {
        if (trigger.hidden) return;
        observer.disconnect();
        enableAssistant();
      });
      observer.observe(trigger, {attributes: true, attributeFilter: ['hidden']});
    }, {once: true});
  }

  function mountDashboardAssistant(panel) {
    const account = document.querySelector('meta[name="luojia-assistant-account"]')?.content;
    const fullWorkbench = panel.querySelector('[data-lj-dashboard-open-chat]');
    if (!account || !/^[1-9]\d{0,15}$/.test(account) || !Number.isSafeInteger(Number(account)) || !fullWorkbench) return;

    const workbenchUrl = new URL(fullWorkbench.href);
    if (workbenchUrl.origin !== window.location.origin) return;
    const embedUrl = new URL('panel/', workbenchUrl);
    embedUrl.search = new URLSearchParams({surface: 'dashboard', account}).toString();
    const frame = document.createElement('iframe');
    frame.className = 'lj-dashboard-assistant-frame';
    frame.title = '珞珈 AI 对话';
    frame.referrerPolicy = 'no-referrer';
    frame.loading = 'lazy';
    const frameSlot = document.createElement('div');
    frameSlot.className = 'lj-dashboard-assistant-slot';
    frame.addEventListener('load', () => {
      panel.classList.remove('lj-dashboard-assistant-overlay');
      for (const type of ['pointerdown', 'pointermove', 'keydown', 'wheel', 'scroll', 'focusin']) {
        frame.contentDocument?.addEventListener(type, () => window.dispatchEvent(new Event('luojia:assistant-activity')),
          {passive: true, capture: true});
      }
    });
    document.addEventListener('pointerdown', () => {
      if (panel.classList.contains('lj-dashboard-assistant-overlay')) {
        frame.contentWindow?.postMessage({type: 'luojia-assistant:dashboard-dismiss'}, window.location.origin);
      }
    }, {passive: true});
    const avatar = panel.querySelector('.lj-ai-avatar');
    let expressionTimeout;
    window.addEventListener('message', (event) => {
      if (!frame.contentWindow || event.origin !== window.location.origin || event.source !== frame.contentWindow) return;
      if (avatar && event.data?.type === 'luojia-assistant:mascot' && ['thinking', 'done', 'idle'].includes(event.data.state)) {
        clearTimeout(expressionTimeout);
        avatar.dataset.aiExpression = event.data.state;
        window.dispatchEvent(new CustomEvent('luojia:assistant-expression', {detail: event.data.state}));
        if (event.data.state === 'done') {
          expressionTimeout = setTimeout(() => { avatar.dataset.aiExpression = 'idle'; }, 2000);
        }
      }
      if (event.data?.type === 'luojia-assistant:dashboard-session' && event.data.account === account) {
        const key = 'luojia-chat:dashboard-sync:' + account;
        try {
          if (Number(sessionStorage.getItem(key)) > Date.now()) return;
          const until = Date.now() + 120_000;
          sessionStorage.setItem(key, String(until));
          sessionStorage.setItem('luojia-chat:dashboard-return', String(until));
          window.location.replace(new URL('login', workbenchUrl).href);
        } catch { /* The full workbench remains available when tab storage is blocked. */ }
      }
      const height = event.data?.height;
      if (event.data?.type === 'luojia-assistant:dashboard-height' && Number.isInteger(height) && height >= 110 && height <= 300) {
        frameSlot.style.setProperty('--lj-dashboard-composer-height', height + 'px');
      }
      if (event.data?.type === 'luojia-assistant:dashboard-size' && typeof event.data.expanded === 'boolean') {
        panel.classList.toggle('lj-dashboard-assistant-expanded', event.data.expanded);
      }
      if (event.data?.type === 'luojia-assistant:dashboard-overlay' && typeof event.data.open === 'boolean') {
        panel.classList.toggle('lj-dashboard-assistant-overlay', event.data.open);
      }
      if (event.data?.type === 'luojia-assistant:conversation') {
        const {id} = event.data;
        if (typeof id === 'string' && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(id)) {
          workbenchUrl.searchParams.set('conversation', id);
        } else {
          workbenchUrl.searchParams.delete('conversation');
        }
        fullWorkbench.href = workbenchUrl.href;
      }
    });
    frame.src = embedUrl.href;
    frameSlot.append(frame);
    panel.append(frameSlot);
    panel.hidden = false;
  }

  if (!search || document.querySelector('.lj-home .lj-search input')) return;

  document.addEventListener('keydown', (event) => {
    if (event.key !== '/' || event.defaultPrevented || event.isComposing || event.altKey || event.ctrlKey || event.metaKey) return;
    const target = event.target;
    if (target instanceof HTMLElement && (target.isContentEditable || target.closest('input, textarea, select, [role="textbox"], dialog[open], [aria-modal="true"]'))) return;
    if (!search.getClientRects().length) return;
    search.focus();
    if (document.activeElement === search) event.preventDefault();
  });
})();
