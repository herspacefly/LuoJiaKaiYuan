# Office 与 PDF 在线查看和编辑接口契约

`121.199.46.119:18443` 测试环境使用 ONLYOFFICE Document Server `10.0.0-169`。部署记录和真实文档验收进度见[文档界面检查记录](../acceptance/evidence/lfs/2026-12-05-document-ui/README.md)。

测试部署由 Caddy 在平台源提供 `/web-apps`、`/sdkjs`、`/coauthoring`、`/doc` 等 Document Server 路径。`OFFICE_DOCUMENT_SERVER_ORIGIN` 使用平台公开 HTTPS origin。浏览器加载资源只需要信任平台证书。

浏览器仍通过 HTTPS 加载编辑器。Document Server 获取原件和发送保存回调时，可以使用 `OFFICE_DOCUMENT_STORAGE_ORIGIN` 指定的内部 Caddy 地址；容器部署当前使用未发布到宿主机的 `http://caddy:8081`。该监听只代理下表两个 capability/JWT 保护的路径，其他路径返回 404。内部 HTTP origin 只接受带显式端口的单段 Docker DNS 名，拒绝 localhost、IP、带点域名、用户信息和附加路径；不允许用关闭 TLS 校验代替此边界。

## 浏览器接口

| 方法与路径 | 输入 | 成功 | 失败 |
| --- | --- | --- | --- |
| `GET /platform/api/v1/office/health` | 无 | `200 {"status":"alive"}` | 服务不可达时文件页不显示 Office 按钮 |
| `GET /platform/api/v1/office/readiness` | 无 | schema v1 和 `office_drafts` 都存在时 `200` | 数据库未初始化为 `503 MIGRATION_REQUIRED` |
| `GET /platform/office/editor` | 文件页 iframe 使用 `owner`、`repo`、`branch`、`path`、`embed=1`；内部调用可使用 `repository_id`、`branch`、`path`，参数各一个 | 后端用当前 OAuth 授权解析仓库 ID，返回带 nonce/JWT 的 100% 宽高编辑器宿主；DOCX/XLSX/PPTX/PDF 共用入口，PDF 使用 `documentType=pdf`；只读用户为 view | 无 Office 会话时进入 OAuth 并在授权后返回同一文件；文件读取失败仅返回通用错误，编辑器加载失败可在当前区域重试 |
| `POST /platform/api/v1/office/draft/{session}` | 当前可写编辑会话、同源 Origin、CSRF、JSON `id`（32–64 位字母、数字、下划线或连字符）；同一版本重试复用 ID，后续修改使用新 ID | 已准备时 `200`，开始生成草稿时 `202`，返回相同请求 ID；已提交的同一请求返回 `unchanged` | 其他保存仍在处理时 `409 DRAFT_IN_PROGRESS`；未能取得当前快照时 `409 DRAFT_NOT_READY`，保留匹配回调的接收状态 |
| `GET /platform/api/v1/office/draft/{session}/{request}` | 当前编辑会话所有者 | 等待中 `202`，收到这一请求的文档快照后 `200 {"status":"saved","id":"…"}` | 未找到或已过期返回 404 或 409 |
| `POST /platform/api/v1/office/commit/{session}` | 同源 Origin、CSRF、JSON `id`、`summary`（1–100 字）、`description`（可空，最多 1000 字） | 把该草稿提交到打开时的分支，返回 `blob_sha` | 草稿不匹配、分支策略拒绝、权限或文件版本变化时返回错误 |
| `GET /platform/api/v1/office/auth/login` | 不接受 query | 跳转 Gitea OAuth，S256 PKCE | 多余参数 400、尝试过多 429 |
| `GET /platform/api/v1/office/auth/callback` | Gitea 返回的单次 state/code | 建立 30 分钟内的服务端会话并回到原文件 | state 重放/错配 400，授权失败 401 |
| `GET /platform/api/v1/office/session` | `__Host-luojia-office` Cookie | 当前用户 ID 和 CSRF token | 未登录或令牌撤销 401 |
| `POST /platform/api/v1/office/auth/logout` | 同源 `Origin`、服务端 Cookie、`X-CSRF-Token` | 删除本服务授权和编辑会话，204 | 缺少/错误 CSRF 403 |
| `GET /platform/lfs/upload` | `owner`、`repo`、`branch`、`directory`；服务端 OAuth 会话 | 返回 DOCX/XLSX/PPTX/PDF 单文件上传页，浏览器不接触 API Token | 未登录跳转 OAuth；无 push 权限统一 404 |
| `POST /platform/lfs/upload` | 同源 `Origin`、CSRF、DOCX/XLSX/PPTX/PDF 与不超过 100 字的版本说明 | 最大 100,000,000 字节；写入 LFS 后 `303` 回到文件页 | 类型/路径/说明错误 400，超限 413，无权 404 |

OAuth scope 固定为 `read:user write:repository`。Gitea 一方 OAuth 补丁只对同源、固定回调、准确 scope、S256 PKCE 的 Office 客户端允许 iframe 自动接续；第三方客户端、管理员、受限账号、跨站请求、额外 scope 或错误回调仍显示原生确认/拒绝。访问令牌以 Fernet 密文存入 integration PostgreSQL，浏览器、编辑器配置、URL和日志都不返回令牌。每次打开重新读取 Gitea 用户、仓库权限和文件元数据；没有 push 时仍可预览但不能保存。

Gitea 的 `oauth2_application.client_secret` 列只保存 bcrypt 哈希。部署时应在 Gitea 中创建应用并立即保存一次性返回的明文密钥；若为了固定 client ID 而直接写数据库，必须写入该明文的 bcrypt 哈希，不能写入明文，否则令牌端点会固定返回 `unauthorized_client: invalid client secret`，LFS 上传页和文件页编辑器都无法完成授权。2026-12-06 的同类故障修复记录见[OAuth 密钥修复](../acceptance/evidence/lfs/2026-12-06-oauth-secret-fix/README.md)。

上传页使用 `Referrer-Policy: same-origin`，使浏览器的同源 HTML 表单提交保留可校验的 `Origin`；其他 Office 接口继续使用 `no-referrer`。这不会替代 CSRF Token：POST 必须同时具备服务端会话、匹配的 Token 和准确同源 `Origin`，缺少任一项仍返回 403。

仓库文件页对 JPG、JPEG、PNG、GIF、WEBP、BMP 使用当前不可变提交的 `/media` 地址显示图片，并提供缩放、90° 旋转、适应窗口和打开原图。该查看器只在浏览器中改变显示效果，不修改或重新编码仓库文件；SVG 暂不进入此查看器，避免把可执行内容当作普通照片嵌入。

文件页顶部提供“查看与编辑”、下载、历史、铅笔和更多操作。侧栏替换文件内容后重新挂载当前文件的编辑器；同源 iframe 上报 `onDocumentReady` 后启用可写文件的铅笔及“保存”。保存生成本次编辑会话的草稿，页面底部填写标题及可选说明后提交。后续修改需要再次保存。提交目标为当前分支，遵循 Gitea 的现有写入策略。 [ONLYOFFICE 编辑器生命周期](https://api.onlyoffice.com/docs/docs-api/get-started/how-it-works/lifecycle-of-opening-editor)

## Document Server 接口

| 方法与路径 | 鉴权 | 行为 |
| --- | --- | --- |
| `GET /platform/api/v1/office/file/{session}?cap=…` | 随机会话 capability + ONLYOFFICE inbox `operation=download` HS256 JWT | 重新确认打开时 blob SHA，使用元数据中的不可变 `last_commit_sha` 通过 Gitea `/media` 返回真实 LFS 文件，最大 100,000,000 字节 |
| `POST /platform/api/v1/office/callback/{session}` | ONLYOFFICE outbox `operation=callback` HS256 JWT；不使用浏览器 CSRF | 非内嵌入口沿用 2/6 写入流程；内嵌入口仅接受与待保存请求匹配的签名 status 6、forcesavetype 0 和 userdata 来生成草稿。status 2/4 关闭内嵌编辑会话，已保存草稿仍可提交；3/7 拒绝。兼容 v10 的 `lastsave` 字符串、可空 `notmodified` 布尔值和 `encrypted` 布尔值；未知字段或错误类型仍拒绝。成功统一 `200 {"error":0}`，失败 `200 {"error":1}` |

内嵌会话使用独立 document key，通过现有 `/coauthoring/CommandService.ashx` HTTPS 代理发送签名 forcesave 命令。匹配回调只从固定 Document Server origin 下载同格式的快照，拒绝跳转、跨源与超限响应。内嵌回调只写草稿。提交时重新检查写权限与当前 blob SHA，由 Gitea Contents API 应用分支规则及 Git LFS clean filter。版本冲突保留草稿，同一个快照重复提交返回已完成结果。 [ONLYOFFICE forcesave](https://api.onlyoffice.com/docs/docs-api/additional-api/command-service/forcesave/)

2026-11-27 的测试服务器实测已经覆盖 OAuth、网页 DOCX 上传、单层 LFS 指针、标准 Git LFS 下载摘要一致、编辑页配置、Document Server 签名原件下载和内部取文档通道。最终保存回调的真实服务器演练和浏览器可视化操作须以[本轮证据](../acceptance/evidence/lfs/2026-11-27-server/README.md)的最新状态为准；协议替身测试不能冒充人工界面验收。

## 数据与过期

`office_grants` 保存短时加密 OAuth 授权；`office_oauth_attempts` 保存 5 分钟一次性 state/PKCE；`office_edits` 保存仓库 ID、分支、路径、打开/当前 blob SHA、document key、capability 摘要和回调幂等摘要；`office_schema_revision` 当前为 v1。`office_drafts` 通过 `init-db` 创建，每个内嵌可写会话保存至多一个短时快照。提交完成清除草稿字节，注销和过期清理随会话级联删除。表位于现有 integration 数据库，不接触 Gitea 数据库。

定时执行 `flask --app office.app:create_app purge-expired` 删除过期授权、登录尝试和编辑会话。恢复后应清空这些短时表并轮换服务会话密钥、Fernet key 和 Document Server JWT secret，要求用户重新授权；Git、LFS 对象和历史不受影响。
