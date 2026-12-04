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

function harness({ admin = false, aiEnabled = false, staged = false } = {}) {
  const dom = new JSDOM(pageHtml(), { url: ORIGIN + '/review/', runScripts: 'outside-only', virtualConsole: new VirtualConsole() });
  const { window } = dom;
  const model = {nativeAccount: '1'};
  window.LuojiaAssistant = {readAccount: async () => model.nativeAccount};
  const calls = [];
  window.prompt = () => '同意发布';
  window.alert = (message) => { calls.push(['alert', message]); };
  window.fetch = async (url, init = {}) => {
    calls.push(['fetch', url, init.method || 'GET', init.body ? JSON.parse(init.body) : null]);
    if (url.endsWith('/platform/api/v1/review/session')) {
      return jsonResponse(200, { user: { id: 1, login: admin ? 'reviewer' : 'student', is_admin: admin },
        csrf_token: 'csrf', ai_review: aiEnabled ? AI_PROFILE : null, staged, can_review: staged });
    }
    if (url.includes('/submission-preview')) {
      return jsonResponse(200, { repo: repository(), commit_sha: SHA, base_sha: staged ? 'b'.repeat(40) : null, ai_review: AI_PROFILE });
    }
    if (url.endsWith('/platform/api/v1/review/requests') && (init.method || 'GET') === 'GET' && staged) {
      return jsonResponse(200, {requests: [{ id: 'req-1', repo: repository(),
        phase: 'awaiting_publication', status: 'awaiting_publication' }]});
    }
    if (url.endsWith('/platform/api/v1/review/repositories')) {
      return jsonResponse(200, { user: { login: admin ? 'reviewer' : 'student' }, repositories: [{ ...repository(), staged }] });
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
      submitter: { login: 'student' }, summary: '首版', status: 'pending',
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
  const tab = [...window.document.querySelectorAll('.tab')].find((node) => node.dataset.tab === 'review');
  assert.equal(tab.hidden, false, 'review tab visible for administrators');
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
    if (url.includes('/submission-preview')) {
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

test('staged update shows pending publication and binds both previewed versions', async () => {
  const { dom, window, calls } = harness({ staged: true });
  try {
    await new Promise(resolve => setTimeout(resolve, 25));
    const doc = window.document;
    assert.match(doc.getElementById('staged-request-list').textContent, /待系统发布/);
    window.prompt = () => 'student/course-lab';
    doc.getElementById('start-update').click();
    doc.getElementById('candidate-source').value = 'student/private-candidate';
    doc.getElementById('candidate-source').dispatchEvent(new window.Event('input'));
    doc.getElementById('check-candidate').click();
    await new Promise(resolve => setTimeout(resolve, 20));
    doc.getElementById('submit-summary').value = '第二版';
    doc.getElementById('submit-confirm').click();
    await new Promise(resolve => setTimeout(resolve, 20));
    const submission = calls.find(call => call[0] === 'fetch' && call[1].endsWith('/requests') && call[2] === 'POST');
    assert.equal(submission[3].source_name, 'private-candidate');
    assert.equal(submission[3].expected_commit_sha, SHA);
    assert.equal(submission[3].expected_base_sha, 'b'.repeat(40));
  } finally {
    dom.window.close();
  }
});
