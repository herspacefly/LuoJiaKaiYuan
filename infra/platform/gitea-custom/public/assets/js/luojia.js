/* LuoJia UI enhancements: progressive, every feature is optional and fails silently. */
(() => {
  'use strict';
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const base = (window.config && window.config.appSubUrl) || '';

  function ready(fn) {
    if (document.readyState !== 'loading') fn();
    else document.addEventListener('DOMContentLoaded', fn);
  }

  // Cursor-following highlight (Aceternity "spotlight" / card hover glow).
  function spotlight() {
    document.querySelectorAll('[data-lj-spotlight]').forEach((el) => {
      el.addEventListener('pointermove', (e) => {
        const r = el.getBoundingClientRect();
        el.style.setProperty('--lj-mx', `${e.clientX - r.left}px`);
        el.style.setProperty('--lj-my', `${e.clientY - r.top}px`);
      }, {passive: true});
    });
  }

  // Scroll reveal (fade + rise), staggered by DOM order inside a parent.
  function reveal() {
    const items = document.querySelectorAll('.lj-reveal');
    if (!items.length) return;
    if (reduceMotion || !('IntersectionObserver' in window)) {
      items.forEach((el) => el.classList.add('lj-in'));
      return;
    }
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        const siblings = [...entry.target.parentElement.children].filter((c) => c.classList.contains('lj-reveal'));
        entry.target.style.transitionDelay = `${Math.min(siblings.indexOf(entry.target), 6) * 70}ms`;
        entry.target.classList.add('lj-in');
        io.unobserve(entry.target);
      });
    }, {rootMargin: '0px 0px -8% 0px', threshold: 0.12});
    items.forEach((el) => io.observe(el));
  }

  // Terminal typewriter on the landing page.
  function typewriter() {
    const el = document.querySelector('[data-lj-type]');
    if (!el) return;
    const url = ((window.config && window.config.appUrl) || location.origin + '/').replace(/\/$/, '');
    const lines = [
      ['cmd', `git clone ${url}/whu-cs/os-lab.git`],
      ['out', '正克隆到 \'os-lab\'... 完成。'],
      ['cmd', 'git switch -c feat/scheduler'],
      ['cmd', 'git commit -am "实现多级反馈队列调度"'],
      ['cmd', 'git push -u origin feat/scheduler'],
      ['ok', '✓ 已推送，前往网页创建 Pull Request'],
    ];
    const render = (upto, partial) => {
      el.textContent = '';
      lines.slice(0, upto).concat(partial ? [partial] : []).forEach(([kind, text]) => {
        const row = document.createElement('div');
        row.className = `lj-t-${kind}`;
        if (kind === 'cmd') {
          const p = document.createElement('span');
          p.className = 'lj-t-prompt';
          p.textContent = '$ ';
          row.append(p);
        }
        row.append(document.createTextNode(text));
        el.append(row);
      });
    };
    if (reduceMotion) { render(lines.length); return; }
    let li = 0; let ci = 0;
    const step = () => {
      if (li >= lines.length) { setTimeout(() => { li = 0; ci = 0; step(); }, 4200); return; }
      const [kind, text] = lines[li];
      if (kind !== 'cmd') { li++; render(li); setTimeout(step, 380); return; }
      ci++;
      render(li, [kind, text.slice(0, ci)]);
      if (ci >= text.length) { li++; ci = 0; setTimeout(step, 520); } else setTimeout(step, 26 + Math.random() * 40);
    };
    setTimeout(step, 500);
  }

  async function total(path) {
    const res = await fetch(`${base}/api/v1/${path}`, {credentials: 'same-origin', headers: {Accept: 'application/json'}});
    if (!res.ok) throw new Error(String(res.status));
    const header = res.headers.get('x-total-count');
    const body = await res.json();
    if (header !== null) return {count: Number(header), body};
    return {count: Array.isArray(body) ? body.length : (body.data || []).length, body};
  }

  function countUp(el, value) {
    el.dataset.value = String(value);
    if (reduceMotion || value < 2) { el.textContent = value.toLocaleString('zh-CN'); return; }
    const start = performance.now(); const dur = 1100;
    const tick = (now) => {
      const t = Math.min(1, (now - start) / dur);
      el.textContent = Math.round(value * (1 - (1 - t) ** 3)).toLocaleString('zh-CN');
      if (t < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  function relTime(iso) {
    const s = (Date.now() - new Date(iso).getTime()) / 1000;
    if (!Number.isFinite(s)) return '';
    if (s < 3600) return `${Math.max(1, Math.round(s / 60))} 分钟前更新`;
    if (s < 86400) return `${Math.round(s / 3600)} 小时前更新`;
    if (s < 86400 * 30) return `${Math.round(s / 86400)} 天前更新`;
    return `更新于 ${new Date(iso).toLocaleDateString('zh-CN')}`;
  }

  function repoCard(repo) {
    const a = document.createElement('a');
    a.className = 'lj-repo';
    a.href = repo.html_url;
    const head = document.createElement('div');
    head.className = 'lj-repo-head';
    const img = document.createElement('img');
    img.src = repo.owner && repo.owner.avatar_url ? repo.owner.avatar_url : '';
    img.alt = '';
    img.loading = 'lazy';
    const name = document.createElement('span');
    name.className = 'lj-repo-name';
    name.textContent = repo.full_name;
    head.append(img, name);
    const desc = document.createElement('p');
    desc.textContent = repo.description || '暂无简介';
    const meta = document.createElement('div');
    meta.className = 'lj-repo-meta';
    const parts = [];
    if (repo.language) parts.push(repo.language);
    parts.push(`★ ${repo.stars_count || 0}`);
    parts.push(relTime(repo.updated_at));
    parts.forEach((t) => { const s = document.createElement('span'); s.textContent = t; meta.append(s); });
    a.append(head, desc, meta);
    return a;
  }

  async function landingData() {
    const stats = document.querySelector('[data-lj-stats]');
    if (!stats) return;
    const jobs = {
      repos: total('repos/search?limit=12&sort=updated&order=desc'),
      users: total('users/search?limit=1'),
      orgs: total('orgs?limit=1'),
    };
    let shown = 0;
    await Promise.all(Object.entries(jobs).map(async ([key, job]) => {
      const el = stats.querySelector(`[data-lj-count="${key}"]`);
      try {
        const {count, body} = await job;
        countUp(el, count);
        shown++;
        if (key === 'repos') {
          const list = (body && body.data) || [];
          const section = document.querySelector('[data-lj-repos]');
          const track = document.querySelector('[data-lj-repo-track]');
          // Fewer than 3 projects looks empty; keep the section hidden until there is activity.
          if (section && track && list.length >= 3) {
            list.forEach((r) => track.append(repoCard(r)));
            // Marquee needs two copies for a seamless loop; short lists stay static.
            if (list.length >= 4 && !reduceMotion) {
              list.forEach((r) => { const c = repoCard(r); c.setAttribute('aria-hidden', 'true'); c.tabIndex = -1; track.append(c); });
              track.classList.add('lj-marquee');
              track.style.setProperty('--lj-marquee-dur', `${list.length * 6}s`);
            }
            section.hidden = false;
            reveal();
          }
        }
      } catch {
        el.closest('div').remove();
      }
    }));
    // Tiny numbers read as "empty platform"; only show the row once there is real activity.
    const repoEl = stats.querySelector('[data-lj-count="repos"]');
    const repoCount = repoEl ? Number(repoEl.dataset.value || 0) : 0;
    if (!shown || repoCount < 10) stats.remove();
    else stats.classList.add('lj-in');
  }

  // "/" focuses the landing search box (GitHub convention).
  function searchShortcut() {
    const input = document.querySelector('.lj-search input');
    if (!input) return;
    document.addEventListener('keydown', (e) => {
      if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey) return;
      const t = e.target;
      if (t && (t.isContentEditable || /^(input|textarea|select)$/i.test(t.tagName))) return;
      e.preventDefault();
      input.focus();
    });
  }

  // Elevate the navbar once the page scrolls.
  function navbarShadow() {
    const nav = document.getElementById('navbar');
    if (!nav) return;
    const update = () => nav.classList.toggle('lj-scrolled', window.scrollY > 4);
    update();
    window.addEventListener('scroll', update, {passive: true});
  }

  async function chatEntry() {
    const entries = document.querySelectorAll('template[data-lj-chat-entry]');
    if (!entries.length) return;
    try {
      const response = await fetch(`${base}/chat/healthz`, {cache: 'no-store', redirect: 'error'});
      if (response.ok && response.headers.get('content-type')?.includes('application/json')) {
        entries.forEach((entry) => entry.replaceWith(entry.content.cloneNode(true)));
      }
    } catch {
      // The optional chat service may be disabled or temporarily unavailable.
    }
  }

  ready(() => {
    document.documentElement.classList.add('lj-js');
    navbarShadow();
    spotlight();
    reveal();
    typewriter();
    searchShortcut();
    landingData();
    chatEntry();
  });
})();
