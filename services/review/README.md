# 发布审核服务（publish / branch review）

仓库发布与分支更新审核。全部环节、处理人、时间与意见长期留档，可按仓库查询。

## 审核链

| 申请类型 | 环节（按顺序） | 完成动作 |
| --- | --- | --- |
| 新仓库发布 | 个人提交 → 分团委 → 分党委 → 智慧校园部 | 仓库由私有切换为公开 |
| 分支更新 | 个人提交 → 分团委 → 分党委 → 原创者 → 智慧校园部 | 创建合并请求并合入默认分支 |

- **分团委 / 分党委**：站点管理员在「发布审核 → 审核角色管理」中授予普通账号。一个账号只能有一个中间审核角色。
- **原创者**：仓库所有者；若提交人正是所有者，服务会从具有写权限的协作者中选择一人，并在提交时固定该原创者。
- **智慧校园部**：Gitea 站点管理员（`is_admin`）。
- 任何角色都不能审核自己提交的申请。提交分支的 SHA 会被固定；中间环节分支再次变化时，审核返回 `REVIEW_REPOSITORY_CHANGED`。

## 能力与边界

- 身份复用平台 Gitea OAuth（C03 认证挂载），每个请求都用**当前登录人自己的令牌**调用 Gitea，没有特权机器人账号。
- 新仓库提交要求对仓库有推送或管理权限，且仓库当前为私有。分团委和分党委通常无法读取私有仓库，因此中间环节不读取仓库内容，只在智慧校园部最终发布时校验固定提交并切换可见性。
- 分支更新只对已公开仓库开放；提交时校验分支存在、不是默认分支，并记录分支头 SHA。
- 平台启用 Gitea 原生 `[repository] FORCE_PRIVATE = true`：新仓库一律私有，普通作者把仓库改为公开会被拒绝；公开发布只能经审核通过路径触发。
- 记录写入 `integration` 数据库 `review` schema：申请、事件、提交快照、角色和当前环节分别持久化。
- 不读取或改写 Gitea 自有表。发布使用 `luojia_gitea.Client.set_repository_private`，分支更新使用 Gitea 的 pull request + merge API（Gitea 28.3 没有直接分支合并 API）。

## 注册时选择身份

注册页可选择学生，或提交分团委、分党委审核员资格申请。注册完成后在 `/review/role` 确认并写入 `review_role_claims`。智慧校园部管理员在「审核角色管理」核验账号后授予资格，授权写入 `review_roles`。等待期间账号可以使用学生功能。

- 每人只能确认一次；确认后页面显示已锁定，需智慧校园部管理员在「审核角色管理」中调整。
- 管理员已分配角色的账号不能自助覆盖。
- 站点管理员固定为智慧校园部，不参与自助选择。
- 上一版由注册自动授予的角色保留为历史记录，只有经管理员授予后才用于审核。管理员可在「待核验的审核员申请」查看这些申请。

## 页面与角色管理

`GET /review/` 提供三个页签：

- **我的发布**：私有仓库可申请发布；公开仓库可申请分支更新；显示审核状态与进度。
- **发布审核**：只有当前环节的审核人能看到并处理对应申请；站点管理员同时可管理分团委/分党委角色。
- **审核记录**：按 `所有者/仓库名` 查询历史。

站点管理员在“审核角色管理”中填写用户名并选择“分团委/分党委”授予；撤销立即生效。

## 自动静态审查

站点管理员可在「发布审核」配置并启用站点专用模型。支持 OpenAI Chat Completions、OpenAI Responses、Anthropic Messages 和 Gemini GenerateContent 协议，也支持使用这些协议的兼容 API。服务按固定公网 HTTPS 地址调用，加密保存密钥，页面只能查看配置状态。更换服务地址时须填写新密钥；停用或更换地址、模型后，按旧授权排队的任务停止外发。

申请人可在提交发布申请时授权静态审查。授权绑定页面显示的默认分支提交 SHA、API 地址与模型。申请与审查任务在同一数据库事务登记，后台计时器自动处理。站点管理员在待审核列表点「查看审查」可查看源提交、批次进度、覆盖范围和建议。只有审核员能查看建议，失效的任务可由审核员重试一次。分支更新不触发自动静态审查。

服务先用当前申请人的仓库授权预检固定提交，读取支持的 UTF-8 源码、代码相关配置及相关文档。二进制文件、生成产物、第三方依赖及常见秘密路径会被排除。命中疑似秘密、读取失败或预检超限时，该任务不发送源码。预检上限为 128 个文件、64 个目录、单文件 128 KiB、总计 192 KiB 或 180 秒。模型按批收到带行号的内容和局部文件别名。仓库名、原文件路径、提交者、申请说明和 OAuth 凭据留在站内。数据库保存结构化的建议与覆盖情况。部分批次失败时，报告保留已经完成的建议和对应批次计数。拒绝授权、模型未配置、部分完成和失败各有状态，申请仍由审核员决定通过或驳回。

## 路由

| 路径 | 说明 |
| --- | --- |
| `GET /review/` | 页面（我的发布 / 发布审核 / 审核记录） |
| `GET /review/login`、`/review/oauth/callback`、`/review/logout` | Gitea OAuth 登录、回调、退出 |
| `GET /review/healthz` | 存活检查 |
| `GET /review/role` | 注册后的身份确认/设置页 |
| `GET /platform/api/v1/review/session` | 当前用户、角色、CSRF、是否可审核 |
| `GET /platform/api/v1/review/self-role` | 当前身份、是否已确认、是否可自助修改 |
| `POST /platform/api/v1/review/self-role` | 确认学生身份或申请审核资格（`role=student|league|party`） |
| `GET /platform/api/v1/review/repositories` | 我有权限的仓库 + 最新审核状态 |
| `GET /platform/api/v1/review/repositories/{owner}/{name}/branches` | 可提交审核的非默认分支 |
| `GET /platform/api/v1/review/repositories/{owner}/{name}/submission-preview` | 核对发布提交、提交 SHA 与 AI 授权范围 |
| `POST /platform/api/v1/review/requests` | 提交申请；`kind=publish`（默认）或 `kind=branch_update` + `branch` |
| `GET /platform/api/v1/review/requests` | 我提交过的申请 |
| `GET /platform/api/v1/review/pending` | 当前角色可处理的待审核列表 |
| `GET /platform/api/v1/review/requests/{id}` | 申请详情与事件时间线 |
| `POST /platform/api/v1/review/requests/{id}/decision` | 当前环节通过/驳回（`decision`、`version`、`note`） |
| `GET /platform/api/v1/review/repositories/{owner}/{name}/history` | 按仓库查询记录 |
| `GET /platform/api/v1/review/requests/{id}/ai-review` | 查询当前提交轮次的审查状态与报告（审核员） |
| `POST /platform/api/v1/review/requests/{id}/ai-review` | 重试未完成的同一修订（审核员） |
| `GET / PUT /platform/api/v1/review/ai-review/settings` | 读取或设置站点模型（审核员） |
| `GET /platform/api/v1/review/roles` | 列出已授权的角色和待核验申请（站点管理员） |
| `POST /platform/api/v1/review/roles` | 授予角色（审核员，`login`、`role`） |
| `DELETE /platform/api/v1/review/roles/{user_id}` | 撤销角色（审核员） |

所有写请求必须带 `Origin: <站点源>` 与 `X-CSRF-Token`（取自 `session` 接口）。

## 错误码

| 错误码 | 含义 |
| --- | --- |
| `WRITE_PERMISSION_REQUIRED` | 对仓库没有推送权限 |
| `ALREADY_PUBLIC` / `NOT_PUBLISHED` | 仓库已公开仍申请发布 / 仓库未公开却申请分支更新 |
| `ALREADY_PENDING` | 该仓库已有待审核申请 |
| `INVALID_BRANCH` | 分支不存在、为默认分支或名称非法 |
| `ORIGINATOR_REQUIRED` | 找不到提交人以外的写权限协作者作为原创者 |
| `REVIEWER_REQUIRED` / `STAGE_REVIEWER_REQUIRED` | 账号没有审核角色 / 不是当前环节的审核人 |
| `SELF_REVIEW_FORBIDDEN` | 审核自己提交的申请 |
| `REASON_REQUIRED` | 驳回未填写意见 |
| `REQUEST_STATE_CHANGED` | 记录已被他人处理（版本不一致） |
| `REVIEW_REPOSITORY_CHANGED` | 固定提交或分支头已变化 |
| `PUBLICATION_FAILED` / `PUBLICATION_UNVERIFIED` | 可见性切换失败 / 回读未确认 |
| `MERGE_FAILED` | 分支更新合并请求创建或合入失败 |
| `USER_NOT_FOUND` | 授予角色时用户名不存在 |
| `ROLE_LOCKED` | 身份已由管理员分配或账号为站点管理员 |
| `ROLE_ALREADY_CLAIMED` | 身份已确认，不能自行改选 |

## 测试

```bash
# 使用平台锁定运行时（需含 flask/sqlalchemy 等依赖）
cd services/review
PYTHONPATH=<site>:$PWD/../integration:$PWD/../integration/c03:$PWD/../integration/chat:$PWD \
  python3 -m unittest discover -s tests -t .
```

页面交互另有 DOM 级回归测试（jsdom 仅作开发依赖，不进入运行环境）：

```bash
# 首次准备：npm install --prefix /tmp/review-ui-test jsdom@26.1.0 --no-audit --no-fund
NODE_PATH=/tmp/review-ui-test/node_modules node --test services/review/tests/test_review_ui.cjs
```

单元测试覆盖：三段发布链、四段分支更新链、环节越权、自审拒绝、驳回必填意见、驳回后重新提交、角色授予/撤销、待审核列表按环节过滤、分支头变化、原创者选择、合并请求创建与合入、按仓库查询记录、未登录 401。

## 已知限制

- 分支更新要求存在一个非提交人的写权限协作者作为原创者；没有协作者时提交会被拒绝，这是有意限制。
- 分支更新通过“创建 PR 并合入”实现；如果分支已包含在默认分支中，会识别为已合入并记录 `merged` 事件。
- 分团委/分党委角色是全局角色，尚未按学院细分；如需学院范围，需要在角色表上增加学院维度。
- 已发布仓库的分支更新当前在原仓库内操作。读者看得到仓库时也可能看到这个分支，首发改变可见性时还会影响仓库中其他内容。正式达成待审版本隔离，需要独立私有候选、核对实际发布范围及可信发布端。[发布门禁联调说明](../../docs/contracts/c08-platform-integration-plan.md)
- 审核通过时先执行 Gitea 可见性切换/合并、再落库；写库失败会记录日志，但不会自动回滚已完成的 Gitea 操作。
