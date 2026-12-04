/* Live-site acceptance; generated credentials arrive only on stdin. */
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');

(async () => {
  let raw = '';
  for await (const part of process.stdin) raw += part;
  const input = JSON.parse(raw);
  const checks = [];
  let browser;
  const pass = id => checks.push({id, result: 'PASS'});
  try {
    browser = await chromium.launch({headless: true,
      args: ['--ignore-certificate-errors-spki-list=' + input.spki]});
    const page = await browser.newPage();
    page.setDefaultTimeout(30000);
    await page.goto(input.origin + '/user/login', {waitUntil: 'domcontentloaded'});
    await page.locator('[name=user_name]').fill(input.username);
    await page.locator('[name=password]').fill(input.password);
    await Promise.all([
      page.waitForURL(url => !url.pathname.includes('/user/login')),
      page.locator('form').filter({has: page.locator('[name=user_name]')}).locator('button[type=submit]').click(),
    ]);
    pass('live-native-ordinary-user-login');
    const native = async route => page.evaluate(async ({route, token}) => {
      const response = await fetch(route, {credentials: 'omit', headers: {Authorization: 'Bearer ' + token}});
      if (!response.ok) throw new Error('Native API status ' + response.status);
      return response.json();
    }, {route, token: input.platform_token});
    let posts = 0;
    let polls = 0;
    const tasks = [];
    page.on('request', request => {
      const route = new URL(request.url()).pathname;
      if (request.method() === 'POST' && /^\/api\/repos\/\d+\/sync$/.test(route)) posts++;
      if (/^\/api\/tasks\//.test(route)) polls++;
    });
    page.on('response', async response => {
      if (response.request().method() === 'POST' && /^\/api\/repos\/\d+\/sync$/.test(new URL(response.url()).pathname)) {
        const data = await response.json();
        if (data.task_id) tasks.push(data.task_id);
      }
    });
    for (const kind of ['clean', 'conflict']) {
      const fixture = input.fixtures[kind];
      await page.goto(input.origin + '/' + input.username + '/' + fixture.name, {waitUntil: 'domcontentloaded'});
      const button = page.locator('[data-sync-fork]');
      await button.waitFor();
      assert.equal(await page.locator('script[src*=luojia-lfs]').count(), 1);
      assert.equal(await page.locator('script[src*=luojia-file-view]').count(), 1);
      pass('live-native-button-and-existing-assets-' + kind);
      await button.click();
      const dialog = page.locator('dialog');
      await dialog.locator('input[type=password]').nth(0).fill(input.platform_token);
      await dialog.getByRole('button', {name: '授权并同步', exact: true}).click();
      const text = kind === 'clean' ? '同步完成。' : '发生冲突，需手动解决';
      await page.getByRole('status').filter({hasText: text}).first().waitFor({timeout: 300000});
      assert.equal(posts, kind === 'clean' ? 1 : 2);
      pass('live-browser-polling-toast-' + kind);
      const branch = await native('/api/v1/repos/' + input.username + '/' + fixture.name + '/branches/' + fixture.branch);
      if (kind === 'clean') {
        assert.notEqual(branch.commit.id, fixture.before);
        const commit = await native('/api/v1/repos/' + input.username + '/' + fixture.name + '/git/commits/' + branch.commit.id);
        const parents = commit.parents.map(p => p.sha || p.id);
        assert.ok(parents.includes(fixture.before));
        assert.ok(parents.includes(input.source_head));
        pass('live-merge-preserves-both-histories');
      } else {
        assert.equal(branch.commit.id, fixture.before);
        pass('live-conflict-preserves-target-ref');
      }
      const storage = await page.evaluate(() => JSON.stringify({session: {...sessionStorage}, local: {...localStorage}}));
      assert.ok(!storage.includes(input.platform_token));
      assert.equal(await page.locator('dialog input[type=password]').count(), 0);
      await page.screenshot({path: path.join(input.output_dir, 'live-sync-' + kind + '.png'), fullPage: false});
    }
    assert.ok(polls > 0);
    assert.equal(tasks.length, 2);
    for (let n = 0; n < tasks.length; n++) {
      const task = await native('/api/tasks/' + tasks[n] + '/status');
      assert.equal(task.status, n === 0 ? 'Succeeded' : 'Failed');
      if (n === 1) { assert.equal(task.code, 'MERGE_CONFLICT'); assert.equal(task.target_may_have_changed, false); }
    }
    pass('live-terminal-status-and-no-credential-storage');
    process.stdout.write(JSON.stringify({result: 'PASS', checks, posts, polls, tasks,
      scope: 'live ECS website/native login/browser/API/queue/worker/real GitHub public source; not private PAT validation'}, null, 2));
  } catch (error) {
    let message = String(error.message);
    for (const secret of [input.password, input.platform_token]) message = message.split(secret).join('***');
    process.stdout.write(JSON.stringify({result: 'FAIL', checks, error_type: error.name, message: message.slice(0, 500)}, null, 2));
    process.exitCode = 1;
  } finally {
    if (browser) await browser.close();
  }
})();
