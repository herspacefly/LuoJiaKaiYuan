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
  await page.waitForLoadState('load');
  const later = page.locator('[data-lj-onboarding-layer="welcome"]').getByRole('button', { name: '稍后再说' });
  if (await later.isVisible()) await later.click();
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
    const response = await client.post('/api/v1/user/repos', { data: { name, private: isPrivate, auto_init: init, description: init ? '榜首仓库简介 & 文本' : name === 'extra-01' ? '这是一段用于验证截断的长仓库简介。'.repeat(10) : '' } });
    assert.equal(response.status(), 201, `fixture repository ${name}`);
  }
  async function star(client, name) {
    assert.equal((await client.put(`/api/v1/user/starred/${name}`)).status(), 204, `fixture star ${name}`);
  }
  try {
    await repo(alice, 'zeta', false, true);
    assert.equal((await bob.put('/api/v1/user/following/rankalice')).status(), 204);
    for (const handle of ['rankbob', 'rankadmin', 'rankcarol']) {
      assert.equal((await alice.post(`/api/v1/repos/rankalice/zeta/contents/${handle}.txt`, {
        data: {
          content: Buffer.from(handle).toString('base64'), message: 'Add test contribution',
          author: { name: handle, email: `${handle}@example.invalid` },
        },
      })).status(), 201);
    }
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
  // Gitea moves excess navigation links into its overflow menu after resizing.
  await page.waitForFunction(() => document.documentElement.scrollWidth <= innerWidth, null, { timeout: 1200 })
    .catch(() => {});
  const geometry = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth > innerWidth,
    clipping: [...document.querySelectorAll('.lj-starboard a, .lj-starboard button')].some(node => {
      const rect = node.getBoundingClientRect();
      return rect.width > 0 && (rect.left < 0 || rect.right > innerWidth);
    }),
    overlapping: [...document.querySelectorAll('.lj-starboard-place')].some(node => {
      const ball = node.querySelector('.lj-starboard-ball').getBoundingClientRect();
      const name = node.querySelector('.lj-starboard-repo-link').getBoundingClientRect();
      const stage = node.querySelector('.lj-starboard-plinth').getBoundingClientRect();
      return ball.bottom > name.top || name.bottom > stage.top;
    }),
  }));
  if (geometry.overflow) console.error(await page.evaluate(() => ({
    viewport: innerWidth, width: document.documentElement.scrollWidth,
    overflowing: [...document.querySelectorAll('body *')]
      .filter(node => node.getBoundingClientRect().right > innerWidth + 1 && node.getBoundingClientRect().width)
      .slice(0, 12).map(node => [node.className, node.parentElement.className, node.getBoundingClientRect().right]),
  })));
  assert.deepEqual(geometry, { overflow: false, clipping: false, overlapping: false });
}

async function dragBall(page, ball, moveX, moveY) {
  await ball.scrollIntoViewIfNeeded();
  const bounds = await ball.boundingBox();
  const x = bounds.x + bounds.width * (.5 - moveX / 2);
  const y = bounds.y + bounds.height * (.5 - moveY / 2);
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + bounds.width * moveX, y + bounds.height * moveY, { steps: 8 });
  await page.mouse.up();
}

async function checkAvatarRim(page, balls) {
  const hideEdges = `
    .lj-starboard-ball-rim, .lj-starboard-ball-inner::before, .lj-starboard-ball-inner::after {
      visibility: hidden !important;
    }
  `;
  for (const ball of await balls.all()) {
    await ball.scrollIntoViewIfNeeded();
    const bounds = await ball.boundingBox();
    const clip = {
      x: Math.round(bounds.x + bounds.width * .39),
      y: Math.round(bounds.y + bounds.height * .39),
      width: Math.round(bounds.width * .22),
      height: Math.round(bounds.height * .22),
    };
    for (const angle of [0, 15, 30, 150, 180]) {
      await ball.evaluate((el, value) => el.style.setProperty('--ball-orientation', `rotateY(${value}deg)`), angle);
      const normal = await page.screenshot({ clip });
      const withoutEdge = await page.screenshot({ clip, style: hideEdges });
      assert.ok(normal.equals(withoutEdge), `Avatar disc edge must not cross the face at ${angle}°`);
    }
    await ball.evaluate(el => el.style.setProperty('--ball-orientation', 'rotateY(90deg)'));
    const side = await page.screenshot({ clip });
    const sideWithoutEdge = await page.screenshot({ clip, style: hideEdges });
    assert.ok(!side.equals(sideWithoutEdge), 'The side of the portrait disc still has visible thickness');
    await ball.evaluate(el => el.style.removeProperty('--ball-orientation'));
  }
}

async function checkPodium(page, screenshot) {
  const podium = page.locator('[data-podium]');
  const first = podium.locator('li[data-rank="1"]');
  const ball = first.locator('.lj-starboard-ball');
  const stage = first.locator('.lj-starboard-plinth');
  const initialStage = await stage.evaluate(el => getComputedStyle(el).transform);
  assert.equal(await ball.getAttribute('data-side'), 'front');
  assert.equal(await ball.locator('.lj-starboard-ball-print').textContent(), 'zeta');
  const scene = page.locator('[data-stage]');
  assert.equal(await scene.evaluate(node => getComputedStyle(node).backgroundColor), 'rgba(0, 0, 0, 0)');
  assert.equal(await scene.evaluate(node => getComputedStyle(node).borderTopWidth), '0px');
  await dragBall(page, ball, .5, 0);
  assert.equal(await ball.getAttribute('data-side'), 'back');
  assert.equal(await stage.evaluate(el => getComputedStyle(el).transform), initialStage);
  assert.equal(await ball.locator('.lj-starboard-ball-back').evaluate(el => getComputedStyle(el).backgroundColor), 'rgb(13, 43, 76)');
  if (screenshot) await page.screenshot({ path: `${screenshot}/fixture-ball-back.png` });
  await ball.focus();
  await page.keyboard.press('Home');
  assert.equal(await ball.getAttribute('data-side'), 'front');
  await page.keyboard.press('Space');
  assert.equal(await ball.getAttribute('data-side'), 'back');
  await page.keyboard.press('Home');
  await ball.blur();

  await dragBall(page, ball, 0, .5);
  assert.equal(await ball.getAttribute('data-side'), 'back', 'first place supports vertical rotation');
  await ball.press('Home');
  await ball.blur();

  const second = podium.locator('li[data-rank="2"] button');
  await dragBall(page, second, .19, .19);
  const rotation = await second.evaluate(el => new DOMMatrix(el.style.getPropertyValue('--ball-orientation')).toJSON());
  assert.ok(Math.abs(rotation.m13) > .1 && Math.abs(rotation.m23) > .1, 'second place supports diagonal rotation');
  await second.press('Home');
  await second.blur();

  const third = podium.locator('li[data-rank="3"] button');
  await dragBall(page, third, 0, .5);
  assert.equal(await third.getAttribute('data-side'), 'back', 'third place also supports vertical rotation');
  await third.press('Home');
  await dragBall(page, third, .5, 0);
  assert.equal(await third.getAttribute('data-side'), 'back');
  await third.press('Home');
  await third.blur();

  await page.waitForFunction(() => [...document.querySelectorAll('[data-podium] img')].every(img => img.naturalWidth > 0));
  await checkAvatarRim(page, podium.locator('.lj-starboard-ball'));
  for (const width of [1366, 390, 320]) {
    await page.setViewportSize({ width, height: 844 });
    await checkLayout(page);
    const positions = await podium.locator('li').evaluateAll(items => items.map(item => [
      Number(item.dataset.rank), item.getBoundingClientRect().left, item.getBoundingClientRect().bottom,
    ]));
    assert.deepEqual(positions.sort((a, b) => a[1] - b[1]).map(([rank]) => rank), [2, 1, 3]);
    assert.ok(positions.every(item => Math.abs(item[2] - positions[0][2]) < 1), 'tiers share a floor');
    const rows = page.locator('[data-list] li');
    assert.equal(await rows.evaluateAll(items => new Set(items.map(item => item.offsetHeight)).size), 1);
  }
  await page.setViewportSize({ width: 1366, height: 768 });
}

async function checkTouch(browser) {
  const context = await browser.newContext({
    baseURL: base, hasTouch: true, isMobile: true, viewport: { width: 390, height: 844 },
  });
  try {
    const page = await context.newPage();
    await login(page, 'rankalice', process.env.STAR_ALICE_PASSWORD);
    await page.goto(publicBoard);
    await ready(page);
    const ball = page.locator('[data-podium] [data-rank="3"] .lj-starboard-ball');
    const bounds = await ball.boundingBox();
    const client = await context.newCDPSession(page);
    const x = bounds.x + bounds.width / 2;
    await client.send('Input.dispatchTouchEvent', {
      type: 'touchStart', touchPoints: [{ x, y: bounds.y + bounds.height / 4 }],
    });
    await client.send('Input.dispatchTouchEvent', {
      type: 'touchMove', touchPoints: [{ x, y: bounds.y + bounds.height * .75 }],
    });
    await client.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    assert.equal(await ball.getAttribute('data-side'), 'back');
    await checkLayout(page);
  } finally {
    await context.close();
  }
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
    const context = await browser.newContext({ baseURL: base, ignoreHTTPSErrors: live, locale: 'zh-CN', deviceScaleFactor: 2 });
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
    const boardLink = page.getByRole('link', { name: 'Star 排行榜', exact: true });
    assert.equal(await boardLink.count(), 1);
    assert.equal(await page.locator('.lj-starboard').count(), 0);
    await boardLink.click();
    await ready(page);
    assert.equal(await boardLink.getAttribute('aria-current'), 'page');

    if (!live) {
      assert.equal(await page.locator('[data-list] li').first().getAttribute('data-rank'), '1');
      const firstRow = page.locator('[data-list] [data-rank="1"]');
      await firstRow.scrollIntoViewIfNeeded();
      await firstRow.locator('.lj-starboard-description').filter({ hasText: '榜首仓库简介 & 文本' }).waitFor();
      await firstRow.locator('.lj-starboard-followers').filter({ hasText: 'rankalice · 1 位关注者' }).waitFor();
      await firstRow.locator('.lj-starboard-contributor-extra').filter({ hasText: '+1' }).waitFor();
      assert.equal(await firstRow.locator('.lj-starboard-contributors img').count(), 3);
      const fourthRow = page.locator('[data-list] [data-rank="4"]');
      await fourthRow.scrollIntoViewIfNeeded();
      const rowDescription = fourthRow.locator('.lj-starboard-description');
      await rowDescription.waitFor();
      assert.ok(await rowDescription.evaluate(el => el.scrollHeight > el.clientHeight));
      await page.evaluate(() => window.scrollTo(0, 0));
      await checkPodium(page, screenshotDir);
      await checkTouch(browser);
      const podium = page.locator('[data-podium] a');
      assert.deepEqual(await podium.allTextContents(), ['rankalice/zeta', 'rankalice/alpha', 'rankbob/beta']);
      assert.equal(await page.locator('[data-status]').textContent(), '共 52 个仓库上榜');
      for (const label of ['secret', 'zero', 'collab-secret']) {
        assert.equal(await page.locator(`.lj-starboard a[href$="/${label}"]`).count(), 0);
      }
      await page.getByRole('button', { name: '下一页' }).click();
      assert.equal(await page.locator('[data-list] li').first().getAttribute('data-rank'), '21');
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
        await page.locator('[data-list] a').allTextContents(),
        ['rankalice/zeta', 'rankalice/alpha', 'rankalice/secret', 'rankalice/own-zero', 'rankalice/zero'],
      );
      assert.equal(await page.locator('[data-list] .lj-starboard-private').textContent(), '私有');

      const other = await browser.newContext({ baseURL: base });
      const otherPage = await other.newPage();
      await login(otherPage, 'rankbob', process.env.STAR_BOB_PASSWORD);
      await otherPage.goto(`${publicBoard}&scope=mine&uid=1`);
      await ready(otherPage, 'mine');
      assert.equal(await otherPage.locator('[data-list] a[href="/rankalice/secret"]').count(), 0);
      assert.equal(await otherPage.locator('[data-list] a[href="/rankbob/collab-secret"]').count(), 1);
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
