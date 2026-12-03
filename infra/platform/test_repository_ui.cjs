const {test} = require('node:test');
const assert = require('node:assert/strict');
const {JSDOM} = require('jsdom');
const fs = require('node:fs');
const code = fs.readFileSync(`${__dirname}/gitea-custom/public/assets/luojia-repositories.js`, 'utf8');

function page(migrate = false, error = false) {
  const dom = new JSDOM(`<div class="repository ${migrate ? 'new migrate' : 'new-repo'}">
    ${error ? '<div class="negative message">Name already exists</div>' : ''}
    <form><input name="_csrf" value="synthetic-csrf">
      <div class="field"><input name="uid" value="7"></div>
      ${migrate ? '<div class="field"><input name="clone_addr" required></div>' : ''}
      <div class="field"><input name="repo_name" required></div>
      <div class="field"><input type="checkbox" name="private"></div>
      <div class="field"><textarea name="description"></textarea></div>
      <div class="field"><input type="checkbox" name="auto_init"></div>
      <div class="field"><input name="auth_token"></div>
      <div class="field"><button type="submit">Submit</button></div>
    </form></div>`, {runScripts: 'outside-only', url: 'https://platform.example/repo/create'});
  dom.window.eval(code);
  dom.window.document.dispatchEvent(new dom.window.Event('DOMContentLoaded'));
  return dom;
}

test('new repository defaults initialize README and retain native CSRF/owner/visibility', () => {
  const dom = page(); const doc = dom.window.document;
  assert.equal(doc.querySelector('[name=auto_init]').checked, true);
  assert.equal(doc.querySelector('[name=_csrf]').value, 'synthetic-csrf');
  assert.equal(doc.querySelector('details [name=uid]'), null);
  assert.equal(doc.querySelector('details [name=private]'), null);
  assert.equal(doc.querySelector('[name=description]').required, true);
  assert.equal(doc.querySelector('[name=description]').placeholder, '简要说明项目用途');
  assert.equal(doc.querySelector('button').textContent, '一键创建仓库');
  assert.equal(doc.querySelector('details').open, false);
  dom.window.close();
});

test('migration derives name without requiring a second operation', () => {
  const dom = page(true); const doc = dom.window.document;
  const source = doc.querySelector('[name=clone_addr]');
  source.value = 'https://github.com/PYbCu/exp_learningC_personal.git';
  source.dispatchEvent(new dom.window.Event('input', {bubbles: true}));
  assert.equal(doc.querySelector('[name=repo_name]').value, 'exp_learningC_personal');
  assert.equal(doc.querySelector('[name=auto_init]').checked, false);
  assert.equal(doc.querySelector('button').textContent, '一键迁移仓库');
  dom.window.close();
});

test('failed native submission preserves options and opens advanced controls', () => {
  const dom = page(false, true); const doc = dom.window.document;
  assert.equal(doc.querySelector('[name=auto_init]').checked, false);
  assert.equal(doc.querySelector('details').open, true);
  assert.match(doc.body.textContent, /Name already exists/);
  dom.window.close();
});

test('duplicate submission is blocked and browser back permits retry', () => {
  const dom = page(); const form = dom.window.document.querySelector('form');
  const event = () => new dom.window.Event('submit', {bubbles: true, cancelable: true});
  assert.equal(form.dispatchEvent(event()), true);
  assert.equal(form.dispatchEvent(event()), false);
  dom.window.dispatchEvent(new dom.window.Event('pageshow'));
  assert.equal(form.dispatchEvent(event()), true);
  dom.window.close();
});

test('unsafe or malformed URLs do not become repository names', () => {
  const {sourceName} = require('./gitea-custom/public/assets/luojia-repositories.js');
  for (const source of ['file:///etc/passwd', 'https://user:secret@github.com/a/b.git',
    'https://github.com/a/%2e%2e.git', 'https://github.com/a/b.git?token=secret', 'bad-url']) {
    assert.equal(sourceName(source), '');
  }
});
