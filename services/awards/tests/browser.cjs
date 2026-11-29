const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const { chromium } = require(process.env.AWARDS_PLAYWRIGHT || "playwright");

const instrumented = process.env.AWARDS_DIAGNOSTICS === "1";
const navigate = (page, url) => page.goto(url, { waitUntil: "domcontentloaded", timeout: 25000 });

function diagnosticBundle() {
  const dir = path.resolve(__dirname, "..");
  const { buildSync } = require(path.join(dir, "node_modules/esbuild"));
  const contents = readFileSync(path.join(dir, "scene.js"), "utf8").replace("renderer.render(world, camera);", `
    renderer.render(world, camera);
    (window.atlasFrames ||= []).push({
      time: now, eye: camera.position.clone().sub(target).toArray(),
      up: camera.up.toArray(), target: target.toArray(), calls: renderer.info.render.calls,
      nodes: nodes.map(({ project, screen }) => ({ id: project.id, x: screen.x, y: screen.y })),
    });
    if (window.atlasFrames.length > 900) window.atlasFrames.shift();
  `);
  return buildSync({ stdin: { contents, resolveDir: dir, sourcefile: "scene.js" }, bundle: true,
    format: "esm", write: false }).outputFiles[0].text;
}

const frame = page => page.evaluate(() => window.atlasFrames.at(-1));
const history = page => page.evaluate(() => window.atlasFrames.slice());
const length = vector => Math.hypot(...vector);
const distance = (a, b) => Math.hypot(...a.map((value, i) => value - b[i]));

function turn(frames) {
  const angles = frames.map(({ eye }) => Math.atan2(eye[0], eye[2]));
  return angles.slice(1).reduce((angle, value, i) => {
    const step = value - angles[i];
    return angle + Math.atan2(Math.sin(step), Math.cos(step));
  }, 0);
}

async function drag(page, box, [x0, y0], [x1, y1], mouse = "left") {
  await page.mouse.move(box.x + x0 * box.width, box.y + y0 * box.height);
  await page.mouse.down({ button: mouse });
  await page.mouse.move(box.x + x1 * box.width, box.y + y1 * box.height, { steps: 18 });
  await page.mouse.up({ button: mouse });
}

async function reset(page) {
  await page.getByRole("button", { name: "重置视角" }).click();
  if (instrumented) {
    await page.waitForFunction(() => {
      const pose = window.atlasFrames?.at(-1);
      return pose && pose.up[1] > .97 && pose.eye[2] > 17 && Math.abs(pose.eye[0]) < .5;
    });
  }
  await page.waitForTimeout(790);
}

async function cameraTests(page, box) {
  const baseline = await frame(page);
  const start = await page.evaluate(() => window.atlasFrames.length);
  for (let i = 0; i < 3; i++) await drag(page, box, [.10, .20], [.89, .20]);
  await page.waitForTimeout(300);
  const azimuth = Math.abs(turn((await history(page)).slice(start - 1))) * 180 / Math.PI;
  assert(azimuth > 360, "azimuth travel exceeded 360 degrees: " + azimuth);
  assert.equal(await page.locator("#inspector").isVisible(), false, "drag does not select a node");
  await reset(page);

  let index = await page.evaluate(() => window.atlasFrames.length);
  await drag(page, box, [.45, .22], [.45, .83]);
  await page.waitForTimeout(260);
  let samples = (await history(page)).slice(index);
  const elevation = rows => rows.map(({ eye }) => eye[1] / length(eye));
  let north = Math.max(...elevation(samples)), south = Math.min(...elevation(samples));
  if (north < .94 || south > -.94) {
    await reset(page);
    index = await page.evaluate(() => window.atlasFrames.length);
    await drag(page, box, [.45, .84], [.45, .19]);
    await page.waitForTimeout(250);
    samples = [...samples, ...(await history(page)).slice(index)];
    north = Math.max(north, ...elevation(samples));
    south = Math.min(south, ...elevation(samples));
  }
  assert(north > .94 && south < -.94, "both poles approached: " + north + "/" + south);
  assert(samples.some(({ up, eye }) => up[1] < -.35 && eye[2] < 0), "camera continued past a pole and rolled");
  await reset(page);
  const beforePan = await frame(page);
  await drag(page, box, [.39, .22], [.55, .32], "right");
  await page.waitForTimeout(240);
  assert(distance((await frame(page)).target, beforePan.target) > .5, "right-drag pans the camera target");
  const beforeZoom = length((await frame(page)).eye);
  await page.mouse.wheel(0, -240);
  await page.waitForTimeout(300);
  assert(length((await frame(page)).eye) < beforeZoom - .5, "wheel zooms towards the target");
  await reset(page);
  assert(distance((await frame(page)).target, baseline.target) < .01, "reset restores the target");
  await page.getByRole("button", { name: "全景", exact: true }).click();
  await page.waitForTimeout(780);
  assert(length((await frame(page)).eye) > length(baseline.eye) + 7, "fit opens the atlas overview");
  await reset(page);
  console.log("Camera: " + Math.round(azimuth) + "° horizontal, polar dot "
    + north.toFixed(3) + "/" + south.toFixed(3) + ", roll, pan, zoom and reset.");
}

async function loadTest(browser, origin, setup) {
  const context = await browser.newContext({ viewport: { width: 1460, height: 880 } });
  await context.route("**/board.json?*", async route => {
    const response = await route.fetch();
    const body = await response.json();
    const project = body.projects[0];
    body.projects = Array.from({ length: 700 }, (_, i) => ({ ...project, name: "性能测试仓库 " + i, id: i + 1 }));
    body.editions = [...body.editions, ...Array.from({ length: 47 }, (_, i) => ({
      ...body.edition, id: i + 4, event_id: i + 4, event: "性能测试届次 " + i,
    }))];
    await route.fulfill({ response, json: body });
  });
  const page = await setup(context);
  await navigate(page, origin + "/awards/?demo=1&view=3d");
  await page.waitForFunction(() => window.atlasFrames?.at(-1)?.nodes.length > 60);
  const scene = await page.locator("#scene canvas").boundingBox();
  await drag(page, scene, [.2, .26], [.75, .45]);
  await page.waitForTimeout(300);
  const frames = await history(page);
  const calls = Math.max(...frames.map(entry => entry.calls));
  const intervals = frames.slice(1).map((entry, index) => entry.time - frames[index].time).sort((a, b) => a - b);
  const median = intervals[Math.floor(intervals.length / 2)];
  assert(calls <= 4, "geometry and avatar groups stay batched");
  assert((await frame(page)).nodes.length <= 128);
  assert.equal(await page.locator("#project-list [data-project]").count(), 30);
  await page.getByText("其余作品可在列表查看").waitFor();
  const idleCount = (await history(page)).length;
  await page.waitForTimeout(2250);
  const stoppedCount = (await history(page)).length;
  await page.waitForTimeout(240);
  assert.equal((await history(page)).length, stoppedCount, "rendering idles after damping");
  console.log("Load: 700 projects / 50 editions, " + calls + " draw calls, median "
    + median.toFixed(1) + " ms frame interval under SwiftShader, " + (stoppedCount - idleCount)
    + " settling frames before idle.");
  await context.close();
}

async function mobileGestures(context, page) {
  const session = await context.newCDPSession(page);
  const box = await page.locator("#scene canvas").boundingBox();
  const touch = (type, points) => session.send("Input.dispatchTouchEvent", {
    type, touchPoints: points.map(([x, y], id) => ({ x: box.x + box.width * x, y: box.y + box.height * y, id })),
  });
  const initial = await frame(page);
  await touch("touchStart", [[.28, .48]]);
  for (let i = 1; i <= 13; i++) await touch("touchMove", [[.28 + i * .025, .48 + i * .006]]);
  await touch("touchEnd", []);
  await page.waitForTimeout(180);
  assert(distance((await frame(page)).eye, initial.eye) > 2, "single-touch rotates");
  const before = await frame(page);
  await touch("touchStart", [[.29, .43], [.56, .52]]);
  for (let i = 1; i <= 9; i++) await touch("touchMove", [[.29 - i * .016, .43 + i * .014], [.56 + i * .017, .52 + i * .014]]);
  await touch("touchEnd", []);
  await page.waitForTimeout(200);
  const after = await frame(page);
  assert(length(after.eye) < length(before.eye) - 1, "pinch zooms");
  assert(distance(after.target, before.target) > .3, "two-finger translation pans");
  assert.equal(await page.locator("#inspector").isVisible(), false, "gestures do not open an award");
  console.log("Touch: rotation, pinch zoom and two-finger pan.");
}

(async () => {
  const origin = process.argv[2];
  if (!origin) throw new Error("Pass the awards site origin");
  const bundle = instrumented ? diagnosticBundle() : null;
  const browser = await chromium.launch({ args: [
    "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
    ...(process.env.AWARDS_CERT_SPKI ? ["--ignore-certificate-errors-spki-list=" + process.env.AWARDS_CERT_SPKI] : []),
  ] });
  const errors = [];
  async function setup(context) {
    if (bundle) await context.route("**/dist/scene.js?*", route => route.fulfill({ contentType: "application/javascript", body: bundle }));
    const page = await context.newPage();
    page.on("pageerror", error => errors.push(error.message));
    page.on("console", message => { if (/Shader Error|INVALID_OPERATION/i.test(message.text())) errors.push(message.text()); });
    page.setDefaultTimeout(8000);
    return page;
  }
  try {
    const desktop = await browser.newContext({ viewport: { width: 1460, height: 920 } });
    const page = await setup(desktop);
    if (process.env.AWARDS_LIVE_NATIVE) {
      await navigate(page, origin + "/");
      await page.locator("#navbar").getByRole("link", { name: "获奖看板" }).click();
      await page.waitForURL("**/awards/");
      // The formal board may have real records. Use its dedicated read-only fixture for interaction tests.
      await navigate(page, origin + "/awards/?demo=1&view=3d");
      assert(await page.locator(".topbar .brand img").evaluate(async image => {
        await image.decode();
        return image.naturalWidth > 0;
      }));
    } else {
      await navigate(page, origin + "/awards/?demo=1&view=3d");
    }
    await page.getByRole("heading", { name: "赛事荣誉星图 演示" }).waitFor();
    await page.locator("#scene canvas").waitFor();
    if (bundle) await page.waitForFunction(() => window.atlasFrames?.at(-1)?.nodes[0]?.x > 0);
    let box = await page.locator("#scene canvas").boundingBox();
    if (bundle) await cameraTests(page, box);
    box = await page.locator("#scene canvas").boundingBox();
    const node = bundle ? (await frame(page)).nodes.find(node => node.id === 1)
      : { x: box.width * .5 + box.height * .188, y: box.height * .424 };
    await page.mouse.move(box.x + node.x, box.y + node.y);
    await page.locator("#scene-tooltip").getByText("珞珈校园地图 · 一等奖").waitFor();
    await page.mouse.click(box.x + node.x, box.y + node.y);
    await page.locator("#inspector").getByRole("heading", { name: "珞珈校园地图" }).waitFor();
    await page.locator("#inspector").getByText("已核验").waitFor();
    await page.getByRole("button", {name: "关闭作品详情"}).click();
    if (process.env.AWARDS_SCREENSHOT) await page.screenshot({ path: process.env.AWARDS_SCREENSHOT + "-desktop.png" });

    const canvas = await page.locator("#scene canvas").elementHandle();
    const beforeSwitch = bundle ? (await frame(page)).target : null;
    const backgroundLabel = page.getByRole("button", { name: "切换到 东湖创意挑战 · 2025 · 演示届" });
    await backgroundLabel.waitFor();
    const cluster = await backgroundLabel.boundingBox();
    await page.mouse.move(cluster.x + cluster.width / 2, cluster.y - 28);
    await page.locator("#scene-tooltip").getByText("东湖创意挑战 · 2025 · 演示届").waitFor();
    await page.mouse.click(cluster.x + cluster.width / 2, cluster.y - 28);
    await page.locator("#edition-title").getByText("东湖创意挑战").waitFor();
    assert(await page.locator("#scene canvas").evaluate((node, original) => node === original, canvas));
    if (bundle) {
      await page.waitForTimeout(810);
      const transition = (await history(page)).filter(pose => pose.target[0] < -1 && pose.target[0] > -10);
      assert(transition.length > 2 && distance((await frame(page)).target, beforeSwitch) > 6, "camera flies through intermediate positions");
    }
    await page.locator("#event-search").fill("开源创作");
    assert.equal(await page.locator("#edition-list button").count(), 1);
    await page.locator("#event-search").fill("");
    await page.locator("#year-filter").selectOption("2025");
    assert.equal(await page.locator("#edition-list button").count(), 2);
    await page.getByRole("checkbox", { name: "仅看已核验" }).check();
    await page.waitForURL(/verified=1/);
    await page.locator("#rank-filter").selectOption({ label: "创意设计 · 一等奖" });
    assert.equal(await page.locator("#project-list [data-project]").count(), 1);
    await page.locator("#rank-filter").selectOption("");
    await page.getByRole("button", { name: "2D 列表" }).click();
    await page.locator("#award-list").getByText("应用开发", { exact: true }).waitFor();
    assert.equal(await page.locator("#award-list").getByText("自报 · 未核验").count(), 0);
    await page.reload();
    assert.equal(await page.getByRole("button", { name: "2D 列表" }).getAttribute("aria-pressed"), "true");
    if (process.env.AWARDS_SCREENSHOT) await page.screenshot({ path: process.env.AWARDS_SCREENSHOT + "-2d.png" });

    await desktop.close();
    for (const width of [1024, 390]) {
      const screen = await browser.newContext({ viewport: { width, height: 820 }, ...(width < 500 ? { isMobile: true, hasTouch: true } : {}) });
      const compact = await setup(screen);
      await navigate(compact, origin + "/awards/?demo=1&view=3d");
      await compact.locator("#scene canvas").waitFor();
      assert(await compact.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
      if (bundle && width === 390) {
        await compact.waitForFunction(() => window.atlasFrames?.at(-1)?.nodes[0]?.x > 0);
        await mobileGestures(screen, compact);
        await reset(compact);
      }
      if (width === 390 && process.env.AWARDS_SCREENSHOT) await compact.screenshot({ path: process.env.AWARDS_SCREENSHOT + "-mobile.png" });
      await screen.close();
    }

    const fallback = await browser.newContext({ viewport: { width: 375, height: 750 }, isMobile: true, hasTouch: true });
    await fallback.addInitScript(() => {
      const original = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (type, ...args) {
        return type.startsWith("webgl") ? null : original.call(this, type, ...args);
      };
    });
    const compact = await setup(fallback);
    await navigate(compact, origin + "/awards/?demo=1");
    await compact.getByText("当前浏览器无法加载 3D，已切换到 2D。").waitFor();
    assert(await compact.getByRole("button", { name: "3D 星图" }).isDisabled());
    assert(await compact.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
    if (bundle) await loadTest(browser, origin, setup);
    assert.deepEqual(errors, []);
    console.log("Canvas pick, edition transition, filters, 2D persistence, 1460/1024/390 px layouts and WebGL fallback passed.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
