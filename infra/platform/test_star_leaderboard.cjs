const assert = require('node:assert/strict');
const { chromium, request } = require('playwright');

const base = process.env.STAR_TEST_URL;
const live = process.env.STAR_TEST_LIVE === '1';
const screenshotDir = process.env.STAR_TEST_SCREENSHOTS;
const publicBoard = '/explore/repos?view=stars';

async function login(page, username, password) {
  await page.goto('/user/login');
  await page.locator('#user_name').fill(username);
  await page.locator('#password').fill(password);
  await Promise.all([
    page.waitForURL(url => url.pathname !== '/user/login'),
    page.locator('form[action$="/user/login"] button[type="submit"]').click(),
  ]);
}

async function fixtures() {
  const alice = await request.newContext({
    baseURL: base, httpCredentials: { username: 'rankalice', password: process.env.STAR_ALICE_PASSWORD, send: 'always' },
  });
  const bob = await request.newContext({
    baseURL: base, httpCredentials: { username: 'rankbob', password: process.env.STAR_BOB_PASSWORD, send: 'always' },
  });
  const admin = await request.newContext({
    baseURL: base, httpCredentials: { username: 'rankadmin', password: process.env.STAR_ADMIN_PASSWORD, send: 'always' },
  });
  async function repo(client, name, isPrivate, init = false) {
    const response = await client.post('/api/v1/user/repos', { data: { name, private: isPrivate, auto_init: init, description: init ? '榜首仓库简介 & 文本' : '' } });
    assert.equal(response.status(), 201, `fixture repository ${name}`);
  }
  async function star(client, name) {
    assert.equal((await client.put(`/api/v1/user/starred/${name}`)).status(), 204, `fixture star ${name}`);
  }
  try {
    await repo(alice, 'zeta', false, true);
    await repo(bob, 'beta', false);
    await repo(alice, 'alpha', false);
    await repo(alice, 'secret', true);
    await repo(alice, 'zero', false);
    await repo(alice, 'own-zero', false);
    await repo(bob, 'collab-secret', true);
    assert.equal((await bob.put('/api/v1/repos/rankbob/collab-secret/collaborators/rankalice', {
      data: { permission: 'write' },
    })).status(), 204);
    await star(alice, 'rankalice/secret');
    await star(alice, 'rankbob/collab-secret');
    await star(bob, 'rankalice/zeta');
    await star(admin, 'rankalice/zeta');
    await star(bob, 'rankalice/alpha');
    await star(alice, 'rankbob/beta');
    for (let index = 1; index <= 49; index += 1) {
      const name = `extra-${String(index).padStart(2, '0')}`;
      await repo(bob, name, false);
      await star(alice, `rankbob/${name}`);
    }
  } finally {
    await Promise.all([alice.dispose(), bob.dispose(), admin.dispose()]);
  }
}

async function ready(page, scope = 'public') {
  await page.locator(`.lj-starboard[data-scope="${scope}"] [data-status]`)
    .filter({ hasText: /共 .+ 个仓库上榜|暂无/ }).waitFor();
  assert.equal(await page.locator('[data-results]').getAttribute('aria-busy'), 'false');
}

async function checkLayout(page) {
  const geometry = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth > innerWidth,
    clipping: [...document.querySelectorAll('.lj-starboard a, .lj-starboard button')].some(node => {
      const rect = node.getBoundingClientRect();
      return rect.width > 0 && (rect.left < 0 || rect.right > innerWidth);
    }),
    overlapping: [...document.querySelectorAll('.lj-starboard-card')].some(node => {
      const items = [...node.querySelectorAll('a, .lj-starboard-medal, .lj-starboard-count')];
      return items.some((item, index) => items.slice(index + 1).some(other => {
        const a = item.getBoundingClientRect(), b = other.getBoundingClientRect();
        return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      }));
    }),
  }));
  assert.deepEqual(geometry, { overflow: false, clipping: false, overlapping: false });
}

async function checkLivePaths(page) {
  await page.goto('/');
  const create = page.locator('#navbar a[href="/repo/create"]');
  await create.locator('xpath=../..').click();
  await create.click();
  assert.equal(new URL(page.url()).pathname, '/repo/create');
  console.log('Home → create repository: 2 clicks');

  await page.goto('/');
  await page.locator('#navbar a[href="/explore/repos"]').first().click();
  const repos = page.locator('.explore.repositories .item-title a').filter({ visible: true });
  const paths = await repos.evaluateAll(links => links.map(link => link.getAttribute('href')));
  const repoPath = paths.find(path => /^\/[^/]+\/[^/]+$/.test(path));
  if (repoPath) {
    await repos.and(page.locator(`a[href="${repoPath}"]`)).first().click();
    assert.equal(new URL(page.url()).pathname, repoPath);
    assert.ok(await page.locator('.page-content.repository').count(), 'repository code page');
    console.log('Home → repository code page: 2 clicks');
  } else {
    console.log('Home → repository page: no visible repository in Explore');
  }

  await page.goto('/');
  await page.locator('#navbar a[href="/review/"], #navbar a[href="/review"]').first().click();
  const reviewPath = new URL(page.url()).pathname;
  assert.ok(reviewPath.startsWith('/review'), 'review page opens');
  console.log('Home → release review: 1 click');
  const progress = page.getByRole('button', { name: '查看进度' }).first();
  await progress.waitFor({ timeout: 2500 }).catch(() => {});
  if (await progress.isVisible()) {
    await progress.click();
    await page.locator('#detail-title:visible').waitFor();
    console.log('Home → review progress: 2 clicks');
  } else {
    console.log('Home → review progress detail: no accessible progress button');
  }
}

async function main() {
  assert.ok(base, 'STAR_TEST_URL is required');
  if (!live) {
    assert.ok(['127.0.0.1', 'localhost', '[::1]'].includes(new URL(base).hostname), 'Fixtures require a loopback instance');
    assert.ok(['ALICE', 'BOB', 'ADMIN'].every(user => process.env[`STAR_${user}_PASSWORD`]));
    if (process.env.STAR_TEST_SEED === '1') await fixtures();
  }
  const browser = await chromium.launch();
  try {
    const context = await browser.newContext({ baseURL: base, ignoreHTTPSErrors: live, locale: 'zh-CN' });
    const page = await context.newPage();
    const pageErrors = [];
    page.on('pageerror', error => pageErrors.push(error.message));
    await login(page, live ? process.env.STAR_TEST_USER : 'rankalice',
      live ? process.env.STAR_TEST_PASSWORD : process.env.STAR_ALICE_PASSWORD);
    if (live) {
      await checkLivePaths(page);
      if (process.env.STAR_TEST_PREFLIGHT === '1') return;
      await page.goto('/');
    }
    await page.locator('#navbar a[href="/explore/repos"]').first().click();
    await page.locator('input[name="q"]').first().waitFor();
    const boardLink = page.locator(`overflow-menu a[href="${publicBoard}"]`);
    assert.equal(await boardLink.count(), 1);
    assert.equal(await page.locator('.lj-starboard').count(), 0);
    await boardLink.click();
    await ready(page);
    assert.equal(await page.locator(`overflow-menu a[href="${publicBoard}"]`).getAttribute('aria-current'), 'page');

    if (!live) {
      await page.locator('[data-rank="1"] .lj-starboard-description')
        .filter({ hasText: '榜首仓库简介 & 文本' }).waitFor();
      const podium = page.locator('[data-podium] a');
      assert.deepEqual(await podium.allTextContents(), ['rankalice/zeta', 'rankalice/alpha', 'rankbob/beta']);
      assert.equal(await page.locator('[data-status]').textContent(), '共 52 个仓库上榜');
      for (const label of ['secret', 'zero', 'collab-secret']) {
        assert.equal(await page.locator(`.lj-starboard a[href$="/${label}"]`).count(), 0);
      }
      await page.getByRole('button', { name: '下一页' }).click();
      assert.equal(await page.locator('[data-list] li').first().getAttribute('data-rank'), '24');
      await page.getByRole('button', { name: '下一页' }).click();
      assert.equal(await page.locator('[data-list] a').last().textContent(), 'rankbob/extra-49');
      await page.getByRole('button', { name: '上一页' }).click();
      await page.getByRole('button', { name: '上一页' }).click();
    }

    await page.evaluate(() => window.scrollTo(0, 0));
    for (const [width, height] of [[1920, 1080], [1366, 768], [390, 844]]) {
      await page.setViewportSize({ width, height });
      await checkLayout(page);
      if (screenshotDir) {
        await page.emulateMedia({ reducedMotion: 'reduce' });
        await page.screenshot({ path: `${screenshotDir}/${live ? 'live' : 'fixture'}-${width}.png` });
      }
      console.log(`${width}×${height} layout passed`);
    }
    if (!live) {
      await page.setViewportSize({ width: 1366, height: 768 });
      await page.emulateMedia({ colorScheme: 'dark', reducedMotion: 'reduce' });
      await page.reload();
      await ready(page);
      await checkLayout(page);
      const rendered = await page.locator('[data-podium] canvas').evaluate(canvas =>
        canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data.some(value => value !== 0));
      assert.ok(rendered, 'static particle star renders with reduced motion');
      if (screenshotDir) await page.screenshot({ path: `${screenshotDir}/fixture-dark-1366.png` });
    }
    for (const link of await page.locator('.lj-starboard li a').evaluateAll(links => links.map(link => link.href))) {
      const response = await context.request.get(link, { maxRedirects: 0 });
      assert.ok(response.ok(), `repository link HTTP ${response.status()}`);
    }
    await page.setViewportSize({ width: 1366, height: 768 });
    if (!live) {
      await page.locator('[data-podium] a').first().click();
      assert.equal(new URL(page.url()).pathname, '/rankalice/zeta');
      await page.goBack();
      await ready(page);
    }
    await page.getByRole('link', { name: '我的仓库' }).click();
    await ready(page, 'mine');
    if (!live) {
      assert.deepEqual(
        await page.locator('[data-podium] a, [data-list] a').allTextContents(),
        ['rankalice/zeta', 'rankalice/alpha', 'rankalice/secret', 'rankalice/own-zero', 'rankalice/zero'],
      );
      assert.equal(await page.locator('[data-podium] .lj-starboard-private').textContent(), '私有');

      const other = await browser.newContext({ baseURL: base });
      const otherPage = await other.newPage();
      await login(otherPage, 'rankbob', process.env.STAR_BOB_PASSWORD);
      await otherPage.goto(`${publicBoard}&scope=mine&uid=1`);
      await ready(otherPage, 'mine');
      assert.equal(await otherPage.locator('.lj-starboard a[href="/rankalice/secret"]').count(), 0);
      assert.equal(await otherPage.locator('.lj-starboard a[href="/rankbob/collab-secret"]').count(), 1);
      await other.close();

      const guest = await browser.newContext({ baseURL: base });
      const guestPage = await guest.newPage();
      await guestPage.goto(`${publicBoard}&scope=mine`);
      assert.equal(new URL(guestPage.url()).pathname, '/user/login');
      assert.equal(await guestPage.locator('.lj-starboard').count(), 0);
      await guest.close();
    }

    // Exercise UI states with controlled search responses, without changing any repositories.
    let unblock;
    const hold = new Promise(resolve => { unblock = resolve; });
    let requests = 0;
    await page.route('**/repo/search?*', async route => {
      if (++requests === 1) {
        await hold;
        await route.fulfill({ status: 503 });
      } else {
        await route.fulfill({ json: { ok: true, data: [] }, headers: { 'x-total-count': '0' } });
      }
    });
    await page.goto(publicBoard, { waitUntil: 'domcontentloaded' });
    await page.locator('[data-status]').filter({ hasText: '正在加载榜单' }).waitFor();
    assert.equal(await page.locator('[data-results]').getAttribute('aria-busy'), 'true');
    unblock();
    await page.getByRole('alert').filter({ hasText: '榜单加载失败' }).waitFor();
    await page.getByRole('button', { name: '重试' }).click();
    await ready(page);
    assert.equal(await page.locator('[data-status]').textContent(), '暂无获得 Star 的公开仓库。');
    await page.locator('[data-status][data-empty] canvas').waitFor();
    await checkLayout(page);
    assert.deepEqual(pageErrors, []);
    console.log('Star leaderboard navigation, ranking and state checks passed');
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
