const {test} = require('node:test');
const assert = require('node:assert/strict');
const {
  MAX_FILE_BYTES, shouldUseLfs, rulesForFiles, mergeAttributes, lfsUploadUrl, parseUploadContext,
} = require('./gitea-custom/public/assets/luojia-lfs.js');

test('uses the exact decimal 100 MB product boundary', () => {
  assert.equal(MAX_FILE_BYTES, 100000000);
  assert.equal(100000001 > MAX_FILE_BYTES, true);
});

test('tracks common binaries and arbitrary files above 10 MB', () => {
  assert.equal(shouldUseLfs({name: '答辩.PPTX', size: 20}), true);
  assert.equal(shouldUseLfs({name: 'notes.txt', size: 10000001}), true);
  assert.equal(shouldUseLfs({name: 'notes.txt', size: 100}), false);
  assert.deepEqual(rulesForFiles([{name: '答辩.PPTX', size: 20}], ''),
    ['"答辩.PPTX" filter=lfs diff=lfs merge=lfs -text']);
  assert.deepEqual(rulesForFiles([{name: 'raw data.bin', size: 10000001}], '实验 数据'),
    ['"实验 数据/raw data.bin" filter=lfs diff=lfs merge=lfs -text']);
});

test('preserves user attributes and adds each rule once', () => {
  const original = '*.dat text\n';
  const rules = ['*.pptx filter=lfs diff=lfs merge=lfs -text'];
  const once = mergeAttributes(original, rules);
  assert.match(once, /^\*\.dat text/m);
  assert.match(once, /珞珈开源：网页大文件规则/);
  assert.equal(mergeAttributes(once, rules), once);
});

test('derives repository branch and target path from native Gitea controls', () => {
  const doc = {
    defaultView: {location: {href: 'https://example.edu/git/alice/course/_upload/feature/docs'}},
    querySelector(selector) {
      if (selector.includes('a.section')) return {href: 'https://example.edu/git/alice/course/src/branch/feature/docs'};
      if (selector.includes('#tree_path')) return {value: '课件/week 1'};
      return null;
    },
  };
  assert.deepEqual(parseUploadContext(doc), {
    owner: 'alice', repo: 'course', branch: 'feature/docs', treePath: '课件/week 1',
  });
  assert.equal(lfsUploadUrl(parseUploadContext(doc), '/git'),
    '/git/platform/lfs/upload?owner=alice&repo=course&branch=feature%2Fdocs&directory=%E8%AF%BE%E4%BB%B6%2Fweek+1');
});
