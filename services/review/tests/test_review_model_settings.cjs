'use strict';

const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { test } = require('node:test');
const { JSDOM } = require('jsdom');

const root = resolve(__dirname, '../review');
const fixture = readFileSync(resolve(root, 'templates/review.html'), 'utf8');
const script = readFileSync(resolve(root, 'static/review-model-settings.js'), 'utf8');
const tick = () => new Promise((done) => setTimeout(done, 0));

test('administrator edits the site model with CSRF and can keep the saved key', async () => {
  const dom = new JSDOM(fixture, {url: 'https://platform.example/review/', runScripts: 'outside-only'});
  const { document, CustomEvent, Event } = dom.window;
  const config = {endpoint: 'https://model.example/v1/chat/completions', model: 'old-model',
                  has_key: true, enabled: true};
  const calls = [];
  dom.window.fetch = async (url, options) => {
    calls.push({url, options});
    return {ok: true, json: async () => ({settings: {
      ...config, ...(options.body ? JSON.parse(options.body) : {}),
    }})};
  };
  dom.window.eval(script);
  const details = document.getElementById('review-model-settings');
  const form = document.getElementById('review-model-form');
  document.dispatchEvent(new CustomEvent('luojia:review-session', {detail: {user: {is_admin: false}}}));
  assert.equal(details.hidden, true);
  document.dispatchEvent(new CustomEvent('luojia:review-session', {
    detail: {user: {is_admin: true}, csrf_token: 'test-csrf'},
  }));
  assert.equal(details.hidden, false);
  details.open = true;
  await tick();
  await tick();
  assert.equal(form.elements.api_key.value, '');
  assert.equal(form.elements.model.value, 'old-model');
  form.elements.model.value = 'new-model';
  form.dispatchEvent(new Event('submit', {cancelable: true}));
  await tick();
  assert.equal(calls[1].options.method, 'PUT');
  assert.equal(calls[1].options.headers['X-CSRF-Token'], 'test-csrf');
  assert.deepEqual(JSON.parse(calls[1].options.body), {
    endpoint: config.endpoint, protocol: 'chat_completions', model: 'new-model', enabled: true,
  });
  assert.equal(document.getElementById('review-model-status').textContent, '已保存。');
  dom.window.close();
});
