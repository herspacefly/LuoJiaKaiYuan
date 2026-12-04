const byId = id => document.getElementById(id);
const board = byId("award-board");
const scene = byId("scene");
const catalog = byId("edition-list");
const projectList = byId("project-list");
const inspector = byId("inspector");
const list = byId("award-list");
const search = byId("event-search");
const year = byId("year-filter");
const award = byId("rank-filter");
const verified = byId("verified-only");
const query = new URLSearchParams(location.search);
const statusNames = {
  self: "自报 · 未核验", supplement: "自报 · 未核验", pending: "待核验", verified: "已核验",
};

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function button(text, className, action) {
  const node = element("button", text, className);
  node.type = "button";
  node.addEventListener("click", action);
  return node;
}

function link(text, href) {
  const node = element("a", text);
  node.href = href;
  return node;
}

function avatar(node, project) {
  const fallback = [...project.name][0] || "奖";
  if (!project.avatar) {
    node.textContent = fallback;
    return;
  }
  const image = element("img");
  image.alt = "";
  image.loading = "lazy";
  image.src = project.avatar;
  image.addEventListener("error", () => { node.textContent = fallback; }, { once: true });
  node.append(image);
}

function storedMode() {
  try { return localStorage.getItem("luojia-awards-view") === "2d" ? "2d" : "3d"; }
  catch { return "3d"; }
}

let mode = ["2d", "3d"].includes(query.get("view")) ? query.get("view") : storedMode();
let current;
let displayed = [];
let sceneView;
let unavailable = false;
let selected;
let pending;
let showLimit = 30;
verified.checked = query.get("verified") === "1";

function updateUrl(changes) {
  const url = new URL(location.href);
  for (const [key, value] of Object.entries(changes)) {
    if (value) url.searchParams.set(key, value);
    else url.searchParams.delete(key);
  }
  history.replaceState(null, "", url);
}

function message(text, { demo = false, signin = false } = {}) {
  byId("board-message").hidden = !text;
  byId("board-message-text").textContent = text;
  const demoLink = byId("board-empty-actions");
  if (demoLink) demoLink.hidden = !demo;
  byId("board-sign-in").hidden = !signin;
}

function markProject() {
  for (const row of board.querySelectorAll("[data-project]")) {
    row.setAttribute("aria-pressed", String(Number(row.dataset.project) === selected));
  }
  sceneView?.select(selected);
}

function clearInspector() {
  selected = undefined;
  inspector.hidden = true;
  inspector.replaceChildren();
  markProject();
}

function inspect(project, reveal = true) {
  selected = project.id;
  const fragment = byId("project-template").content.cloneNode(true);
  avatar(fragment.querySelector(".avatar"), project);
  fragment.querySelector("h3").textContent = project.name;
  fragment.querySelector(".dismiss-project").addEventListener("click", clearInspector);
  for (const entry of project.all_awards || project.awards) {
    const row = element("li");
    row.append(element("strong", (entry.track ? entry.track + " · " : "") + entry.title),
      element("span", statusNames[entry.state], "pill " + entry.state));
    if (entry.id && current.signed_in) row.append(element("br"), link("举报", "/awards/report/" + entry.id));
    if (entry.id && entry.review) row.append(link("巡查处理", "/awards/moderate/" + entry.id));
    fragment.querySelector(".award-details").append(row);
  }
  if (project.repository) {
    const repoLink = fragment.querySelector(".project-link");
    repoLink.href = project.repository;
    repoLink.hidden = false;
  }
  inspector.replaceChildren(fragment);
  inspector.hidden = false;
  markProject();
  if (reveal) inspector.scrollIntoView({ block: "nearest" });
}

function projectRow(project) {
  const row = button("", "atlas-project-row", () => {
    inspect(project);
    sceneView?.focusProject(project.id);
  });
  row.dataset.project = project.id;
  row.setAttribute("aria-pressed", String(selected === project.id));
  const image = element("span", "", "avatar");
  avatar(image, project);
  const summary = element("span", "", "atlas-summary");
  const rank = project.rank;
  const caption = (rank.track ? rank.track + " · " : "") + rank.title;
  summary.append(element("strong", project.name),
    element("small", caption + (rank.state === "verified" ? " · 已核验" : ""), "rank-" + rank.band));
  row.append(image, summary);
  return row;
}

function renderProjectList() {
  projectList.replaceChildren(...displayed.slice(0, showLimit).map(projectRow));
  if (displayed.length > showLimit) {
    projectList.append(button("显示更多作品", "", () => { showLimit += 30; renderProjectList(); }));
  } else if (!displayed.length) {
    projectList.append(element("p", "当前筛选下没有作品。", "atlas-list-empty"));
  }
}

function awardKey(entry) {
  return JSON.stringify([entry.track, entry.title]);
}

function rankOptions() {
  const previous = award.value;
  const choices = new Map();
  for (const project of current.projects) {
    for (const entry of project.awards) choices.set(awardKey(entry), entry);
  }
  award.replaceChildren(new Option("全部奖项", ""), ...[...choices.values()]
    .sort((a, b) => a.priority - b.priority || a.title.localeCompare(b.title, "zh"))
    .map(entry => new Option([entry.track, entry.title].filter(Boolean).join(" · "), awardKey(entry))));
  if (choices.has(previous)) award.value = previous;
  award.disabled = !choices.size;
}

function renderFlat() {
  list.replaceChildren();
  if (!displayed.length) {
    list.append(element("p", "当前筛选下没有作品。", "atlas-list-empty"));
    return;
  }
  const groups = new Map();
  for (const project of displayed) {
    if (!groups.has(project.track)) groups.set(project.track, new Map());
    const ranks = groups.get(project.track);
    if (!ranks.has(project.rank.priority)) ranks.set(project.rank.priority, []);
    ranks.get(project.rank.priority).push(project);
  }
  for (const [track, ranks] of groups) {
    const group = element("section");
    if (track) group.append(element("h3", track));
    for (const projects of ranks.values()) {
      const details = element("details");
      details.open = true;
      const names = [...new Set(projects.map(project => project.rank.title))].join(" / ");
      details.append(element("summary", names + " · " + projects.length + " 个作品"));
      // Large levels can be expanded in batches without adding thousands of DOM nodes on entry.
      let shown = 0;
      const more = button("显示更多作品", "", append);
      function append() {
        details.append(...projects.slice(shown, shown + 60).map(projectRow));
        shown += 60;
        if (shown < projects.length) details.append(more);
        else more.remove();
      }
      append();
      group.append(details);
    }
    list.append(group);
  }
}

function renderCatalog() {
  const terms = search.value.toLocaleLowerCase().trim().split(/\s+/u);
  const entries = (current?.editions || []).filter(entry => (!year.value || entry.year === Number(year.value))
    && terms.every(term => [entry.event, entry.title, entry.unit].join(" ").toLocaleLowerCase().includes(term)));
  byId("edition-count").textContent = entries.length + " 届";
  catalog.replaceChildren(...entries.map(entry => {
    const row = button("", "", () => {
      if (entry.id === current.edition?.id) sceneView?.reset();
      else load(entry.id);
    });
    row.setAttribute("aria-current", String(entry.id === current.edition?.id));
    const title = element("span", "", "atlas-summary");
    title.append(element("strong", entry.event), element("small", entry.title));
    row.append(title, element("span", String(verified.checked ? entry.verified_count : entry.count), "atlas-count"));
    return row;
  }));
  if (!entries.length) catalog.append(element("p", "没有符合条件的赛事。", "atlas-list-empty"));
}

function renderEdition() {
  const edition = current.edition;
  byId("edition-unit").textContent = edition?.unit || "";
  byId("edition-title").textContent = edition?.event || "暂无可见赛事";
  byId("edition-description").textContent = edition
    ? edition.description || (edition.layout === "track" ? "按赛道展示该届赛事的获奖作品。" : "按该届赛事配置的奖项顺序展示获奖作品。") : "";
  const metadata = byId("edition-meta");
  metadata.replaceChildren();
  if (edition) metadata.append(element("span", edition.title, "atlas-count"), element("span", edition.starts, "atlas-count"));
}

function setMode(value, remember = false) {
  mode = value;
  for (const name of ["2d", "3d"]) byId("view-" + name).setAttribute("aria-pressed", String(mode === name));
  if (remember) {
    try { localStorage.setItem("luojia-awards-view", mode); } catch { /* storage is optional */ }
    updateUrl({ view: mode });
  }
}

function fallback() {
  unavailable = true;
  byId("view-3d").disabled = true;
  setMode("2d");
  renderView();
}

async function renderView() {
  const visible = Boolean(current?.edition);
  list.hidden = !visible || mode !== "2d";
  scene.hidden = !visible || mode !== "3d";
  byId("scene-gestures").textContent = unavailable ? "当前浏览器无法加载 3D，已切换到 2D。"
    : mode === "2d" ? "按赛事配置的奖项次序排列" : matchMedia("(pointer: coarse)").matches
      ? "单指旋转 · 双指缩放和平移" : "左键旋转 · 滚轮缩放 · 右键平移";
  if (scene.hidden) {
    byId("scene-capacity").textContent = "";
    sceneView?.destroy();
    sceneView = undefined;
    if (visible) renderFlat();
    return;
  }
  try {
    const { createScene } = await import("./dist/scene.js?v=atlas1");
    if (scene.hidden) return;
    sceneView ||= createScene(scene, {
      inspect: project => inspect(project, matchMedia("(max-width: 1120px)").matches),
      choose: id => load(id), contextLost: fallback,
    });
    const active = current.edition;
    const editions = current.editions.filter(entry => !year.value || entry.year === Number(year.value) || entry.id === active.id);
    const count = sceneView.show(editions, active, displayed, selected);
    byId("scene-capacity").textContent = count < displayed.length ? "其余作品可在列表查看" : "";
  } catch (error) {
    console.warn("荣誉星图无法加载", error);
    fallback();
  }
}

function applyFilters() {
  displayed = current.projects.filter(project => !award.value || project.awards.some(entry => awardKey(entry) === award.value));
  showLimit = 30;
  const match = displayed.find(project => project.id === selected);
  if (match) inspect(match, false);
  else clearInspector();
  byId("project-count").textContent = displayed.length + " 个";
  renderProjectList();
  renderView();
}

async function load(edition) {
  pending?.abort();
  const controller = new AbortController();
  pending = controller;
  const params = new URLSearchParams();
  if (board.dataset.demo === "1") params.set("demo", "1");
  if (verified.checked) params.set("verified", "1");
  if (edition) params.set("edition", edition);
  board.setAttribute("aria-busy", "true");
  try {
    const response = await fetch("/awards/board.json?" + params, { signal: controller.signal });
    const data = await response.json();
    if (controller.signal.aborted) return;
    if (!response.ok) {
      if (response.status === 401) message(data.error, { signin: true });
      else message(data.error || "无法获取赛事。");
      return;
    }
    if (current?.edition?.id !== data.edition?.id) {
      award.value = "";
      clearInspector();
    }
    current = data;
    updateUrl({ edition, verified: verified.checked ? "1" : "" });
    for (const [name, value] of Object.entries(data.stats)) byId("stat-" + name).textContent = value.toLocaleString("zh");
    const lastYear = year.value;
    const years = [...new Set(data.editions.map(entry => entry.year))].sort((a, b) => b - a);
    year.replaceChildren(new Option("全部年份", ""), ...years.map(value => new Option(value, value)));
    if (years.includes(Number(lastYear))) year.value = lastYear;
    renderCatalog();
    rankOptions();
    renderEdition();
    message(data.edition ? "" : "当前没有可见的获奖作品。", { demo: !data.edition, signin: !data.signed_in });
    applyFilters();
  } catch (error) {
    if (error.name !== "AbortError" && !controller.signal.aborted) message("暂时无法加载荣誉星图。");
  } finally {
    if (pending === controller) board.removeAttribute("aria-busy");
  }
}

for (const name of ["2d", "3d"]) byId("view-" + name).addEventListener("click", () => {
  if (name === mode) return;
  setMode(name, true);
  renderView();
});
search.addEventListener("input", renderCatalog);
year.addEventListener("change", () => {
  if (!current) return;
  const next = current.editions.find(entry => entry.year === Number(year.value));
  if (next && current.edition?.year !== next.year) load(next.id);
  else { renderCatalog(); renderView(); }
});
award.addEventListener("change", applyFilters);
verified.addEventListener("change", () => load(current?.edition?.id || ""));
setMode(mode);
load(query.get("edition"));
