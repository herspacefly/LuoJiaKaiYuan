/* 输入框控制层：目标模式、权限与计划模式、推理深度、模型标签、上下文圆环、
   附件缩略图、上下文压缩与像素宠物。设置保存在账号里，宠物与压缩按对话存在前端
   状态中，其它模块通过 window.composerUI 读取本轮要用的取值。 */
(() => {
  "use strict";

  const byId = (id) => document.getElementById(id);
  const dock = byId("cc-dock");
  const form = byId("composer");
  if (!dock || !form) return;

  const message = byId("message");
  const effortButton = byId("cc-effort");
  const targetButton = byId("cc-target");
  const permissionButton = byId("cc-permission");
  const addButton = byId("cc-add");
  const agentMode = byId("agent-mode");
  const webSearch = byId("web-search");
  const fileInput = byId("file-input");
  const stats = byId("cc-stats");
  const petBox = byId("cc-pet");
  const mascotHost = byId("cc-mascot");
  const personalPet = byId("desktop-personal-pet");
  const compactBanner = byId("cc-compact");
  const compactText = byId("cc-compact-text");

  const TARGET_LABELS = { computer: "AI 控制电脑", workspace: "只改工作区", chat: "只对话" };
  const PERMISSION_LABELS = { read_only: "只读", workspace: "工作区读写", full: "完全权限" };
  const EFFORT_LABELS = { minimal: "Minimal", low: "Low", medium: "Medium", high: "High", maximal: "Max" };
  const PETS = ["crab", "deepy", "whalegirl", "off"];

  const state = {
    target: "computer",
    permission: "full",
    effort: "high",
    plan: false,
    pet: "crab",
    compaction: null,
    conversationId: null,
    player: null,
    ready: false,
  };

  const menus = {
    target: { panel: byId("cc-target-menu"), button: targetButton },
    permission: { panel: byId("cc-permission-menu"), button: permissionButton },
    add: { panel: byId("cc-add-menu"), button: addButton },
    effort: { panel: byId("cc-effort-menu"), button: effortButton },
    pet: { panel: byId("cc-pet-menu"), button: null },
  };

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  }

  /* ---------- 菜单 ---------- */

  function closeMenus(except) {
    for (const [name, menu] of Object.entries(menus)) {
      if (name === except || !menu.panel) continue;
      menu.panel.hidden = true;
      menu.button?.setAttribute("aria-expanded", "false");
    }
    if (except !== "add") byId("desktop-project-menu")?.removeAttribute("open");
  }

  function openMenu(name) {
    const menu = menus[name];
    if (!menu?.panel) return;
    const wasHidden = menu.panel.hidden;
    closeMenus(name);
    if (!wasHidden) {
      menu.panel.hidden = true;
      menu.button?.setAttribute("aria-expanded", "false");
      return;
    }
    menu.panel.hidden = false;
    menu.button?.setAttribute("aria-expanded", "true");
    /* 浮层贴着触发按钮的左下角；右侧那一组靠右对齐。 */
    const box = menu.button ?? targetButton;
    const anchor = box.getBoundingClientRect();
    const dockBox = dock.getBoundingClientRect();
    menu.panel.style.position = "absolute";
    menu.panel.style.top = "auto";
    if (name === "effort") {
      menu.panel.style.right = "0px";
      menu.panel.style.left = "auto";
      menu.panel.style.bottom = (dockBox.bottom - anchor.top + 8) + "px";
    } else {
      menu.panel.style.left = Math.max(0, anchor.left - dockBox.left) + "px";
      menu.panel.style.right = "auto";
      menu.panel.style.bottom = (dockBox.bottom - anchor.bottom + 8) + "px";
    }
    const first = menu.panel.querySelector("button:not([disabled])");
    first?.focus({ preventScroll: true });
  }

  function toggleMenu(name) {
    const menu = menus[name];
    if (!menu?.panel) return;
    if (menu.panel.hidden) openMenu(name);
    else closeMenus();
  }

  function markChecked(panel, attribute, value) {
    if (!panel) return;
    for (const item of panel.querySelectorAll("button[" + attribute + "]")) {
      item.setAttribute("aria-checked", String(item.getAttribute(attribute) === value));
    }
  }

  /* ---------- 设置同步 ---------- */

  function applyTarget(value) {
    state.target = value;
    byId("cc-target-label").textContent = TARGET_LABELS[value] || TARGET_LABELS.computer;
    targetButton.dataset.mode = value;
    markChecked(menus.target.panel, "data-value", value);
  }

  function applyPermission(value) {
    state.permission = value;
    byId("cc-permission-label").textContent = PERMISSION_LABELS[value] || PERMISSION_LABELS.full;
    markChecked(menus.permission.panel, "data-value", value);
    if (agentMode.value !== value) {
      agentMode.value = value;
      agentMode.dispatchEvent(new Event("change", { bubbles: true }));
    }
  }

  function applyEffort(value) {
    state.effort = value;
    effortButton.dataset.effort = value;
    effortButton.textContent = EFFORT_LABELS[value] || EFFORT_LABELS.high;
    markChecked(menus.effort.panel, "data-value", value);
  }

  function applyPlan(value) {
    state.plan = value === true;
    byId("cc-plan").setAttribute("aria-checked", String(state.plan));
    perPermission();
  }

  function perPermission() {
    /* 计划模式只读，两个提示入口共用同一段说明。 */
    byId("agent-mode-note").textContent = state.plan
      ? "计划模式下只读取仓库并给出步骤，不会执行任何改动。"
      : "可查询、读取和比较仓库。任务需要时，账号可读的公开或私有仓库内容会发给所选模型。";
  }

  function applyPet(value) {
    state.pet = PETS.includes(value) ? value : "crab";
    markChecked(menus.pet.panel, "data-value", state.pet);
    mountPet();
  }

  function syncWebSearch() {
    markChecked(menus.add.panel, "data-web", webSearch.value);
  }

  function save(patch) {
    state.ready = false;
    fetch("/platform/api/v1/chat/composer", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patch),
    }).then((response) => {
      if (!response.ok) throw new Error("save failed");
      state.ready = true;
    }).catch(() => {
      state.ready = true;
      feedback("设置暂时无法保存，本次会话仍然生效。");
    });
  }

  function feedback(text, isError) {
    const notice = byId("notice");
    if (!notice) return;
    notice.textContent = text || "";
    notice.dataset.error = isError ? "true" : "false";
  }

  /* ---------- 宠物 ---------- */

  function mountPet() {
    const personal = personalPet && !personalPet.hidden && personalPet.getAttribute("src");
    if (state.pet === "off" || personal) {
      if (mascotHost) mascotHost.replaceChildren();
      petBox.hidden = !personal;
      return;
    }
    petBox.hidden = false;
    if (!window.LuoJiaMascot || !mascotHost) {
      petBox.hidden = true;
      return;
    }
    try {
      if (!state.player) {
        state.player = window.LuoJiaMascot.create(mascotHost, { pet: state.pet });
        state.player.onPoke = () => {
          const current = state.player;
          if (!current) return;
          current.setState(current.pet === "crab" ? "tickle" : "happy");
        };
      } else {
        state.player.setPet(state.pet);
      }
    } catch {
      petBox.hidden = true;
    }
  }

  function pet(name) {
    try {
      state.player?.setState(name);
    } catch {
      /* 动画缺帧不影响对话。 */
    }
  }

  /* 个人宠物（用户自己的 GIF）优先于内置角色。 */
  function watchPersonalPet() {
    if (!personalPet) return;
    const update = () => {
      const personal = !personalPet.hidden && personalPet.getAttribute("src");
      if (personal) {
        mascotHost?.replaceChildren();
        petBox.hidden = false;
      } else {
        mountPet();
      }
    };
    new MutationObserver(update).observe(personalPet, { attributes: true, attributeFilter: ["src", "hidden"] });
  }

  /* ---------- 附件缩略图 ---------- */

  const previews = new Map();

  function previewFor(file) {
    if (file.id) return "/platform/api/v1/chat/attachments/" + encodeURIComponent(file.id) + "/preview";
    if (previews.has(file)) return previews.get(file);
    return null;
  }

  function rememberPreview(file) {
    if (!file || file.id || !file.type || !file.type.startsWith("image/")) return;
    if (previews.has(file)) return;
    const reader = new FileReader();
    reader.onload = () => {
      previews.set(file, String(reader.result));
      window.chatAttachments?.redraw();
    };
    reader.readAsDataURL(file);
  }

  /* ---------- 压缩上下文 ---------- */

  function renderCompaction() {
    const value = state.compaction;
    compactBanner.hidden = !value;
    if (!value) return;
    const saved = Number(value.tokens_before || 0) - Number(value.tokens_after || 0);
    compactText.textContent = "已压缩 " + value.turn_count + " 轮对话，约省下 " + Math.max(0, saved) + " Token";
  }

  async function compact() {
    if (!state.conversationId) {
      feedback("先完成一轮对话，再压缩上下文。", true);
      return;
    }
    const button = byId("cc-compact");
    button.disabled = true;
    try {
      const response = await fetch("/platform/api/v1/chat/conversations/" + encodeURIComponent(state.conversationId) + "/compaction",
        { method: "POST" });
      const result = await response.json();
      if (!response.ok) {
        feedback(result?.error?.code === "NOTHING_TO_COMPACT" ? "这段对话还不够长，暂时不需要压缩。" : "压缩失败，请稍后再试。", true);
        return;
      }
      state.compaction = result.compaction;
      renderCompaction();
      feedback("已压缩较早的对话，后续提问会带上这段摘要。");
      pet("compacting");
    } catch {
      feedback("压缩失败，请稍后再试。", true);
    } finally {
      button.disabled = false;
    }
  }

  async function clearCompaction() {
    if (!state.conversationId) return;
    state.compaction = null;
    renderCompaction();
    try {
      await fetch("/platform/api/v1/chat/conversations/" + encodeURIComponent(state.conversationId) + "/compaction",
        { method: "DELETE" });
    } catch {
      /* 清理失败时前端已经不再使用摘要，刷新后会重新读回。 */
    }
  }

  /* ---------- 会话用量 ---------- */

  let statsTimer = null;

  function formatCompact(value) {
    const number = Number(value);
    if (!Number.isFinite(number) || number <= 0) return "0";
    if (number >= 1e9) return (number / 1e9).toFixed(1) + "B";
    if (number >= 1e6) return (number / 1e6).toFixed(1) + "M";
    if (number >= 1e3) return (number / 1e3).toFixed(1) + "K";
    return String(number);
  }

  async function refreshStats() {
    if (!state.conversationId) {
      stats.hidden = true;
      state.compaction = null;
      renderCompaction();
      return;
    }
    try {
      const response = await fetch("/platform/api/v1/chat/conversations/" + encodeURIComponent(state.conversationId) + "/stats");
      if (!response.ok) return;
      const data = await response.json();
      state.compaction = data.compaction || null;
      renderCompaction();
      const parts = [];
      if (data.cost_cny) parts.push("本会话 ¥" + Number(data.cost_cny).toFixed(4));
      if (typeof data.cache_hit === "number") parts.push("命中 " + data.cache_hit + "%");
      parts.push("输入 " + formatCompact(data.input_tokens));
      if (data.cached_tokens) parts.push("缓存 " + formatCompact(data.cached_tokens));
      parts.push("输出 " + formatCompact(data.output_tokens));
      stats.textContent = parts.join(" · ");
      stats.hidden = parts.length === 0;
      window.chatMetrics?.reported({
        input_tokens: data.input_tokens,
        cached_tokens: data.cached_tokens,
        output_tokens: data.output_tokens,
      });
    } catch {
      /* 统计失败不影响输入。 */
    }
  }

  function scheduleStats() {
    clearTimeout(statsTimer);
    statsTimer = setTimeout(() => void refreshStats(), 400);
  }

  /* ---------- 初始化 ---------- */

  function bindMenus() {
    targetButton.addEventListener("click", () => toggleMenu("target"));
    permissionButton.addEventListener("click", () => toggleMenu("permission"));
    addButton.addEventListener("click", () => toggleMenu("add"));
    effortButton.addEventListener("click", () => toggleMenu("effort"));
    byId("cc-pick-pet").addEventListener("click", () => {
      closeMenus("pet");
      const menu = menus.pet.panel;
      menu.hidden = false;
      const dockBox = dock.getBoundingClientRect();
      menu.style.position = "absolute";
      menu.style.right = "8px";
      menu.style.left = "auto";
      menu.style.bottom = (dockBox.bottom - byId("cc-add").getBoundingClientRect().bottom + 8) + "px";
      menu.querySelector("button")?.focus({ preventScroll: true });
    });

    menus.target.panel.addEventListener("click", (event) => {
      const item = event.target.closest("button[data-value]");
      if (!item) return;
      applyTarget(item.dataset.value);
      save({ target: state.target });
      closeMenus();
      targetButton.focus();
    });

    menus.permission.panel.addEventListener("click", (event) => {
      const plan = event.target.closest("#cc-plan");
      if (plan) {
        applyPlan(!state.plan);
        save({ plan: state.plan });
        return;
      }
      const item = event.target.closest("button[data-value]");
      if (!item) return;
      applyPermission(item.dataset.value);
      save({ permission: state.permission });
      closeMenus();
      permissionButton.focus();
    });

    menus.effort.panel.addEventListener("click", (event) => {
      const item = event.target.closest("button[data-value]");
      if (!item) return;
      applyEffort(item.dataset.value);
      save({ effort: state.effort });
      closeMenus();
      effortButton.focus();
    });

    menus.add.panel.addEventListener("click", (event) => {
      const web = event.target.closest("button[data-web]");
      if (web) {
        webSearch.value = web.dataset.web;
        webSearch.dispatchEvent(new Event("change", { bubbles: true }));
        syncWebSearch();
        return;
      }
      if (event.target.closest("#cc-compact")) {
        closeMenus();
        void compact();
        return;
      }
      if (event.target.closest("#cc-pick-pet")) return;
    });

    menus.pet.panel.addEventListener("click", (event) => {
      if (event.target.closest("#cc-pet-upload")) {
        closeMenus();
        byId("desktop-pet-dialog")?.showModal?.();
        return;
      }
      const item = event.target.closest("button[data-value]");
      if (!item) return;
      applyPet(item.dataset.value);
      save({ pet: state.pet });
      closeMenus();
      petBox.focus({ preventScroll: true });
    });

    document.addEventListener("click", (event) => {
      if (dock.contains(event.target)) return;
      closeMenus();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeMenus();
    });

    /* 侧栏的“选择工作区”按钮也应把加号菜单打开。 */
    byId("desktop-add-project")?.addEventListener("click", () => {
      const panel = menus.add.panel;
      panel.hidden = false;
      addButton.setAttribute("aria-expanded", "true");
      closeMenus("add");
    });
  }

  function bindComposer() {
    byId("cc-compact-clear").addEventListener("click", () => void clearCompaction());

    /* 粘贴：图片或文件都走内联附件通路。 */
    message.addEventListener("paste", (event) => {
      const items = [...(event.clipboardData?.items || [])];
      const files = items.filter((item) => item.kind === "file").map((item) => item.getAsFile()).filter(Boolean);
      if (!files.length) return;
      event.preventDefault();
      const transfer = new DataTransfer();
      for (const file of files) transfer.items.add(file);
      fileInput.files = transfer.files;
      fileInput.dispatchEvent(new Event("change", { bubbles: true }));
    });

    /* 双击宠物换一只，键盘 R 也可以。 */
    petBox.addEventListener("click", () => {
      const current = state.player;
      if (!current) return;
      pet(current.pet === "crab" ? "tickle" : "happy");
    });
    petBox.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        petBox.click();
      }
      if (event.key.toLowerCase() === "r") {
        event.preventDefault();
        const next = PETS[(PETS.indexOf(state.pet) + 1) % PETS.length];
        applyPet(next);
        save({ pet: next });
      }
    });
    petBox.addEventListener("contextmenu", (event) => {
      event.preventDefault();
      closeMenus("pet");
      menus.pet.panel.hidden = false;
    });

    const grow = () => {
      message.style.height = "auto";
      message.style.height = Math.min(message.scrollHeight, 220) + "px";
    };
    message.addEventListener("input", grow);
    grow();

    /* 与 chat.js 的单向联动：它同步控件状态时，这里跟着更新外观。 */
    agentMode.addEventListener("change", () => {
      if (state.permission !== agentMode.value) applyPermission(agentMode.value);
    });
    webSearch.addEventListener("change", syncWebSearch);
  }

  async function load() {
    try {
      const response = await fetch("/platform/api/v1/chat/composer");
      if (!response.ok) return;
      const data = await response.json();
      const settings = data.settings || {};
      applyTarget(settings.target);
      applyPermission(settings.permission);
      applyEffort(settings.effort);
      applyPlan(settings.plan === true);
      applyPet(settings.pet);
      state.ready = true;
    } catch {
      applyTarget("computer");
      applyPermission("full");
      applyEffort("high");
      applyPet("crab");
    }
  }

  /* chat.js 切换对话后调用，用来重新读取用量与压缩状态。 */
  function conversationChanged(id) {
    state.conversationId = id || null;
    scheduleStats();
  }

  window.composerUI = {
    get effort() { return state.effort; },
    get plan() { return state.plan === true; },
    get target() { return state.target; },
    get permission() { return state.permission; },
    get compaction() { return state.compaction; },
    get model() { return null; },
    pet,
    conversationChanged,
    refreshStats,
    scheduleStats,
    previewFor,
    rememberPreview,
  };

  /* 就绪页才显示项目与模式胶囊；两者都跟着既有控件走。 */
  function syncChips() {
    const box = byId("cc-chips");
    if (!box) return;
    box.hidden = byId("chat")?.dataset.empty !== "true";
    const project = byId("desktop-project-label")?.textContent?.trim();
    byId("cc-chip-project-label").textContent = project || "选择工作区";
    const mode = byId("cc-permission-label")?.textContent?.trim();
    byId("cc-chip-mode-label").textContent = state.plan ? "计划模式" : mode || "标准模式";
  }

  byId("cc-chip-project").addEventListener("click", () => {
    const panel = menus.add.panel;
    panel.hidden = false;
    addButton.setAttribute("aria-expanded", "true");
    closeMenus("add");
  });

  whitenChips();
  function whitenChips() {
    const chat = byId("chat");
    if (chat) new MutationObserver(syncChips).observe(chat, { attributes: true, attributeFilter: ["data-empty"] });
  }

  bindMenus();
  bindComposer();
  watchPersonalPet();
  syncWebSearch();
  syncChips();
  void load();
  window.addEventListener("beforeunload", () => state.player?.destroy?.());
})();
