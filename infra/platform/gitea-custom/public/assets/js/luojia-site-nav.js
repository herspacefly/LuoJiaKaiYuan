(() => {
  'use strict';

  const origin = location.origin;
  const accountMarker = 'meta[name="luojia-assistant-account"]';
  const returnKey = 'luojia-site-nav:gui-return';
  const nativeLinks = new Set(['/', '/issues', '/pulls', '/milestones', '/explore/repos', '/review/', '/awards/']);
  const excludedPath = /^\/(?:chat|api|assets|platform\/api|login|user\/(?:login|logout|sign_up|oauth2)|review\/(?:login|logout|oauth|switch|static)|awards\/(?:auth|static))(?:\/|$)/i;

  function guiPath(value) {
    if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//') ||
        value.includes('\\') || value.length > 4096) return '';
    try {
      const url = new URL(value, origin);
      const path = decodeURIComponent(url.pathname);
      if (url.origin === origin && !path.startsWith('//') && !path.includes('\\') && !excludedPath.test(path)) {
        return url.pathname + url.search + url.hash;
      }
    } catch { /* Fall back to the platform home. */ }
    return '';
  }

  function connectReturnLinks() {
    const current = guiPath(location.pathname + location.search + location.hash);
    if (current) {
      document.addEventListener('click', rememberWorkbenchOrigin, true);
      document.addEventListener('auxclick', rememberWorkbenchOrigin, true);
      document.addEventListener('contextmenu', rememberWorkbenchOrigin, true);
      return;
    }
    if (location.pathname !== '/chat/') return;
    const supplied = guiPath(new URLSearchParams(location.search).get('from'));
    let target = supplied;
    try {
      if (supplied) sessionStorage.setItem(returnKey, supplied);
      else target = guiPath(sessionStorage.getItem(returnKey));
    } catch { /* A link parameter still works with storage disabled. */ }
    for (const link of document.querySelectorAll('[data-lj-gui-return]')) link.href = target || '/';

  }

  function rememberWorkbenchOrigin(event) {
    const link = event.target.closest?.('a[href]');
    if (!link) return;
    const target = new URL(link.href, origin);
    if (target.origin !== origin || target.pathname !== '/chat/') return;
    const current = guiPath(location.pathname + location.search + location.hash);
    if (!current || target.searchParams.get('from') === current) return;
    if (event.type === 'click' && !event.metaKey && !event.ctrlKey && !event.shiftKey && link.target !== '_blank') {
      try {
        sessionStorage.setItem(returnKey, current);
        return;
      } catch { /* Pass the return path in the link when storage is disabled. */ }
    }
    target.searchParams.set('from', current);
    link.href = target.pathname + target.search + target.hash;
  }

  function makeLink(path, label) {
    const anchor = document.createElement('a');
    anchor.href = path;
    anchor.textContent = label;
    return anchor;
  }

  function nativeLink(source, path) {
    const anchor = makeLink(path, source.textContent.trim());
    const icon = source.querySelector('svg');
    if (icon) anchor.prepend(document.importNode(icon, true), ' ');
    return anchor;
  }

  function trophy(anchor) {
    const namespace = 'http://www.w3.org/2000/svg';
    const icon = document.createElementNS(namespace, 'svg');
    icon.setAttribute('viewBox', '0 0 16 16');
    icon.setAttribute('width', '16');
    icon.setAttribute('height', '16');
    icon.setAttribute('aria-hidden', 'true');
    const path = document.createElementNS(namespace, 'path');
    path.setAttribute('d', 'M5 2h6v4a3 3 0 0 1-6 0ZM5 3.5H2v1.75A2.75 2.75 0 0 0 4.75 8h.5M11 3.5h3v1.75A2.75 2.75 0 0 1 11.25 8h-.5M8 9v5M5.5 14h5');
    path.setAttribute('fill', 'none');
    path.setAttribute('stroke', 'currentColor');
    path.setAttribute('stroke-width', '1.4');
    path.setAttribute('stroke-linecap', 'round');
    path.setAttribute('stroke-linejoin', 'round');
    icon.append(path);
    anchor.prepend(icon, ' ');
    return anchor;
  }

  async function populate(header) {
    const response = await fetch('/', {credentials: 'same-origin', cache: 'no-store', redirect: 'error'});
    if (!response.ok || !response.headers.get('content-type')?.includes('text/html')) return;
    const page = new DOMParser().parseFromString(await response.text(), 'text/html');
    const account = page.querySelector(accountMarker)?.content;
    if (!/^[1-9]\d{0,15}$/.test(account || '') || !Number.isSafeInteger(Number(account))) return;
    const links = new Map();
    for (const source of page.querySelectorAll('#navbar.lj-navbar .navbar-left > a.item[href]')) {
      const path = source.getAttribute('href');
      if (source.id !== 'navbar-logo' && nativeLinks.has(path)) links.set(path, nativeLink(source, path));
    }
    if (!links.size) return;
    if (!links.has('/awards/')) links.set('/awards/', trophy(makeLink('/awards/', '获奖看板')));
    links.get(header.dataset.ljSiteNav)?.setAttribute('aria-current', 'page');
    header.querySelector('[data-lj-site-links]').replaceChildren(...links.values());
    header.querySelector('[data-lj-site-tools]').hidden = false;
  }

  connectReturnLinks();
  const header = document.querySelector('[data-lj-site-nav]');
  if (header) populate(header).catch(() => { /* Keep the server-rendered navigation available. */ });
})();
