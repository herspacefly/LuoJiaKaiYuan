# 文档查看与编辑改造检查记录

日期：2026-12-05

## 范围

本轮检查对应任务分支 `codex/office-embedded-editor-20261204`，覆盖：

- DOCX、XLSX、PPTX、PDF 在仓库文件页内统一查看与编辑；
- 编辑区的“返回文件列表”入口；
- 文件页“查看与编辑、下载、历史、更多”操作整理；
- PDF 网页上传、100,000,000 字节上限、ONLYOFFICE 配置及保存权限；
- 图片查看功能的既有回归。

本轮没有部署分支、重启服务、修改服务器配置、写入测试仓库或创建测试账号。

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

## 尚未完成

- 使用真实 PDF、DOCX、XLSX、PPTX 人工检查打开、返回、修改和保存；
- 核对管理员首次授权回退及只读用户界面；
- 在窄屏浏览器检查操作栏和“更多”弹层。
