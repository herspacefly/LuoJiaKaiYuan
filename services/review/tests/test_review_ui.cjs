/**
 * DOM-level regression test for the publish-review page.
 *
 * Run with jsdom available on NODE_PATH:
 *   NODE_PATH=/tmp/review-ui-test/node_modules node --test services/review/tests/test_review_ui.cjs
 *
 * The bug this guards: buttons are created with `{onClick: ...}`; the event
 * helper must lower-case the event type or the listener is registered as
 * "Click" and never fires.
 */
'use strict';

const { test } = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const { JSDOM, VirtualConsole } = require('jsdom');

const ROOT = path.resolve(__dirname, '..');
const ORIGIN = 'https://platform.example';
const AI_PROFILE = { destination: 'https://models.example.com/v1/chat/completions',
  model: 'fixture-model', consent_id: 'c'.repeat(64) };
const SHA = 'a'.repeat(40);

function pageHtml() {
  const raw = fs.readFileSync(path.join(ROOT, 'review/templates/review.html'), 'utf8');
  return raw
    .replace(/\{\{\s*url_for\('review\.static',\s*filename='review\.css'\s*\)\s*\}\}/g, '/review/static/review.css')
    .replace(/\{\{\s*url_for\('review\.static',\s*filename='review\.js'\s*\)\s*\}\}/g, '/review/static/review.js');
}

function jsonResponse(status, payload) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => payload,
  };
}

function repository() {
  return {
    id: 7, owner: 'student', name: 'course-lab', private: true,
    can_admin: true, can_submit: true, description: '', updated_at: '2026-11-30T00:00:00Z',
    review: null,
  };
}

function harness({ admin = false, aiEnabled = false, activeRound = false, pendingClaims = [] } = {}) {
  const dom = new JSDOM(pageHtml(), { url: ORIGIN + '/review/', runScripts: 'outside-only', virtualConsole: new VirtualConsole() });
  const { window } = dom;
  const model = {nativeAccount: '1'};
  window.LuojiaAssistant = {readAccount: async () => model.nativeAccount};
  const calls = [];
  let withdrawn = false;
  window.prompt = () => '同意发布';
  window.confirm = () => true;
  window.alert = (message) => { calls.push(['alert', message]); };
  window.fetch = async (url, init = {}) => {
    calls.push(['fetch', url, init.method || 'GET', init.body ? JSON.parse(init.body) : null]);
    if (url.endsWith('/platform/api/v1/review/session')) {
      return jsonResponse(200, { user: { id: 1, login: admin ? 'reviewer' : 'student', is_admin: admin },
        csrf_token: 'csrf', ai_review: aiEnabled ? AI_PROFILE : null });
    }
    if (url.endsWith('/platform/api/v1/review/roles')) {
      if (init.method === 'POST') {
        assert.equal(init.headers['X-CSRF-Token'], 'csrf');
        const {login, user_id, role} = JSON.parse(init.body);
        const claim = pendingClaims.find((entry) => user_id === undefined ? entry.login === login : entry.user_id === user_id);
        pendingClaims = pendingClaims.filter((entry) => entry !== claim);
        return jsonResponse(201, {role: {login: claim?.current_login || login, role,
          role_label: role === 'party' ? '分党委审核员' : '分团委审核员'}});
      }
      return jsonResponse(200, {pending_claims: pendingClaims});
    }
    if (url.endsWith('/submission-preview')) {
      return jsonResponse(200, { repo: repository(), commit_sha: SHA, ai_review: AI_PROFILE });
    }
    if (url.endsWith('/platform/api/v1/review/repositories')) {
      const repo = repository();
      if (activeRound) repo.review = {request_id: 'req-1', status: withdrawn ? 'withdrawn' : 'pending'};
      return jsonResponse(200, { user: { login: admin ? 'reviewer' : 'student' }, repositories: [repo] });
    }
    if (url.endsWith('/platform/api/v1/review/pending')) {
      return jsonResponse(200, {
        reviewer: 'reviewer',
        requests: [{
          id: 'req-1', repo: { owner: 'student', name: 'course-lab', id: 7 },
          submitter: { login: 'student' }, summary: '首版', status: 'pending',
          attempts: 1, created_at: 1796000000, updated_at: 1796000000,
          decided_by: null, decided_at: null, decision_note: null,
          published: false, published_at: null,
        }],
      });
    }
    if (url.endsWith('/requests/req-1/withdraw')) {
      withdrawn = true;
      return jsonResponse(200, {});
    }
    if (url.includes('/requests/req-1/candidate?')) {
      const params = new URL(url, ORIGIN).searchParams;
      return jsonResponse(200, params.get('path') ?
        {type: 'file', commit: SHA, path: 'readme.txt', content: '这轮提交的文件'} :
        {type: 'directory', commit: SHA, path: '', entries: [{name: 'readme.txt', type: 'file'}]});
    }
    if (url.includes('/platform/api/v1/review/requests') && (init.method || 'GET') === 'POST') {
      return jsonResponse(201, {
        request: {
          id: 'req-2', repo: { owner: 'student', name: 'course-lab', id: 7 },
          submitter: { login: 'student' }, summary: '首版', status: 'pending',
          attempts: 1, created_at: 1796000000, updated_at: 1796000000,
          decided_by: null, decided_at: null, decision_note: null,
          published: false, published_at: null, events: [{ stage: 'submitted', actor: 'student', note: '首版', created_at: 1796000000 }],
        },
      });
    }
    if (url.endsWith('/review/static/review.css')) return jsonResponse(200, {});
    return jsonResponse(200, {
      id: 'req-1', repo: { owner: 'student', name: 'course-lab', id: 7 },
      submitter: { login: 'student' }, summary: '首版', status: withdrawn ? 'withdrawn' : 'pending',
      can_withdraw: activeRound && !withdrawn, can_view_candidate: activeRound,
      attempts: 1, created_at: 1796000000, updated_at: 1796000000,
      decided_by: null, decided_at: null, decision_note: null,
      published: false, published_at: null,
      events: [{ stage: 'submitted', actor: 'student', note: '首版', created_at: 1796000000 }],
    });
  };
  window.eval(fs.readFileSync(path.join(ROOT, 'review/static/review.js'), 'utf8'));
  window.document.dispatchEvent(new window.Event('DOMContentLoaded'));
  return { dom, window, calls, model };
}

const tick = () => new Promise((resolve) => setTimeout(resolve, 0));

function buttonByText(window, text) {
  return [...window.document.querySelectorAll('button')].find((node) => node.textContent.trim() === text);
}

test('granting a membership claim uses the selected account until the username is edited', async () => {
  const { dom, window, calls } = harness({admin: true, pendingClaims: [
    {user_id: 2, login: 'first', current_login: 'FirstCurrent', role: 'league', role_label: '分团委审核员'},
    {user_id: 3, login: 'second', current_login: 'SecondCurrent', role: 'party', role_label: '分党委审核员'},
    {user_id: 4, login: 'third', role: 'league', role_label: '分团委审核员'},
  ]});
  try {
    const document = window.document;
    await tick();
    document.getElementById('tab-members').click();
    await tick();

    const form = document.getElementById('role-form');
    const loginInput = document.getElementById('role-login');
    buttonByText(window, '手动处理').click();
    assert.equal(loginInput.value, 'first');
    document.getElementById('role-kind').value = 'party';
    form.requestSubmit();
    await tick();
    const status = document.getElementById('role-status');
    const claims = document.getElementById('member-claims');
    assert.match(status.textContent, /^已授予 FirstCurrent 分党委审核员/);
    assert.doesNotMatch(claims.textContent, /first/);

    buttonByText(window, '授予分党委审核员').click();
    await tick();
    assert.match(status.textContent, /^已授予 SecondCurrent 分党委审核员/);
    assert.doesNotMatch(claims.textContent, /second/);

    buttonByText(window, '手动处理').click();
    assert.equal(loginInput.value, 'third');
    loginInput.value = 'different';
    loginInput.dispatchEvent(new window.Event('input', {bubbles: true}));
    form.requestSubmit();
    await tick();
    assert.match(status.textContent, /^已授予 different 分团委审核员/);
    assert.match(claims.textContent, /third/);
    assert.deepEqual(calls.filter(([, url, method]) => url.endsWith('/roles') && method === 'POST')
      .map(([, , , body]) => body), [
      {user_id: 2, role: 'party'}, {user_id: 3, role: 'party'}, {login: 'different', role: 'league'},
    ]);
  } finally {
    dom.window.close();
  }
});

test('identity settings show the granted role, allow reassignment and revoke it', async () => {
  const raw = fs.readFileSync(path.join(ROOT, 'review/templates/role.html'), 'utf8');
  const dom = new JSDOM(raw, {url: ORIGIN + '/review/role', runScripts: 'outside-only'});
  const {window} = dom;
  const student = {user_id: 2, login: 'student', role: 'student'};
  const admin = {user_id: 1, login: 'reviewer', role: 'campus', site_admin: true, role_label: '智慧校园部'};
  const changes = [];
  window.fetch = async (url, options = {}) => {
    if (url.endsWith('/session')) return jsonResponse(200, {user: {login: 'reviewer'}, csrf_token: 'csrf'});
    if (url.endsWith('/self-role')) return jsonResponse(200, {is_admin: true, role: 'campus'});
    if (url.endsWith('/roles/users')) return jsonResponse(200, {users: [student, admin]});
    assert.equal(options.headers['X-CSRF-Token'], 'csrf');
    if (options.method === 'POST' && url.endsWith('/roles')) {
      const {user_id, role} = JSON.parse(options.body);
      assert.equal(user_id, student.user_id);
      changes.push(role);
      student.role = role;
      return jsonResponse(201, {role: student});
    }
    assert.equal(options.method, 'DELETE');
    assert.ok(url.endsWith('/roles/2'));
    changes.push('student');
    student.role = 'student';
    return jsonResponse(200, {removed: 2});
  };

  try {
    window.eval(fs.readFileSync(path.join(ROOT, 'review/static/role.js'), 'utf8'));
    await tick();
    assert.equal(window.document.getElementById('admin-identity').hidden, false);
    assert.equal(window.document.querySelector('.identity-row:last-child .identity-role').textContent, '智慧校园部');
    student.login = 'StudentCurrent';
    for (const action of ['设为分团委', '设为分党委', '撤销审核身份']) {
      buttonByText(window, action).click();
      await tick();
      assert.match(window.document.getElementById('identity-state').textContent, /已把 StudentCurrent 设为/);
    }
    assert.deepEqual(changes, ['league', 'party', 'student']);
    assert.equal(buttonByText(window, '撤销审核身份'), undefined);
  } finally {
    dom.window.close();
  }
});

test('author can browse the submitted files and then withdraw their round', async () => {
  const { window, calls } = harness({ activeRound: true });
  await tick();
  buttonByText(window, '查看进度').click();
  await tick();
  buttonByText(window, '查看待审版本').click();
  await tick();
  buttonByText(window, 'readme.txt').click();
  await tick();
  assert.match(window.document.getElementById('detail-candidate').textContent, /这轮提交的文件/);
  buttonByText(window, '撤回申请').click();
  await tick();
  assert.deepEqual(calls.find((call) => call[1].endsWith('/req-1/withdraw')).slice(2),
    ['POST', {version: 1796000000}]);
  assert.ok(buttonByText(window, '重新提交'));
  assert.equal(buttonByText(window, '撤回申请'), undefined);
  assert.match(window.document.getElementById('detail-action-state').textContent, /已撤回/);
});

test('申请发布 opens the submit form and submits a request', async () => {
  const { window, calls } = harness();
  await tick();
  await tick();
  const apply = buttonByText(window, '申请发布');
  assert.ok(apply, '申请发布 button rendered');
  apply.dispatchEvent(new window.Event('click', { bubbles: true }));
  const form = window.document.getElementById('submit-form');
  assert.equal(form.hidden, false, 'submit form becomes visible after clicking 申请发布');

  window.document.getElementById('submit-summary').value = '首版发布说明';
  const confirm = buttonByText(window, '提交审核');
  confirm.dispatchEvent(new window.Event('click', { bubbles: true }));
  await tick();
  await tick();
  const posted = calls.find((call) => call[0] === 'fetch' && call[2] === 'POST'
    && String(call[1]).endsWith('/platform/api/v1/review/requests'));
  assert.ok(posted, '提交审核 posts to the review API');
  assert.deepEqual(posted[3], { owner: 'student', name: 'course-lab', summary: '首版发布说明' });
});

test('审核员 sees the pending request and can approve it', async () => {
  const { window, calls } = harness({ admin: true });
  await tick();
  await tick();
  const tab = [...window.document.querySelectorAll('.tab')].find((node) => node.dataset.tab === 'publish');
  assert.equal(tab.hidden, false, 'publish tab visible for administrators');
  tab.dispatchEvent(new window.Event('click', { bubbles: true }));
  await tick();
  await tick();

  const approve = buttonByText(window, '通过');
  assert.ok(approve, '通过 button rendered in the pending list');
  approve.dispatchEvent(new window.Event('click', { bubbles: true }));
  await tick();
  await tick();

  const decision = calls.find((call) => call[0] === 'fetch' && call[2] === 'POST'
    && String(call[1]).includes('/decision'));
  assert.ok(decision, 'decision posted');
  assert.equal(decision[3].decision, 'approved');
  assert.equal(decision[3].version, 1796000000);
});

test('shows exact model destination before author permits immutable source to leave', async () => {
  const { window, calls } = harness({ aiEnabled: true });
  await tick();
  buttonByText(window, '申请发布').click();
  await tick();
  const checkbox = window.document.getElementById('submit-ai-consent');
  const scope = window.document.getElementById('submit-ai-scope');
  assert.equal(scope.hidden, false);
  assert.equal(checkbox.checked, false);
  assert.ok(scope.textContent.includes(AI_PROFILE.destination));
  assert.ok(scope.textContent.includes(SHA.slice(0, 12)));
  checkbox.checked = true;
  window.document.getElementById('submit-summary').value = '同意审查此提交';
  buttonByText(window, '提交审核').click();
  await tick();
  const posted = calls.find((call) => call[0] === 'fetch' && call[2] === 'POST');
  assert.equal(posted[3].ai_review_consent, AI_PROFILE.consent_id);
  assert.equal(posted[3].expected_commit_sha, SHA);
});

function repositoryPage({ query = '', reviewAccount = 1 } = {}) {
  const dom = new JSDOM('<div class="repository"><div class="repo-header"><div class="flex-text-block"></div>' +
    '<div class="flex-text-block"></div></div></div>' +
    '<script data-lj-review-owner="student" data-lj-review-repo="course-lab" data-lj-review-account="1"></script>',
  { url: ORIGIN + '/student/course-lab' + query, runScripts: 'outside-only', virtualConsole: new VirtualConsole() });
  const {window} = dom;
  const model = {nativeAccount: '1', reviewAccount};
  const calls = [];
  window.LuojiaAssistant = {readAccount: async () => model.nativeAccount};
  window.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  Object.defineProperty(window.document, 'currentScript', {get: () => window.document.querySelector('script')});
  window.fetch = async (url, init) => {
    calls.push([url, init]);
    if (url.endsWith('/session')) {
      if (model.reviewAccount === null) return jsonResponse(401, {});
      return jsonResponse(200, {user: {id: model.reviewAccount}, csrf_token: 'review-csrf'});
    }
    if (url.endsWith('/submission-preview')) {
      return jsonResponse(200, {repo: repository(), commit_sha: SHA, ai_review: AI_PROFILE});
    }
    return jsonResponse(201, {request: {status: 'pending'}});
  };
  const script = path.resolve(ROOT, '../../infra/platform/gitea-custom/public/assets/js/luojia-repo-review.js');
  window.eval(fs.readFileSync(script, 'utf8'));
  const dialog = window.document.querySelector('dialog');
  function submit() {
    dialog.querySelector('textarea').value = '仓库页面的申请说明';
    dialog.querySelector('form').dispatchEvent(new window.Event('submit', {cancelable: true}));
  }
  return {window, dialog, calls, model, submit};
}

test('review stops a mutation when the browser account has changed', async () => {
  const {window, calls, model} = harness();
  await tick();
  buttonByText(window, '申请发布').click();
  window.document.getElementById('submit-summary').value = '发布说明';
  model.nativeAccount = '2';
  buttonByText(window, '提交审核').click();
  await tick();
  assert.equal(window.document.querySelector('.review-layout').inert, true);
  assert.equal(calls.some((call) => call[2] === 'POST'), false);
  assert.ok(Number(window.sessionStorage.getItem('luojia-review:reconnect')) > Date.now());
});

test('private repository submits in place with the fixed commit, CSRF and consent off by default', async () => {
  const {window, dialog, calls, submit} = repositoryPage();
  buttonByText(window, '申请发布审核').click();
  await tick();
  assert.equal(dialog.open, true);
  assert.equal(dialog.querySelector('input[type="checkbox"]').checked, false);
  assert.ok(dialog.textContent.includes(AI_PROFILE.destination));
  submit();
  submit();
  await tick();
  const posts = calls.filter(([, init]) => init.method === 'POST');
  assert.equal(posts.length, 1);
  const [[url, init]] = posts;
  assert.equal(url, '/platform/api/v1/review/requests');
  assert.equal(init.headers['X-CSRF-Token'], 'review-csrf');
  assert.deepEqual(JSON.parse(init.body), {
    owner: 'student', name: 'course-lab', summary: '仓库页面的申请说明', expected_commit_sha: SHA,
  });
  assert.ok(dialog.textContent.includes('申请已提交，等待审核。'));
  assert.equal(window.location.pathname, '/student/course-lab');
});

test('repository blocks submission after native account changes', async () => {
  const {window, dialog, model, calls, submit} = repositoryPage();
  buttonByText(window, '申请发布审核').click();
  await tick();
  model.nativeAccount = '2';
  submit();
  await tick();
  assert.equal(calls.some(([, init]) => init.method === 'POST'), false);
  assert.match(dialog.querySelector('[role="status"]').textContent, /站点账号已切换/);
});

test('a mismatched review grant automatically starts reauthorization without previewing or posting', async () => {
  const {window, dialog, model, calls, submit} = repositoryPage();
  model.reviewAccount = 2;
  buttonByText(window, '申请发布审核').click();
  await tick();
  const authorize = dialog.querySelector('a[href="/review/"]');
  assert.equal(authorize.hidden, false);
  const saved = JSON.parse(window.sessionStorage.getItem('luojia-review:repository-submission'));
  assert.deepEqual({account: saved.account, owner: saved.owner, name: saved.name},
    {account: '1', owner: 'student', name: 'course-lab'});
  submit();
  await tick();
  assert.equal(calls.length, 1);
  assert.ok(calls[0][0].endsWith('/session'));
});

test('explicit repository entry starts Gitea authorization and remembers the matching account', async () => {
  const {window, dialog, calls} = repositoryPage({reviewAccount: null});
  assert.equal(calls.length, 0);
  buttonByText(window, '申请发布审核').click();
  await tick();
  assert.match(dialog.querySelector('[role="status"]').textContent, /正在通过珞珈开源账号/);
  const saved = JSON.parse(window.sessionStorage.getItem('luojia-review:repository-submission'));
  assert.deepEqual({account: saved.account, owner: saved.owner, name: saved.name},
    {account: '1', owner: 'student', name: 'course-lab'});
  assert.equal(calls.length, 1);
});

test('an unsuccessful authorization return offers a fallback without restarting authorization', async () => {
  const {window, dialog, calls} = repositoryPage({query: '?review=prepare-publication', reviewAccount: null});
  await tick();
  assert.equal(dialog.open, true);
  assert.equal(window.location.search, '');
  assert.equal(window.sessionStorage.getItem('luojia-review:repository-submission'), null);
  assert.equal(dialog.querySelector('a[href="/review/"]').hidden, false);
  assert.equal(calls.length, 1);
});

test('reviewer signup shows pending authorization and keeps the student role', async () => {
  const raw = fs.readFileSync(path.join(ROOT, 'review/templates/role.html'), 'utf8');
  const dom = new JSDOM(raw, {url: ORIGIN + '/review/role?role=league', runScripts: 'outside-only'});
  const {window} = dom;
  try {
    window.fetch = async (url) => {
      if (url.endsWith('/session')) return jsonResponse(200, {csrf_token: 'csrf', user: {login: 'alice'}});
      return jsonResponse(200, {role: 'student', claimed: true, claimed_role: 'league',
        pending_approval: true, editable: false, is_admin: false});
    };
    window.eval(fs.readFileSync(path.join(ROOT, 'review/static/role.js'), 'utf8'));
    await new Promise(resolve => setTimeout(resolve, 20));
    assert.match(window.document.getElementById('role-state').textContent, /等待智慧校园部确认/);
    assert.match(window.document.getElementById('role-hint').textContent, /可以使用学生功能/);
    assert.equal(window.document.getElementById('role-save').disabled, true);
  } finally {
    window.close();
  }
});
