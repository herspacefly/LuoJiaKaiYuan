# 同站启用和回退

聊天由平台同一 HTTPS 站点提供 `/chat/` 和 `/platform/api/v1/chat/`。默认路由返回 404。Gitea 登录前首页和普通账号仪表板在健康检查成功后显示入口。

1. 在 Gitea 站点管理 `/-/admin/applications` 注册专用 confidential OAuth 应用，精确回调为 `https://<站点>/chat/oauth/callback`，保留二次授权。创建页的客户端密钥写入服务环境文件。站点级应用独立于管理员或普通验收账号。保持 C03 的应用和配置独立。聊天请求 `write:user write:repository`。Gitea 28.3.0 的普通账号 OAuth 实测中，使用 `read:user write:repository` 调用建库返回 403，改用上述两个写 scope 返回 201。
2. 在 Linux 平台主机准备专用 `luojia-chat` 服务用户与组，以及 root 所有、权限为 0600 的 `/etc/luojia-chat/service.env`。按 [配置示例](../config.env.example) 填写站点、OAuth、数据库、加密密钥和模型提供方预设。用服务主机经实际出站路径验证同一个 HTTPS 站点及其 CA。使用私有 CA 时将核对过的公开根证书路径填入 `CHAT_CA_FILE`。证书可放在 `root:luojia-chat`、权限为 0750 的配置目录中，启动前用 `runuser -u luojia-chat -- test -r <证书路径>` 检查服务用户可读。另核实服务用户可以通过内部地址连接现有 `integration` 数据库及独立角色，保留 PostgreSQL 内网配置。
3. 使用 Python 3.12 建立服务虚拟环境，按 [C03 requirements.lock](../../c03/requirements.lock) 安装锁定依赖。解释器、虚拟环境和源码需位于服务用户可读取且 `ProtectHome=true` 仍可访问的位置。安装本目录三个 systemd 单元，按实际安装位置调整单元路径，然后启动 `luojia-chat.service` 和 `luojia-chat-purge.timer`。服务启动时迁移聊天表，然后在 `/run/luojia-chat/chat.sock` 接收代理请求。为 Caddy 配置访问这个套接字的组权限。
4. 在同一个 HTTPS 站点加入 [Caddy 配置](../../../../infra/platform/Caddyfile) 的聊天路由，保留实际 Gitea 上游、证书设置和其他路由。使用原生 Caddy 时，在站点进程环境设置 `LUOJIA_CHAT_ENABLED=true` 后验证并加载配置。原生 Caddy 的服务账号须能访问 `luojia-chat` 组的套接字。把聊天入口相关模板改动合入现有 Gitea custom 树，再按实际服务的模板加载方式应用。

Linux Compose 部署可使用 [opt-in overlay](../../../../infra/platform/chat.compose.yaml)。它仅给 Caddy 增加套接字只读挂载、访问组和路由开关。复用现役 Compose 项目名、环境文件、主配置和所有在用的覆盖文件。设置 `CHAT_PROXY_GID` 为主机 `luojia-chat` 组的数字 GID。以下 Bash 示例中的 `compose` 数组应按现役实例填入覆盖文件及路径。

```sh
compose=(docker compose --project-name "<现役项目名>" --env-file "<现役环境文件>" -f "<现役主配置>")
"${compose[@]}" -f "<chat.compose.yaml>" config --quiet
"${compose[@]}" -f "<chat.compose.yaml>" up -d --no-deps --force-recreate --pull never caddy
```

检查原站点、`/chat/healthz` 和首页入口，再用普通账号完成 OAuth 和一轮聊天。服务使用同站 HTTPS 和精确回调地址，代理配置应避免记录回调查询参数。生产数据库和公共服务的启用由平台维护者在已授权窗口执行。

升级后应通过同站代理验证 `POST /platform/api/v1/chat/turns/stream` 返回 `text/event-stream`，并用浏览器确认首段文字在最终回执前显示。沿用当前 Caddy 反代，保持 SSE 响应的事件逐段送达。数据库迁移是增量变更。需要回退版本时，恢复上一个聊天服务的 systemd 单元和源码路径，保留新增表和旧有数据。

回退时移除开关，或用上述命令重建 Caddy 时仅省略 `-f "<chat.compose.yaml>"`。核对传统站点可达、聊天路由返回 404、首页入口消失。路由回退保留数据卷和聊天表。若需停用聊天进程，先停止清理计时器，再停止聊天服务。

## 珞珈开源现役实例

2026-11-25 在现役 HTTPS 站点启用。2026-11-27 升级至 `f4d9417aa6896ab00f4b053560e34bfeea8730ba`。Gitea 登录前首页和普通账号仪表板的共用导航提供入口，站点沿用内部 CA。 [现役工作台](https://121.199.46.119:18443/chat/)

实际 Compose 项目为 `luojia-b02-a8a11e8d`。维护时保留 `pr43-onboarding.override.json`，并使用现役目录中的 `chat.override.json` 挂载聊天套接字。聊天服务与清理计时器均已启用。现役源码、`deployed.json` 和上一版 systemd 单元快照位于 `/opt/luojia/chat-release-f4d9417aa689/`。上一版源码位于 `/opt/luojia/chat-release-2f5d780d796a/`。现役版本复用 `/opt/luojia/chat-release-34064f695be2/` 的锁定 Python 3.12.16 运行时和依赖。Agent 模式和审批记录使用现有轮次表，旧对话和回执继续保留。

现役升级通过 27 项检查，覆盖普通账号 OAuth、Agent 模式校验、会话搜索、SSE 持久回执和 Gitea 健康。临时账号、授权和对话数据已移除。隔离的 Gitea、Chromium、Caddy 与 PostgreSQL 联调通过 57 项，覆盖三种权限模式、私有仓库读取、审批重放拒绝、实际分支及提交推送、创建合并请求、拒绝设置修改和原有 SSE/桌面界面回归。模型使用 HTTPS 协议替身。现役服务账号的匿名 README 搜索返回真实 GitHub 结果，商业模型和余额查询需个人 Key。

## 隔离 HTTPS 冒烟

脚本使用随机回环端口和临时目录，启动 Gitea 28.3.0 原生二进制、锁定的 Caddy 2.11.9、PostgreSQL 和 Chromium。Gitea 实例使用独立 SQLite，聊天服务使用真实 PostgreSQL，模型由 HTTPS 协议替身响应。测试退出时停止并清理临时实例。测试报告只保留检查名称和状态。

为测试准备 Gitea [原生发布二进制](https://dl.gitea.com/gitea/28.3.0/)、项目锁定 Caddy、PostgreSQL 的 `bin` 目录、Chromium 和已安装的 Playwright Node 包。脚本运行前校验 Gitea 和 Caddy 的二进制哈希。使用已安装 C03 锁定依赖的 Python 解释器运行。

```sh
python services/integration/chat/deploy/verify_real.py \
  --gitea <Gitea二进制> --caddy <Caddy二进制> --pg-bin <PostgreSQL-bin目录> \
  --browser <Chromium二进制> --playwright <node_modules/playwright目录> \
  --report /tmp/luojia-chat-report.json
```

加 `--scope-only` 可仅运行 Gitea OAuth scope 和禁用路由检查，此时无需传入 PostgreSQL、Chromium 和 Playwright。完整冒烟还覆盖站点级 OAuth 应用注册、网页入口、模型配置、流式回复及停止、对话分支及归档、附件与建库、Diff、复制 JSON 和路由回退。Compose 运行与商业模型 API 冒烟需在相应环境单独验证。
