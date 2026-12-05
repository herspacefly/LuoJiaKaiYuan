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
   [systemd 单元](luojia-review.service)，启动前会执行幂等的 `init-db`（建立和升级 `review` schema），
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

启用逐轮留档的版本时，启动前的 `flask --app review.app init-db` 会在 `review` schema 增量创建 `review_round_links`，记录新申请与上一轮的关系。原申请和历史事件继续保留。回退服务源码时保留该表。新版单元验证应覆盖撤回、重提、旧轮次阅读及原作者本人更新的时间线。
生产数据库和公共服务的启用由平台维护者在已授权窗口执行。

## 自动静态审查与工作台接线

在审核服务的发布目录中保留同版的聊天协议适配源码。复制并按现役安装位置调整
[`luojia-review-ai.service`](luojia-review-ai.service) 和 [`luojia-review-ai.timer`](luojia-review-ai.timer)。
审核服务数据库迁移通过后，执行 `systemctl enable --now luojia-review-ai.timer`。站点管理员在
「发布审核 → 自动静态审查设置」保存模型 API。用合成仓库提交一次申请并明确选择静态审查，核对审核详情里的提交 SHA、覆盖和任务终态。

工作台的发布审核动作直接使用本机审核服务套接字。将同一随机 32 字节的小写十六进制密钥写入两个 root 专属环境文件，
审核用 `REVIEW_LINK_KEY`，聊天用 `CHAT_REVIEW_LINK_KEY`。在聊天 systemd drop-in 的
`[Service]` 段加 `SupplementaryGroups=luojia-review`。默认套接字为
`/run/luojia-review/review.sock`，路径不同时设置 `CHAT_REVIEW_SOCKET`。
保持 `/_internal/review/*` 仅通过本机套接字访问。更新后通过审核服务公开路径验证 401，
再以普通账号和管理员分别在聊天中验证可用的发布审核动作。

升级后应通过同站代理验证 `GET /review/healthz` 返回 `{"status":"alive"}`、
`GET /platform/api/v1/review/session` 未登录返回 401，并用浏览器确认导航入口与审核时间线。
数据库迁移是增量变更（`CREATE TABLE IF NOT EXISTS`）。回退时恢复上一版 systemd 单元与源码路径，
保留新增表与既有数据。

回退时移除开关或省略 `-f "<review.compose.yaml>"` 重建 Caddy，核对传统站点可达、审核路由返回 404、
首页入口消失；路由回退保留数据卷和审核表。停用时先停止 `luojia-review-ai.timer`，等待进行中的任务完成，
再停止审核服务。回退工作台接线时移除对应 drop-in 和两端接线密钥。

## 2026-12-04 现网发布：多级审核与分支更新

- 源码：`main` 合并提交 `015d957`（多级审核链、角色管理、分支更新、首页公开快照）。
- 审部署对象：`/opt/luojia/sitewide-ai-990213f/source/services/review`，重启 `luojia-review.service`。
- 数据库：`integration` 库 `review` schema 由 `flask --app review.app init-db` 增量创建 `review_roles` 与 `review_request_stages`；不修改 Gitea 自有表。
- 回退：`/opt/luojia/review-before-20261204-rubric/review.tgz`，覆盖回 `services/review` 后重启服务；新增表保留，不影响旧代码。
- 实测：33 项审核单元测试、9 项 DOM 回归通过；现网临时账号完成“发布”三段链和“分支更新”四段链，分支合入后文件可从默认分支读取；测试账号与演示仓库已删除。
- 风险：分团委/分党委为全局角色；分支更新需要提交人以外的写权限协作者作为原创者。

## 2026-12-04 工作台排行与注册身份

- 源码：`main` 合并提交 `e5fda89`。
- 部署对象：`/opt/luojia/sitewide-ai-990213f/source/services/review`（`role.html`、`role.js`、`self-role` 接口）与 `gitea-custom`（工作台排行卡片、注册页身份选择）。
- 数据库：`review.review_role_claims` 由 `init-db` 增量创建。
- 实测：注册页选择分团委 → `/review/role` 确认 → 工作台显示热门排行；推荐/收藏/下载三个页签切换正常。
- 回退：恢复 `review-before-20261204-rubric/review.tgz` 与 `custom-before-20261204-rubric/gitea-custom.tgz`；新增表与身份声明保留。

## 2026-12-05 现网发布：审核资格核验与独立审核轮次

- 源码：`main` 合并提交 `a338694`（含 #83 `3171e72`、#84 `a338694`），部署文件 25 个，SHA-256 清单与 `git archive a338694 services/review` 一致。
- 部署对象：`/opt/luojia/sitewide-ai-990213f/source/services/review`，`systemctl restart luojia-review.service`；`ExecStartPre` 的 `flask --app review.app init-db` 增量创建 `review.review_round_links`。
- 备份与回退：`/opt/luojia/review-backup-20261205-pre-a338694/review.tgz`（含 `review.tgz.sha256`），覆盖回 `services/review` 后重启服务；新增表保留，旧代码不使用该表。
- 实测：服务 `active`，`GET /review/healthz` 返回 `{"status":"alive"}`，未登录 `GET /platform/api/v1/review/session` 返回 401，`/review/role` 返回 200；公开的 `review.js` 已含待核验申请逻辑（`role-claims`），`role.js` 已含 `pending_approval`；`review_round_links` 表存在，历史 `review_publish_requests` 4 条、待审 1 条均保留，无缺环节的旧待审申请。
- 迁移影响：`review_roles` 中 `granted_by_login='self-signup'` 的记录不再生效。测试账号 `TUANWEI`、测试仓库 `spacefly/private` 及其待审申请、自报角色记录已于同日删除；现网没有待审申请，也没有经管理员授予的分团委/分党委角色，正式启用前需先核验授予。
- 回退验证范围：仅覆盖审核服务源码；未改动 Caddy、Gitea、数据库结构和 `gitea-custom`。

## 2026-12-05 现网发布：审核工作台页签与管理员身份设置

- 源码：`main` 合并提交 `b0635b3`（#87），包含把待审列表拆成“待审核项目 / 待审核 PR / 待审核成员”，以及身份设置页的全量账号管理。
- 部署对象：`/opt/luojia/sitewide-ai-990213f/source/services/review`，`systemctl restart luojia-review.service`。
- 备份与回退：`/opt/luojia/review-backup-20261205-ui/review.tgz`，覆盖回 `services/review` 后重启服务；没有数据库结构变化。
- 实测：42 项审核服务回归测试通过；`/review/healthz` 200，`/review/role` 200，未登录 `GET /platform/api/v1/review/roles/users` 返回 401；线上 `role.js?v=3` 含全量身份分组逻辑，`review.html` 使用 `review.js?v=8`。
- 新接口：`GET /platform/api/v1/review/roles/users` 通过 Gitea `GET /admin/users` 读取全部账号，按分团委、分党委、学生、站点管理员排序返回当前身份；授予/撤销继续复用既有 `POST/DELETE /roles` 接口。
