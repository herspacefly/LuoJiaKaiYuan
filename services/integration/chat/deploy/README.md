# 同站启用和回退

聊天由平台同一 HTTPS 站点提供 `/chat/` 和 `/platform/api/v1/chat/`。默认路由返回 404。Gitea 登录前首页和普通账号仪表板在健康检查成功后显示入口。

1. 在 Gitea 注册一个专用 confidential OAuth 应用，精确回调为 `https://<站点>/chat/oauth/callback`。保持 C03 的应用和配置独立。聊天请求 `write:user write:repository`。Gitea 28.3.0 的普通账号 OAuth 实测中，使用 `read:user write:repository` 调用建库返回 403，改用上述两个写 scope 返回 201。给聊天使用现有 integration 数据库的受控连接地址。保留数据库的内部网络限制和独立角色。
2. 在 Linux 平台主机准备专用 `luojia-chat` 服务用户与组，以及 `/etc/luojia-chat/service.env`（0600）和平台 CA 公钥。按 [配置示例](../config.env.example) 填写站点、OAuth、数据库、加密密钥和模型提供方预设。将锁定依赖安装到服务单元引用的虚拟环境，按实际检出位置调整单元路径。
3. 安装本目录三个 systemd 单元，启动 `luojia-chat.service` 和 `luojia-chat-purge.timer`。服务启动时迁移聊天表，然后在 `/run/luojia-chat/chat.sock` 接收代理请求。为 Caddy 配置访问这个套接字的组权限。
4. 使用原生 Caddy 的部署，在站点进程环境设置 `LUOJIA_CHAT_ENABLED=true` 后验证并加载 [Caddy 配置](../../../../infra/platform/Caddyfile)。现用站点若有不同的 Gitea 上游，在同一个站点中加入 `@chat` 路由块并保留现有默认处理。原生 Caddy 的服务账号须能访问 `luojia-chat` 组的套接字。

Linux Compose 部署可使用 [opt-in overlay](../../../../infra/platform/chat.compose.yaml)。它仅给 Caddy 增加套接字只读挂载、访问组和路由开关。先确认连接的是本项目的 Compose 项目，并设置 `CHAT_PROXY_GID` 为主机 `luojia-chat` 组的数字 GID。在仓库根目录检查、重启同一项目的 Caddy。

```sh
docker compose --env-file infra/platform/.local/platform.env \
  -f infra/platform/compose.yaml -f infra/platform/chat.compose.yaml config --quiet
docker compose --env-file infra/platform/.local/platform.env \
  -f infra/platform/compose.yaml -f infra/platform/chat.compose.yaml \
  up -d --no-deps --force-recreate caddy
```

检查原站点、`/chat/healthz` 和首页入口，再用普通账号完成 OAuth 和一轮聊天。服务使用同站 HTTPS 和精确回调地址，代理配置应避免记录回调查询参数。生产数据库和公共服务的启用由平台维护者在已授权窗口执行。

回退时移除开关或用上述命令重建 Caddy 时省略 `-f infra/platform/chat.compose.yaml`。核对传统站点可达、聊天路由返回 404、首页入口消失。路由回退保留数据卷和聊天表。若需停用聊天进程，先停止清理计时器，再停止聊天服务。

## 隔离 HTTPS 冒烟

脚本使用随机回环端口和临时目录，启动 Gitea 28.3.0 原生二进制、锁定的 Caddy 2.11.9、PostgreSQL 和 Chromium。Gitea 实例使用独立 SQLite，聊天服务使用真实 PostgreSQL，模型由 HTTPS 协议替身响应。测试退出时停止并清理临时实例。测试报告只保留检查名称和状态。

为测试准备 Gitea [原生发布二进制](https://dl.gitea.com/gitea/28.3.0/)、项目锁定 Caddy、PostgreSQL 的 `bin` 目录、Chromium 和已安装的 Playwright Node 包。脚本运行前校验 Gitea 和 Caddy 的二进制哈希。使用已安装 C03 锁定依赖的 Python 解释器运行。

```sh
python services/integration/chat/deploy/verify_real.py \
  --gitea <Gitea二进制> --caddy <Caddy二进制> --pg-bin <PostgreSQL-bin目录> \
  --browser <Chromium二进制> --playwright <node_modules/playwright目录> \
  --report /tmp/luojia-chat-report.json
```

加 `--scope-only` 可仅运行 Gitea OAuth scope 和禁用路由检查，此时无需传入 PostgreSQL、Chromium 和 Playwright。完整冒烟覆盖网页入口、登录和配置、附件与建库、Diff、复制 JSON 和路由回退。Compose 运行与商业模型 API 冒烟需在相应环境单独验证。
