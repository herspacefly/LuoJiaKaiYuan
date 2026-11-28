/* Same-origin widget. Credentials stay in memory; only task IDs/keys use sessionStorage. */
(() => {
  "use strict";
  const bootstrap =
    typeof document !== "undefined"
      ? document.currentScript ||
        document.querySelector("script[data-luojia-sync-repo]")
      : null;
  function toast(doc, text, failed = false) {
    const node = doc.createElement("div");
    node.className = `ui ${failed ? "negative" : "positive"} message`;
    Object.assign(node.style, {
      position: "fixed",
      top: "1rem",
      right: "1rem",
      zIndex: "10000",
      maxWidth: "min(90vw, 32rem)",
    });
    node.setAttribute("role", "status");
    node.setAttribute("aria-live", "polite");
    node.textContent = text;
    doc.body.append(node);
    doc.defaultView.setTimeout(() => node.remove(), 10000);
  }
  function credentialsDialog(doc) {
    return new Promise((resolve) => {
      const dialog = doc.createElement("dialog");
      const form = doc.createElement("form");
      const title = doc.createElement("h3");
      title.textContent = "配置本次同步授权";
      form.append(title);
      const help = doc.createElement("p");
      help.textContent =
        "平台 Token 需要 read:user、write:repository 权限；上游 Token 只用于读取源库。凭据仅保留在当前页面内存，不写浏览器存储。";
      form.append(help);
      const inputs = [];
      for (const label of [
        "平台读写 Token（必填）",
        "上游只读 Token（公开源可留空）",
      ]) {
        const wrapper = doc.createElement("label");
        wrapper.textContent = label;
        const input = doc.createElement("input");
        input.type = "password";
        input.autocomplete = "off";
        wrapper.append(input);
        form.append(wrapper);
        inputs.push(input);
      }
      const domainLabel = doc.createElement("label");
      domainLabel.textContent = "上游令牌适用域名（需与仓库来源一致）";
      const domain = doc.createElement("input");
      domain.type = "text";
      domain.value = "github.com";
      domainLabel.append(domain);
      form.append(domainLabel);
      inputs[0].required = true;
      const submit = doc.createElement("button");
      submit.type = "submit";
      submit.textContent = "授权并同步";
      const cancel = doc.createElement("button");
      cancel.type = "button";
      cancel.textContent = "取消";
      form.append(submit, cancel);
      dialog.append(form);
      doc.body.append(dialog);
      function finish(value) {
        inputs.forEach((input) => {
          input.value = "";
        });
        dialog.remove();
        resolve(value);
      }
      cancel.onclick = () => finish(null);
      dialog.addEventListener("cancel", (event) => {
        event.preventDefault();
        finish(null);
      });
      form.onsubmit = (event) => {
        event.preventDefault();
        if (!inputs[0].value) return;
        finish({
          platformToken: inputs[0].value,
          upstreamToken: inputs[1].value,
          upstreamHost: domain.value.trim(),
        });
      };
      if (dialog.showModal) dialog.showModal();
      else dialog.setAttribute("open", "");
    });
  }
  function mountSyncFork({
    document: doc,
    container,
    repoId,
    apiBase = "",
    credentialsProvider = () => credentialsDialog(doc),
    fetchImpl = doc.defaultView.fetch.bind(doc.defaultView),
    pollMs = 2000,
  }) {
    if (!Number.isSafeInteger(repoId) || repoId <= 0)
      throw new Error("仓库 ID 无效");
    if (
      new URL(apiBase || "/", doc.defaultView.location.href).origin !==
      doc.defaultView.location.origin
    )
      throw new Error("同步 API 必须同源");
    if (container.querySelector("[data-sync-fork]")) return () => {};
    const button = doc.createElement("button");
    button.type = "button";
    button.className = "ui small button";
    button.title = "同步仓库默认分支，不改写其他分支";
    button.dataset.syncFork = "true";
    button.textContent = "同步更新（Sync Fork）";
    container.append(button);
    let busy = false,
      stopped = false,
      creds,
      inflight;
    let fallback = {};
    let storage;
    try {
      storage = doc.defaultView.sessionStorage;
    } catch {
      // Some privacy policies throw on the getter itself, before getItem.
    }
    const key = `luojia-sync:${repoId}`;
    function safe(value) {
      let text = String(value || "");
      for (const token of [creds?.platformToken, creds?.upstreamToken])
        if (token) text = text.split(token).join("***");
      return text;
    }
    function read() {
      if (!storage) return fallback;
      try {
        const raw = storage.getItem(key);
        if (raw === null) return fallback;
        const value = JSON.parse(raw);
        if (
          !value ||
          typeof value !== "object" ||
          Array.isArray(value) ||
          Object.keys(value).some(
            (name) => !["taskId", "requestKey"].includes(name),
          ) ||
          (value.taskId !== undefined &&
            (typeof value.taskId !== "string" ||
              !/^[A-Za-z0-9_-]{20,100}$/.test(value.taskId))) ||
          (value.requestKey !== undefined &&
            (typeof value.requestKey !== "string" ||
              !/^[A-Za-z0-9_-]{16,100}$/.test(value.requestKey)))
        ) {
          clear();
          return fallback;
        }
        return value;
      } catch {
        storage = undefined;
        return fallback;
      }
    }
    function save(value) {
      fallback = value;
      try {
        storage?.setItem(key, JSON.stringify(value));
      } catch {
        storage = undefined;
      }
    }
    function clear() {
      fallback = {};
      try {
        storage?.removeItem(key);
      } catch {
        storage = undefined;
      }
    }
    async function api(path, options = {}) {
      const controller = new doc.defaultView.AbortController();
      inflight = controller;
      const timer = doc.defaultView.setTimeout(() => controller.abort(), 20000);
      try {
        const response = await fetchImpl(apiBase + path, {
          ...options,
          credentials: "omit",
          signal: controller.signal,
          headers: {
            Authorization: "Bearer " + creds.platformToken,
            "Content-Type": "application/json",
            ...options.headers,
          },
        });
        let body;
        try {
          body = await response.json();
        } catch {
          throw new Error("同步接口返回了无效响应");
        }
        if (!response.ok) {
          const error = new Error(body.message || "同步请求失败");
          error.terminal = response.status < 500;
          error.status = response.status;
          throw error;
        }
        return body;
      } finally {
        doc.defaultView.clearTimeout(timer);
        inflight = undefined;
      }
    }
    button.addEventListener("click", async () => {
      // Set immediately, before awaiting credentials or HTTP: debounce duplicate clicks.
      if (busy || stopped) return;
      busy = true;
      button.disabled = true;
      button.setAttribute("aria-busy", "true");
      button.textContent = "同步中…";
      try {
        if (!creds) creds = await credentialsProvider();
        if (!creds || stopped) return;
        let state = read();
        if (!state.taskId) {
          state.requestKey ||= doc.defaultView.crypto.randomUUID();
          save(state);
          const accepted = await api(`/api/repos/${repoId}/sync`, {
            method: "POST",
            headers: { "Idempotency-Key": state.requestKey },
            body: JSON.stringify({
              upstream_token: creds.upstreamToken || "",
              upstream_host: creds.upstreamHost || "github.com",
            }),
          });
          if (
            typeof accepted.task_id !== "string" ||
            !/^[A-Za-z0-9_-]{20,100}$/.test(accepted.task_id)
          )
            throw new Error("任务编号无效");
          state.taskId = accepted.task_id;
          save(state);
        }
        const deadline = Date.now() + 95 * 60 * 1000;
        let failures = 0;
        while (!stopped) {
          let task;
          try {
            task = await api(
              `/api/tasks/${encodeURIComponent(state.taskId)}/status`,
            );
            failures = 0;
          } catch (error) {
            if (error.terminal || ++failures > 3) throw error;
            await new Promise((resolve) =>
              doc.defaultView.setTimeout(resolve, pollMs * failures),
            );
            continue;
          }
          if (task.status === "Succeeded" || task.status === "Failed") {
            clear();
            toast(doc, safe(task.message), task.status === "Failed");
            if (task.status === "Failed" && task.error_log) {
              const details = doc.createElement("details");
              const summary = doc.createElement("summary");
              summary.textContent = "同步诊断（已脱敏）";
              const pre = doc.createElement("pre");
              pre.textContent = safe(task.error_log);
              details.append(summary, pre);
              container.append(details);
            }
            return;
          }
          button.textContent = `同步中…（${task.phase || task.status}）`;
          if (Date.now() > deadline)
            throw new Error(
              "查询超时；服务端任务可能仍在运行。刷新后重新授权可继续查询。",
            );
          await new Promise((resolve) =>
            doc.defaultView.setTimeout(resolve, pollMs),
          );
        }
      } catch (error) {
        // A polling/network error is not proof that the server job failed.
        if (error.status === 404) clear(); // Stale/other-account task must not trap this tab forever.
        const retained = read().taskId
          ? "任务记录已保留，可重新授权查询。"
          : "未确认任务已受理，可修正授权后重试。";
        if (!stopped) toast(doc, `${safe(error.message)}。${retained}`, true);
        creds = undefined;
      } finally {
        busy = false;
        button.disabled = false;
        button.removeAttribute("aria-busy");
        button.textContent = "同步更新（Sync Fork）";
      }
    });
    const dispose = () => {
      stopped = true;
      creds = undefined;
      inflight?.abort();
      button.remove();
    };
    doc.defaultView.addEventListener("pagehide", dispose, { once: true });
    return dispose;
  }
  async function autoMount(doc) {
    if (!doc.querySelector(".repository.file.list")) return;
    const base =
      bootstrap?.dataset.appSubUrl || doc.defaultView.config?.appSubUrl || "";
    const parts = doc.defaultView.location.pathname
      .slice(base.length)
      .split("/")
      .filter(Boolean);
    if (parts.length !== 2) return;
    const nativeId = Number(bootstrap?.dataset.luojiaSyncRepo);
    if (Number.isSafeInteger(nativeId) && nativeId > 0) {
      if (
        bootstrap.dataset.archived === "true" ||
        bootstrap.dataset.mirror === "true"
      )
        return;
      const container =
        doc.querySelector(".repo-buttons") ||
        doc.querySelector(".repo-header .flex-text-block:last-child") ||
        doc.querySelector(".repository .ui.container");
      if (container)
        mountSyncFork({ document: doc, container, repoId: nativeId });
      return;
    }
    const endpoint = `${base}/api/v1/repos/${encodeURIComponent(parts[0])}/${encodeURIComponent(parts[1])}`;
    try {
      const response = await doc.defaultView.fetch(endpoint, {
        credentials: "same-origin",
      });
      if (!response.ok) return;
      const repo = await response.json();
      if (!repo.permissions?.push || repo.archived || repo.mirror) return;
      const container =
        doc.querySelector(".repo-buttons") ||
        doc.querySelector(".repository .ui.container");
      if (container)
        mountSyncFork({ document: doc, container, repoId: repo.id });
    } catch {
      /* Native repository remains usable when extension is unavailable. */
    }
  }
  if (typeof window !== "undefined")
    window.LuoJiaSyncFork = { mount: mountSyncFork };
  if (
    typeof document !== "undefined" &&
    !document.currentScript?.hasAttribute("data-manual")
  ) {
    if (document.readyState === "loading")
      document.addEventListener("DOMContentLoaded", () => autoMount(document));
    else autoMount(document);
  }
  if (typeof module !== "undefined")
    module.exports = { mountSyncFork, credentialsDialog };
})();
