const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const test = require('node:test');
const {JSDOM} = require('jsdom');

const script = readFileSync(`${__dirname}/gitea-custom/public/assets/js/luojia-work-items.js`, 'utf8');
const dashboard = `
  <main data-lj-work-items-account="7">
    <section data-lj-work-items="issues">
      <header class="lj-workspace-panel-header"><h2><svg></svg>待处理的问题</h2></header>
      <select data-lj-work-items-filter hidden>
        <option value="assigned">分配给我的</option>
        <option value="created_by">我创建的</option>
      </select>
      <a data-lj-work-items-link href="/git/issues?type=assigned&amp;state=open&amp;sort=recentupdate">查看全部</a>
      <p data-lj-work-items-status hidden></p>
      <ul data-lj-work-items-list hidden></ul>
    </section>
  </main>`;

function nativePage({account = '7', type = 'assigned', title = '确认测试流程'} = {}) {
  return {
    ok: true,
    headers: new Headers({'content-type': 'text/html; charset=utf-8'}),
    text: async () => `
      <meta name="luojia-assistant-account" content="${account}">
      <main class="dashboard issues">
        <form class="list-header-search">
          <input type="hidden" name="type" value="${type}">
          <input type="hidden" name="state" value="open">
          <input type="hidden" name="sort" value="recentupdate">
        </form>
        <div id="issue-list">
          <div class="item">
            <a class="list-item-large-title" href="/git/student/course/issues/3">${title}</a>
            <div class="item-body">
              <a class="index">student/course#3</a>
              <div class="flex-text-inline">由测试账号创建</div>
            </div>
          </div>
        </div>
      </main>`,
  };
}

function setup(t) {
  const dom = new JSDOM(dashboard, {url: 'https://platform.test/git/', runScripts: 'outside-only'});
  t.after(() => dom.window.close());
  const {window} = dom;
  const requests = [];
  window.fetch = (url, options) => new Promise(resolve => requests.push({url, options, resolve}));
  window.eval(script);
  const filter = window.document.querySelector('select');
  return {
    window,
    requests,
    list: window.document.querySelector('ul'),
    status: window.document.querySelector('[data-lj-work-items-status]'),
    view: window.document.querySelector('[data-lj-work-items-link]'),
    select(value) {
      filter.value = value;
      filter.dispatchEvent(new window.Event('change'));
    },
  };
}

const settle = () => new Promise(resolve => setImmediate(resolve));

test('work items render escaped native text from the selected account and scope', async t => {
  const {requests, list, status, view, select} = setup(t);
  assert.equal(requests[0].url.href, 'https://platform.test/git/issues?type=assigned&state=open&sort=recentupdate');
  assert.equal(requests[0].options.credentials, 'same-origin');
  assert.equal(requests[0].options.redirect, 'error');
  assert.equal(requests[0].options.cache, 'no-store');
  requests[0].resolve(nativePage({title: '&lt;em&gt;测试任务&lt;/em&gt;'}));
  await settle();

  const item = list.querySelector('.lj-work-item-title');
  assert.equal(item.href, 'https://platform.test/git/student/course/issues/3');
  assert.equal(item.textContent, '<em>测试任务</em>');
  assert.equal(item.childElementCount, 0);
  assert.equal(list.hidden, false);
  assert.equal(status.hidden, true);

  select('created_by');
  assert.equal(new URL(view.href).searchParams.get('type'), 'created_by');
  requests[1].resolve(nativePage({type: 'assigned'}));
  await settle();
  assert.equal(list.hidden, true);
  assert.match(status.textContent, /暂时无法读取/);
});

test('superseded and prior-session items are cleared before displaying a new response', async t => {
  const {window, requests, list, status, select} = setup(t);
  select('created_by');
  assert.equal(requests[0].options.signal.aborted, true);
  requests[1].resolve(nativePage({type: 'created_by', title: '当前筛选'}));
  requests[0].resolve(nativePage({title: '旧筛选'}));
  await settle();
  assert.equal(list.querySelector('.lj-work-item-title').textContent, '当前筛选');
  assert.equal(list.childElementCount, 1);

  window.dispatchEvent(new window.PageTransitionEvent('pagehide'));
  assert.equal(list.childElementCount, 0);
  window.dispatchEvent(new window.PageTransitionEvent('pageshow', {persisted: true}));
  requests[2].resolve(nativePage({account: '8', type: 'created_by', title: '其他账号的问题'}));
  await settle();
  assert.equal(list.childElementCount, 0);
  assert.equal(list.hidden, true);
  assert.match(status.textContent, /暂时无法读取/);
});
