const { test } = require("node:test");
const assert = require("node:assert/strict");
const { JSDOM } = require("jsdom");
const fs = require("node:fs");
const { mountSyncFork } = require("../static/sync-fork.js");
const id = "fixture_task_identifier_12345";
const tick = () => new Promise((resolve) => setTimeout(resolve, 5));
async function waitFor(check) {
  for (let n = 0; n < 200; n++) {
    if (check()) return;
    await tick();
  }
  throw new Error("UI condition timeout");
}
function setup(
  fetchImpl,
  provider = async () => ({
    platformToken: "platform-secret",
    upstreamToken: "source-secret",
  }),
  configure = () => {},
) {
  const dom = new JSDOM('<div id="actions"></div>', {
    url: "https://platform.example/owner/repo",
  });
  const container = dom.window.document.querySelector("#actions");
  configure(dom.window);
  const dispose = mountSyncFork({
    document: dom.window.document,
    container,
    repoId: 1,
    fetchImpl,
    credentialsProvider: provider,
    pollMs: 1,
  });
  return { dom, container, dispose, button: container.querySelector("button") };
}
const response = (body, status = 200) => ({
  ok: status < 400,
  status,
  json: async () => body,
});
test("disabled sessionStorage still allows a complete sync", async () => {
  let posts = 0;
  const view = setup(
    async (url, options) => {
      if (options.method === "POST") {
        posts++;
        return response({ task_id: id }, 202);
      }
      return response({ status: "Succeeded", message: "同步完成" });
    },
    undefined,
    (window) => {
      Object.defineProperty(window, "sessionStorage", {
        get() {
          throw new window.DOMException("blocked", "SecurityError");
        },
      });
    },
  );
  view.button.click();
  await waitFor(() => !view.button.disabled);
  assert.equal(posts, 1);
  assert.match(view.dom.window.document.body.textContent, /同步完成/);
  view.dispose();
  view.dom.window.close();
});
test("invalid resume metadata is discarded instead of permanently blocking sync", async () => {
  for (const invalid of [
    "1",
    "[]",
    '{"requestKey":"bad"}',
    '{"taskId":"invalid/path"}',
  ]) {
    let posts = 0;
    const view = setup(async (url, options) => {
      if (options.method === "POST") {
        posts++;
        return response({ task_id: id }, 202);
      }
      return response({ status: "Succeeded", message: "同步完成" });
    });
    view.dom.window.sessionStorage.setItem("luojia-sync:1", invalid);
    view.button.click();
    await waitFor(() => !view.button.disabled);
    assert.equal(posts, 1, invalid);
    assert.equal(view.dom.window.sessionStorage.length, 0);
    view.dispose();
    view.dom.window.close();
  }
});
test("failed storage removal uses memory so the next click starts a new sync", async () => {
  let posts = 0;
  const view = setup(
    async (url, options) => {
      if (options.method === "POST") {
        posts++;
        return response({ task_id: id }, 202);
      }
      return response({ status: "Succeeded", message: "同步完成" });
    },
    undefined,
    (window) => {
      window.sessionStorage.setItem(
        "luojia-sync:1",
        JSON.stringify({
          taskId: id,
          requestKey: "existing-valid-request-key",
        }),
      );
      window.Storage.prototype.removeItem = () => {
        throw new Error("storage unavailable");
      };
    },
  );
  view.button.click();
  await waitFor(() => !view.button.disabled);
  assert.equal(posts, 0); // Resume the old task once.
  view.button.click();
  await waitFor(() => !view.button.disabled);
  assert.equal(posts, 1); // Do not keep replaying the terminal old task.
  view.dispose();
  view.dom.window.close();
});
test("one click enqueues once, polls to completion and does not store tokens", async () => {
  const calls = [];
  let polls = 0;
  const view = setup(async (url, options) => {
    calls.push({ url, options });
    assert.equal(options.headers.Authorization, "Bearer platform-secret");
    if (options.method === "POST") return response({ task_id: id }, 202);
    return response(
      ++polls === 1
        ? { status: "Running", phase: "fetch" }
        : { status: "Succeeded", message: "同步完成" },
    );
  });
  view.button.click();
  view.button.dispatchEvent(new view.dom.window.Event("click"));
  assert.equal(view.button.disabled, true);
  assert.match(view.button.textContent, /同步中/);
  await waitFor(() => !view.button.disabled);
  assert.equal(calls.filter((c) => c.options.method === "POST").length, 1);
  assert.equal(polls, 2);
  const post = calls.find((c) => c.options.method === "POST");
  assert.equal(JSON.parse(post.options.body).upstream_token, "source-secret");
  assert.ok(post.options.headers["Idempotency-Key"]);
  assert.equal(view.dom.window.sessionStorage.length, 0);
  assert.match(view.dom.window.document.body.textContent, /同步完成/);
  view.dispose();
  view.dom.window.close();
});
test("reload resumes existing task, failed task log is text not HTML", async () => {
  const calls = [];
  const view = setup(async (url, options) => {
    calls.push(options);
    return response({
      status: "Failed",
      message: "发生冲突，需手动解决",
      error_log: "<img src=x onerror=alert(1)>",
    });
  });
  view.dom.window.sessionStorage.setItem(
    "luojia-sync:1",
    JSON.stringify({ taskId: id, requestKey: "existing-valid-request-key" }),
  );
  view.button.click();
  await waitFor(() => !view.button.disabled);
  assert.equal(calls.length, 1);
  assert.notEqual(calls[0].method, "POST");
  assert.equal(view.container.querySelector("img"), null);
  assert.match(view.container.querySelector("pre").textContent, /onerror/);
  assert.equal(view.dom.window.sessionStorage.length, 0);
  view.dispose();
  view.dom.window.close();
});
test("polling failure keeps job record and releases loading state", async () => {
  const view = setup(async (url, options) =>
    options.method === "POST"
      ? response({ task_id: id }, 202)
      : response({ message: "请重新授权" }, 401),
  );
  view.button.click();
  await waitFor(() => !view.button.disabled);
  const stored = view.dom.window.sessionStorage.getItem("luojia-sync:1");
  assert.match(stored, /fixture_task/);
  assert.doesNotMatch(stored, /platform-secret|source-secret/);
  assert.match(view.dom.window.document.body.textContent, /任务记录已保留/);
  view.dispose();
  view.dom.window.close();
});
test("cross-origin API rejected before credentials and deployed widget matches canonical source", () => {
  const dom = new JSDOM('<div id="actions"></div>', {
    url: "https://platform.example/",
  });
  assert.throws(
    () =>
      mountSyncFork({
        document: dom.window.document,
        container: dom.window.document.body,
        repoId: 1,
        apiBase: "https://evil.example",
        fetchImpl: () => {},
      }),
    /同源/,
  );
  const source = fs.readFileSync(require.resolve("../static/sync-fork.js"));
  const deployed = fs.readFileSync(
    require("node:path").resolve(
      __dirname,
      "../../../infra/platform/gitea-custom/public/assets/luojia-sync-fork.js",
    ),
  );
  assert.deepEqual(source, deployed);
  dom.window.close();
});
test("credential dialog returns values then removes all credential inputs", async () => {
  const dom = new JSDOM("<body></body>", { url: "https://platform.example/" });
  const promise = require("../static/sync-fork.js").credentialsDialog(
    dom.window.document,
  );
  const inputs = dom.window.document.querySelectorAll("input[type=password]");
  inputs[0].value = "platform-secret";
  inputs[1].value = "source-secret";
  dom.window.document
    .querySelector("form")
    .dispatchEvent(new dom.window.Event("submit", { cancelable: true }));
  const result = await promise;
  assert.equal(result.platformToken, "platform-secret");
  assert.equal(result.upstreamToken, "source-secret");
  assert.equal(dom.window.document.querySelector("dialog"), null);
  assert.equal(inputs[0].value, "");
  assert.equal(inputs[1].value, "");
  dom.window.close();
});
test("stale or other-account task 404 clears only local resume metadata", async () => {
  const view = setup(async () => response({ message: "任务不可访问" }, 404));
  view.dom.window.sessionStorage.setItem(
    "luojia-sync:1",
    JSON.stringify({ taskId: id, requestKey: "old-valid-user-request-key" }),
  );
  view.button.click();
  await waitFor(() => !view.button.disabled);
  assert.equal(view.dom.window.sessionStorage.length, 0);
  assert.match(view.dom.window.document.body.textContent, /未确认任务已受理/);
  view.dispose();
  view.dom.window.close();
});
test("native repository dashboard mounts only for a writable repository", async () => {
  const source = fs.readFileSync(
    require.resolve("../static/sync-fork.js"),
    "utf8",
  );
  for (const writable of [true, false]) {
    const dom = new JSDOM(
      '<div class="repository file list"><div class="repo-buttons"></div></div>',
      {
        url: "https://platform.example/owner/repo",
        runScripts: "outside-only",
      },
    );
    dom.window.fetch = async (url, options) => {
      assert.equal(url, "/api/v1/repos/owner/repo");
      assert.equal(options.credentials, "same-origin");
      return response({ id: 1, permissions: { push: writable } });
    };
    dom.window.eval(source);
    dom.window.document.dispatchEvent(new dom.window.Event("DOMContentLoaded"));
    await tick();
    assert.equal(
      !!dom.window.document.querySelector("[data-sync-fork]"),
      writable,
    );
    dom.window.close();
  }
});
test("server-rendered writable repo ID mounts private repo without a REST-cookie assumption", async () => {
  const source = fs.readFileSync(
    require.resolve("../static/sync-fork.js"),
    "utf8",
  );
  const dom = new JSDOM(
    '<div class="repository file list"><div class="repo-buttons"></div></div><script data-luojia-sync-repo="7" data-app-sub-url="" data-archived="false" data-mirror="false"></script>',
    {
      url: "https://platform.example/owner/private",
      runScripts: "outside-only",
    },
  );
  let calls = 0;
  dom.window.fetch = async () => {
    calls++;
    return response({}, 404);
  };
  dom.window.eval(source);
  dom.window.document.dispatchEvent(new dom.window.Event("DOMContentLoaded"));
  await tick();
  assert.ok(dom.window.document.querySelector("[data-sync-fork]"));
  assert.equal(calls, 0);
  dom.window.close();
});
