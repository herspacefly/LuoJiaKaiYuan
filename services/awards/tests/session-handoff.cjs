'use strict';

const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {test} = require('node:test');
const {runInNewContext} = require('node:vm');

const source = readFileSync(join(__dirname, '../static/session-handoff.js'), 'utf8');
const origin = 'https://platform.example';
const key = 'luojia-awards:session-handoff';

async function visit({account, saved, login = '/awards/auth/login?next=%2Fawards%2Frepositories'}) {
  const window = {LuojiaAssistant: {readAccount: async () => account}};
  window.top = window;
  const storage = new Map(saved ? [[key, JSON.stringify(saved)]] : []);
  const document = {currentScript: {dataset: {awardsLogin: login}}};
  const navigations = [];
  const location = {origin, assign: (destination) => navigations.push(destination)};
  const sessionStorage = {getItem: (name) => storage.get(name), setItem: (name, value) => storage.set(name, value)};
  runInNewContext(source, {window, document, location, sessionStorage, URL});
  await new Promise(setImmediate);
  return {navigations, saved: JSON.parse(storage.get(key) || 'null')};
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
