const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const test = require('node:test');
const {JSDOM} = require('jsdom');

const custom = `${__dirname}/gitea-custom`;
const script = readFileSync(`${custom}/public/assets/js/luojia-contributions.js`, 'utf8');
const template = readFileSync(`${custom}/templates/user/dashboard/contributions.tmpl`, 'utf8');
const url = 'https://platform.test/git/?team=dev&page=2';

function setup(t, {page = url, endpoint = '/git/me/-/heatmap', data} = {}) {
  const markup = template.replace('{{.HeatmapURL}}', endpoint).replaceAll(/{{.*?}}/g, '');
  const dom = new JSDOM(markup, {url: page, runScripts: 'outside-only'});
  t.after(() => dom.window.close());
  const {window} = dom;
  const {document} = window;
  const requests = [];
  window.fetch = (resource, options) => new Promise(resolve => requests.push({resource, options, resolve}));
  window.eval(script);
  const select = document.querySelector('select');
  return {
    window, select, requests,
    cells: () => [...document.querySelectorAll('.lj-contribution-cell')],
    total: document.querySelector('[data-lj-contribution-total]'),
    view: document.querySelector('[data-lj-contribution-view]'),
    status: document.querySelector('[data-lj-contribution-status]'),
    async load() {
      requests[0].resolve({ok: true, json: async () => data});
      await new Promise(resolve => setImmediate(resolve));
    },
    selectPeriod(index) {
      select.selectedIndex = index;
      select.dispatchEvent(new window.Event('change'));
    },
  };
}

test('the square card shows four periods with one native day filter link per date', async t => {
  const timestamp = Math.floor(Date.now() / 1000);
  const ui = setup(t, {data: {heatmapData: [[timestamp, 2], [timestamp, 1]], totalContributions: 3}});
  assert.equal(ui.requests[0].resource.href, 'https://platform.test/git/me/-/heatmap');
  assert.equal(ui.requests[0].options.mode, 'same-origin');
  await ui.load();

  assert.equal(ui.total.textContent, '过去一年 3 次贡献');
  assert.equal(ui.status.hidden, true);
  const keys = new Set();
  for (let index = 0; index < 4; index += 1) {
    ui.selectPeriod(index);
    const cells = ui.cells();
    assert.ok(cells.length >= 91 && cells.length <= 92);
    assert.equal(cells.filter(cell => cell.tabIndex === 0).length, 1);
    for (const cell of cells) {
      const link = new URL(cell.href);
      assert.equal(link.searchParams.get('team'), 'dev');
      assert.equal(link.searchParams.has('page'), false);
      assert.equal(link.hash, '#lj-activity-title');
      keys.add(link.searchParams.get('date'));
    }
  }
  assert.equal(keys.size, 366);

  ui.selectPeriod(0);
  const cells = ui.cells();
  assert.equal(cells.at(-1).dataset.level, '4');
  assert.match(cells.at(-1).title, /3 次贡献/);
  cells.at(-1).focus();
  cells.at(-1).dispatchEvent(new ui.window.KeyboardEvent('keydown', {key: 'ArrowLeft', bubbles: true}));
  assert.equal(ui.window.document.activeElement, cells.at(-8));
  assert.equal(cells.at(-8).tabIndex, 0);
});

test('selected dates restore the correct period and can be cleared', async t => {
  const day = new Date();
  day.setDate(day.getDate() - 183);
  const selected = [day.getFullYear(), String(day.getMonth() + 1).padStart(2, '0'), String(day.getDate()).padStart(2, '0')].join('-');
  const ui = setup(t, {page: `${url}&date=${selected}`, data: {heatmapData: [], totalContributions: 0}});
  await ui.load();
  assert.equal(ui.select.selectedIndex, 2);
  const active = ui.cells().find(cell => cell.getAttribute('aria-current') === 'date');
  assert.equal(active.tabIndex, 0);
  assert.equal(new URL(active.href).searchParams.has('date'), false);
});

test('an empty year shows an explanation instead of an empty calendar', async t => {
  const ui = setup(t, {data: {heatmapData: [], totalContributions: 0}});
  await ui.load();
  assert.equal(ui.view.hidden, true);
  assert.equal(ui.status.hidden, false);
  assert.match(ui.status.textContent, /还没有贡献记录/);
});

test('invalid data and off-site activity paths keep the rest of the dashboard usable', async t => {
  const offsite = setup(t, {endpoint: '//example.test/activity'});
  assert.equal(offsite.requests.length, 0);
  assert.match(offsite.status.textContent, /暂时无法加载/);
  const invalid = setup(t, {data: {heatmapData: [], totalContributions: '12'}});
  await invalid.load();
  assert.equal(invalid.view.hidden, true);
  assert.match(invalid.status.textContent, /暂时无法加载/);
});
