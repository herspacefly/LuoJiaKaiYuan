/* Real Chromium against the disposable native Gitea pages; secrets only on stdin. */
const {chromium} = require('playwright');
const assert = require('node:assert/strict');

(async () => {
  let raw = '';
  for await (const chunk of process.stdin) raw += chunk;
  const {origin, username, password, serviceType = 1} = JSON.parse(raw);
  assert.ok(serviceType === 1 || serviceType === 2);
  const checks = [];
  const runtime = {playwright: require('playwright/package.json').version, node: process.version};
  let browser;
  let page;
  let diagnostics;
  let step = 'browser-start';
  function pass(id) { checks.push({id, result: 'PASS'}); }
  try {
    browser = await chromium.launch({headless: true, executablePath: chromium.executablePath()});
    runtime.chromium = browser.version();
    const context = await browser.newContext();
    page = await context.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.name));
    page.setDefaultTimeout(20000);
    step = 'browser-native-login';
    await page.goto(origin + '/user/login');
    await page.locator('[name=user_name]').fill(username);
    await page.locator('[name=password]').fill(password);
    await Promise.all([
      page.waitForURL(url => !url.pathname.includes('/user/login')),
      page.locator('form').filter({has: page.locator('[name=user_name]')}).locator('button[type=submit]').click(),
    ]);
    pass(step);

    step = 'browser-create-page-defaults';
    await page.goto(origin + '/repo/create');
    await page.getByRole('button', {name: '一键创建仓库', exact: true}).waitFor();
    assert.equal(await page.locator('[name=auto_init]').isChecked(), true);
    // Gitea 28.3 does not render a hidden CSRF input initially. Verify the
    // real authenticated submit and cross-site CSRF rejection below instead.
    assert.equal(await page.locator('details [name=uid]').count(), 0);
    assert.equal(await page.locator('details [name=private]').count(), 0);
    pass(step);

    step = 'browser-single-click-create-readme';
    await page.locator('[name=repo_name]').fill('browser-created');
    await Promise.all([
      page.waitForURL(url => url.pathname === '/' + username + '/browser-created'),
      page.getByRole('button', {name: '一键创建仓库', exact: true}).click(),
    ]);
    await page.locator('a[href*="/src/branch/"]').filter({hasText: 'README.md'}).first().waitFor();
    pass(step);

    step = 'browser-duplicate-name-visible-error';
    await page.goto(origin + '/repo/create');
    await page.locator('[name=repo_name]').fill('browser-created');
    await page.getByRole('button', {name: '一键创建仓库', exact: true}).click();
    await page.locator('.negative.message:visible, .error.message:visible').first().waitFor();
    assert.equal(await page.locator('[name=repo_name]').inputValue(), 'browser-created');
    pass(step);

    step = 'browser-cross-site-submit-rejected';
    const rejected = await page.request.post(origin + '/repo/create', {
      headers: {'Origin': 'https://attacker.invalid', 'Sec-Fetch-Site': 'cross-site'},
      form: {uid: await page.locator('[name=uid]').inputValue(), repo_name: 'browser-cross-site'},
    });
    assert.equal(rejected.status(), 403);
    pass(step);

    step = 'browser-migration-autofill-and-manual-name';
    await page.goto(origin + '/repo/migrate?service_type=' + serviceType);
    await page.getByRole('button', {name: '一键迁移仓库', exact: true}).waitFor();
    const source = page.locator('[name=clone_addr]');
    await source.fill('https://github.com/octocat/Hello-World.git');
    assert.equal(await page.locator('[name=repo_name]').inputValue(), 'Hello-World');
    await page.locator('[name=repo_name]').fill('');
    // Exercise a real trusted keyboard input, as the production enhancer uses
    // isTrusted to distinguish the user's name from its own generated events.
    await page.locator('[name=repo_name]').pressSequentially('browser-imported');
    await source.fill('https://github.com/octocat/Hello-World');
    assert.equal(await page.locator('[name=repo_name]').inputValue(), 'browser-imported');
    await page.locator('[name=private]').check();
    pass(step);

    step = 'browser-native-migration-single-submit';
    let submissions = 0;
    page.on('request', request => {
      if (request.method() === 'POST' && new URL(request.url()).pathname === '/repo/migrate') submissions++;
    });
    await page.getByRole('button', {name: '一键迁移仓库', exact: true}).click();
    await page.waitForURL(url => url.pathname === '/' + username + '/browser-imported');
    await page.locator('a[href*="/src/branch/"]').filter({hasText: 'README'}).first().waitFor({timeout: 120000});
    assert.equal(submissions, 1);
    pass(step);

    step = 'browser-forbidden-source-visible-error';
    await page.goto(origin + '/repo/migrate?service_type=' + serviceType);
    await page.locator('[name=clone_addr]').fill('http://127.0.0.1:3000/a/b.git');
    await page.locator('[name=repo_name]').fill('browser-forbidden-import');
    await page.getByRole('button', {name: '一键迁移仓库', exact: true}).click();
    await page.locator('.negative.message:visible, .error.message:visible').first().waitFor();
    pass(step);

    step = 'browser-no-javascript-errors';
    assert.equal(errors.length, 0);
    pass(step);

    step = 'browser-anonymous-create-requires-login';
    const anonymous = await browser.newContext();
    const unsigned = await anonymous.newPage();
    await unsigned.goto(origin + '/repo/create');
    assert.ok(new URL(unsigned.url()).pathname.includes('/user/login'));
    pass(step);
    await anonymous.close();
  } catch (error) {
    // Report only control names/booleans and fixed labels, never form values,
    // cookies, credentials, full URLs, page HTML or Playwright call traces.
    diagnostics = {type: error.name};
    if (page && !page.isClosed()) {
      diagnostics.page = new URL(page.url()).pathname;
      diagnostics.controls = await page.locator('form input').evaluateAll(nodes => nodes.map(n => n.name));
      diagnostics.customScript = await page.locator('script[src*="luojia-repositories.js"]').count();
      diagnostics.enhanced = await page.locator('form[data-luojia-repositories]').count();
      diagnostics.buttons = await page.locator('form button[type=submit]').allTextContents();
      diagnostics.autoInit = await page.locator('[name=auto_init]').count() ? await page.locator('[name=auto_init]').isChecked() : null;
    }
    checks.push({id: step, result: 'FAIL'});
    process.exitCode = 1;
  } finally {
    if (browser) await browser.close();
    process.stdout.write(JSON.stringify({checks, runtime, diagnostics}));
  }
})();
