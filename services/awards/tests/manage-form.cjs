'use strict';

const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const {test} = require('node:test');
const {JSDOM} = require('jsdom');

test('edition form offers only eligible reviewers in the selected unit', t => {
  const {window} = new JSDOM(`<form data-awards-edition-form data-current-reviewer="7">
    <select name="unit"><option value="">请选择</option><option value="1">甲</option>
      <option value="2">乙</option><option value="3">丙</option></select>
    <select name="initial_reviewer" required><option value="">请选择审核人</option>
      <option value="7" data-review-unit="1">我</option><option value="8" data-review-unit="1">甲成员</option>
      <option value="9" data-review-unit="2">乙成员</option></select>
    <p id="initial-reviewer-status" role="status"></p>
    <button>发布</button></form>`, {runScripts: 'outside-only'});
  t.after(() => window.close());
  window.eval(readFileSync(join(__dirname, '../static/forms.js'), 'utf8'));
  const form = window.document.querySelector('form');
  const {unit, initial_reviewer: reviewer} = form.elements;
  const choose = value => {
    unit.value = value;
    unit.dispatchEvent(new window.Event('change'));
  };
  const values = () => [...reviewer.options].map(option => option.value);
  assert.deepEqual(values(), ['']);
  assert.equal(form.querySelector('button').disabled, true);
  choose('1');
  assert.deepEqual(values(), ['', '7', '8']);
  assert.equal(reviewer.value, '7');
  choose('2');
  assert.deepEqual(values(), ['', '9']);
  assert.equal(reviewer.value, '');
  assert.equal(reviewer.validity.valueMissing, true);
  choose('3');
  assert.equal(form.querySelector('button').disabled, true);
  assert.match(form.querySelector('[role="status"]').textContent, /暂无审核人/);
});
