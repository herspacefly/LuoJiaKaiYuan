import * as THREE from "three";
import { TrackballControls } from "three/addons/controls/TrackballControls.js";
import { assignCenters, buildAtlas, connectProjects, layoutProjects } from "./atlas-geometry.js";
import { makeAvatars } from "./atlas-avatars.js";

const UP = new THREE.Vector3(0, 1, 0);
const labelLimit = 12;

export function createScene(container, actions) {
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const coarse = matchMedia("(pointer: coarse)").matches;
  const low = coarse || (navigator.hardwareConcurrency || 8) <= 4;
  const ratio = Math.min(devicePixelRatio, low ? 1.25 : 1.65);
  const renderer = new THREE.WebGLRenderer({ alpha: true, antialias: !low, powerPreference: "low-power" });
  renderer.setPixelRatio(ratio);
  renderer.setClearColor(0x000000, 0);
  const canvas = renderer.domElement;
  canvas.setAttribute("aria-hidden", "true");
  container.prepend(canvas);
  const world = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(43, 1, .15, 600);
  const target = new THREE.Vector3();
  camera.position.set(0, 2.8, 19.4);
  camera.lookAt(target);

  const labels = container.querySelector("#scene-labels");
  const tooltip = container.querySelector("#scene-tooltip");
  const fitButton = container.querySelector("#fit-view");
  const resetButton = container.querySelector("#reset-view");
  const controller = new AbortController();
  const signal = controller.signal;
  const storedPositions = new Map();
  const touches = new Set();
  const projected = new THREE.Vector3();
  const previousCamera = new THREE.Vector3();
  const previousUp = new THREE.Vector3();
  let controls;
  let width = 0, height = 0;
  let frame = 0;
  let destroyed = false;
  let flight;
  let groups = [];
  let catalogKey = "";
  let active;
  let background = [];
  let connection;
  let avatars;
  let nodes = [];
  let nodesSource;
  let selected;
  let pointer;
  let candidate;

  function installControls() {
    controls?.dispose();
    controls = new TrackballControls(camera, canvas);
    controls.target.copy(target);
    controls.rotateSpeed = 2.05;
    controls.zoomSpeed = 1.03;
    controls.panSpeed = .67;
    controls.dynamicDampingFactor = .29;
    controls.minDistance = 3.9;
    controls.maxDistance = 270;
    controls.staticMoving = reducedMotion.matches;
    controls.keys = [];
    controls.handleResize();
  }

  function schedule() {
    if (!frame && !destroyed) frame = requestAnimationFrame(render);
  }

  function locate(position, result = projected) {
    const ndc = result.copy(position).project(camera);
    if (ndc.z <= -1 || ndc.z >= 1) return false;
    ndc.x = (ndc.x + 1) * width / 2;
    ndc.y = (1 - ndc.y) * height / 2;
    return ndc.x > -4 && ndc.x < width + 4 && ndc.y >= 0 && ndc.y <= height;
  }

  function renderLabels() {
    spans: for (const { label, center, offset } of groups) {
      if (!label) continue;
      label.hidden = true;
      if (!locate(center) || projected.y > height - 60) continue;
      const x = projected.x;
      const y = projected.y + offset;
      if (x < 42 || x > width - 42 || y < 61 || y > height - 49) continue;
      for (const node of nodes) {
        if (node.visible && Math.abs(node.screen.x - x) < 43 && Math.abs(node.screen.y - y - 7) < 20) continue spans;
      }
      label.style.left = x + "px";
      label.style.top = y + "px";
      label.hidden = false;
    }
  }

  function nearestVisible(x, y, isTouch = false) {
    let best, score = Infinity;
    const radius = (isTouch ? 26 : 22) * (width < 500 ? .84 : 1);
    nodes.forEach((node, index) => {
      if (!node.visible) return;
      const distance = Math.hypot(node.screen.x - x, node.screen.y - y);
      const weighted = distance + node.screen.z * 3;
      if (distance <= radius && weighted < score) {
        best = { node, index };
        score = weighted;
      }
    });
    if (best) return best;
    for (const group of groups) {
      if (group.id === active?.id || !locate(group.center)) continue;
      const distance = Math.hypot(projected.x - x, projected.y - y);
      const area = THREE.MathUtils.clamp(1650 / group.center.distanceTo(camera.position), 19, 66);
      if (distance < area && distance < score) {
        best = { group, x: projected.x, y: projected.y };
        score = distance;
      }
    }
    return best;
  }

  function highlight() {
    const hit = pointer && !touches.size && !candidate && !flight ? nearestVisible(pointer.x, pointer.y) : null;
    canvas.dataset.hover = String(Boolean(hit));
    if (avatars) avatars.uniforms.highlight.value = hit?.index ?? -1;
    for (const drawable of background) drawable.material.uniforms.uHover.value = hit?.group?.sector ?? -2;
    tooltip.hidden = !hit;
    if (hit) {
      const { node, group } = hit;
      tooltip.textContent = node ? node.project.name + " · " + node.project.rank.title : group.event + " · " + group.title;
      tooltip.style.left = THREE.MathUtils.clamp(node ? node.screen.x : hit.x, Math.min(87, width / 4), width - Math.min(87, width / 4)) + "px";
      tooltip.style.top = Math.min(height - 64, node ? node.screen.y : hit.y) + "px";
    }
  }

  function render(now) {
    frame = 0;
    if (destroyed || !width || !height) return;
    previousCamera.copy(camera.position);
    previousUp.copy(camera.up);
    if (flight) {
      const progress = flight.duration ? Math.min(1, (now - flight.start) / flight.duration) : 1;
      const eased = 1 - (1 - progress) ** 3;
      camera.position.lerpVectors(flight.from, flight.to, eased);
      target.lerpVectors(flight.focusFrom, flight.focusTo, eased);
      camera.quaternion.slerpQuaternions(flight.angleFrom, flight.angleTo, eased);
      camera.up.copy(UP).applyQuaternion(camera.quaternion);
      controls.target.copy(target);
      if (progress === 1) flight = undefined;
    } else {
      controls.update();
      target.copy(controls.target);
    }
    camera.updateMatrixWorld();
    for (const node of nodes) node.visible = locate(node.position, node.screen);
    highlight();
    renderLabels();
    renderer.render(world, camera);
    if (flight || camera.position.distanceToSquared(previousCamera) > 0.000002
        || camera.up.distanceToSquared(previousUp) > 0.00000002) schedule();
  }

  function fly(point, position, up = camera.up, duration = 710) {
    flight = undefined;
    installControls();
    const view = new THREE.Matrix4().lookAt(position, point, up);
    flight = { from: camera.position.clone(), to: position, focusFrom: target.clone(), focusTo: point.clone(),
      angleFrom: camera.quaternion.clone(), angleTo: new THREE.Quaternion().setFromRotationMatrix(view),
      start: performance.now(), duration: reducedMotion.matches ? 0 : duration };
    schedule();
  }

  function focus(reset = false, initial = false) {
    if (!active) return;
    const distance = (width < 505 ? 24 : 18.8) * (nodes.length > 24 ? 1.16 : 1);
    const direction = reset || initial ? new THREE.Vector3(.34, 2.45, 19.7) : camera.position.clone().sub(target);
    fly(active.center, active.center.clone().add(direction.setLength(distance)), reset || initial ? UP : camera.up, initial ? 0 : 760);
  }

  function fit() {
    if (groups.length < 2) return focus(true);
    const box = new THREE.Box3().setFromPoints(groups.map(group => group.center)).expandByScalar(6.7);
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3());
    const halfHeight = Math.max(size.y * .50, size.x * .50 / camera.aspect);
    const distance = Math.min(260, (halfHeight / Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2)) + size.z * .52);
    fly(center, center.clone().add(new THREE.Vector3(0, 1.5, distance)), UP);
  }

  function sizeAvatars() {
    avatars?.uniforms.viewport.value.set(width, height);
    if (avatars) avatars.uniforms.size.value = width < 505 ? 33 : 39;
  }

  function resize() {
    const wasSized = width && height;
    width = container.clientWidth;
    height = container.clientHeight;
    if (!width || !height) return;
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height, false);
    controls.handleResize();
    sizeAvatars();
    if (!wasSized && active) focus(true, true);
    schedule();
  }

  function dispose(object) {
    if (!object) return;
    world.remove(object);
    object.geometry.dispose();
    object.material.dispose();
  }

  function changeCatalog(editions) {
    groups = assignCenters(editions, storedPositions);
    for (const drawable of background) dispose(drawable);
    background = buildAtlas(groups, ratio, low);
    world.add(...background);
  }

  function labelGroups() {
    labels.replaceChildren();
    const ordered = [...groups].sort((a, b) => a.center.distanceToSquared(active.center) - b.center.distanceToSquared(active.center));
    // Only the closest groups get text labels. Distant clusters remain clickable on the canvas.
    const labelled = new Set(ordered.slice(0, labelLimit));
    for (const group of groups) {
      group.label = null;
      if (!labelled.has(group)) continue;
      const current = group.id === active.id;
      const label = document.createElement("button");
      label.type = "button";
      label.className = "cluster-label" + (current ? " active" : "");
      label.textContent = group.event;
      label.title = group.event + " · " + group.title;
      if (current) label.setAttribute("aria-current", "true");
      label.setAttribute("aria-label", (current ? "当前赛事 " : "切换到 ") + label.title);
      label.addEventListener("click", () => current ? focus(true) : actions.choose(group.id));
      labels.append(label);
      group.label = label;
      group.offset = current ? Math.min(92, height * .15) : 28;
    }
  }

  function chooseVisible(projects, center) {
    // Avoid building more image tiles or inspecting more pointer targets as an edition grows.
    const limit = low ? 72 : 128;
    nodes = layoutProjects(projects.slice(0, limit), center);
    if (avatars) { world.remove(avatars.mesh); avatars.dispose(); }
    dispose(connection);
    avatars = nodes.length ? makeAvatars(nodes, schedule) : null;
    connection = nodes.length ? connectProjects(nodes, center, ratio) : null;
    if (connection) world.add(connection);
    if (avatars) world.add(avatars.mesh);
    sizeAvatars();
  }

  function setSelected(projectId) {
    selected = projectId;
    if (avatars) avatars.uniforms.selected.value = nodes.findIndex(node => node.project.id === selected);
    schedule();
  }

  function show(editions, edition, projects, projectId) {
    const key = JSON.stringify(editions.map(entry => [entry.id, entry.event, entry.title]));
    const catalogChanged = key !== catalogKey;
    const changed = active?.id !== edition.id;
    const initial = !active;
    if (catalogChanged) {
      catalogKey = key;
      changeCatalog(editions);
    }
    active = groups.find(group => group.id === edition.id);
    if (catalogChanged || changed) {
      labelGroups();
      for (const drawable of background) drawable.material.uniforms.uActive.value = active.sector;
    }
    if (nodesSource !== projects || changed) {
      nodesSource = projects;
      chooseVisible(projects, active.center);
    }
    setSelected(projectId);
    if (changed) focus(false, initial);
    return nodes.length;
  }

  function coordinates(event) {
    const rect = canvas.getBoundingClientRect();
    return { x: event.clientX - rect.left, y: event.clientY - rect.top };
  }

  canvas.addEventListener("pointerdown", event => {
    if (flight) flight = undefined;
    controls.handleResize();
    touches.add(event.pointerId);
    candidate = touches.size === 1 && event.button === 0 ? { ...coordinates(event), id: event.pointerId } : null;
    pointer = null;
    schedule();
  }, { signal });
  canvas.addEventListener("pointermove", event => {
    const point = coordinates(event);
    if (candidate && Math.hypot(point.x - candidate.x, point.y - candidate.y) > (event.pointerType === "touch" ? 10 : 5)) {
      candidate = null;
    }
    if (event.pointerType === "mouse") pointer = point;
    schedule();
  }, { signal });
  for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) canvas.addEventListener(type, event => {
    touches.delete(event.pointerId);
    if (candidate?.id === event.pointerId) {
      const point = coordinates(event);
      const limit = event.pointerType === "touch" ? 10 : 5;
      if (type === "pointerup" && Math.hypot(point.x - candidate.x, point.y - candidate.y) <= limit) {
        const hit = nearestVisible(point.x, point.y, event.pointerType === "touch");
        if (hit?.node) actions.inspect(hit.node.project, false);
        else if (hit?.group) actions.choose(hit.group.id);
      }
      candidate = null;
    }
    schedule();
  }, { signal });
  canvas.addEventListener("pointerleave", () => { pointer = null; schedule(); }, { signal });
  canvas.addEventListener("wheel", () => { flight = undefined; schedule(); }, { passive: true, signal });
  canvas.addEventListener("webglcontextlost", event => {
    event.preventDefault();
    actions.contextLost();
  }, { signal });

  fitButton.addEventListener("click", fit, { signal });
  resetButton.addEventListener("click", () => focus(true), { signal });
  const watcher = new ResizeObserver(resize);
  installControls();
  watcher.observe(container);
  resize();

  return {
    show, select: setSelected, reset: () => focus(true),
    focusProject(projectId) {
      const node = nodes.find(entry => entry.project.id === projectId);
      if (!node) return;
      const point = active.center.clone().lerp(node.position, .48);
      const eye = camera.position.clone().sub(target).clampLength(8.5, 16);
      fly(point, point.clone().add(eye));
    },
    destroy() {
      destroyed = true;
      watcher.disconnect();
      controller.abort();
      controls.dispose();
      cancelAnimationFrame(frame);
      for (const drawable of background) dispose(drawable);
      dispose(connection);
      avatars?.dispose();
      renderer.dispose();
      canvas.remove();
      labels.replaceChildren();
      tooltip.hidden = true;
    },
  };
}
