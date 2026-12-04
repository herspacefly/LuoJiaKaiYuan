const assert = require("node:assert/strict");
const path = require("node:path");
const test = require("node:test");
const {chromium} = require("playwright");

const origin = "https://luojia.invalid";
const nativeScript = path.join(__dirname, "../static/native.js");
const nativeStyle = path.join(__dirname, "../static/native.css");

test("apply for two competition awards inside the original repository", async t => {
  const browser = await chromium.launch();
  t.after(() => browser.close());
  const page = await browser.newPage({viewport: {width: 1120, height: 720}});
  page.setDefaultTimeout(5000);
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
    <script defer src="/fixture-account.js"></script></head><body>
    <div id="navbar"><div class="navbar-left"></div></div>
    <main class="repository"><overflow-menu><div class="overflow-menu-items">
      <span class="item-flex-space"></span>
    </div></overflow-menu></main>
    <script src="/awards/static/native.js?v=2" data-awards="/awards"
      data-repository="100" data-repository-account="1"></script>
    </body></html>`;
  let connected = false;
  const submissions = [];
  await page.route(origin + "/**", async route => {
    const url = new URL(route.request().url());
    switch (url.pathname) {
      case "/org/project":
      case "/org/project/issues":
        return route.fulfill({contentType: "text/html", body: html});
      case "/fixture-account.js":
        return route.fulfill({contentType: "text/javascript", body:
          'window.LuojiaAssistant = {readAccount: async () => "1"};'});
      case "/awards/static/native.js":
        return route.fulfill({path: nativeScript, contentType: "text/javascript"});
      case "/awards/static/native.css":
        return route.fulfill({path: nativeStyle, contentType: "text/css"});
      case "/awards/auth/login":
        assert.equal(url.searchParams.get("account"), "1");
        assert.equal(url.searchParams.get("next"), "/awards/repository/100/return");
        connected = true;
        return route.fulfill({contentType: "text/html", body:
          '<!doctype html><meta charset="utf-8"><script>location.replace("/org/project?awards=application")</script>'});
      case "/awards/repository/100/application.json": {
        const request = route.request();
        assert.equal(request.headers()["x-luojia-account"], "1");
        if (!connected) return route.fulfill({status: 401, json: {error: "session missing"}});
        if (request.method() === "POST") {
          const payload = request.postData();
          assert.match(payload, /name="csrf"\r\n\r\nfixture-csrf/);
          const id = Number(payload.match(/name="award"\r\n\r\n(\d+)/)[1]);
          assert.match(payload, id === 1 ? /https:\/\/example.edu\/results/ : /filename="award.pdf"/);
          submissions.push(id);
          return route.fulfill({status: 201, json: {id, award_id: id,
            event: id === 1 ? "春季赛事" : "秋季赛事", edition: "2026 届",
            track: "", award: id === 1 ? "一等奖" : "金奖", state: "pending", status: "待核验"}});
        }
        return route.fulfill({json: {
          repository: {name: "project", full_name: "org/project"},
          csrf: "fixture-csrf", claims: [], options: [
            {id: 1, edition_id: 1, event: "春季赛事", edition: "2026 届", track: "",
              award: "一等奖", unit: "赛事组", evidence: "link", requirements: "", display_name: null},
            {id: 2, edition_id: 2, event: "秋季赛事", edition: "2026 届", track: "",
              award: "金奖", unit: "赛事组", evidence: "file", requirements: "", display_name: null},
          ],
        }});
      }
      default:
        return route.fulfill({status: 404});
    }
  });

  await page.goto(origin + "/org/project/issues?state=open#issue-list");
  const entry = page.getByRole("link", {name: "获奖", exact: true});
  await entry.click();
  const dialog = page.getByRole("dialog", {name: "仓库获奖"});
  await dialog.getByLabel("查找赛事").fill("春季 一等奖");
  await dialog.getByLabel("赛事及奖项").selectOption("1");
  await dialog.getByLabel("官方公示链接").fill("https://example.edu/results");
  const submit = dialog.getByRole("button", {name: "提交给赛事审核人员"});
  await submit.click();
  await dialog.getByText("申报已提交，等待审核。你可以继续填报其他赛事。").waitFor();
  assert.equal(page.url(), origin + "/org/project/issues?state=open#issue-list");

  await dialog.getByLabel("赛事及奖项").selectOption("2");
  await dialog.getByLabel("证书文件", {exact: false}).setInputFiles({
    name: "award.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4 fixture"),
  });
  await submit.click();
  await dialog.getByText("申报已提交，等待审核。", {exact: true}).waitFor();
  assert.equal(await dialog.getByText("待核验", {exact: true}).count(), 2);
  assert.deepEqual(submissions, [1, 2]);
  assert.equal(await dialog.evaluate(element => getComputedStyle(element).width), "570px");
  await page.keyboard.press("Escape");
  await dialog.waitFor({state: "hidden"});
  assert.equal(await entry.evaluate(element => element === document.activeElement), true);
  assert.deepEqual(errors, []);
});
