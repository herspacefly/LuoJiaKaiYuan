# LFS 与 Office 测试服务器联调记录（2026-11-27）

## 结论与边界

本记录对应用户明确指定的测试实例 `https://121.199.46.119:18443`，不代表生产容量、正式发布或人工验收签署。实例通过项目约定的 Workbench CLI 操作；未使用 SSH，未修改 GitHub 默认分支或保护规则。

截至本记录更新时，原生 Git LFS、独立网页 Office 上传、OAuth、ONLYOFFICE 编辑器配置、Document Server 签名原件下载和最终保存新 LFS 版本已经通过真实组件联调。浏览器可视化编辑仍需要人工使用已信任测试 CA 的浏览器确认。

## 测试环境

| 项目 | 实测值 |
| --- | --- |
| Gitea | `28.3.0`，原生 LFS 已启用 |
| 公共入口 | `https://121.199.46.119:18443` |
| Compose project | `luojia-b02-a8a11e8d` |
| Document Server | `onlyoffice/documentserver@sha256:ca17889f10b11141cc6441836aebdd2835cf3e1b49681b2fd6e155c94b7850b3` |
| Office 候选镜像 | `luojia/office:test-20261127-v11`（本地镜像 ID `sha256:59b5c6034cad…`）；最终 PR 不依赖该本地 tag 作为发布物 |
| 测试仓库 | 隔离私有仓库 `lfs-live-1127a/lfs-live-test` |
| 发布端口 | 仅 Caddy 发布 `18443`；Office、PostgreSQL、Gitea 和 Document Server 无新增宿主端口 |

## 已运行检查

| 检查 | 实际结果 | 类型 |
| --- | --- | --- |
| Compose 服务状态 | Caddy、Gitea、PostgreSQL、Office、Document Server 均 healthy | 真实部署检查 |
| LFS 精确上限 | 100,000,000 字节 push/pull、`git lfs fsck` 和 SHA-256 一致；100,000,001 字节为 422 | 标准 `git-lfs 3.8.1` 真实集成 |
| 私有仓库匿名访问 | clone 被拒绝 | 真实权限检查 |
| OAuth 上传页 | 未登录跳转 Gitea 授权，授权后返回 multipart 上传页 | 真实 OAuth/HTTP 联调 |
| 浏览器 CSRF 来源策略 | 人工提交暴露 `no-referrer` 导致表单 `Origin: null`；v9 改为仅上传页 `same-origin`，公网响应头已复核，缺少来源仍被单元测试拒绝 | 人工发现、标准核对、真实部署与隔离测试 |
| Office 文件页入口 | 人工验收发现通用“在线编辑”误入 Gitea 原生 LFS 编辑页；v2 脚本对 Office 隐藏原生文本编辑，仅保留“下载原件”和“在线预览/编辑 Office” | 人工发现、10 项 Node 测试、真实部署检查 |
| 编辑器空白页 | 浏览器未信任独立文档主机的测试 CA 时无法加载 `api.js`；v11 增加加载状态、10 秒超时、失败说明和文档服务检查入口，检查链接在信任 CA 后返回 `true` | 人工发现、37 项镜像测试、真实 TLS/HTTP 检查 |
| DOCX 网页上传 | `303` 回到 `office/lfs-acceptance-v2.docx` 文件页 | 真实网页等价请求 |
| LFS 存储形态 | Git blob 为单层 129 字节指针，声明原件 1,026 字节 | 真实 Git/LFS 检查 |
| LFS 原件下载 | `git lfs fetch origin origin/main` 后与上传 DOCX `cmp` 一致 | 标准客户端真实集成 |
| Office 编辑页 | HTTP 200；`mode=edit`、`documentType=word`、编辑权限 true、配置 JWT 存在 | 真实服务联调 |
| 错误用途 Token | 用编辑器配置 Token 直接请求文件返回 404 | 真实负向安全检查 |
| Document Server 下载 | inbox 下载 JWT 返回 200，下载 DOCX 与 LFS 原件摘要一致 | 真实容器间集成 |
| Office 最终保存 | 模拟 Document Server status 2 签名回调返回 `{"error":0}`，生成 `docs: 在线保存 lfs-acceptance-v2.docx` 提交 | 真实服务器集成 |
| 保存后 LFS | 最终候选复验的新 Git blob 为单层 129 字节指针，声明修改版 DOCX 1,027 字节；标准 LFS 下载与修改版 `cmp` 一致 | 真实 Git/LFS 检查 |
| Office/LFS 单元测试 | 最终候选 37 项通过；包含同源策略、缺少 Origin 拒绝、上传前 push 权限、冲突、JWT、100 MB、上传和保存；`ResourceWarning` 视为错误 | 服务器 v9 镜像隔离测试 |
| 其他相关检查 | 前端 Node 9 项、LFS 部署工具 5 项、Compose config、Shell/Python 语法和 `git diff --check` 通过 | 本地检查 |

最终候选把 Office 与 Document Server 的非内部出网网络拆分：Office 只加入 `data`、`office_proxy`、`office_egress`，Document Server 只加入 `document_proxy`、`document_egress`。网络拆分后重新运行公共 health/readiness/API 脚本、签名下载及最终保存，结果仍通过。交付前复核还把仓库与 push 权限检查提前到上传页渲染和文件读取之前，只读用户直接得到统一 404。人工首轮上传发现 `Referrer-Policy: no-referrer` 按 Fetch 标准会把普通表单 POST 的 `Origin` 置为 `null`，与后端严格来源校验冲突；v9 仅为上传页改用 `same-origin`，保留 CSRF Token 与严格同源检查。随后文件页验收发现通用“在线编辑”会把 Office LFS 文件误导到 Gitea 原生文本编辑器；v2 文件页脚本已移除此错误入口并通过查询参数强制缓存更新。编辑器空白页进一步确认是浏览器只绕过主站证书、没有信任独立文档主机证书造成；v11 不绕过 TLS，而是显示加载失败原因和可操作的检查入口。部署后五个项目容器均为 healthy，公网上传响应头、v2 脚本、Document Server 脚本和检查端点已确认。测试结束后已删除临时个人 API Token（HTTP 204）以及本轮 Cookie、OAuth state、签名 Token 和回调 JSON；保留 OAuth 应用、测试账号、私有测试仓库和无敏感测试文档供人工验收。

联调过程中发现并修复了三项只有真实环境才能暴露的问题：Caddy 漏转发 `/platform/lfs/*`；Gitea LFS Batch 的逐跳 `Transfer-Encoding` 不适合由 Python 客户端原样转发；预先生成指针再调用 Contents API 会被 Gitea clean filter 二次包装。最终实现删除自写上传传输层，改为“先提交精确 `.gitattributes`，再把原件交给 Gitea 原生 clean filter”，真实结果为单层指针。

另一个真实问题是 Gitea `/media` 的 `ref` 需要提交或分支，不能直接使用文件 blob SHA。当前实现重新确认文件仍是打开时 blob，再使用 Contents API 返回的不可变 `last_commit_sha` 下载，避免把 blob SHA 误作 ref，也避免下载过程中跟随可变化分支。

## 待人工验收

1. 在已信任测试 CA 的浏览器登录测试站点。
2. 进入一个有 push 权限的私有测试仓库，点击“上传 LFS 文档”。
3. 上传一个 DOCX、一个 XLSX、一个 PPTX，确认返回文件页并能下载原件。
4. 点击“在线编辑 Office”，分别修改一处明显内容并保存。
5. 刷新历史，确认每次保存新增一个 commit；重新下载后用本地 Office 打开并看到修改。
6. 用只读账号打开同一文件，确认只能预览；同时修改同一文件制造冲突，确认旧编辑会话不能覆盖新版本。
7. 分别验证 100,000,000 字节成功、100,000,001 字节被拒绝。大文件边界已经由标准 Git LFS 客户端实测，人工网页验收可以使用可控测试文件，不上传敏感材料。

人工验收尚未执行的项目不能写为 PASS。测试 CA 会触发未信任证书页面时，应由负责人先把本轮 CA 安装到专用测试浏览器；不要关闭生产浏览器的全局证书校验。
