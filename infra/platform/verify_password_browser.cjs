const assert = require('node:assert/strict');
const {randomBytes} = require('node:crypto');
const {chromium} = require('playwright');

async function verify() {
  const {PASSWORD_TEST_URL, PASSWORD_TEST_USER, PASSWORD_TEST_INITIAL} = process.env;
  assert(PASSWORD_TEST_URL && PASSWORD_TEST_USER && PASSWORD_TEST_INITIAL,
    'Set PASSWORD_TEST_URL, PASSWORD_TEST_USER and PASSWORD_TEST_INITIAL for a disposable Gitea account');

  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({viewport: {width: 390, height: 844}});
    const signIn = new URL('/user/login', PASSWORD_TEST_URL);
    signIn.searchParams.set('lang', 'zh-CN');
    await page.goto(signIn.href);
    assert.equal(await page.locator('.luojia-password-toggle').count(), 0);
    await page.locator('input[name="user_name"]').fill(PASSWORD_TEST_USER);
    await page.locator('input[name="password"]').fill(PASSWORD_TEST_INITIAL);
    await Promise.all([
      page.waitForURL(url => url.pathname !== '/user/login'),
      page.locator('form').filter({has: page.locator('input[name="user_name"]')}).locator('button[type="submit"]').click(),
    ]);
    await page.goto(new URL('/user/settings/account', PASSWORD_TEST_URL).href);
    const onboarding = page.locator(".lj-onboarding-welcome").getByRole("button", {name: /已经熟悉/});
    await onboarding.or(page.locator("#luojia-password-minimum")).first().waitFor();
    if (await onboarding.isVisible()) await onboarding.click();
    const form = page.locator('form[action$="/user/settings/account"]').filter({has: page.locator('#retype')});
    const current = form.locator('#old_password');
    const password = form.locator('#password');
    const confirm = form.locator('#retype');
    const hint = form.locator('#luojia-password-minimum');
    await hint.waitFor({state: 'visible'});
    assert.match(await hint.textContent(), /8/);
    assert.equal(await password.getAttribute('aria-describedby'), await hint.getAttribute('id'));
    assert.equal(await page.locator('.luojia-password-toggle').count(), 3);

    const short = randomBytes(4).toString('hex').slice(0, 7);
    for (const [input, value] of [[current, PASSWORD_TEST_INITIAL], [password, short], [confirm, short]]) {
      const id = await input.getAttribute('id');
      const button = form.locator(`button[aria-controls="${id}"]`);
      assert.equal(await input.getAttribute('type'), 'password');
      assert.equal(await button.getAttribute('type'), 'button');
      assert.match(await button.getAttribute('aria-label'), /^显示/);
      assert((await button.boundingBox()).width >= 44);
      await input.fill(value);
      await button.focus();
      await page.keyboard.press('Space');
      assert.equal(await input.getAttribute('type'), 'text');
      assert.equal(await button.getAttribute('aria-pressed'), 'true');
      assert(await input.evaluate((el, expected) => el.value === expected, value));
      assert.equal(await form.locator('input[type="text"][id]').count(), 1);
      await button.click();
      assert.equal(await input.getAttribute('type'), 'password');
      assert.equal(await button.getAttribute('aria-pressed'), 'false');
    }

    const submit = form.locator('button[type="submit"]');
    await submit.click();
    await page.getByText(/密码长度不能少于\s*8/).first().waitFor({state: 'visible'});
    assert.match(await page.locator('.ui.negative.message').textContent(), /8/);

    const valid = randomBytes(4).toString('hex');
    await current.fill(PASSWORD_TEST_INITIAL);
    await password.fill(valid);
    await confirm.fill(valid);
    await submit.click();
    await page.locator('.ui.positive.message').waitFor({state: 'visible'});
    console.log('Account password UI and Gitea length boundary passed');
  } finally {
    await browser.close();
  }
}

verify().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
