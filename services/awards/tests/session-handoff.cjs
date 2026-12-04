'use strict';

const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {test} = require('node:test');
const {runInNewContext} = require('node:vm');

const source = readFileSync(join(__dirname, '../static/session-handoff.js'), 'utf8');
const origin = 'https://platform.example';
const key = 'luojia-awards:session-handoff';

async function visit({account, signedIn, saved, login = '/awards/auth/login?next=%2Fawards%2Frepositories'}) {
  const window = {LuojiaAssistant: {readAccount: async () => account}};
  window.top = window;
  window.addEventListener = () => {};
  const storage = new Map(saved ? [[key, JSON.stringify(saved)]] : []);
  let inert = false;
  const content = {
    setAttribute: (attr) => { if (attr === 'inert') inert = true; },
    removeAttribute: (attr) => { if (attr === 'inert') inert = false; },
  };
  const navigations = [];
  const document = {
    currentScript: {dataset: {awardsLogin: login, awardsAccount: signedIn,
      awardsLogout: '/awards/auth/logout', awardsCsrf: 'csrf'}},
    querySelector: () => content,
  };
  const navigate = (destination) => navigations.push(destination);
  const location = {origin, assign: navigate, replace: navigate};
  const fetch = async (path, options) => {
    navigations.push([options.method, path, options.body.get('csrf'), options.referrerPolicy]);
    return {ok: true};
  };
  const sessionStorage = {getItem: (name) => storage.get(name), setItem: (name, value) => storage.set(name, value),
    removeItem: (name) => storage.delete(name)};
  runInNewContext(source, {window, document, location, sessionStorage, URL, URLSearchParams, fetch});
  await new Promise(setImmediate);
  return {navigations, saved: JSON.parse(storage.get(key) || 'null'), inert};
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
