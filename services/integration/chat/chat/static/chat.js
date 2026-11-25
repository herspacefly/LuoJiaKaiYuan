"use strict";

const api = "/platform/api/v1/chat";
const maxFiles = 5;
const maxBytes = 10 * 1024 * 1024;
const recentLimit = 8;
const byId = (id) => document.getElementById(id);
const thread = byId("thread");
const message = byId("message");
const settings = byId("settings");
const fileInput = byId("file-input");
const draftAttachments = byId("draft-attachments");
const send = byId("send");
const webSearch = byId("web-search");
const attachmentContent = byId("attachment-content");
const labels = {
  processing: "处理中",
  needs_input: "需要补充",
  needs_confirmation: "等待确认",
  succeeded: "成功",
  partial: "部分成功",
  failed: "失败",
  unknown: "结果未知",
  skipped: "已跳过",
  clarify: "需要补充",
  unavailable: "当前不可访问",
};
const actionLabels = {
  list_repositories: "可访问的仓库",
  list_branches: "分支",
  list_commits: "近期提交",
  create_repository: "创建私有仓库",
  associate_attachments: "关联暂存附件",
  compare_versions: "版本比较",
};
const toolLabels = {
  web_search: "联网搜索",
  search_web: "联网搜索",
  web_fetch: "读取网页",
  read_web: "读取网页",
  read_attachment: "读取附件",
  attachment_read: "读取附件",
};
const errorLabels = {
  attachments_invalid: "请检查附件是否过期，或先移除无效附件。",
  attachment_not_found: "附件已过期或不可访问。",
  attachment_limit: "每次最多添加 5 个附件，合计不超过 10 MiB。",
  attachment_quota: "暂存空间已用完。请移除已暂存的附件或等待附件到期。",
  request_too_large: "发送内容超过了大小限制。",
  model_not_configured: "请先配置模型。",
  invalid_model: "请检查提供方、模型名和 API Key。",
  invalid_endpoint: "请填写可公开访问的 HTTPS 模型服务 URL。",
  invalid_model_endpoint: "请填写可公开访问的 HTTPS 模型服务 URL。",
  forbidden: "你目前没有权限执行此操作。",
  invalid_request: "请检查输入和附件。",
};

let user = null;
let csrfToken = "";
let model = null;
let providers = [];
let files = [];
let context = [];
let previousTurn = null;
let pending = null;
let busy = false;
let settingsBusy = false;
let composing = false;
let generation = 0;
const removedAttachments = new Set();

class ApiError extends Error {
  constructor(status, code) {
    super(code || "request_failed");
    this.status = status;
  }
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function button(text, run, className = "quiet") {
  const control = element("button", className, text);
  control.type = "button";
  control.addEventListener("click", run);
  return control;
}

function feedback(id, text, isError = false) {
  const region = byId(id);
  region.textContent = text;
  region.dataset.error = String(isError);
}

function errorText(error, fallback) {
  const code = error.message.toLowerCase();
  if (Object.hasOwn(errorLabels, code)) return errorLabels[code];
  if (error.status === 413) return errorLabels.request_too_large;
  if (error.status === 403) return errorLabels.forbidden;
  return fallback;
}

async function request(path, { method = "GET", body, download = false, absolute = false } = {}) {
  const headers = new Headers();
  if (method !== "GET") headers.set("X-CSRF-Token", csrfToken);
  if (body !== undefined && !(body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(body);
  }
  const response = await fetch(absolute ? path : api + path, {
    method, headers, body, cache: "no-store", credentials: "same-origin",
  });
  if (response.status === 401) showSignedOut();
  if (download && response.ok) return response.blob();
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, data?.error?.code);
  return data;
}

function receiptPath(turnId) {
  return "/turns/" + encodeURIComponent(turnId);
}

function checkedReceipt(receipt) {
  if (!receipt || typeof receipt.turn_id !== "string" || !Array.isArray(receipt.actions)) {
    throw new ApiError(502, "invalid_receipt");
  }
  return receipt;
}

function attachmentPath(id) {
  return "/attachments/" + encodeURIComponent(id);
}

function storageKey() {
  return "luojia-chat-receipts:" + user.id;
}

function recentTurns() {
  try {
    const ids = JSON.parse(localStorage.getItem(storageKey()) ?? "[]");
    return Array.isArray(ids) ? ids.filter((id) => typeof id === "string").slice(-recentLimit) : [];
  } catch {
    return [];
  }
}

function storeTurns(ids) {
  try {
    localStorage.setItem(storageKey(), JSON.stringify(ids.slice(-recentLimit)));
  } catch {
    // Private browsing and account storage policies can disable receipt restoration.
  }
}

function inFlightRequest() {
  try {
    return sessionStorage.getItem(storageKey() + ":pending");
  } catch {
    return null;
  }
}

function storeInFlight(id) {
  try {
    const key = storageKey() + ":pending";
    if (id) sessionStorage.setItem(key, id);
    else sessionStorage.removeItem(key);
  } catch {
    // Sending and retrying still work while the page stays open.
  }
}

function updateLayout() {
  const empty = !thread.childElementCount;
  byId("chat").dataset.empty = String(empty);
  byId("empty-state").hidden = !empty;
  thread.hidden = empty;
}

function updateControls() {
  const waiting = thread.lastElementChild?.dataset.status === "processing";
  const locked = busy || Boolean(pending);
  message.readOnly = locked;
  byId("add-file").disabled = locked;
  webSearch.disabled = locked;
  attachmentContent.disabled = locked;
  byId("new-chat").disabled = busy || Boolean(pending);
  send.disabled = busy || (!pending && (waiting || (!message.value.trim() && !files.length)));
  send.firstChild.nodeValue = pending && !busy ? "重试发送 " : "发送 ";
  for (const remove of draftAttachments.querySelectorAll("button")) remove.disabled = locked;
}

function clearConversation() {
  generation += 1;
  pending = null;
  previousTurn = null;
  context = [];
  files = [];
  busy = false;
  composing = false;
  message.value = "";
  webSearch.value = "auto";
  attachmentContent.checked = true;
  thread.replaceChildren();
  removedAttachments.clear();
  byId("thread-announcement").textContent = "";
  renderFiles();
  updateLayout();
  feedback("notice", "");
}

function showSignedOut() {
  if (settings.open) settings.close();
  user = null;
  csrfToken = "";
  model = null;
  providers = [];
  clearConversation();
  byId("workspace-controls").hidden = true;
  byId("chat").hidden = true;
  byId("welcome").hidden = false;
  byId("welcome-text").textContent = "登录后即可使用珞珈开源的聊天工作台。";
  byId("sign-in").hidden = false;
  byId("retry-session").hidden = true;
}

function humanSize(size) {
  if (size < 1024) return size + " B";
  if (size < 1024 * 1024) return Math.round(size / 1024) + " KiB";
  return (size / (1024 * 1024)).toFixed(1) + " MiB";
}

function renderFiles() {
  draftAttachments.replaceChildren();
  files.forEach((file, index) => {
    const chip = element("li", "file-chip");
    const remove = button("×", () => {
      files.splice(index, 1);
      renderFiles();
      byId("add-file").focus();
    }, "icon-button");
    remove.setAttribute("aria-label", "移除 " + file.name);
    const label = file.name + " · " + humanSize(file.size) + (file.id ? " · 已暂存" : "");
    chip.append(element("span", "", label), remove);
    draftAttachments.append(chip);
  });
  draftAttachments.hidden = !files.length;
  byId("attachment-content-label").hidden = !files.length;
  updateControls();
}

function selectFiles() {
  const selected = [...fileInput.files];
  fileInput.value = "";
  const combined = [...files, ...selected];
  if (combined.length > maxFiles || combined.reduce((sum, file) => sum + file.size, 0) > maxBytes) {
    feedback("notice", "每次最多添加 5 个附件，合计不超过 10 MiB。", true);
    return;
  }
  files = combined;
  feedback("notice", "");
  renderFiles();
}

function statusTag(status) {
  const tag = element("span", "status", Object.hasOwn(labels, status) ? labels[status] : status);
  tag.dataset.state = status;
  return tag;
}

function makeExchange(text, names) {
  const exchange = element("section", "exchange");
  if (text || names?.length) {
    const bubble = element("div", "user-message");
    bubble.setAttribute("aria-label", "你的消息");
    if (text) bubble.append(element("p", "", text));
    if (names?.length) bubble.append(element("p", "message-files", "附件 · " + names.join("、")));
    exchange.append(bubble);
  }
  const reply = element("article", "response");
  reply.setAttribute("aria-label", "AI 回执");
  exchange.append(reply);
  thread.append(exchange);
  updateLayout();
  return exchange;
}

function scrollToEnd() {
  thread.scrollTop = thread.scrollHeight;
}

async function copy(text, label) {
  try {
    await navigator.clipboard.writeText(text);
    feedback("notice", "已复制" + label + "。");
  } catch {
    feedback("notice", "复制失败。请检查浏览器的剪贴板权限。", true);
  }
}

async function downloadFile(path, name) {
  try {
    const blob = await request(path, { download: true });
    const objectUrl = URL.createObjectURL(blob);
    const link = element("a");
    link.href = objectUrl;
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
  } catch (error) {
    feedback("notice", errorText(error, "下载失败，请刷新回执后重试。"), true);
  }
}

function repositoryName(repo) {
  return repo.owner + "/" + repo.name + (repo.private ? " · 私有" : "");
}

function dataList(items, renderItem) {
  const list = element("ul", "compact-list");
  for (const item of items) {
    const row = element("li");
    row.append(renderItem(item));
    list.append(row);
  }
  return list;
}

function versionLine(title, value) {
  const row = element("div");
  row.append(element("span", "", title), " ", element("code", "", value));
  return row;
}

function deltaLine(file) {
  const row = element("span");
  if (file.name) row.append(document.createTextNode(file.name + " · "));
  row.append(element("span", "delta-up", "+" + file.additions), " ",
    element("span", "delta-down", "−" + file.deletions));
  return row;
}

function receiptAttachments(receipt) {
  return [...(receipt?.attachments ?? []),
    ...(receipt?.actions ?? []).flatMap((action) => action.attachments ?? [])];
}

function markAttachmentRemoved(id) {
  removedAttachments.add(id);
  const retained = files.filter((item) => item.id !== id);
  if (retained.length !== files.length) {
    files = retained;
    renderFiles();
  }
  for (const exchange of thread.children) {
    const entries = [...(exchange.stagedAttachments ?? []), ...receiptAttachments(exchange.receipt)];
    for (const item of entries) {
      if (item.id === id) item.available = false;
    }
  }
  for (const row of thread.querySelectorAll(".attachment-row")) {
    if (row.dataset.attachmentId !== id) continue;
    row.replaceChildren(element("span", "", row.dataset.fileLabel + " · 已移除"));
    row.removeAttribute("title");
  }
}

function attachmentLine(item) {
  const row = element("div", "attachment-row");
  const path = attachmentPath(item.id);
  const fileLabel = item.name + " · " + humanSize(item.size);
  row.dataset.attachmentId = item.id;
  row.dataset.fileLabel = fileLabel;
  if (item.available === false) {
    const state = removedAttachments.has(item.id) ? "已移除" : "已过期或移除";
    row.append(element("span", "", fileLabel + " · " + state));
    return row;
  }
  row.append(element("span", "", fileLabel));
  if (item.expires_at) {
    const expiry = new Date(item.expires_at);
    if (!Number.isNaN(expiry.getTime())) {
      row.title = "暂存到期时间 " + expiry.toLocaleString();
    }
  }
  row.append(button("下载", () => downloadFile(path, item.name)));
  const remove = button("移除", async () => {
    const current = generation;
    remove.disabled = true;
    try {
      await request(path, { method: "DELETE" });
      if (current === generation) markAttachmentRemoved(item.id);
    } catch (error) {
      if (current === generation && !removedAttachments.has(item.id)) {
        feedback("notice", errorText(error, "无法移除附件。"), true);
      }
      remove.disabled = false;
    }
  });
  remove.setAttribute("aria-label", "移除 " + item.name);
  row.append(remove);
  return row;
}

function diffControls(path, index, name) {
  const details = element("details");
  const display = element("pre", "diff-block");
  display.tabIndex = 0;
  display.setAttribute("aria-label", "原始 Diff");
  details.append(element("summary", "", "查看原始 Diff"), display);
  let revision = 0;
  const diffPath = path + "/diff?action=" + index;
  details.addEventListener("toggle", async () => {
    const current = ++revision;
    display.textContent = "";
    if (!details.open) return;
    display.textContent = "正在读取 Diff…";
    try {
      const data = await request(diffPath);
      if (current === revision) display.textContent = data.diff || "这两个版本没有文件差异。";
    } catch (error) {
      if (current === revision) display.textContent = errorText(error, "无法读取 Diff。");
    }
  });
  return { details, download: button("下载 Diff", () => downloadFile(diffPath + "&download=1", name + ".diff")) };
}

function actionCard(action, index, receipt) {
  const card = element("section", "action-card");
  const heading = element("div", "action-heading");
  const title = Object.hasOwn(actionLabels, action.type) ? actionLabels[action.type] : action.type;
  const status = statusTag(action.status);
  heading.append(element("h3", "", title), status);
  card.append(heading);
  if (action.summary) card.append(element("p", "action-summary", action.summary));
  const fields = element("div", "action-details");
  if (action.repository) fields.append(element("p", "", repositoryName(action.repository)));
  if (action.repositories?.length) fields.append(dataList(action.repositories, repositoryName));
  if (action.branches?.length) {
    fields.append(dataList(action.branches, (branch) => versionLine(branch.name, branch.sha)));
  }
  if (action.commits?.length) {
    fields.append(dataList(action.commits, (commit) => versionLine(commit.subject, commit.sha)));
  }
  if (action.attachments?.length) fields.append(dataList(action.attachments, attachmentLine));
  const comparison = action.comparison;
  if (comparison) {
    fields.append(versionLine("起点", comparison.base_sha), versionLine("终点", comparison.head_sha),
      deltaLine(comparison));
    if (comparison.files?.length) fields.append(dataList(comparison.files, deltaLine));
  }
  if (fields.childElementCount) card.append(fields);
  const resultText = () => [title + " · " + status.textContent, action.summary, copyDetails(fields)]
    .filter(Boolean).join("\n");
  const controls = copyControls(resultText, { version: receipt.version, turn_id: receipt.turn_id, action });
  card.append(controls);
  if (comparison) {
    const diff = diffControls(receiptPath(receipt.turn_id), index, action.repository.name);
    controls.append(diff.download);
    card.append(diff.details);
  }
  return card;
}

function sourceRow(source) {
  const row = element("li", "source");
  let url;
  try {
    const candidate = new URL(source.url);
    if (["https:", "http:"].includes(candidate.protocol) && !candidate.username && !candidate.password) {
      url = candidate;
    }
  } catch {
    // Non-URLs remain plain text.
  }
  const title = typeof source.title === "string" && source.title.trim() ? source.title : url?.hostname ?? "未命名来源";
  if (url) {
    const link = element("a", "source-title", title);
    link.href = url.href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    row.append(link, element("span", "source-domain", url.hostname));
  } else {
    row.append(element("span", "source-title", title));
  }
  if (typeof source.snippet === "string" && source.snippet) row.append(element("p", "source-snippet", source.snippet));
  return row;
}

function toolCard(tool, receipt) {
  const card = element("section", "action-card tool-card");
  const heading = element("div", "action-heading");
  const title = Object.hasOwn(toolLabels, tool.type) ? toolLabels[tool.type] :
    Object.hasOwn(actionLabels, tool.type) ? actionLabels[tool.type] : "任务步骤";
  const status = statusTag(tool.status);
  heading.append(element("h3", "", title), status);
  card.append(heading);
  if (tool.summary) card.append(element("p", "action-summary", tool.summary));
  const sources = element("ul", "sources");
  if (Array.isArray(tool.sources)) {
    for (const source of tool.sources) {
      if (source && typeof source === "object") sources.append(sourceRow(source));
    }
  }
  if (sources.childElementCount) card.append(sources);
  const resultText = () => [title + " · " + status.textContent, tool.summary,
    ...Array.from(sources.children, (row) => row.textContent)].filter(Boolean).join("\n");
  card.append(copyControls(resultText, { version: receipt.version, turn_id: receipt.turn_id, tool }));
  return card;
}

function copyDetails(fields) {
  const copy = fields.cloneNode(true);
  for (const control of copy.querySelectorAll("button")) control.remove();
  const rows = [...copy.querySelectorAll("li, .action-details > div, .action-details > p")];
  return (rows.length ? rows.map((row) => row.textContent) : [copy.textContent]).join("\n");
}

function copyControls(resultText, data) {
  const links = element("div", "action-links");
  links.append(button("复制结果", () => copy(resultText(), "结果")),
    button("复制 JSON", () => copy(JSON.stringify(data, null, 2), "JSON")));
  return links;
}

function stagedCard(attachments, receipt) {
  const card = element("section", "action-card");
  const title = "已暂存，未提交到仓库";
  const list = dataList(attachments, attachmentLine);
  card.append(element("h3", "", title), list,
    copyControls(() => title + "\n" + copyDetails(list), {
      version: receipt?.version, turn_id: receipt?.turn_id, attachments,
    }));
  return card;
}

function renderWaiting(exchange, summary, status = "processing") {
  exchange.dataset.status = status;
  const reply = exchange.querySelector(".response");
  const row = element("div", "response-heading");
  row.append(element("h2", "", summary), statusTag(status));
  reply.replaceChildren(row);
  if (exchange === thread.lastElementChild && !byId("chat").hidden) {
    const text = labels[status] + "。" + summary;
    const announcement = byId("thread-announcement");
    if (announcement.textContent !== text) announcement.textContent = text;
  }
}

function renderReceipt(exchange, receipt) {
  exchange.receipt = receipt;
  for (const item of receiptAttachments(receipt)) {
    if (removedAttachments.has(item.id)) item.available = false;
  }
  const wasFollowing = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 100;
  renderWaiting(exchange, receipt.summary, receipt.status);
  const reply = exchange.querySelector(".response");
  if (receipt.reply && receipt.reply !== receipt.summary) {
    reply.append(element("p", "model-reply", receipt.reply));
  }
  if (Array.isArray(receipt.tools)) {
    for (const tool of receipt.tools) {
      if (tool && typeof tool === "object") reply.append(toolCard(tool, receipt));
    }
  }
  receipt.actions.forEach((action, index) => reply.append(actionCard(action, index, receipt)));
  const associated = new Set(receipt.actions.flatMap((action) => (action.attachments ?? []).map((item) => item.id)));
  const staged = (receipt.attachments ?? exchange.stagedAttachments ?? []).filter((item) => !associated.has(item.id));
  if (staged.length) reply.append(stagedCard(staged, receipt));
  if (receipt.next_step) {
    const next = element("div", "next-step");
    const detail = receipt.next_step.message;
    if (detail && detail !== receipt.summary) next.append(element("p", "", detail));
    if (receipt.next_step.type === "confirm_create") {
      const name = receipt.next_step.name;
      next.append(button("确认创建 " + name, (event) => confirmCreate(exchange, receipt, name, event.currentTarget), "primary"));
    }
    if (next.childElementCount) reply.append(next);
  }
  const links = element("div", "action-links");
  if (receipt.status === "processing") {
    links.append(button("查看处理状态", () => refreshReceipt(exchange, receipt.turn_id)));
  }
  links.append(button("复制完整回执 JSON", () => copy(JSON.stringify(receipt, null, 2), "完整回执 JSON")));
  reply.append(links);
  if (exchange === thread.lastElementChild) previousTurn = receipt.turn_id;
  if (wasFollowing) scrollToEnd();
  updateControls();
}

function refreshReceipt(exchange, turnId) {
  const current = generation;
  exchange.refreshPromise ??= request(receiptPath(turnId)).then(checkedReceipt)
    .then((receipt) => {
      if (current === generation) renderReceipt(exchange, receipt);
      return receipt;
    }).catch((error) => {
      if (current === generation) feedback("notice", errorText(error, "暂时无法读取处理状态。"), true);
      return null;
    }).finally(() => { exchange.refreshPromise = null; });
  return exchange.refreshPromise;
}

async function poll(exchange, receipt) {
  const current = generation;
  for (let count = 0; receipt?.status === "processing" && count < 30; count += 1) {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    if (current !== generation || exchange.dataset.status !== "processing") return;
    receipt = await refreshReceipt(exchange, receipt.turn_id) ?? receipt;
  }
}

async function confirmCreate(exchange, receipt, name, control) {
  if (busy || pending) return;
  const current = generation;
  control.disabled = true;
  busy = true;
  updateControls();
  try {
    const updated = checkedReceipt(await request(receiptPath(receipt.turn_id) + "/confirm", {
      method: "POST", body: { name },
    }));
    if (current === generation) {
      renderReceipt(exchange, updated);
      void poll(exchange, updated);
    }
  } catch (error) {
    if (current === generation) {
      feedback("notice", errorText(error, "暂未收到确认结果，可重新确认或刷新后查看。"), true);
    }
  } finally {
    if (current === generation) {
      busy = false;
      control.disabled = false;
      updateControls();
    }
  }
}

async function sendMessage(event) {
  event.preventDefault();
  if (busy || send.disabled) return;
  if (!model && !pending) {
    showSettings();
    return;
  }
  const current = generation;
  busy = true;
  updateControls();
  feedback("notice", "");
  try {
    if (!pending) {
      const localFiles = files.filter((item) => !item.id);
      let uploaded = [];
      if (localFiles.length) {
        feedback("notice", "正在暂存附件…");
        const form = new FormData();
        for (const file of localFiles) form.append("files", file);
        uploaded = (await request("/attachments", { method: "POST", body: form })).attachments;
      }
      if (current !== generation) return;
      let uploadedIndex = 0;
      const attachments = files.map((item) => item.id ? item : uploaded[uploadedIndex++]);
      const text = message.value.trim() || "暂存这些附件。";
      const exchange = makeExchange(text, files.map((file) => file.name));
      exchange.stagedAttachments = attachments;
      const body = {
        request_id: crypto.randomUUID(),
        message: text,
        attachment_ids: attachments.map((item) => item.id),
        attachment_content: attachments.length > 0 && attachmentContent.checked,
        web_search: webSearch.value,
        context: context.slice(-6),
      };
      if (previousTurn) body.previous_turn_id = previousTurn;
      pending = { body, exchange };
      storeInFlight(body.request_id);
      message.value = "";
      files = [];
      renderFiles();
    }
    const { body, exchange } = pending;
    renderWaiting(exchange, "正在处理你的指令…");
    feedback("notice", "");
    scrollToEnd();
    const receipt = checkedReceipt(await request("/turns", { method: "POST", body }));
    if (current !== generation) return;
    pending = null;
    storeInFlight(null);
    if (body.web_search === "on") webSearch.value = "auto";
    if (body.message) context.push({ role: "user", content: body.message.slice(0, 1000) });
    const answer = receipt.reply ?? receipt.summary;
    if (answer) context.push({ role: "assistant", content: answer.slice(0, 1000) });
    context = context.slice(-6);
    storeTurns([...recentTurns().filter((id) => id !== receipt.turn_id), receipt.turn_id]);
    renderReceipt(exchange, receipt);
    void poll(exchange, receipt);
  } catch (error) {
    if (current !== generation) return;
    if (pending) {
      if ([400, 403, 404, 413, 422].includes(error.status)) {
        renderWaiting(pending.exchange, "本次发送失败", "failed");
        files = pending.exchange.stagedAttachments.filter((item) => item.available !== false);
        if (files.length) pending.exchange.querySelector(".response").append(stagedCard([...files]));
        message.value = pending.body.message;
        pending = null;
        storeInFlight(null);
        renderFiles();
        feedback("notice", errorText(error, "请检查输入后再发送。"), true);
      } else {
        renderWaiting(pending.exchange, "暂未收到回执", "unknown");
        feedback("notice", errorText(error, "可重试同一次发送，并取回已有回执。"), true);
      }
    } else {
      feedback("notice", errorText(error, "附件暂存失败，请重试。"), true);
    }
  } finally {
    if (current === generation) {
      busy = false;
      updateControls();
      if (!pending) message.focus();
    }
  }
}

function updateEndpointField() {
  const custom = byId("provider").value === "custom";
  byId("endpoint-fields").hidden = !custom;
  const endpoint = byId("model-endpoint");
  endpoint.disabled = !custom;
  endpoint.required = custom;
}

function updateSettings() {
  const select = byId("provider");
  select.replaceChildren();
  for (const provider of providers) {
    const option = element("option", "", provider.label);
    option.value = provider.id;
    select.append(option);
  }
  if (model && providers.some((provider) => provider.id === model.provider)) select.value = model.provider;
  byId("model-endpoint").value = model?.endpoint ?? "";
  updateEndpointField();
  byId("model-name").value = model?.model ?? "";
  const key = byId("model-key");
  key.value = "";
  key.placeholder = model ? "填写新的 Key 以替换" : "";
  const searchKey = byId("search-key");
  searchKey.value = "";
  searchKey.placeholder = model?.has_search_key ? "已保存 · 可填写新 Key 替换" : "";
  searchKey.disabled = false;
  byId("remove-search-key").checked = false;
  byId("remove-search-key-label").hidden = !model?.has_search_key;
  byId("account").textContent = user?.login ?? "";
  byId("delete-model").hidden = !model;
  byId("save-model").disabled = settingsBusy || !providers.length;
  byId("settings-fields").hidden = !providers.length;
  if (!providers.length) feedback("settings-notice", "当前没有可用的模型提供方。");
}

function showSettings() {
  feedback("settings-notice", "");
  updateSettings();
  if (!settings.open) settings.showModal();
}

async function loadModel() {
  const data = await request("/model");
  model = data.model;
  providers = data.providers;
}

async function changeModel(method, body) {
  if (settingsBusy) return;
  const current = generation;
  settingsBusy = true;
  byId("save-model").disabled = true;
  byId("delete-model").disabled = true;
  feedback("settings-notice", "");
  try {
    const data = await request("/model", { method, body });
    if (current !== generation) return;
    model = method === "PUT" ? data?.model ?? {
      provider: body.provider, model: body.model, endpoint: body.endpoint,
      has_search_key: body.search_api_key === undefined ? model?.has_search_key : Boolean(body.search_api_key),
    } : null;
    byId("model-key").value = "";
    settings.close();
    feedback("notice", method === "PUT" ? "模型设置已保存。" : "已移除模型设置。");
    if (!pending) message.focus();
  } catch (error) {
    if (current === generation) feedback("settings-notice", errorText(error, "无法更新模型设置，请重试。"), true);
  } finally {
    settingsBusy = false;
    byId("save-model").disabled = !providers.length;
    byId("delete-model").disabled = false;
  }
}

async function restoreTurns() {
  const current = generation;
  const ids = recentTurns();
  const pendingId = inFlightRequest();
  const requests = ids.map((id) => receiptPath(id));
  if (pendingId) requests.push("/turns?request_id=" + encodeURIComponent(pendingId));
  const receipts = await Promise.allSettled(requests.map(async (path) => checkedReceipt(await request(path))));
  if (current !== generation) return;
  const found = [];
  for (const [index, result] of receipts.entries()) {
    if (result.status === "fulfilled") {
      if (index === ids.length) storeInFlight(null);
      if (found.includes(result.value.turn_id)) continue;
      found.push(result.value.turn_id);
      const exchange = makeExchange();
      renderReceipt(exchange, result.value);
      void poll(exchange, result.value);
    } else if (index === ids.length) {
      feedback("notice", "上一次发送暂未查到回执，可稍后刷新再查。", true);
    } else if (result.reason.status !== 404) {
      found.push(ids[index]);
      feedback("notice", "部分回执暂时无法读取。", true);
    }
  }
  storeTurns(found);
  scrollToEnd();
}

async function initialize() {
  const current = ++generation;
  byId("retry-session").hidden = true;
  byId("welcome-text").textContent = "正在检查登录状态…";
  try {
    const session = await request("/session");
    user = session.user;
    csrfToken = session.csrf_token;
    await Promise.all([loadModel(), restoreTurns()]);
    if (!user || current !== generation) return;
    byId("welcome").hidden = true;
    byId("chat").hidden = false;
    byId("workspace-controls").hidden = false;
    updateControls();
    scrollToEnd();
  } catch (error) {
    if (error.status === 401 || current !== generation) return;
    clearConversation();
    if (error.message === "ORDINARY_ACCOUNT_REQUIRED") {
      byId("welcome-text").textContent = "请使用普通账号登录聊天工作台。";
      byId("sign-in").hidden = false;
      return;
    }
    byId("welcome-text").textContent = "暂时无法连接工作台。";
    byId("retry-session").hidden = false;
  }
}

byId("new-chat").addEventListener("click", () => {
  clearConversation();
  storeTurns([]);
  storeInFlight(null);
  message.focus();
});
byId("open-settings").addEventListener("click", showSettings);
byId("close-settings").addEventListener("click", () => settings.close());
byId("provider").addEventListener("change", updateEndpointField);
byId("remove-search-key").addEventListener("change", (event) => {
  byId("search-key").disabled = event.target.checked;
});
settings.addEventListener("close", () => {
  byId("model-key").value = "";
  byId("search-key").value = "";
});
byId("model-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const body = {
    provider: byId("provider").value,
    model: byId("model-name").value.trim(),
    api_key: byId("model-key").value.trim(),
  };
  if (body.provider === "custom") body.endpoint = byId("model-endpoint").value.trim();
  const searchKey = byId("search-key").value.trim();
  if (byId("remove-search-key").checked) body.search_api_key = "";
  else if (searchKey) body.search_api_key = searchKey;
  void changeModel("PUT", body);
});
byId("delete-model").addEventListener("click", () => changeModel("DELETE"));
byId("sign-out").addEventListener("click", async () => {
  try {
    await request("/chat/logout", { method: "POST", absolute: true });
    showSignedOut();
  } catch (error) {
    feedback("settings-notice", errorText(error, "退出失败，请重试。"), true);
  }
});
byId("retry-session").addEventListener("click", initialize);
byId("add-file").addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", selectFiles);
const starterMessages = {
  repositories: "列出我的仓库。",
  attachment: "总结这份附件的主要内容。",
  search: "查找最新的 Gitea 发布说明，并列出来源。",
};
for (const control of document.querySelectorAll("[data-starter]")) {
  control.addEventListener("click", () => {
    if (busy || pending) return;
    const choice = control.dataset.starter;
    if (!message.value.trim()) message.value = starterMessages[choice];
    if (choice === "search") webSearch.value = "on";
    if (choice === "attachment" && !files.length) fileInput.click();
    message.focus();
    updateControls();
  });
}
byId("composer").addEventListener("submit", sendMessage);
message.addEventListener("input", updateControls);
message.addEventListener("compositionstart", () => { composing = true; });
message.addEventListener("compositionend", () => { composing = false; });
message.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing || composing || event.keyCode === 229) return;
  event.preventDefault();
  if (!event.repeat && !send.disabled) byId("composer").requestSubmit(send);
});
void initialize();
