(() => {
  const panel = document.querySelector('[data-lj-contributions]');
  if (!panel) return;

  const status = panel.querySelector('[data-lj-contribution-status]');
  const view = panel.querySelector('[data-lj-contribution-view]');
  const periodSelect = panel.querySelector('[data-lj-contribution-period]');
  const grid = document.getElementById('lj-contribution-days');
  const daySummary = panel.querySelector('[data-lj-contribution-day]');
  const currentUrl = new URL(window.location.href);
  const selectedDate = currentUrl.searchParams.get('date');
  const today = new Date();
  const periods = [92, 91, 91, 92].map((length, index, lengths) => {
    const offset = lengths.slice(0, index).reduce((total, days) => total + days, 0);
    const first = new Date(today.getFullYear(), today.getMonth(), today.getDate() - offset - length + 1);
    const last = new Date(today.getFullYear(), today.getMonth(), today.getDate() - offset);
    return {first, last};
  });
  const locale = document.documentElement.lang || 'zh-CN';
  const number = new Intl.NumberFormat(locale);
  const dateLabel = new Intl.DateTimeFormat(locale, {year: 'numeric', month: 'short', day: 'numeric'});
  const rangeLabel = new Intl.DateTimeFormat(locale, {month: 'short', day: 'numeric'});

  function dateKey(day) {
    const month = String(day.getMonth() + 1).padStart(2, '0');
    const date = String(day.getDate()).padStart(2, '0');
    return `${day.getFullYear()}-${month}-${date}`;
  }

  function activityLink(key) {
    const url = new URL(currentUrl);
    if (key === selectedDate) url.searchParams.delete('date');
    else url.searchParams.set('date', key);
    url.searchParams.delete('page');
    url.hash = 'lj-activity-title';
    return url.href;
  }

  function buildCalendar(activity) {
    const maximum = Math.max(1, ...activity.values());
    let cells = [];
    let tabStop;

    function renderPeriod() {
      const {first, last} = periods[periodSelect.selectedIndex];
      const fragment = document.createDocumentFragment();
      const startPadding = (first.getDay() + 6) % 7;
      for (let index = 0; index < startPadding; index += 1) {
        const padding = document.createElement('span');
        padding.dataset.calendarPadding = '';
        padding.setAttribute('aria-hidden', 'true');
        fragment.append(padding);
      }

      cells = [];
      tabStop = null;
      for (const day = new Date(first); day <= last; day.setDate(day.getDate() + 1)) {
        const key = dateKey(day);
        const count = activity.get(key) ?? 0;
        const link = document.createElement('a');
        link.className = 'lj-contribution-cell';
        link.dataset.level = String(Math.ceil(4 * count / maximum));
        link.title = `${dateLabel.format(day)} · ${number.format(count)} 次贡献`;
        link.setAttribute('aria-label', link.title);
        link.href = activityLink(key);
        link.tabIndex = -1;
        if (key === selectedDate) {
          link.setAttribute('aria-current', 'date');
          tabStop = link;
        }
        fragment.append(link);
        cells.push(link);
      }
      tabStop ??= cells.at(-1);
      tabStop.tabIndex = 0;
      daySummary.textContent = tabStop.title;
      grid.replaceChildren(fragment);
    }

    periodSelect.addEventListener('change', renderPeriod);
    grid.addEventListener('focusin', ({target}) => {
      if (!cells.includes(target)) return;
      tabStop.tabIndex = -1;
      tabStop = target;
      tabStop.tabIndex = 0;
      daySummary.textContent = target.title;
    });
    grid.addEventListener('pointerover', ({target}) => {
      if (cells.includes(target)) daySummary.textContent = target.title;
    });
    grid.addEventListener('pointerleave', () => { daySummary.textContent = tabStop.title; });
    grid.addEventListener('keydown', (event) => {
      const index = cells.indexOf(event.target);
      const movement = {ArrowUp: -1, ArrowDown: 1, ArrowLeft: -7, ArrowRight: 7}[event.key];
      if (index < 0 || typeof movement !== 'number') return;
      event.preventDefault();
      cells[Math.max(0, Math.min(cells.length - 1, index + movement))].focus();
    });

    let active = 0;
    for (const [index, {first, last}] of periods.entries()) {
      const option = document.createElement('option');
      option.textContent = (index === 0 ? '最近 3 个月 · ' : '') + rangeLabel.formatRange(first, last);
      periodSelect.append(option);
      if (selectedDate && dateKey(first) <= selectedDate && selectedDate <= dateKey(last)) active = index;
    }
    periodSelect.selectedIndex = active;
    renderPeriod();
  }

  async function loadCalendar() {
    status.hidden = false;
    try {
      const url = new URL(panel.dataset.ljContributions, currentUrl);
      if (!panel.dataset.ljContributions || url.origin !== currentUrl.origin) throw new Error('invalid contribution URL');
      const response = await fetch(url, {mode: 'same-origin', headers: {Accept: 'application/json'}});
      if (!response.ok) throw new Error('unavailable contribution data');
      const {heatmapData, totalContributions} = await response.json();
      if (!Array.isArray(heatmapData) || !Number.isSafeInteger(totalContributions) || totalContributions < 0) {
        throw new Error('invalid contribution data');
      }
      const activity = new Map();
      for (const [timestamp, count] of heatmapData) {
        if (!Number.isSafeInteger(timestamp) || !Number.isSafeInteger(count) || count <= 0) continue;
        const key = dateKey(new Date(timestamp * 1000));
        activity.set(key, (activity.get(key) ?? 0) + count);
      }
      panel.querySelector('[data-lj-contribution-total]').textContent = `过去一年 ${number.format(totalContributions)} 次贡献`;
      if (totalContributions === 0 && !selectedDate) {
        status.hidden = false;
        status.textContent = '过去一年还没有贡献记录。完成第一次提交或评审后，这里会开始记录。';
        view.hidden = true;
        return;
      }
      buildCalendar(activity);
      view.hidden = false;
      status.hidden = true;
    } catch {
      status.textContent = '暂时无法加载贡献记录，请刷新页面重试。';
    }
  }

  loadCalendar();
})();
