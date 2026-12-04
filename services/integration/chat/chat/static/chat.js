"use strict";

const api = "/platform/api/v1/chat";
const pageParameters = new URLSearchParams(location.search);
const embedded = document.body.hasAttribute("data-chat-panel");
const dashboard = document.body.hasAttribute("data-chat-dashboard");
const dashboardReturnKey = "luojia-chat:dashboard-return";
const reconnectKey = "luojia-chat:reconnect";
const parentAccount = embedded ? pageParameters.get("account") : null;
const pageRepositoryId = embedded ? pageParameters.get("repository") : null;
const deepLinkValue = pageParameters.get("conversation") ?? "";
const deepLink = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(deepLinkValue) ? deepLinkValue : null;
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
const composerForm = byId("composer");
const webSearch = composerForm.elements.namedItem("web-search");
const attachmentContent = byId("attachment-content");
const agentMode = composerForm.elements.namedItem("agent-mode");
const agentModeOptions = byId("agent-mode");
const modeDescriptions = {
  read_only: "可查询、读取和比较仓库。以「执行：」开头可在本轮申请操作。",
  workspace: "可写入所选工作区，执行前需确认。",
  full: "可在账号有写入权限的仓库中操作。在消息中写明所有者/仓库即可指定目标，执行前需确认。",
};
const modeNames = {
  read_only: "只读",
  workspace: "工作区读写",
  full: "账号范围可写",
};
const repositoryFileActions = new Set(["create_repository_file", "update_repository_file", "upload_lfs_attachment"]);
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
  open_office_document: "定位 Office 文档",
  open_lfs_upload: "定位 LFS 上传页",
  upload_lfs_attachment: "上传附件到 LFS",
  commit_files: "提交并推送文件",
  list_ci_workflows: "仓库工作流",
  list_ci_runs: "工作流运行记录",
  get_ci_run: "查看工作流运行",
  run_workflow: "启动仓库工作流",
  cancel_ci_run: "取消工作流运行",
  rerun_ci_run: "重跑工作流",
  create_pull_request: "创建合并请求",
  merge_pull_request: "压缩合并请求",
  update_repository_settings: "更新仓库设置",
  set_repository_collaborator: "修改仓库协作者权限",
  associate_attachments: "关联暂存附件",
  compare_versions: "版本比较",
  list_issues: "问题列表",
  get_issue: "读取问题",
  create_issue: "创建问题",
  comment_issue: "评论问题",
  update_issue: "更新问题",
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
  list_organization_teams: "组织团队列表",
  list_team_members: "团队成员列表",
  set_team_membership: "变更团队成员",
  create_organization: "创建组织",
  list_publish_requests: "我的发布申请",
  list_pending_publish_requests: "待审核发布申请",
  get_publish_request: "发布申请",
  submit_publish_request: "提交发布申请",
  decide_publish_request: "处理发布申请",
  get_publish_analysis: "静态审查",
  retry_publish_analysis: "重试静态审查",
  list_award_catalog: "可申报奖项",
  list_repository_awards: "仓库获奖申报",
  list_award_review_cases: "获奖审核待办",
  get_award_review_case: "查看获奖待办",
  submit_award_claim: "申报项目奖项",
  decide_award_case: "处理获奖待办",
  start_upstream_sync: "发起上游同步",
  get_upstream_sync: "上游同步状态",
  list_site_users: "站点账号",
  get_site_user: "账号状态",
  set_site_user_login: "修改账号登录状态",
  set_site_user_role: "修改站点管理员角色",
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
  nothing_to_compact: "至少需要 5 轮对话才能压缩。",
  workspace_unavailable: "当前仓库已不可访问，请选择其他仓库后重试。",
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
let pageRepository = null;
let workspaces = new Map();
let workspacePage = 0;
let workspaceHasMore = false;
let workspaceLoading = false;
let searchController = null;
let searchTimer;
let searchResults = null;
const drafts = new Map();
const mobileLayout = matchMedia("(max-width: 760px)");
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
  if (dashboard && method !== "GET" && !(await checkCurrentAccount({cover: false}))) {
    throw new ApiError(401, "CHAT_ACCOUNT_CHANGED");
  }
  const headers = new Headers();
  if (user) headers.set("X-Chat-Account-ID", String(user.id));
  if (method !== "GET") headers.set("X-CSRF-Token", csrfToken);
  if (accept) headers.set("Accept", accept);
  if (body !== undefined && !(body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(body);
  }
  const response = await fetch(absolute ? path : api + path, {
    method, headers, body, signal, cache: "no-store", credentials: "same-origin",
  });
  if (response.status === 401 && user) showSignedOut();
  if (!response.ok) {
    const failure = await response.json().catch(() => null);
    if (failure?.error?.code === "CHAT_ACCOUNT_CHANGED") showSignedOut("当前账号已切换，请重新授权 AI 工作台。");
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
  agentMode.value = mode === "auto" || Object.hasOwn(modeDescriptions, mode) ? mode : "read_only";
  const effective = effectiveAgentMode();
  const plan = window.composerUI.plan;
  byId("composer").dataset.agentMode = plan ? "read_only" : effective;
  byId("agent-mode-note").textContent = (plan
    ? "本轮只读取资料并制定计划。"
    : modeDescriptions[effective]) + " 任务需要时，可读取的仓库内容会发给所选模型。";
  byId("cc-permission-label").textContent = plan ? "只读" : modeNames[effective];
  byId("cc-quick-plan-label").textContent = plan ? "关闭计划模式" : "开启计划模式";
  updateAttachmentWriteNote();
}

function effectiveAgentMode() {
  return agentMode.value === "auto" ? (workspaceId === null ? "full" : "workspace") : agentMode.value;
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

function showConversationRail(open) {
  const visible = open && mobileLayout.matches;
  byId("workspace-layout").dataset.conversationsOpen = String(visible);
  byId("conversation-toggle").setAttribute("aria-expanded", String(visible));
  byId("rail-backdrop").hidden = !visible;
  byId("chat").inert = visible;
  byId("conversation-rail").inert = mobileLayout.matches && !visible;
  if (visible) byId("close-conversations").focus();
}

function conversationPath(id) {
  return "/conversations/" + encodeURIComponent(id);
}

function selectedConversationId() {
  try { return localStorage.getItem(storageKey() + ":conversation"); } catch { return null; }
}

function selectConversation(entry) {
  conversation = entry;
  notifyHost("conversation", {id: entry?.id ?? null});
  void window.composerUI.conversationChanged(entry?.id ?? null);
  if (entry) {
    if (entry.workspace) workspaces.set(entry.workspace.id, entry.workspace);
    workspaceId = entry.workspace_id ?? null;
    renderWorkspace();
  }
  if (user && !dashboard) {
    try {
      const key = storageKey() + ":conversation";
      if (entry) localStorage.setItem(key, entry.id);
      else localStorage.removeItem(key);
    } catch { /* The server still retains the conversation. */ }
  }
  updateLayout();
  byId("conversation-menu").open = false;
  byId("unread-conversation").textContent = entry?.unread ? "标为已读" : "标为未读";
  renderConversations();
}

function renderConversations() {
  const list = byId("conversation-list");
  const query = byId("conversation-search").value.trim();
  if (query && searchResults === null) return;
  const items = query ? searchResults.filter((entry) => Boolean(entry.archived) === archiveView) : conversations;
  const recent = [...items].sort((left, right) =>
    (notificationOrder && !archiveView ? Number(right.unread) - Number(left.unread) : 0)
      || right.updated_at.localeCompare(left.updated_at));
  const sort = byId("desktop-notifications-toggle");
  sort.hidden = archiveView;
  sort.setAttribute("aria-pressed", String(notificationOrder));
  const locked = busy || conversationBusy || Boolean(pending);
  function conversationRow(item) {
    const row = element("li");
    const control = button("", () => void openConversation(item.id, item.turn_id), "conversation-card");
    control.disabled = locked;
    control.title = item.title;
    if (conversation?.id === item.id) control.setAttribute("aria-current", "true");
    control.setAttribute("aria-label", item.unread ? `${item.title}（未读）` : item.title);
    control.dataset.unread = String(Boolean(item.unread));
    const indicator = element("span", "conversation-indicator");
    indicator.setAttribute("aria-hidden", "true");
    const stamp = element("time", "conversation-card-time", relativeTime(item.updated_at));
    stamp.dateTime = item.updated_at;
    control.append(indicator, element("span", "conversation-card-label", item.title), stamp);
    if (item.excerpt) control.append(element("span", "conversation-card-excerpt", item.excerpt));
    row.append(control);
    return row;
  }
  if (!query && !archiveView && !notificationOrder) {
    const groups = new Map();
    for (const item of recent) {
      const id = item.workspace_id ?? null;
      const entries = groups.get(id) ?? [];
      entries.push(item);
      groups.set(id, entries);
    }
    list.replaceChildren(...Array.from(groups, ([id, entries]) => {
      const group = element("li", "conversation-group");
      const title = element("h3", "conversation-group-title", id === null ? "通用对话" : workspaceLabel(id));
      title.title = title.textContent;
      const children = element("ul", "conversation-group-list");
      children.append(...entries.map(conversationRow));
      group.append(title, children);
      return group;
    }));
  } else {
    list.replaceChildren(...recent.map(conversationRow));
  }
  feedback("conversation-list-notice", items.length ? ""
    : query ? "这组对话中没有匹配项。" : archiveView ? "还没有归档的对话。" : "还没有保存的对话。");
}

function relativeTime(value) {
  const minutes = Math.floor((Date.now() - Date.parse(value)) / 60000);
  if (!Number.isFinite(minutes) || minutes <= 0) return "刚刚";
  if (minutes < 60) return `${minutes} 分钟`;
  if (minutes < 1440) return `${Math.floor(minutes / 60)} 小时`;
  return `${Math.floor(minutes / 1440)} 天`;
}

function updateConversationList(entry) {
  if (Boolean(entry.archived) === archiveView) {
    conversations = [entry, ...conversations.filter((item) => item.id !== entry.id)];
  }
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
      if (!byId("conversation-search").value.trim()) {
        feedback("conversation-list-notice", errorText(error, "暂时无法读取对话记录。"), true);
      }
    }
  }
}

function workspaceLabel(id) {
  if (id === null) return "无工作区";
  const repo = workspaces.get(id);
  return repo ? `${repo.owner}/${repo.name}` : "工作区暂不可用";
}

function renderWorkspace() {
  const label = workspaceId === null ? "选择仓库" : workspaceLabel(workspaceId);
  byId("desktop-project-label").textContent = label;
  byId("desktop-project-toggle").title = label;
  setAgentMode(agentMode.value);
  const pageControl = byId("use-page-repository");
  if (pageRepository) {
    pageControl.textContent = `使用当前仓库 · ${pageRepository.owner}/${pageRepository.name}`;
    pageControl.title = pageControl.textContent;
  }
  updateLayout();
}

function renderWorkspaceOptions() {
  const list = byId("desktop-project-list");
  const query = byId("workspace-query").value.trim().toLocaleLowerCase();
  const available = [...workspaces.values()].filter(({ id }) => workspaceLabel(id).toLocaleLowerCase().includes(query));
  const rows = (query ? available : [{ id: null }, ...available]).map(({ id }) => {
    const row = element("li");
    const control = button(workspaceLabel(id), () => chooseWorkspace(id), "picker-result");
    const icon = element("span", id === null ? "icon icon-grid" : "icon icon-folder");
    icon.setAttribute("aria-hidden", "true");
    control.prepend(icon);
    if (id === workspaceId) control.setAttribute("aria-current", "true");
    row.append(control);
    return row;
  });
  if (query && !available.length && !workspaceLoading) {
    rows.push(element("li", "field-note", workspaceHasMore ? "已加载的仓库中没有匹配项。" : "没有匹配的仓库。"));
  }
  if (workspaceHasMore || (!workspacePage && !workspaceLoading && !workspaces.size)) {
    const more = element("li");
    const control = button(workspacePage ? "加载更多仓库" : "加载仓库", () => void loadWorkspaces(), "picker-load");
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
  if (busy || pending || conversationBusy || conversation?.archived) return;
  window.composerUI.closeDisclosures();
  if (workspaceId === id) {
    message.focus();
    return;
  }
  const draft = currentDraft();
  if (conversation || thread.childElementCount) {
    newConversation();
    applyDraft(draft);
  }
  workspaceId = id;
  renderWorkspace();
  updateControls();
  message.focus();
}

function selectViewPane(name) {
  viewPane = name;
  if (name !== "thread") window.composerUI.closeDisclosures();
  updateLayout();
  updateApprovalShortcut();
  if (name === "trajectory") renderTrajectoryPane();
  if (name === "context") void renderContextPane();
  if (name === "gallery") renderGalleryPane();
}

function jumpToExchange(exchange) {
  selectViewPane("thread");
  exchange.focus({ preventScroll: true });
  exchange.scrollIntoView({ block: "center" });
  exchange.dataset.focus = "true";
  exchange.addEventListener("animationend", () => { delete exchange.dataset.focus; }, { once: true });
}

function updateHistorySearch() {
  searchController?.abort();
  clearTimeout(searchTimer);
  const query = byId("conversation-search").value.trim();
  searchResults = null;
  if (!query) {
    renderConversations();
    return;
  }
  const controller = new AbortController();
  searchController = controller;
  byId("conversation-list").replaceChildren();
  feedback("conversation-list-notice", "正在搜索…");
  searchTimer = setTimeout(async () => {
    try {
      const result = await request(`/conversations/search?q=${encodeURIComponent(query)}`, { signal: controller.signal });
      if (controller.signal.aborted) return;
      searchResults = result.conversations;
      for (const entry of searchResults) if (entry.workspace) workspaces.set(entry.workspace.id, entry.workspace);
      renderConversations();
    } catch (error) {
      if (!controller.signal.aborted) {
        feedback("conversation-list-notice", errorText(error, "暂时无法搜索对话，请重试。"), true);
      }
    }
  }, 180);
}

function setArchiveView(show) {
  if (archiveView === show) return;
  archiveView = show;
  conversations = [];
  byId("archive-toggle").setAttribute("aria-pressed", String(show));
  byId("rail-scope-active").setAttribute("aria-pressed", String(!show));
  byId("desktop-notifications-toggle").hidden = show;
  if (byId("conversation-search").value.trim()) renderConversations();
  else {
    byId("conversation-list").replaceChildren();
    feedback("conversation-list-notice", "正在读取对话…");
  }
  if (user) void loadConversations();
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
  if (!detail.archived && latest?.receipt?.status === "processing" && !latest.inherited) void poll(latest, latest.receipt);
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
    if (!detail.archived && detail.unread && id !== conversation?.id) {
      try {
        await request(conversationPath(id), { method: "PATCH", body: { unread: false } });
        detail.unread = false;
      } catch { /* Keep the unread mark if the update did not succeed. */ }
      if (current !== generation) return;
    }
    saveDraft();
    clearConversation();
    selectViewPane("thread");
    restoreConversation(detail);
    applyDraft(drafts.get(id));
    showConversationRail(false);
    const match = focusTurn && [...thread.children].find((exchange) => exchange.turnId === focusTurn);
    if (match) jumpToExchange(match);
    else if (detail.archived) byId("restore-conversation").focus();
    else message.focus();
  } catch (error) {
    if (current === generation) feedback("conversation-list-notice", errorText(error, "暂时无法打开此对话。"), true);
  } finally {
    conversationBusy = false;
    updateControls();
  }
}

async function patchConversation(changes, errorRegion = "notice") {
  if (!conversation || busy || pending || conversationBusy) return false;
  const current = generation;
  const target = conversation.id;
  conversationBusy = true;
  updateControls();
  try {
    const detail = await request(conversationPath(target), { method: "PATCH", body: changes });
    if (current !== generation) return false;
    byId("conversation-menu").open = false;
    if ("archived" in changes) {
      if (changes.archived) saveDraft();
      conversations = conversations.filter((item) => item.id !== detail.id);
      selectConversation(detail);
      for (const exchange of thread.children) {
        if (exchange.receipt?.status === "needs_confirmation") renderReceipt(exchange, exchange.receipt);
      }
      if (!detail.archived) {
        applyDraft(drafts.get(target));
        setArchiveView(false);
        message.focus();
      } else {
        byId("restore-conversation").focus();
      }
      updateHistorySearch();
      void loadConversations();
    } else {
      updateConversationList(detail);
      selectConversation(detail);
      if (byId("conversation-search").value.trim()) updateHistorySearch();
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

async function forkConversation(exchange) {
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
    saveDraft();
    clearConversation();
    selectViewPane("thread");
    restoreConversation(detail);
    message.value = exchange.prompt;
    window.composerUI.resize();
    feedback("notice", "已在新对话中载入这条消息。编辑后可以重新发送。");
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
  const tools = viewPane === "tools";
  const showThread = viewPane === "thread";
  const archived = Boolean(conversation?.archived);
  const showTabs = Boolean(conversation || !empty || !showThread) && !tools;
  byId("chat").dataset.empty = String(empty);
  byId("chat").dataset.pane = viewPane;
  const location = workspaceId === null ? "AI 工作台" : workspaceLabel(workspaceId);
  byId("conversation-location").textContent = tools ? "AI 工作台" : archived ? "已归档 · " + location : location;
  byId("conversation-title").textContent = tools ? "工具与用量" : conversation?.title || "新对话";
  byId("nav-capabilities").setAttribute("aria-pressed", String(tools));
  byId("conversation-menu").hidden = tools || !conversation || archived;
  byId("restore-conversation").hidden = tools || !archived;
  byId("leave-tools").hidden = !tools;
  byId("session-tabs").hidden = !showTabs;
  byId("empty-state").hidden = !(showThread && empty && !archived);
  byId("capabilities").hidden = !tools;
  byId("composer-area").hidden = tools;
  byId("cc-dock").hidden = archived || !showThread;
  byId("use-page-repository").hidden = !pageRepository || workspaceId === pageRepository.id || archived || !showThread;
  byId("composer-hint").hidden = archived || !showThread;
  thread.hidden = !showThread || (empty && !archived);
  for (const name of ["thread", "trajectory", "context", "gallery"]) {
    const current = name === viewPane;
    const tab = byId("tab-" + name);
    tab.setAttribute("aria-selected", String(current));
    tab.tabIndex = current ? 0 : -1;
    if (name !== "thread") byId("pane-" + name).hidden = !current;
  }
  byId("workspace-switch-note").hidden = !conversation && empty;
}

function updateActiveModel() {
  const control = byId("desktop-model");
  byId("desktop-model-label").textContent = model?.model || "配置模型";
  control.title = model?.model || "配置模型";
  control.setAttribute("aria-label", model ? `选择模型，当前是 ${model.model}` : "配置模型");
  updateContextRing();
}

function savedModelDestination(config) {
  const { provider, protocol, auth, endpoint } = config;
  return { provider, protocol, auth, ...(endpoint ? { endpoint } : {}) };
}

function filterDesktopModels() {
  const query = byId("desktop-model-query").value.trim().toLocaleLowerCase();
  let count = 0;
  for (const row of byId("desktop-model-list").children) {
    row.hidden = !row.dataset.filter.includes(query);
    if (!row.hidden) count++;
  }
  byId("desktop-model-empty").hidden = count > 0;
}

async function showDesktopModels() {
  if (!model) {
    showSettings();
    return;
  }
  const config = model;
  const dialog = byId("desktop-model-dialog");
  const list = byId("desktop-model-list");
  byId("desktop-model-query").value = "";
  const controller = new AbortController();
  desktopModelController = controller;
  function render(models) {
    const rowHadFocus = list.contains(document.activeElement);
    list.replaceChildren(...models.map((candidate) => {
      const row = element("li");
      const label = candidate.label || candidate.id;
      const control = button("", () => void selectDesktopModel(candidate), "picker-result");
      const icon = element("span", "icon icon-grid");
      icon.setAttribute("aria-hidden", "true");
      const text = element("span");
      text.append(element("strong", "", label));
      if (label !== candidate.id) text.append(element("small", "", candidate.id));
      control.append(icon, text);
      control.setAttribute("aria-label", label);
      if (candidate.id === model?.model) control.setAttribute("aria-current", "true");
      row.dataset.filter = `${label} ${candidate.id}`.toLocaleLowerCase();
      row.append(control);
      return row;
    }));
    filterDesktopModels();
    if (rowHadFocus) (list.querySelector("li:not([hidden]) [aria-current]") ?? byId("desktop-model-query")).focus();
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

function waitingApproval() {
  if (conversation?.archived) return null;
  return [...thread.children].reverse().find((exchange) =>
    !exchange.inherited && exchange.receipt?.status === "needs_confirmation" && exchange.querySelector(".next-step"));
}

function updateApprovalShortcut() {
  const exchange = waitingApproval();
  const atLatest = viewPane === "thread" && exchange === thread.lastElementChild && isFollowingThread();
  byId("jump-to-approval").hidden = !exchange || atLatest;
}

function updateControls() {
  const waiting = thread.lastElementChild?.dataset.status === "processing" && !thread.lastElementChild.inherited;
  const locked = busy || conversationBusy || Boolean(pending);
  const archived = Boolean(conversation?.archived);
  message.readOnly = locked || archived;
  for (const id of ["add-file", "web-search", "attachment-content", "agent-mode", "desktop-model", "cc-plan", "cc-effort"]) {
    byId(id).disabled = message.readOnly;
  }
  window.composerUI.updateQuickActions();
  for (const id of ["new-chat", "restore-conversation"]) byId(id).disabled = locked;
  if (dashboard) byId("dashboard-new-chat").disabled = locked;
  byId("use-page-repository").disabled = message.readOnly;
  for (const control of byId("conversation-list").querySelectorAll("button")) control.disabled = locked;
  for (const control of byId("conversation-menu").querySelectorAll("button")) control.disabled = locked;
  byId("archive-conversation").disabled = locked || waiting || Boolean(waitingApproval());
  byId("save-conversation-name").disabled = conversationBusy;
  for (const control of thread.querySelectorAll(".user-message-actions button")) control.disabled = locked || waiting;
  send.disabled = busy || conversationBusy || archived || (!pending && (waiting || (!message.value.trim() && !files.length)));
  const retry = Boolean(pending && !busy);
  const sendLabel = retry ? "重试发送" : "发送消息";
  send.dataset.retry = String(retry);
  send.setAttribute("aria-label", sendLabel);
  send.title = sendLabel;
  send.firstElementChild.textContent = retry ? "↻" : "↑";
  const live = stoppingTarget();
  for (const id of ["composer-add-toggle", "desktop-project-toggle", "composer-options-toggle"]) {
    byId(id).setAttribute("aria-disabled", String(message.readOnly));
  }
  stop.hidden = !live;
  stop.disabled = Boolean(live?.stopRequested);
  stop.textContent = live?.stopRequested ? "停止中" : "停止";
  updateApprovalShortcut();
  updateContextRing();
  for (const remove of draftAttachments.querySelectorAll("button")) remove.disabled = message.readOnly;
}

function currentDraft() {
  return { text: message.value, files, share: attachmentContent.checked, web: webSearch.value, workspaceId };
}

function saveDraft() {
  const key = conversation?.id ?? null;
  const draft = currentDraft();
  if (conversation?.archived) return;
  if (draft.text || draft.files.length || draft.web !== "auto") drafts.set(key, draft);
  else drafts.delete(key);
}

function applyDraft(draft) {
  if (!draft || conversation?.archived) return;
  message.value = draft.text;
  files = draft.files;
  attachmentContent.checked = draft.share;
  webSearch.value = draft.web;
  if (!conversation) workspaceId = draft.workspaceId;
  renderWorkspace();
  renderFiles();
  window.composerUI.resize();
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
  window.composerUI.closeDisclosures();
  thread.replaceChildren();
  void window.composerUI.conversationChanged(null);
  removedAttachments.clear();
  byId("thread-announcement").textContent = "";
  window.composerUI.resize();
  renderFiles();
  updateLayout();
  feedback("notice", "");
}

function showSignedOut(prompt = "登录后即可使用珞珈开源的聊天工作台。") {
  if (!user && !byId("sign-in").hidden) return;
  window.LuojiaOnboarding?.chatSignedOut();
  for (const dialog of document.querySelectorAll("dialog[open]")) dialog.close();
  searchController?.abort();
  clearTimeout(searchTimer);
  user = null;
  csrfToken = "";
  model = null;
  providers = [];
  searchProviders = [];
  conversation = null;
  conversations = [];
  workspaceId = null;
  pageRepository = null;
  byId("use-page-repository").hidden = true;
  workspaces.clear();
  drafts.clear();
  workspacePage = 0;
  workspaceHasMore = false;
  workspaceLoading = false;
  notificationOrder = false;
  searchResults = null;
  byId("conversation-search").value = "";
  byId("workspace-query").value = "";
  byId("capability-body").replaceChildren();
  window.chatMetrics?.reset();
  renderPersonalPet(null);
  window.composerUI.reset();
  setAgentMode("read_only");
  setArchiveView(false);
  renderConversations();
  conversationBusy = false;
  showConversationRail(false);
  selectViewPane("thread");
  clearConversation();
  byId("chat").hidden = true;
  byId("workspace-layout").hidden = true;
  byId("welcome").hidden = false;
  byId("welcome-text").textContent = prompt;
  byId("sign-in").hidden = dashboard;
  byId("retry-session").hidden = true;
  document.body.classList.remove("chat-session-checking");
  notifyHost("reauth");
}

function notifyHost(type, info = {}) {
  if (embedded && window.parent !== window) window.parent.postMessage({type: `luojia-assistant:${type}`, ...info}, location.origin);
}

let avatarTimer;
function expressAvatar(state) {
  clearTimeout(avatarTimer);
  const avatar = byId("conversation-avatar");
  if (avatar) avatar.dataset.aiExpression = state;
  if (state === "done" || state === "error") avatarTimer = setTimeout(() => expressAvatar("idle"), 2000);
  if (embedded) notifyHost("mascot", {state});
  else window.dispatchEvent(new CustomEvent("luojia:assistant-expression", {detail: state}));
}

function resumeDashboard() {
  let expires;
  try {
    expires = Number(sessionStorage.getItem(dashboardReturnKey));
    sessionStorage.removeItem(dashboardReturnKey);
  } catch {
    return false;
  }
  if (!Number.isFinite(expires) || expires <= Date.now()) return false;
  location.replace("/");
  return true;
}

function initializeDashboardPanel() {
  const chat = byId("chat");
  const interactive = [...document.querySelectorAll("dialog, details")];
  const attachments = byId("draft-attachments");
  let expanded = false;
  let overlay = false;
  const observer = new MutationObserver(() => {
    const next = !chat.hidden && (chat.dataset.empty === "false" || chat.dataset.pane !== "thread" ||
      !attachments.hidden);
    if (expanded !== next) {
      expanded = next;
      document.body.toggleAttribute("data-dashboard-expanded", expanded);
      notifyHost("dashboard-size", {expanded});
    }
    const open = !chat.hidden && !expanded && interactive.some((element) => element.open);
    if (overlay !== open) {
      overlay = open;
      document.body.toggleAttribute("data-dashboard-overlay", overlay);
      notifyHost("dashboard-overlay", {open});
    }
  });
  observer.observe(chat, {attributes: true, attributeFilter: ["data-empty", "data-pane", "hidden"]});
  observer.observe(attachments, {attributes: true, attributeFilter: ["hidden"]});
  for (const element of interactive) observer.observe(element, {attributes: true, attributeFilter: ["open"]});
  window.addEventListener("message", (event) => {
    if (event.origin !== location.origin || event.source !== window.parent ||
        event.data?.type !== "luojia-assistant:dashboard-dismiss") return;
    window.composerUI.closeDisclosures();
    for (const dialog of document.querySelectorAll("dialog[open]")) dialog.close();
  });
  byId("dashboard-new-chat").addEventListener("click", newConversation);
  const composerArea = byId("composer-area");
  new ResizeObserver(() => {
    if (!chat.hidden && !expanded) {
      const height = Math.ceil(composerArea.getBoundingClientRect().bottom);
      notifyHost("dashboard-height", {height});
    }
  }).observe(composerArea);
}

function humanSize(size) {
  if (size < 1024) return size + " B";
  if (size < 1024 * 1024) return Math.round(size / 1024) + " KiB";
  return (size / (1024 * 1024)).toFixed(1) + " MiB";
}

function updateAttachmentWriteNote() {
  byId("attachment-write-note").hidden = !files.length || byId("composer").dataset.agentMode === "read_only";
}

function renderFiles() {
  draftAttachments.replaceChildren();
  files.forEach((file, index) => {
    const chip = element("li", "cc-thumb");
    const source = window.composerUI.previewFor(file);
    if (source) {
      const picture = element("img");
      picture.alt = "";
      picture.src = source;
      chip.append(picture);
    }
    const label = element("strong", "", file.name || "附件");
    label.title = label.textContent;
    chip.append(label, element("span", "", file.id ? "已暂存" : humanSize(file.size)));
    const remove = button("×", () => {
      files = files.filter((_, at) => at !== index);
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

window.chatAttachments = { redraw: (file) => { if (files.includes(file)) renderFiles(); } };

function addFiles(selected) {
  if (message.readOnly || !selected.length) return;
  const combined = [...files, ...selected];
  if (combined.length > maxFiles || combined.reduce((sum, file) => sum + file.size, 0) > maxBytes) {
    feedback("notice", "每次最多添加 5 个附件，合计不超过 10 MiB。", true);
    return;
  }
  if (!files.length) attachmentContent.checked = true;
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
  exchange.tabIndex = -1;
  if (text || names?.length) {
    const bubble = element("div", "user-message");
    bubble.setAttribute("aria-label", "你的消息");
    if (text) bubble.append(element("p", "", text));
    if (names?.length) bubble.append(element("p", "message-files", "附件 · " + names.join("、")));
    if (conversation && text) {
      const actions = element("div", "user-message-actions");
      const edit = button("编辑并开启分支对话", () => void forkConversation(exchange));
      edit.dataset.branchAction = "edit";
      actions.append(edit);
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
  return context.slice(-6);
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
  const account = user;
  try {
    const blob = await request(path, { download: true });
    if (user !== account) return;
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
  for (const draft of drafts.values()) draft.files = draft.files.filter((item) => item.id !== id);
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

function teamRow(team) {
  const row = element("span");
  row.append(element("b", "", `${team.organization}/${team.name}`), ` · #${team.id}`);
  if (team.permission) row.append(` · ${permissionLabel(team.permission)}`);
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

function workflowRunRow(run) {
  const row = element("span");
  const title = run.display_title || `运行 #${run.number ?? run.id}`;
  if (typeof run.workflow_url === "string" && /^\/[A-Za-z0-9_.%-]+\/[A-Za-z0-9_.%-]+\/actions(?:\/runs\/[0-9]+)?$/.test(run.workflow_url)) {
    const link = element("a", "", title);
    link.href = run.workflow_url;
    row.append(link);
  } else {
    row.append(title);
  }
  row.append(` · ${run.conclusion || run.status}`);
  if (run.attempt > 0) row.append(` · 第 ${run.attempt} 次`);
  if (run.head_branch) row.append(` · ${run.head_branch}`);
  return row;
}

const publicationState = {
  pending: "待审核", approved: "已通过", rejected: "已驳回",
};
const staticReviewState = {
  not_requested: "未申请", queued: "已排队", running: "进行中", succeeded: "已完成",
  partial: "部分完成", blocked: "已暂停", failed: "失败", stale: "提交已更新", skipped: "已跳过",
};

function siteUserRow(user) {
  const row = element("span");
  row.append(element("b", "", user.login ?? ""));
  if (user.is_admin) row.append(" · 站点管理员");
  if (user.prohibit_login === true) row.append(" · 已禁用登录");
  else if (user.active === false) row.append(" · 未启用");
  return row;
}

function publishRequestRow(item) {
  const row = element("div");
  row.append(element("b", "", repositoryName(item.repository)),
    " · " + (publicationState[item.status] || item.status));
  row.append(versionLine("申请编号", item.id));
  if (item.commit_sha) row.append(versionLine("提交", item.commit_sha));
  if (item.analysis_status) row.append("静态审查 " + (staticReviewState[item.analysis_status] || item.analysis_status));
  return row;
}

function publishAnalysisDetail(report) {
  const details = element("div");
  details.append(versionLine("静态审查", staticReviewState[report.status] || report.status));
  if (report.commit) details.append(versionLine("审查提交", report.commit));
  if (report.error) details.append(element("p", "", String(report.error)));
  const result = report.result;
  if (!result) return details;
  const coverage = result.coverage;
  if (coverage) details.append(versionLine("文件覆盖", String(coverage.files ?? 0)),
    versionLine("未覆盖条目", String(coverage.excluded_entries ?? 0)));
  if (Array.isArray(result.findings) && result.findings.length) {
    details.append(dataList(result.findings, (finding) => {
      const item = element("div");
      item.append(element("b", "", finding.title), versionLine(finding.severity, `${finding.path}:${finding.line}`),
        element("p", "", finding.recommendation));
      return item;
    }));
  }
  return details;
}

function awardsDetail(awards) {
  const details = element("div");
  const rows = awards.awards || awards.claims || awards.cases;
  if (rows?.length) details.append(dataList(rows, (item) => {
    const description = [item.display_name, item.title, item.edition, item.outcome || item.state].filter(Boolean);
    return versionLine(`#${item.id}`, description.join(" · "));
  }));
  else if (awards.claim) details.append(versionLine("申报编号", awards.claim));
  else details.append(element("p", "", "暂无记录。"));
  if (awards.more) details.append(element("p", "", "还有更多奖项，可继续查看下一页。"));
  return details;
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
  if (action.runs?.length) fields.append(dataList(action.runs, workflowRunRow));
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
  if (action.teams?.length) fields.append(dataList(action.teams, teamRow));
  if (action.team) fields.append(teamRow(action.team));
  if (action.members?.length) fields.append(dataList(action.members, userRow));
  if (action.team_member) fields.append(versionLine(action.member ? "已添加" : "已移除", action.team_member.login));
  if (action.profile) fields.append(profileRow(action.profile));
  if (action.users?.length) fields.append(dataList(action.users, userRow));
  if (action.site_users?.length) fields.append(dataList(action.site_users, siteUserRow));
  if (action.code === "SITE_ADMIN_AUTH_REQUIRED") {
    const link = element("a", "", "连接站点管理权限");
    link.href = "/chat/admin/login";
    link.target = "_top";
    fields.append(link);
  }
  if (action.api?.detail) fields.append(apiDetail(action.api));
  if (action.publish_requests?.length) fields.append(dataList(action.publish_requests, publishRequestRow));
  if (action.publish_analysis) fields.append(publishAnalysisDetail(action.publish_analysis));
  if (action.awards_data) fields.append(awardsDetail(action.awards_data));
  if (action.upstream_sync) {
    const sync = action.upstream_sync;
    const states = {Queued: "已排队", Running: "同步中", Succeeded: "同步成功", Failed: "同步失败"};
    fields.append(versionLine("任务编号", sync.task_id),
      versionLine("任务状态", states[sync.status] ?? sync.status));
    if (sync.phase) fields.append(versionLine("当前阶段", sync.phase));
    if (sync.status === "Failed" && sync.code) fields.append(versionLine("失败原因", sync.code));
    if (sync.code === "UPSTREAM_AUTH_REQUIRED") {
      fields.append(element("p", "", "请通过仓库页面的一键同步表单提供上游读取凭据。"));
    }
    if (sync.status === "Failed" && sync.target_may_have_changed) {
      fields.append(element("p", "", "目标分支可能已更新，请先检查提交记录。"));
    }
  }
  if (action.branch) fields.append(versionLine("分支", action.branch));
  if (action.path) fields.append(versionLine("文件路径", action.path));
  if (action.type === "open_lfs_upload" && typeof action.directory === "string") {
    fields.append(versionLine("上传目录", action.directory || "仓库根目录"));
  }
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
  if (!action.runs?.length && typeof action.workflow_url === "string" && /^\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+\/actions(?:\/runs\/\d+)?$/.test(action.workflow_url)) {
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
  const officeLink = officePageLink(action);
  if (officeLink) controls.append(officeLink);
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

function officePageLink(action) {
  if (action.status !== "succeeded" || typeof action.branch !== "string") return null;
  let link;
  if (action.type === "open_office_document" && Number.isSafeInteger(action.repository?.id) &&
      action.repository.id > 0 && typeof action.path === "string") {
    const query = new URLSearchParams({ repository_id: action.repository.id, branch: action.branch, path: action.path });
    link = element("a", "", "打开 Office 文档");
    link.href = "/platform/office/editor?" + query;
  } else if (action.type === "open_lfs_upload" && action.repository && typeof action.directory === "string") {
    const query = new URLSearchParams({
      owner: action.repository.owner, repo: action.repository.name, branch: action.branch, directory: action.directory,
    });
    link = element("a", "", "打开 LFS 上传页");
    link.href = "/platform/lfs/upload?" + query;
  }
  if (link) link.target = "_top";
  return link ?? null;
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
  if (viewPane === "trajectory") renderTrajectoryPane();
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
  if (exchange === thread.lastElementChild) {
    expressAvatar(receipt.status === "processing" ? "thinking"
      : receipt.status === "succeeded" ? "done"
      : receipt.status === "failed" ? "error" : "idle");
  }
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
    if (receipt.next_step.type === "confirm_create" && !conversation?.archived) {
      const name = receipt.next_step.name;
      next.append(button("确认创建 " + name, () => confirmTurn(exchange, receipt, { name }, next), "primary"));
    }
    if (receipt.next_step.type === "approve_action") {
      renderApproval(next, exchange, receipt);
    }
    if (!conversation?.archived && !receipt.plan_mode &&
        receipt.actions.some((action) => ["AGENT_PERMISSION_DENIED", "WORKSPACE_WRITE_REQUIRED"].includes(action.code))) {
      next.append(retryOptionsButton(exchange, receipt));
    }
    if (next.childElementCount) reply.append(next);
  }
  const links = element("div", "action-links");
  if (receipt.status === "processing") {
    links.append(button("查看处理状态", () => refreshReceipt(exchange, receipt.turn_id)));
  }
  if (receipt.reply) links.append(button("复制回复", () => copy(receipt.reply, "回复")));
  links.append(button("复制回执", () => copy(JSON.stringify(receipt, null, 2), "回执")));
  reply.append(links);
  updateCostLine(exchange);
  if (exchange === thread.lastElementChild) previousTurn = receipt.turn_id;
  if (viewPane === "trajectory") renderTrajectoryPane();
  if (viewPane === "gallery") renderGalleryPane();
  if (wasFollowing) scrollToEnd();
  updateControls();
}

function retryOptionsButton(exchange, receipt) {
  const blocked = receipt.status === "failed";
  return button(blocked ? "打开权限设置并准备重试" : "打开权限设置", () => {
    if (agentModeOptions.disabled) return;
    if (blocked && !message.value.trim() && !files.length) {
      message.value = exchange.prompt ?? "";
      files = (receipt.attachments ?? exchange.stagedAttachments ?? [])
        .filter((item) => item.available !== false && !removedAttachments.has(item.id));
      if (files.length) attachmentContent.checked = false;
      renderFiles();
      window.composerUI.resize();
    }
    byId("composer-options").open = true;
    agentModeOptions.querySelector(":checked").focus();
  });
}

const approvalLabels = {
  lfs_attributes: "LFS 规则文件",
  upstream_url: "上游仓库", upstream_branch: "来源分支",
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
  method: "请求方法", query: "查询参数", target_number: "问题或合并请求编号",
  id: "编号", key: "公钥", kind: "类型", all: "包含已读", full_name: "全名",
  request_id: "申请编号", commit_sha: "提交 ID", ai_review: "将源码发给静态审查模型",
  review_destination: "源码发送地址", review_model: "静态审查模型", summary: "发布说明",
  administrator: "设为站点管理员", prohibit_login: "禁止登录",
  award_id: "奖项编号", case_id: "待办编号", display_name: "作品名",
  listed: "展示获奖卡片", public: "向访客公开展示", reason: "审核意见",
  location: "所在地", website: "网址", archived: "归档", default_branch: "默认分支", member: "设为团队成员",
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
  if (receipt.status !== "needs_confirmation" || conversation?.archived) return;
  const buttons = element("div", "approval-actions");
  buttons.append(
    button("批准执行", () => confirmTurn(exchange, receipt, { approval_id: id, decision: "approve" }, buttons), "primary"),
    button("拒绝", () => confirmTurn(exchange, receipt, { approval_id: id, decision: "deny" }, buttons)),
  );
  card.append(buttons);
  card.append(element("p", "field-note", "也可以发送「确认」或「取消」。"));
}

function stoppingTarget() {
  if (conversation?.archived) return null;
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
  if (busy || pending || conversationBusy || conversation?.archived || exchange.receipt !== receipt) return;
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
      return true;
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
  if (busy || send.disabled || viewPane !== "thread") return;
  const input = message.value.trim();
  const decision = /^(确认|批准)[。！!]?$/.test(input) ? "approve" :
    /^(取消|拒绝)[。！!]?$/.test(input) ? "deny" : null;
  if (!pending && !files.length && decision && waitingApproval()) {
    const exchange = thread.lastElementChild;
    const receipt = exchange?.receipt;
    const approvals = [...thread.children].filter((item) =>
      !item.inherited && item.receipt?.status === "needs_confirmation");
    const controls = exchange?.querySelector(".approval-actions");
    if (approvals.length !== 1 || approvals[0] !== exchange || !controls ||
        receipt?.next_step?.type !== "approve_action") {
      feedback("notice", "请先定位要处理的操作，再用该操作卡上的按钮确认。", true);
      return;
    }
    const current = generation;
    if (await confirmTurn(exchange, receipt, {approval_id: receipt.next_step.approval_id, decision}, controls) &&
        current === generation) {
      message.value = "";
      saveDraft();
      window.composerUI.resize();
      updateControls();
    }
    return;
  }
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
      const text = input || "暂存这些附件。";
      if (!conversation && !thread.childElementCount) {
        let entry;
        try {
          entry = await request("/conversations", { method: "POST", body: workspaceId === null ? {} : { workspace_id: workspaceId } });
        } catch (error) {
          if (current === generation) feedback("notice", errorText(error, "暂时无法创建对话。你的草稿仍然保留。"), true);
          return;
        }
        if (current !== generation) return;
        drafts.delete(null);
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
        agent_mode: effectiveAgentMode(),
        web_search: webSearch.value,
        context: modelContext(),
        plan: window.composerUI.plan,
        effort: window.composerUI.effort,
      };
      if (conversation) body.conversation_id = conversation.id;
      if (previousTurn) body.previous_turn_id = previousTurn;
      pending = { body, exchange };
      storeInFlight(body.request_id);
      message.value = "";
      files = [];
      drafts.delete(conversation?.id ?? null);
      attachmentContent.checked = true;
      window.composerUI.resize();
      renderFiles();
    }
    const { body, exchange } = pending;
    window.composerUI?.pet("thinking");
    expressAvatar("thinking");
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
    if (receipt.status === "processing" && exchange.stopRequested) void sendStop(exchange);
    void poll(exchange, receipt);
  } catch (error) {
    if (current !== generation) return;
    expressAvatar("error");
    if (pending) {
      if ([400, 403, 404, 413, 422].includes(error.status) ||
          ["conversation_archived", "conversation_turn_limit"].includes(error.message.toLowerCase())) {
        renderWaiting(pending.exchange, "本次发送失败", "failed");
        files = pending.exchange.stagedAttachments.filter((item) => item.available !== false);
        if (files.length) pending.exchange.querySelector(".response").append(stagedCard([...files]));
        message.value = pending.body.message;
        attachmentContent.checked = pending.body.attachment_content;
        window.composerUI.resize();
        if (!pending.exchange.turnId) pending.exchange.remove();
        updateLayout();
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
      if (!pending && viewPane === "thread" && !byId("chat").inert && document.activeElement === document.body) message.focus();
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
  updateSettings();
  setSettingsTab("connection");
}

function updateOnboarding() {
  if (!embedded && user) window.LuojiaOnboarding?.chatReady(user.login, Boolean(model?.has_key), showSettings);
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
  const account = user;
  settingsBusy = true;
  byId("save-model").disabled = true;
  byId("delete-model").disabled = true;
  feedback("settings-notice", "");
  try {
    const data = await request("/model", { method, body });
    if (user !== account) return;
    model = method === "PUT" ? data?.model ?? { ...modelFormPayload(), has_key: true,
      has_search_key: body.search_api_key === undefined ? model?.has_search_key : Boolean(body.search_api_key),
    } : null;
    updateActiveModel();
    byId("model-key").value = "";
    settings.close();
    feedback("notice", method === "PUT" ? "模型设置已保存。" : "已移除模型设置。");
    if (!pending) message.focus();
    if (method === "PUT") updateOnboarding();
  } catch (error) {
    if (user === account) feedback("settings-notice", errorText(error, "无法更新模型设置，请重试。"), true);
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
  const id = deepLink ?? selectedConversationId();
  if (id) {
    try {
      const detail = await request(conversationPath(id));
      if (current !== generation) return;
      restoreConversation(detail);
      if (detail.archived) {
        setArchiveView(true);
        return;
      }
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
      if (!deepLink || deepLink === selectedConversationId()) selectConversation(null);
    }
  }
  await restoreTurns();
}

async function refreshPageRepository() {
  if (!/^[1-9]\d{0,15}$/.test(pageRepositoryId ?? "")) return;
  const account = user;
  try {
    const result = await request(`/workspaces/${pageRepositoryId}`);
    if (user !== account) return;
    pageRepository = result.workspace;
    workspaces.set(pageRepository.id, pageRepository);
    renderWorkspace();
  } catch { /* The authenticated account may have lost access to the page repository. */ }
}

async function checkCurrentAccount({cover = true} = {}) {
  const account = user;
  if (!account) return false;
  if (cover) document.body.classList.add("chat-session-checking");
  try {
    const [native, session] = await Promise.all([window.LuojiaAssistant.readAccount(), request("/session")]);
    if (user !== account) return false;
    if (native !== String(account.id) || session?.user?.id !== account.id) {
      showSignedOut("当前账号已切换，请重新授权 AI 工作台。");
      return false;
    }
    return true;
  } catch {
    if (user === account) {
      showSignedOut("暂时无法核对账号，请重新连接。");
      byId("retry-session").hidden = false;
    }
    return false;
  } finally {
    if (cover) document.body.classList.remove("chat-session-checking");
  }
}

async function initialize() {
  const current = ++generation;
  let native;
  byId("retry-session").hidden = true;
  byId("welcome-text").textContent = "正在检查登录状态…";
  try {
    native = await window.LuojiaAssistant.readAccount();
    if (current !== generation) return;
    if (!native || (embedded && parentAccount !== native)) {
      showSignedOut(native ? "当前站点账号已变化，请刷新页面。" : undefined);
      if (native) byId("sign-in").hidden = true;
      return;
    }
    const session = await request("/session");
    if (current !== generation) return;
    if (native !== String(session.user.id)) {
      showSignedOut("正在核对当前珞珈开源账号…");
      if (dashboard && native === parentAccount) notifyHost("dashboard-session", {account: native});
      else if (!embedded) reconnectWorkbench(native);
      return;
    }
    if (!embedded && (resumeDashboard() || window.LuojiaAssistant.resume())) return;
    if (!embedded && resumeWorkbench(native)) return;
    user = session.user;
    csrfToken = session.csrf_token;
    byId("desktop-account-name").textContent = user.login;
    document.querySelector(".account-avatar").textContent = Array.from(user.login)[0]?.toUpperCase() ?? "";
    setAgentMode("read_only");
    try { notificationOrder = localStorage.getItem(storageKey() + ":notifications") === "1"; }
    catch { /* Use grouping when preferences cannot be stored. */ }
    restorePersonalPet();
    await Promise.all([
      loadModel(),
      dashboard ? null : restoreWorkspace(),
      window.composerUI.load(user),
    ]);
    if (!user || current !== generation) return;
    byId("welcome").hidden = true;
    byId("workspace-layout").hidden = false;
    byId("chat").hidden = false;
    showConversationRail(false);
    updateLayout();
    updateControls();
    window.composerUI.resize();
    void loadPrices();
    void refreshPageRepository();
    scrollToEnd();
    updateOnboarding();
  } catch (error) {
    if (current !== generation) return;
    if (error.status === 401) {
      showSignedOut(dashboard ? "正在同步珞珈开源登录状态…" : undefined);
      if (dashboard && native === parentAccount) notifyHost("dashboard-session", {account: native});
      else if (!embedded) reconnectWorkbench(native);
      return;
    }
    clearConversation();
    byId("welcome-text").textContent = "暂时无法连接工作台。";
    byId("retry-session").hidden = false;
  }
}

function reconnectWorkbench(account) {
  try {
    if (!account) return;
    const attempt = JSON.parse(sessionStorage.getItem(reconnectKey) ?? "null");
    if (attempt?.account === account && attempt.until > Date.now()) return;
    sessionStorage.setItem(reconnectKey, JSON.stringify({account, until: Date.now() + 120_000, conversation: deepLink}));
    byId("welcome-text").textContent = "正在连接当前账号…";
    byId("sign-in").hidden = true;
    location.replace("/chat/login");
  } catch { /* The explicit sign-in link remains available. */ }
}

function resumeWorkbench(account) {
  try {
    const attempt = JSON.parse(sessionStorage.getItem(reconnectKey) ?? "null");
    sessionStorage.removeItem(reconnectKey);
    if (deepLink || attempt?.account !== account || attempt.until <= Date.now()) return false;
    if (!attempt.conversation || !/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(attempt.conversation)) return false;
    location.replace("/chat/?conversation=" + attempt.conversation);
    return true;
  } catch {
    return false;
  }
}

function newConversation() {
  saveDraft();
  clearConversation();
  workspaceId = null;
  selectConversation(null);
  selectViewPane("thread");
  applyDraft(drafts.get(null));
  renderWorkspace();
  if (!dashboard) storeTurns([]);
  if (archiveView) setArchiveView(false);
  showConversationRail(false);
  message.focus();
}

let priceTable = null;
let viewPane = "thread";
let previousPane = "thread";
let capabilityView = "examples";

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
    item.append(button("定位到对话", () => jumpToExchange(exchange), "quiet turn-jump"));
    list.append(item);
  });
  pane.replaceChildren(...(list.childElementCount ? [list] : [element("p", "pane-empty", "还没有可展示的轮次。")]));
}

function estimateTokens(text) {
  let ascii = 0, other = 0;
  for (const char of text) char.codePointAt(0) < 128 ? ascii += 1 : other += 1;
  return Math.ceil(ascii / 4 + other);
}

function updateContextRing() {
  const ring = byId("cc-context-ring");
  const capacity = model?.context_window_tokens;
  const tokens = estimateTokens(message.value) +
    modelContext().reduce((total, item) => total + estimateTokens(item.content), 0);
  const percent = capacity ? Math.min(100, Math.round(100 * tokens / capacity)) : null;
  ring.style.setProperty("--context-percent", (percent ?? 0) + "%");
  const label = percent === null ? "查看上下文：模型容量未知" : `查看上下文：约占 ${percent}%`;
  ring.title = label;
  ring.setAttribute("aria-label", label);
}

byId("cc-context-ring").addEventListener("click", () => {
  selectViewPane("context");
  byId("tab-context").focus();
});

async function renderContextPane() {
  const pane = byId("pane-context");
  const draft = message.value.trim();
  const context = modelContext();
  const contextTokens = context.reduce((total, item) => total + estimateTokens(item.content), 0);
  const capacity = model?.context_window_tokens;
  const memoryRow = paneRow("随本轮发送的记忆", "正在读取…");
  const list = element("dl", "pane-details");
  list.append(
    paneRow("当前草稿", draft ? `${estimateTokens(draft)} Token` : "空"),
    paneRow("续谈上下文", `${context.length} 条 · 约 ${contextTokens} Token${window.composerUI.compaction ? "，另附早期摘要" : ""}`),
    paneRow("模型容量", capacity ? `${capacity.toLocaleString("zh-CN")} Token` : "模型目录未提供"),
    memoryRow,
    paneRow("待发送附件", files.length ? `${files.length} 个` : "无"),
    paneRow("模型", model?.model ?? "未配置"),
  );
  const controls = element("div");
  controls.id = "context-actions";
  if (conversation && !conversation.archived) {
    const compact = button("压缩较早的对话", async (event) => {
      await window.composerUI.changeCompaction("POST", event.currentTarget);
      if (pane.isConnected && viewPane === "context") void renderContextPane();
    });
    compact.disabled = !window.composerUI.canCompact();
    controls.append(compact);
    if (window.composerUI.compaction) {
      controls.append(button("取消压缩", async (event) => {
        await window.composerUI.changeCompaction("DELETE", event.currentTarget);
        if (viewPane === "context") void renderContextPane();
      }));
    }
    controls.append(element("span", "field-note", "从 5 轮对话开始，可将较早内容整理为摘要。"));
  }
  pane.replaceChildren(
    element("p", "pane-note", "文本 Token 按字符估算。附件、系统提示和工具结果由模型服务实际统计。"),
    list, controls,
  );
  try {
    const state = await request("/memory");
    memoryRow.lastElementChild.textContent = `${state.injection.entries} 条 / ${state.injection.chars} 字符`;
  } catch {
    memoryRow.lastElementChild.textContent = "读取失败";
  }
}

function renderGalleryPane() {
  const pane = byId("pane-gallery");
  const items = [];
  [...thread.querySelectorAll(".exchange")].forEach((exchange) => {
    items.push(...receiptAttachments(exchange.receipt));
  });
  for (const item of files) if (item.id) items.push(item);
  const seen = new Set();
  const grid = element("ul", "pane-grid");
  for (const item of items) {
    if (!item?.id || seen.has(item.id)) continue;
    seen.add(item.id);
    const cell = element("li", "pane-card");
    cell.append(element("p", "pane-row-title", item.name ?? "附件"));
    const unavailable = item.available === false || removedAttachments.has(item.id);
    cell.append(element("p", "pane-row-meta", unavailable ? "已过期或已移除"
      : Number.isFinite(item.size) ? humanSize(item.size) : "大小未知"));
    if (!unavailable) {
      cell.append(button("下载", () => downloadFile(attachmentPath(item.id), item.name), "quiet turn-jump"));
    }
    grid.append(cell);
  }
  pane.replaceChildren(...(grid.childElementCount ? [grid]
    : [element("p", "pane-empty", "这个对话还没有已发送或生成的附件。")]));
}

function showCapability(tab = capabilityView) {
  if (viewPane !== "tools") previousPane = viewPane;
  selectViewPane("tools");
  showConversationRail(false);
  void renderCapability(tab);
  byId("tools-" + tab).focus();
}

function leaveTools() {
  selectViewPane(previousPane);
  if (previousPane === "thread" && !conversation?.archived) message.focus();
  else if (previousPane === "thread") byId("restore-conversation").focus();
  else byId("tab-" + previousPane).focus();
}

async function renderCapability(tab) {
  capabilityView = tab;
  const usage = byId("desktop-usage");
  usage.hidden = tab !== "cost";
  for (const item of document.querySelectorAll(".capability-tabs [role=\"tab\"]")) {
    const selected = item.dataset.capability === tab;
    item.setAttribute("aria-selected", String(selected));
    item.tabIndex = selected ? 0 : -1;
  }
  const panel = byId("capability-body");
  panel.setAttribute("aria-labelledby", "tools-" + tab);
  const body = element("div");
  panel.replaceChildren(body);
  try {
    if (tab === "examples") renderExamples(body);
    else if (tab === "search") renderSearch(body);
    else {
      body.append(element("p", "pane-empty", "正在读取…"));
      if (tab === "memory") await renderMemory(body);
      else {
        void window.chatMetrics?.refresh({ force: true });
        await renderCost(body);
      }
    }
  } catch (error) {
    body.replaceChildren(
      element("p", "pane-empty", errorText(error, "暂时无法读取。")),
      button("重试", () => void renderCapability(tab)),
    );
  }
}

const starterMessages = {
  repositories: "请列出我能访问的仓库，并用一句话告诉我每个仓库的用途。",
  issues: "请列出这个仓库里还没解决的问题，简单说明每项要做什么。如果我还没指定仓库，先问我。",
  review: "请列出这个仓库里等待合并的改动，解释它们分别解决什么问题。如果我还没指定仓库，先问我。",
  attachment: "请总结我上传的附件，提取要点和待办事项。",
};

const taskExamples = [
  ["了解项目", [
    ["查找我的仓库", starterMessages.repositories],
    ["阅读项目说明", "请读一下这个仓库的 README，用新手能懂的话介绍用途和上手步骤。"],
    ["查看待处理问题", starterMessages.issues],
    ["了解待合并的改动", starterMessages.review],
  ]],
  ["开展协作", [
    ["建立私有仓库", "请帮我创建一个私有仓库。先问我仓库名和用途，再告诉我将创建什么。"],
    ["记录问题", "请在这个仓库新建一条问题。先向我确认标题、复现步骤和预期结果。"],
    ["修改文档", "请根据我的描述修改这个仓库的文档，并提交合并请求。先向我确认文件路径及要改的内容。"],
    ["评审改动", "请为这个仓库的合并请求整理一份评审意见。先问我编号，再列出改动、疑点和待确认事项。"],
    ["查看检查结果", "请查看这个仓库最新提交的检查结果，并解释失败项。"],
    ["查看发布记录", "请列出这个仓库最近的发布，并概括每个版本有哪些变化。"],
  ]],
  ["管理日常工作", [
    ["浏览未读通知", "请列出我的未读通知，并标出哪些需要我处理。"],
    ["查看我的星标", "请列出我加过星标的仓库。"],
    ["查看我的组织", "请列出我所属的组织，并告诉我当前账号在其中的角色。"],
    ["阅读附件", starterMessages.attachment, true],
  ]],
];

function useExample(prompt, attachment = false) {
  if (busy || pending || conversationBusy) {
    selectViewPane("thread");
    feedback("notice", "请先完成当前发送，再选用任务示例。");
    return;
  }
  if (conversation?.archived) newConversation();
  selectViewPane("thread");
  showConversationRail(false);
  if (message.value.trim()) {
    feedback("notice", "草稿仍在输入框。请先发送或清空草稿，再填入示例。");
  } else {
    message.value = prompt;
    window.composerUI.resize();
    if (attachment && !files.length) fileInput.click();
    updateControls();
  }
  message.focus();
}

function renderExamples(body) {
  const intro = element("p", "pane-note", "点一个任务，把示例填入输入框。你可以先改成自己的需求，再发送。涉及写入时，可在输入框选择权限，并在回执中核对后确认。");
  body.replaceChildren(intro);
  for (const [title, examples] of taskExamples) {
    const group = element("section", "example-group");
    const grid = element("div", "examples-grid");
    for (const [label, prompt, attachment] of examples) {
      const control = button("", () => useExample(prompt, attachment));
      const copy = element("span");
      copy.append(element("strong", "", label), element("small", "", prompt));
      const arrow = element("span", "starter-arrow", "↗");
      arrow.setAttribute("aria-hidden", "true");
      control.append(copy, arrow);
      grid.append(control);
    }
    group.append(element("h3", "", title), grid);
    body.append(group);
  }
}

async function renderMemory(body) {
  const state = await request("/memory");
  const form = element("form", "capability-form");
  const input = element("textarea", "capability-input");
  input.rows = 3;
  input.maxLength = state.limits.content;
  input.placeholder = "例如：回答先给结论，再给依据。";
  input.setAttribute("aria-label", "记忆内容");
  const kind = element("select", "capability-select");
  kind.setAttribute("aria-label", "记忆类型");
  for (const [value, label] of [["fact", "事实"], ["preference", "偏好"], ["context", "背景"]]) {
    const option = element("option", "", label);
    option.value = value;
    kind.append(option);
  }
  const submit = element("button", "primary", "添加记忆");
  submit.type = "submit";
  const status = element("p", "pane-row-meta",
    `最多 ${state.limits.entries} 条、单条 ${state.limits.content} 字符；每轮最多发送 ${state.limits.injected_entries} 条 / ${state.limits.injected_chars} 字符。`);
  status.setAttribute("role", "status");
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
    const change = async (event, method, patch) => {
      const control = event.currentTarget;
      control.disabled = true;
      try {
        await request("/memory/" + encodeURIComponent(entry.id), { method, body: patch });
        if (body.isConnected) await renderMemory(body);
      } catch (error) {
        status.textContent = errorText(error, "记忆更新失败，请重试。");
        control.disabled = false;
      }
    };
    actions.append(
      button(entry.pinned ? "取消置顶" : "置顶", (event) => change(event, "PATCH", { pinned: !entry.pinned })),
      button("删除", (event) => change(event, "DELETE")),
    );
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
  input.setAttribute("aria-label", "搜索关键词");
  const submit = element("button", "primary", "搜索");
  submit.type = "submit";
  const status = element("p", "pane-row-meta", "无需配置 Key，每天最多 60 次；需要全网结果请在模型设置里配置搜索服务。");
  const list = element("ul", "pane-list");
  status.setAttribute("role", "status");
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
  const periods = element("div", "capability-segments");
  periods.setAttribute("role", "group");
  periods.setAttribute("aria-label", "费用统计时间");
  const table = element("table", "pane-table");
  const summary = element("p", "pane-note", "金额按模型单价估算。");
  const status = element("p", "pane-note");
  status.setAttribute("role", "status");
  const rows = element("tbody");
  let latest = 0;
  const load = async (days) => {
    const run = ++latest;
    status.textContent = "正在读取估算费用…";
    table.hidden = true;
    for (const item of periods.children) item.setAttribute("aria-pressed", String(item.dataset.days === days));
    try {
      const state = await request("/cost?days=" + days);
      if (run !== latest || !body.isConnected) return;
      priceTable = state.prices ?? priceTable;
      summary.textContent = state.prices?.note ?? summary.textContent;
      rows.replaceChildren(...state.rows.map((row) => {
        const line = element("tr");
        line.append(
          element("td", "", `${row.provider} / ${row.model}`),
          element("td", "", String(row.calls)),
          element("td", "", row.priced ? money(row.total_cny) : "未收录单价"),
        );
        return line;
      }));
      table.hidden = !state.rows.length;
      status.textContent = state.calls ? `${state.calls} 次调用 · ≈ ${money(state.total_cny)}` : "这段时间还没有调用记录。";
    } catch (error) {
      if (run === latest) status.textContent = errorText(error, "读取费用失败，请重新选择时间。");
    }
  };
  for (const [days, label] of [["all", "全部"], ["30", "30 天"], ["7", "7 天"]]) {
    const control = button(label, () => void load(days));
    control.dataset.days = days;
    periods.append(control);
  }
  const head = element("thead");
  const headings = element("tr");
  for (const title of ["提供方 / 模型", "调用", "估算费用"]) {
    const cell = element("th", "", title);
    cell.scope = "col";
    headings.append(cell);
  }
  head.append(headings);
  table.append(head, rows);
  body.replaceChildren(periods, status, table, summary);
  await load("7");
}

function bindTabs(controls, select) {
  for (const [index, control] of controls.entries()) {
    control.addEventListener("click", () => select(control));
    control.addEventListener("keydown", (event) => {
      const steps = { ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: controls.length - 1 };
      if (!Object.hasOwn(steps, event.key)) return;
      event.preventDefault();
      const next = controls[(steps[event.key] + controls.length) % controls.length];
      select(next);
      next.focus();
    });
  }
}

byId("new-chat").addEventListener("click", newConversation);
byId("desktop-notifications-toggle").addEventListener("click", () => {
  notificationOrder = !notificationOrder;
  renderConversations();
  try { localStorage.setItem(storageKey() + ":notifications", notificationOrder ? "1" : "0"); }
  catch { /* The current sort still applies. */ }
});
byId("workspace-query").addEventListener("input", renderWorkspaceOptions);
byId("desktop-project-menu").addEventListener("toggle", (event) => {
  if (!event.currentTarget.open) return;
  byId("workspace-query").value = "";
  renderWorkspaceOptions();
  if (!workspacePage) void loadWorkspaces();
  byId("workspace-query").focus();
});
for (const id of ["composer-add-toggle", "desktop-project-toggle", "composer-options-toggle"]) {
  byId(id).addEventListener("click", (event) => {
    if (event.currentTarget.getAttribute("aria-disabled") === "true") event.preventDefault();
  });
}
byId("conversation-toggle").addEventListener("click", () => showConversationRail(true));
function closeRailFromControl() {
  showConversationRail(false);
  byId("conversation-toggle").focus();
}
byId("close-conversations").addEventListener("click", closeRailFromControl);
byId("rail-backdrop").addEventListener("click", closeRailFromControl);
byId("conversation-rail").addEventListener("keydown", (event) => {
  if (event.key === "Escape" && byId("workspace-layout").dataset.conversationsOpen === "true") {
    event.preventDefault();
    closeRailFromControl();
  }
});
mobileLayout.addEventListener("change", () => {
  const railFocused = byId("conversation-rail").contains(document.activeElement);
  showConversationRail(false);
  if (mobileLayout.matches && railFocused) byId("conversation-toggle").focus();
});
byId("archive-toggle").addEventListener("click", () => setArchiveView(true));
byId("rail-scope-active").addEventListener("click", () => setArchiveView(false));
bindTabs([...byId("session-tabs").querySelectorAll("[role=tab]")], (tab) => selectViewPane(tab.id.slice(4)));
bindTabs([...document.querySelectorAll("[data-capability]")], (tab) => void renderCapability(tab.dataset.capability));
byId("nav-capabilities").addEventListener("click", () => showCapability());
byId("show-task-examples").addEventListener("click", () => showCapability("examples"));
byId("leave-tools").addEventListener("click", leaveTools);
byId("conversation-search").addEventListener("input", updateHistorySearch);
byId("jump-to-approval").addEventListener("click", () => {
  const exchange = waitingApproval();
  if (exchange) jumpToExchange(exchange);
});
thread.addEventListener("scroll", updateApprovalShortcut, { passive: true });
byId("restore-conversation").addEventListener("click", () => void patchConversation({ archived: false }));
document.addEventListener("click", (event) => {
  const menu = byId("conversation-menu");
  if (menu.open && !menu.contains(event.target)) menu.open = false;
});
document.addEventListener("keydown", (event) => {
  const menu = byId("conversation-menu");
  if (event.key === "Escape" && menu.open) {
    event.preventDefault();
    menu.open = false;
    menu.querySelector("summary").focus();
  }
});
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
byId("desktop-model").addEventListener("click", showDesktopModels);
byId("desktop-model-query").addEventListener("input", filterDesktopModels);
byId("desktop-model-dialog").addEventListener("close", () => desktopModelController?.abort());
byId("desktop-model-close").addEventListener("click", () => byId("desktop-model-dialog").close());
byId("desktop-model-settings").addEventListener("click", () => {
  byId("desktop-model-dialog").close();
  showSettings();
});
byId("desktop-pet-settings")?.addEventListener("click", () => {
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
bindTabs(settingsTabs, (tab) => setSettingsTab(tab.dataset.settingsTab));
settings.addEventListener("close", () => {
  refreshDiscoveryState();
  byId("model-key").value = "";
  byId("search-key").value = "";
  byId("model-json").value = "";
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
byId("use-page-repository").addEventListener("click", () => {
  if (pageRepository) chooseWorkspace(pageRepository.id);
});
if (!embedded || dashboard) {
  window.addEventListener("pageshow", (event) => { if (event.persisted) void checkCurrentAccount(); });
  window.addEventListener("focus", () => {
    if (document.visibilityState === "visible") void checkCurrentAccount({cover: !dashboard});
  });
  document.addEventListener("visibilitychange", () => {
    if (!user) return;
    if (document.visibilityState === "hidden") document.body.classList.add("chat-session-checking");
    else void checkCurrentAccount();
  });
}
document.addEventListener("keydown", (event) => {
  if (!embedded || event.key !== "Escape" || event.defaultPrevented || document.querySelector("dialog[open]")) return;
  if (byId("workspace-layout").dataset.conversationsOpen === "true") {
    closeRailFromControl();
    return;
  }
  notifyHost("close");
});
if (embedded) document.addEventListener("click", (event) => {
  const link = event.target.closest?.("a[href]");
  if (!link || link.target || link.hasAttribute("download") || link.getAttribute("href").startsWith("#")) return;
  link.target = "_blank";
  link.relList.add("noopener");
});
byId("add-file").addEventListener("click", () => {
  window.composerUI.closeDisclosures();
  byId("composer-add-toggle").focus();
  fileInput.click();
});
fileInput.addEventListener("change", () => {
  addFiles([...fileInput.files]);
  fileInput.value = "";
});
for (const control of document.querySelectorAll("[data-starter]")) {
  control.addEventListener("click", () => {
    const choice = control.dataset.starter;
    useExample(starterMessages[choice], choice === "attachment");
  });
}
byId("composer").addEventListener("submit", sendMessage);
if (!embedded) {
  const hero = document.querySelector(".starter-heading");
  const canAnimateHero = window.matchMedia("(hover: hover) and (prefers-reduced-motion: no-preference)");
  const resetHero = () => {
    hero.style.removeProperty("--workbench-shift-x");
    hero.style.removeProperty("--workbench-shift-y");
    hero.style.removeProperty("--workbench-turn");
  };
  hero.addEventListener("pointermove", (event) => {
    if (!canAnimateHero.matches || event.pointerType !== "mouse") return;
    const bounds = hero.getBoundingClientRect();
    const x = (event.clientX - bounds.left) / bounds.width - .5;
    const y = (event.clientY - bounds.top) / bounds.height - .5;
    hero.style.setProperty("--workbench-shift-x", `${x * 17}px`);
    hero.style.setProperty("--workbench-shift-y", `${y * 13}px`);
    hero.style.setProperty("--workbench-turn", `${x * 12}deg`);
  }, {passive: true});
  hero.addEventListener("pointerleave", resetHero);
  canAnimateHero.addEventListener("change", resetHero);
}
stop.addEventListener("click", () => {
  const target = stoppingTarget();
  if (!target || target.stopRequested) return;
  target.stopRequested = true;
  updateControls();
  void sendStop(target);
});
agentModeOptions.addEventListener("change", () => {
  setAgentMode(agentMode.value);
  void window.composerUI.save({ permission: agentMode.value });
});
message.addEventListener("input", updateControls);
message.addEventListener("compositionstart", () => { composing = true; });
message.addEventListener("compositionend", () => { composing = false; });
message.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.shiftKey || event.isComposing || composing || event.keyCode === 229) return;
  event.preventDefault();
  if (!event.repeat && !send.disabled) byId("composer").requestSubmit(send);
});
if (dashboard) initializeDashboardPanel();
void initialize();
