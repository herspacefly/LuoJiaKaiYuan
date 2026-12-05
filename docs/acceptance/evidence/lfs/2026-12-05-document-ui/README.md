# 文档查看与编辑改造检查记录

日期：2026-12-05

## 范围

本轮检查对应任务分支 `codex/office-embedded-editor-20261204`，覆盖：

- DOCX、XLSX、PPTX、PDF 在仓库文件页内统一查看与编辑；
- 编辑区的“返回文件列表”入口；
- 文件页“查看与编辑、下载、历史、更多”操作整理；
- PDF 网页上传、100,000,000 字节上限、ONLYOFFICE 配置及保存权限；
- 图片查看功能的既有回归。

首次本地检查没有操作服务器。下文分别记录当日后续部署和最新的 PR #93 修复部署。

## 本地检查

| 检查 | 结果 |
| --- | --- |
| 七个前端 UI 测试文件 | 42/42 通过；复用仓库锁定的 `jsdom 26.1.0` |
| Office 服务完整测试 | 44/44 通过 |
| Gitea custom、Office 部署和平台测试 | 76/76 通过 |
| JavaScript / Python 语法 | 通过 |
| `git diff --check` | 通过 |

这些结果属于本地单元、DOM 和协议替身检查，不代表真实浏览器中的 Document Server 编辑与保存已经验收。

## 测试服务器只读核对

按 `docs/governance/server-access.md` 使用 Workbench CLI 连接实例
`i-bp1cgu6q2xx1uelxxn18`，只读取 Compose 标签匹配的 `documentserver` 容器及其
`onlyoffice-documentserver` 软件包版本：

- Workbench CLI：`v1.0.4`；没有执行升级；
- 容器：`luojia-b02-a8a11e8d-documentserver-1`；
- ONLYOFFICE Document Server：`10.0.0-169`；
- PDF `documentType` 的最低要求为 ONLYOFFICE Docs 8.0，当前版本满足要求。

未读取容器环境变量、凭据、业务日志或用户数据，未执行部署、重启或写操作。

## 2026-12-05 测试服务器部署

- 源码：`codex/office-embedded-editor-20261204` 合并 `main` 后的提交 `1e10741`；与 `main` 的唯一冲突在 `luojia-onboarding.js`，保留 `main` 的 `open-file` 步骤，并把 `file-view` 文案改为“DOCX/XLSX/PPTX/PDF 在当前文件页直接查看与编辑”。
- 部署对象：`/opt/luojia/a08-core-0aea2ca.lH7xQY/infra/platform/gitea-custom` 的 `luojia-file-view.js`、`luojia-native.css`、`luojia-onboarding.js`、`header.tmpl`、`footer.tmpl`（模板版本 `v=6`／`v=2`），重建 `luojia-review` 之外的 Gitea 容器以加载新模板。
- Office 服务：以 `luojia/cohesive-office:d5d2ca4f5316` 为基础，把 `services/integration/office/office` 覆盖为 `1e10741` 版本后提交为 `luojia/cohesive-office:pr85-1e10741`；用现役 compose 配置重建 `office` 服务。
- 备份与回退：`/opt/luojia/pr85-deploy-20261205/`（`gitea-custom-changed.tgz`、旧 `office.yaml`、旧镜像 ID）。回退时恢复五个自定义文件并重启 Gitea，把 `office.yaml` 改回 `d5d2ca4f5316` 后 `docker compose ... up -d --no-deps office`。
- 实测：`office` 与 `gitea` 容器 `healthy`；`/api/healthz`、`/review/healthz`、`/platform/api/v1/office/health`、`/platform/api/v1/office/readiness` 均 200；`/assets/luojia-file-view.js?v=6` 含内嵌编辑器逻辑；`embed=1` 匿名访问返回 302 登录跳转，重复 `embed` 返回 400。
- 已知边界：本机没有 1.27.3 Go 工具链，未重建带 `LUOJIA_OFFICE_CLIENT_ID` 的 Gitea 二进制，因此 iframe 内首次仍会看到 Gitea 原生同意页，点击后进入编辑器；要消除这一步需按 `gitea-first-party-oauth/README.md` 重新构建并在 `app.ini` 配置该客户端。

## PR #93 修复及现役部署

2026-12-05，按用户要求对 PR #92 `d60fa2e` 静态复核后，在独立分支提交修复 `3c1f030f8d03d68e03d07340a042fce2bc2a0b8e`，创建 [PR #93](https://github.com/herspacefly/LuoJiaKaiYuan/pull/93)。修复保存请求与修改版本混淆、迟到回调被丢弃、短暂断线无法再次保存，以及浏览器前进后退绕过离开确认的问题。草稿请求新增必填 JSON `id`，同次重试复用 ID，后续修改使用新 ID。无法确认快照时返回错误，用户可先在编辑器内保存再重试。

使用 Workbench 在沙箱外执行后恢复服务器连接。目标仍为 `https://121.199.46.119:18443`。现役 Office 镜像从 `luojia/cohesive-office:pr85-fix-3d334cd` 更新为 `luojia/cohesive-office:pr92-3c1f030`，新镜像只覆盖四个 Office Python 模块及容器入口。Compose 重建 Office 时先执行 `init-db`，确认新增 `office_drafts` 表和 readiness 后发布文件页 JS v9、原生样式 v3，并重启 Gitea 加载模板。模板只替换对应版本参数，保留现役其他定制。

运行命令包括 `git diff --check`、Office 10 个 Python 文件的 `ast.parse`、文件页脚本和 UI 用例的 `node --check`，均通过。新增回归用例已保存，本轮按用户要求未执行测试套件。部署使用 `docker build --network=none`、现役 Compose 参数的 `up -d --no-deps office`、目标 Gitea 容器重启和容器维护命令。新增 `/etc/cron.d/luojia-office-pr92-purge`，每 10 分钟执行 `purge-expired`，已核对 `crond` 活跃并执行一次清理命令。

部署核验确认 Office、Gitea、Document Server、Caddy 均为 `healthy`，五个相关 HTTPS 健康或脚本端点返回 200。核对了四个 Office 模块的镜像内 SHA-256，公开 JS/CSS 与发布文件的摘要一致。首页渲染 JS v9，CSS v3 属于登录后模板分支，已静态检查该引用。原始脱敏结果见 [pr93-deployment.json](pr93-deployment.json)。

备份目录为 `/opt/luojia/office-pr92-20261205-3c1f030/backup`，保存原四个前端文件、旧 Office 覆盖配置、镜像 ID 和 integration 数据库备份。回退命令为 `workbench exec -i i-bp1cgu6q2xx1uelxxn18 -c '/opt/luojia/office-pr92-20261205-3c1f030/rollback.sh'`。它恢复旧服务配置和前端文件并重启相关服务，保留新增表和现有数据。回退脚本已作 Python 3.6 语法兼容核对，实际回退未运行。

PR #93 保持 Draft 并以 PR #92 分支为基线。前序 PR #85/#91/#92 的合入路径及真实浏览器文档验收仍需后续完成。

随后 GitHub 自动运行的 Code regressions #15 报告 Office 一项失败。旧 `test_token_only_closed_callback_closes_session` 使用默认内嵌入口，却断言 status 4 必须关闭会话，与断线重连修复冲突。现将此用例明确改为独立编辑器入口，继续验证该入口的关闭行为；内嵌入口的 status 4、status 1 与随后保存由新增重连用例覆盖。修正只影响测试，部署版本继续使用 `3c1f030`。本地差异和 Python 语法检查通过，后续自动 CI 的实际状态见 PR #93。

## 尚未完成

- 使用真实 PDF、DOCX、XLSX、PPTX 人工检查打开、返回、修改和保存；
- 核对管理员首次授权回退及只读用户界面；
- 在窄屏浏览器检查操作栏和“更多”弹层。
