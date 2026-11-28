# 同站启用与回退

发布审核由平台同一 HTTPS 站点提供 `/review/` 与 `/platform/api/v1/review/`，默认路由返回 404。
未登录页与普通账号仪表板通过 `gitea-custom/templates/custom/extra_links.tmpl` 显示“发布审核”入口。

1. 在 Gitea 站点管理 `/-/admin/applications` 注册专用 confidential OAuth 应用，精确回调
   `https://<站点>/review/oauth/callback`，scope 为 `read:user read:repository write:repository`。
   创建页给出的客户端密钥写入服务环境文件，不进入源码、聊天或截图。
2. 在 Linux 平台主机准备专用 `luojia-review` 服务用户与组，以及 `root` 所有、权限 `0600` 的
   `/etc/luojia-review/service.env`（参考 [配置示例](../config.env.example)）。站点自签证书时，
   把已核对的公开根证书放到 `/etc/luojia-review/ca.crt`（`root:luojia-review`、`0640`）。
   `REVIEW_SESSION_DIR` 由 systemd `StateDirectory` 创建，属主服务用户、权限 `0700`。
3. 复用现役锁定 Python 3.12 运行时与 C03 依赖安装本服务源码，安装
   [systemd 单元](luojia-review.service)，启动前会执行幂等的 `init-db`（建 `review` schema 与两张表），
   随后在 `/run/luojia-review/review.sock` 接收代理请求。
4. 在同一 HTTPS 站点加入 `infra/platform/Caddyfile` 中的审核路由，保留 Gitea 上游、证书设置和其他路由。
   使用原生 Caddy 时，在站点进程环境设置 `LUOJIA_REVIEW_ENABLED=true` 后验证并加载配置；
   代理服务账号需能访问 `luojia-review` 组的套接字。
5. Linux Compose 部署可使用 [opt-in overlay](../../../infra/platform/review.compose.yaml)：
   它只给 Caddy 增加套接字只读挂载、访问组与路由开关，复用现役项目名、环境文件和全部覆盖文件。
   设置 `REVIEW_PROXY_GID` 为主机 `luojia-review` 组的数字 GID。

```sh
compose=(docker compose --project-name "<现役项目名>" --env-file "<现役环境文件>" -f "<现役主配置>")
"${compose[@]}" -f "<review.compose.yaml>" config --quiet
REVIEW_PROXY_GID=<luojia-review gid> "${compose[@]}" -f "<review.compose.yaml>" \
  up -d --no-deps --force-recreate --pull never caddy
```

检查原站点、`/review/healthz` 与登录后入口，再用普通账号和审核员账号各完成一次流程。
生产数据库和公共服务的启用由平台维护者在已授权窗口执行。

升级后应通过同站代理验证 `GET /review/healthz` 返回 `{"status":"alive"}`、
`GET /platform/api/v1/review/session` 未登录返回 401，并用浏览器确认导航入口与审核时间线。
数据库迁移是增量变更（`CREATE TABLE IF NOT EXISTS`）。回退时恢复上一版 systemd 单元与源码路径，
保留新增表与既有数据。

回退时移除开关或省略 `-f "<review.compose.yaml>"` 重建 Caddy，核对传统站点可达、审核路由返回 404、
首页入口消失；路由回退不删除数据卷和审核表。停用服务先停 `luojia-review.service`。
