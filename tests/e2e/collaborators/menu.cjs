/* Isolated layout regression using the archived card CSS and native DOM
 * structure. No authentication, backend permissions or production writes. */
'use strict';
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

async function main() {
  const root = path.resolve(__dirname, '../../..');
  const artifactDir = path.join(root, '.local/collaborators/menu-regression');
  const baseline = fs.readFileSync(path.join(root, 'tests/fixtures/collaborators-baseline/public/assets/css/luojia.css'), 'utf8');
  const fix = fs.readFileSync(path.join(root, 'infra/platform/gitea-custom/public/assets/css/luojia-collaborators-menu-fix.css'), 'utf8');
  const digest = value => crypto.createHash('sha256').update(value).digest('hex');
  const report = {result: 'FAIL', kind: 'isolated_browser_layout_regression', checked_at: new Date().toISOString(),
    source_css_sha256: digest(baseline), fix_sha256: digest(fix), patched_css_sha256: digest(baseline + '\n' + fix),
    checks: [], production_modified: false};
  let browser;
  fs.mkdirSync(artifactDir, {recursive: true});
  fs.writeFileSync(path.join(artifactDir, 'layout-results.json'), JSON.stringify(report, null, 2) + '\n');
  try {
    assert.equal(report.source_css_sha256, '10d6d73212c675ab36cd3f9f90d51cd184aacd982b0554aed96787f11bf9c5f6');
    browser = await chromium.launch();
    const page = await browser.newPage();
    for (const width of [1280, 768, 375]) {
      await page.setViewportSize({width, height: 650});
      await page.setContent(`<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
        <style>
          body {margin: 0; padding: 16px; font: 20px/1.5 sans-serif; color: #17233b; background: white;}
          .repo-setting-content {max-width: 440px; margin: 24px auto;}
          .flex-divided-list > .item {display: flex; justify-content: space-between; align-items: center; gap: 12px;}
          .access-mode {position: relative; white-space: nowrap;}
          .access-mode .menu {position: absolute; top: 70%; right: 0; z-index: 10; min-width: 156px;
            padding: 8px; border: 1px solid #d5dbe6; border-radius: 14px; background: white;}
          .menu .item {display: block; padding: 12px 18px; border-radius: 8px; cursor: pointer;}
          .menu .item:hover {background: #edf0f5;}
          .next-card {margin-top: 12px; padding: 20px; border: 1px solid #d5dbe6; border-radius: 12px;}
        </style><style>${baseline}</style></head><body>
        <main class="page-content repository settings collaboration"><div class="repo-setting-content">
          <div class="ui attached segment"><div class="flex-divided-list items-with-main">
            <div class="item"><div class="item-main">协作者</div><div class="item-trailing">
              <div class="ui dropdown custom access-mode"><div class="text">可写权限 ▾</div>
                <div class="menu visible"><div class="item" data-value="3">管理员</div>
                <div class="item" data-value="2">可写权限</div><div class="item" data-value="1">只读权限</div></div>
              </div></div></div></div></div><div class="next-card">添加协作者</div>
        </div></main><section class="page-content explore" style="margin-top:260px">
          <div class="flex-divided-list"><div class="item">其他页面卡片</div></div></section></body></html>`);
      const visibleItems = () => page.locator('.access-mode .menu .item').evaluateAll(items => items.map(item => {
        const r = item.getBoundingClientRect();
        const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
        return {mode: item.dataset.value, visible: hit === item || item.contains(hit)};
      }));
      const before = await visibleItems();
      assert.equal(before.every(item => item.visible), false, 'the original deployed CSS must reproduce clipping');
      await page.addStyleTag({content: fix});
      const after = await visibleItems();
      assert.equal(after.length, 3);
      assert.equal(after.every(item => item.visible), true, 'all three actual hit targets must be unobstructed');
      for (const mode of ['1', '2', '3']) {
        await page.locator(`.access-mode .item[data-value="${mode}"]`).click();
      }
      assert.equal(await page.locator('.explore .flex-divided-list').evaluate(el => getComputedStyle(el).overflow), 'hidden');
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
      await page.screenshot({path: path.join(artifactDir, `native-menu-${width}.png`), fullPage: true});
      report.checks.push({width, before, after, all_three_clickable: true, unrelated_card_clipping_preserved: true, result: 'PASS'});
    }
    report.result = 'PASS';
  } catch (error) {
    report.error_type = error.name;
    report.error = error.message;
  } finally {
    if (browser) await browser.close();
    fs.writeFileSync(path.join(artifactDir, 'layout-results.json'), JSON.stringify(report, null, 2) + '\n');
  }
  console.log(JSON.stringify({result: report.result, checks: report.checks.length}));
  process.exitCode = report.result === 'PASS' ? 0 : 1;
}
main();
