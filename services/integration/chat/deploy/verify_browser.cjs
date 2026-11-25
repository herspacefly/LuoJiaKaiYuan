/* Browser driver for the disposable loopback stack in verify_real.py. */
const assert = require('node:assert/strict');
const {randomUUID} = require('node:crypto');
const fs = require('node:fs/promises');

const api = '/platform/api/v1/chat';
const cases = [];
let step;

async function check(name, operation) {
  step = name;
  const result = await operation();
  cases.push({case: name, result: 'PASS'});
  return result;
}

async function read(page, path) {
  return page.evaluate(async (url) => {
    const response = await fetch(url);
    return {status: response.status, body: await response.text()};
  }, path);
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
  const entry = page.locator('#navbar').getByRole('link', {name: 'AI 聊天工作台'});
  assert.equal(health.status(), enabled ? 200 : 404);
  if (enabled) {
    await entry.waitFor();
    assert.equal(await entry.getAttribute('href'), '/chat/');
  } else {
    assert.equal(await entry.count(), 0);
  }
}

async function login(page, settings, username, password, fromDashboard = false) {
  if (fromDashboard) await page.locator('#navbar').getByRole('link', {name: 'AI 聊天工作台'}).click();
  else await page.goto(settings.origin + '/chat/');
  await page.locator('#sign-in').click();
  if (!fromDashboard) await submitNativeCredentials(page, username, password);
  await page.locator('#authorize-app').click();
  await page.waitForURL(`${settings.origin}/chat/`);
  await page.locator('#chat').waitFor();
  const result = await read(page, api + '/session');
  assert.equal(result.status, 200);
  const session = JSON.parse(result.body);
  assert.equal(session.user.login, username);
  return session;
}

async function configureModel(page, settings) {
  await page.locator('#open-settings').click();
  await page.locator('#provider').selectOption('fixture');
  await page.locator('#model-name').fill('fixture-model');
  await page.locator('#model-key').fill(settings.modelKey);
  await page.locator('#save-model').click();
  await page.locator('#settings').waitFor({state: 'hidden'});
  let result = await read(page, api + '/model');
  assert.equal(result.status, 200);
  assert.equal(result.body.includes(settings.modelKey), false);
  assert.equal(JSON.parse(result.body).model.has_key, true);
  await page.locator('#open-settings').click();
  assert.equal(await page.locator('#model-key').inputValue(), '');
  await page.locator('#close-settings').click();
}

async function send(page, message) {
  await page.locator('#message').fill(message);
  const [response] = await Promise.all([
    page.waitForResponse((reply) => new URL(reply.url()).pathname === api + '/turns' && reply.request().method() === 'POST'),
    page.locator('#send').click(),
  ]);
  assert.equal(response.status(), 200);
  return {receipt: await response.json(), request: response.request().postDataJSON()};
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
  await page.route('**' + api + '/turns', (route) =>
    route.fulfill({status: 202, json: processing}), {times: 1});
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
    const entry = page.getByRole('link', {name: 'AI 聊天工作台'});
    await entry.waitFor();
    assert.equal(await entry.getAttribute('href'), '/chat/');
  });
  await check('enabled-ordinary-user-dashboard-entry', () => dashboard(page, settings, true));
  const session = await check('browser-native-ordinary-user-oauth', () => login(page, settings, settings.username, settings.password, true));
  await check('browser-configure-model-key-never-returned', () => configureModel(page, settings));
  await check('browser-coalesces-concurrent-receipt-refresh', () => checkConcurrentRefresh(page));
  await check('narrow-composer-and-ime-enter-does-not-submit', async () => {
    await page.setViewportSize({width: 390, height: 840});
    const horizontal = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    assert.equal(horizontal, false);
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
  await check('add-and-remove-unsent-attachment', async () => {
    await page.locator('#file-input').setInputFiles({name: 'draft.txt', mimeType: 'text/plain', buffer: Buffer.from('remove me')});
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
    await page.route('**' + api + '/turns', (route) =>
      route.fulfill({status: 413, json: {error: {code: 'INVALID_REQUEST'}}}), {times: 1});
    await page.locator('#message').fill(settings.createMessage);
    const [rejected] = await Promise.all([
      page.waitForResponse((reply) => new URL(reply.url()).pathname === api + '/turns' && reply.status() === 413),
      page.locator('#send').click(),
    ]);
    await page.getByRole('heading', {name: '本次发送失败'}).waitFor();
    assert.equal(await page.locator('#message').inputValue(), settings.createMessage);
    assert.equal(await page.locator('#draft-attachments li').count(), 2);
    assert.equal(await page.getByRole('heading', {name: '已暂存，未提交到仓库'}).count(), 1);
    return rejected.request().postDataJSON().attachment_ids;
  });
  const {receipt, request} = await check('one-instruction-create-private-and-associate-two-staged-files', async () => {
    const sent = await send(page, settings.createMessage);
    assert.deepEqual(sent.request.attachment_ids, stagedIds);
    assert.equal(uploadRequests, 1);
    assert.equal(sent.receipt.status, 'succeeded');
    assert.deepEqual(sent.receipt.actions.map((row) => [row.type, row.status]), [
      ['create_repository', 'succeeded'], ['associate_attachments', 'succeeded'],
    ]);
    assert.equal(sent.receipt.actions[1].attachments.length, 2);
    assert.equal(sent.receipt.actions[0].repository.owner, settings.username);
    assert.equal(sent.receipt.actions[0].repository.name, 'course-notes');
    assert.ok(sent.receipt.actions[1].attachments.every((item) => item.state === 'staged'));
    await page.getByText('2 个附件已暂存，未提交到仓库。', {exact: true}).waitFor();
    return sent;
  });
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
  return {state: await context.storageState(), receipt};
}

async function compare(browser, context, page, settings) {
  const created = await check('reload-restores-structured-receipt', async () => {
    await page.goto(settings.origin + '/chat/');
    await page.getByText('2 个附件已暂存，未提交到仓库。', {exact: true}).waitFor();
    const ids = await page.evaluate(() => JSON.parse(Object.entries(localStorage).find(([key]) =>
      key.startsWith('luojia-chat-receipts:'))[1]));
    const restored = JSON.parse((await read(page, api + '/turns/' + ids[0])).body);
    assert.deepEqual(restored, settings.receipt);
    return restored;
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
    await page.getByRole('button', {name: '复制完整回执 JSON'}).last().click();
    await page.locator('#notice').filter({hasText: '已复制完整回执 JSON。'}).waitFor();
    assert.deepEqual(JSON.parse(await readClipboard()), receipt);
  });
  await check('different-ordinary-account-can-not-read-attachment-or-receipt', async () => {
    const outsider = await browser.newContext();
    const stranger = await outsider.newPage();
    await login(stranger, settings, settings.outsider, settings.outsiderPassword);
    assert.equal((await read(stranger, api + '/attachments/' + created.actions[1].attachments[0].id)).status, 404);
    assert.equal((await read(stranger, api + '/turns/' + receipt.turn_id + '/diff')).status, 404);
    await configureModel(stranger, settings);
    const rejected = await send(stranger, settings.outsideMessage);
    assert.equal(rejected.receipt.status, 'failed');
    assert.equal(rejected.receipt.actions[0].code, 'NOT_FOUND');
    await outsider.close();
  });
  await check('browser-agent-reads-staged-attachment-after-consent', async () => {
    await page.locator('#file-input').setInputFiles({name: 'read-notes.txt', mimeType: 'text/plain', buffer: Buffer.from(settings.upload)});
    await page.locator('#attachment-content').check();
    const sent = await send(page, settings.readMessage);
    assert.equal(sent.request.attachment_content, true);
    assert.equal(sent.receipt.status, 'succeeded');
    assert.equal(sent.receipt.reply, '已读取并核对附件标记。');
    assert.equal(sent.receipt.tools[0].type, 'read_attachment');
    assert.equal(Object.hasOwn(sent.receipt.tools[0], 'content'), false);
    await page.getByText(sent.receipt.reply, {exact: true}).waitFor();
  });
  await check('new-chat-clears-local-receipt-context', async () => {
    await page.locator('#new-chat').click();
    await page.locator('#thread').waitFor({state: 'hidden'});
    await page.reload();
    await page.locator('#chat').waitFor();
    assert.equal(await page.locator('#thread').locator('.response').count(), 0);
  });
  await check('chat-header-returns-to-platform-homepage', async () => {
    await page.getByRole('link', {name: '返回主页'}).click();
    await page.waitForURL(settings.origin + '/');
  });
}

async function main(settings) {
  let browser;
  try {
    const {chromium} = require(settings.playwright);
    browser = await chromium.launch({executablePath: settings.browser, headless: true,
      args: [`--ignore-certificate-errors-spki-list=${settings.pin}`]});
    const context = await browser.newContext({storageState: settings.state});
    const page = await context.newPage();
    page.setDefaultTimeout(12000);
    let output;
    if (settings.stage === 'disabled') {
      await check('disabled-homepage-hides-chat-link', async () => {
        await Promise.all([
          page.waitForResponse((reply) => new URL(reply.url()).pathname === '/chat/healthz' && reply.status() === 404),
          page.goto(settings.origin + '/'),
        ]);
        assert.equal(await page.getByRole('link', {name: 'AI 聊天工作台'}).count(), 0);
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
    cases.push({case: step || 'browser-startup', result: 'FAIL', error: error.name});
    console.log(JSON.stringify({cases}));
  } finally {
    if (browser) await browser.close();
  }
}

let input = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', (chunk) => { input += chunk; });
process.stdin.on('end', () => main(JSON.parse(input)));
