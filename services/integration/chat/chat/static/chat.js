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
const stop = byId("stop-stream");
const webSearch = byId("web-search");
const attachmentContent = byId("attachment-content");
const agentMode = byId("agent-mode");
const modeDescriptions = {
  read_only: "可查询、读取和比较仓库。",
  workspace: "可写入所选工作区，执行前需确认。",
  full: "可在账号有写入权限的仓库中操作。在消息中写明所有者/仓库即可指定目标，执行前需确认。",
};
const modeNames = {
  read_only: "只读模式",
  workspace: "工作区读写",
  full: "完整权限",
};
const repositoryFileActions = new Set(["create_repository_file", "update_repository_file"]);
const labels = {
  processing: "处理中",
  needs_input: "需要补充",
  needs_confirmation: "等待确认",
  succeeded: "成功",
  partial: "部分成功",
  failed: "失败",
  unknown: "结果未知",
  stopped: "已停止",
  cancelled: "已取消",
  skipped: "已跳过",
  clarify: "需要补充",
  unavailable: "当前不可访问",
};
const actionLabels = {
  list_repositories: "可访问的仓库",
  search_public_repositories: "搜索 GitHub 公开仓库",
  repository_check_status: "提交检查状态",
  repository_diff_check: "变更文本静态检查",
  list_branches: "分支",
  list_commits: "近期提交",
  create_repository: "创建私有仓库",
  create_branch: "创建分支",
  create_repository_file: "在仓库创建文件",
  update_repository_file: "修改仓库文件",
  commit_files: "提交并推送文件",
  list_ci_workflows: "仓库工作流",
  run_workflow: "启动仓库工作流",
  create_pull_request: "创建合并请求",
  merge_pull_request: "检查合并门禁",
  update_repository_settings: "更新仓库资料",
  set_repository_collaborator: "修改仓库协作者权限",
  associate_attachments: "关联暂存附件",
  compare_versions: "版本比较",
  list_issues: "议题列表",
  get_issue: "读取议题",
  create_issue: "创建议题",
  comment_issue: "评论议题",
  update_issue: "更新议题",
  list_pull_requests: "合并请求列表",
  get_pull_request: "读取合并请求",
  comment_pull_request: "评论合并请求",
  review_pull_request: "评审合并请求",
  update_pull_request: "关闭或重开合并请求",
  list_releases: "发布列表",
  create_release: "创建发布",
  list_labels: "标签列表",
  fork_repository: "派生仓库",
  delete_repository: "删除仓库",
  read_api: "读取仓库接口",
  call_api: "调用仓库接口",
  star_repository: "加星标",
  unstar_repository: "取消星标",
  get_profile: "账号资料",
  list_ssh_keys: "SSH 密钥列表",
  create_ssh_key: "添加 SSH 密钥",
  delete_ssh_key: "删除 SSH 密钥",
  list_access_tokens: "访问令牌列表",
  delete_access_token: "删除访问令牌",
  list_notifications: "通知列表",
  mark_notifications_read: "标记通知已读",
  list_starred: "星标仓库",
  list_organizations: "组织列表",
  create_organization: "创建组织",
  update_profile: "更新账号资料",
  search_platform: "站内搜索",
  read_account_api: "读取账号接口",
  call_account_api: "调用账号接口",
};
const toolLabels = {
  web_search: "联网搜索",
  search_web: "联网搜索",
  web_fetch: "读取网页",
  read_web: "读取网页",
  read_attachment: "读取附件",
  attachment_read: "读取附件",
  inspect_repository: "查看仓库",
  read_repository: "读取仓库文件",
  draft_file: "生成文件草稿",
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
  model_discovery_unavailable: "此服务未返回可用模型列表。可手动填写模型名。",
  model_key_required: "请为当前模型服务填写 API Key。",
  model_key_rejected: "模型服务未接受此 API Key，请检查后重试。",
  model_settings_changed: "模型设置已在其他窗口更新。请刷新页面后重试。",
  stream_capacity_reached: "工作台正在处理其他消息，请稍后重试发送。",
  conversation_limit: "保存中的对话已达到上限。归档旧对话后可创建新的对话。",
  conversation_turn_limit: "这个对话已达到消息上限。请开始新对话。",
  conversation_archived: "这个对话已归档。恢复后可继续发送。",
  confirmation_mismatch: "待审批操作已变更，正在重新读取回执。",
  repository_access_revoked: "当前账号已无法访问这一项，正在重新读取回执。",
  balance_key_rejected: "供应商未接受已保存的 API Key。",
  balance_rate_limited: "供应商限制了查询频率，请稍后重试。",
  forbidden: "你目前没有权限执行此操作。",
  invalid_request: "请检查输入和附件。",
};

let user = null;
let csrfToken = "";
let model = null;
let providers = [];
let searchProviders = [];
let files = [];
let previousTurn = null;
let pending = null;
let activeStream = null;
let busy = false;
let settingsBusy = false;
let composing = false;
let generation = 0;
let conversation = null;
let conversations = [];
let conversationBusy = false;
let conversationListRequest = 0;
let archiveView = false;
let notificationOrder = false;
let workspaceId = null;
let workspaces = new Map();
let workspacePage = 0;
let workspaceHasMore = false;
let workspaceLoading = false;
let searchController = null;
let searchTimer;
let desktopModelController = null;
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

async function fetchChat(path, { method = "GET", body, absolute = false, signal, accept } = {}) {
  const headers = new Headers();
  if (method !== "GET") headers.set("X-CSRF-Token", csrfToken);
  if (accept) headers.set("Accept", accept);
  if (body !== undefined && !(body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(body);
  }
  const response = await fetch(absolute ? path : api + path, {
    method, headers, body, signal, cache: "no-store", credentials: "same-origin",
  });
  if (response.status === 401) showSignedOut();
  if (!response.ok) {
    const failure = await response.json().catch(() => null);
    throw new ApiError(response.status, failure?.error?.code);
  }
  return response;
}

async function request(path, options = {}) {
  const response = await fetchChat(path, options);
  return options.download ? response.blob() : response.json().catch(() => null);
}

async function streamTurn(body, signal, onEvent) {
  const response = await fetchChat("/turns/stream", { method: "POST", body, signal, accept: "text/event-stream" });
  if (response.headers.get("content-type")?.split(";", 1)[0] !== "text/event-stream" || !response.body) {
    throw new ApiError(502, "invalid_stream");
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let name = "message";
  let eventData = "";
  const maxFrame = 1024 * 1024;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let boundary;
      let remaining = 0;
      while ((boundary = buffer.indexOf("\n", remaining)) !== -1) {
        const line = buffer.slice(remaining, boundary).replace(/\r$/, "");
        remaining = boundary + 1;
        if (!line) {
          if (eventData) {
            const data = JSON.parse(eventData);
            if (name === "receipt") return checkedReceipt(data);
            if (name === "error") throw new ApiError(502, data?.code);
            onEvent(name, data);
          }
          name = "message";
          eventData = "";
        } else if (line.startsWith("event:")) {
          name = line.slice(6).replace(/^ /, "");
        } else if (line.startsWith("data:")) {
          eventData += line.slice(5).replace(/^ /, "") + "\n";
          if (eventData.length > maxFrame) throw new ApiError(502, "invalid_stream");
        }
      }
      buffer = buffer.slice(remaining);
      if (buffer.length > maxFrame) throw new ApiError(502, "invalid_stream");
    }
    throw new ApiError(502, "stream_interrupted");
  } finally {
    void reader.cancel().catch(() => {});
    reader.releaseLock();
  }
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

function setAgentMode(mode) {
  agentMode.value = Object.hasOwn(modeDescriptions, mode) ? mode : "read_only";
  byId("composer").dataset.agentMode = agentMode.value;
  byId("agent-mode-note").textContent = modeDescriptions[agentMode.value] +
    "任务需要时，账号可读的公开或私有仓库内容会发给所选模型。";
  byId("conversation-mode-label").textContent = modeNames[agentMode.value];
  updateAttachmentWriteNote();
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
    return sessionStorage.getItem(storageKey() + ":pending" + (conversation ? ":" + conversation.id : ""));
  } catch {
    return null;
  }
}

function storeInFlight(id) {
  try {
    const key = storageKey() + ":pending" + (conversation ? ":" + conversation.id : "");
    if (id) sessionStorage.setItem(key, id);
    else sessionStorage.removeItem(key);
  } catch {
    // Sending and retrying still work while the page stays open.
  }
}

function setView(view) {
  const desktop = view === "desktop";
  document.body.dataset.view = desktop ? "desktop" : "compact";
  const control = byId("view-switch");
  control.setAttribute("aria-pressed", String(desktop));
  control.textContent = desktop ? "简洁视图" : "桌面视图";
  control.title = desktop ? "切换到简洁工作台" : "切换到桌面工作台";
  showConversationRail(false);
  showDesktopOutline(false);
  renderConversations();
  if (desktop && user) {
    updateContextIndicator();
    void window.chatMetrics?.refresh();
  }
  try { localStorage.setItem("luojia-chat-view", document.body.dataset.view); } catch { /* Optional preference. */ }
}

function showConversationRail(open) {
  byId("workspace-layout").dataset.conversationsOpen = String(open);
  byId("conversation-toggle").setAttribute("aria-expanded", String(open));
}

function conversationPath(id) {
  return "/conversations/" + encodeURIComponent(id);
}

function selectedConversationId() {
  try { return localStorage.getItem(storageKey() + ":conversation"); } catch { return null; }
}

function selectConversation(entry) {
  conversation = entry;
  window.composerUI?.conversationChanged?.(entry?.id ?? null);
  if (entry) {
    if (entry.workspace) workspaces.set(entry.workspace.id, entry.workspace);
    workspaceId = entry.workspace_id ?? null;
    renderWorkspace();
  }
  if (user) {
    try {
      const key = storageKey() + ":conversation";
      if (entry) localStorage.setItem(key, entry.id);
      else localStorage.removeItem(key);
    } catch { /* The server still retains the conversation. */ }
  }
  byId("conversation-title").textContent = entry?.title || "新对话";
  byId("conversation-menu").hidden = !entry;
  byId("conversation-menu").open = false;
  byId("unread-conversation").textContent = entry?.unread ? "标为已读" : "标为未读";
  renderConversations();
}

function renderConversations() {
  const list = byId("conversation-list");
  const filter = byId("conversation-search").value.trim().toLocaleLowerCase();
  const desktop = document.body.dataset.view === "desktop";
  const items = conversations.filter((item) => desktop || item.title.toLocaleLowerCase().includes(filter));
  const recent = [...items].sort((left, right) => right.updated_at.localeCompare(left.updated_at));
  const unreadCount = items.filter((item) => item.unread).length;
  byId("desktop-notifications-toggle").setAttribute("aria-pressed", String(notificationOrder));
  byId("desktop-notifications-toggle").title = notificationOrder ? "按工作区分组" : "按通知与最近活动排序";
  byId("desktop-notifications-toggle").setAttribute("aria-label", byId("desktop-notifications-toggle").title);
  byId("desktop-notifications-count").textContent = unreadCount ? String(unreadCount) : "";
  const locked = busy || conversationBusy || Boolean(pending);
  function conversationRow(item) {
    const row = element("li");
    const control = archiveView
      ? button("", () => void unarchiveConversation(item.id), "conversation-card")
      : button("", () => void openConversation(item.id), "conversation-card");
    control.disabled = locked;
    control.title = archiveView ? `恢复「${item.title}」` : item.title;
    control.setAttribute("aria-current", String(!archiveView && conversation?.id === item.id));
    control.setAttribute("aria-label", archiveView ? control.title : item.unread ? `${item.title}（未读）` : item.title);
    control.dataset.unread = String(Boolean(item.unread));
    const indicator = element("span", "conversation-indicator");
    indicator.setAttribute("aria-hidden", "true");
    control.append(indicator, element("span", "conversation-card-label", item.title));
    if (desktop && item.updated_at) {
      const timestamp = element("time", "conversation-card-time", relativeTime(item.updated_at));
      timestamp.dateTime = item.updated_at;
      control.append(timestamp);
    }
    row.append(control);
    return row;
  }
  if (desktop && !archiveView && !notificationOrder) {
    const groups = new Map();
    for (const item of recent) {
      const id = item.workspace_id ?? null;
      if (!groups.has(id)) groups.set(id, []);
      groups.get(id).push(item);
    }
    list.replaceChildren(...Array.from(groups, ([id, entries]) => {
      const group = element("li", "conversation-group");
      const title = element("h3", "conversation-group-title", workspaceLabel(id));
      title.title = title.textContent;
      const children = element("ul", "conversation-group-list");
      children.append(...entries.map(conversationRow));
      group.append(title, children);
      return group;
    }));
  } else {
    list.replaceChildren(...(notificationOrder && desktop && !archiveView
      ? recent.sort((left, right) => Number(right.unread) - Number(left.unread)) : recent).map(conversationRow));
  }
  feedback("conversation-list-notice", items.length ? "" : filter ? "没有匹配的对话。" : archiveView ? "还没有归档的对话。" : "还没有保存的对话。");
}

function relativeTime(value) {
  const minutes = Math.floor((Date.now() - Date.parse(value)) / 60000);
  if (!Number.isFinite(minutes) || minutes <= 0) return "刚刚";
  if (minutes < 60) return `${minutes} 分钟`;
  if (minutes < 1440) return `${Math.floor(minutes / 60)} 小时`;
  return `${Math.floor(minutes / 1440)} 天`;
}

function updateConversationList(entry) {
  if (!archiveView) conversations = [entry, ...conversations.filter((item) => item.id !== entry.id)];
}

async function loadConversations() {
  const currentUser = user;
  const requestId = ++conversationListRequest;
  try {
    const data = await request(archiveView ? "/conversations?archived=1" : "/conversations");
    if (currentUser !== user || requestId !== conversationListRequest) return;
    conversations = Array.isArray(data?.conversations) ? data.conversations : [];
    for (const item of conversations) {
      if (item.workspace) workspaces.set(item.workspace.id, item.workspace);
    }
    const selected = !archiveView && conversations.find((item) => item.id === conversation?.id);
    if (selected && selected.title !== conversation.title) {
      selectConversation(selected);
      return;
    }
    renderConversations();
  } catch (error) {
    if (currentUser === user && requestId === conversationListRequest) {
      feedback("conversation-list-notice", errorText(error, "暂时无法读取对话记录。"), true);
    }
  }
}

function workspaceLabel(id) {
  if (id === null) return "无工作区";
  const repo = workspaces.get(id);
  return repo ? `${repo.owner}/${repo.name}` : "工作区暂不可用";
}

function renderWorkspace() {
  byId("desktop-project-label").textContent = workspaceId === null ? "选择工作区" : workspaceLabel(workspaceId);
  byId("desktop-project-toggle").title = byId("desktop-project-label").textContent;
}

function renderWorkspaceOptions() {
  const list = byId("desktop-project-list");
  const rows = [{ id: null }, ...workspaces.values()].map(({ id }) => {
    const row = element("li");
    const control = button(workspaceLabel(id), () => chooseWorkspace(id), "desktop-option");
    control.setAttribute("aria-current", String(id === workspaceId));
    row.append(control);
    return row;
  });
  if (workspaceHasMore) {
    const more = element("li");
    const control = button("加载更多仓库", () => void loadWorkspaces(), "desktop-option");
    control.disabled = workspaceLoading;
    more.append(control);
    rows.push(more);
  }
  list.replaceChildren(...rows);
}

async function loadWorkspaces() {
  if (!user || workspaceLoading || (workspacePage > 0 && !workspaceHasMore)) return;
  const account = user;
  const page = workspacePage + 1;
  workspaceLoading = true;
  renderWorkspaceOptions();
  feedback("desktop-project-status", "正在读取仓库…");
  try {
    const result = await request(`/workspaces?page=${page}`);
    if (user !== account) return;
    for (const repo of result.workspaces) workspaces.set(repo.id, repo);
    workspacePage = page;
    workspaceHasMore = result.has_more;
    renderWorkspace();
    renderConversations();
    feedback("desktop-project-status", workspaces.size ? "" : "你还没有可访问的仓库。");
  } catch (error) {
    if (user === account) feedback("desktop-project-status", errorText(error, "暂时无法读取仓库，重新打开可重试。"), true);
  } finally {
    if (user === account) {
      workspaceLoading = false;
      renderWorkspaceOptions();
    }
  }
}

function chooseWorkspace(id) {
  if (busy || pending || conversationBusy) return;
  byId("desktop-project-menu").open = false;
  if (workspaceId === id) return;
  if (conversation || thread.childElementCount) {
    const draft = message.value;
    const attachments = files;
    const share = attachmentContent.checked;
    newConversation();
    message.value = draft;
    files = attachments;
    attachmentContent.checked = share;
    renderFiles();
  }
  workspaceId = id;
  renderWorkspace();
  updateControls();
  message.focus();
}

function showDesktopOutline(open) {
  byId("workspace-layout").dataset.outlineOpen = String(open);
  byId("desktop-outline-toggle").setAttribute("aria-expanded", String(open));
}

function selectViewPane(name) {
  const pane = ["trajectory", "context", "gallery"].includes(name) ? name : "thread";
  viewPane = pane;
  for (const key of ["thread", "trajectory", "context", "gallery"]) {
    const tab = byId("tab-" + key);
    if (tab) tab.setAttribute("aria-selected", String(key === pane));
  }
  if (pane !== "thread") showDesktopOutline(false);
  const empty = !thread.childElementCount;
  for (const key of ["trajectory", "context", "gallery"]) byId("pane-" + key).hidden = pane !== key;
  thread.hidden = pane !== "thread" || empty;
  byId("empty-state").hidden = !(pane === "thread" && empty);
  byId("chat").dataset.pane = pane;
  if (pane === "trajectory") renderTrajectoryPane();
  if (pane === "context") void renderContextPane();
  if (pane === "gallery") renderGalleryPane();
}

function showDesktopSearch() {
  const dialog = byId("desktop-search-dialog");
  byId("desktop-search-input").value = "";
  dialog.showModal();
  updateDesktopSearch();
  byId("desktop-search-input").focus();
}

function renderDesktopSearch(items, query) {
  const list = byId("desktop-search-results");
  list.replaceChildren(...items.map((item) => {
    const row = element("li");
    const control = button("", () => void openSearchResult(item), "desktop-result");
    const title = element("strong", "", item.title);
    const meta = element("small", "", [
      item.workspace_id ? workspaceLabel(item.workspace_id) : null,
      item.archived ? "恢复归档并打开" : relativeTime(item.updated_at),
    ].filter(Boolean).join(" · "));
    control.append(title, meta);
    if (item.excerpt) control.append(element("span", "desktop-search-excerpt", item.excerpt));
    row.append(control);
    return row;
  }));
  feedback("desktop-search-status", query
    ? (items.length ? `${items.length} 条搜索结果` : "没有找到相关对话。")
    : (items.length ? "最近对话" : "还没有保存的对话。"));
}

function updateDesktopSearch() {
  searchController?.abort();
  clearTimeout(searchTimer);
  const query = byId("desktop-search-input").value.trim();
  if (!query) {
    const recent = [...conversations].sort((left, right) => right.updated_at.localeCompare(left.updated_at));
    renderDesktopSearch(recent.slice(0, 12), "");
    return;
  }
  const controller = new AbortController();
  searchController = controller;
  byId("desktop-search-results").replaceChildren();
  feedback("desktop-search-status", "正在搜索…");
  searchTimer = setTimeout(async () => {
    try {
      const result = await request(`/conversations/search?q=${encodeURIComponent(query)}`, { signal: controller.signal });
      if (!controller.signal.aborted) renderDesktopSearch(result.conversations, query);
    } catch (error) {
      if (!controller.signal.aborted) feedback("desktop-search-status", errorText(error, "暂时无法搜索对话。"), true);
    }
  }, 180);
}

async function openSearchResult(item) {
  if (busy || pending || conversationBusy) return;
  byId("desktop-search-dialog").close();
  if (item.archived) {
    if (!await unarchiveConversation(item.id)) return;
    if (archiveView) setArchiveView(false);
  }
  void openConversation(item.id, item.turn_id);
}

function setArchiveView(show) {
  archiveView = show;
  conversations = [];
  byId("archive-toggle").setAttribute("aria-pressed", String(show));
  byId("rail-scope-active").setAttribute("aria-pressed", String(!show));
  byId("conversation-search").value = "";
  byId("conversation-list").replaceChildren();
  feedback("conversation-list-notice", "正在读取对话…");
  if (user) void loadConversations();
}

async function unarchiveConversation(id) {
  if (busy || pending || conversationBusy) return;
  const current = generation;
  conversationBusy = true;
  updateControls();
  try {
    await request(conversationPath(id), { method: "PATCH", body: { archived: false } });
    if (current === generation) await loadConversations();
    return current === generation;
  } catch (error) {
    if (current === generation) feedback("conversation-list-notice", errorText(error, "对话恢复失败，请重试。"), true);
  } finally {
    conversationBusy = false;
    updateControls();
  }
}

function restoreConversation(detail) {
  updateConversationList(detail);
  selectConversation(detail);
  for (const { message: prompt, receipt, inherited } of detail.turns ?? []) {
    const exchange = makeExchange(prompt, receipt.attachments?.map((item) => item.name));
    exchange.inherited = inherited;
    renderReceipt(exchange, checkedReceipt(receipt));
  }
  const latest = thread.lastElementChild;
  if (latest?.receipt?.status === "processing" && !latest.inherited) void poll(latest, latest.receipt);
  scrollToEnd();
}

async function openConversation(id, focusTurn) {
  if (busy || pending || conversationBusy) return;
  const current = generation;
  conversationBusy = true;
  updateControls();
  try {
    const detail = await request(conversationPath(id));
    if (current !== generation) return;
    if (detail.unread && id !== conversation?.id) {
      try {
        await request(conversationPath(id), { method: "PATCH", body: { unread: false } });
        detail.unread = false;
      } catch { /* Keep the unread mark if the update did not succeed. */ }
      if (current !== generation) return;
    }
    if (detail.archived) {
      void loadConversations();
      feedback("notice", errorLabels.conversation_archived, true);
      return;
    }
    clearConversation();
    restoreConversation(detail);
    showConversationRail(false);
    const match = focusTurn && Array.from(thread.children).find((exchange) => exchange.turnId === focusTurn);
    if (match) {
      match.focus({ preventScroll: true });
      match.scrollIntoView({ block: "center" });
    } else message.focus();
  } catch (error) {
    if (current === generation) feedback("notice", errorText(error, "暂时无法打开此对话。"), true);
  } finally {
    conversationBusy = false;
    updateControls();
  }
}

async function patchConversation(changes, errorRegion = "notice") {
  if (!conversation || busy || pending || conversationBusy) return false;
  const current = generation;
  conversationBusy = true;
  updateControls();
  try {
    const detail = await request(conversationPath(conversation.id), { method: "PATCH", body: changes });
    if (current !== generation) return false;
    if (changes.archived) {
      conversations = conversations.filter((item) => item.id !== detail.id);
      newConversation();
      void loadConversations();
    } else {
      updateConversationList(detail);
      selectConversation(detail);
    }
    return true;
  } catch (error) {
    if (current === generation) feedback(errorRegion, errorText(error, "对话更新失败，请重试。"), true);
    return false;
  } finally {
    conversationBusy = false;
    updateControls();
  }
}

async function forkConversation(exchange, editing) {
  if (busy || pending || conversationBusy || !conversation || !exchange.receipt) return;
  const current = generation;
  conversationBusy = true;
  updateControls();
  try {
    const fork = await request("/conversations", {
      method: "POST", body: { fork_from: conversation.id, before_turn_id: exchange.receipt.turn_id },
    });
    if (current !== generation) return;
    const detail = await request(conversationPath(fork.id));
    if (current !== generation) return;
    clearConversation();
    restoreConversation(detail);
    message.value = exchange.prompt;
    feedback("notice", editing ? "已在新对话中载入这条消息。编辑后发送。" : "已在新对话中退回到这条消息。可修改后重新发送。");
    message.focus();
  } catch (error) {
    if (current === generation) feedback("notice", errorText(error, "暂时无法从这条消息创建新对话。"), true);
  } finally {
    conversationBusy = false;
    updateControls();
  }
}

function updateLayout() {
  const empty = !thread.childElementCount;
  const showThread = viewPane === "thread";
  byId("chat").dataset.empty = String(empty);
  byId("empty-state").hidden = !(showThread && empty);
  thread.hidden = !showThread || empty;
  updateTurnNavigation();
}

function updateTurnNavigation() {
  const list = byId("turn-navigation");
  const entries = [...thread.children];
  for (const [index, exchange] of entries.entries()) {
    if (!exchange.navigation) {
      exchange.tabIndex = -1;
      exchange.navigation = element("li");
      const control = button("", () => {
        exchange.focus({ preventScroll: true });
        exchange.scrollIntoView({ block: "nearest" });
      }, "turn-link");
      control.append(element("span", "turn-label"), element("span", "turn-status"));
      exchange.navigation.append(control);
    }
    const item = exchange.navigation;
    const control = item.firstElementChild;
    const prompt = exchange.querySelector(".user-message p")?.textContent;
    const title = prompt ? `我 · ${prompt}` : `AI · ${exchange.receipt?.summary || `回执 ${index + 1}`}`;
    control.title = title;
    control.firstElementChild.textContent = title;
    control.lastElementChild.textContent = `状态 · ${labels[exchange.dataset.status] ?? "处理中"}`;
    control.classList.toggle("latest", exchange === thread.lastElementChild);
    if (item.parentElement !== list) list.append(item);
  }
  if (!entries.length) list.replaceChildren();
  byId("rail-empty").hidden = Boolean(entries.length);
}

function updateActiveModel() {
  const control = byId("active-model");
  const label = model?.model || "配置模型";
  control.replaceChildren(element("span", "active-model-label", label));
  byId("desktop-model").textContent = label;
  if (model) {
    control.append(element("span", "active-model-provider", providers.find((item) => item.id === model.provider)?.label || model.provider));
  }
  updateContextIndicator();
}

function savedModelDestination(config) {
  const { provider, protocol, auth, endpoint } = config;
  return { provider, protocol, auth, ...(endpoint ? { endpoint } : {}) };
}

async function showDesktopModels() {
  if (!model) {
    showSettings();
    return;
  }
  const config = model;
  const dialog = byId("desktop-model-dialog");
  const list = byId("desktop-model-list");
  const controller = new AbortController();
  desktopModelController = controller;
  function render(models) {
    list.replaceChildren(...models.map((candidate) => {
      const row = element("li");
      const control = button(candidate.label || candidate.id, () => void selectDesktopModel(candidate), "desktop-result");
      control.setAttribute("aria-current", String(candidate.id === model?.model));
      row.append(control);
      return row;
    }));
  }
  render([{ id: config.model }]);
  feedback("desktop-model-status", "正在获取当前提供方的模型…");
  dialog.showModal();
  try {
    const data = await request("/models/discover", {
      method: "POST", body: savedModelDestination(config), signal: controller.signal,
    });
    if (controller.signal.aborted || model !== config) return;
    const models = data.models ?? [];
    if (!models.some((item) => item.id === config.model)) models.unshift({ id: config.model });
    render(models);
    feedback("desktop-model-status", "");
  } catch (error) {
    if (!controller.signal.aborted) feedback("desktop-model-status",
      errorText(error, "无法获取模型列表，可在连接设置中手动填写模型名。"), true);
  }
}

async function selectDesktopModel(candidate) {
  if (!model || settingsBusy || busy || pending) return;
  const account = user;
  const list = byId("desktop-model-list");
  settingsBusy = true;
  for (const control of list.querySelectorAll("button")) control.disabled = true;
  try {
    const payload = { ...savedModelDestination(model), model: candidate.id };
    if (candidate.context_window_tokens) payload.context_window_tokens = candidate.context_window_tokens;
    const result = await request("/model", { method: "PUT", body: payload });
    if (user !== account) return;
    model = result.model;
    updateActiveModel();
    byId("desktop-model-dialog").close();
    feedback("notice", "已切换模型。");
    message.focus();
  } catch (error) {
    if (user === account) feedback("desktop-model-status", errorText(error, "模型切换失败，请重试。"), true);
  } finally {
    settingsBusy = false;
    for (const control of list.querySelectorAll("button")) control.disabled = false;
  }
}

function updateContextIndicator() {
  if (document.body.dataset.view !== "desktop" || !user) return;
  const reported = [...thread.children].reverse().map((exchange) => exchange.receipt?.model_usage)
    .find((usage) => usage?.provider === model?.provider && usage?.model === model?.model);
  window.chatMetrics?.context({ message: message.value, context: modelContext(), model, reported });
}

const petPattern = /^data:image\/(?:gif|png|webp);base64,[A-Za-z0-9+/=]+$/u;
const maxPetBytes = 384 * 1024;

function renderPersonalPet(source) {
  const pet = byId("desktop-personal-pet");
  const valid = typeof source === "string" && source.length <= maxPetBytes * 4 / 3 + 32 && petPattern.test(source);
  if (valid) pet.src = source;
  else pet.removeAttribute("src");
  pet.hidden = !valid;
  byId("desktop-pet-remove").disabled = !valid;
}

function restorePersonalPet() {
  try { renderPersonalPet(localStorage.getItem(storageKey() + ":pet")); }
  catch { renderPersonalPet(null); }
}

async function loadPersonalPet() {
  const input = byId("desktop-pet-file");
  const file = input.files[0];
  if (!file) return;
  input.value = "";
  if (!user || file.size > maxPetBytes || !["image/gif", "image/png", "image/webp"].includes(file.type)) {
    feedback("desktop-pet-status", "请选择不超过 384 KiB 的 GIF、PNG 或 WebP 图片。", true);
    return;
  }
  const account = user;
  input.disabled = true;
  try {
    const reader = new FileReader();
    const source = await new Promise((resolve, reject) => {
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
    if (!petPattern.test(source)) throw new Error();
    const probe = new Image();
    probe.src = source;
    await probe.decode();
    if (!probe.naturalWidth || !probe.naturalHeight || probe.naturalWidth > 512 || probe.naturalHeight > 512) throw new Error();
    if (user !== account) return;
    renderPersonalPet(source);
    try {
      localStorage.setItem(storageKey() + ":pet", source);
      feedback("desktop-pet-status", "已显示本地宠物。文件只保存在此浏览器。");
    } catch {
      feedback("desktop-pet-status", "已显示本地宠物。本次关闭页面后需重新选择。");
    }
  } catch {
    if (user === account) feedback("desktop-pet-status", "图片无法读取，请选择尺寸不超过 512 × 512 的有效图片。", true);
  } finally {
    input.disabled = false;
  }
}

function updateControls() {
  const waiting = thread.lastElementChild?.dataset.status === "processing";
  const locked = busy || conversationBusy || Boolean(pending);
  message.readOnly = locked;
  byId("add-file").disabled = locked;
  webSearch.disabled = locked;
  attachmentContent.disabled = locked;
  agentMode.disabled = locked;
  byId("new-chat").disabled = locked;
  byId("rail-new-chat").disabled = locked;
  byId("desktop-new-chat").disabled = locked;
  for (const control of byId("conversation-list").querySelectorAll("button")) control.disabled = locked;
  for (const control of byId("conversation-menu").querySelectorAll("button")) control.disabled = locked;
  byId("archive-conversation").disabled = locked || waiting;
  byId("save-conversation-name").disabled = conversationBusy;
  for (const control of thread.querySelectorAll(".user-message-actions button")) control.disabled = locked || waiting;
  send.disabled = busy || conversationBusy || (!pending && (waiting || (!message.value.trim() && !files.length)));
  const sendLabel = pending && !busy ? "重试发送" : "发送消息";
  send.firstChild.nodeValue = pending && !busy ? "重试发送 " : "发送 ";
  send.setAttribute("aria-label", sendLabel);
  send.title = sendLabel;
  const live = stoppingTarget();
  byId("chat").dataset.generating = String(Boolean(live || busy && pending));
  byId("desktop-project-toggle").setAttribute("aria-disabled", String(locked));
  byId("desktop-add-project").disabled = locked;
  byId("desktop-model").disabled = locked;
  stop.hidden = !live;
  stop.disabled = Boolean(live?.stopRequested);
  stop.firstChild.nodeValue = live?.stopRequested ? "停止中 " : "停止 ";
  for (const remove of draftAttachments.querySelectorAll("button")) remove.disabled = locked;
  updateContextIndicator();
}

function clearConversation() {
  generation += 1;
  activeStream?.controller.abort();
  activeStream = null;
  pending = null;
  previousTurn = null;
  files = [];
  busy = false;
  composing = false;
  message.value = "";
  webSearch.value = "auto";
  attachmentContent.checked = true;
  byId("desktop-project-menu").open = false;
  thread.replaceChildren();
  window.composerUI?.conversationChanged?.(null);
  removedAttachments.clear();
  byId("thread-announcement").textContent = "";
  renderFiles();
  updateLayout();
  feedback("notice", "");
}

function showSignedOut() {
  if (settings.open) settings.close();
  if (byId("conversation-rename").open) byId("conversation-rename").close();
  for (const id of ["desktop-search-dialog", "desktop-model-dialog", "desktop-pet-dialog"]) {
    if (byId(id).open) byId(id).close();
  }
  user = null;
  csrfToken = "";
  model = null;
  providers = [];
  searchProviders = [];
  conversation = null;
  conversations = [];
  workspaceId = null;
  workspaces.clear();
  workspacePage = 0;
  workspaceHasMore = false;
  workspaceLoading = false;
  notificationOrder = false;
  setAgentMode("read_only");
  renderWorkspace();
  renderWorkspaceOptions();
  byId("desktop-search-results").replaceChildren();
  window.chatMetrics?.reset();
  byId("desktop-personal-pet").hidden = true;
  byId("desktop-personal-pet").removeAttribute("src");
  setArchiveView(false);
  conversationBusy = false;
  showConversationRail(false);
  clearConversation();
  byId("workspace-controls").hidden = true;
  byId("chat").hidden = true;
  byId("workspace-layout").hidden = true;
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

function updateAttachmentWriteNote() {
  byId("attachment-write-note").hidden = !files.length || agentMode.value === "read_only";
}

function renderFiles() {
  draftAttachments.replaceChildren();
  files.forEach((file, index) => {
    const image = Boolean(file.id) || Boolean(file.type && file.type.startsWith("image/"));
    const chip = element("li", image ? "cc-thumb" : "cc-thumb cc-thumb-file");
    const source = window.composerUI?.previewFor?.(file);
    if (image && source) {
      const picture = element("img");
      picture.alt = file.name || "附件预览";
      picture.src = source;
      chip.append(picture);
    } else if (image) {
      window.composerUI?.rememberPreview?.(file);
      chip.append(element("span", "field-note", "正在读取预览…"));
    } else {
      chip.append(element("strong", "", file.name || "附件"),
        element("span", "", humanSize(file.size) + (file.id ? " · 已暂存" : "")));
    }
    const remove = button("×", () => {
      files.splice(index, 1);
      renderFiles();
      byId("add-file").focus();
    }, "cc-thumb-remove");
    remove.setAttribute("aria-label", "移除 " + (file.name || "这个附件"));
    chip.append(remove);
    draftAttachments.append(chip);
  });
  draftAttachments.hidden = !files.length;
  byId("attachment-content-label").hidden = !files.length;
  updateAttachmentWriteNote();
  updateControls();
}

window.chatAttachments = { redraw: () => renderFiles() };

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
  exchange.prompt = text;
  if (text || names?.length) {
    const bubble = element("div", "user-message");
    bubble.setAttribute("aria-label", "你的消息");
    if (text) bubble.append(element("p", "", text));
    if (names?.length) bubble.append(element("p", "message-files", "附件 · " + names.join("、")));
    if (conversation && text) {
      const actions = element("div", "user-message-actions");
      const edit = button("编辑并分支", () => void forkConversation(exchange, true));
      edit.dataset.branchAction = "edit";
      const retract = button("撤回到新对话", () => void forkConversation(exchange, false));
      retract.dataset.branchAction = "retract";
      actions.append(edit, retract);
      bubble.append(actions);
    }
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

function appendInlineMarkdown(node, text) {
  const tokens = /`([^`\n]+)`|\*\*([^*\n]+)\*\*|\[([^\]\n]+)\]\((https?:\/\/[^)\s]+)\)/gu;
  let cursor = 0;
  for (const match of text.matchAll(tokens)) {
    const [raw, code, strong, label, url] = match;
    node.append(text.slice(cursor, match.index));
    if (code) node.append(element("code", "", code));
    else if (strong) node.append(element("strong", "", strong));
    else {
      let safeUrl;
      try { safeUrl = new URL(url); } catch { /* Display a malformed link as text. */ }
      if (safeUrl && !safeUrl.username && !safeUrl.password && ["http:", "https:"].includes(safeUrl.protocol)) {
        const link = element("a", "", label);
        link.href = safeUrl.href;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        node.append(link);
      } else node.append(raw);
    }
    cursor = match.index + raw.length;
  }
  node.append(text.slice(cursor));
}

function modelReply(text) {
  const reply = element("div", "model-reply");
  if (window.LuoJiaMarkdown?.renderInto) {
    try {
      window.LuoJiaMarkdown.renderInto(reply, text);
      return reply;
    } catch {
      /* 渲染器异常时退回下面的简单解析，正文不能丢。 */
    }
  }
  const lines = text.replace(/\r\n?/g, "\n").split("\n");
  let block = null;
  let list = null;
  let paragraph = null;
  for (const line of lines) {
    const fence = /^\s*```([\w.+-]*)\s*$/.exec(line);
    if (block) {
      if (fence && !fence[1]) block = null;
      else block.append(line + "\n");
      continue;
    }
    const heading = /^\s*(#{1,6})\s+(.+)$/.exec(line);
    const item = /^\s*([-+*]|\d+\.)\s+(.+)$/.exec(line);
    if (!item) list = null;
    if (fence || heading || item || !line.trim()) paragraph = null;
    if (fence) {
      const pre = element("pre", "reply-code");
      block = element("code");
      pre.append(block);
      reply.append(pre);
    } else if (heading) {
      const title = element(`h${Math.min(6, heading[1].length + 2)}`);
      appendInlineMarkdown(title, heading[2]);
      reply.append(title);
    } else if (item) {
      const tag = /^\d/.test(item[1]) ? "OL" : "UL";
      if (list?.tagName !== tag) {
        list = element(tag);
        reply.append(list);
      }
      const entry = element("li");
      appendInlineMarkdown(entry, item[2]);
      list.append(entry);
    } else if (line.trim()) {
      if (!paragraph) {
        paragraph = element("p");
        reply.append(paragraph);
      } else paragraph.append("\n");
      appendInlineMarkdown(paragraph, line);
    }
  }
  return reply;
}

function isFollowingThread() {
  return thread.scrollHeight - thread.scrollTop - thread.clientHeight < 100;
}

function modelContext() {
  const context = [];
  for (const exchange of thread.children) {
    if (!exchange.receipt || ["processing", "stopped"].includes(exchange.dataset.status)) continue;
    if (exchange.prompt) context.push({ role: "user", content: Array.from(exchange.prompt).slice(0, 1000).join("") });
    const hasSharedContent = exchange.receipt.tools?.some((tool) =>
      tool.status === "succeeded" && ["read_attachment", "read_repository"].includes(tool.type));
    if (hasSharedContent) continue;
    const answer = exchange.receipt.reply ?? exchange.receipt.summary;
    if (answer) context.push({ role: "assistant", content: Array.from(answer).slice(0, 1000).join("") });
  }
  const digest = window.composerUI?.compaction?.digest;
  const recent = context.slice(-6);
  return digest ? [{ role: "assistant", content: String(digest).slice(0, 1000) }, ...recent] : recent;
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
  const tools = Array.isArray(receipt?.tools) ? receipt.tools : [];
  return [...(receipt?.attachments ?? []),
    ...(receipt?.actions ?? []).flatMap((action) => action.attachments ?? []),
    ...tools.flatMap((tool) => tool?.artifact ? [tool.artifact] : [])];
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

function repositoryHref(repo, suffix) {
  const parts = [repo?.owner, repo?.name];
  if (!parts.every((part) => typeof part === "string" && /^[A-Za-z0-9_.-]+$/.test(part))) return null;
  return `/${encodeURIComponent(parts[0])}/${encodeURIComponent(parts[1])}${suffix}`;
}

function repositoryLink(repo, suffix, text, fallback) {
  const href = repositoryHref(repo, suffix);
  if (!href) return element("span", "", fallback ?? text);
  const link = element("a", "", text);
  link.href = href;
  return link;
}

function issueRow(issue, repo) {
  const row = element("span");
  row.append(repositoryLink(repo, `/issues/${issue.number}`, `#${issue.number} ${issue.title}`,
    `#${issue.number} ${issue.title}`), ` · ${issue.state === "closed" ? "已关闭" : "打开"}`);
  if (issue.labels?.length) row.append(" · ", issue.labels.join("、"));
  if (issue.comments) row.append(` · ${issue.comments} 条评论`);
  return row;
}

function issueDetail(issue, repo) {
  const wrap = element("div");
  wrap.append(issueRow(issue, repo));
  if (issue.body) wrap.append(element("p", "action-summary", issue.body));
  return wrap;
}

function pullRequestRow(pull, repo) {
  const row = element("span");
  const state = pull.state === "closed" ? (pull.merged ? "已合并" : "已关闭") : "打开";
  row.append(repositoryLink(repo, `/pulls/${pull.number}`, `#${pull.number} ${pull.title}`,
    `#${pull.number} ${pull.title}`), ` · ${state} · ${pull.head} → ${pull.base}`);
  if (pull.draft) row.append(" · 草稿");
  return row;
}

function releaseRow(release, repo) {
  const row = element("span");
  const tag = typeof release.tag === "string" ? release.tag : "";
  row.append(/^[A-Za-z0-9_.-]+$/.test(tag)
    ? repositoryLink(repo, `/releases/tag/${encodeURIComponent(tag)}`, tag, tag)
    : element("code", "", tag));
  if (release.name && release.name !== release.tag) row.append(` · ${release.name}`);
  if (release.draft) row.append(" · 草稿");
  if (release.prerelease) row.append(" · 预发布");
  return row;
}

function reviewRow(review) {
  const states = { APPROVED: "批准", REQUEST_CHANGES: "请求修改", COMMENT: "评论", PENDING: "待定" };
  const row = element("span");
  row.append(element("b", "", review.author ?? "未知"), ` · ${Object.hasOwn(states, review.state) ? states[review.state] : review.state}`);
  if (review.body) row.append(` · ${review.body}`);
  return row;
}

function apiDetail(api) {
  const details = element("details");
  details.append(element("summary", "", `接口返回 · ${api.method} ${api.path}`));
  const block = element("pre", "diff-block", typeof api.detail === "string" ? api.detail : "");
  block.tabIndex = 0;
  block.setAttribute("aria-label", "接口返回");
  details.append(block);
  return details;
}

function sshKeyRow(key) {
  const row = element("span");
  row.append(element("b", "", key.title ?? "未命名"));
  if (key.fingerprint) row.append(` · ${key.fingerprint}`);
  if (key.created_at) row.append(` · ${String(key.created_at).slice(0, 10)}`);
  return row;
}

function tokenRow(token) {
  const row = element("span");
  row.append(element("b", "", token.name ?? "未命名"), ` · #${token.id}`);
  if (token.scopes?.length) row.append(` · ${token.scopes.join("、")}`);
  return row;
}

function notificationRow(item) {
  const row = element("span");
  row.append(item.unread ? "未读 · " : "已读 · ", item.title || "无标题");
  if (item.repository) row.append(` · ${item.repository}`);
  return row;
}

function organizationRow(org) {
  const row = element("span");
  row.append(element("b", "", org.name ?? ""));
  if (org.full_name) row.append(` · ${org.full_name}`);
  if (org.description) row.append(` · ${org.description}`);
  return row;
}

function profileRow(profile) {
  const parts = [profile.login, profile.full_name, profile.email, profile.website, profile.location]
    .filter((value) => typeof value === "string" && value);
  return element("p", "", parts.join(" · ") || "（资料为空）");
}

function userRow(user) {
  const row = element("span");
  row.append(element("b", "", user.login ?? ""));
  if (user.full_name) row.append(` · ${user.full_name}`);
  return row;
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
  if (action.type === "search_public_repositories") {
    appendPublicRepositories(fields, action);
  } else if (action.repositories?.length) {
    fields.append(dataList(action.repositories, repositoryName));
  }
  if (action.issues?.length) fields.append(dataList(action.issues, (issue) => issueRow(issue, action.repository)));
  if (action.issue) fields.append(issueDetail(action.issue, action.repository));
  if (action.pull_requests?.length) {
    fields.append(dataList(action.pull_requests, (pull) => pullRequestRow(pull, action.repository)));
  }
  if (action.releases?.length) {
    fields.append(dataList(action.releases, (item) => releaseRow(item, action.repository)));
  }
  if (action.release) fields.append(releaseRow(action.release, action.repository));
  if (action.labels?.length) {
    fields.append(element("p", "", action.labels.map((label) => label.name ?? label).join("、")));
  }
  if (action.reviews?.length) fields.append(dataList(action.reviews, reviewRow));
  if (action.comment) {
    fields.append(element("p", "", `${action.comment.author ?? "我"}：${action.comment.body}`));
  }
  if (action.fork) fields.append(versionLine("派生到", `${action.fork.owner}/${action.fork.name}`));
  if (action.target) fields.append(element("p", "", `已删除 ${action.target}`));
  if (action.ssh_keys?.length) fields.append(dataList(action.ssh_keys, sshKeyRow));
  if (action.ssh_key) fields.append(sshKeyRow(action.ssh_key));
  if (action.access_tokens?.length) fields.append(dataList(action.access_tokens, tokenRow));
  if (action.access_token) fields.append(tokenRow(action.access_token));
  if (action.notifications?.length) fields.append(dataList(action.notifications, notificationRow));
  if (action.organizations?.length) fields.append(dataList(action.organizations, organizationRow));
  if (action.organization) fields.append(organizationRow(action.organization));
  if (action.profile) fields.append(profileRow(action.profile));
  if (action.users?.length) fields.append(dataList(action.users, userRow));
  if (action.api?.detail) fields.append(apiDetail(action.api));
  if (action.branch) fields.append(versionLine("分支", action.branch));
  if (action.path) fields.append(versionLine("文件路径", action.path));
  if (action.commit_sha) fields.append(versionLine("提交 ID", action.commit_sha));
  if (action.pull_request) {
    const pull = action.pull_request;
    fields.append(versionLine(`合并请求 #${pull.number}`, `${pull.head} → ${pull.base}`));
    if (pull.title) fields.append(element("p", "", `${pull.title} · ${pull.state === "closed" ? (pull.merged ? "已合并" : "已关闭") : "打开"}`));
    if (action.repository && Number.isSafeInteger(pull.number) && pull.number > 0) {
      const url = `/${encodeURIComponent(action.repository.owner)}/${encodeURIComponent(action.repository.name)}/pulls/${pull.number}`;
      const link = element("a", "", "查看合并请求");
      link.href = url;
      fields.append(link);
    }
  }
  if (action.workflows?.length) {
    fields.append(dataList(action.workflows, (workflow) => versionLine(workflow.id, workflow.name)));
  }
  if (action.workflow) fields.append(versionLine("工作流", action.workflow));
  if (action.run_id) fields.append(versionLine("运行编号", action.run_id));
  if (typeof action.workflow_url === "string" && /^\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+\/actions(?:\/runs\/\d+)?$/.test(action.workflow_url)) {
    const link = element("a", "", action.run_id ? "查看运行状态和日志" : "查看仓库工作流");
    link.href = action.workflow_url;
    fields.append(link);
  }
  if (action.collaborator) {
    const state = permissionLabel(action.effective_permission);
    fields.append(element("p", "", `协作者 ${action.collaborator} · 当前权限 ${state}`));
  }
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
  if (repositoryFileActions.has(action.type) && ["succeeded", "partial"].includes(action.status)) {
    const url = repositoryFileUrl(action);
    if (url) {
      const link = element("a", "", "查看已提交文件");
      link.href = url;
      controls.append(link);
    }
  }
  card.append(controls);
  if (comparison) {
    const diff = diffControls(receiptPath(receipt.turn_id), index, action.repository.name);
    controls.append(diff.download);
    card.append(diff.details);
  }
  return card;
}

function repositoryFileUrl(action) {
  const repo = action.repository;
  if (![repo?.owner, repo?.name].every((name) => typeof name === "string" && /^[A-Za-z0-9_.-]+$/.test(name) &&
      name !== "." && name !== "..") || typeof action.commit_sha !== "string" ||
      !/^(?:[a-f0-9]{40}|[a-f0-9]{64})$/i.test(action.commit_sha) || typeof action.path !== "string") return null;
  const parts = action.path.split("/");
  if (parts.some((part) => !part || part === "." || part === "..")) return null;
  return `/${encodeURIComponent(repo.owner)}/${encodeURIComponent(repo.name)}/src/commit/${action.commit_sha}/${parts.map(encodeURIComponent).join("/")}`;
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

function publicRepositoryRow(repo) {
  const row = sourceRow({ title: repo.full_name, url: repo.url, snippet: repo.description });
  const updated = new Date(repo.updated_at);
  const fields = [
    typeof repo.stars === "number" && `${repo.stars.toLocaleString("zh-CN")} 星标`,
    repo.language,
    repo.default_branch && `默认分支 ${repo.default_branch}`,
    repo.updated_at && !Number.isNaN(updated.valueOf()) && `更新于 ${updated.toISOString().slice(0, 10)}`,
  ].filter(Boolean);
  if (fields.length) row.append(element("p", "public-repo-meta", fields.join(" · ")));
  return row;
}

function appendPublicRepositories(fields, result) {
  const repos = result.repositories ?? [];
  if (repos.length) {
    const list = element("ul", "sources");
    list.append(...repos.map(publicRepositoryRow));
    fields.append(list);
  }
  if (result.total_count > repos.length) {
    fields.append(element("p", "public-search-notice", `显示 ${repos.length} 项，共匹配 ${result.total_count} 项。`));
  }
  if (result.incomplete_results && !result.summary?.includes("部分结果")) {
    fields.append(element("p", "public-search-notice", "搜索返回的结果可能不完整。"));
  }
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
  const fields = element("div", "action-details");
  if (tool.repository) fields.append(element("p", "", repositoryName(tool.repository)));
  if (tool.type === "repository_check_status" && tool.result) {
    const states = { pending: "等待中", success: "通过", error: "错误", failure: "失败",
      warning: "警告", skipped: "已跳过", unreported: "尚无报告", unknown: "结果不完整" };
    const statusLabel = (value) => Object.hasOwn(states, value) ? states[value] : value;
    fields.append(versionLine("提交 ID", tool.result.commit), versionLine("汇总状态", statusLabel(tool.result.state)));
    if (tool.result.checks?.length) {
      fields.append(dataList(tool.result.checks, (check) => versionLine(check.context, statusLabel(check.state))));
    }
  }
  if (tool.type === "repository_diff_check" && tool.result?.findings?.length) {
    const codes = { trailing_whitespace: "行尾空白", space_before_tab: "缩进中的空格后接制表符",
      conflict_marker: "冲突标记" };
    fields.append(dataList(tool.result.findings, (finding) => versionLine(
      `${finding.path}:${finding.line}`, Object.hasOwn(codes, finding.code) ? codes[finding.code] : finding.code)));
  }
  if (tool.type === "search_public_repositories") {
    appendPublicRepositories(fields, tool);
  } else if (Array.isArray(tool.sources)) {
    const sources = element("ul", "sources");
    for (const source of tool.sources) {
      if (source && typeof source === "object") sources.append(sourceRow(source));
    }
    if (sources.childElementCount) fields.append(sources);
  }
  if (fields.childElementCount) card.append(fields);
  if (tool.artifact?.id) card.append(dataList([tool.artifact], attachmentLine));
  const resultText = () => [title + " · " + status.textContent, tool.summary,
    tool.artifact && `${tool.artifact.name} · ${humanSize(tool.artifact.size)}`,
    copyDetails(fields)].filter(Boolean).join("\n");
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
  exchange.live = null;
  const reply = exchange.querySelector(".response");
  const row = element("div", "response-heading");
  row.append(element("h2", "", summary), statusTag(status));
  reply.replaceChildren(row);
  updateTurnNavigation();
  if (exchange === thread.lastElementChild && !byId("chat").hidden) {
    const text = labels[status] + "。" + summary;
    const announcement = byId("thread-announcement");
    if (announcement.textContent !== text) announcement.textContent = text;
  }
}

function showStreamEvent(exchange, name, data) {
  if (name === "status") {
    if (typeof data?.turn_id !== "string") return;
    exchange.turnId = data.turn_id;
    if (exchange.stopRequested) void sendStop(exchange);
    return;
  }
  if (name !== "delta" && name !== "tool") return;
  const wasFollowing = isFollowingThread();
  if (!exchange.live) {
    const contents = element("div", "stream-output");
    const tools = element("div", "stream-tools");
    tools.hidden = true;
    exchange.live = { contents, tools, currentText: null };
    exchange.querySelector(".response").append(contents);
  }
  const live = exchange.live;
  if (name === "delta" && typeof data?.text === "string") {
    if (!live.currentText) {
      const paragraph = element("p", "stream-text");
      live.currentText = document.createTextNode("");
      paragraph.append(live.currentText);
      live.contents.append(paragraph);
    }
    live.currentText.appendData(data.text);
  }
  if (name === "tool" && typeof data?.type === "string") {
    if (!live.tools.isConnected) live.contents.append(live.tools);
    const label = toolLabels[data.type] ?? actionLabels[data.type] ?? "工具调用";
    const state = data.status ? labels[data.status] ?? data.status : "处理中";
    live.tools.hidden = false;
    live.tools.append(element("span", "stream-tool", `${label} · ${state}`));
    live.currentText = null;
  }
  if (wasFollowing) scrollToEnd();
}

function renderReceipt(exchange, receipt) {
  window.composerUI?.pet?.(receipt.status === "failed" ? "error"
    : receipt.status === "needs_confirmation" ? "notification"
    : receipt.status === "processing" ? "thinking" : "happy");
  exchange.receipt = receipt;
  exchange.turnId = receipt.turn_id;
  for (const item of receiptAttachments(receipt)) {
    if (removedAttachments.has(item.id)) item.available = false;
  }
  const wasFollowing = isFollowingThread();
  const live = exchange.live;
  const stoppedPreview = !receipt.reply && (receipt.status === "stopped" || (exchange.stopRequested && ["partial", "unknown"].includes(receipt.status)));
  renderWaiting(exchange, receipt.summary, receipt.status);
  const reply = exchange.querySelector(".response");
  if (receipt.reply && receipt.reply !== receipt.summary) {
    reply.append(modelReply(receipt.reply));
  }
  if (live && (receipt.status === "processing" || (stoppedPreview && live.contents.querySelector(".stream-text")))) {
    if (stoppedPreview && !live.contents.querySelector(".stream-hint")) {
      live.contents.prepend(element("p", "stream-hint", "停止前已显示的内容"));
    }
    reply.append(live.contents);
    exchange.live = live;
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
  if (["approve", "deny"].includes(receipt.approval?.decision)) {
    const type = receipt.approval.type;
    const title = Object.hasOwn(actionLabels, type) ? actionLabels[type] : type;
    const state = receipt.approval.decision === "approve" ? "已批准" : "已拒绝";
    reply.append(element("p", "action-details", `${state} ${title}`));
  }
  if (receipt.next_step) {
    const next = element("div", "next-step");
    const needsFileTarget = receipt.agent_mode === "full" && receipt.actions.some((action) =>
      action.code === "REPOSITORY_REFERENCE_REQUIRED" && repositoryFileActions.has(action.type));
    const detail = needsFileTarget ? "请在指令中写明所有者/仓库和目标路径，再发一次。" : receipt.next_step.message;
    if (detail && detail !== receipt.summary) next.append(element("p", "", detail));
    if (receipt.next_step.type === "confirm_create") {
      const name = receipt.next_step.name;
      next.append(button("确认创建 " + name, () => confirmTurn(exchange, receipt, { name }, next), "primary"));
    }
    if (receipt.next_step.type === "approve_action") {
      renderApproval(next, exchange, receipt);
    }
    const needsWriteMode = receipt.next_step.type === "agent_permission" && receipt.agent_mode === "read_only" &&
      receipt.actions.some((action) => repositoryFileActions.has(action.type) || action.type === "run_workflow");
    if (needsWriteMode && workspaceId !== null) next.append(writeModeButton("workspace", exchange, receipt));
    if (needsWriteMode || receipt.actions.some((action) =>
      action.code === "WORKSPACE_WRITE_REQUIRED" && repositoryFileActions.has(action.type))) {
      next.append(writeModeButton("full", exchange, receipt));
    }
    if (next.childElementCount) reply.append(next);
  }
  const links = element("div", "action-links");
  if (receipt.status === "processing") {
    links.append(button("查看处理状态", () => refreshReceipt(exchange, receipt.turn_id)));
  }
  if (receipt.reply) links.append(button("复制回复", () => copy(receipt.reply, "回复")));
  links.append(button("复制完整回执 JSON", () => copy(JSON.stringify(receipt, null, 2), "完整回执 JSON")));
  reply.append(links);
  updateCostLine(exchange);
  if (exchange === thread.lastElementChild) previousTurn = receipt.turn_id;
  if (wasFollowing) scrollToEnd();
  updateControls();
}

function writeModeButton(mode, exchange, receipt) {
  return button(mode === "full" ? "切换到完整权限" : "切换到工作区读写", () => {
    if (agentMode.disabled) return;
    agentMode.value = mode;
    agentMode.dispatchEvent(new Event("change"));
    if (!message.value.trim() && !files.length) {
      message.value = exchange.querySelector(".user-message p")?.textContent ?? "";
      files = (receipt.attachments ?? exchange.stagedAttachments ?? [])
        .filter((item) => item.available !== false && !removedAttachments.has(item.id));
      if (files.length) attachmentContent.checked = false;
      renderFiles();
    }
    message.focus();
  });
}

const approvalLabels = {
  owner: "所有者", name: "名称", private: "私有仓库", initialize: "初始化仓库",
  branch: "分支", target_branch: "目标分支", source_branch: "来源分支",
  base_branch: "原有分支", file: "文件", opens_pull_request: "创建合并请求", steps: "操作步骤",
  workflow: "工作流文件", inputs: "工作流参数",
  base: "目标分支", head: "来源分支", ref: "引用",
  base_sha: "起始提交 ID", expected_head: "预期分支提交 ID", number: "合并请求编号",
  path: "文件路径", paths: "文件路径", files: "文件", attachment_ids: "附件 ID", previous_sha: "原文件对象 ID",
  before: "变更前", after: "变更后", diff: "差异",
  title: "标题", body: "内容", description: "描述",
  message: "提交说明", commit_message: "提交说明", commit: "提交", sha: "提交 ID",
  visibility: "可见性", role: "角色", permission: "权限", user: "账号", settings: "设置",
  state: "目标状态", labels: "标签", event: "评审结论", tag: "标签名",
  method: "请求方法", query: "查询参数", target_number: "议题或合并请求编号",
  id: "编号", key: "公钥", kind: "类型", all: "包含已读", full_name: "全名",
  location: "所在地", website: "网址",
};
const approvalEvents = { approve: "批准", request_changes: "请求修改", comment: "评论" };

function permissionLabel(permission) {
  const permissions = { none: "无", read: "读取", write: "写入", remove: "移除", admin: "管理", owner: "所有者" };
  return Object.hasOwn(permissions, permission) ? permissions[permission] : permission;
}

function appendApprovalFile(description, file) {
  if (!file || typeof file.path !== "string") return false;
  const attachment = file.attachment;
  const binary = attachment ?? file.binary;
  const isText = typeof file.content === "string";
  if (!isText && (!binary || typeof binary !== "object")) return false;

  description.append(versionLine("目标路径", file.path));
  if (isText) {
    const preview = element("pre", "approval-value", file.content);
    preview.tabIndex = 0;
    preview.setAttribute("aria-label", "拟提交的文件内容");
    description.append(file.content === "" ? element("p", "", "空文件") : preview);
  } else {
    if (typeof attachment?.name === "string") {
      description.append(versionLine("源附件", attachment.name));
    } else {
      description.append(element("p", "", "二进制内容"));
    }
    if (Number.isSafeInteger(binary.size) && binary.size >= 0) {
      description.append(versionLine("大小", `${binary.size.toLocaleString()} 字节`));
    }
    if (typeof binary.sha256 === "string" && /^[a-f0-9]{64}$/i.test(binary.sha256)) {
      description.append(versionLine("SHA-256", binary.sha256));
    }
    const patch = file.byte_patch;
    if (patch && [patch.offset, patch.remove, patch.insert].every((size) => Number.isSafeInteger(size) && size >= 0)) {
      description.append(versionLine("字节修改", `偏移 ${patch.offset}，移除 ${patch.remove} 字节，写入 ${patch.insert} 字节`));
    }
  }
  return true;
}

function renderApproval(card, exchange, receipt) {
  const { approval_id: id, action } = receipt.next_step;
  card.classList.add("approval-card");
  if (!action || typeof action.type !== "string" || typeof id !== "string" || !id) {
    card.append(element("p", "", "无法读取待审批操作，请刷新回执。"));
    return;
  }
  const title = Object.hasOwn(actionLabels, action.type) ? actionLabels[action.type] : action.type;
  card.prepend(element("h3", "", title));
  if (action.summary && ![title, receipt.summary, receipt.next_step.message].includes(action.summary)) {
    card.append(element("p", "", action.summary));
  }
  if (action.repository) {
    const repo = typeof action.repository === "string" ? action.repository : repositoryName(action.repository);
    card.append(element("p", "", "目标仓库 " + repo));
  }
  const fields = element("dl", "approval-fields");
  for (const [key, value] of Object.entries(action.details ?? {})) {
    const row = element("div");
    const caption = key === "path" && action.type.endsWith("_api") ? "接口路径" :
      Object.hasOwn(approvalLabels, key) ? approvalLabels[key] : key;
    const description = element("dd");
    if (key === "file" && appendApprovalFile(description, value)) {
      row.append(element("dt", "", caption), description);
      fields.append(row);
      continue;
    }
    const structured = value !== null && typeof value === "object";
    const multiline = typeof value === "string" &&
      (value.includes("\n") || ["before", "after", "diff"].includes(key));
    if (structured || multiline) {
      const contents = typeof value === "object" ? JSON.stringify(value, null, 2) : value;
      const preview = element("pre", "approval-value", contents || "（空）");
      preview.tabIndex = 0;
      preview.setAttribute("aria-label", caption);
      description.append(preview);
    } else {
      description.textContent = value === null ? "—" : typeof value === "boolean" ? (value ? "是" : "否") :
        key === "permission" ? permissionLabel(value) :
        key === "state" ? (value === "closed" ? "关闭" : "打开") :
        key === "event" ? (approvalEvents[value] ?? String(value)) : String(value);
    }
    row.append(element("dt", "", caption), description);
    fields.append(row);
  }
  if (fields.childElementCount) card.append(fields);
  if (receipt.status !== "needs_confirmation") return;
  const buttons = element("div", "approval-actions");
  buttons.append(
    button("批准执行", () => confirmTurn(exchange, receipt, { approval_id: id, decision: "approve" }, buttons), "primary"),
    button("拒绝", () => confirmTurn(exchange, receipt, { approval_id: id, decision: "deny" }, buttons)),
  );
  card.append(buttons);
}

function stoppingTarget() {
  if (activeStream) return activeStream.exchange;
  const latest = thread.lastElementChild;
  return latest?.dataset.status === "processing" && latest.turnId && !latest.inherited ? latest : null;
}

async function sendStop(exchange) {
  if (!exchange.turnId || exchange.stopPending) return;
  const current = generation;
  exchange.stopPending = true;
  try {
    const receipt = checkedReceipt(await request(receiptPath(exchange.turnId) + "/stop", { method: "POST" }));
    if (current === generation && !activeStream && receipt.status !== "processing") renderReceipt(exchange, receipt);
  } catch (error) {
    if (current !== generation) return;
    exchange.stopRequested = false;
    feedback("notice", errorText(error, "没有收到停止确认，请重试或查看处理状态。"), true);
  } finally {
    exchange.stopPending = false;
    if (current === generation) updateControls();
  }
}

async function recoverReceipt(exchange, requestId) {
  const path = exchange.turnId ? receiptPath(exchange.turnId) : "/turns?request_id=" + encodeURIComponent(requestId);
  try { return checkedReceipt(await request(path)); } catch { return null; }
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
  if (exchange.polling) return;
  const current = generation;
  exchange.polling = true;
  try {
    for (let count = 0; receipt?.status === "processing" && count < 30; count += 1) {
      await new Promise((resolve) => setTimeout(resolve, 1500));
      if (current !== generation || exchange.dataset.status !== "processing") return;
      receipt = await refreshReceipt(exchange, receipt.turn_id) ?? receipt;
    }
  } finally {
    exchange.polling = false;
  }
}

async function confirmTurn(exchange, receipt, body, controls) {
  if (busy || pending || conversationBusy || exchange.receipt !== receipt) return;
  const current = generation;
  const buttons = controls.querySelectorAll("button");
  for (const control of buttons) control.disabled = true;
  busy = true;
  updateControls();
  feedback("notice", "");
  try {
    const updated = checkedReceipt(await request(receiptPath(receipt.turn_id) + "/confirm", {
      method: "POST", body,
    }));
    if (current === generation) {
      renderReceipt(exchange, updated);
      void poll(exchange, updated);
    }
  } catch (error) {
    if (current === generation) {
      feedback("notice", errorText(error, "暂未收到确认结果，可重新确认或刷新后查看。"), true);
      if (["CONFIRMATION_MISMATCH", "REPOSITORY_ACCESS_REVOKED"].includes(error.message)) {
        void refreshReceipt(exchange, receipt.turn_id);
      }
    }
  } finally {
    if (current === generation) {
      busy = false;
      for (const control of buttons) control.disabled = false;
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
      const text = message.value.trim() || "暂存这些附件。";
      if (!conversation && !thread.childElementCount) {
        let entry;
        try {
          entry = await request("/conversations", { method: "POST", body: workspaceId === null ? {} : { workspace_id: workspaceId } });
        } catch (error) {
          if (current === generation) feedback("notice", errorText(error, "暂时无法创建对话。你的草稿仍然保留。"), true);
          return;
        }
        if (current !== generation) return;
        updateConversationList(entry);
        selectConversation(entry);
      }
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
      const exchange = makeExchange(text, files.map((file) => file.name));
      exchange.stagedAttachments = attachments;
      const body = {
        request_id: crypto.randomUUID(),
        message: text,
        attachment_ids: attachments.map((item) => item.id),
        attachment_content: attachments.length > 0 && attachmentContent.checked,
        agent_mode: agentMode.value,
        web_search: webSearch.value,
        context: modelContext(),
        effort: window.composerUI?.effort ?? null,
        plan: window.composerUI?.plan === true,
      };
      if (conversation) body.conversation_id = conversation.id;
      if (previousTurn) body.previous_turn_id = previousTurn;
      pending = { body, exchange };
      storeInFlight(body.request_id);
      message.value = "";
      files = [];
      renderFiles();
    }
    const { body, exchange } = pending;
    window.composerUI?.pet("thinking");
    renderWaiting(exchange, "正在处理你的指令…");
    feedback("notice", "");
    scrollToEnd();
    const stream = { controller: new AbortController(), exchange };
    activeStream = stream;
    updateControls();
    let receipt;
    try {
      receipt = await streamTurn(body, stream.controller.signal, (name, data) => {
        if (current === generation) showStreamEvent(exchange, name, data);
      });
    } catch (error) {
      if (current !== generation) return;
      const mayHaveStarted = exchange.turnId || !error.status || error.status >= 500;
      if (mayHaveStarted) receipt = await recoverReceipt(exchange, body.request_id);
      if (!receipt) throw error;
    } finally {
      if (activeStream === stream) activeStream = null;
    }
    if (current !== generation) return;
    pending = null;
    storeInFlight(null);
    if (body.web_search === "on") webSearch.value = "auto";
    if (conversation) void loadConversations();
    else storeTurns([...recentTurns().filter((id) => id !== receipt.turn_id), receipt.turn_id]);
    renderReceipt(exchange, receipt);
    if (document.body.dataset.view === "desktop") void window.chatMetrics?.refresh({ force: true });
    if (receipt.status === "processing" && exchange.stopRequested) void sendStop(exchange);
    void poll(exchange, receipt);
  } catch (error) {
    if (current !== generation) return;
    if (pending) {
      if ([400, 403, 404, 413, 422].includes(error.status) ||
          ["conversation_archived", "conversation_turn_limit"].includes(error.message.toLowerCase())) {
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

const protocolNames = {
  chat_completions: "OpenAI Chat Completions",
  responses: "OpenAI Responses",
  messages: "Anthropic Messages",
  gemini: "Google Gemini",
};
const requestOptionNames = {
  chat_completions: ["temperature", "top_p", "frequency_penalty", "presence_penalty", "seed", "stop"],
  responses: ["temperature", "top_p", "verbosity"],
  messages: ["temperature", "top_p", "top_k", "stop_sequences"],
  gemini: ["temperature", "topP", "topK", "stopSequences"],
};
const jsonFields = [
  "provider", "model", "endpoint", "protocol", "auth", "search_provider",
  "search_model", "reasoning_effort", "max_output_tokens", "context_window_tokens", "request_options",
];
const nativeSearchEndpoints = {
  openai: "https://api.openai.com/v1",
  anthropic: "https://api.anthropic.com/v1",
  deepseek: "https://api.deepseek.com",
};
let settingsTab = "connection";
let discoveryRequest = 0;
let discoveryTimer;
let selectedProvider = "";
let selectedSearchProvider = "";
let requestOptions = {};
let requestOptionsDestination;

function option(value, label) {
  const node = element("option", "", label);
  node.value = value;
  return node;
}

function selection(id, rows) {
  byId(id).replaceChildren(...rows.map((row) => option(row.id, row.label)));
}

function selectedSpec() {
  return providers.find((item) => item.id === byId("provider").value) ?? {};
}

function canonicalEndpoint(value, protocol) {
  if (!value) return "";
  try {
    const url = new URL(value);
    if (url.protocol !== "https:" || url.port || url.username || url.password || url.search || url.hash) return value;
    const path = url.pathname.replace(/\/+$/, "");
    const host = url.hostname.replace(/\.$/, "");
    if (protocol === "gemini") return `https://${host}${path.replace(/\/models$/, "") || "/v1beta"}`;
    const suffix = { chat_completions: "/chat/completions", responses: "/responses", messages: "/messages" }[protocol];
    if (!suffix || path.endsWith(suffix)) return `https://${host}${path}`;
    const base = path || (["api.openai.com", "api.anthropic.com"].includes(host) ? "/v1" : "");
    return `https://${host}${base}${suffix}`;
  } catch {
    return value;
  }
}

function destination(values = {}) {
  const spec = providers.find((item) => item.id === values.provider) ?? {};
  const protocol = values.protocol || spec.protocol || "chat_completions";
  return [
    values.provider,
    canonicalEndpoint(values.endpoint || spec.url, protocol),
    protocol,
    values.auth || spec.auth || "default",
  ].join("\n");
}

function destinationPayload() {
  const spec = selectedSpec();
  const values = { provider: byId("provider").value };
  if (!byId("model-endpoint").disabled) values.endpoint = byId("model-endpoint").value.trim();
  const protocol = byId("model-protocol");
  const auth = byId("model-auth");
  if (!protocol.disabled && protocol.value !== (spec.protocol ?? "chat_completions")) values.protocol = protocol.value;
  if (!auth.disabled && auth.value !== (spec.auth ?? "default")) values.auth = auth.value;
  return values;
}

function canUseSavedKey() {
  return Boolean(model?.has_key !== false && model && destination(model) === destination(destinationPayload()));
}

function toggleField(groupId, inputId, visible, required = false) {
  const field = byId(inputId);
  byId(groupId).hidden = !visible;
  field.disabled = !visible;
  field.required = visible && required;
}

function setKeyLink(id, href) {
  const link = byId(id);
  let url;
  try {
    url = new URL(href);
    if (url.protocol !== "https:" || url.username || url.password) url = null;
  } catch {
    url = null;
  }
  link.hidden = !url;
  if (url) link.href = url.href;
  else link.removeAttribute("href");
}

function renderProviderCatalog() {
  const query = byId("provider-filter").value.trim().toLowerCase();
  const groups = new Map();
  for (const spec of providers) {
    const terms = [spec.id, spec.label, spec.url, spec.group, protocolNames[spec.protocol]].join(" ").toLowerCase();
    if (query && !terms.includes(query)) continue;
    const group = spec.group || "服务提供方";
    if (!groups.has(group)) groups.set(group, []);
    groups.get(group).push(spec);
  }
  const catalog = byId("provider-catalog");
  catalog.replaceChildren();
  for (const [name, items] of groups) {
    const group = element("section", "provider-group");
    group.append(element("h4", "provider-group-label", name));
    for (const spec of items) {
      const control = button(spec.label, () => {
        byId("provider").value = spec.id;
        updateProvider();
        for (const candidate of catalog.querySelectorAll("button")) {
          if (candidate.getAttribute("aria-pressed") === "true") candidate.focus();
        }
      }, "provider-choice");
      control.setAttribute("aria-pressed", String(spec.id === byId("provider").value));
      group.append(control);
    }
    catalog.append(group);
  }
  const matches = byId("provider-match");
  matches.hidden = !query;
  matches.textContent = groups.size ? [...groups.values()].flat().length + " 个提供方" : "未找到匹配的提供方。";
}

function updateSearch() {
  const enabled = searchProviders.length > 0;
  const selector = byId("search-provider");
  const spec = searchProviders.find((item) => item.id === selector.value) ?? {};
  const prior = model?.search_provider ?? "auto";
  const sameSearch = !enabled || selector.value === prior;
  if (selectedSearchProvider !== selector.value) {
    byId("search-key").value = "";
    byId("search-model").value = sameSearch ? model?.search_model ?? "" : "";
    byId("remove-search-key").checked = false;
  }
  selectedSearchProvider = selector.value;
  toggleField("search-provider-fields", "search-provider", enabled);
  const native = spec.id === "openai" || spec.id === "anthropic";
  toggleField("search-model-fields", "search-model", enabled && native);
  byId("search-model").placeholder = spec.model || spec.default_model || "服务默认";
  const visible = !enabled || Boolean(spec.id && !["off", "none", "disabled", "auto"].includes(spec.id));
  const searchKey = byId("search-key");
  const label = byId("search-key-label");
  const shownKey = visible && spec.requires_key !== false;
  const saved = Boolean(sameSearch && model?.has_search_key);
  const modelSpec = selectedSpec();
  const canReuse = Boolean(spec.can_reuse?.includes(modelSpec.id) && modelSpec.url?.replace(/\/$/, "") === nativeSearchEndpoints[spec.id]);
  const nativeSearch = searchProviders.find((item) => item.can_reuse?.includes(modelSpec.id) &&
    modelSpec.url?.replace(/\/$/, "") === nativeSearchEndpoints[item.id]);
  const remove = byId("remove-search-key");
  const canRemove = saved && (visible || selector.value === "auto");
  byId("remove-search-key-label").hidden = !canRemove;
  if (!canRemove) remove.checked = false;
  searchKey.hidden = !shownKey;
  searchKey.disabled = !shownKey || remove.checked;
  searchKey.placeholder = saved && !remove.checked ? "已保存，可以替换" : "";
  label.hidden = !shownKey;
  label.textContent = !enabled ? "DeepSeek 搜索 Key（选填）" : (spec.label || "搜索服务") + " API Key";
  byId("search-key-note").textContent = !enabled
    ? "联网功能使用现有的搜索服务配置。"
    : selector.value === "auto"
      ? nativeSearch ? `自动使用 ${nativeSearch.label} 和当前模型的 API Key。` : "当前模型未绑定原生搜索。可在这里独立配置搜索服务。"
      : !visible
        ? "当前关闭网页搜索。本轮搜索请求也不会发给外部搜索服务。"
        : canReuse
          ? "可使用当前官方模型的 API Key，也可填写此搜索服务的独立 Key。查询会发给所选搜索服务。"
          : "查询会发给所选搜索服务。启用搜索时需要该服务发放的 API Key。";
  setKeyLink("search-key-link", shownKey && spec.key_url);
  updateSettingsActions();
}

function updateModelKey() {
  const key = byId("model-key");
  key.required = !canUseSavedKey();
  key.placeholder = canUseSavedKey() ? "已保存，可以替换" : "";
}

function refreshDiscoveryState({ auto = false } = {}) {
  clearTimeout(discoveryTimer);
  discoveryRequest += 1;
  byId("discovered-models").replaceChildren();
  byId("model-list").replaceChildren();
  byId("model-list").hidden = true;
  byId("model-list-label").hidden = true;
  byId("discover-models").disabled = !providers.length;
  feedback("discovery-note", "");
  if (auto && settings.open && settingsTab === "connection") {
    discoveryTimer = setTimeout(() => discoverModels(true), 450);
  }
}

function updateProvider({ preserveFields = false } = {}) {
  const spec = selectedSpec();
  const sameProvider = Boolean(model && spec.id === model.provider);
  if (selectedProvider !== spec.id && !preserveFields) {
    byId("model-name").value = sameProvider ? model.model : "";
    byId("model-key").value = "";
    byId("model-endpoint").value = sameProvider ? model.endpoint ?? "" : "";
    byId("model-protocol").value = (sameProvider ? model.protocol : null) ?? spec.protocol ?? "chat_completions";
    byId("model-auth").value = (sameProvider ? model.auth : null) ?? spec.auth ?? "default";
    byId("reasoning-effort").value = sameProvider ? model.reasoning_effort ?? "default" : "default";
    byId("max-output-tokens").value = sameProvider ? model.max_output_tokens ?? "" : "";
    byId("context-window-tokens").value = sameProvider ? model.context_window_tokens ?? "" : "";
    byId("settings-advanced").open = Boolean(sameProvider && (model.max_output_tokens || model.reasoning_effort && model.reasoning_effort !== "default"));
  }
  selectedProvider = spec.id;
  const editable = spec.id === "custom" || Boolean(spec.needs_endpoint);
  toggleField("endpoint-fields", "model-endpoint", editable, true);
  toggleField("protocol-fields", "model-protocol", editable);
  const auth = byId("model-auth");
  auth.disabled = !editable;
  const protocol = editable ? byId("model-protocol").value : spec.protocol;
  const azureKey = auth.querySelector('[value="azure_api_key"]');
  azureKey.disabled = !["chat_completions", "responses"].includes(protocol);
  if (azureKey.disabled && auth.value === azureKey.value) auth.value = "default";
  const protocolNote = byId("provider-protocol");
  protocolNote.textContent = [protocolNames[protocol], spec.url].filter(Boolean).join(" · ");
  protocolNote.hidden = !protocolNote.textContent;
  byId("model-name").placeholder = spec.default_model ?? "从列表选择或输入模型 ID";
  toggleField("reasoning-fields", "reasoning-effort", protocol === "responses");
  setKeyLink("model-key-link", spec.key_url);
  updateModelKey();
  renderProviderCatalog();
  updateSearch();
  refreshDiscoveryState({ auto: true });
}

async function discoverModels(automatic = false) {
  clearTimeout(discoveryTimer);
  const payload = destinationPayload();
  const key = byId("model-key");
  const endpoint = byId("model-endpoint");
  if (automatic && !endpoint.disabled && key.value.trim()) return;
  if (!payload.provider || (!endpoint.disabled && (!endpoint.value.trim() || !endpoint.validity.valid)) ||
      (key.value.trim().length < 8 && (!canUseSavedKey() || key.value.trim()))) {
    if (!automatic) feedback("discovery-note", "请填写模型服务地址和 API Key 后再获取模型。", true);
    return;
  }
  if (key.value.trim()) payload.api_key = key.value.trim();
  const current = ++discoveryRequest;
  const accountGeneration = generation;
  const discover = byId("discover-models");
  discover.disabled = true;
  feedback("discovery-note", "正在获取模型列表…");
  try {
    const data = await request("/models/discover", { method: "POST", body: payload });
    if (current !== discoveryRequest || accountGeneration !== generation || !settings.open) return;
    const models = (data?.models ?? []).filter((entry) => typeof entry?.id === "string" && entry.id);
    const modelList = byId("model-list");
    modelList.replaceChildren(option("", "选择已发现的模型"), ...models.map((item) => {
      const entry = option(item.id, item.label || item.id);
      if (item.context_window_tokens) entry.dataset.contextWindow = item.context_window_tokens;
      return entry;
    }));
    byId("discovered-models").replaceChildren(...models.map((item) => option(item.id, item.label || item.id)));
    const currentModel = byId("model-name");
    modelList.value = models.some((item) => item.id === currentModel.value) ? currentModel.value : "";
    modelList.hidden = !models.length;
    byId("model-list-label").hidden = !models.length;
    feedback("discovery-note", models.length ? `已获取 ${models.length} 个模型。也可手动输入模型 ID。` : "未发现模型。仍可手动输入模型 ID。");
  } catch (error) {
    if (current === discoveryRequest && accountGeneration === generation) {
      feedback("discovery-note", errorText(error, "暂时无法获取模型列表。仍可手动输入模型 ID。"), true);
    }
  } finally {
    if (current === discoveryRequest) discover.disabled = !providers.length;
  }
}

function modelFormPayload(includeKeys = false) {
  const payload = { ...destinationPayload(), model: byId("model-name").value.trim() };
  const target = destination(payload);
  const savedOptions = model && destination(model) === target ? model.request_options ?? {} : {};
  const options = target === requestOptionsDestination ? requestOptions : savedOptions;
  if (Object.keys(options).length || Object.keys(savedOptions).length) payload.request_options = options;
  const reasoning = byId("reasoning-effort");
  if (!reasoning.disabled && (reasoning.value !== "default" || model?.reasoning_effort && model.reasoning_effort !== "default")) {
    payload.reasoning_effort = reasoning.value;
  }
  const output = byId("max-output-tokens");
  if (output.value || model?.max_output_tokens != null) payload.max_output_tokens = output.value ? Number(output.value) : null;
  const capacity = byId("context-window-tokens").value;
  if (capacity || model?.context_window_tokens != null) payload.context_window_tokens = capacity ? Number(capacity) : null;
  if (!byId("search-provider").disabled) payload.search_provider = byId("search-provider").value;
  const searchModel = byId("search-model");
  if (!searchModel.disabled && (searchModel.value.trim() || model?.search_model && payload.search_provider === model.search_provider)) {
    payload.search_model = searchModel.value.trim();
  }
  if (includeKeys) {
    const key = byId("model-key").value.trim();
    const search = byId("search-key");
    if (key) payload.api_key = key;
    if (byId("remove-search-key").checked) payload.search_api_key = "";
    else if (!search.disabled && search.value.trim()) payload.search_api_key = search.value.trim();
  }
  return payload;
}

function loadedJSON() {
  let data;
  try {
    data = JSON.parse(byId("model-json").value);
  } catch {
    throw new Error("请检查 JSON 格式，例如双引号、逗号和括号。");
  }
  if (!data || Array.isArray(data) || typeof data !== "object") throw new Error("请填写一个 JSON 对象。");
  for (const [name, value] of Object.entries(data)) {
    if (![...jsonFields, "api_key", "search_api_key"].includes(name)) throw new Error("配置中包含未知字段。");
    if (name === "request_options") {
      if (!value || Array.isArray(value) || typeof value !== "object") throw new Error("request_options 应为 JSON 对象。");
      continue;
    }
    if (name === "max_output_tokens") {
      if (value !== null && (!Number.isSafeInteger(value) || value < 256 || value > 8192)) {
        throw new Error("输出 Token 上限应为 256 至 8192 的整数或 null。");
      }
    } else if (name === "context_window_tokens") {
      if (value !== null && (!Number.isSafeInteger(value) || value < 256 || value > 20_000_000)) {
        throw new Error("上下文窗口应为 256 至 20000000 的整数或 null。");
      }
    } else if (typeof value !== "string") throw new Error("模型、URL、API Key 等字段必须是字符串。");
  }
  const spec = providers.find((item) => item.id === data.provider);
  if (!spec) throw new Error("请填写列表中的提供方 ID。");
  if (data.protocol && !Object.hasOwn(protocolNames, data.protocol)) throw new Error("API 协议不受支持。");
  if (data.auth && !["default", "bearer", "azure_api_key"].includes(data.auth)) throw new Error("认证方式不受支持。");
  const editable = spec.id === "custom" || spec.needs_endpoint;
  const protocol = data.protocol || spec.protocol || "chat_completions";
  const auth = data.auth || spec.auth || "default";
  const allowedOptions = requestOptionNames[protocol] ?? [];
  if (Object.keys(data.request_options ?? {}).some((name) => !allowedOptions.includes(name))) {
    throw new Error("当前协议的生成参数可用字段为 " + allowedOptions.join("、") + "。");
  }
  if (auth === "azure_api_key" && !["chat_completions", "responses"].includes(protocol)) {
    throw new Error("该 API 协议不支持 Azure API Key 认证。");
  }
  if (!editable && (data.endpoint || data.protocol && data.protocol !== spec.protocol || data.auth && data.auth !== spec.auth)) {
    throw new Error("该预设使用固定地址、协议和认证方式。使用自定义 API 可修改这些字段。");
  }
  if (data.search_provider && !searchProviders.some((item) => item.id === data.search_provider)) {
    throw new Error("搜索服务不受支持。");
  }
  if (data.reasoning_effort && !["default", "low", "medium", "high"].includes(data.reasoning_effort)) {
    throw new Error("推理强度不受支持。");
  }
  if (data.reasoning_effort && data.reasoning_effort !== "default" && protocol !== "responses") {
    throw new Error("推理强度适用于 OpenAI Responses 协议。");
  }
  if (data.search_model && !["openai", "anthropic"].includes(data.search_provider)) {
    throw new Error("仅 OpenAI 或 Anthropic 搜索服务可指定搜索模型。");
  }
  if (data.search_api_key && searchProviders.length && (!data.search_provider || data.search_provider === "auto")) {
    throw new Error("填写搜索 API Key 时请选择对应搜索服务。");
  }
  return data;
}

function applyJSON() {
  try {
    const data = loadedJSON();
    const priorModelKey = byId("model-key").value;
    const priorSearchKey = byId("search-key").value;
    const priorRemoval = byId("remove-search-key").checked;
    const priorDestination = destination(destinationPayload());
    const priorSearch = byId("search-provider").value;
    const spec = providers.find((item) => item.id === data.provider);
    byId("provider").value = data.provider;
    byId("model-name").value = data.model ?? "";
    byId("model-endpoint").value = data.endpoint ?? "";
    byId("model-protocol").value = data.protocol || spec.protocol || "chat_completions";
    byId("model-auth").value = data.auth || spec.auth || "default";
    byId("reasoning-effort").value = data.reasoning_effort || "default";
    byId("max-output-tokens").value = data.max_output_tokens ?? "";
    byId("context-window-tokens").value = data.context_window_tokens ?? "";
    byId("settings-advanced").open = Boolean(data.max_output_tokens || data.context_window_tokens ||
      data.reasoning_effort && data.reasoning_effort !== "default");
    if (searchProviders.length) byId("search-provider").value = data.search_provider || "auto";
    updateProvider({ preserveFields: true });
    requestOptions = data.request_options ?? {};
    requestOptionsDestination = destination(destinationPayload());
    byId("model-key").value = data.api_key ?? (destination(destinationPayload()) === priorDestination ? priorModelKey : "");
    if (!byId("search-model").disabled) byId("search-model").value = data.search_model ?? "";
    if (!byId("search-key").hidden) {
      byId("search-key").value = data.search_api_key ?? (byId("search-provider").value === priorSearch ? priorSearchKey : "");
    }
    if (!byId("remove-search-key-label").hidden) {
      byId("remove-search-key").checked = data.search_api_key === "" ||
        (data.search_api_key === undefined && byId("search-provider").value === priorSearch && priorRemoval);
    }
    updateSearch();
    byId("model-json").value = "";
    setSettingsTab("connection");
    feedback("settings-notice", "JSON 已应用到表单。检查后保存。");
    return true;
  } catch (error) {
    feedback("settings-notice", error.message, true);
    return false;
  }
}

async function refreshUsage() {
  const button = byId("refresh-usage");
  if (button.disabled) return;
  const current = generation;
  button.disabled = true;
  byId("usage-table").hidden = true;
  feedback("usage-notice", "正在查询用量…");
  try {
    const data = await request("/usage");
    if (current !== generation) return;
    byId("usage-description").textContent = `近 ${data.days ?? 30} 天在本工作台发起的模型调用。Token 合计采用提供方回传的数值，账单与余额请在提供方平台查看。`;
    const rows = byId("usage-rows");
    rows.replaceChildren();
    const format = new Intl.NumberFormat(document.documentElement.lang);
    for (const item of data?.rows ?? []) {
      const row = element("tr");
      const provider = providers.find((spec) => spec.id === item.provider)?.label || item.provider;
      const heading = element("th", null, [provider, item.model].filter(Boolean).join(" / "));
      heading.scope = "row";
      row.append(heading);
      for (const value of [item.calls, item.input_tokens, item.output_tokens, item.reported_calls]) {
        row.append(element("td", null, Number.isFinite(value) ? format.format(value) : "—"));
      }
      rows.append(row);
    }
    byId("usage-table").hidden = !rows.childElementCount;
    feedback("usage-notice", rows.childElementCount ? "" : "这个时间范围内还没有用量记录。");
  } catch (error) {
    if (current === generation) feedback("usage-notice", errorText(error, "暂时无法查询聊天用量。"), true);
  } finally {
    button.disabled = false;
  }
}

function providerBalanceLabel() {
  return { deepseek: "DeepSeek", openrouter: "OpenRouter" }[model?.provider_balance];
}

function resetProviderUsage() {
  const label = providerBalanceLabel();
  byId("refresh-provider-usage").hidden = !label;
  byId("provider-usage-note").textContent = label
    ? `使用已保存的模型 Key 向 ${label} 查询余额或额度。`
    : "当前模型未提供供应商余额查询。可在提供方平台查看账单和余额。";
  byId("provider-usage-rows").hidden = true;
  byId("provider-usage-rows").replaceChildren();
  feedback("provider-usage-notice", "");
}

async function refreshProviderUsage() {
  const control = byId("refresh-provider-usage");
  if (!providerBalanceLabel() || control.disabled) return;
  const current = generation;
  const config = model;
  control.disabled = true;
  byId("provider-usage-rows").hidden = true;
  feedback("provider-usage-notice", "正在查询供应商额度…");
  try {
    const data = await request("/usage/provider");
    if (current !== generation || config !== model || !settings.open) return;
    const rows = byId("provider-usage-rows");
    rows.replaceChildren();
    for (const item of data?.rows ?? []) {
      rows.append(element("dt", null, item.label), element("dd", null, [item.value, item.unit].filter((value) => value !== null && value !== undefined && value !== "").join(" ")));
    }
    rows.hidden = !rows.childElementCount;
    feedback("provider-usage-notice", rows.childElementCount ? "" : "供应商未返回可显示的额度。");
  } catch (error) {
    if (current === generation && config === model && settings.open) {
      feedback("provider-usage-notice", errorText(error, "暂时无法查询供应商额度。"), true);
    }
  } finally {
    control.disabled = false;
  }
}

function updateSettingsActions() {
  byId("save-model").hidden = settingsTab === "usage";
  byId("save-model").disabled = settingsBusy || !providers.length;
  byId("delete-model").hidden = !model || settingsTab !== "connection";
}

function setSettingsTab(tab) {
  settingsTab = tab;
  for (const control of settings.querySelectorAll("[data-settings-tab]")) {
    const selected = control.dataset.settingsTab === tab;
    control.setAttribute("aria-selected", String(selected));
    control.tabIndex = selected ? 0 : -1;
    byId(control.getAttribute("aria-controls")).hidden = !selected;
  }
  feedback("settings-notice", "");
  updateSettingsActions();
  const editor = byId("model-json");
  if (tab === "json" && (!editor.value || editor.value === editor.initialValue)) {
    editor.value = JSON.stringify(modelFormPayload(), null, 2);
    editor.initialValue = editor.value;
  }
  if (tab === "connection") refreshDiscoveryState({ auto: true });
  if (tab === "usage") void refreshUsage();
}

function updateSettings() {
  selection("provider", providers);
  const provider = model && providers.find((spec) => spec.id === model.provider);
  if (provider) byId("provider").value = provider.id;
  else byId("provider").value = providers.find((spec) => spec.id !== "custom")?.id ?? providers[0]?.id ?? "";
  byId("provider-filter").value = "";
  selection("search-provider", searchProviders);
  if (searchProviders.some((spec) => spec.id === (model?.search_provider ?? "auto"))) {
    byId("search-provider").value = model?.search_provider ?? "auto";
  }
  selectedProvider = "";
  selectedSearchProvider = null;
  requestOptions = model?.request_options ?? {};
  requestOptionsDestination = model ? destination(model) : null;
  byId("account").textContent = user?.login ?? "";
  byId("model-json").value = "";
  resetProviderUsage();
  updateProvider();
  updateSettingsActions();
  if (!providers.length) feedback("settings-notice", "当前没有可用的模型提供方。");
}

function showSettings() {
  if (settings.open) return;
  settings.showModal();
  setSettingsTab("connection");
  updateSettings();
}

async function loadModel() {
  const data = await request("/model");
  model = data.model;
  providers = data.providers ?? [];
  searchProviders = data.search_providers ?? [];
  updateActiveModel();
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
    model = method === "PUT" ? data?.model ?? { ...modelFormPayload(), has_key: true,
      has_search_key: body.search_api_key === undefined ? model?.has_search_key : Boolean(body.search_api_key),
    } : null;
    updateActiveModel();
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

async function restoreWorkspace() {
  const current = generation;
  void loadConversations();
  const id = selectedConversationId();
  if (id) {
    try {
      const detail = await request(conversationPath(id));
      if (current !== generation) return;
      if (detail.archived) {
        selectConversation(null);
        feedback("notice", errorLabels.conversation_archived, true);
        return;
      }
      restoreConversation(detail);
      const pendingId = inFlightRequest();
      if (pendingId) {
        const receipt = await recoverReceipt({}, pendingId);
        if (current !== generation) return;
        if (receipt) {
          const exchange = [...thread.children].find((item) => item.turnId === receipt.turn_id) ?? makeExchange();
          renderReceipt(exchange, receipt);
          void poll(exchange, receipt);
          storeInFlight(null);
        } else {
          feedback("notice", "上一次发送暂未查到回执，可稍后刷新再查。", true);
        }
      }
      return;
    } catch (error) {
      if (current !== generation) return;
      if (error.status !== 404) {
        feedback("notice", errorText(error, "暂时无法恢复上次打开的对话。"), true);
        return;
      }
      selectConversation(null);
    }
  }
  await restoreTurns();
}

async function initialize() {
  const current = ++generation;
  byId("retry-session").hidden = true;
  byId("welcome-text").textContent = "正在检查登录状态…";
  try {
    const session = await request("/session");
    user = session.user;
    csrfToken = session.csrf_token;
    byId("desktop-greeting-name").textContent = `，${user.login}`;
    byId("desktop-account-name").textContent = user.login;
    try { setAgentMode(localStorage.getItem(storageKey() + ":agent-mode")); }
    catch { setAgentMode("read_only"); }
    try { notificationOrder = localStorage.getItem(storageKey() + ":notifications") === "1"; }
    catch { /* Use grouping when preferences cannot be stored. */ }
    restorePersonalPet();
    await Promise.all([loadModel(), restoreWorkspace()]);
    if (!user || current !== generation) return;
    byId("welcome").hidden = true;
    byId("workspace-layout").hidden = false;
    byId("chat").hidden = false;
    byId("workspace-controls").hidden = false;
    updateControls();
    if (document.body.dataset.view === "desktop") {
      void window.chatMetrics?.refresh();
      void loadPrices();
    }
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

function newConversation() {
  clearConversation();
  selectConversation(null);
  storeTurns([]);
  storeInFlight(null);
  showConversationRail(false);
  message.focus();
}

let priceTable = null;
let viewPane = "thread";
let capabilityView = "plugins";
let memorySnapshot = null;

function money(value) {
  const number = Number(value);
  return Number.isFinite(number) ? "¥" + number.toFixed(4) : "—";
}

function priceEntry(modelName) {
  if (!priceTable || typeof modelName !== "string") return null;
  const name = modelName.toLowerCase();
  return (priceTable.models ?? []).find((row) => name.startsWith(row.prefix)) ?? null;
}

function turnCost(receipt) {
  const usage = receipt?.turn_usage ?? receipt?.model_usage;
  const entry = priceEntry(usage?.model);
  if (!usage || !entry) return null;
  const input = Number(entry.input_cny) * (usage.input_tokens ?? 0) / 1e6;
  const output = Number(entry.output_cny) * (usage.output_tokens ?? 0) / 1e6;
  return input + output;
}

async function loadPrices() {
  if (priceTable) return priceTable;
  try {
    const state = await request("/cost?days=7");
    priceTable = state?.prices ?? null;
  } catch { priceTable = null; }
  for (const exchange of thread.querySelectorAll(".exchange")) updateCostLine(exchange);
  return priceTable;
}

function updateCostLine(exchange) {
  const receipt = exchange.receipt;
  const reply = exchange.querySelector(".response");
  if (!receipt || !reply) return;
  let line = exchange.costLine;
  if (!line || !line.isConnected) {
    line = element("p", "receipt-cost");
    exchange.costLine = line;
    reply.append(line);
  }
  const cost = turnCost(receipt);
  line.hidden = cost === null;
  line.title = cost === null ? "该模型没有收录单价，无法估算" : "按供应商回传的 token 与维护的单价表估算";
  if (cost !== null) line.textContent = `本轮费用 ≈ ${money(cost)}`;
}

function paneRow(label, value) {
  const row = element("div", "pane-detail");
  row.append(element("dt", "", label), element("dd", "", value));
  return row;
}

function renderTrajectoryPane() {
  const pane = byId("pane-trajectory");
  const list = element("ol", "pane-list");
  [...thread.querySelectorAll(".exchange")].forEach((exchange, index) => {
    const receipt = exchange.receipt;
    const item = element("li", "pane-row");
    const title = exchange.querySelector(".user-message p")?.textContent?.trim() || "（没有用户消息）";
    item.append(element("p", "pane-row-title", `${index + 1}. ${title}`));
    item.append(element("p", "pane-row-meta",
      `状态 ${labels[receipt?.status] ?? "未知"} · 工具 ${receipt?.tools?.length ?? 0} · 动作 ${receipt?.actions?.length ?? 0}`));
    for (const tool of receipt?.tools ?? []) {
      item.append(element("p", "pane-row-line",
        `↳ ${toolLabels[tool.type] ?? tool.type} · ${labels[tool.status] ?? tool.status}`));
    }
    for (const action of receipt?.actions ?? []) {
      item.append(element("p", "pane-row-line",
        `↳ ${actionLabels[action.type] ?? action.type} · ${labels[action.status] ?? action.status}`));
    }
    list.append(item);
  });
  pane.replaceChildren(...(list.childElementCount ? [list] : [element("p", "pane-empty", "还没有可展示的轮次。")]));
}

async function renderContextPane() {
  const pane = byId("pane-context");
  const draft = message.value.trim();
  const context = modelContext();
  const estimate = (text) => {
    let ascii = 0, other = 0;
    for (const char of text) char.codePointAt(0) < 128 ? ascii += 1 : other += 1;
    return Math.ceil(ascii / 4 + other);
  };
  const draftTokens = estimate(draft);
  const contextTokens = context.reduce((total, item) => total + estimate(item.content), 0);
  const capacity = model?.context_window_tokens;
  let memoryText = "未读取";
  try {
    memorySnapshot = await request("/memory");
    memoryText = `${memorySnapshot.injection.entries} 条 / ${memorySnapshot.injection.chars} 字符`;
  } catch { memoryText = "读取失败"; }
  const list = element("dl", "pane-details");
  list.append(
    paneRow("当前草稿", draft ? `${draftTokens} Token` : "空"),
    paneRow("续谈上下文", `${context.length} 条 · ${contextTokens} Token`),
    paneRow("模型容量", capacity ? `${capacity.toLocaleString("zh-CN")} Token` : "模型目录未提供"),
    paneRow("随本轮发送的记忆", memoryText),
    paneRow("待发送附件", files.length ? `${files.length} 个` : "无"),
    paneRow("模型", model?.model ?? "未配置"),
  );
  pane.replaceChildren(
    element("p", "pane-note", "下面是本轮请求会带上的上下文构成；估算按字符数折算，实际以供应商回传为准。"),
    list,
  );
}

function renderGalleryPane() {
  const pane = byId("pane-gallery");
  const items = [];
  [...thread.querySelectorAll(".exchange")].forEach((exchange) => {
    for (const item of exchange.receipt?.attachments ?? []) items.push(item);
  });
  for (const item of files) if (item.id) items.push(item);
  const seen = new Set();
  const grid = element("ul", "pane-grid");
  for (const item of items) {
    if (!item?.id || seen.has(item.id)) continue;
    seen.add(item.id);
    const cell = element("li", "pane-card");
    cell.append(element("p", "pane-row-title", item.name ?? "附件"));
    cell.append(element("p", "pane-row-meta", item.size ? humanSize(item.size) : "大小未知"));
    const link = element("a", "pane-link", "下载");
    link.href = "/platform/api/v1/chat/attachments/" + encodeURIComponent(item.id);
    link.rel = "noopener";
    link.download = item.name ?? "";
    cell.append(link);
    grid.append(cell);
  }
  pane.replaceChildren(...(grid.childElementCount ? [grid]
    : [element("p", "pane-empty", "本轮对话还没有附件；在输入框里添加文件后会出现在这里。")]));
}

async function showCapability(tab) {
  capabilityView = tab ?? capabilityView;
  if (!byId("capabilities").open) byId("capabilities").showModal();
  await renderCapability();
}

async function renderCapability() {
  for (const item of document.querySelectorAll(".capability-tabs [role=\"tab\"]")) {
    item.setAttribute("aria-selected", String(item.dataset.capability === capabilityView));
  }
  const body = byId("capability-body");
  body.replaceChildren(element("p", "pane-empty", "正在读取…"));
  try {
    if (capabilityView === "plugins") body.replaceChildren(pluginList());
    else if (capabilityView === "memory") await renderMemory(body);
    else if (capabilityView === "search") renderSearch(body);
    else await renderCost(body);
  } catch (error) {
    body.replaceChildren(element("p", "pane-empty", errorText(error, "读取失败，请重试。")));
  }
}

function pluginList() {
  const searchReady = Boolean(model?.search_provider && model?.has_search_key) || Boolean(model?.has_search_key);
  const rows = [
    ["记忆系统", memorySnapshot ? `已内置 · ${memorySnapshot.entries.length} 条` : "已内置", "手动维护的事实、偏好和背景，随每轮请求发送给当前模型。"],
    ["免费搜索", "已内置 · 无需 Key", "DuckDuckGo 即时回答与维基百科，每天最多 60 次。"],
    ["联网搜索", searchReady ? "已配置搜索服务" : "未配置搜索服务", "让模型在回答前检索网页；需要搜索服务的 Key。"],
    ["费用明细", "已内置 · 单价估算", "按供应商回传的 token 与维护的单价表估算，不代表账单。"],
    ["仓库读写", "已内置", "读取账号可访问的仓库、创建分支与合并请求，写操作需逐项确认。"],
    ["附件分析", "已内置", "读取 UTF-8、Office 文档等文本内容；单文件上限 2 MiB。"],
  ];
  const list = element("ul", "pane-list");
  for (const [name, status, detail] of rows) {
    const item = element("li", "pane-row");
    item.append(element("p", "pane-row-title", name));
    item.append(element("p", "pane-row-meta", status));
    item.append(element("p", "pane-row-line", detail));
    list.append(item);
  }
  return list;
}

async function renderMemory(body) {
  const state = await request("/memory");
  memorySnapshot = state;
  const form = element("form", "capability-form");
  const input = element("textarea", "capability-input");
  input.rows = 3;
  input.maxLength = state.limits.content;
  input.placeholder = "例如：回答先给结论，再给依据。";
  const kind = element("select", "capability-select");
  for (const [value, label] of [["fact", "事实"], ["preference", "偏好"], ["context", "背景"]]) {
    const option = element("option", "", label);
    option.value = value;
    kind.append(option);
  }
  const submit = element("button", "primary", "添加记忆");
  submit.type = "submit";
  const status = element("p", "pane-row-meta",
    `最多 ${state.limits.entries} 条、单条 ${state.limits.content} 字符；每轮最多发送 ${state.limits.injected_entries} 条 / ${state.limits.injected_chars} 字符。`);
  form.append(input, kind, submit);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!input.value.trim()) return;
    submit.disabled = true;
    try {
      await request("/memory", { method: "POST", body: { content: input.value, kind: kind.value } });
      await renderMemory(body);
    } catch (error) {
      status.textContent = errorText(error, "添加失败，请重试。");
      submit.disabled = false;
    }
  });
  const list = element("ul", "pane-list");
  if (!state.entries.length) list.append(element("li", "pane-empty", "还没有记忆。添加后会随每轮请求发送。"));
  for (const entry of state.entries) {
    const item = element("li", "pane-row");
    item.append(element("p", "pane-row-title", entry.content));
    item.append(element("p", "pane-row-meta",
      `${entry.kind === "preference" ? "偏好" : entry.kind === "fact" ? "事实" : "背景"}${entry.pinned ? " · 置顶" : ""}`));
    const actions = element("div", "pane-actions");
    actions.append(button(entry.pinned ? "取消置顶" : "置顶", async () => {
      await request("/memory/" + entry.id, { method: "PATCH", body: { pinned: !entry.pinned } });
      await renderMemory(body);
    }, "quiet"));
    actions.append(button("删除", async () => {
      await request("/memory/" + entry.id, { method: "DELETE" });
      await renderMemory(body);
    }, "quiet"));
    item.append(actions);
    list.append(item);
  }
  body.replaceChildren(form, status, list);
}

function renderSearch(body) {
  const form = element("form", "capability-form");
  const input = element("input", "capability-input");
  input.type = "search";
  input.maxLength = 200;
  input.placeholder = "输入要检索的关键词";
  const submit = element("button", "primary", "搜索");
  submit.type = "submit";
  const status = element("p", "pane-row-meta", "无需配置 Key，每天最多 60 次；需要全网结果请在模型设置里配置搜索服务。");
  const list = element("ul", "pane-list");
  form.append(input, submit);
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const query = input.value.trim();
    if (!query) return;
    submit.disabled = true;
    status.textContent = "正在检索…";
    list.replaceChildren();
    try {
      const result = await request("/search?q=" + encodeURIComponent(query) + "&count=6");
      status.textContent = result.note;
      if (!result.results.length) list.append(element("li", "pane-empty", "没有检索到结果，换个关键词试试。"));
      for (const item of result.results) {
        const row = element("li", "pane-row");
        const link = element("a", "pane-link", item.title || item.url);
        link.href = item.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        row.append(link, element("p", "pane-row-line", item.snippet || ""), element("p", "pane-row-meta", item.source));
        list.append(row);
      }
    } catch (error) {
      status.textContent = errorText(error, "检索失败，请稍后再试。");
    } finally {
      submit.disabled = false;
    }
  });
  body.replaceChildren(form, status, list);
}

async function renderCost(body) {
  const state = await request("/cost?days=7");
  priceTable = state.prices ?? priceTable;
  const periods = element("div", "capability-segments");
  const table = element("table", "pane-table");
  const summary = element("p", "pane-note", state.prices?.note ?? "金额按模型单价估算。");
  const rows = element("tbody");
  const load = async (days) => {
    const next = await request("/cost?days=" + days);
    priceTable = next.prices ?? priceTable;
    rows.replaceChildren();
    if (!next.rows.length) rows.append(element("tr", "", ""));
    for (const row of next.rows) {
      const line = element("tr");
      line.append(element("td", "", `${row.provider} / ${row.model}`));
      line.append(element("td", "", String(row.calls)));
      line.append(element("td", "", row.priced ? money(row.total_cny) : "未收录单价"));
      rows.append(line);
    }
    current.textContent = next.calls ? `${next.calls} 次调用 · ≈ ${money(next.total_cny)}` : "这段时间还没有调用记录。";
    for (const button of periods.children) button.setAttribute("aria-pressed", String(button.dataset.days === days));
  };
  for (const [days, label] of [["all", "全部"], ["30", "30 天"], ["7", "7 天"]]) {
    const control = element("button", "", label);
    control.type = "button";
    control.dataset.days = days;
    control.setAttribute("aria-pressed", String(priceTable.period === days));
    control.addEventListener("click", () => void load(days));
    periods.append(control);
  }
  table.append(element("thead", "", ""), rows);
  const head = table.querySelector("thead");
  for (const title of ["提供方 / 模型", "调用", "估算费用"]) head.append(element("th", "", title));
  const current = element("p", "pane-note",
    `${state.calls} 次调用 · ≈ ${money(state.total_cny)}`);
  body.replaceChildren(periods, table, current, summary);
  await load(state.period ?? "7");
}

byId("new-chat").addEventListener("click", newConversation);
byId("rail-new-chat").addEventListener("click", newConversation);
byId("desktop-new-chat").addEventListener("click", newConversation);
byId("desktop-search-button").addEventListener("click", showDesktopSearch);
byId("desktop-search-input").addEventListener("input", updateDesktopSearch);
byId("desktop-search-close").addEventListener("click", () => byId("desktop-search-dialog").close());
byId("desktop-search-dialog").addEventListener("close", () => {
  searchController?.abort();
  clearTimeout(searchTimer);
});
byId("desktop-notifications-toggle").addEventListener("click", () => {
  notificationOrder = !notificationOrder;
  if (archiveView) setArchiveView(false);
  renderConversations();
  try { localStorage.setItem(storageKey() + ":notifications", notificationOrder ? "1" : "0"); }
  catch { /* The current sort still applies. */ }
});
byId("desktop-add-project").addEventListener("click", () => {
  showConversationRail(false);
  byId("desktop-project-menu").open = true;
  byId("desktop-project-toggle").focus();
});
byId("desktop-project-menu").addEventListener("toggle", (event) => {
  if (!event.currentTarget.open) return;
  renderWorkspaceOptions();
  if (!workspacePage) void loadWorkspaces();
});
byId("desktop-project-toggle").addEventListener("click", (event) => {
  if (busy || pending || conversationBusy) event.preventDefault();
});
document.addEventListener("click", (event) => {
  const menu = byId("desktop-project-menu");
  if (menu.open && !menu.contains(event.target) && !byId("desktop-add-project").contains(event.target)) menu.open = false;
});
byId("desktop-outline-toggle").addEventListener("click", (event) => {
  showDesktopOutline(event.currentTarget.getAttribute("aria-expanded") !== "true");
});
byId("view-switch").addEventListener("click", () => {
  setView(document.body.dataset.view === "desktop" ? "compact" : "desktop");
});
byId("conversation-toggle").addEventListener("click", () => {
  const open = byId("workspace-layout").dataset.conversationsOpen !== "true";
  showConversationRail(open);
  if (open) {
    byId("conversation-search").focus();
    void loadConversations();
  }
});
byId("close-conversations").addEventListener("click", () => {
  showConversationRail(false);
  byId("conversation-toggle").focus();
});
byId("conversation-rail").addEventListener("keydown", (event) => {
  if (event.key === "Escape" && byId("workspace-layout").dataset.conversationsOpen === "true") byId("close-conversations").click();
});
byId("archive-toggle").addEventListener("click", () => setArchiveView(!archiveView));
byId("rail-scope-active").addEventListener("click", () => {
  if (archiveView) setArchiveView(false);
});
byId("tab-thread").addEventListener("click", () => selectViewPane("thread"));
byId("tab-trajectory").addEventListener("click", () => selectViewPane("trajectory"));
byId("tab-context").addEventListener("click", () => selectViewPane("context"));
byId("tab-gallery").addEventListener("click", () => selectViewPane("gallery"));
byId("nav-insight").addEventListener("click", () => selectViewPane("context"));
byId("nav-capabilities").addEventListener("click", () => void showCapability("plugins"));
byId("nav-memory").addEventListener("click", () => void showCapability("memory"));
byId("nav-free-search").addEventListener("click", () => void showCapability("search"));
byId("cost-detail").addEventListener("click", () => void showCapability("cost"));
byId("capability-close").addEventListener("click", () => byId("capabilities").close());
for (const item of document.querySelectorAll(".capability-tabs [role=\"tab\"]")) {
  item.addEventListener("click", () => {
    capabilityView = item.dataset.capability;
    void renderCapability();
  });
}
byId("conversation-search").addEventListener("input", renderConversations);
byId("rename-conversation").addEventListener("click", () => {
  if (!conversation) return;
  byId("conversation-menu").open = false;
  byId("conversation-name").value = conversation.title;
  feedback("rename-notice", "");
  byId("conversation-rename").showModal();
  byId("conversation-name").select();
});
byId("conversation-rename-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const title = byId("conversation-name").value.trim();
  if (!title) {
    feedback("rename-notice", "请输入对话名称。", true);
    return;
  }
  if (await patchConversation({ title }, "rename-notice")) byId("conversation-rename").close();
});
byId("cancel-rename").addEventListener("click", () => byId("conversation-rename").close());
byId("unread-conversation").addEventListener("click", () => {
  if (conversation) void patchConversation({ unread: !conversation.unread });
});
byId("archive-conversation").addEventListener("click", () => void patchConversation({ archived: true }));
byId("open-settings").addEventListener("click", showSettings);
byId("active-model").addEventListener("click", showSettings);
byId("desktop-account").addEventListener("click", showSettings);
byId("desktop-model").addEventListener("click", showDesktopModels);
byId("desktop-model-dialog").addEventListener("close", () => desktopModelController?.abort());
byId("desktop-model-close").addEventListener("click", () => byId("desktop-model-dialog").close());
byId("desktop-model-settings").addEventListener("click", () => {
  byId("desktop-model-dialog").close();
  showSettings();
});
byId("desktop-pet-settings").addEventListener("click", () => {
  feedback("desktop-pet-status", "");
  byId("desktop-pet-dialog").showModal();
});
byId("desktop-pet-file").addEventListener("change", loadPersonalPet);
byId("desktop-pet-remove").addEventListener("click", () => {
  try { localStorage.removeItem(storageKey() + ":pet"); } catch { /* The current image can still be cleared. */ }
  renderPersonalPet(null);
  feedback("desktop-pet-status", "已移除本地宠物。");
});
byId("desktop-pet-close").addEventListener("click", () => byId("desktop-pet-dialog").close());
byId("close-settings").addEventListener("click", () => settings.close());
byId("provider").addEventListener("change", () => updateProvider());
byId("provider-filter").addEventListener("input", renderProviderCatalog);
byId("model-protocol").addEventListener("change", () => {
  byId("model-key").value = "";
  updateProvider();
});
for (const id of ["model-endpoint", "model-auth", "model-key"]) {
  byId(id).addEventListener("input", () => {
    if (id !== "model-key") byId("model-key").value = "";
    updateModelKey();
    refreshDiscoveryState();
  });
  byId(id).addEventListener("change", () => refreshDiscoveryState({ auto: true }));
}
byId("discover-models").addEventListener("click", () => discoverModels());
byId("model-list").addEventListener("change", (event) => {
  const select = event.target;
  if (select.value) {
    byId("model-name").value = select.value;
    byId("context-window-tokens").value = select.selectedOptions[0].dataset.contextWindow ||
      (select.value === model?.model ? model.context_window_tokens ?? "" : "");
  }
});
byId("model-name").addEventListener("input", (event) => {
  const select = byId("model-list");
  select.value = event.target.value;
  if (!select.value && !select.hidden) select.selectedIndex = 0;
  byId("context-window-tokens").value = select.selectedOptions[0]?.dataset.contextWindow ||
    (event.target.value === model?.model ? model.context_window_tokens ?? "" : "");
});
byId("search-provider").addEventListener("change", updateSearch);
byId("remove-search-key").addEventListener("change", updateSearch);
byId("load-model-json").addEventListener("click", applyJSON);
byId("refresh-usage").addEventListener("click", refreshUsage);
byId("refresh-provider-usage").addEventListener("click", refreshProviderUsage);
byId("copy-model-json").addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(JSON.stringify(modelFormPayload(), null, 2));
    feedback("settings-notice", "已复制当前配置 JSON。");
  } catch {
    feedback("settings-notice", "复制失败。也可从编辑框手动复制生成的配置。", true);
  }
});
const settingsTabs = [...settings.querySelectorAll("[data-settings-tab]")];
for (const [index, control] of settingsTabs.entries()) {
  control.addEventListener("click", () => setSettingsTab(control.dataset.settingsTab));
  control.addEventListener("keydown", (event) => {
    const steps = { ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: settingsTabs.length - 1 };
    if (!Object.hasOwn(steps, event.key)) return;
    event.preventDefault();
    const next = settingsTabs[(steps[event.key] + settingsTabs.length) % settingsTabs.length];
    setSettingsTab(next.dataset.settingsTab);
    next.focus();
  });
}
settings.addEventListener("close", () => {
  refreshDiscoveryState();
  byId("model-key").value = "";
  byId("search-key").value = "";
  byId("model-json").value = "";
  byId("usage-rows").replaceChildren();
  byId("usage-table").hidden = true;
  resetProviderUsage();
});
byId("model-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (settingsTab === "usage" || (settingsTab === "json" && !applyJSON())) return;
  const form = event.currentTarget;
  if (["max-output-tokens", "context-window-tokens"].some((id) => !byId(id).validity.valid)) byId("settings-advanced").open = true;
  if (form.reportValidity()) void changeModel("PUT", modelFormPayload(true));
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
stop.addEventListener("click", () => {
  const target = stoppingTarget();
  if (!target || target.stopRequested) return;
  target.stopRequested = true;
  updateControls();
  void sendStop(target);
});
agentMode.addEventListener("change", () => {
  setAgentMode(agentMode.value);
  byId("desktop-project-menu").open = false;
  if (!user) return;
  try { localStorage.setItem(storageKey() + ":agent-mode", agentMode.value); }
  catch { /* The selected mode still applies to the current page. */ }
});
message.addEventListener("input", updateControls);
message.addEventListener("compositionstart", () => { composing = true; });
message.addEventListener("compositionend", () => { composing = false; });
message.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing || composing || event.keyCode === 229) return;
  event.preventDefault();
  if (!event.repeat && !send.disabled) byId("composer").requestSubmit(send);
});
try { setView(localStorage.getItem("luojia-chat-view")); } catch { /* Default to the compact workspace. */ }
void initialize();
