import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const palette = [0xffcd85, 0x84d8ef, 0x77d9b1, 0x96b8eb];
const target = new THREE.Vector3(0, 1.1, 0);

function tube(parent, points, radius, color, opacity = 1) {
  const curve = new THREE.CatmullRomCurve3(points.map(point => new THREE.Vector3(...point)));
  const geometry = new THREE.TubeGeometry(curve, 22, radius, 7, false);
  const material = new THREE.MeshBasicMaterial({ color, transparent: opacity < 1, opacity });
  parent.add(new THREE.Mesh(geometry, material));
}

function orbitRing(parent, radius, height, color, opacity) {
  const mesh = new THREE.Mesh(new THREE.TorusGeometry(radius, .009, 6, 96),
    new THREE.MeshBasicMaterial({ color, transparent: true, opacity }));
  mesh.rotation.x = Math.PI / 2;
  mesh.position.y = height;
  parent.add(mesh);
}

function outlineTree(world, x, z) {
  const group = new THREE.Group();
  group.position.set(x, -.5, z);
  world.add(group);
  tube(group, [[0, -2.4, 0], [.05, -.7, 0], [0, 2, .1]], .035, 0x7ebad1, .33);
  for (let level = 0; level < 3; level++) {
    const h = -.75 + level * 1.12;
    const r = 1.45 - level * .37;
    for (const side of [-1, 1]) {
      for (let offset = -2; offset <= 2; offset++) {
        tube(group, [[0, h - .48, 0], [r * .5 * side, h - .14, offset * .13],
          [r * side, h + .35, offset * .24]], .016, 0x72c1d8, .16);
      }
    }
    orbitRing(group, r, h + .32, 0x75acc7, .17);
  }
  orbitRing(group, 1.55, -2.45, 0x91cbed, .34);
}

function atmosphere(world) {
  const floor = new THREE.GridHelper(50, 32, 0x4585a5, 0x326582);
  floor.material.transparent = true;
  floor.material.opacity = .19;
  floor.position.y = -3.2;
  world.add(floor);
  orbitRing(world, 3.7, -3.16, 0x62b7ce, .47);
  orbitRing(world, 4.05, -3.17, 0x42a4bd, .27);
  const dots = [];
  for (let i = 0; i < 130; i++) {
    dots.push(Math.cos(i * 243.13) * 21, Math.cos(i * 112.35) * 7, Math.sin(i * 193.91) * 14 - 9);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(dots, 3));
  world.add(new THREE.Points(geometry, new THREE.PointsMaterial({
    color: 0x9ad0df, size: .055, transparent: true, opacity: .44,
  })));
}

function dispose(world) {
  world.traverse(object => {
    object.geometry?.dispose();
    object.material?.dispose();
  });
  world.clear();
}

export function createScene(container, actions) {
  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: "low-power" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.7));
  renderer.domElement.setAttribute("aria-hidden", "true");
  container.prepend(renderer.domElement);
  const world = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(44, 1, .1, 75);
  const orbit = new OrbitControls(camera, renderer.domElement);
  orbit.target.copy(target);
  orbit.enablePan = false;
  orbit.minPolarAngle = .69;
  orbit.maxPolarAngle = 1.77;
  orbit.minAzimuthAngle = -1.23;
  orbit.maxAzimuthAngle = 1.23;
  orbit.minDistance = 10;
  orbit.maxDistance = 32;

  const labels = container.querySelector("#scene-labels");
  const backdrop = container.querySelector("#scene-hit");
  const reset = container.querySelector("#reset-view");
  const projected = [];
  let width = 0;
  let height = 0;
  let frame;
  let lastEdition;

  function draw() {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      if (!width || !height) return;
      renderer.render(world, camera);
      for (const { element, anchor, bounds } of projected) {
        const point = anchor.clone().project(camera);
        element.hidden = point.z < -1 || point.z > 1 || Math.abs(point.x) > 1.15 || Math.abs(point.y) > 1.2;
        element.style.left = (point.x + 1) * width / 2 + "px";
        element.style.top = (1 - point.y) * height / 2 + "px";
        if (bounds) {
          const corner = bounds.clone().project(camera);
          element.style.width = Math.max(54, Math.abs(corner.x - point.x) * width) + "px";
          element.style.height = Math.max(72, Math.abs(corner.y - point.y) * height) + "px";
        }
      }
    });
  }

  function home() {
    camera.position.set(width < 550 ? .25 : .6, 4.45, width < 550 ? 19.2 : 15.8);
    orbit.target.copy(target);
    orbit.update();
    draw();
  }

  function resize() {
    const old = width;
    width = container.clientWidth;
    height = container.clientHeight;
    if (!width || !height) return;
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
    if (!old || (old < 550) !== (width < 550)) home();
    draw();
  }

  function label(tag, className, text, anchor, parent = labels, bounds = null) {
    const element = document.createElement(tag);
    element.className = className;
    element.textContent = text;
    if (tag === "button") element.type = "button";
    parent.append(element);
    projected.push({ element, anchor: new THREE.Vector3(...anchor), bounds: bounds && new THREE.Vector3(...bounds) });
    return element;
  }

  const watcher = new ResizeObserver(resize);
  watcher.observe(container);
  orbit.addEventListener("change", draw);
  reset.addEventListener("click", home);
  const lost = (event) => { event.preventDefault(); actions.contextLost(); };
  renderer.domElement.addEventListener("webglcontextlost", lost);
  resize();

  function show(data, tracks, activeProject) {
    const changed = lastEdition !== data.edition.id;
    lastEdition = data.edition.id;
    dispose(world);
    labels.replaceChildren();
    backdrop.replaceChildren();
    projected.length = 0;
    atmosphere(world);
    const neighbors = data.editions.filter(edition => edition.id !== data.edition.id).slice(0, 4);
    neighbors.forEach((edition, index) => {
      const side = index % 2 === 0 ? -1 : 1;
      const distance = Math.floor(index / 2);
      const x = side * (5.25 + distance * 2.4);
      const z = -4.8 - distance * 5.4;
      outlineTree(world, x, z);
      const button = label("button", "background-target", edition.event, [x, -.76, z], backdrop, [x + 1.65, 1.48, z]);
      button.setAttribute("aria-label", "切换到 " + edition.event + " " + edition.title);
      button.addEventListener("click", () => actions.choose(edition.id));
    });
    const levels = [...new Set(data.projects.map(project => project.rank.priority))].sort((a, b) => a - b);
    const layerCount = Math.min(levels.length, 8);
    const lanes = [...tracks.entries()].slice(0, 4);
    tube(world, [[0, -3.08, 0], [-.12, -1.6, -.15], [0, .3, 0], [.12, 4.18, 0]], .07, 0x83c1ce);
    for (let i = 0; i < 5; i++) {
      const a = i / 5 * Math.PI * 2;
      tube(world, [[0, -2.8, 0], [Math.sin(a) * 1.1, -3.05, Math.cos(a) * 1.1],
        [Math.sin(a) * 2.55, -3.15, Math.cos(a) * 2.55]], .02, 0x70a5bd, .6);
    }
    const yOf = priority => layerCount === 1 ? 1.9 : 3.52 - levels.indexOf(priority) * (5.35 / (layerCount - 1));
    let truncated = tracks.size > lanes.length || levels.length > layerCount;
    lanes.forEach(([track, groups], index) => {
      const lane = (index - (lanes.length - 1) / 2) * (lanes.length > 2 ? 2.38 : 3.65);
      if (track) label("span", "rank-label", track, [lane + .65, -2.57, .35]);
      for (const [priority, projects] of groups) {
        if (levels.indexOf(priority) >= layerCount) continue;
        const y = yOf(priority);
        const rankIndex = levels.indexOf(priority);
        const color = palette[rankIndex % palette.length];
        const limit = lanes.length > 1 ? 4 : 8;
        const visible = projects.slice(0, limit);
        const width = lanes.length === 1 ? 4.15 + rankIndex * .20 : 2.35;
        const titles = [...new Set(projects.map(project => project.rank.title))].join(" / ");
        label("span", "rank-label", titles.length > 16 ? titles.slice(0, 15) + "…" : titles,
          [lane - width * .34, y + .53, .18]).title = titles;
        const ring = new THREE.Group();
        ring.position.x = lane;
        world.add(ring);
        orbitRing(ring, width * .52, y, color, .41);
        tube(world, [[0, y - .83, -.12], [lane * .56, y - .45, -.18], [lane, y, 0]], .043, color, .86);
        visible.forEach((project, position) => {
          const pitch = visible.length === 1 ? 0 : position / (visible.length - 1) - .5;
          const x = lane + pitch * width;
          const z = Math.cos(pitch * Math.PI) * .67 + (position % 2) * .53;
          tube(world, [[lane, y - .35, -.25], [(lane + x) * .5, y - .12, z * .45], [x, y, z]], .029, color, .9);
          const knot = new THREE.Mesh(new THREE.SphereGeometry(.12, 14, 10), new THREE.MeshBasicMaterial({ color }));
          knot.position.set(x, y, z);
          world.add(knot);
          const avatar = label("button", "tree-avatar " + project.rank.state, "", [x, y, z]);
          avatar.dataset.project = project.id;
          avatar.setAttribute("aria-label", project.name + " · " + project.rank.title);
          avatar.setAttribute("aria-pressed", String(project.id === activeProject));
          avatar.title = project.name + " · " + project.rank.title;
          actions.avatar(avatar, project);
          avatar.addEventListener("click", () => actions.inspect(project));
        });
        if (projects.length > visible.length) truncated = true;
      }
    });
    if (truncated) {
      const more = label("button", "more", "展开全部奖项与作品", [0, -2.8, 2.1]);
      more.addEventListener("click", actions.showList);
    }
    if (!data.projects.length) label("span", "rank-label", "当前筛选下没有作品", [1.6, 1.5, 0]);
    if (changed) home();
    else draw();
  }

  return {
    show,
    destroy() {
      watcher.disconnect();
      reset.removeEventListener("click", home);
      renderer.domElement.removeEventListener("webglcontextlost", lost);
      orbit.dispose();
      cancelAnimationFrame(frame);
      dispose(world);
      renderer.dispose();
      renderer.domElement.remove();
      labels.replaceChildren();
      backdrop.replaceChildren();
    },
  };
}
