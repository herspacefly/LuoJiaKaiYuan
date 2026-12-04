'use strict';

const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {test} = require('node:test');
const {runInNewContext} = require('node:vm');

const source = readFileSync(join(__dirname, '../static/session-handoff.js'), 'utf8');
const origin = 'https://platform.example';
const key = 'luojia-awards:session-handoff';

async function visit({account, signedIn, saved, missing = false, blocked = false,
  login = '/awards/auth/login?next=%2Fawards%2Frepositories'}) {
  const window = {LuojiaAssistant: missing ? undefined : {readAccount: async () => account}};
  Object.assign(window, {setTimeout, clearTimeout});
  window.top = window;
  window.addEventListener = () => {};
  const storage = new Map(saved ? [[key, JSON.stringify(saved)]] : []);
  let inert = Boolean(signedIn);
  let retryClick;
  const message = {};
  const retry = {addEventListener: (_, handler) => { retryClick = handler; }};
  const status = {hidden: false, querySelector: selector =>
    selector === '[data-awards-session-message]' ? message : retry};
  const content = {
    setAttribute: (attr) => { if (attr === 'inert') inert = true; },
    removeAttribute: (attr) => { if (attr === 'inert') inert = false; },
  };
  const navigations = [];
  const document = {
    currentScript: {dataset: {awardsLogin: login, awardsAccount: signedIn,
      awardsLogout: '/awards/auth/logout', awardsCsrf: 'csrf'}},
    querySelector: (selector) => selector === '[data-awards-session-check]' ? content : status,
  };
  const navigate = (destination) => navigations.push(destination);
  const location = {origin, assign: navigate, replace: navigate};
  const fetch = async (path, options) => {
    navigations.push([options.method, path, options.body.get('csrf'), options.referrerPolicy]);
    return {ok: true};
  };
  const sessionStorage = {
    getItem: name => storage.get(name),
    setItem: (name, value) => storage.set(name, value),
    removeItem: name => { if (blocked) throw new Error('disabled'); storage.delete(name); },
  };
  runInNewContext(source, {window, document, location, sessionStorage, URL, URLSearchParams,
    fetch, setTimeout, clearTimeout});
  const snapshot = () => ({navigations, saved: JSON.parse(storage.get(key) || 'null'), inert,
    retryVisible: !retry.hidden, message: message.textContent, statusHidden: status.hidden});
  await new Promise(setImmediate);
  return {...snapshot(), retry: async (account) => {
    window.LuojiaAssistant = {readAccount: async () => account};
    retryClick();
    await new Promise(setImmediate);
    return snapshot();
  }};
}

test('a Gitea user resumes the requested awards page once per tab', async () => {
  const result = await visit({account: '7'});
  assert.deepEqual(result.navigations, ['/awards/auth/login?next=%2Fawards%2Frepositories&account=7']);
  assert.equal(result.saved.account, '7');
  const repeated = await visit({account: '7', saved: result.saved});
  assert.deepEqual(repeated.navigations, []);
  const otherAccount = await visit({account: '8', saved: result.saved});
  assert.equal(otherAccount.navigations.length, 1);
});

test('a guest stays on the board and handoff cannot redirect off-site', async () => {
  assert.deepEqual((await visit({account: ''})).navigations, []);
  assert.deepEqual((await visit({account: '7', login: 'https://external.example/awards/auth/login'}))
    .navigations, []);
});

test('an active module account must match the browser account before interaction', async () => {
  const replacement = await visit({account: '8', signedIn: '7'});
  assert.equal(replacement.inert, true);
  assert.deepEqual(replacement.navigations, ['/awards/auth/login?next=%2Fawards%2Frepositories&account=8']);
  const matched = await visit({account: '8', signedIn: '8', saved: replacement.saved});
  assert.equal(matched.inert, false);
  assert.equal(matched.saved, null);
  assert.deepEqual(matched.navigations, []);
  const signedOut = await visit({account: '', signedIn: '7'});
  assert.equal(signedOut.inert, true);
  assert.deepEqual(signedOut.navigations, [['POST', '/awards/auth/logout', 'csrf', 'same-origin'], '/awards/']);
});

test('a missing identity script shows a recoverable error without unlocking or navigating', async () => {
  const missing = await visit({signedIn: '7', missing: true});
  assert.equal(missing.inert, true);
  assert.equal(missing.retryVisible, true);
  assert.match(missing.message, /暂时无法核对/);
  assert.deepEqual(missing.navigations, []);
  const recovered = await missing.retry('7');
  assert.equal(recovered.inert, false);
  assert.equal(recovered.statusHidden, true);
});

test('a positive account match unlocks even if session storage is blocked', async () => {
  const result = await visit({signedIn: '7', account: '7', blocked: true});
  assert.equal(result.inert, false);
  assert.equal(result.statusHidden, true);
});
