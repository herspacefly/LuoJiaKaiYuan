# Office 与 PDF 文件薄集成层

该目录实现 DOCX、XLSX、PPTX、PDF 与 ONLYOFFICE Document Server 之间的最小安全边界。文件内容和版本仍属于 Gitea/Git/LFS；此处不解析二进制文档，也不创建第二套文档版本系统。

当前 `office/app.py`、`core.py`、`workflow.py` 和 `adapters.py` 已组成可启动的薄服务。仓库文件页会直接在文件内容区域嵌入 DOCX、XLSX、PPTX 或 PDF 编辑器，不再跳到独立页面；后端用当前的一方 OAuth 会话解析仓库 ID 并检查读取/写入权限，不依赖浏览器额外调用仓库 API。首次接入在同源 iframe 内自动完成 PKCE 授权码交换，用户只看到加载过程，不显示授权页；管理员、受限账号或配置不匹配时仍由 Gitea 安全回退。服务不可用时原件下载和历史仍由 Gitea 独立提供。`/platform/lfs/upload` 提供四类文档的上传页，OAuth Token 只保存在服务端。

核心规则包括：

- 只接受 DOCX、XLSX、PPTX、PDF，单文件最大为十进制 100,000,000 字节；
- 校验仓库 ID、分支、仓库内相对路径和 Git blob SHA；
- 使用仓库、分支、路径和 blob SHA 生成 ONLYOFFICE document key；内嵌可写会话另外绑定会话 ID，使并行编辑的草稿隔离；
- 生成中文轻量编辑配置和 HS256 JWT；聊天和审阅保持关闭，PDF 按权限开放批注及表单填写；
- 保留原生仓库导航、文件树、提交信息和文件操作，把 ONLYOFFICE 直接嵌入文件内容区；
  编辑区在桌面端和移动端都有明确高度，避免 iframe 回退到约 300 px 默认高度；
- 文件页内嵌编辑时，“保存”取得当前快照，在下方输入提交说明后才通过 Gitea Contents API 写入 Git/LFS；
- 区分无修改、最终保存和强制保存回调；兼容 Document Server v10 实际附带的
  `lastsave`、`notmodified` 和 `encrypted` 元数据，但仍逐项限制类型并拒绝未知字段；
- 校验回调签名、文档 key 和编辑后文件下载地址，下载地址必须与配置的 Document Server 精确同源。

`office/workflow.py` 已实现与 Web 框架无关的打开/保存流程：只读用户得到预览配置；可写用户保存前重新检查 push 权限和当前 blob SHA；最终写入仍把打开时/上次保存后的 blob SHA 作为 Gitea 更新前置条件，版本变化时拒绝覆盖。对 LFS 文件使用接口的 `lfs_size` 而不是约百字节的指针大小判断 100 MB 上限。

`office/adapters.py` 已实现固定 HTTPS origin、禁止自动重定向、响应大小受限的 Gitea/Document Server 适配器。Gitea 读取先核对当前 blob，再使用 `last_commit_sha` 这个不可变提交通过 `/media` 取得真实 LFS 内容；上传先写精确 `.gitattributes` 规则，再把原件交给 Gitea 原生 clean filter。保存使用 Contents API 的 `branch + sha + content`，并从响应的 `content.sha` 取得下一版本；API 错误正文不会返回给用户。

HTTP 和持久化层当前已经完成：独立 Gitea confidential OAuth、服务端加密访问令牌、现有 integration PostgreSQL 中的短时编辑会话、只读/可写编辑器配置、带 inbox JWT 的原件下载、幂等回调、保存冲突和过期清理。测试部署需要按以下步骤接线：

1. 注册 Gitea OAuth 应用，精确回调为 `OFFICE_PUBLIC_ORIGIN/platform/api/v1/office/auth/callback`，授权范围固定为 `read:user write:repository`；把客户端 ID 配为一方 OAuth 的 `LUOJIA_OFFICE_CLIENT_ID`。客户端密钥仍只属于 Office 服务。
2. 在现有 integration PostgreSQL 运行 `flask --app office.app:create_app init-db`，添加 `office_drafts` 表；Compose 容器入口自动执行。容器维护命令为 `docker exec <office-container> python /usr/local/bin/luojia-office-entrypoint purge-expired`，复用服务自己的凭据加载和降权流程。每 10 分钟执行，清理过期编辑会话及草稿。
3. 配置 Document Server 的 browser/inbox/outbox JWT secret 为同一随机密钥，并启用 outbox token；反向代理必须把 `/platform/office/*`、`/platform/api/v1/office/*` 和 `/platform/lfs/*` 路由到本服务，且这些规则排在 Gitea 之前。若 Document Server 的封装 Node 运行时不能使用测试 CA，可把 `OFFICE_DOCUMENT_STORAGE_ORIGIN` 配为专用内部 Caddy 地址；内部监听只允许 capability/JWT 保护的文件下载和保存回调路径，其余路径统一 404，不能直接关闭 TLS 校验或开放 Office 服务端口。
4. 注入 [配置模板](config.env.example)中的真实值；环境文件、TLS 私钥、Fernet key 和 JWT secret 均为服务用户 0600 文件，不写仓库。
5. 容器测试部署使用 [`Dockerfile`](Dockerfile)、[`office-test.override.yaml`](../../../infra/platform/office-test.override.yaml) 和 [`deploy/container_entrypoint.py`](deploy/container_entrypoint.py)。测试覆盖配置默认使用仓库中的 Caddyfile，并把 Document Server 的浏览器与保存下载 origin 指向平台 HTTPS 地址。已有自定义代理配置的环境通过 `OFFICE_CADDYFILE` 指回原文件，核对其同源 Document Server 路由和独立的内部文件与回调监听。传统主机可使用 `deploy/` 下的 systemd 模板。
6. 启动服务后先检查 `/health`、数据库 `/readiness` 和 Document Server API 脚本，再让文件页显示入口。
7. 使用 ONLYOFFICE Docs 8.0 或更高版本，运行 DOCX/XLSX/PPTX/PDF 打开、保存、冲突和 100 MB 边界检查。浏览器中交替打开文档和文本文件，分别核对绿色按钮、原生铅笔、保存草稿、提交后版本历史、只读模式、重新加载和返回入口。保存草稿后先检查仓库历史，再提交并核对新增的记录和文件内容。跟踪[文档界面检查记录](../../../docs/acceptance/evidence/lfs/2026-12-05-document-ui/README.md)中的部署及验收进度。

本地安装和测试复用 C03 已锁定且带哈希的依赖闭包：

```bash
python3 -m venv services/integration/.local/office-venv
services/integration/.local/office-venv/bin/pip install --require-hashes \
  -r services/integration/c03/requirements.lock
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=services/integration/office:services/integration \
  services/integration/.local/office-venv/bin/python -m unittest \
  discover -s services/integration/office/tests -v
```

开发启动时先从 `config.env.example` 注入配置，再运行：

```bash
PYTHONPATH=services/integration/office:services/integration \
  services/integration/.local/office-venv/bin/flask --app office.app:create_app init-db
PYTHONPATH=services/integration/office:services/integration \
  services/integration/.local/office-venv/bin/gunicorn --bind 127.0.0.1:8094 \
  --workers 2 --certfile /etc/luojia-office/tls.crt \
  --keyfile /etc/luojia-office/tls.key --access-logfile /dev/null \
  'office.app:create_app()'
```

正式代理必须保留公共 `Host`，通过 TLS 连接 `127.0.0.1:8094`，按服务证书的名称和 CA 验证上游；不要使用 `tls_insecure_skip_verify`。OAuth callback query 可能含一次性 code，代理访问日志须对 Office 路径关闭或脱敏。若代理与服务不在同一台主机，先改为专用内网地址和双向受控网络，再相应调整 systemd 监听地址，不能直接公开 8094。

容器化部署可以把 `OFFICE_TRUSTED_PROXY=1` 作为例外：Office HTTP 监听必须只加入一个由该服务和单个 Caddy 实例组成的专用 `internal` 网络，不发布端口；Caddy 负责外部 TLS并传入一跳 `X-Forwarded-Host`/`X-Forwarded-Proto`。没有这层网络隔离时保持 `0`，服务自行终止 TLS。该开关不会信任用户身份头，`X-User-*` 等伪造身份仍统一拒绝。

依据为 ONLYOFFICE 官方的 [配置文档](https://api.onlyoffice.com/docs/docs-api/usage-api/config)、[PDF 编辑说明](https://helpcenter.onlyoffice.com/docs/userguides/pdf-editor/basic-operations/edit-pdf)、[Callback handler](https://api.onlyoffice.com/docs/docs-api/usage-api/callback-handler)、[JWT security](https://api.onlyoffice.com/docs/docs-api/get-started/how-it-works/security/) 和 [document permissions](https://api.onlyoffice.com/docs/docs-api/usage-api/config/document/permissions)。

## 2026-12-05 测试服务器：同源提供编辑器

文件页内嵌编辑器要求 `api.js` 与文档服务资源来自同一站点源，否则浏览器需要单独信任 `office.*` 测试主机，未信任时页面会提示“编辑器暂时没有加载成功”。现网把 `OFFICE_DOCUMENT_SERVER_ORIGIN` 指向平台源（`https://121.199.46.119:18443`），由 Caddy 将 `/web-apps`、`/sdkjs`、`/hosting`、`/coauthoring`、`/fonts`、`/themes`、`/doc`、`/downloadfile`、`/cache`、`/info`、`/healthcheck`、`/converter*`、`/10.*` 转发到 Document Server；`@document_server` 的独立主机路由保留给旧链接。

2026-12-05 测试服务器部署了带 `LUOJIA_OFFICE_CLIENT_ID` 的 Gitea 二进制（SHA-256 `dc6c6800…`），并在 `app.ini` 的 `[oauth2]` 节配置 Office 客户端 ID。符合一方授权条件的账号可以在文件页 iframe 中完成首次授权。旧二进制 `8df1bba5…` 备份在 `/opt/luojia/gitea-binary-backup-20261205/`。
