/* Browser driver for the disposable loopback stack in verify_real.py. */
const assert = require('node:assert/strict');
const {randomUUID} = require('node:crypto');
const fs = require('node:fs/promises');

const api = '/platform/api/v1/chat';
const streamPath = api + '/turns/stream';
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
  await page.locator('#open-settings').click();
  const [response] = await Promise.all([
    page.waitForResponse((reply) => new URL(reply.url()).pathname === api + '/usage'),
    page.locator('#settings-usage-tab').click(),
  ]);
  assert.equal(response.status(), 200);
  const input = calls * settings.modelUsage.prompt_tokens;
  const output = calls * settings.modelUsage.completion_tokens;
  const {rows} = await response.json();
  assert.deepEqual(rows, [{provider: 'fixture', model: settings.modelName, calls,
    input_tokens: input, output_tokens: output, reported_calls: calls}]);
  const table = page.locator('#usage-table');
  await table.waitFor();
  const row = table.locator('tbody tr');
  assert.equal(await row.locator('th').textContent(), `本地协议替身 / ${settings.modelName}`);
  const numbers = new Intl.NumberFormat(await page.locator('html').getAttribute('lang'));
  assert.deepEqual(await row.locator('td').allTextContents(), [calls, input, output, calls].map(numbers.format));
  await page.locator('#close-settings').click();
}

async function send(page, message) {
  await page.locator('#message').fill(message);
  const [response] = await Promise.all([
    page.waitForResponse((reply) => new URL(reply.url()).pathname === streamPath),
    page.locator('#send').click(),
  ]);
  return terminalReceipt(page, response);
}

async function decide(page, receipt, decision) {
  assert.equal(receipt.status, 'needs_confirmation');
  assert.equal(receipt.next_step.type, 'approve_action');
  const [response] = await Promise.all([
    page.waitForResponse((reply) => new URL(reply.url()).pathname === `${api}/turns/${receipt.turn_id}/confirm`),
    page.locator('.approval-card').last().getByRole('button', {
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
    const entry = page.getByRole('link', {name: 'AI 聊天工作台'});
    await entry.waitFor();
    assert.equal(await entry.getAttribute('href'), '/chat/');
  });
  await check('enabled-ordinary-user-dashboard-entry', () => dashboard(page, settings, true));
  const session = await check('browser-native-ordinary-user-oauth', () => login(page, settings, settings.username, settings.password, true));
  await check('browser-discover-and-select-model-before-saving', () => discoverModel(page, settings));
  await check('browser-save-model-json-without-exposing-key', () => saveModelJSON(page, settings));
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
    await page.route('**' + streamPath, (route) =>
      route.fulfill({status: 413, json: {error: {code: 'INVALID_REQUEST'}}}), {times: 1});
    await page.locator('#message').fill(settings.createMessage);
    const [rejected] = await Promise.all([
      page.waitForResponse((reply) => new URL(reply.url()).pathname === streamPath && reply.status() === 413),
      page.locator('#send').click(),
    ]);
    await page.getByRole('heading', {name: '本次发送失败'}).waitFor();
    assert.equal(await page.locator('#message').inputValue(), settings.createMessage);
    assert.equal(await page.locator('#draft-attachments li').count(), 2);
    assert.equal(await page.getByRole('heading', {name: '已暂存，未提交到仓库'}).count(), 1);
    return rejected.request().postDataJSON().attachment_ids;
  });
  assert.equal(await page.locator('#agent-mode').inputValue(), 'read_only');
  await page.locator('#agent-mode').selectOption('full');
  const {receipt, request} = await check('private-create-and-attachment-association-require-separate-approvals', async () => {
    const sent = await send(page, settings.createMessage);
    assert.deepEqual(sent.request.attachment_ids, stagedIds);
    assert.equal(sent.request.agent_mode, 'full');
    assert.equal(uploadRequests, 1);
    assert.equal(sent.receipt.next_step.action.type, 'create_repository');
    const first = await decide(page, sent.receipt, 'approve');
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
  await page.locator('#agent-mode').selectOption('read_only');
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
  const draft = await check('browser-reads-real-repository-and-downloads-generated-draft', async () => {
    assert.equal(await page.locator('#agent-mode').inputValue(), 'read_only');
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
  await check('desktop-view-persists-and-conversation-branch-keeps-original', async () => {
    await page.locator('#view-switch').click();
    await page.locator('body[data-view="desktop"]').waitFor();
    await page.reload();
    await page.locator('body[data-view="desktop"]').waitFor();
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
  await check('desktop-archives-and-restores-without-losing-turns', async () => {
    const branch = page.locator('#conversation-list .conversation-card').filter({hasText: '课程协作记录（分支）'});
    await page.locator('#conversation-menu summary').click();
    await page.locator('#archive-conversation').click();
    await branch.waitFor({state: 'hidden'});
    await page.locator('#archive-toggle').click();
    await branch.click();
    await branch.waitFor({state: 'hidden'});
    await page.locator('#archive-toggle').click();
    await branch.click();
    await page.getByText(settings.compareMessage, {exact: true}).waitFor();
  });
  await check('desktop-search-opens-history-and-matches-stored-reply', async () => {
    await page.locator('#desktop-search-button').click();
    const results = page.locator('#desktop-search-results');
    await results.getByText('课程协作记录', {exact: true}).waitFor();
    await page.locator('#desktop-search-input').fill('核对附件标记');
    await results.locator('.desktop-search-excerpt').filter({hasText: '核对附件标记'}).waitFor();
    await results.getByText('课程协作记录', {exact: true}).click();
    await page.locator('#desktop-search-dialog').waitFor({state: 'hidden'});
    await page.locator('#thread').getByText('已读取并核对附件标记。', {exact: true}).waitFor();
    assert.equal(await page.locator('#thread > :focus .model-reply').textContent(), '已读取并核对附件标记。');
    await page.locator('#desktop-context-trigger').click();
    const details = page.locator('#desktop-context-details');
    await details.getByText(/实报输入.*145/).waitFor();
    await page.locator('#desktop-context-trigger').click();
    await page.locator('#conversation-menu summary').click();
    await page.locator('#unread-conversation').click();
  });
  await check('desktop-model-picker-reuses-key-and-loads-model-context-capacity', async () => {
    await page.locator('#desktop-model').click();
    const dialog = page.locator('#desktop-model-dialog');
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
  await check('desktop-usage-panel-uses-real-data-and-controls-keep-reference-placement', async () => {
    await page.setViewportSize({width: 1280, height: 750});
    await page.locator('#desktop-new-chat').click();
    const panel = page.locator('#desktop-usage');
    await panel.locator('.usage-stat').filter({hasText: 'Token 总量'}).waitFor();
    assert.equal(await panel.locator('.usage-day[data-level]').count(), 182);
    await panel.getByRole('button', {name: '7 天'}).click();
    await panel.locator('.usage-day[data-level]').first().waitFor();
    assert.equal(await panel.locator('.usage-day[data-level]').count(), 7);
    await panel.getByRole('button', {name: '模型', exact: true}).click();
    const modelRow = panel.locator('tbody tr').filter({hasText: settings.modelName});
    assert.equal(await modelRow.locator('td').first().textContent(), '7');
    const [search, usage, project, composer, model, contextUsage] = await Promise.all(
      ['desktop-search-button', 'desktop-usage', 'desktop-project-toggle', 'message', 'desktop-model', 'desktop-context-trigger']
        .map((id) => page.locator('#' + id).boundingBox()));
    assert.ok(search.x + search.width < composer.x);
    assert.ok(Math.abs(usage.x - composer.x) < 16 && usage.y < project.y && project.y < composer.y);
    assert.ok(model.y > composer.y && contextUsage.x > model.x);
  });
  await check('desktop-session-tabs-scope-segments-and-mode-pill-drive-real-state', async () => {
    await page.setViewportSize({width: 1280, height: 750});
    await page.locator('#conversation-list .conversation-card').first().click();
    await page.locator('#thread .exchange').first().waitFor();
    await page.locator('#desktop-outline-toggle').click();
    assert.equal(await page.locator('#workspace-layout').getAttribute('data-outline-open'), 'true');
    await page.locator('#desktop-outline-toggle').click();
    assert.equal(await page.locator('#workspace-layout').getAttribute('data-outline-open'), 'false');
    await page.locator('#tab-trajectory').click();
    assert.equal(await page.locator('#pane-trajectory').isVisible(), true);
    assert.equal(await page.locator('#thread').isVisible(), false);
    await page.locator('#tab-context').click();
    assert.equal(await page.locator('#pane-context').isVisible(), true);
    await page.locator('#tab-gallery').click();
    assert.equal(await page.locator('#pane-gallery').isVisible(), true);
    await page.locator('#tab-thread').click();
    assert.equal(await page.locator('#thread').isVisible(), true);
    assert.equal(await page.locator('#tab-thread').getAttribute('aria-selected'), 'true');
    assert.equal(await page.locator('#rail-scope-active').getAttribute('aria-pressed'), 'true');
    assert.equal(await page.locator('#archive-toggle').getAttribute('aria-pressed'), 'false');
    assert.equal(await page.locator('#conversation-mode-label').textContent(), '只读模式');
    await page.locator('#agent-mode').selectOption('full');
    assert.equal(await page.locator('#conversation-mode-label').textContent(), '完整权限');
    await page.locator('#agent-mode').selectOption('read_only');
    assert.equal(await page.locator('#conversation-mode-label').textContent(), '只读模式');
    assert.equal(await page.locator('#conversation-rail-heading').isVisible(), false);
    const send = await page.locator('#send').boundingBox();
    assert.ok(Math.abs(send.width - send.height) < 1.5);
  });

  await check('desktop-new-and-search-icons-animate-on-hover', async () => {
    for (const id of ['desktop-new-chat', 'desktop-search-button']) {
      await page.locator('#' + id).hover();
      await page.waitForFunction((buttonId) => {
        const icon = document.querySelector('#' + buttonId + ' .desktop-action-icon');
        const style = getComputedStyle(icon);
        return style.transform !== 'none' && parseFloat(style.transitionDuration) > 0;
      }, id);
    }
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
    await page.setViewportSize({width: 375, height: 750});
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    await page.setViewportSize({width: 1280, height: 750});
  });
  await check('browser-stop-stream-remains-durable-by-request-id', async () => {
    await page.locator('#desktop-new-chat').click();
    await page.locator('#desktop-add-project').click();
    const project = `${settings.username}/course-notes`;
    await page.locator('#desktop-project-list').getByRole('button', {name: project}).click();
    await page.locator('#desktop-project-label').filter({hasText: project}).waitFor();
    assert.equal(await page.locator('#agent-mode').inputValue(), 'read_only');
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
    await page.locator('#view-switch').click();
    await page.locator('body:not([data-view="desktop"])').waitFor();
  });
  await check('new-chat-clears-local-receipt-context', async () => {
    await page.locator('#new-chat').click();
    await page.locator('#thread').waitFor({state: 'hidden'});
    await page.reload();
    await page.locator('#chat').waitFor();
    assert.equal(await page.locator('#thread').locator('.response').count(), 0);
  });
  await check('agent-modes-and-sequential-git-approval-in-desktop-workspace', async () => {
    await page.locator('#view-switch').click();
    await page.locator('#desktop-add-project').click();
    const project = `${settings.username}/course-notes`;
    await page.locator('#desktop-project-list').getByRole('button', {name: project}).click();
    await page.locator('#desktop-project-label').filter({hasText: project}).waitFor();
    const mode = page.locator('#agent-mode');
    assert.equal(await mode.inputValue(), 'read_only');
    let turn = (await send(page, settings.gitWriteMessage)).receipt;
    assert.equal(turn.actions[0].code, 'AGENT_PERMISSION_DENIED');
    await mode.selectOption('workspace');
    turn = (await send(page, settings.outsideWorkspaceMessage)).receipt;
    assert.equal(turn.actions[0].code, 'WORKSPACE_WRITE_REQUIRED');
    turn = (await send(page, settings.gitWriteMessage)).receipt;
    assert.equal(turn.next_step.action.type, 'create_branch');
    assert.equal(turn.next_step.action.repository.name, 'course-notes');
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
    await page.locator('#agent-mode').selectOption('full');
    const {receipt} = await send(page, settings.denySettingsMessage);
    assert.equal(receipt.next_step.action.details.settings.description, 'Disallowed by user');
    const denied = await decide(page, receipt, 'deny');
    assert.equal(denied.status, 'cancelled');
    assert.deepEqual(denied.approval, {decision: 'deny', type: 'update_repository_settings'});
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
