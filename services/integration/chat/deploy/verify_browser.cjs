/* Browser driver for the disposable loopback stack in verify_real.py. */
const assert = require('node:assert/strict');
const {randomUUID} = require('node:crypto');
const fs = require('node:fs/promises');

const api = '/platform/api/v1/chat';
const streamPath = api + '/turns/stream';
const dashboardMessage = '请确认你已收到工作台首页的消息';
const dashboardReply = '已从工作台首页收到消息。';
const cases = [];
let step;

async function check(name, operation) {
  step = name;
  const result = await operation();
  cases.push({case: name, result: 'PASS'});
  return result;
}

async function selectMode(page, mode) {
  await page.locator('#composer-options-toggle').click();
  const option = page.locator(`#agent-mode input[value="${mode}"]`);
  if (!await option.isChecked()) {
    const [saved] = await Promise.all([
      page.waitForResponse((response) => response.url().endsWith('/composer') && response.request().method() === 'PUT'),
      option.check(),
    ]);
    assert.equal(saved.status(), 200);
    assert.equal((await saved.json()).settings.permission, mode);
  }
  await page.keyboard.press('Escape');
}

async function read(page, path) {
  return page.evaluate(async (url) => {
    const response = await fetch(url);
    return {status: response.status, body: await response.text()};
  }, path);
}

async function observeStreams(context) {
  // The DevTools body endpoint does not retain event-stream bodies. Observe a
  // second reader inside the test browser without altering the application reader.
  await context.addInitScript((path) => {
    const fetchPage = window.fetch.bind(window);
    window.chatTestStreams = new Map();
    window.fetch = async (input, options) => {
      const response = await fetchPage(input, options);
      if (typeof input === 'string' && new URL(input, location.href).pathname === path && response.ok) {
        const {request_id: id} = JSON.parse(options.body);
        response.clone().text().then((body) => window.chatTestStreams.set(id, body),
          () => window.chatTestStreams.set(id, ''));
      }
      return response;
    };
  }, streamPath);
}

async function post(page, path, data, csrf) {
  return page.evaluate(async ({url, body, token}) => {
    const response = await fetch(url, {
      method: 'POST', body: JSON.stringify(body),
      headers: {'Content-Type': 'application/json', 'X-CSRF-Token': token},
    });
    return {status: response.status, body: await response.json()};
  }, {url: path, body: data, token: csrf});
}

async function submitNativeCredentials(page, username, password) {
  await page.locator('input[name=user_name]').fill(username);
  await page.locator('input[name=password]').fill(password);
  await page.locator('form').filter({has: page.locator('input[name=user_name]')}).locator('button[type=submit]').click();
}

async function dashboard(page, settings, enabled) {
  await page.goto(settings.origin + '/user/login');
  const [health] = await Promise.all([
    page.waitForResponse((reply) => new URL(reply.url()).pathname === '/chat/healthz'),
    submitNativeCredentials(page, settings.username, settings.password),
  ]);
  const entry = page.getByRole('button', {name: 'AI 助手'});
  assert.equal(health.status(), enabled ? 200 : 404);
  if (enabled) {
    await entry.waitFor();
    assert.equal(await entry.getAttribute('aria-expanded'), 'false');
  } else {
    assert.equal(await entry.count(), 0);
  }
}

async function dismissWelcome(page, target) {
  const choice = page.locator('.lj-onboarding-welcome').getByRole('button', {name: /已经熟悉/});
  await choice.or(target).first().waitFor();
  if (await choice.isVisible()) await choice.click();
}

async function login(page, settings, username, password, fromDashboard = false) {
  if (!fromDashboard) {
    await page.goto(settings.origin + '/chat/');
    await page.locator('#sign-in').click();
  }
  if (!fromDashboard) await submitNativeCredentials(page, username, password);
  const consent = page.locator('#authorize-app');
  await dismissWelcome(page, consent);
  await consent.click();
  if (fromDashboard) {
    await page.waitForURL(`${settings.origin}/`);
    await page.locator('[data-lj-dashboard-assistant]').frameLocator('iframe').locator('#message').waitFor();
    await page.locator('[data-lj-nav-assistant]').click();
    await page.waitForURL((url) => url.origin === settings.origin && url.pathname === '/chat/');
  } else await page.waitForURL(`${settings.origin}/chat/`);
  await page.locator('#chat').waitFor();
  const result = await read(page, api + '/session');
  assert.equal(result.status, 200);
  const session = JSON.parse(result.body);
  assert.equal(session.user.login, username);
  return session;
}

async function saveModel(page, settings) {
  await page.locator('#save-model').click();
  await page.locator('#settings').waitFor({state: 'hidden'});
  const result = await read(page, api + '/model');
  assert.equal(result.status, 200);
  assert.equal(result.body.includes(settings.modelKey), false);
  const {model} = JSON.parse(result.body);
  assert.equal(model.has_key, true);
  assert.equal(model.provider, 'fixture');
  assert.equal(model.model, settings.modelName);
  return model;
}

async function configureModel(page, settings) {
  await page.locator('#open-settings').click();
  await page.locator('#provider').selectOption('fixture');
  await page.locator('#model-name').fill(settings.modelName);
  await page.locator('#model-key').fill(settings.modelKey);
  await saveModel(page, settings);
}

async function discoverModel(page, settings) {
  await page.locator('#open-settings').click();
  await page.locator('#provider-filter').fill('本地协议替身');
  await page.locator('#provider-catalog').getByRole('button', {name: '本地协议替身', exact: true}).click();
  await page.locator('#model-key').fill(settings.modelKey);
  const [catalog] = await Promise.all([
    page.waitForResponse((reply) => new URL(reply.url()).pathname === api + '/models/discover' &&
      reply.request().method() === 'POST'),
    page.locator('#discover-models').click(),
  ]);
  assert.equal(catalog.status(), 200);
  const result = await catalog.text();
  assert.equal(result.includes(settings.modelKey), false);
  assert.deepEqual(JSON.parse(result).models.map((item) => item.id).sort(), ['fixture-alternative', settings.modelName]);
  const unsaved = await read(page, api + '/model');
  assert.equal(unsaved.status, 200);
  assert.equal(JSON.parse(unsaved.body).model, null);
  const modelList = page.locator('#model-list');
  await modelList.waitFor();
  await modelList.selectOption(settings.modelName);
  assert.equal(await page.locator('#model-name').inputValue(), settings.modelName);
}

async function saveModelJSON(page, settings) {
  await page.locator('#settings-json-tab').click();
  const editor = page.locator('#model-json');
  const preview = await editor.inputValue();
  assert.equal(preview.includes(settings.modelKey), false);
  const draft = JSON.parse(preview);
  assert.equal(draft.model, settings.modelName);
  draft.max_output_tokens = settings.modelOutputLimit;
  draft.request_options = settings.modelOptions;
  await editor.fill(JSON.stringify(draft));
  const saved = await saveModel(page, settings);
  assert.equal(saved.max_output_tokens, settings.modelOutputLimit);
  assert.deepEqual(saved.request_options, settings.modelOptions);
  await page.locator('#open-settings').click();
  assert.equal(await page.locator('#model-key').inputValue(), '');
  await page.locator('#settings-json-tab').click();
  const current = await editor.inputValue();
  assert.equal(current.includes(settings.modelKey), false);
  const restored = JSON.parse(current);
  assert.equal(restored.max_output_tokens, settings.modelOutputLimit);
  assert.deepEqual(restored.request_options, settings.modelOptions);
  await page.locator('#close-settings').click();
}

async function checkUsage(page, settings, calls) {
  const response = await read(page, api + '/usage');
  assert.equal(response.status, 200);
  const input = calls * settings.modelUsage.prompt_tokens;
  const output = calls * settings.modelUsage.completion_tokens;
  const {rows} = JSON.parse(response.body);
  assert.deepEqual(rows, [{provider: 'fixture', model: settings.modelName, calls,
    input_tokens: input, output_tokens: output, reported_calls: calls}]);
  await page.locator('#tools-cost').click();
  const panel = page.locator('#desktop-usage');
  await panel.getByRole('button', {name: '30 天'}).click();
  await panel.getByRole('button', {name: '模型', exact: true}).click();
  const row = panel.locator('tbody tr').filter({hasText: settings.modelName});
  await row.waitFor();
  const numbers = new Intl.NumberFormat(await page.locator('html').getAttribute('lang'));
  assert.deepEqual(await row.locator('td').allTextContents(), [calls, input, output].map(numbers.format));
  await page.locator('#leave-tools').click();
}

async function send(page, message) {
  await page.locator('#message').fill(message);
  const [response] = await Promise.all([
    page.waitForResponse((reply) => new URL(reply.url()).pathname === streamPath),
    page.locator('#send').click(),
  ]);
  return terminalReceipt(page, response);
}

async function decide(page, receipt, decision, typed = false) {
  assert.equal(receipt.status, 'needs_confirmation');
  assert.equal(receipt.next_step.type, 'approve_action');
  const approval = page.locator('.approval-card').last();
  await approval.waitFor();
  if (typed) await page.locator('#message').fill(decision === 'approve' ? '确认' : '取消');
  const [response] = await Promise.all([
    page.waitForResponse((reply) => new URL(reply.url()).pathname === `${api}/turns/${receipt.turn_id}/confirm`),
    typed ? page.locator('#send').click() : approval.getByRole('button', {
      name: decision === 'approve' ? '批准执行' : '拒绝', exact: true,
    }).click(),
  ]);
  assert.equal(response.status(), 200);
  assert.deepEqual(response.request().postDataJSON(), {approval_id: receipt.next_step.approval_id, decision});
  const next = await response.json();
  await page.locator(`#thread > [data-status="${next.status}"]`).last().waitFor();
  return next;
}

async function terminalReceipt(page, response) {
  assert.equal(response.status(), 200);
  assert.match(response.headers()['content-type'], /^text\/event-stream(?:;|$)/);
  const request = response.request().postDataJSON();
  await page.waitForFunction((id) => window.chatTestStreams.has(id), request.request_id);
  const body = await page.evaluate((id) => {
    const result = window.chatTestStreams.get(id);
    window.chatTestStreams.delete(id);
    return result;
  }, request.request_id);
  const events = body.split(/\r?\n\r?\n/).flatMap((frame) => {
    const event = frame.match(/^event: (.+)$/m);
    const data = frame.match(/^data: (.+)$/m);
    return event && data ? [[event[1], JSON.parse(data[1])]] : [];
  });
  assert.equal(events[0][0], 'status');
  assert.equal(events.at(-1)[0], 'receipt');
  return {receipt: events.at(-1)[1], request, events};
}

async function downloadText(page, button) {
  const [download] = await Promise.all([page.waitForEvent('download'), button.click()]);
  return fs.readFile(await download.path(), 'utf8');
}

async function checkConcurrentRefresh(page) {
  const turnId = randomUUID();
  const processing = {version: 1, turn_id: turnId, status: 'processing', summary: '正在处理。', actions: []};
  const completed = {...processing, status: 'succeeded', summary: '处理已完成。'};
  let reads = 0;
  await page.route('**' + streamPath, (route) =>
    route.fulfill({status: 200, contentType: 'text/event-stream', body:
      `event: status\ndata: ${JSON.stringify(processing)}\n\nevent: receipt\ndata: ${JSON.stringify(processing)}\n\n`}), {times: 1});
  await page.route('**' + api + '/turns/' + turnId, async (route) => {
    if (++reads === 1) {
      await new Promise((resolve) => setTimeout(resolve, 150));
      await route.fulfill({status: 202, json: processing});
    } else {
      await route.fulfill({status: 200, json: completed});
    }
  });
  await page.locator('#message').fill('查询处理状态');
  await page.locator('#send').click();
  await page.getByRole('button', {name: '查看处理状态'}).waitFor();
  const statuses = await page.evaluate(async (id) => {
    const exchange = document.getElementById('thread').lastElementChild;
    const results = await Promise.all([refreshReceipt(exchange, id), refreshReceipt(exchange, id)]);
    return results.map((receipt) => receipt.status);
  }, turnId);
  assert.deepEqual(statuses, ['processing', 'processing']);
  assert.equal(reads, 1);
  await page.getByRole('heading', {name: completed.summary}).waitFor();
  await page.locator('#new-chat').click();
}

async function create(context, page, settings) {
  await check('enabled-homepage-entry', async () => {
    await page.goto(settings.origin + '/');
    await page.getByRole('button', {name: 'AI 助手'}).click();
    await page.getByRole('link', {name: '授权 AI 工作台'}).waitFor();
    assert.equal(await page.locator('.lj-assistant-frame').count(), 0);
  });
  await check('enabled-ordinary-user-dashboard-entry', () => dashboard(page, settings, true));
  const session = await check('browser-native-ordinary-user-oauth', () => login(page, settings, settings.username, settings.password, true));
  await check('workbench-reuses-native-sign-in-after-chat-session-expires', async () => {
    const state = await context.storageState();
    assert.ok(state.cookies.some((cookie) => cookie.name === '__Host-luojia-chat'));
    state.cookies = state.cookies.filter((cookie) => cookie.name !== '__Host-luojia-chat');
    const isolated = await context.browser().newContext({storageState: state});
    try {
      const workbench = await isolated.newPage();
      const authorization = workbench.waitForRequest((request) => new URL(request.url()).pathname === '/chat/login');
      await workbench.goto(settings.origin + '/chat/');
      await authorization;
      await workbench.locator('#chat').waitFor();
      assert.equal((await read(workbench, api + '/session')).status, 200);
      assert.equal(await workbench.locator('#conversation-avatar').isVisible(), true);
      assert.equal(await workbench.locator('#sign-in').isVisible(), false);
    } finally {
      await isolated.close();
    }
  });
  await check('desktop-assistant-docks-to-right-and-restores-gui-width-on-collapse', async () => {
    const host = await context.newPage();
    await host.setViewportSize({width: 1440, height: 900});
    try {
      await host.goto(settings.origin + '/');
      const launcher = host.locator('.lj-assistant-trigger');
      await dismissWelcome(host, launcher);
      await launcher.waitFor();
      const mascot = launcher.locator('.lj-ai-avatar');
      await launcher.locator('[data-ai-expression="greet"]').waitFor();
      await launcher.locator('[data-ai-expression="idle"]').waitFor();
      assert.match(await mascot.evaluate((avatar) => getComputedStyle(avatar).backgroundImage), /ai-avatar\.webp/);
      for (const [file, pixels] of [['ai-avatar.webp', 288], ['ai-greeting.webp', 144], ['ai-avatar-actions.webp', 630]]) {
        const asset = await host.evaluate(async (name) => {
          const path = '/assets/img/luojia/' + name;
          const response = await fetch(path);
          const header = String.fromCharCode(...new Uint8Array((await response.arrayBuffer()).slice(0, 128)));
          const image = new Image();
          image.src = path;
          await image.decode();
          return {status: response.status, header, width: image.naturalWidth};
        }, file);
        assert.equal(asset.status, 200);
        assert.equal(asset.header.slice(8, 12), 'WEBP');
        assert.equal(asset.width, pixels);
        if (file === 'ai-greeting.webp') assert.ok(asset.header.includes('ANIM'));
      }
      const before = await launcher.boundingBox();
      assert.ok((await mascot.boundingBox()).width >= 130);
      const x = before.x + before.width / 2;
      const y = before.y + before.height / 2;
      await host.mouse.move(x - 108, y);
      await launcher.locator('[data-ai-expression="look-left"]').waitFor();
      await host.mouse.move(x, y);
      await launcher.locator('[data-ai-expression="wink"]').waitFor();
      await host.mouse.down();
      await host.mouse.move(x - 180, y - 120, {steps: 8});
      await launcher.locator('[data-ai-expression="lift"]').waitFor();
      await host.mouse.up();
      await launcher.locator('[data-ai-expression="land"]').waitFor();
      const moved = await launcher.boundingBox();
      assert.ok(Math.abs(moved.x - before.x + 180) < 2);
      assert.ok(Math.abs(moved.y - before.y + 120) < 2);
      assert.equal(await launcher.getAttribute('aria-expanded'), 'false');
      await host.reload();
      await launcher.waitFor();
      const reloaded = await launcher.boundingBox();
      assert.ok(Math.abs(reloaded.x - moved.x) < 2 && Math.abs(reloaded.y - moved.y) < 2);
      const interactions = host.getByRole('group', {name: '助手互动与设置'});
      await launcher.click({button: 'right'});
      assert.equal(await interactions.getByRole('button', {name: /打个招呼|让她休息|缩小角色/}).count(), 0);
      await host.keyboard.press('Escape');
      await launcher.locator('[data-ai-expression="sleep"]').waitFor({timeout: 12000});
      await host.mouse.move(20, 200);
      await launcher.locator('[data-ai-expression="wave"]').waitFor();
      assert.equal(await launcher.getAttribute('aria-expanded'), 'false');
      await launcher.click();
      await host.locator('.lj-assistant-header .lj-ai-avatar[data-ai-expression="greet"]').waitFor();
      await host.frameLocator('.lj-assistant-frame').locator('#chat').waitFor();
      const dimensions = await host.locator('#lj-assistant-drawer').evaluate((drawer) => {
        const box = drawer.getBoundingClientRect();
        return [drawer.matches(':modal'), box.top, box.right, box.bottom,
          innerWidth, innerHeight, parseFloat(getComputedStyle(document.body).paddingInlineEnd),
          box.width, document.documentElement.scrollWidth];
      });
      const [modal, top, right, bottom, width, height, padding, dockWidth, scrollWidth] = dimensions;
      assert.equal(modal, false);
      assert.equal(top, 0);
      assert.equal(Math.round(right), width);
      assert.equal(Math.round(bottom), height);
      assert.ok(Math.abs(padding - dockWidth) < 1);
      assert.equal(scrollWidth, width);
      await host.locator('.lj-workspace-contributions').waitFor();
      if (process.env.LUOJIA_ASSISTANT_CAPTURE) {
        await host.screenshot({path: process.env.LUOJIA_ASSISTANT_CAPTURE});
      }
      await host.getByRole('button', {name: '关闭 AI 助手'}).click();
      await host.locator('#lj-assistant-drawer').waitFor({state: 'hidden'});
      assert.equal(await host.evaluate(() => parseFloat(getComputedStyle(document.body).paddingInlineEnd)), 0);
    } finally {
      await host.close();
    }
  });
  await check('desktop-companion-visible-on-native-repository-issues-and-full-chat-and-focuses-composer', async () => {
    const host = await context.newPage();
    try {
      await host.setViewportSize({width: 1440, height: 900});
      for (const path of ['/issues', '/pulls', '/explore/repos', '/user/settings', '/chat/']) {
        await host.goto(settings.origin + path);
        const launcher = host.locator('.lj-assistant-trigger');
        await dismissWelcome(host, launcher);
        await launcher.waitFor();
        assert.ok(await launcher.locator('.lj-ai-avatar').isVisible(), path);
        assert.match(await host.locator('body').evaluate((body) => getComputedStyle(body).fontFamily),
          /Ark Pixel 12px Proportional/, path);
      }
      const tools = host.getByRole('button', {name: '助手互动与设置'});
      const caption = await host.locator('.lj-assistant-caption').boundingBox();
      const handle = await tools.boundingBox();
      assert.ok(handle.x >= caption.x && handle.x + handle.width <= caption.x + caption.width);
      assert.ok(Math.abs(handle.y + handle.height / 2 - caption.y - caption.height / 2) < 1);
      await host.locator('#message').waitFor();
      await host.locator('.lj-assistant-trigger').click();
      assert.equal(await host.locator('#message').evaluate((node) => document.activeElement === node), true);
      assert.equal(await host.locator('.lj-assistant-frame').count(), 0);
      await host.getByRole('button', {name: '助手互动与设置'}).click();
      await host.getByRole('button', {name: '还原位置'}).click();
      await host.locator('#message').fill('发送按钮可用性检查');
      for (const width of [1024, 1170]) {
        await host.setViewportSize({width, height: 840});
        await host.locator('.lj-assistant-trigger').waitFor();
        await host.locator('#send').click({trial: true, timeout: 3000});
      }
      await host.setViewportSize({width: 1024, height: 840});
      if (process.env.LUOJIA_NARROW_CAPTURE) {
        await host.screenshot({path: process.env.LUOJIA_NARROW_CAPTURE});
      }
      await host.locator('#desktop-model').click();
      await host.locator('#settings[open]').waitFor();
      await host.locator('#close-settings').click();
    } finally {
      await host.close();
    }
  });
  await check('assistant-settings-mobile-and-account-binding', async () => {
    const navigation = await context.newPage();
    try {
      await navigation.setViewportSize({width: 390, height: 840});
      await navigation.goto(settings.origin + '/user/settings');
      await navigation.getByRole('button', {name: 'AI 助手'}).click();
      const frame = navigation.frameLocator('.lj-assistant-frame');
      await frame.locator('#chat').waitFor();
      assert.equal(await navigation.locator('#lj-assistant-drawer').evaluate((node) => node.matches(':modal')), true);
      await navigation.getByRole('button', {name: '关闭 AI 助手'}).click();
      await navigation.locator('#lj-assistant-drawer').waitFor({state: 'hidden'});
      await navigation.goto(`${settings.origin}/chat/panel/?account=${session.user.id + 1}`);
      await navigation.getByText('当前站点账号已变化，请刷新页面。').waitFor();
      assert.equal(await navigation.locator('#sign-in').isVisible(), false);
      assert.equal(await navigation.locator('#chat').isVisible(), false);
    } finally {
      await navigation.close();
    }
  });
  await check('open-assistant-relocks-after-native-account-switch', async () => {
    const browser = context.browser();
    const isolated = await browser.newContext({storageState: await context.storageState()});
    const native = await browser.newContext();
    try {
      const host = await isolated.newPage();
      await host.goto(settings.origin + '/');
      await host.getByRole('button', {name: 'AI 助手'}).click();
      await host.frameLocator('.lj-assistant-frame').locator('#chat').waitFor();
      const account = await native.newPage();
      await account.goto(settings.origin + '/user/login');
      await submitNativeCredentials(account, settings.outsider, settings.outsiderPassword);
      await account.waitForURL(settings.origin + '/');
      const cookies = await native.cookies(settings.origin);
      assert.ok(cookies.length > 0);
      // Simulate the browser's native Gitea cookie changing while the Chat OAuth
      // grant remains attached to the previous user.
      await isolated.addCookies(cookies);
      await host.bringToFront();
      await host.evaluate(() => dispatchEvent(new Event('focus')));
      await host.getByRole('link', {name: '连接当前账号'}).waitFor();
      assert.equal(await host.locator('.lj-assistant-frame').count(), 0);
    } finally {
      await isolated.close();
      await native.close();
    }
  });
  await check('browser-discover-and-select-model-before-saving', () => discoverModel(page, settings));
  await check('browser-save-model-json-without-exposing-key', () => saveModelJSON(page, settings));
  await check('browser-coalesces-concurrent-receipt-refresh', () => checkConcurrentRefresh(page));
  await check('narrow-composer-and-ime-enter-does-not-submit', async () => {
    await page.setViewportSize({width: 390, height: 840});
    const horizontal = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    assert.equal(horizontal, false);
    assert.equal(await page.locator('[data-assistant-workbench] .lj-assistant-trigger').isVisible(), false);
    const composer = page.locator('#message');
    await composer.fill('测试中文选字');
    const result = await composer.evaluate((element) => {
      element.dispatchEvent(new CompositionEvent('compositionstart', {data: '中', bubbles: true}));
      const event = new KeyboardEvent('keydown', {key: 'Enter', isComposing: true, bubbles: true, cancelable: true});
      const accepted = element.dispatchEvent(event);
      element.dispatchEvent(new CompositionEvent('compositionend', {data: '中', bubbles: true}));
      return accepted;
    });
    assert.equal(result, true);
    assert.equal(await page.locator('#thread').locator('.response').count(), 0);
  });
  await check('default-pets-context-ring-and-effort-slider-on-mobile', async () => {
    await page.locator('#cc-pet .mascot-layer').last().waitFor();
    assert.equal(await page.locator('#cc-pet .mascot-layer').count(), 1);
    assert.equal(await page.locator('#cc-spark').isVisible(), false);
    await page.locator('#cc-context-ring').click();
    await page.locator('#pane-context').waitFor();
    await page.locator('#tab-thread').click();
    await page.locator('.cc-effort summary').click();
    const slider = page.locator('#cc-effort');
    assert.equal(await slider.getAttribute('aria-valuetext'), '高');
    await slider.focus();
    const [saved] = await Promise.all([
      page.waitForResponse((response) => response.url().endsWith('/composer') && response.request().method() === 'PUT'),
      page.keyboard.press('ArrowRight'),
    ]);
    assert.equal(saved.status(), 200);
    assert.equal(await slider.getAttribute('aria-valuetext'), '最高');
    await page.keyboard.press('Escape');
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
  });
  await check('add-and-remove-unsent-attachment', async () => {
    await page.locator('#composer-add-toggle').click();
    assert.equal(await page.getByRole('button', {name: '压缩上下文', exact: true}).isDisabled(), true);
    const [chooser] = await Promise.all([
      page.waitForEvent('filechooser'),
      page.getByRole('button', {name: '添加文件', exact: true}).click(),
    ]);
    await chooser.setFiles({name: 'draft.txt', mimeType: 'text/plain', buffer: Buffer.from('remove me')});
    await page.getByRole('button', {name: '移除 draft.txt'}).click();
    assert.equal(await page.locator('#draft-attachments').isVisible(), false);
    await page.locator('#file-input').setInputFiles([
      {name: '课程笔记.txt', mimeType: 'text/plain', buffer: Buffer.from(settings.upload)},
      {name: 'schedule.txt', mimeType: 'text/plain', buffer: Buffer.from('offline fixture schedule\n')},
    ]);
  });
  let uploadRequests = 0;
  const observeUpload = (request) => {
    if (new URL(request.url()).pathname === api + '/attachments' && request.method() === 'POST') uploadRequests += 1;
  };
  page.on('request', observeUpload);
  const stagedIds = await check('browser-keeps-staged-attachments-after-rejected-send', async () => {
    await page.route('**' + streamPath, (route) =>
      route.fulfill({status: 413, json: {error: {code: 'INVALID_REQUEST'}}}), {times: 1});
    await page.locator('#message').fill(settings.createMessage);
    const [rejected] = await Promise.all([
      page.waitForResponse((reply) => new URL(reply.url()).pathname === streamPath && reply.status() === 413),
      page.locator('#send').click(),
    ]);
    await page.locator('#notice[data-error="true"]').waitFor();
    assert.equal(await page.locator('#message').inputValue(), settings.createMessage);
    assert.equal(await page.locator('#draft-attachments li').count(), 2);
    assert.equal(await page.locator('#thread .exchange').count(), 0);
    return rejected.request().postDataJSON().attachment_ids;
  });
  assert.equal(await page.locator('#agent-mode input:checked').inputValue(), 'auto');
  assert.equal(await page.locator('#composer').getAttribute('data-agent-mode'), 'full');
  const {receipt, request} = await check('private-create-and-attachment-association-require-separate-approvals', async () => {
    const sent = await send(page, settings.createMessage);
    assert.deepEqual(sent.request.attachment_ids, stagedIds);
    assert.equal(sent.request.agent_mode, 'full');
    assert.equal(sent.request.effort, 'maximal');
    assert.equal(uploadRequests, 1);
    assert.equal(sent.receipt.next_step.action.type, 'create_repository');
    const first = await decide(page, sent.receipt, 'approve', true);
    assert.equal(first.next_step.action.type, 'associate_attachments');
    assert.notEqual(first.next_step.approval_id, sent.receipt.next_step.approval_id);
    const replay = await post(page, `${api}/turns/${sent.receipt.turn_id}/confirm`,
      {approval_id: sent.receipt.next_step.approval_id, decision: 'approve'}, session.csrf_token);
    assert.equal(replay.status, 409);
    const settled = await decide(page, first, 'approve');
    assert.equal(settled.status, 'succeeded');
    assert.deepEqual(settled.actions.map((row) => [row.type, row.status]), [
      ['create_repository', 'succeeded'], ['associate_attachments', 'succeeded'],
    ]);
    assert.equal(settled.actions[1].attachments.length, 2);
    assert.equal(settled.actions[0].repository.owner, settings.username);
    assert.equal(settled.actions[0].repository.name, 'course-notes');
    assert.ok(settled.actions[1].attachments.every((item) => item.state === 'staged'));
    await page.getByText('2 个附件已暂存，未提交到仓库。', {exact: true}).waitFor();
    return {request: sent.request, receipt: settled};
  });
  await selectMode(page, 'read_only');
  page.off('request', observeUpload);
  await check('browser-download-original-staged-file', async () => {
    const item = page.locator('.response').last().locator('.attachment-row').filter({hasText: '课程笔记.txt'});
    assert.equal(await downloadText(page, item.getByRole('button', {name: '下载', exact: true})), settings.upload);
  });
  await check('browser-repeat-request-returns-same-receipt', async () => {
    const repeated = await post(page, api + '/turns', request, session.csrf_token);
    assert.equal(repeated.status, 200);
    assert.deepEqual(repeated.body, receipt);
  });
  assert.equal(typeof request.conversation_id, 'string');
  return {state: await context.storageState(), receipt, conversationId: request.conversation_id};
}

async function compare(browser, context, page, settings) {
  const created = await check('reload-restores-structured-receipt', async () => {
    await page.goto(settings.origin + '/chat/');
    await page.getByText('2 个附件已暂存，未提交到仓库。', {exact: true}).waitFor();
    const saved = JSON.parse((await read(page, api + '/conversations/' + settings.conversationId)).body);
    const restored = saved.turns[0].receipt;
    assert.deepEqual(restored, settings.receipt);
    assert.equal(saved.turns[0].message, settings.createMessage);
    return restored;
  });
  await check('repository-sidebar-shares-history-and-explicitly-selects-page-repository', async () => {
    const isolated = await browser.newContext({storageState: await context.storageState()});
    try {
      const host = await isolated.newPage();
      await host.goto(settings.origin + settings.repositoryPath);
      await host.getByRole('button', {name: 'AI 助手'}).click();
      const sidebar = host.frameLocator('.lj-assistant-frame');
      await sidebar.getByText('2 个附件已暂存，未提交到仓库。', {exact: true}).waitFor();
      const expand = host.getByRole('link', {name: '打开完整工作台'});
      assert.equal(await expand.getAttribute('href'), `/chat/?conversation=${settings.conversationId}`);
      const contextControl = sidebar.getByRole('button', {name: '使用当前仓库 · ' + settings.repositoryPath.slice(1)});
      await contextControl.click();
      await sidebar.locator('#desktop-project-label').filter({hasText: settings.repositoryPath.slice(1)}).waitFor();
    } finally {
      await isolated.close();
    }
  });
  const receipt = await check('followup-uses-previous-repository-and-resolves-real-commits', async () => {
    const sent = await send(page, settings.compareMessage);
    assert.equal(sent.request.previous_turn_id, created.turn_id);
    assert.equal(sent.receipt.status, 'succeeded');
    const comparison = sent.receipt.actions[0].comparison;
    assert.equal(comparison.base_sha, settings.base);
    assert.equal(comparison.head_sha, settings.head);
    assert.equal(comparison.additions, 1);
    assert.equal(comparison.deletions, 1);
    assert.deepEqual(comparison.files, [{name: 'notes.txt', additions: 1, deletions: 1}]);
    return sent.receipt;
  });
  const card = page.locator('.action-card').filter({has: page.locator('details')});
  const detail = card.locator('details');
  await check('diff-default-collapsed', async () => {
    await detail.waitFor();
    assert.equal(await detail.getAttribute('open'), null);
  });
  const text = detail.locator('.diff-block');
  await check('diff-actual-content-loaded-and-rendered', async () => {
    const [raw] = await Promise.all([
      page.waitForResponse((reply) => new URL(reply.url()).pathname === `${api}/turns/${receipt.turn_id}/diff`),
      detail.locator('summary').click(),
    ]);
    assert.equal(raw.status(), 200);
    assert.ok((await raw.json()).diff.includes('+' + settings.changed.trim()));
    await text.filter({hasText: '+' + settings.changed.trim()}).waitFor();
    assert.ok((await text.textContent()).includes('-First offline note'));
  });
  await check('diff-download-matches-rendered-content', async () => {
    const [downloadedDiff, download] = await Promise.all([
      page.waitForResponse((reply) => {
        const url = new URL(reply.url());
        return url.pathname === `${api}/turns/${receipt.turn_id}/diff` && url.searchParams.get('download') === '1';
      }),
      downloadText(page, card.getByRole('button', {name: '下载 Diff'})),
    ]);
    assert.equal(downloadedDiff.status(), 200);
    assert.equal(download, await text.textContent());
  });
  await check('copy-action-and-complete-json-with-authoritative-identifiers', async () => {
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    const readClipboard = () => page.evaluate(() => navigator.clipboard.readText());
    await card.getByRole('button', {name: '复制 JSON', exact: true}).click();
    await page.locator('#notice').filter({hasText: '已复制JSON。'}).waitFor();
    assert.deepEqual(JSON.parse(await readClipboard()).action, receipt.actions[0]);
    await page.getByRole('button', {name: '复制回执'}).last().click();
    await page.locator('#notice').filter({hasText: '已复制回执。'}).waitFor();
    assert.deepEqual(JSON.parse(await readClipboard()), receipt);
  });
  const draft = await check('browser-reads-real-repository-and-downloads-generated-draft', async () => {
    assert.equal(await page.locator('#agent-mode input:checked').inputValue(), 'read_only');
    const sent = await send(page, settings.readRepoMessage);
    assert.equal(sent.request.agent_mode, 'read_only');
    assert.equal(Object.hasOwn(sent.request, 'repository_content'), false);
    assert.equal(sent.receipt.status, 'succeeded');
    assert.deepEqual(sent.receipt.tools.map((tool) => [tool.type, tool.status]), [
      ['read_repository', 'succeeded'], ['draft_file', 'succeeded'],
    ]);
    assert.equal(JSON.stringify(sent.receipt).includes(settings.changed.trim()), false);
    const artifact = sent.receipt.tools[1].artifact;
    assert.equal(artifact.name, settings.draftName);
    assert.equal(artifact.available, true);
    const file = page.locator('.tool-card .attachment-row').filter({hasText: settings.draftName});
    assert.equal(await downloadText(page, file.getByRole('button', {name: '下载', exact: true})), settings.draftContents);
    return {artifactId: artifact.id, turnId: sent.receipt.turn_id};
  });
  await check('different-ordinary-account-cannot-read-private-repository-draft-or-receipt', async () => {
    const outsider = await browser.newContext();
    await observeStreams(outsider);
    const stranger = await outsider.newPage();
    await login(stranger, settings, settings.outsider, settings.outsiderPassword);
    assert.equal((await read(stranger, api + '/attachments/' + created.actions[1].attachments[0].id)).status, 404);
    assert.equal((await read(stranger, api + '/attachments/' + draft.artifactId)).status, 404);
    assert.equal((await read(stranger, api + '/turns/' + draft.turnId)).status, 404);
    assert.equal((await read(stranger, api + '/conversations/' + settings.conversationId)).status, 404);
    assert.equal((await read(stranger, api + '/turns/' + receipt.turn_id + '/diff')).status, 404);
    await configureModel(stranger, settings);
    const rejected = await send(stranger, settings.outsideMessage);
    assert.equal(rejected.receipt.status, 'failed');
    assert.equal(rejected.receipt.actions[0].code, 'NOT_FOUND');
    const readRejected = await send(stranger, settings.outsideReadMessage);
    assert.equal(readRejected.receipt.status, 'partial');
    assert.equal(readRejected.receipt.tools[0].code, 'NOT_FOUND');
    await checkUsage(stranger, settings, 3);
    await outsider.close();
  });
  await check('browser-agent-reads-staged-attachment-after-consent', async () => {
    await page.locator('#file-input').setInputFiles({name: 'read-notes.txt', mimeType: 'text/plain', buffer: Buffer.from(settings.upload)});
    await page.locator('#attachment-content').check();
    let finished = false;
    const sending = send(page, settings.readMessage).then((value) => {
      finished = true;
      return value;
    });
    await page.locator('.stream-text').filter({hasText: '已读取'}).waitFor({timeout: 5000});
    assert.equal(finished, false);
    const sent = await sending;
    assert.equal(sent.request.attachment_content, true);
    assert.equal(sent.receipt.status, 'succeeded');
    assert.equal(sent.receipt.reply, '已读取并核对附件标记。');
    assert.equal(sent.receipt.tools[0].type, 'read_attachment');
    assert.equal(Object.hasOwn(sent.receipt.tools[0], 'content'), false);
    assert.deepEqual(sent.events.filter(([event]) => event === 'tool').map(([, data]) => data.status),
      ['processing', 'succeeded']);
    assert.equal(sent.events.filter(([event]) => event === 'delta').map(([, data]) => data.text).join(''), sent.receipt.reply);
    await page.getByText(sent.receipt.reply, {exact: true}).waitFor();
  });
  await check('browser-shows-per-account-usage-and-reported-tokens', () => checkUsage(page, settings, 7));
  await check('conversation-reopens-and-branch-keeps-original', async () => {
    await page.reload();
    await page.getByText('已读取并核对附件标记。', {exact: true}).waitFor();
    await page.locator('#conversation-menu summary').click();
    await page.locator('#rename-conversation').click();
    await page.locator('#conversation-name').fill('课程协作记录');
    await page.locator('#save-conversation-name').click();
    await page.locator('#conversation-title').filter({hasText: '课程协作记录'}).waitFor();
    await page.locator('#conversation-menu summary').click();
    await page.locator('#unread-conversation').click();
    const original = page.locator('#conversation-list .conversation-card').filter({hasText: '课程协作记录'});
    await original.and(page.locator('[data-unread="true"]')).waitFor();
    const edit = page.locator('.user-message-actions [data-branch-action="edit"]').last();
    await edit.click();
    await page.locator('#conversation-title').filter({hasText: '分支'}).waitFor();
    assert.equal(await page.locator('#message').inputValue(), settings.readMessage);
    assert.equal(await page.getByText('已读取并核对附件标记。', {exact: true}).count(), 0);
    const source = JSON.parse((await read(page, api + '/conversations/' + settings.conversationId)).body);
    assert.equal(source.turns.at(-1).receipt.reply, '已读取并核对附件标记。');
  });
  await check('archived-history-opens-without-restoring-and-keeps-draft', async () => {
    const branch = page.locator('#conversation-list .conversation-card').filter({hasText: '课程协作记录（分支）'});
    await page.locator('#conversation-menu summary').click();
    await page.locator('#archive-conversation').click();
    await branch.waitFor({state: 'hidden'});
    await page.locator('#archive-toggle').click();
    await branch.click();
    await page.locator('#restore-conversation').waitFor();
    assert.equal(await page.locator('#composer').isVisible(), false);
    assert.equal(await branch.isVisible(), true);
    await page.getByText(settings.compareMessage, {exact: true}).waitFor();
    await page.locator('#restore-conversation').click();
    await page.locator('#composer').waitFor();
    assert.equal(await page.locator('#message').inputValue(), settings.readMessage);
  });
  await check('sidebar-search-matches-and-focuses-the-stored-reply', async () => {
    const results = page.locator('#conversation-list');
    await page.locator('#conversation-search').fill('核对附件标记');
    await results.locator('.conversation-card-excerpt').filter({hasText: '核对附件标记'}).waitFor();
    await results.getByText('课程协作记录', {exact: true}).click();
    await page.locator('#thread').getByText('已读取并核对附件标记。', {exact: true}).waitFor();
    assert.equal(await page.locator('#thread > :focus .model-reply').textContent(), '已读取并核对附件标记。');
    await page.locator('#conversation-search').fill('');
    await page.locator('#conversation-menu summary').click();
    await page.locator('#unread-conversation').click();
  });
  await check('desktop-model-picker-reuses-key-and-loads-model-context-capacity', async () => {
    await page.locator('#desktop-model').click();
    const dialog = page.locator('#desktop-model-dialog');
    const search = dialog.getByRole('searchbox', {name: '筛选模型'});
    await search.fill('不存在的模型');
    await dialog.getByText('没有匹配的模型。').waitFor();
    await search.fill('fixture-alternative');
    await dialog.getByRole('button', {name: '浏览器验收模型', exact: true}).waitFor({state: 'hidden'});
    await dialog.getByRole('button', {name: 'fixture-alternative', exact: true}).click();
    await dialog.waitFor({state: 'hidden'});
    await page.locator('#desktop-model').filter({hasText: 'fixture-alternative'}).waitFor();
    const alternate = JSON.parse((await read(page, api + '/model')).body).model;
    assert.equal(alternate.context_window_tokens, 65536);
    assert.equal(alternate.has_key, true);
    await page.locator('#desktop-model').click();
    await dialog.getByRole('button', {name: '浏览器验收模型', exact: true}).click();
    await dialog.waitFor({state: 'hidden'});
    const original = JSON.parse((await read(page, api + '/model')).body).model;
    assert.equal(original.model, settings.modelName);
    assert.equal(original.context_window_tokens, settings.modelContextLimit);
    assert.deepEqual(original.request_options, settings.modelOptions);
  });
  await check('desktop-model-settings-dropdown-keeps-native-keyboard-and-focus', async () => {
    await page.locator('#open-settings').click();
    const provider = page.locator('#provider');
    const previous = await provider.inputValue();
    if (await page.evaluate(() => CSS.supports('appearance', 'base-select'))) {
      assert.equal(await provider.evaluate(node => getComputedStyle(node).appearance), 'base-select');
      await provider.click();
      await page.locator('#provider:open').waitFor();
      assert.equal(await provider.evaluate(node => getComputedStyle(node, '::picker(select)').borderRadius), '12px');
      await page.keyboard.press('Escape');
      await page.locator('#provider:open').waitFor({state: 'hidden'});
      assert.equal(await page.locator('#settings').isVisible(), true);
    }
    assert.equal(await provider.inputValue(), previous);
    await page.locator('#close-settings').click();
  });
  await check('tools-and-cost-open-in-place-with-real-usage', async () => {
    await page.setViewportSize({width: 1280, height: 750});
    await page.locator('#message').fill('保留的草稿');
    await page.locator('#tools-examples').click();
    assert.equal(await page.locator('#tools-examples').getAttribute('aria-pressed'), 'true');
    await page.locator('#tools-memory').click();
    await page.getByRole('button', {name: '添加记忆'}).waitFor();
    assert.equal(await page.locator('#tools-memory').getAttribute('aria-pressed'), 'true');
    assert.equal(await page.locator('#tools-search').count(), 0);
    assert.equal(await page.locator('#capabilities').isVisible(), true);
    assert.equal(await page.locator('dialog[open]').count(), 0);
    await page.locator('#tools-cost').click();
    const panel = page.locator('#desktop-usage');
    await panel.getByRole('button', {name: '全部'}).click();
    await panel.getByRole('button', {name: '概览'}).click();
    await panel.locator('.usage-stat').filter({hasText: 'Token 总量'}).waitFor();
    assert.equal(await panel.locator('.usage-day[data-level]').count(), 182);
    await panel.getByRole('button', {name: '7 天'}).click();
    await panel.locator('.usage-day[data-level]').first().waitFor();
    assert.equal(await panel.locator('.usage-day[data-level]').count(), 7);
    await panel.getByRole('button', {name: '模型', exact: true}).click();
    const modelRow = panel.locator('tbody tr').filter({hasText: settings.modelName});
    assert.equal(await modelRow.locator('td').first().textContent(), '7');
    await page.locator('#leave-tools').click();
    assert.equal(await page.locator('#message').inputValue(), '保留的草稿');
    await page.locator('#message').fill('');
  });
  await check('session-tabs-keyboard-navigation-and-generated-attachment', async () => {
    await page.locator('#tab-thread').focus();
    await page.keyboard.press('ArrowRight');
    assert.equal(await page.locator('#pane-trajectory').isVisible(), true);
    assert.equal(await page.locator('#thread').isVisible(), false);
    await page.locator('#pane-trajectory').getByRole('button', {name: '定位到对话'}).last().click();
    assert.equal(await page.locator('#thread').isVisible(), true);
    await page.locator('#tab-context').click();
    await page.locator('#pane-context').getByText('32,768 Token').waitFor();
    await page.locator('#tab-gallery').click();
    await page.locator('#pane-gallery').getByText(settings.draftName, {exact:true}).waitFor();
    await page.locator('#tab-thread').click();
    assert.equal(await page.locator('#tab-thread').getAttribute('aria-selected'), 'true');
    assert.equal(await page.locator('#rail-scope-active').getAttribute('aria-pressed'), 'true');
    assert.equal(await page.locator('#archive-toggle').getAttribute('aria-pressed'), 'false');
    assert.equal(await page.locator('#cc-permission-label').textContent(), '只读');
    await selectMode(page, 'full');
    await page.reload();
    await page.locator('#cc-permission-label').filter({hasText: '账号范围可写'}).waitFor();
    await selectMode(page, 'read_only');
  });
  await check('mobile-navigation-draft-preservation-and-reduced-motion', async () => {
    await page.setViewportSize({width: 375, height: 750});
    await page.emulateMedia({colorScheme: 'dark', reducedMotion: 'reduce'});
    await page.locator('#message').fill('切换对话后仍然保留');
    await page.locator('#conversation-toggle').click();
    assert.equal(await page.locator('#chat').evaluate((node) => node.inert), true);
    await page.locator('#new-chat').click();
    assert.equal(await page.locator('#chat').evaluate((node) => node.inert), false);
    await page.getByRole('button', {name: /查找我的仓库/}).click();
    assert.match(await page.locator('#message').inputValue(), /我能访问的仓库/);
    assert.equal(await page.locator('.starter-content').evaluate((node) =>
      getComputedStyle(node).animationDuration), '0s');
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    await page.locator('#conversation-toggle').click();
    await page.locator('#conversation-list').getByText('课程协作记录', {exact: true}).click();
    await page.locator('#conversation-title').filter({hasText: '课程协作记录'}).waitFor();
    assert.equal(await page.locator('#message').inputValue(), '切换对话后仍然保留');
    await page.locator('#message').fill('');
    await page.locator('#conversation-toggle').click();
    await page.keyboard.press('Escape');
    assert.equal(await page.locator('#conversation-toggle').getAttribute('aria-expanded'), 'false');
    assert.equal(await page.locator('#conversation-toggle').evaluate((node) => document.activeElement === node), true);
    await page.emulateMedia({colorScheme: 'light', reducedMotion: 'no-preference'});
    await page.setViewportSize({width: 1280, height: 750});
  });

  await check('desktop-local-pet-is-private-and-restored-after-reload', async () => {
    // Two one-pixel frames, generated solely for the browser test.
    const gif = Buffer.from('R0lGODlhAQABAIAAAAAAAP///yH/C05FVFNDQVBFMi4wAwEAAAAh+QQEDwAAACwAAAAAAQABAAACAkQBACH5BAQPAAAALAAAAAABAAEAAAICTAEAOw==', 'base64');
    let uploads = 0;
    const watch = (request) => {
      if (request.method() !== 'GET') uploads += 1;
    };
    page.on('request', watch);
    await page.locator('#desktop-pet-settings').click();
    assert.equal(await page.locator('#settings').isVisible(), false);
    await page.locator('#desktop-pet-file').setInputFiles({name: 'personal.gif', mimeType: 'image/gif', buffer: gif});
    const pet = page.locator('#desktop-personal-pet');
    await page.locator('#desktop-pet-status').filter({hasText: '只保存在此浏览器'}).waitFor();
    await page.locator('#desktop-pet-close').click();
    await pet.waitFor();
    assert.equal(uploads, 0);
    page.off('request', watch);
    await page.reload();
    await pet.waitFor();
    assert.match(await pet.getAttribute('src'), /^data:image\/gif;base64,/);
    await page.locator('#desktop-pet-settings').click();
    await page.locator('#desktop-pet-remove').click();
    await page.locator('#desktop-pet-close').click();
    await pet.waitFor({state: 'hidden'});
    await page.setViewportSize({width: 1440, height: 900});
    for (const [name, width, height] of [
      ['deepy', 104 * .88, 104 * .88],
      ['whalegirl', 138 * .94, 132 * .94],
      ['crab', 104 * .88, 72 * .88],
    ]) {
      await page.locator('#desktop-pet-settings').click();
      assert.equal(await page.locator('#pet-choice input[value="spark"]').count(), 0);
      const [petChoice] = await Promise.all([
        page.waitForResponse((response) => response.url().endsWith('/composer') && response.request().method() === 'PUT'),
        page.locator(`#pet-choice input[value="${name}"]`).check(),
      ]);
      assert.equal(petChoice.status(), 200);
      await page.locator('#desktop-pet-close').click();
      const sprite = page.locator(`#cc-pet .mascot-layer[data-pet="${name}"][data-ready]`);
      await sprite.waitFor();
      const drawn = await sprite.boundingBox();
      assert.ok(Math.abs(drawn.width - width) < 1 && Math.abs(drawn.height - height) < 1);
      const composer = await page.locator('#composer').boundingBox();
      assert.ok(drawn.x >= composer.x && drawn.x + drawn.width <= composer.x + composer.width);
      assert.ok(drawn.y + drawn.height <= composer.y + 1);
    }
    await page.locator('#desktop-pet-settings').click();
    const [disabled] = await Promise.all([
      page.waitForResponse((response) => response.url().endsWith('/composer') && response.request().method() === 'PUT'),
      page.locator('#pet-choice input[value="off"]').check(),
    ]);
    assert.equal(disabled.status(), 200);
    await page.locator('#desktop-pet-close').click();
    await page.reload();
    await page.waitForFunction(() => document.querySelector('#pet-choice input:checked').value === 'off');
    await page.locator('#cc-pet').waitFor({state: 'hidden'});
    await page.setViewportSize({width: 375, height: 750});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    await page.setViewportSize({width: 1280, height: 750});
  });
  await check('browser-stop-stream-remains-durable-by-request-id', async () => {
    await page.locator('#conversation-menu summary').click();
    await page.locator('#unread-conversation').click();
    await page.locator('#conversation-list [data-unread="true"]').filter({hasText: '课程协作记录'}).waitFor();
    await page.locator('#new-chat').click();
    await page.locator('#desktop-project-toggle').click();
    const project = `${settings.username}/course-notes`;
    await page.locator('#desktop-project-list').getByRole('button', {name: project}).click();
    await page.locator('#desktop-project-label').filter({hasText: project}).waitFor();
    assert.equal(await page.locator('#agent-mode input:checked').inputValue(), 'read_only');
    await page.locator('#message').fill(settings.stopMessage);
    const response = page.waitForResponse((reply) => new URL(reply.url()).pathname === streamPath);
    await page.locator('#send').click();
    await page.locator('.stream-text').filter({hasText: '首段已经'}).waitFor({timeout: 5000});
    await page.locator('#stop-stream').click();
    const {receipt, request, events} = await terminalReceipt(page, await response);
    assert.equal(receipt.status, 'stopped');
    assert.ok(events.every(([event, body]) => event !== 'delta' || !body.text.includes('不应完成')));
    const durable = await read(page, api + '/turns?request_id=' + request.request_id);
    assert.equal(durable.status, 200);
    assert.deepEqual(JSON.parse(durable.body), receipt);
    const group = page.locator('.conversation-group').filter({has: page.getByRole('heading', {name: project, exact: true})});
    await group.getByText(settings.stopMessage, {exact: true}).waitFor();
    await page.locator('#desktop-notifications-toggle').click();
    const items = page.locator('#conversation-list > li .conversation-card');
    await items.first().filter({hasText: '课程协作记录'}).waitFor();
    assert.equal(await items.first().getAttribute('data-unread'), 'true');
    await page.locator('#desktop-notifications-toggle').click();
    await group.getByText(settings.stopMessage, {exact: true}).waitFor();
  });
  await check('new-chat-clears-local-receipt-context', async () => {
    await page.locator('#new-chat').click();
    await page.locator('#message').fill('');
    await page.locator('#thread').waitFor({state: 'hidden'});
    await page.reload();
    await page.locator('#chat').waitFor();
    assert.equal(await page.locator('#thread').locator('.response').count(), 0);
  });
  await check('agent-modes-and-sequential-git-approval-in-desktop-workspace', async () => {
    await selectMode(page, 'auto');
    assert.equal(await page.locator('#composer').getAttribute('data-agent-mode'), 'full');
    await page.locator('#desktop-project-toggle').click();
    const project = `${settings.username}/course-notes`;
    await page.locator('#desktop-project-list').getByRole('button', {name: project}).click();
    await page.locator('#desktop-project-label').filter({hasText: project}).waitFor();
    const mode = page.locator('#agent-mode input:checked');
    assert.equal(await mode.inputValue(), 'auto');
    assert.equal(await page.locator('#composer').getAttribute('data-agent-mode'), 'workspace');
    await selectMode(page, 'read_only');
    assert.equal(await mode.inputValue(), 'read_only');
    let turn = (await send(page, settings.gitWriteMessage)).receipt;
    assert.equal(turn.actions[0].code, 'AGENT_PERMISSION_DENIED');
    await page.getByRole('button', {name: '打开权限设置并准备重试'}).click();
    assert.equal(await page.locator('#message').inputValue(), settings.gitWriteMessage);
    assert.equal(await mode.inputValue(), 'read_only');
    await page.keyboard.press('Escape');
    await selectMode(page, 'auto');
    const outside = await send(page, settings.outsideWorkspaceMessage);
    assert.equal(outside.request.agent_mode, 'workspace');
    turn = outside.receipt;
    assert.equal(turn.actions[0].code, 'WORKSPACE_WRITE_REQUIRED');
    turn = (await send(page, settings.gitWriteMessage)).receipt;
    assert.equal(turn.next_step.action.type, 'create_branch');
    assert.equal(turn.next_step.action.repository.name, 'course-notes');
    await page.locator('#tab-trajectory').click();
    await page.locator('#jump-to-approval').click();
    await page.locator('#thread').waitFor();
    turn = await decide(page, turn, 'approve');
    assert.equal(turn.next_step.action.type, 'commit_files');
    await page.locator('.approval-card').last().getByText(/Verified browser workflow/).waitFor();
    turn = await decide(page, turn, 'approve');
    assert.equal(turn.next_step.action.type, 'create_pull_request');
    turn = await decide(page, turn, 'approve');
    assert.equal(turn.status, 'succeeded');
    assert.deepEqual(turn.actions.map((item) => [item.type, item.status]), [
      ['create_branch', 'succeeded'], ['commit_files', 'succeeded'], ['create_pull_request', 'succeeded'],
    ]);
  });
  await check('rejecting-exact-repository-settings-proposal-cancels-write', async () => {
    await selectMode(page, 'full');
    const {receipt} = await send(page, settings.denySettingsMessage);
    assert.equal(receipt.next_step.action.details.settings.description, 'Disallowed by user');
    const denied = await decide(page, receipt, 'deny');
    assert.equal(denied.status, 'cancelled');
    assert.deepEqual(denied.approval, {decision: 'deny', type: 'update_repository_settings'});
  });
  await check('compaction-and-plan-use-authenticated-controls', async () => {
    const planSwitch = page.getByRole('switch', {name: '计划模式'});
    await planSwitch.waitFor();
    const [preference] = await Promise.all([
      page.waitForResponse((response) => response.url().endsWith('/composer') && response.request().method() === 'PUT'),
      planSwitch.check(),
    ]);
    assert.equal(preference.status(), 200);
    await page.locator('#composer-add-toggle').click();
    const [disabled] = await Promise.all([
      page.waitForResponse((response) => response.url().endsWith('/composer') && response.request().method() === 'PUT'),
      page.getByRole('button', {name: '关闭计划模式'}).click(),
    ]);
    assert.equal(disabled.status(), 200);
    assert.equal(await planSwitch.isChecked(), false);
    await page.locator('#composer-add-toggle').click();
    await page.getByRole('button', {name: '开启计划模式'}).click();
    assert.equal(await planSwitch.isChecked(), true);
    const planned = await send(page, settings.gitWriteMessage);
    assert.equal(planned.request.plan, true);
    assert.equal(planned.receipt.plan_mode, true);
    assert.equal(planned.receipt.agent_mode, 'read_only');
    assert.notEqual(planned.receipt.next_step?.type, 'approve_action');
    await page.locator('#composer-add-toggle').click();
    const [compact] = await Promise.all([
      page.waitForResponse((response) => response.url().endsWith('/compaction') && response.request().method() === 'POST'),
      page.getByRole('button', {name: '压缩上下文', exact: true}).click(),
    ]);
    assert.equal(compact.status(), 200);
    const data = await compact.json();
    assert.equal(data.compaction.turn_count, 1);
    assert.equal(Object.hasOwn(data.compaction, 'digest'), false);
    await page.locator('#tab-thread').click();
    await page.locator('#cc-compaction-banner').waitFor();
    await page.locator('#tab-context').click();
    const [cleared] = await Promise.all([
      page.waitForResponse((response) => response.url().endsWith('/compaction') && response.request().method() === 'DELETE'),
      page.getByRole('button', {name: '取消压缩', exact: true}).click(),
    ]);
    assert.equal(cleared.status(), 204);
    await page.locator('#tab-thread').click();
    await page.locator('#cc-compaction-banner').waitFor({state:'hidden'});
  });
  await check('chat-header-returns-to-platform-homepage', async () => {
    const switcher = page.locator('#chat .workspace-view-switch');
    assert.equal(await switcher.locator('[aria-current="page"]').textContent(), 'AI 工作台');
    await switcher.getByRole('link', {name: '图形界面'}).click();
    await page.waitForURL(settings.origin + '/');
  });
  await check('dashboard-inline-assistant-sends-and-links-saved-conversation', async () => {
    await page.setViewportSize({width: 1440, height: 1000});
    const dashboard = page.locator('[data-lj-dashboard-assistant]');
    const composer = dashboard.frameLocator('iframe');
    const message = composer.locator('#message');
    await dismissWelcome(page, dashboard);
    await message.waitFor();
    assert.equal(await composer.locator('body').getAttribute('data-chat-dashboard'), '');
    assert.equal(await message.getAttribute('rows'), '3');
    await page.waitForFunction(() => {
      const frame = document.querySelector('.lj-dashboard-assistant-frame');
      const composer = frame.contentDocument.getElementById('composer-area');
      const gap = frame.clientHeight - composer.getBoundingClientRect().bottom;
      return gap >= 0 && gap < 3;
    });
    const search = page.locator('#dashboard-repo-list .repos-search input[type="search"]');
    const filter = page.locator('#dashboard-repo-list .repos-filter .item.active');
    await filter.waitFor();
    await search.focus();
    const searchBox = await search.boundingBox();
    const filterBox = await filter.boundingBox();
    assert.ok(filterBox.y - searchBox.y - searchBox.height >= 3, 'repository filter leaves room for the focus ring');
    const below = page.locator('.lj-work-items').first();
    const initialTop = (await below.boundingBox()).y;
    await composer.locator('#desktop-model').click();
    await page.locator('.lj-dashboard-assistant-overlay').waitFor();
    assert.equal((await below.boundingBox()).y, initialTop);
    await dashboard.locator('.lj-dashboard-assistant-header h2').click();
    await page.locator('.lj-dashboard-assistant-overlay').waitFor({state:'hidden'});
    assert.equal((await below.boundingBox()).y, initialTop);
    await message.fill(dashboardMessage);
    await composer.locator('#send').click();
    await composer.locator('#thread').getByText(dashboardReply, {exact: true}).waitFor();
    await dashboard.locator('.lj-ai-avatar[data-ai-expression="done"]').waitFor();
    await page.locator('.lj-dashboard-assistant-expanded').waitFor();
    assert.equal(page.url(), settings.origin + '/');
    const full = dashboard.locator('[data-lj-dashboard-open-chat]');
    const id = new URL(await full.getAttribute('href')).searchParams.get('conversation');
    assert.match(id, /^[0-9a-f]{8}-[0-9a-f-]{27}$/);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    if (process.env.LUOJIA_DASHBOARD_CAPTURE) {
      await page.screenshot({path: process.env.LUOJIA_DASHBOARD_CAPTURE});
    }
    await full.click();
    await page.waitForURL((url) => url.origin === settings.origin && url.pathname === '/chat/' &&
      url.searchParams.get('conversation') === id);
    await page.locator('#thread').getByText(dashboardReply, {exact: true}).waitFor();
  });
}

async function main(settings) {
  let browser;
  try {
    const {chromium} = require(settings.playwright);
    browser = await chromium.launch({executablePath: settings.browser, headless: true,
      args: [`--ignore-certificate-errors-spki-list=${settings.pin}`]});
    const context = await browser.newContext({storageState: settings.state});
    await observeStreams(context);
    const page = await context.newPage();
    page.setDefaultTimeout(12000);
    let output;
    if (settings.stage === 'disabled') {
      await check('disabled-homepage-hides-chat-link', async () => {
        await Promise.all([
          page.waitForResponse((reply) => new URL(reply.url()).pathname === '/chat/healthz' && reply.status() === 404),
          page.goto(settings.origin + '/'),
        ]);
        assert.equal(await page.getByRole('button', {name: 'AI 助手'}).count(), 0);
      });
      await check('disabled-ordinary-user-dashboard-hides-chat-link', () => dashboard(page, settings, false));
    } else if (settings.stage === 'create') {
      output = await create(context, page, settings);
    } else {
      await compare(browser, context, page, settings);
    }
    console.log(JSON.stringify({cases, ...output}));
  } catch (error) {
    // Browser errors can contain credentials and OAuth URLs. Emit only the failing check.
    const line = error.stack?.match(/verify_browser\.cjs:(\d+)/)?.[1];
    cases.push({case: step || 'browser-startup', result: 'FAIL', error: error.name, line});
    console.log(JSON.stringify({cases}));
  } finally {
    if (browser) await browser.close();
  }
}

let input = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', (chunk) => { input += chunk; });
process.stdin.on('end', () => main(JSON.parse(input)));
