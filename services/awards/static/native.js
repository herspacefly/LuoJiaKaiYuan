(() => {
  const script = document.currentScript;
  const base = script.dataset.awards;
  const repo = script.dataset.repository;
  const nav = document.querySelector("#navbar .navbar-left");
  if (nav && !nav.querySelector("[data-awards-nav]")) {
    const entry = document.createElement("a");
    entry.href = base + "/";
    entry.className = "item";
    entry.dataset.awardsNav = "true";
    entry.textContent = "获奖看板";
    nav.append(entry);
    const inbox = document.createElement("a");
    inbox.href = base + "/inbox";
    inbox.className = "item";
    if (document.querySelector('a[href$="/user/logout"]')) {
      fetch(base + "/inbox/status.json", { credentials: "same-origin" }).then(response => {
        if (response.ok) return response.json();
      }).then(state => {
        if (!state?.unread) return;
        inbox.textContent = "获奖待办";
        const count = document.createElement("span");
        count.className = "ui small label notification_count";
        count.textContent = state.unread > 99 ? "99+" : state.unread;
        inbox.append(count);
        nav.append(inbox);
      }).catch(() => { /* The awards page remains accessible via the board link. */ });
    }
  }
  if (!/^\d+$/.test(repo || "")) return;
  const url = base + "/repository/" + repo;
  const repoNav = document.querySelector(".repository overflow-menu .overflow-menu-items, overflow-menu .overflow-menu-items");
  if (repoNav && !repoNav.querySelector("[data-awards-repo]")) {
    const entry = document.createElement("a");
    entry.href = url;
    entry.className = "item";
    entry.dataset.awardsRepo = "true";
    entry.textContent = "获奖";
    repoNav.insertBefore(entry, repoNav.querySelector(".item-flex-space"));
  }
  const visibility = document.querySelector("#visibility-repo-modal form");
  if (!visibility) return;
  const helper = document.createElement("div");
  helper.className = "ui warning message";
  const awards = document.createElement("a");
  awards.href = url + "#display-settings";
  awards.textContent = "前往获奖设置撤榜";
  helper.append("继续切换会保留已展示的获奖卡片。若希望同时撤榜，请先", awards, "。");
  visibility.before(helper);
  fetch(url + "/visibility.json", { credentials: "same-origin" }).then(response => {
    if (response.ok) return response.json();
  }).then(state => {
    if (state?.listed === 0) helper.remove();
  }).catch(() => { /* Keep the reminder while award status is unavailable. */ });
})();
