# 发布审核服务（publish review）

仓库发布审核：作者提交申请 → 待审核 → 审核通过/驳回 → 公开发布。全部环节、处理人与意见长期留档，
可按仓库查询。服务与平台同源部署，不另建账号体系。

## 能力与边界

- 身份复用平台 Gitea OAuth（C03 认证挂载），每个请求都用**当前登录人自己的令牌**调用 Gitea，没有特权机器人账号。
- 审核员 = Gitea 站点管理员（`is_admin`）；审核人不能审核自己的申请。
- 提交申请要求对仓库有推送权限，且仓库当前为私有；审核通过后由服务把可见性改为公开。
- 记录写入 `integration` 数据库的 `review` schema，两张表：`review_publish_requests`（申请与结论）、
  `review_publish_events`（只追加的事件时间线）。
- 不读取或改写 Gitea 自有表；仓库可见性通过 Gitea API（`luojia_gitea.Client.set_repository_private`）完成。

## 路由

| 路径 | 说明 |
| --- | --- |
| `GET /review/` | 页面（我的发布 / 发布审核 / 审核记录） |
| `GET /review/login`、`/review/oauth/callback`、`/review/logout` | Gitea OAuth 登录、回调、退出 |
| `GET /review/healthz` | 存活检查 |
| `GET /platform/api/v1/review/session` | 当前用户、角色、CSRF 令牌 |
| `GET /platform/api/v1/review/repositories` | 我有权限的仓库 + 最新审核状态 |
| `POST /platform/api/v1/review/requests` | 提交发布申请（`owner`、`name`、`summary`） |
| `GET /platform/api/v1/review/requests` | 我提交过的申请 |
| `GET /platform/api/v1/review/pending` | 待审核列表（仅审核员） |
| `GET /platform/api/v1/review/requests/{id}` | 申请详情与事件时间线（作者或审核员） |
| `POST /platform/api/v1/review/requests/{id}/decision` | 审核（`decision`、`version`、`note`；驳回必须填 `note`） |
| `GET /platform/api/v1/review/repositories/{owner}/{name}/history` | 按仓库查询全部审核记录 |

所有写请求必须带 `Origin: <站点源>` 与 `X-CSRF-Token`（取自 `session` 接口）。

## 错误码

| 错误码 | 含义 |
| --- | --- |
| `WRITE_PERMISSION_REQUIRED` | 对仓库没有推送权限 |
| `ALREADY_PUBLIC` | 仓库已公开，无需审核 |
| `ALREADY_PENDING` | 该仓库已有待审核申请 |
| `REVIEWER_REQUIRED` | 非审核员调用审核接口 |
| `SELF_REVIEW_FORBIDDEN` | 审核自己提交的申请 |
| `REASON_REQUIRED` | 驳回未填写意见 |
| `REQUEST_STATE_CHANGED` | 记录已被他人处理（版本不一致） |
| `PUBLICATION_FAILED` | 可见性切换失败，未落库 |

## 测试

```bash
# 使用平台锁定运行时（需含 flask/sqlalchemy 等依赖）
cd services/review
PYTHONPATH=<site>:$PWD/../integration:$PWD/../integration/c03:$PWD \
  python3 -m unittest discover -s tests -t .
```

页面交互另有 DOM 级回归测试（jsdom 仅作开发依赖，不进入运行环境）：

```bash
# 首次准备：npm install --prefix /tmp/review-ui-test jsdom@26.1.0 --no-audit --no-fund
NODE_PATH=/tmp/review-ui-test/node_modules node --test services/review/tests/test_review_ui.cjs
```

该测试会真实渲染页面、点击「申请发布」「提交审核」「发布审核 → 通过」，覆盖动态按钮的事件绑定
（曾出现把事件名拼成 `Click` 导致按钮无响应的缺陷，见测试文件头注释）。

单元测试覆盖：提交权限、公开仓库拒绝、重复提交、审核员校验、驳回必填意见、驳回后重新提交的
历史保留、通过后可见性切换与版本失效、自审拒绝、按仓库查询记录、未登录 401。

## 身份同步

审核服务维护自己的 Gitea OAuth 会话，切换站点账号不会自动吊销旧令牌。因此：

- 每次进入 `/review/` 都会先做一次 OAuth 重新确认（一次性 cookie 标记，避免回调清空会话造成的重定向环），
  确保页面和接口始终是**当前站点登录人**；同一浏览器已授权过的账号由 Gitea 静默通过，新账号首次会看到一次授权页。
- 页面右上角显示“当前账号”，并提供“切换账号”（`/review/switch`）：清除审核会话并退出站点登录，方便换人演示。
- 进入页面时会顺带清理过期的 OAuth 授权与登录尝试记录。

## 绕过防护

平台启用 Gitea 原生 `[repository] FORCE_PRIVATE = true`：

- 新仓库一律以私有创建（创建时选择“公开”也不生效）；
- 普通作者的 `PATCH /api/v1/repos/...` 改公开被 Gitea 拒绝（422 `cannot change private repository to public`），
  仓库设置页也不提供“改为公开”控件；
- 审核员（站点管理员）的令牌可以改公开，因此发布只能经由本服务的审核通过路径触发。

**已知限制**

- 审核员与站点管理员目前是同一角色，未做单独的审核员分组。
- 审核通过时先调 Gitea 改可见性、再落库；写库失败会尝试改回私有，日志记录失败情况。
