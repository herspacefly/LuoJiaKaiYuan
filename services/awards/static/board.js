const board = document.querySelector("#award-board");
const byId = name => document.getElementById(name);
const select = byId("edition-select");
const filter = byId("verified-only");
const toolbar = byId("board-toolbar");
const grid = byId("board-grid");
const message = byId("board-message");
const inspector = byId("inspector");
const list = byId("award-list");
const scene = byId("scene");
const statusNames = {
  self: "自报 · 未核验", supplement: "自报 · 未核验", pending: "待核验", verified: "已核验",
};

function storedView() {
  try { return localStorage.getItem("luojia-awards-view") === "2d" ? "2d" : "3d"; }
  catch { return "3d"; }
}

let current;
let sceneView;
let unavailable = false;
let selectedProject;
let pending;
const query = new URLSearchParams(location.search);
let mode = ["2d", "3d"].includes(query.get("view")) ? query.get("view") : storedView();
filter.checked = query.get("verified") === "1";

function item(tag, text, className) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (className) element.className = className;
  return element;
}

function avatar(element, project) {
  if (project.avatar) {
    const image = item("img");
    image.src = project.avatar;
    image.alt = "";
    image.addEventListener("error", () => { element.textContent = [...project.name][0]; }, { once: true });
    element.append(image);
  } else {
    element.textContent = [...project.name][0] || "奖";
  }
}

function link(text, path) {
  const anchor = item("a", text);
  anchor.href = path;
  return anchor;
}

function inspect(project) {
  selectedProject = project.id;
  const fragment = byId("project-template").content.cloneNode(true);
  avatar(fragment.querySelector(".avatar"), project);
  fragment.querySelector("h2").textContent = project.name;
  const entries = fragment.querySelector(".award-details");
  for (const award of project.awards) {
    const row = item("li");
    row.append(item("strong", (award.track ? award.track + " · " : "") + award.title),
      item("div", statusNames[award.state], "pill " + award.state));
    if (award.id && current.signed_in) row.append(item("br"), link("举报", "/awards/report/" + award.id));
    if (award.id && award.review) row.append(link("巡查处理", "/awards/moderate/" + award.id));
    entries.append(row);
  }
  if (project.repository) {
    const repoLink = fragment.querySelector(".project-link");
    repoLink.href = project.repository;
    repoLink.hidden = false;
  }
  inspector.replaceChildren(fragment);
  for (const control of grid.querySelectorAll("[data-project]")) {
    control.setAttribute("aria-pressed", String(control.dataset.project === String(project.id)));
  }
}

function clearInspector() {
  selectedProject = undefined;
  inspector.replaceChildren(item("h2", "作品详情"), item("p", "选择头像或作品，查看各奖项和核验状态。", "meta"));
}

function rows(projects) {
  const tracks = new Map();
  for (const project of projects) {
    if (!tracks.has(project.track)) tracks.set(project.track, new Map());
    const levels = tracks.get(project.track);
    const key = project.rank.priority;
    if (!levels.has(key)) levels.set(key, []);
    levels.get(key).push(project);
  }
  return tracks;
}

function render2d() {
  list.replaceChildren();
  if (!current.projects.length) list.append(item("p", "当前筛选下没有作品。", "meta"));
  for (const [track, levels] of rows(current.projects)) {
    const group = item("section");
    if (track) group.append(item("h3", track));
    for (const projects of levels.values()) {
      const level = item("details");
      level.open = true;
      level.append(item("summary", [...new Set(projects.map(project => project.rank.title))].join(" / ") +
        " · " + projects.length + " 个作品"));
      for (const project of projects) {
        const button = item("button");
        button.type = "button";
        button.dataset.project = project.id;
        button.setAttribute("aria-pressed", String(project.id === selectedProject));
        const face = item("span", "", "avatar");
        avatar(face, project);
        button.append(face, item("span", project.name), item("span", statusNames[project.rank.state], "pill " + project.rank.state));
        button.addEventListener("click", () => {
          inspect(project);
          if (matchMedia("(max-width: 760px)").matches) inspector.scrollIntoView({ block: "nearest" });
        });
        level.append(button);
      }
      group.append(level);
    }
    list.append(group);
  }
}

function setMode(next, remember = false) {
  mode = next;
  for (const name of ["2d", "3d"]) byId("view-" + name).setAttribute("aria-pressed", String(mode === name));
  if (remember) {
    try { localStorage.setItem("luojia-awards-view", mode); } catch { /* privacy mode */ }
    const url = new URL(location.href);
    url.searchParams.set("view", mode);
    history.replaceState(null, "", url);
  }
}

function fallback() {
  unavailable = true;
  byId("view-3d").disabled = true;
  sceneView?.destroy();
  sceneView = undefined;
  setMode("2d");
  scene.hidden = true;
  list.hidden = false;
  message.textContent = "当前浏览器无法加载 3D，已切换到 2D。";
  message.hidden = false;
}

async function renderView() {
  if (!current?.edition) return;
  list.hidden = mode !== "2d";
  scene.hidden = mode !== "3d";
  if (mode === "2d") {
    sceneView?.destroy();
    sceneView = undefined;
    return;
  }
  try {
    const { createScene } = await import("./dist/scene.js");
    if (mode !== "3d" || !current?.edition) return;
    sceneView ||= createScene(scene, {
      avatar, inspect, choose: id => load(id), showList: () => { setMode("2d", true); renderView(); },
      contextLost: fallback,
    });
    sceneView.show(current, rows(current.projects), selectedProject);
  } catch (error) {
    console.warn("无法加载赛事树", error);
    fallback();
  }
}

function notice(text) {
  message.textContent = text;
  message.hidden = !text;
}

async function load(edition) {
  pending?.abort();
  const controller = new AbortController();
  pending = controller;
  const params = new URLSearchParams();
  if (board.dataset.demo === "1") params.set("demo", "1");
  if (filter.checked) params.set("verified", "1");
  if (edition) params.set("edition", edition);
  try {
    const response = await fetch("/awards/board.json?" + params, { signal: controller.signal });
    const data = await response.json();
    if (controller.signal.aborted) return;
    if (!response.ok) throw new Error(data.error || "无法获取赛事。");
    const sameEdition = current?.edition?.id === data.edition?.id;
    current = data;
    const url = new URL(location.href);
    if (edition) url.searchParams.set("edition", edition);
    else url.searchParams.delete("edition");
    if (filter.checked) url.searchParams.set("verified", "1");
    else url.searchParams.delete("verified");
    history.replaceState(null, "", url);
    select.replaceChildren(...data.editions.map(entry => new Option(entry.event + " · " + entry.title, entry.id)));
    select.value = data.edition?.id || "";
    toolbar.hidden = !data.edition && !filter.checked;
    grid.hidden = !data.edition;
    const demoLink = byId("board-empty-actions");
    if (demoLink) demoLink.hidden = Boolean(data.edition) || filter.checked;
    if (!data.edition) {
      sceneView?.destroy();
      sceneView = undefined;
      notice(filter.checked ? "当前没有已核验作品。" : "当前没有可见的获奖作品。连接 Gitea 可查看仅登录用户可见的赛事。");
      return;
    }
    notice(unavailable ? "当前浏览器无法加载 3D，已切换到 2D。" : "");
    byId("edition-title").textContent = data.edition.event + " · " + data.edition.title;
    byId("edition-unit").textContent = data.edition.unit;
    byId("project-count").textContent = data.projects.length + " 个作品";
    const surviving = sameEdition && data.projects.find(project => project.id === selectedProject);
    if (surviving) inspect(surviving);
    else clearInspector();
    render2d();
    await renderView();
  } catch (error) {
    if (error.name === "AbortError" || controller.signal.aborted) return;
    notice(error.message || "暂时无法加载获奖看板。");
    if (!current?.edition) {
      const signin = new URL("/awards/auth/login", location.origin);
      signin.searchParams.set("next", location.pathname + location.search);
      if (error.message?.includes("登录")) message.append(" ", link("连接 Gitea", signin.pathname + signin.search));
    }
  }
}

for (const name of ["2d", "3d"]) {
  byId("view-" + name).addEventListener("click", () => {
    setMode(name, true);
    renderView();
  });
}
select.addEventListener("change", () => load(select.value));
filter.addEventListener("change", () => load(current?.edition?.id || ""));
setMode(mode);
load(query.get("edition"));
