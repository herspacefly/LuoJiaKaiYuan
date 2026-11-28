/* Real Chromium; all random fixture credentials arrive only over stdin. */
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
(async () => {
  let raw = "";
  for await (const chunk of process.stdin) raw += chunk;
  const input = JSON.parse(raw);
  let browser, page;
  const runtime = {
    node: process.version,
    playwright: require("playwright/package.json").version,
  };
  const checks = [];
  let step = "launch";
  const pass = () => {
    checks.push({ id: step, result: "PASS" });
    process.stderr.write(step + " PASS\n");
  };
  try {
    browser = await chromium.launch({
      headless: true,
      args: ["--ignore-certificate-errors-spki-list=" + input.spki],
    });
    runtime.chromium = browser.version();
    const context = await browser.newContext();
    page = await context.newPage();
    page.setDefaultTimeout(30000);
    step = "real-browser-native-login";
    await page.goto(input.origin + "/user/login", {
      waitUntil: "domcontentloaded",
    });
    await page.locator("[name=user_name]").fill("importer");
    await page.locator("[name=password]").fill(input.password);
    await Promise.all([
      page.waitForURL((url) => !url.pathname.includes("/user/login"), {
        waitUntil: "domcontentloaded",
      }),
      page
        .locator("form")
        .filter({ has: page.locator("[name=user_name]") })
        .locator("button[type=submit]")
        .click(),
    ]);
    pass();
    step = "native-dashboard-sync-button";
    await page.goto(input.origin + "/importer/sync-target", {
      waitUntil: "domcontentloaded",
    });
    const button = page.locator("[data-sync-fork]");
    await button.waitFor();
    pass();
    let posts = 0,
      polls = 0;
    page.on("request", (request) => {
      const path = new URL(request.url()).pathname;
      if (request.method() === "POST" && /^\/api\/repos\/\d+\/sync$/.test(path))
        posts++;
      if (path.startsWith("/api/tasks/")) polls++;
    });
    step = "credential-dialog-and-single-submit";
    await button.click();
    const dialog = page.locator("dialog");
    await dialog.waitFor();
    await dialog.locator("input[type=password]").nth(0).fill(input.targetToken);
    await dialog.locator("input[type=password]").nth(1).fill(input.sourceToken);
    await dialog
      .getByRole("button", { name: "授权并同步", exact: true })
      .click();
    assert.equal(await button.isDisabled(), true);
    pass();
    step = "real-browser-clean-sync-toast";
    await page
      .getByRole("status")
      .filter({ hasText: "同步完成。" })
      .first()
      .waitFor({ timeout: 120000 });
    assert.equal(posts, 1);
    assert.ok(polls > 0);
    await button.waitFor({ state: "visible" });
    pass();
    step = "browser-storage-does-not-contain-credentials";
    const storage = await page.evaluate(() =>
      JSON.stringify({ ...sessionStorage }),
    );
    assert.ok(
      !storage.includes(input.targetToken) &&
        !storage.includes(input.sourceToken),
    );
    pass();
    step = "prepare-concurrent-platform-upstream-edit";
    const result = await page.evaluate(async (token) => {
      const response = await fetch("/__sync_fixture/conflict", {
        method: "POST",
        headers: { Authorization: "Bearer " + token },
      });
      return { status: response.status, body: await response.json() };
    }, input.targetToken);
    assert.equal(
      result.status,
      200,
      "fixture preparation failed: " +
        (result.body.fixture_error_type || result.status),
    );
    pass();
    step = "real-browser-conflict-toast";
    await button.click();
    await page
      .getByRole("status")
      .filter({ hasText: "发生冲突，需手动解决" })
      .first()
      .waitFor({ timeout: 120000 });
    assert.equal(posts, 2);
    pass();
  } catch (error) {
    if (page) {
      try {
        checks.push({
          id: "native-ui-diagnostic",
          data: await page.evaluate(async () => {
            let status, canPush;
            try {
              const r = await fetch("/api/v1/repos/importer/sync-target", {
                credentials: "same-origin",
                signal: AbortSignal.timeout(3000),
              });
              status = r.status;
              canPush = (await r.json()).permissions?.push;
            } catch {}
            return {
              path: location.pathname,
              rootClass: document.querySelector(".repository")?.className,
              scriptPresent: !!document.querySelector(
                "script[src*=luojia-sync-fork]",
              ),
              nativeApiStatus: status,
              canPush,
              configKeys: Object.keys(window.config || {}),
              pageDataKeys: Object.keys(window.config?.pageData || {}),
              repoIds: [...document.querySelectorAll("[data-repo-id]")].map(
                (n) => n.getAttribute("data-repo-id"),
              ),
              metas: [...document.querySelectorAll("meta")]
                .filter((n) => (n.name || "").includes("repo"))
                .map((n) => ({
                  name: n.name,
                  numeric: /^[0-9]+$/.test(n.content) ? n.content : undefined,
                })),
            };
          }),
        });
      } catch {}
    }
    checks.push({
      id: step,
      result: "FAIL",
      error_type: error.name,
      detail: String(error.message)
        .split(input.targetToken)
        .join("***")
        .split(input.sourceToken)
        .join("***")
        .split(input.password)
        .join("***")
        .slice(0, 300),
    });
    process.exitCode = 1;
  } finally {
    if (browser) await browser.close();
    process.stdout.write(
      JSON.stringify({
        checks,
        runtime,
        scope:
          "real Chromium/native Gitea UI -> API -> queue -> worker -> Git; local private upstream fixture",
      }),
    );
  }
})();
