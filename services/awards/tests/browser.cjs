const assert = require("node:assert/strict");
const { chromium } = require(process.env.AWARDS_PLAYWRIGHT || "playwright");

(async () => {
  const origin = process.argv[2];
  if (!origin) throw new Error("Pass the awards site origin");
  const browser = await chromium.launch({ args: [
    "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
    ...(process.env.AWARDS_CERT_SPKI ? ["--ignore-certificate-errors-spki-list=" + process.env.AWARDS_CERT_SPKI] : []),
  ] });
  try {
    const desktop = await browser.newContext({ viewport: { width: 1360, height: 880 } });
    const page = await desktop.newPage();
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    if (process.env.AWARDS_LIVE_NATIVE) {
      await page.goto(origin + "/");
      await page.locator("#navbar").getByRole("link", { name: "获奖看板" }).click();
      await page.waitForURL("**/awards/");
      await page.getByRole("link", { name: "查看看板演示" }).click();
      await page.locator(".topbar .brand img").waitFor();
      assert(await page.locator(".topbar .brand img").evaluate(async image => {
        await image.decode();
        return image.naturalWidth > 0;
      }));
    } else {
      await page.goto(origin + "/awards/?demo=1");
    }
    await page.getByRole("heading", { name: "获奖看板演示" }).waitFor();
    await page.locator("#scene canvas").waitFor();
    const avatar = page.getByRole("button", { name: "珞珈校园地图 · 一等奖" });
    await avatar.click();
    await page.locator("#inspector").getByRole("heading", { name: "珞珈校园地图" }).waitFor();
    await page.locator("#inspector").getByText("已核验").waitFor();
    const before = await avatar.boundingBox();
    const box = await page.locator("#scene").boundingBox();
    await page.mouse.move(box.x + box.width * .46, box.y + box.height * .8);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width * .63, box.y + box.height * .65, { steps: 12 });
    await page.mouse.up();
    const after = await avatar.boundingBox();
    assert(after && Math.abs(after.x - before.x) + Math.abs(after.y - before.y) > 8, "Dragging rotates the scene");
    await page.getByRole("button", { name: "重置视角" }).click();
    await page.getByRole("button", { name: "切换到 东湖创意挑战 2025 · 演示届" }).click();
    await page.locator("#edition-title").getByText("东湖创意挑战 · 2025 · 演示届").waitFor();
    await page.getByRole("checkbox", { name: "仅看已核验" }).check();
    await page.waitForURL(/verified=1/);
    await page.getByRole("button", { name: "2D", exact: true }).click();
    await page.locator("#award-list").getByText("应用开发", { exact: true }).waitFor();
    assert.equal(await page.locator("#award-list").getByText("自报 · 未核验").count(), 0);
    assert.match(page.url(), /edition=2/);
    await page.reload();
    assert.equal(await page.getByRole("button", { name: "2D", exact: true }).getAttribute("aria-pressed"), "true");
    if (process.env.AWARDS_SCREENSHOT) await page.screenshot({ path: process.env.AWARDS_SCREENSHOT + "-2d.png" });
    await page.getByRole("button", { name: "3D", exact: true }).click();
    await page.locator("#scene canvas").waitFor();
    if (process.env.AWARDS_SCREENSHOT) await page.screenshot({ path: process.env.AWARDS_SCREENSHOT + "-3d.png" });
    assert.deepEqual(errors, []);

    const mobile = await browser.newContext({ viewport: { width: 375, height: 750 }, isMobile: true, hasTouch: true });
    await mobile.addInitScript(() => {
      const original = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function (type, ...args) {
        return type.startsWith("webgl") ? null : original.call(this, type, ...args);
      };
    });
    const compact = await mobile.newPage();
    await compact.goto(origin + "/awards/?demo=1");
    await compact.getByText("当前浏览器无法加载 3D，已切换到 2D。").waitFor();
    await compact.getByRole("button", { name: "3D", exact: true }).isDisabled().then(assert.ok);
    assert(await compact.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
    console.log("Desktop: 3D avatars, orbit, background selection, verified filter, 2D persistence. Mobile: 2D fallback and width.");
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
