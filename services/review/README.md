# 发布审核服务（publish / branch review）

仓库发布与分支更新审核。全部环节、处理人、时间与意见长期留档，可按仓库查询。

## 审核链

| 申请类型 | 环节（按顺序） | 完成动作 |
| --- | --- | --- |
| 新仓库发布 | 个人提交 → 分团委 → 分党委 → 智慧校园部 | 仓库由私有切换为公开 |
| 分支更新 | 个人提交 → 分团委 → 分党委 → 原创者 → 智慧校园部 | 创建合并请求并合入默认分支 |

- **分团委 / 分党委**：站点管理员可在「发布审核 → 待审核成员」或「身份设置」授予普通账号。一个账号只能有一个中间审核角色。
- **原创者**：新申请提交时以仓库所有者为原创者。其他人提交时，由原创者在分党委通过后审核。所有者本人提交时，系统在同一轮时间线记录本人已确认，分党委通过后直接进入智慧校园部审核。
- **智慧校园部**：Gitea 站点管理员（`is_admin`）。
- 任何角色都不能审核自己提交的申请。提交分支的 SHA 会被固定；中间环节分支再次变化时，审核返回 `REVIEW_REPOSITORY_CHANGED`。

## 能力与边界

- 身份复用平台 Gitea OAuth（C03 认证挂载），每个请求都用**当前登录人自己的令牌**调用 Gitea，没有特权机器人账号。
- 新仓库提交要求对仓库有推送或管理权限，且仓库当前为私有。提交人和当前环节的审核人可以尝试预览固定提交的目录与文本，服务沿用各自的 Gitea 仓库读取权限。私有仓库的中间审核人需要已有仓库读权限才能预览。智慧校园部最终发布时校验固定提交并切换可见性。
- 分支更新只对已公开仓库开放；提交时校验分支存在、不是默认分支，并记录分支头 SHA。
- 平台启用 Gitea 原生 `[repository] FORCE_PRIVATE = true`：新仓库一律私有，普通作者把仓库改为公开会被拒绝；公开发布只能经审核通过路径触发。
- 记录写入 `integration` 数据库 `review` schema。申请、事件、提交快照、角色、当前环节与各轮的前后关系分别持久化。撤回只关闭当前申请，已发生的审核记录和固定提交仍可查询。重提会创建新申请并从分团委开始；新版上线前没有环节记录的待审申请，提交人可撤回后重提。
- 不读取或改写 Gitea 自有表。发布使用 `luojia_gitea.Client.set_repository_private`，分支更新使用 Gitea 的 pull request + merge API（Gitea 28.3 没有直接分支合并 API）。

## 注册时选择身份

注册页可选择学生，或提交分团委、分党委审核员资格申请。注册完成后在 `/review/role` 确认并写入 `review_role_claims`。智慧校园部管理员核验账号后授予资格，授权写入 `review_roles`。等待期间账号可以使用学生功能。

- 每人只能确认一次；确认后页面显示已锁定，需智慧校园部管理员在「身份设置」中调整。
- 管理员已分配角色的账号不能自助覆盖。
- 站点管理员固定为智慧校园部，不参与自助选择。
- 上一版由注册自动授予的角色保留为历史记录，只有经管理员授予后才用于审核。管理员可在「待审核成员」查看这些申请。

## 页面与角色管理

`GET /review/` 根据当前账号显示对应页签。

- **我的发布**：私有仓库可申请发布，公开仓库可申请分支更新。提交人可查看进度和提交版本、撤回待审申请，并在重新提交后从新申请打开上一轮记录。
- **待审核项目 / 待审核 PR**：分别列出发布与分支更新申请。只有当前环节的审核人可以处理。
- **待审核成员**：站点管理员可核验已有申请，也可填写用户名后选择分团委或分党委直接授予。从申请选择账号时按账号 ID 授予，申请人改名后仍可处理。编辑预填的用户名后改为按填写的账号授予。页面显示授予时的当前用户名并刷新待核验列表。
- **审核记录**：按 `所有者/仓库名` 查询历史。

`GET /review/role` 的「身份设置」按审核角色分组显示平台个人账号。站点管理员可直接授予分团委或分党委、切换审核角色，或撤销审核资格。调整立即生效。

## 自动静态审查

站点管理员可在「发布审核」配置并启用站点专用模型。支持 OpenAI Chat Completions、OpenAI Responses、Anthropic Messages 和 Gemini GenerateContent 协议，也支持使用这些协议的兼容 API。服务按固定公网 HTTPS 地址调用，加密保存密钥，页面只能查看配置状态。更换服务地址时须填写新密钥；停用或更换地址、模型后，按旧授权排队的任务停止外发。

申请人可在提交发布申请时授权静态审查。授权绑定页面显示的默认分支提交 SHA、API 地址与模型。申请与审查任务在同一数据库事务登记，后台计时器自动处理。站点管理员在待审核列表点「查看审查」可查看源提交、批次进度、覆盖范围和建议。只有审核员能查看建议，失效的任务可由审核员重试一次。分支更新不触发自动静态审查。

服务先用当前申请人的仓库授权预检固定提交，读取支持的 UTF-8 源码、代码相关配置及相关文档。二进制文件、生成产物、第三方依赖及常见秘密路径会被排除。命中疑似秘密、读取失败或预检超限时，该任务不发送源码。预检上限为 128 个文件、64 个目录、单文件 128 KiB、总计 192 KiB 或 180 秒。模型按批收到带行号的内容和局部文件别名。仓库名、原文件路径、提交者、申请说明和 OAuth 凭据留在站内。数据库保存结构化的建议与覆盖情况。部分批次失败时，报告保留已经完成的建议和对应批次计数。拒绝授权、模型未配置、部分完成和失败各有状态，申请仍由审核员决定通过或驳回。

## 路由

| 路径 | 说明 |
| --- | --- |
| `GET /review/` | 发布审核工作台 |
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
| `GET /platform/api/v1/review/requests/{id}/candidate` | 读取固定提交的目录或文本，可提供 `path`、`offset`；需具备仓库读取权限且为提交人或当前审核人 |
| `POST /platform/api/v1/review/requests/{id}/withdraw` | 提交人撤回待审申请，提供详情返回的 `updated_at` 作为 `version` |
| `POST /platform/api/v1/review/requests/{id}/decision` | 当前环节通过/驳回（`decision`、`version`、`note`） |
| `GET /platform/api/v1/review/repositories/{owner}/{name}/history` | 按仓库查询记录 |
| `GET /platform/api/v1/review/requests/{id}/ai-review` | 查询当前提交轮次的审查状态与报告（审核员） |
| `POST /platform/api/v1/review/requests/{id}/ai-review` | 重试未完成的同一修订（审核员） |
| `GET / PUT /platform/api/v1/review/ai-review/settings` | 读取或设置站点模型（审核员） |
| `GET /platform/api/v1/review/roles` | 列出已授权的角色和待核验申请，申请含 `user_id` 和提交时的 `login`（站点管理员） |
| `GET /platform/api/v1/review/roles/users` | 使用站点管理员现有 OAuth 的 `read:user` 权限分页查询 Gitea 个人账号，按当前审核身份分组（需保留 Gitea 用户搜索） |
| `POST /platform/api/v1/review/roles` | 授予或调整普通账号的角色，提供 `login` 或 `user_id`，以及 `role`（`league` 或 `party`），返回授予时的账号和角色（站点管理员） |
| `DELETE /platform/api/v1/review/roles/{user_id}` | 撤销审核角色（站点管理员） |

所有写请求必须带 `Origin: <站点源>` 与 `X-CSRF-Token`（取自 `session` 接口）。

## 错误码

| 错误码 | 含义 |
| --- | --- |
| `WRITE_PERMISSION_REQUIRED` | 对仓库没有推送权限 |
| `ALREADY_PUBLIC` / `NOT_PUBLISHED` | 仓库已公开仍申请发布 / 仓库未公开却申请分支更新 |
| `ALREADY_PENDING` | 该仓库已有待审核申请 |
| `INVALID_BRANCH` | 分支不存在、为默认分支或名称非法 |
| `REVIEWER_REQUIRED` / `STAGE_REVIEWER_REQUIRED` | 账号没有审核角色 / 不是当前环节的审核人 |
| `SELF_REVIEW_FORBIDDEN` | 审核自己提交的申请 |
| `REASON_REQUIRED` | 驳回未填写意见 |
| `REQUEST_STATE_CHANGED` | 记录已被他人处理（版本不一致） |
| `REVIEW_ROUND_NEEDS_RESUBMIT` | 待审申请创建于旧版单级流程，需要提交人撤回重提 |
| `REVIEW_CANDIDATE_UNAVAILABLE` | 本轮没有可预览的固定提交 |
| `REVIEW_REPOSITORY_CHANGED` | 固定提交或分支头已变化 |
| `PUBLICATION_FAILED` / `PUBLICATION_UNVERIFIED` | 可见性切换失败 / 回读未确认 |
| `MERGE_FAILED` | 分支更新合并请求创建或合入失败 |
| `USER_NOT_FOUND` | 授予角色时未找到对应的个人账号 |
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

单元测试覆盖三段发布链、协作者的四段分支更新链、原作者本人的确认留档、环节越权、驳回和撤回后逐轮保存、固定提交预览的读取校验、旧版待审申请重提、合入时检查提交、角色授予与撤销、按仓库查询记录、未登录 401。

## 已知限制

- 分支更新通过“创建 PR 并合入”实现。合并请求携带审核记录中的源提交编号；如果该提交已包含在目标分支中，则记录 `merged`。公开仓库里的候选分支仍遵循 Gitea 自身的可见性。发布闸门和候选版本的读隔离需要平台集成。
- 私有仓库的固定提交预览依赖对应 Git 对象仍可读取；申请、提交编号和处理记录独立保存在审核数据库。
- 分团委/分党委角色是全局角色，尚未按学院细分；如需学院范围，需要在角色表上增加学院维度。
- 已发布仓库的分支更新当前在原仓库内操作。读者看得到仓库时也可能看到这个分支，首发改变可见性时还会影响仓库中其他内容。正式达成待审版本隔离，需要独立私有候选、核对实际发布范围及可信发布端。[发布门禁联调说明](../../docs/contracts/c08-platform-integration-plan.md)
- 审核通过时先执行 Gitea 可见性切换/合并、再落库；写库失败会记录日志，但不会自动回滚已完成的 Gitea 操作。
