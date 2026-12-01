(() => {
  'use strict';

  const board = document.querySelector('.lj-starboard');
  const status = board?.querySelector('[data-status]');
  if (!status) return;

  const results = board.querySelector('[data-results]');
  const error = board.querySelector('[data-error]');
  const podium = board.querySelector('[data-podium]');
  const list = board.querySelector('[data-list]');
  const pagination = board.querySelector('[data-pagination]');
  const previous = pagination.querySelector('[data-previous]');
  const next = pagination.querySelector('[data-next]');
  const pageSize = 20;
  const podiumSize = 3;
  const mine = board.dataset.scope === 'mine';
  const numbers = new Intl.NumberFormat(document.documentElement.lang || undefined);
  let repositories = [];
  let currentPage = 0;
  let loading = false;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  async function fetchRepositories() {
    const url = new URL(board.dataset.searchUrl, location.origin);
    // ID ordering keeps equally starred repositories on stable source pages.
    url.search = new URLSearchParams({ sort: 'id', order: 'asc', limit: '50', private: String(mine) });
    if (mine) {
      if (!/^[1-9]\d*$/.test(board.dataset.ownerId ?? '') || !board.dataset.ownerName) {
        throw new Error('Missing signed-in owner');
      }
      url.searchParams.set('uid', board.dataset.ownerId);
      url.searchParams.set('exclusive', 'true');
    } else {
      url.searchParams.set('is_private', 'false');
    }

    const collected = [];
    let sourceTotal;
    let fetched = 0;
    let lastId = 0;
    for (let page = 1; ; page += 1) {
      url.searchParams.set('page', String(page));
      const response = await fetch(url, {
        cache: 'no-store', credentials: 'same-origin', redirect: 'error',
        signal: AbortSignal.timeout(15_000),
      });
      if (!response.ok) throw new Error('Repository search failed');

      const { ok, data } = await response.json();
      const total = response.headers.get('X-Total-Count');
      if (!ok || !Array.isArray(data) || !/^\d+$/.test(total ?? '')) {
        throw new Error('Invalid repository search response');
      }
      sourceTotal ??= Number(total);
      if (sourceTotal !== Number(total) || (!data.length && fetched < sourceTotal)) {
        throw new Error('Repository set changed during loading');
      }

      for (const { repository: repo } of data) {
        if (!Number.isSafeInteger(repo?.id) || repo.id <= lastId ||
            !Number.isSafeInteger(repo.stars_count) || repo.stars_count < 0 ||
            typeof repo.full_name !== 'string') {
          throw new Error('Invalid repository in search response');
        }
        lastId = repo.id;
        const parts = repo.full_name.split('/');
        if (parts.length !== 2 || parts.some(part => !part || part === '.' || part === '..')) {
          throw new Error('Invalid repository name');
        }
        if (mine ? parts[0].toLowerCase() !== board.dataset.ownerName.toLowerCase()
                 : repo.private !== false || repo.internal || repo.stars_count === 0) {
          continue;
        }
        collected.push({
          name: repo.full_name,
          path: board.dataset.repoPrefix + parts.map(encodeURIComponent).join('/'),
          stars: repo.stars_count,
          private: repo.private === true || repo.internal === true,
        });
      }

      fetched += data.length;
      if (fetched >= sourceTotal) break;
    }

    return collected.sort((left, right) => {
      const byStars = right.stars - left.stars;
      const byName = left.name.localeCompare(right.name, 'en', { sensitivity: 'base' });
      return byStars || byName || (left.name < right.name ? -1 : Number(left.name > right.name));
    });
  }

  const descriptions = new Map();

  function showDescription(repo, name) {
    if (!descriptions.has(repo.path)) {
      descriptions.set(repo.path, fetch(repo.path, {
        cache: 'no-store', credentials: 'same-origin', redirect: 'error',
        signal: AbortSignal.timeout(8000),
      }).then(async response => {
        if (!response.ok) return '';
        const html = new DOMParser().parseFromString(await response.text(), 'text/html');
        const prefix = repo.name.split('/')[1] + ' - ';
        const metadata = html.querySelector('head meta[name="description"]')?.content;
        return metadata?.startsWith(prefix) ? metadata.slice(prefix.length).trim() : '';
      }).catch(() => ''));
    }
    descriptions.get(repo.path).then(description => {
      if (description && name.isConnected) {
        const paragraph = element('p', 'lj-starboard-description', description);
        paragraph.title = description;
        name.append(paragraph);
        if (name.closest('.lj-starboard-card')) {
          const toggle = element('button', 'lj-starboard-description-toggle', '简介');
          toggle.type = 'button';
          toggle.setAttribute('aria-expanded', 'false');
          paragraph.id = `lj-starboard-description-${name.closest('li').dataset.rank}`;
          toggle.setAttribute('aria-controls', paragraph.id);
          toggle.addEventListener('click', () => {
            const expanded = name.classList.toggle('lj-starboard-description-open');
            toggle.setAttribute('aria-expanded', String(expanded));
          });
          paragraph.before(toggle);
        }
      }
    });
  }

  const descriptionTargets = new WeakMap();
  const descriptionObserver = new IntersectionObserver(entries => {
    for (const { target, isIntersecting } of entries) {
      if (!target.isConnected || isIntersecting) descriptionObserver.unobserve(target);
      if (target.isConnected && isIntersecting) showDescription(descriptionTargets.get(target), target);
    }
  }, { rootMargin: '100px' });

  function enablePress(target) {
    target.addEventListener('pointermove', event => {
      if (event.pointerType !== 'mouse' || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
      const bounds = target.getBoundingClientRect();
      const x = Math.max(-1, Math.min(1, (event.clientX - bounds.left) / bounds.width * 2 - 1));
      const y = Math.max(-1, Math.min(1, (event.clientY - bounds.top) / bounds.height * 2 - 1));
      target.style.setProperty('--press-x', `${x * 8}deg`);
      target.style.setProperty('--press-y', `${-y * 8}deg`);
      target.style.setProperty('--press-light', `${(x + 1) * 50}%`);
    });
    target.addEventListener('pointerleave', () => {
      target.style.removeProperty('--press-x');
      target.style.removeProperty('--press-y');
      target.style.removeProperty('--press-light');
    });
  }

  function createEntry(repo, rank, featured) {
    const entry = element('li', featured ? 'lj-starboard-place' : 'lj-starboard-row');
    entry.dataset.rank = rank;
    const position = element('span', featured ? 'lj-starboard-medal' : 'lj-starboard-rank', `#${rank}`);
    position.setAttribute('aria-label', `第 ${rank} 名`);
    const link = element('a', '', repo.name);
    link.href = repo.path;
    link.title = repo.name;
    const name = element('div', 'lj-starboard-repo');
    descriptionTargets.set(name, repo);
    descriptionObserver.observe(name);
    name.append(link);
    if (repo.private) {
      const badge = element('span', 'lj-starboard-private');
      badge.append(board.querySelector('[data-private-icon]').content.cloneNode(true), '私有');
      name.append(badge);
    }
    const count = element('span', 'lj-starboard-count');
    count.setAttribute('aria-label', `${numbers.format(repo.stars)} Star`);
    count.append(board.querySelector('[data-star-icon]').content.cloneNode(true), numbers.format(repo.stars));
    const owner = repo.name.split('/')[0];
    const avatar = element('img', 'lj-starboard-avatar');
    avatar.alt = owner;
    avatar.loading = 'lazy';
    avatar.src = `${board.dataset.repoPrefix}user/avatar/${encodeURIComponent(owner)}/${featured ? 96 : 40}`;
    if (featured) {
      const card = element('div', 'lj-starboard-card');
      card.dataset.rank = rank;
      card.append(position, name, count);
      const avatarSurface = element('div', 'lj-starboard-avatar-surface');
      avatarSurface.append(avatar);
      const cardSurface = element('div', 'lj-starboard-card-surface');
      cardSurface.append(card);
      entry.append(avatarSurface, cardSurface);
      enablePress(avatarSurface);
      enablePress(cardSurface);
    } else {
      const identity = element('div', 'lj-starboard-identity');
      identity.append(avatar, name);
      entry.append(position, identity, count);
    }
    return entry;
  }

  function drawStar(canvas) {
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const size = 280;
    const center = size / 2;
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    canvas.width = canvas.height = size;
    let seed = 62;
    function random() {
      seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
      return seed / 4294967296;
    }

    const corners = Array.from({ length: 10 }, (_, index) => {
      const angle = index * Math.PI / 5 - Math.PI / 2;
      const radius = index % 2 === 0 ? 105 : 45;
      return [center + Math.cos(angle) * radius, center + Math.sin(angle) * radius];
    });
    const glow = ctx.createRadialGradient(center, center, 0, center, center, 118);
    glow.addColorStop(0, '#428ad231');
    glow.addColorStop(1, '#428ad200');
    const particles = Array.from({ length: 520 }, (_, index) => {
      const edge = index % corners.length;
      const [a, b] = [corners[edge], corners[(edge + 1) % corners.length]];
      const t = random();
      const radius = index < 140 ? 1 : Math.sqrt(random());
      const angle = random() * Math.PI * 2;
      const start = 105 + random() * 95;
      return {
        x: center + (a[0] + (b[0] - a[0]) * t - center) * radius,
        y: center + (a[1] + (b[1] - a[1]) * t - center) * radius,
        startX: center + Math.cos(angle) * start,
        startY: center + Math.sin(angle) * start,
        size: .6 + random() * 1.7,
        alpha: .48 + random() * .47,
        delay: random() * .26,
        hue: ['255,210,111', '253,239,200', '104,195,255'][index % 3],
      };
    });

    const start = performance.now();
    function frame(now) {
      if (!canvas.isConnected) return;
      const progress = motion.matches ? 1 : Math.min(1, (now - start) / 1050);
      ctx.clearRect(0, 0, size, size);
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, size, size);
      for (const point of particles) {
        const t = Math.max(0, (progress - point.delay) / (1 - point.delay));
        const ease = 1 - (1 - t) ** 3;
        const x = point.startX + (point.x - point.startX) * ease;
        const y = point.startY + (point.y - point.startY) * ease;
        ctx.fillStyle = `rgba(${point.hue},${point.alpha * (.3 + .7 * ease)})`;
        ctx.fillRect(x, y, point.size, point.size);
      }
      if (progress < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  function addParticleStar(container) {
    const canvas = element('canvas', '');
    canvas.setAttribute('aria-hidden', 'true');
    container.append(canvas);
    drawStar(canvas);
  }

  function renderPage(page) {
    const first = podiumSize + page * pageSize;
    const totalPages = Math.ceil(Math.max(0, repositories.length - podiumSize) / pageSize);
    currentPage = page;
    list.start = first + 1;
    for (const target of list.querySelectorAll('.lj-starboard-repo')) descriptionObserver.unobserve(target);
    list.replaceChildren(...repositories.slice(first, first + pageSize).map(
      (repo, index) => createEntry(repo, first + index + 1, false),
    ));
    list.hidden = !list.children.length;
    pagination.hidden = totalPages <= 1;
    previous.disabled = page === 0;
    next.disabled = page + 1 >= totalPages;
    pagination.querySelector('[data-page]').textContent = `第 ${page + 1} / ${totalPages} 页`;
  }

  async function load() {
    if (loading) return;
    loading = true;
    error.hidden = true;
    results.setAttribute('aria-busy', 'true');
    status.hidden = false;
    delete status.dataset.empty;
    status.textContent = '正在加载榜单…';

    try {
      repositories = await fetchRepositories();
      if (!repositories.length) {
        status.textContent = mine ? '你的名下暂无仓库。' : '暂无获得 Star 的公开仓库。';
        status.dataset.empty = '';
        addParticleStar(status);
        return;
      }

      const leaders = repositories.slice(0, podiumSize).map((repo, index) => createEntry(repo, index + 1, true));
      podium.replaceChildren(...leaders);
      podium.hidden = false;
      addParticleStar(leaders[0].querySelector('.lj-starboard-card'));
      renderPage(0);
      status.textContent = `共 ${numbers.format(repositories.length)} 个仓库上榜`;
    } catch {
      repositories = [];
      podium.hidden = list.hidden = pagination.hidden = true;
      podium.replaceChildren();
      list.replaceChildren();
      status.hidden = true;
      error.hidden = false;
    } finally {
      results.setAttribute('aria-busy', 'false');
      loading = false;
    }
  }

  board.querySelector('[data-retry]').addEventListener('click', load);
  function changePage(offset) {
    renderPage(currentPage + offset);
    list.focus({ preventScroll: true });
    list.scrollIntoView({ block: 'start' });
  }
  previous.addEventListener('click', () => changePage(-1));
  next.addEventListener('click', () => changePage(1));
  load();
})();
