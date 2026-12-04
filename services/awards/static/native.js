(() => {
  "use strict";

  const script = document.currentScript;
  const base = script.dataset.awards;
  const repo = script.dataset.repository;
  const account = script.dataset.repositoryAccount;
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
    if (/^[1-9]\d{0,15}$/.test(account || "") && Number.isSafeInteger(Number(account))
        && typeof window.HTMLDialogElement?.prototype.showModal === "function") {
      linkApplication(entry, url);
    }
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

  function linkApplication(entry, url) {
    const returnKey = "luojia-awards:repository-return:" + repo + ":" + account;
    const css = element("link");
    css.rel = "stylesheet";
    css.href = base + "/static/native.css?v=2";
    document.head.append(css);
    entry.setAttribute("aria-haspopup", "dialog");

    const dialog = element("dialog", "", "lj-repository-awards");
    const header = element("header");
    const heading = element("h2", "仓库获奖");
    heading.id = "lj-repository-awards-title";
    dialog.setAttribute("aria-labelledby", heading.id);
    const close = element("button", "关闭", "ui small button");
    close.type = "button";
    header.append(heading, close);
    const repository = element("p", "", "lj-awards-meta");
    const status = element("p", "", "lj-awards-status");
    status.setAttribute("role", "status");
    const form = element("form", "", "ui form");
    form.hidden = true;
    const search = input("search");
    search.placeholder = "按赛事、奖项或主办单位筛选";
    const select = element("select", "", "ui dropdown");
    select.name = "award";
    select.required = true;
    const name = input("text", "display_name", 100);
    name.required = true;
    const link = input("url", "link", 1500);
    link.placeholder = "https://";
    const file = input("file", "file");
    file.accept = ".pdf,.png,.jpg,.jpeg";
    const explanation = element("textarea");
    explanation.name = "explanation";
    explanation.rows = 2;
    explanation.maxLength = 1600;
    const proofRule = element("p", "", "lj-awards-meta");
    const linkField = labeled("官方公示链接", link);
    const fileField = labeled("证书文件（PDF、PNG、JPEG，最多 5 MB）", file);
    const submit = element("button", "提交给赛事审核人员", "ui primary button");
    submit.type = "submit";
    form.append(labeled("查找赛事", search), labeled("赛事及奖项", select), labeled("作品展示名", name),
      proofRule, linkField, fileField, labeled("作品与仓库的关系（选填）", explanation), submit);

    const records = element("details", "", "lj-awards-records");
    records.hidden = true;
    const summary = element("summary", "本仓库的申报记录");
    const claimList = element("ul");
    records.append(summary, claimList);
    const footer = element("footer");
    const suggestion = element("a", "建议收录赛事");
    suggestion.href = base + "/suggest";
    const manage = element("a", "管理已申报奖项");
    manage.href = url;
    footer.append(suggestion, manage);
    dialog.append(header, repository, status, form, records, footer);
    document.body.append(dialog);

    let csrf;
    let originalName;
    let options = [];
    let claims = [];
    let active;
    let sending = false;
    let requestId = 0;
    const proofRules = {
      either: "请提供公示链接或证书文件，至少提供一种。",
      link: "请提供官方公示链接。",
      file: "请上传获奖证书文件。",
      both: "请提供官方公示链接并上传获奖证书。",
    };

    function awardLabel(award) {
      return [award.event, award.edition, award.track, award.award].filter(Boolean).join(" · ");
    }

    function renderClaims() {
      claimList.replaceChildren(...claims.map(claim => {
        const row = element("li");
        row.append(element("span", awardLabel(claim)), element("span", claim.status, "lj-awards-pill"));
        return row;
      }));
      summary.textContent = "本仓库的申报记录（" + claims.length + "）";
      records.hidden = claims.length === 0;
    }

    function updateChoice() {
      const previous = active;
      active = options.find(award => String(award.id) === select.value);
      if (previous?.edition_id !== active?.edition_id || !name.value) {
        name.value = active?.display_name ?? originalName;
      }
      name.readOnly = Boolean(active?.display_name);
      linkField.hidden = fileField.hidden = proofRule.hidden = !active;
      link.required = active?.evidence === "link" || active?.evidence === "both";
      file.required = active?.evidence === "file" || active?.evidence === "both";
      proofRule.textContent = active
        ? [proofRules[active.evidence], active.requirements].filter(Boolean).join(" ") : "";
      submit.disabled = sending || !active;
    }

    function renderChoices() {
      const words = search.value.trim().toLowerCase().split(/\s+/);
      const previous = select.value;
      const matches = options.filter(award => {
        const haystack = [awardLabel(award), award.unit].join(" ").toLowerCase();
        return words.every(word => haystack.includes(word));
      });
      const placeholder = new Option(matches.length ? "选择奖项" : "未找到符合条件的奖项", "");
      select.replaceChildren(placeholder, ...matches.map(award =>
        new Option(awardLabel(award) + "（" + award.unit + "）" + (award.proof_for ? " · 补交证明" : ""), String(award.id))));
      if (matches.some(award => String(award.id) === previous)) select.value = previous;
      updateChoice();
    }

    async function sessionRequest(body) {
      if (!window.LuojiaAssistant && document.readyState === "loading") {
        await new Promise(resolve => document.addEventListener("DOMContentLoaded", resolve, {once: true}));
      }
      const actual = await window.LuojiaAssistant?.readAccount();
      if (actual !== account) throw new Error("珞珈开源账号已变更，请刷新仓库页面。");
      const response = await fetch(url + "/application.json", {
        method: body ? "POST" : "GET",
        body,
        headers: {Accept: "application/json", "X-Luojia-Account": account},
        credentials: "same-origin",
        cache: "no-store",
        redirect: "error",
      });
      const data = await response.json().catch(() => null);
      if (!response.ok || !data) {
        const error = new Error(data?.error || "暂时无法连接获奖服务，请稍后重试。");
        error.status = response.status;
        throw error;
      }
      return data;
    }

    async function open(resumed = false) {
      if (dialog.open) return;
      dialog.showModal();
      const current = ++requestId;
      form.hidden = records.hidden = true;
      csrf = null;
      repository.textContent = "";
      status.textContent = "正在读取本仓库可申报的赛事…";
      try {
        const data = await sessionRequest();
        if (current !== requestId || !dialog.open) return;
        csrf = data.csrf;
        originalName = data.repository.name;
        repository.textContent = data.repository.full_name;
        claims = data.claims;
        options = data.options;
        form.reset();
        active = undefined;
        form.hidden = options.length === 0;
        status.textContent = options.length ? "提交后可在这里继续填报其他赛事。" : "目前没有更多可申报的奖项。";
        renderClaims();
        renderChoices();
        if (!form.hidden) search.focus();
      } catch (error) {
        if (current !== requestId || !dialog.open) return;
        if (error.status === 401 && !resumed) {
          status.textContent = "正在接续珞珈开源账号…";
          const login = new URL(base + "/auth/login", location.origin);
          login.searchParams.set("account", account);
          login.searchParams.set("next", url + "/return");
          try {
            sessionStorage.setItem(returnKey, JSON.stringify({href: location.href, until: Date.now() + 5 * 60_000}));
          } catch { /* The OAuth callback can still reopen the repository root. */ }
          location.assign(login.href);
        } else {
          status.textContent = error.message;
        }
      }
    }

    entry.addEventListener("click", event => {
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      void open();
    });
    close.addEventListener("click", () => dialog.close());
    dialog.addEventListener("close", () => {
      requestId++;
      entry.focus();
    });
    dialog.addEventListener("cancel", event => {
      if (sending) event.preventDefault();
    });
    search.addEventListener("input", renderChoices);
    select.addEventListener("change", updateChoice);

    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (sending || !csrf || !active) return;
      if (file.files[0]?.size > 5 * 1024 * 1024) {
        status.textContent = "证书文件上限为 5 MB。";
        return;
      }
      if (!link.value.trim() && !file.files.length) {
        status.textContent = "请至少填写一条公示链接或上传一个证书文件。";
        link.focus();
        return;
      }
      const submission = new FormData(form);
      submission.set("csrf", csrf);
      const selected = active;
      if (selected.proof_for) submission.set("proof_for", selected.proof_for);
      const displayName = name.value.trim();
      sending = close.disabled = submit.disabled = true;
      form.inert = true;
      status.textContent = "正在提交申报和证明…";
      try {
        const claim = await sessionRequest(submission);
        claims = [claim, ...claims.filter(record => record.id !== claim.id)];
        options = options.filter(award => award.id !== selected.id);
        for (const award of options) {
          if (award.edition_id === selected.edition_id) award.display_name = displayName;
        }
        form.reset();
        active = undefined;
        renderClaims();
        renderChoices();
        records.open = true;
        form.hidden = options.length === 0;
        status.textContent = options.length
          ? "申报已提交，等待审核。你可以继续填报其他赛事。" : "申报已提交，等待审核。";
      } catch (error) {
        status.textContent = error.status === 401 ? "获奖会话已过期。请重新打开申报后再提交材料。" : error.message;
      } finally {
        form.inert = sending = close.disabled = false;
        submit.disabled = !active;
        if (!active) (form.hidden ? summary : search).focus();
      }
    });

    const pageUrl = new URL(location.href);
    if (pageUrl.searchParams.get("awards") === "application") {
      pageUrl.searchParams.delete("awards");
      // The callback supplies the authorized repository root; tab state can only narrow it to a subpage.
      try {
        const saved = sessionStorage.getItem(returnKey);
        sessionStorage.removeItem(returnKey);
        const previous = JSON.parse(saved || "null");
        if (previous?.until > Date.now()) {
          const target = new URL(previous.href);
          target.searchParams.delete("awards");
          if (target.origin === pageUrl.origin && target.href !== pageUrl.href
              && (target.pathname === pageUrl.pathname || target.pathname.startsWith(pageUrl.pathname + "/"))) {
            target.searchParams.set("awards", "application");
            location.replace(target.href);
            return;
          }
        }
      } catch { /* A missing or corrupt return falls back to the repository root. */ }
      history.replaceState(history.state, "", pageUrl);
      void open(true);
    }
  }

  function element(tag, label, className) {
    const result = document.createElement(tag);
    if (label) result.textContent = label;
    if (className) result.className = className;
    return result;
  }

  function input(type, name, limit) {
    const result = element("input");
    result.type = type;
    if (name) result.name = name;
    if (limit) result.maxLength = limit;
    return result;
  }

  function labeled(label, control) {
    const field = element("label", "", "lj-awards-field");
    field.append(element("span", label), control);
    return field;
  }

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
