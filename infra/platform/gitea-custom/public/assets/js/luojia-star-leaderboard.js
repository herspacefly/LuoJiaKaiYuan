(() => {
  'use strict';

  const board = document.querySelector('.lj-starboard');
  const status = board?.querySelector('[data-status]');
  if (!status) return;

  const results = board.querySelector('[data-results]');
  const error = board.querySelector('[data-error]');
  const stage = board.querySelector('[data-stage]');
  const podium = board.querySelector('[data-podium]');
  const listPanel = board.querySelector('[data-list-panel]');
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
          owner: parts[0],
          shortName: parts[1],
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

  function createAvatar(owner, size) {
    const avatar = element('img', 'lj-starboard-avatar');
    avatar.alt = owner;
    avatar.loading = 'lazy';
    avatar.draggable = false;
    avatar.src = `${board.dataset.repoPrefix}user/avatar/${encodeURIComponent(owner)}/${size}`;
    return avatar;
  }

  function repoLink(repo) {
    const link = element('a', 'lj-starboard-repo-link', repo.name);
    link.href = repo.path;
    link.title = repo.name;
    return link;
  }

  function starCount(stars) {
    const count = element('span', 'lj-starboard-count');
    count.append(board.querySelector('[data-star-icon]').content.cloneNode(true), numbers.format(stars));
    count.append(element('span', 'lj-starboard-sr-only', ' Star'));
    return count;
  }

  // Read the same permission-checked pages used by the native repository UI.
  // Limit concurrent requests when scrolling or paging through a populated board.
  const requests = [];
  let activeRequests = 0;
  function drainRequests() {
    while (activeRequests < 4 && requests.length) {
      activeRequests += 1;
      requests.shift()().finally(() => {
        activeRequests -= 1;
        drainRequests();
      });
    }
  }

  function readPage(path, parse) {
    return new Promise((resolve, reject) => {
      requests.push(async () => {
        try {
          const response = await fetch(path, {
            cache: 'no-store', credentials: 'same-origin', redirect: 'error',
            signal: AbortSignal.timeout(8000),
          });
          resolve(await parse(response));
        } catch (failure) {
          reject(failure);
        }
      });
      drainRequests();
    });
  }

  function inertMarkup(markup) {
    const template = document.createElement('template');
    template.innerHTML = markup;
    return template.content;
  }

  const descriptions = new Map();
  const followers = new Map();
  const contributors = new Map();
  function memoized(cache, key, read) {
    if (!cache.has(key)) cache.set(key, read().catch(() => null));
    return cache.get(key);
  }

  async function readDescription(repo) {
    return readPage(repo.path, async response => {
      if (!response.ok) return null;
      const prefix = repo.shortName + ' - ';
      const metadata = inertMarkup(await response.text()).querySelector('meta[name="description"]')?.content;
      return metadata?.startsWith(prefix) ? metadata.slice(prefix.length).trim() : null;
    });
  }

  async function readFollowers(ownerPath) {
    return readPage(ownerPath, async response => {
      if (!response.ok) return null;
      const profile = inertMarkup(await response.text());
      const anchor = Array.from(profile.querySelectorAll('#profile-avatar-card a'))
        .find(link => link.getAttribute('href') === ownerPath + '?tab=followers');
      const match = anchor?.textContent.trim().match(/^([0-9]+)\b/);
      if (!match) return null;
      const count = Number(match[1]);
      return Number.isSafeInteger(count) ? count : null;
    });
  }

  async function readContributors(repo) {
    const path = repo.path + '/activity/contributors/data';
    for (let attempt = 0; attempt < 3; attempt += 1) {
      const data = await readPage(path, response => {
        if (response.status === 202) return undefined;
        return response.ok ? response.json() : null;
      });
      if (data === undefined) {
        if (attempt < 2) await new Promise(resolve => setTimeout(resolve, 900));
        continue;
      }
      if (!data || typeof data !== 'object') return null;
      const accounts = new Map();
      for (const { login, home_link: homeLink, total_commits: total, weeks } of Object.values(data)) {
        // Ignore anonymous commit identities and never render the response's email keys.
        if (!homeLink?.startsWith(board.dataset.repoPrefix)) continue;
        const handle = login || homeLink.slice(board.dataset.repoPrefix.length);
        if (!/^[a-z0-9][a-z0-9._-]*$/i.test(handle)) continue;
        const count = total ?? Object.values(weeks ?? {}).reduce((sum, week) => sum + (week.commits || 0), 0);
        const key = handle.toLowerCase();
        accounts.set(key, (accounts.get(key) || 0) + count);
      }
      if (!accounts.size || (accounts.size === 1 && accounts.has(repo.owner.toLowerCase()))) return null;
      return [...accounts].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).map(([handle]) => handle);
    }
    return null;
  }

  function fillRow(row, repo) {
    const details = row.querySelector('.lj-starboard-repo');
    memoized(descriptions, repo.path, () => readDescription(repo)).then(description => {
      if (!description || !row.isConnected) return;
      const paragraph = element('p', 'lj-starboard-description', description);
      paragraph.title = description;
      details.append(paragraph);
    });

    const ownerPath = board.dataset.repoPrefix + encodeURIComponent(repo.owner);
    memoized(followers, ownerPath, () => readFollowers(ownerPath)).then(count => {
      if (count === null || !row.isConnected) return;
      const summary = element('p', 'lj-starboard-followers', `${repo.owner} · ${numbers.format(count)} 位关注者`);
      summary.title = summary.textContent;
      details.querySelector('.lj-starboard-row-title').after(summary);
    });

    memoized(contributors, repo.path, () => readContributors(repo)).then(accounts => {
      if (!accounts || !row.isConnected) return;
      const group = row.querySelector('.lj-starboard-contributors');
      group.setAttribute('role', 'group');
      group.setAttribute('aria-label', '代码贡献者');
      for (const account of accounts.slice(0, 3)) {
        const avatar = createAvatar(account, 32);
        avatar.title = account;
        group.append(avatar);
      }
      if (accounts.length > 3) {
        const extra = element('span', 'lj-starboard-contributor-extra', `+${numbers.format(accounts.length - 3)}`);
        extra.title = `另有 ${numbers.format(accounts.length - 3)} 位贡献者`;
        group.append(extra);
      }
    });
  }

  const rowRepositories = new WeakMap();
  const rowObserver = new IntersectionObserver(entries => {
    for (const { target, isIntersecting } of entries) {
      if (!target.isConnected || isIntersecting) rowObserver.unobserve(target);
      if (target.isConnected && isIntersecting) fillRow(target, rowRepositories.get(target));
    }
  }, { rootMargin: '100px' });

  function createRow(repo, rank) {
    const row = element('li', 'lj-starboard-row');
    row.dataset.rank = rank;
    const identity = element('div', 'lj-starboard-identity');
    const details = element('div', 'lj-starboard-repo');
    const title = element('div', 'lj-starboard-row-title');
    title.append(repoLink(repo));
    details.append(title);
    if (repo.private) {
      const badge = element('span', 'lj-starboard-private');
      badge.append(board.querySelector('[data-private-icon]').content.cloneNode(true), '私有');
      title.append(badge);
    }
    identity.append(createAvatar(repo.owner, 48), details);
    row.append(
      element('span', 'lj-starboard-rank', `#${rank}`),
      identity,
      element('div', 'lj-starboard-contributors'),
      starCount(repo.stars),
    );
    rowRepositories.set(row, repo);
    rowObserver.observe(row);
    return row;
  }

  function engrave(name, surface) {
    const chars = Array.from(name);
    if (chars.length > 26) chars.splice(25, chars.length - 25, '…');
    const spacing = Math.min(10, 104 / Math.max(1, chars.length - 1));
    surface.style.setProperty('--engraving-size', `${Math.min(12, 190 / chars.length)}cqw`);
    chars.forEach((letter, index) => {
      const angle = (index - (chars.length - 1) / 2) * spacing;
      const rad = angle * Math.PI / 180;
      const glyph = element('span', '', letter);
      glyph.style.left = `${50 + Math.sin(rad) * 39}%`;
      glyph.style.top = `${70 - Math.cos(rad) * 37}%`;
      glyph.style.rotate = `${angle}deg`;
      surface.append(glyph);
    });
  }

  function enableRotation(ball) {
    let orientation = new DOMMatrix();
    let drag = null;
    let suppressClick = false;

    function showOrientation() {
      ball.dataset.side = orientation.m33 < 0 ? 'back' : 'front';
      ball.style.setProperty('--ball-orientation', orientation.toString());
    }

    function turn(x, y, z, degrees) {
      orientation = new DOMMatrix().rotateAxisAngleSelf(x, y, z, degrees).multiplySelf(orientation);
      showOrientation();
    }

    ball.addEventListener('pointerdown', event => {
      if (!event.isPrimary || event.button !== 0) return;
      suppressClick = false;
      const bounds = ball.getBoundingClientRect();
      drag = {
        pointer: event.pointerId, x: event.clientX, y: event.clientY,
        width: bounds.width, centerX: bounds.x + bounds.width / 2, centerY: bounds.y + bounds.height / 2,
        moved: false,
      };
      ball.setPointerCapture(event.pointerId);
    });

    ball.addEventListener('pointermove', event => {
      if (!drag || drag.pointer !== event.pointerId) return;
      const dx = event.clientX - drag.x;
      const dy = event.clientY - drag.y;
      const distance = Math.hypot(dx, dy);
      if (!distance || (!drag.moved && distance <= 4)) return;
      drag.moved = true;
      // Near the rim, a tangential drag also spins the ball in the plane of the screen.
      const spin = ((drag.x - drag.centerX) * dy - (drag.y - drag.centerY) * dx) / drag.width;
      turn(-dy, dx, spin, distance / drag.width * 360);
      drag.x = event.clientX;
      drag.y = event.clientY;
    });

    function stop(event) {
      if (!drag || drag.pointer !== event.pointerId) return;
      suppressClick = drag.moved;
      drag = null;
    }

    ball.addEventListener('pointerup', stop);
    ball.addEventListener('pointercancel', stop);
    ball.addEventListener('lostpointercapture', stop);
    ball.addEventListener('click', event => {
      if (!suppressClick || event.detail === 0) turn(0, 1, 0, 180);
      suppressClick = false;
    });
    ball.addEventListener('keydown', event => {
      const horizontal = { ArrowLeft: -30, ArrowRight: 30 };
      const vertical = { ArrowUp: 30, ArrowDown: -30 };
      if (event.key in horizontal) {
        event.preventDefault();
        turn(0, 1, 0, horizontal[event.key]);
      } else if (event.key in vertical) {
        event.preventDefault();
        turn(1, 0, 0, vertical[event.key]);
      } else if (event.key === 'Home') {
        event.preventDefault();
        orientation = new DOMMatrix();
        showOrientation();
      }
    });
  }

  function createPortraitRim() {
    const rim = element('span', 'lj-starboard-ball-rim');
    rim.setAttribute('aria-hidden', 'true');
    for (let angle = 0; angle < 360; angle += 15) {
      const facet = document.createElement('span');
      facet.style.setProperty('--rim-angle', `${angle}deg`);
      rim.append(facet);
    }
    return rim;
  }

  function createPodiumPlace(repo, rank) {
    const place = element('li', 'lj-starboard-place');
    place.dataset.rank = rank;
    const ball = element('button', 'lj-starboard-ball');
    ball.type = 'button';
    ball.title = '任意方向拖动旋转';
    ball.dataset.side = 'front';
    ball.setAttribute('aria-label', `旋转 ${repo.owner} 的头像球`);
    const portrait = createAvatar(repo.owner, 144);
    portrait.alt = '';
    const engraving = element('span', 'lj-starboard-ball-print');
    engraving.setAttribute('aria-hidden', 'true');
    engrave(repo.shortName, engraving);
    const backing = element('span', 'lj-starboard-ball-back');
    backing.setAttribute('aria-hidden', 'true');
    const inner = element('span', 'lj-starboard-ball-inner');
    inner.append(createPortraitRim(), portrait, backing, engraving);
    ball.append(inner);
    enableRotation(ball);

    const plinth = element('div', 'lj-starboard-plinth');
    const face = element('div', 'lj-starboard-plinth-face');
    face.append(element('span', 'lj-starboard-place-number', String(rank)), starCount(repo.stars));
    plinth.append(face);
    place.append(ball, repoLink(repo), plinth);
    return place;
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
    const first = page * pageSize;
    const totalPages = Math.ceil(repositories.length / pageSize);
    currentPage = page;
    list.start = first + 1;
    for (const row of list.children) rowObserver.unobserve(row);
    list.replaceChildren(...repositories.slice(first, first + pageSize).map(
      (repo, index) => createRow(repo, first + index + 1),
    ));
    listPanel.hidden = !list.children.length;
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

      const leaders = repositories.slice(0, podiumSize).map((repo, index) => createPodiumPlace(repo, index + 1));
      podium.replaceChildren(...leaders);
      stage.hidden = false;
      renderPage(0);
      status.textContent = `共 ${numbers.format(repositories.length)} 个仓库上榜`;
    } catch {
      repositories = [];
      stage.hidden = listPanel.hidden = pagination.hidden = true;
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
    listPanel.querySelector('h2').focus({ preventScroll: true });
    listPanel.scrollIntoView({ block: 'start' });
  }
  previous.addEventListener('click', () => changePage(-1));
  next.addEventListener('click', () => changePage(1));
  load();
})();
