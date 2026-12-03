/* Progressive enhancement for the public repository preview. */
(() => {
  'use strict';

  function focusSearch(event, search) {
    if (event.key !== '/' || event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return;
    const target = event.target;
    if (target instanceof HTMLElement && (target.isContentEditable || target.matches('input, textarea, select'))) return;
    if (document.querySelector('dialog[open], [role="dialog"][aria-modal="true"]:not([hidden])')) return;
    event.preventDefault();
    search.focus();
  }

  function projectRow(repository) {
    if (repository.private !== false || typeof repository.html_url !== 'string' ||
        typeof repository.full_name !== 'string') return null;
    const url = new URL(repository.html_url, location.origin);
    if (url.origin !== location.origin) return null;

    const row = document.createElement('li');
    const name = document.createElement('a');
    name.href = url.href;
    name.textContent = repository.full_name;
    row.append(name);
    if (repository.description) {
      const description = document.createElement('p');
      description.textContent = repository.description;
      row.append(description);
    }
    const details = document.createElement('span');
    details.className = 'lj-public-repo-meta';
    const stars = Number.isInteger(repository.stars_count) ? repository.stars_count : 0;
    details.textContent = [repository.language, `星标 ${stars}`].filter(Boolean).join(' · ');
    row.append(details);
    return row;
  }

  async function loadPublicProjects(list, status) {
    const base = window.config?.appSubUrl || '';
    try {
      const response = await fetch(`${base}/api/v1/repos/search?limit=6&sort=updated&order=desc`, {
        credentials: 'omit',
        headers: {Accept: 'application/json'},
      });
      if (!response.ok) return;
      const {data} = await response.json();
      if (!Array.isArray(data)) return;
      const rows = data.map(projectRow).filter(Boolean).slice(0, 4);
      if (!rows.length) return;
      list.append(...rows);
      list.hidden = false;
      status.hidden = true;
    } catch {
      // The native explore link remains available when the API is disabled.
    }
  }

  const search = document.querySelector('.lj-search input');
  if (search) document.addEventListener('keydown', (event) => focusSearch(event, search));
  const projects = document.querySelector('[data-lj-public-repos]');
  const status = document.querySelector('[data-lj-public-repos-status]');
  if (projects && status) loadPublicProjects(projects, status);
})();
