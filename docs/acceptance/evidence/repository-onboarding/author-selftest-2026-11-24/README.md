# PR #43 作者自测补全

2026-11-24（Asia/Shanghai）。本轮由 Codex 代作者执行自测，依据用户明确要求“没有完成的话，替我完成自测”。非作者人工审批不作为本轮作者自测前置；本记录不冒称非作者独立评审，不执行 PR 合并或现役部署。

被测 PR 原提交为 `43441bbdb8f4cd1922559af4b79a14493993a9f7`。独立工作副本合入当前默认分支 `f2bb178` 的密码长度配置更新，再补充真实 PostgreSQL/浏览器探针。产品页面脚本与原 PR 字节一致；本轮修正的是新增测试对上游 CSRF 实现的假设，没有把它包装成产品缺陷修复。最终真实报告绑定探针、配置工具、页面脚本、footer 和浏览器脚本的 SHA-256。

## 实际结果

| 检查 | 本轮结果 | 证据 |
| --- | --- | --- |
| 平台单元/协议测试 | 160 项：148 通过、12 个需 root 的跨 UID 用例跳过 | [原始输出](unit-tests.txt) |
| jsdom 页面逻辑 | 5 项通过 | [原始输出](ui-tests.txt) |
| 实际 Compose 模型 | 通过；Gitea 出站、数据库内部网络及两项只读 UI 挂载正确，没有启动正式平台 | [报告](compose.json) |
| 独立 PostgreSQL + 原生 API | 22 项通过，临时资源清理成功 | [报告](postgres-api.json) |
| 默认 SQLite 探针回归 | 22 项通过，新增测试参数未破坏原有默认用法 | [报告](sqlite-regression.json) |
| PostgreSQL + 原生页面 + 真实 Chromium | 33 项通过，临时资源清理成功 | [最终报告](browser-final.json) |
| Python 编译、JavaScript 语法及 Git 差异 | 实际执行通过 | 下节命令 |

最终组合使用锁定的 Gitea 28.3.0 rootless 与 PostgreSQL 17.11 镜像；数据库只有临时内部网络，没有发布数据库端口，Gitea 使用独立非超级用户数据库角色。Chromium 141.0.7390.37 / Playwright 1.56.1 / Node 22.23.2 执行真实页面，浏览器凭据通过 stdin 传给子进程，不写证据或浏览器轨迹。

浏览器验证了原生登录、创建默认选项、一次点击创建 README、重名可见错误、跨站提交 403、迁移 URL 自动填写名称、用户手改名称保留、只提交一次即完成原生迁移任务、禁止来源的可见错误、页面无 JavaScript 异常和匿名创建转登录。API 另覆盖旧零配额归一、连续建库、权限、分支/tag OID 对照、`git fsck --full --strict` 及失败来源。

## 失败记录与修正依据

[首次](browser-attempt-1.json)和[诊断](browser-diagnostic.json)都因探针错误要求初始 DOM 必须存在 `_csrf` 隐藏输入而失败。诊断显示自定义脚本已执行、按钮已增强、README 初始化已勾选。移除这项错误假设后，真实点击创建及重名提示通过；[第二次](browser-attempt-2.json)又验证出“没有 token 的同源请求必须 403”的假设不适用于这个版本。

核对 Gitea 28.3 [原生路由](https://github.com/go-gitea/gitea/blob/v28.3.0/routers/web/web.go)后，确认其使用 Go `http.NewCrossOriginProtection`，不是隐藏 token 模式。最终改为实际携带恶意 Origin 与 `Sec-Fetch-Site: cross-site` 的请求必须 403，并保留成功的真实表单提交检查。[第三次](browser-attempt-3.json)全部通过，随后只补充探针说明并再次运行，生成绑定最终源码的 `browser-final.json`。旧失败记录不覆盖、不改记 PASS。

## 复跑

从仓库根运行；测试依赖仅装入被忽略的本地目录，不进入平台运行依赖：

```bash
python3 -m unittest discover -s infra/platform -p 'test_*.py' -v
mkdir -p -m 700 infra/platform/.local
npm install --prefix infra/platform/.local/author-selftest --no-audit --no-fund jsdom@26.1.0 playwright@1.56.1
NODE_PATH=infra/platform/.local/author-selftest/node_modules node --test infra/platform/test_repository_ui.cjs
PLAYWRIGHT_BROWSERS_PATH="$PWD/infra/platform/.local/author-selftest/browsers" \
  infra/platform/.local/author-selftest/node_modules/.bin/playwright install chromium --no-shell
NODE_PATH=infra/platform/.local/author-selftest/node_modules \
PLAYWRIGHT_BROWSERS_PATH="$PWD/infra/platform/.local/author-selftest/browsers" \
  python3 infra/platform/verify_repository_onboarding.py --database postgres --browser --report /tmp/new-author-browser-report.json
node --check infra/platform/verify_repository_browser.cjs
python3 -m py_compile infra/platform/verify_repository_onboarding.py
git diff --check
```

要求 Chromium 的宿主动态库。本机缺少 libnss3/libnspr4/libasound2t64，使用 Ubuntu 已配置软件源下载并仅解压到被忽略的 `system-libs/extracted`，通过 `LD_LIBRARY_PATH` 提供给本次进程，没有修改宿主系统库或服务器。此类环境需要在上述最后的真实命令前设置该解压目录的 `usr/lib/x86_64-linux-gnu`；已有完整浏览器依赖的开发机无需设置。

## 边界与下一步

本轮是作者功能自测通过，覆盖公共 GitHub 代码迁移。作者自测时仅只读核对 ECS，配额仍是 `0`，未在该轮部署。随后用户已授权 AI 接续现役部署，实际 HTTPS/定制主题验收通过，见[后续部署记录](../live-deployment-2026-11-24/README.md)。真实私有 GitHub 来源仍未运行，不用临时 HTTP 组合的 PASS 替代后续实机结果。12 项跨 UID 测试因当前账号无免密 root 权限跳过，未将其记为通过。

任意导入的 secret/SAST/SCA、首写保护与可信发布仍未接线，不计为通过。没有运行导入仓库的任何安装、构建、测试或工作流，也没有调用模型。部署仍按[维护说明](../../../../../infra/platform/repository-onboarding.md)执行；用户可依其本次授权自行审核、合并和部署。
