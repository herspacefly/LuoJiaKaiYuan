/* Public landing snapshot -> dashboard ranking card. */
(() => {
  'use strict';

  const root = document.querySelector('[data-lj-dashboard-rank]');
  if (!root) return;

  const body = root.querySelector('[data-rank-body]');
  const tabs = [...root.querySelectorAll('[data-rank-tab]')];
  let snapshot = null;
  let active = 'recent';

  const safeUrl = (value) => {
    try {
      const url = new URL(String(value), location.origin);
      return url.origin === location.origin && !url.username && !url.password ? url.href : null;
    } catch (error) {
      return null;
    }
  };

  const state = (text, error = false) => {
    const node = document.createElement('p');
    node.className = 'lj-dashboard-rank-state';
    node.textContent = text;
    if (error) node.dataset.error = '1';
    body.replaceChildren(node);
  };

  function rows() {
    const repos = snapshot && Array.isArray(snapshot.repos) ? snapshot.repos : [];
    const ranking = snapshot && Array.isArray(snapshot.ranking) ? snapshot.ranking : [];
    if (active === 'stars') return ranking.slice(0, 6);
    if (active === 'downloads') return ranking.slice(0, 6);
    return repos.slice(0, 6);
  }

  function metric(repo) {
    if (active !== 'downloads') return '★ ' + (Number(repo.stars_count) || 0);
    const value = snapshot.downloads && snapshot.downloads[repo.full_name];
    return (Number.isInteger(value) ? value : 0) + ' 次';
  }

  function render() {
    if (!snapshot) return;
    const list = rows();
    if (!list.length) {
      state('暂无公开仓库。');
      return;
    }
    const ol = document.createElement('ol');
    ol.className = 'lj-dashboard-rank-list';
    list.forEach((repo, index) => {
      const url = safeUrl(repo.html_url);
      const row = document.createElement(url ? 'a' : 'div');
      row.className = 'lj-dashboard-rank-row';
      if (url) row.href = url;
      const rank = document.createElement('span');
      rank.className = 'lj-dashboard-rank-index';
      rank.textContent = String(index + 1);
      const name = document.createElement('span');
      name.className = 'lj-dashboard-rank-name';
      name.textContent = String(repo.full_name || '');
      name.title = String(repo.full_name || '');
      const value = document.createElement('span');
      value.className = 'lj-dashboard-rank-metric';
      value.textContent = metric(repo);
      row.append(rank, name, value);
      const item = document.createElement('li');
      item.append(row);
      ol.append(item);
    });
    body.replaceChildren(ol);
  }

  function select(name) {
    active = name;
    for (const tab of tabs) tab.setAttribute('aria-selected', String(tab.dataset.rankTab === name));
    render();
  }

  for (const tab of tabs) {
    tab.addEventListener('click', () => select(tab.dataset.rankTab));
  }

  fetch((window.config?.appSubUrl || '') + '/assets/app/landing.json', {
    credentials: 'same-origin',
    headers: { Accept: 'application/json' },
  })
    .then((response) => {
      if (!response.ok) throw new Error(String(response.status));
      return response.json();
    })
    .then((payload) => {
      snapshot = payload;
      render();
    })
    .catch(() => state('排行暂时不可用，请稍后再试。', true));
})();
