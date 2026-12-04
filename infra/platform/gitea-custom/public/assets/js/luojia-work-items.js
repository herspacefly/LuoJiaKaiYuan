(() => {
  const workItems = document.querySelector('[data-lj-work-items-account]');
  const account = workItems?.dataset.ljWorkItemsAccount;
  if (!/^[1-9]\d*$/.test(account ?? '')) return;

  const scopes = {
    pulls: new Set(['created_by', 'assigned', 'review_requested']),
    issues: new Set(['created_by', 'assigned']),
  };

  // Gitea's public API can accept this browser request as anonymous and ignore
  // current-user filters. Read the authenticated native dashboard view instead.
  function readItems(html, source, kind) {
    const native = document.createElement('template');
    native.innerHTML = html;
    if (native.content.querySelector('meta[name="luojia-assistant-account"]')?.content !== account) {
      throw new Error('account changed');
    }

    const filters = native.content.querySelector('.dashboard.issues .list-header-search');
    for (const key of ['type', 'state', 'sort']) {
      if (filters?.querySelector(`input[type="hidden"][name="${key}"]`)?.value !== source.searchParams.get(key)) {
        throw new Error('native filters changed');
      }
    }

    const list = native.content.querySelector('.dashboard.issues #issue-list');
    if (!list || list.querySelector('.ui.error.message')) throw new Error('native list unavailable');

    const paths = [];
    const base = source.pathname.slice(0, -kind.length);
    for (const row of list.querySelectorAll(':scope > .item')) {
      const title = row.querySelector('.list-item-large-title');
      const index = row.querySelector('.item-body .index');
      const activity = row.querySelector('.item-body > div.flex-text-inline');
      if (!title?.getAttribute('href') || !index?.textContent.trim()) throw new Error('missing row fields');

      const link = new URL(title.getAttribute('href'), source);
      const parts = link.pathname.slice(base.length).split('/');
      if (link.origin !== location.origin || link.username || link.password || !link.pathname.startsWith(base) ||
          parts.length !== 4 || !parts[0] || !parts[1] || parts[2] !== kind || !/^[1-9]\d*$/.test(parts[3])) {
        throw new Error('unexpected issue link');
      }
      paths.push({
        href: link.pathname,
        title: title.textContent.trim(),
        meta: [index.textContent.trim(), activity?.textContent.replace(/\s+/g, ' ').trim()].filter(Boolean).join(' · '),
      });
      if (paths.length === 5) break;
    }
    return paths;
  }

  function itemRow(data, icon) {
    const row = document.createElement('li');
    row.className = 'lj-work-item';
    const marker = icon.cloneNode(true);
    marker.setAttribute('aria-hidden', 'true');
    marker.classList.add('tw-text-primary', 'tw-mt-1');
    const description = document.createElement('div');
    description.className = 'tw-flex tw-flex-col tw-min-w-0';
    const title = document.createElement('a');
    title.className = 'lj-work-item-title';
    title.href = data.href;
    title.textContent = data.title;
    const meta = document.createElement('span');
    meta.className = 'lj-work-item-meta';
    meta.textContent = data.meta;
    description.append(title, meta);
    row.append(marker, description);
    return row;
  }

  for (const panel of workItems.querySelectorAll('[data-lj-work-items]')) {
    const {ljWorkItems: kind} = panel.dataset;
    const allowedScopes = scopes[kind];
    if (!allowedScopes) continue;

    const filter = panel.querySelector('[data-lj-work-items-filter]');
    const view = panel.querySelector('[data-lj-work-items-link]');
    const list = panel.querySelector('[data-lj-work-items-list]');
    const status = panel.querySelector('[data-lj-work-items-status]');
    const icon = panel.querySelector('.lj-workspace-panel-header h2 svg');
    if (!filter || !view || !list || !status || !icon) continue;
    const source = new URL(view.href);
    if (source.origin !== location.origin || !source.pathname.endsWith(`/${kind}`)) continue;
    let request;

    const clearResults = () => {
      request?.abort();
      list.replaceChildren();
      list.hidden = true;
      status.hidden = true;
    };

    const load = async () => {
      if (!allowedScopes.has(filter.value)) return;
      clearResults();
      const controller = new AbortController();
      request = controller;
      const url = new URL(source);
      url.searchParams.set('type', filter.value);
      view.href = url.href;
      status.hidden = false;
      status.textContent = '正在读取…';

      try {
        const response = await fetch(url, {
          mode: 'same-origin',
          credentials: 'same-origin',
          redirect: 'error',
          cache: 'no-store',
          signal: controller.signal,
        });
        if (!response.ok || !response.headers.get('content-type')?.startsWith('text/html')) {
          throw new Error('native list unavailable');
        }
        const html = await response.text();
        if (controller.signal.aborted) return;
        const items = readItems(html, url, kind);
        list.append(...items.map(item => itemRow(item, icon)));
        list.hidden = items.length === 0;
        status.hidden = items.length > 0;
        status.textContent = items.length ? '' : '此筛选下没有打开的条目。';
      } catch {
        if (controller.signal.aborted) return;
        status.textContent = '暂时无法读取，仍可从查看全部打开原生列表。';
      }
    };

    filter.hidden = false;
    filter.addEventListener('change', load);
    window.addEventListener('pagehide', clearResults);
    window.addEventListener('pageshow', event => {
      if (event.persisted) void load();
    });
    void load();
  }
})();
