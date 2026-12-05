const {test} = require('node:test');
const assert = require('node:assert/strict');
const {JSDOM} = require('jsdom');
const {controller, readState, storageKey} = require('./gitea-custom/public/assets/luojia-onboarding.js');

const user = 'new-student';
const prefix = '/' + user + '/guide';
const workbench = '<main class="page-content lj-workspace"><a href="/repo/create" data-lj-onboarding-target="create-repository">新建仓库</a></main>';
const filePath = prefix + '/src/branch/main/note.txt';
const createForm = `<main class="page-content repository new-repo">
  <form><input name="repo_name" value="guide" required><button>创建</button></form>
</main>`;
const repository = `<main class="page-content repository">
  <div class="repo-add-file"><a href="${prefix}/_upload/main/">上传文件</a></div>
  <div class="repository-menu"><a href="${prefix}/commits/branch/main">提交</a></div>
  <div id="repo-files-table"><div class="repo-file-cell name"><a class="entry-name" href="${filePath}">note.txt</a></div></div>
</main>`;

function browser(userName = user) {
  const local = new Map();
  const session = new Map();
  const windows = [];
  function open(path, content, {tab = session, autoInit = true, blocked = false} = {}) {
    const {window} = new JSDOM(`<body><nav><a data-lj-help-open>帮助</a></nav>${content}</body>`, {
      url: 'https://platform.example' + path,
    });
    windows.push(window);
    const stored = source => ({
      getItem: key => source.get(key) ?? null,
      setItem: (key, value) => source.set(key, value),
    });
    Object.defineProperty(window, 'localStorage', {get() {
      if (blocked) throw new Error('blocked');
      return stored(local);
    }});
    Object.defineProperty(window, 'sessionStorage', {value: stored(tab)});
    const {document} = window;
    const navigations = [];
    const guide = controller(document, userName, url => navigations.push(url));
    if (autoInit) guide.initNative();
    function click(text) {
      const button = [...document.querySelectorAll('button')].find(item => item.textContent === text || item.getAttribute('aria-label') === text);
      assert.ok(button, text);
      button.click();
    }
    function submit() {
      document.querySelector('form').dispatchEvent(new window.Event('submit', {bubbles: true, cancelable: true}));
    }
    return {document, navigations, click, submit, guide, tab};
  }
  return {open, local, close: () => windows.forEach(window => window.close())};
}

function clickLink(doc, selector) {
  const link = doc.querySelector(selector);
  link.addEventListener('click', event => event.preventDefault());
  link.click();
}

function begin(open) {
  const home = open('/', workbench);
  home.document.querySelector('[data-lj-onboarding-profile="novice"]').click();
  assert.match(home.document.querySelector('.lj-onboarding-popover').textContent, /从工作台开始/);
  assert.equal(home.document.querySelectorAll('.lj-onboarding-mask').length, 4);
  assert.deepEqual(home.navigations, []);
  for (let index = 0; index < 4; index++) home.click('下一步');
  assert.match(home.document.querySelector('.lj-onboarding-popover').textContent, /新建仓库/);
  clickLink(home.document, '[data-lj-onboarding-target="create-repository"]');
  assert.equal(home.guide.getState().expected, '/repo/create');
}

test('advances from successful native actions without another guide click', t => {
  const {open, close} = browser();
  t.after(close);
  begin(open);
  const create = open('/repo/create', createForm);
  assert.match(create.document.querySelector('.lj-onboarding-popover').textContent, /给项目起一个清楚的名字/);
  assert.deepEqual(create.navigations, []);
  create.submit();
  const saved = open(prefix, repository);
  assert.deepEqual(saved.navigations, []);
  saved.click('下一步');
  clickLink(saved.document, '.repo-add-file a');

  const upload = open(prefix + '/_upload/main/', `<main class="page-content repository file editor upload">
    <form class="repo-file-upload"><div class="dropzone"><div class="dz-success"><span class="dz-filename">note.txt</span></div></div></form>
  </main>`);
  assert.match(upload.document.querySelector('.lj-onboarding-popover').textContent, /选择文件并保存一个版本/);
  upload.submit();
  const files = open(prefix + '/src/branch/main', repository);
  clickLink(files.document, '.entry-name');
  const file = open(filePath, '<main class="page-content repository"><div class="file-header"></div><div class="repository-menu"><a href="' + prefix + '/commits/branch/main">提交</a></div></main>');
  file.click('下一步');
  assert.deepEqual(file.navigations, [prefix + '/commits/branch/main']);

  const commits = open(prefix + '/commits/branch/main', `<main class="page-content repository commits">
    <span class="commit-summary"><a href="${prefix}/commit/123">首个版本</a></span>
  </main>`);
  const commit = commits.document.querySelector('.repository a');
  commit.addEventListener('click', event => event.preventDefault());
  commit.click();
  assert.deepEqual(open(prefix + '/commit/123', '<main class="page-content repository"></main>').navigations,
    [prefix + '/issues/new']);

  const issue = open(prefix + '/issues/new', '<main class="page-content repository"><form id="new-issue"><input name="title" value="示例问题"></form></main>');
  issue.submit();
  assert.deepEqual(open(prefix + '/issues/1', '<main class="page-content repository view issue pull"></main>').navigations,
    ['/explore/repos']);

  const explore = open('/explore/repos', '<main class="page-content explore repositories"><form><input name="q" value="guide"></form></main>');
  explore.submit();
  assert.deepEqual(open('/explore/repos?q=guide', '<main class="page-content explore repositories"></main>').navigations,
    ['/chat/']);

  const chat = open('/chat/', `<main id="workspace-layout">
    <aside id="conversation-rail"></aside><form id="composer"></form>
    <dialog id="settings"><form id="model-form"><div class="settings-heading"></div><select id="provider"></select></form></dialog>
  </main>`, {autoInit: false});
  const dialog = chat.document.querySelector('#settings');
  chat.guide.chatReady(false, () => dialog.setAttribute('open', ''));
  chat.click('下一步');
  chat.click('下一步');
  assert.match(dialog.textContent, /个人模型/);
  assert.equal(chat.guide.getState().step, 'model');
  dialog.removeAttribute('open');
  chat.guide.chatReady(true);
  assert.equal(chat.guide.getState().status, 'completed');
  assert.match(chat.document.querySelector('[data-lj-onboarding-layer=complete]').textContent, /让 Agent 帮你操作/);
});

test('failed creation and an unrelated repository cannot trigger upload', t => {
  const {open, close} = browser();
  t.after(close);
  begin(open);
  open('/repo/create', createForm).submit();
  const error = open('/repo/create', createForm);
  assert.equal(error.guide.getState().expected, null);
  assert.deepEqual(error.navigations, []);
  assert.deepEqual(open(prefix, repository).navigations, []);
  open('/repo/create', createForm).submit();
  assert.deepEqual(open('/another/guide', repository).navigations, []);
});

test('a second tab cannot start a pending guide and pause can be resumed from help', t => {
  const {open, close} = browser();
  t.after(close);
  begin(open);
  const other = open('/', '<main class="page-content lj-workspace"></main>', {tab: new Map()});
  assert.equal(other.document.querySelector('[data-lj-onboarding-layer]'), null);
  assert.deepEqual(other.navigations, []);
  open('/repo/create', createForm).click('暂停引导');
  const home = open('/', '<main class="page-content lj-workspace"></main>');
  home.document.querySelector('[data-lj-help-open]').click();
  home.click('继续新手引导');
  assert.deepEqual(home.navigations, ['/repo/create']);
});

test('legacy completion survives the new guide and a first direct form visit stays usable', t => {
  const {open, close, local} = browser();
  t.after(close);
  const direct = open('/repo/create', createForm);
  assert.equal(direct.document.querySelector('[data-lj-onboarding-layer]'), null);
  local.set(storageKey(user, 'v1'), JSON.stringify({status: 'completed'}));
  const home = open('/', '<main class="page-content lj-workspace"></main>');
  assert.equal(readState(home.document.defaultView.localStorage, user).status, 'completed');
  assert.equal(home.document.querySelector('[data-lj-onboarding-layer]'), null);
  home.document.querySelector('[data-lj-help-open]').click();
  home.click('重新开始新手引导');
  assert.ok(home.document.querySelector('[data-lj-onboarding-profile="basic"]'));
});

test('storage denial leaves the help available', t => {
  const {open, close} = browser();
  t.after(close);
  const home = open('/', '<main class="page-content lj-workspace"></main>', {blocked: true});
  assert.equal(home.document.querySelector('[data-lj-onboarding-layer]'), null);
  home.document.querySelector('[data-lj-help-open]').click();
  assert.match(home.document.querySelector('[data-lj-onboarding-layer=help]').textContent, /获奖看板/);
});
