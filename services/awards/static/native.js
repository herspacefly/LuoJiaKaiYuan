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
    if (nav.closest(".lj-navbar")) addTrophy(entry, "获奖看板");
    else entry.textContent = "获奖看板";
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
    addTrophy(entry, "获奖");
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

  function addTrophy(entry, label) {
    const namespace = "http://www.w3.org/2000/svg";
    const icon = document.createElementNS(namespace, "svg");
    icon.setAttribute("viewBox", "0 0 16 16");
    icon.setAttribute("width", "16");
    icon.setAttribute("height", "16");
    icon.setAttribute("aria-hidden", "true");
    icon.setAttribute("class", "svg octicon");
    const path = document.createElementNS(namespace, "path");
    path.setAttribute("d", "M5 2h6v4a3 3 0 0 1-6 0ZM5 3.5H2v1.75A2.75 2.75 0 0 0 4.75 8h.5M11 3.5h3v1.75A2.75 2.75 0 0 1 11.25 8h-.5M8 9v5M5.5 14h5");
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", "currentColor");
    path.setAttribute("stroke-width", "1.4");
    path.setAttribute("stroke-linecap", "round");
    path.setAttribute("stroke-linejoin", "round");
    icon.append(path);
    entry.append(icon, " ", label);
  }
})();
