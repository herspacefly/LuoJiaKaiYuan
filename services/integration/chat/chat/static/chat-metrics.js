(() => {
  "use strict";

  const panel = document.getElementById("desktop-usage");
  const trigger = document.getElementById("desktop-context-trigger");
  const details = document.getElementById("desktop-context-details");
  const integer = new Intl.NumberFormat(document.documentElement.lang);
  const compact = new Intl.NumberFormat(document.documentElement.lang, { notation: "compact", maximumFractionDigits: 1 });
  const safeNumber = (value) => Number.isSafeInteger(value) && value >= 0;
  const tabs = [["overview", "概览"], ["models", "模型"]];
  const ranges = [["all", "全部"], ["30", "30 天"], ["7", "7 天"]];

  let view = "overview";
  let period = "all";
  let metrics = null;
  let loading = null;

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  }

  function controls(items, className, label, select) {
    const group = node("div", className);
    group.setAttribute("role", "group");
    group.setAttribute("aria-label", label);
    for (const [key, text] of items) {
      const button = node("button", null, text);
      button.type = "button";
      button.dataset.key = key;
      button.addEventListener("click", () => select(key));
      group.append(button);
    }
    return group;
  }

  const tabControls = controls(tabs, "usage-tabs", "用量视图", (key) => {
    view = key;
    updateControls();
    if (metrics) render();
  });
  const periodControls = controls(ranges, "usage-ranges", "统计时间", (key) => {
    if (period === key) return;
    period = key;
    metrics = null;
    void refresh();
  });
  const header = node("div", "usage-header");
  header.append(tabControls, periodControls);
  const content = node("div", "usage-content");
  const status = node("p", "usage-status");
  status.setAttribute("role", "status");
  panel?.append(header, status, content);

  function updateControls() {
    for (const [group, key] of [[tabControls, view], [periodControls, period]]) {
      for (const button of group.children) button.setAttribute("aria-pressed", String(button.dataset.key === key));
    }
  }

  function count(value) {
    return safeNumber(value) ? integer.format(value) : "—";
  }

  function stat(label, value, title) {
    const entry = node("div", "usage-stat");
    const description = node("dt", null, label);
    if (title) description.title = title;
    entry.append(description, node("dd", null, value));
    return entry;
  }

  function heatmap(days) {
    const map = node("div", "usage-heatmap");
    if (!days.length) return map;
    map.setAttribute("role", "img");
    map.setAttribute("aria-label", `最近 ${days.length} 天的消息活动，${days.filter((day) => day.turns > 0).length} 天有发送记录`);
    const weekday = new Date(days[0].date + "T00:00:00Z").getUTCDay();
    for (let index = 0; index < (weekday + 6) % 7; index += 1) {
      map.append(node("span", "usage-day usage-day-placeholder"));
    }
    for (const day of days) {
      const cell = node("span", "usage-day");
      cell.dataset.level = day.turns >= 8 ? 4 : day.turns >= 4 ? 3 : day.turns >= 2 ? 2 : day.turns;
      cell.title = `${day.date} · ${count(day.turns)} 次发送`;
      map.append(cell);
    }
    return map;
  }

  function overview(data) {
    const { summary } = data;
    const stats = node("dl", "usage-summary");
    const hour = safeNumber(summary.peak_hour) ? String(summary.peak_hour).padStart(2, "0") + ":00" : "—";
    const tokens = safeNumber(summary.tokens) ? compact.format(summary.tokens) : summary.calls ? "—" : "0";
    stats.append(
      stat("会话数", count(summary.conversations), period === "all" ? "含已归档对话" : "这段时间发过消息的对话"),
      stat("消息数", count(summary.messages), "已发送消息、助手正文和澄清问题"),
      stat("Token 总量", tokens, safeNumber(summary.tokens) ? count(summary.tokens) + " Token" : "仅统计服务提供方回传的数据"),
      stat("活跃天数", count(summary.active_days)),
      stat("高峰时段", hour, "按发送时间统计，使用北京时间"),
      stat("最常用模型", summary.model?.model || "—", summary.model?.provider),
    );
    return [stats, heatmap(data.activity)];
  }

  function modelTable(models) {
    if (!models.length) return node("p", "usage-note", "这段时间还没有模型调用记录。");
    const table = node("table", "usage-models");
    const head = table.createTHead().insertRow();
    for (const title of ["模型", "调用", "输入 Token", "输出 Token"]) {
      const heading = node("th", null, title);
      heading.scope = "col";
      head.append(heading);
    }
    const body = table.createTBody();
    for (const item of models) {
      const row = body.insertRow();
      const label = node("th", null, item.model);
      label.scope = "row";
      label.title = item.provider;
      row.append(label);
      for (const value of [item.calls, item.reported_calls ? item.input_tokens : null, item.reported_calls ? item.output_tokens : null]) {
        row.append(node("td", null, count(value)));
      }
    }
    return table;
  }

  function render() {
    const { summary, models } = metrics;
    const note = period === "all"
      ? `Token 保留最近 ${metrics.token_retention_days} 天，采用模型服务回传的数据。`
      : "Token 采用这段时间内模型服务回传的数据。";
    const coverage = summary.calls ? ` ${count(summary.reported_calls)} / ${count(summary.calls)} 次调用回传了 Token。` : "";
    content.replaceChildren(...(view === "overview" ? overview(metrics) : [modelTable(models)]),
      node("p", "usage-note", note + coverage));
  }

  async function refresh({ force = false } = {}) {
    if (!panel || document.body.dataset.view !== "desktop") return;
    updateControls();
    panel.hidden = false;
    if (!force && (metrics?.period === period || loading?.period === period)) return;
    loading?.controller.abort();
    const current = { controller: new AbortController(), period };
    loading = current;
    if (!metrics) content.replaceChildren();
    status.hidden = false;
    status.replaceChildren("正在读取使用情况…");
    try {
      const response = await fetch("/platform/api/v1/chat/metrics?days=" + period, { signal: current.controller.signal });
      if (!response.ok) throw new Error("usage request failed");
      const result = await response.json();
      if (loading !== current) return;
      metrics = result;
      status.hidden = true;
      render();
    } catch {
      if (loading !== current) return;
      const retry = node("button", "quiet", "重试");
      retry.type = "button";
      retry.addEventListener("click", () => void refresh({ force: true }));
      status.replaceChildren("暂时无法读取使用情况。 ", retry);
    } finally {
      if (loading === current) loading = null;
    }
  }

  function estimate(text) {
    let ascii = 0;
    let other = 0;
    for (const char of text) {
      if (char.codePointAt(0) < 128) ascii += 1;
      else other += 1;
    }
    return Math.ceil(ascii / 4 + other);
  }

  const SVG_NS = "http://www.w3.org/2000/svg";

  /* 上下文圆环：灰盘加一段绿色弧，和输入框右侧的百分比一起读。 */
  function ring(percent) {
    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", "0 0 16 16");
    svg.setAttribute("aria-hidden", "true");
    const plate = document.createElementNS(SVG_NS, "circle");
    plate.setAttribute("cx", "8");
    plate.setAttribute("cy", "8");
    plate.setAttribute("r", "6.4");
    plate.setAttribute("fill", "#e8e6e5");
    svg.append(plate);
    const arc = document.createElementNS(SVG_NS, "circle");
    arc.setAttribute("cx", "8");
    arc.setAttribute("cy", "8");
    arc.setAttribute("r", "6.4");
    arc.setAttribute("fill", "none");
    arc.setAttribute("stroke", "#46784e");
    arc.setAttribute("stroke-width", "4.2");
    arc.setAttribute("transform", "rotate(-90 8 8)");
    const circumference = 2 * Math.PI * 6.4;
    const used = Math.max(0, Math.min(100, percent)) / 100;
    arc.setAttribute("stroke-dasharray", (circumference * used) + " " + (circumference * (1 - used)));
    svg.append(arc);
    return svg;
  }

  let sessionStats = null;

  function context({ message = "", context = [], model = null, reported = null } = {}) {
    if (!trigger || !details) return;
    const tokens = estimate(message) + context.reduce((total, entry) => total + estimate(entry.content), 0);
    const bounded = model && safeNumber(model.context_window_tokens) && model.context_window_tokens > 0;
    const percent = bounded ? Math.min(100, Math.round(tokens * 100 / model.context_window_tokens)) : 0;
    trigger.replaceChildren(ring(percent), node("span", null, bounded ? percent + "%" : "—"));
    trigger.setAttribute("aria-label", bounded
      ? `上下文已用 ${percent}%，当前草稿与续谈约 ${count(tokens)} Token`
      : "上下文用量");
    if (!model) {
      details.replaceChildren(node("p", null, "配置模型后可查看上下文用量。"));
      return;
    }
    details.replaceChildren(node("p", null, `当前草稿及续谈文本约 ${count(tokens)} Token`));
    if (bounded) {
      const progress = node("progress");
      progress.max = model.context_window_tokens;
      progress.value = Math.min(tokens, model.context_window_tokens);
      progress.setAttribute("aria-label", "当前文本占已知模型容量的比例");
      details.append(progress, node("p", null, `已知模型容量 ${count(model.context_window_tokens)} Token`));
    } else {
      details.append(node("p", null, "当前模型的容量未提供。"));
    }
    if (reported?.provider === model.provider && reported.model === model.model && safeNumber(reported.input_tokens)) {
      details.append(node("p", null, `本对话中模型最近实报输入 ${count(reported.input_tokens)} Token`));
    }
    details.append(node("p", "usage-note", "系统提示、附件和工具结果会在发送后计入实报用量。"));
  }

  function reset() {
    loading?.controller.abort();
    loading = null;
    metrics = null;
    view = "overview";
    period = "all";
    if (panel) panel.hidden = true;
    content.replaceChildren();
    status.replaceChildren();
    if (trigger?.parentElement?.tagName === "DETAILS") trigger.parentElement.open = false;
    context();
    updateControls();
  }

  function reported(stats) {
    sessionStats = stats && typeof stats === "object" ? stats : null;
    if (!details || !sessionStats) return;
    const summary = node("p", "usage-note",
      `本会话累计输入 ${count(sessionStats.input_tokens)} Token，其中缓存 ${count(sessionStats.cached_tokens)}，输出 ${count(sessionStats.output_tokens)}。`);
    details.append(summary);
  }

  reset();
  window.chatMetrics = { refresh, context, reset, reported };
})();
