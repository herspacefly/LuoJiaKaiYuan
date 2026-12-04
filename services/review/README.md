# 发布审核服务（publish review）

仓库发布审核：作者提交申请 → 待审核 → 审核通过/驳回 → 公开发布。全部环节、处理人与意见长期留档，
可按仓库查询。服务与平台同源部署，不另建账号体系。

打开有推送权限的私有仓库，在仓库标题栏选择「申请发布审核」。已有可用的审核会话时会直接打开申请表。审核会话缺失或过期时会自动接续主站的 Gitea 会话，并在授权完成后回到当前仓库打开申请表。站点启用一方授权后，普通账号首次进入可直接接续。配置关闭或账号需要单独授权时，按 Gitea 的提示继续。 [站内登录配置](../../infra/platform/gitea-first-party-oauth/README.md)
填写发布说明，核对待审核提交并提交。只有勾选明确的静态审查授权才会排队执行 AI 审查。

## 多级审核验收环境

非空的 `REVIEW_STAGE_ASSIGNMENTS` 启用多级审核验收界面。每个目标仓库配置三个不同的 Gitea 数字用户 ID，分别处理分团委、分党委、智慧校园部审核。仓库管理员可为已发布仓库提名首发原作者，由被提名账号本人确认。三级授权限于配置的目标仓库。

首发从私有仓库提交，作者在审核工作台核对提交。二次发布从独立私有候选仓库提交，工作台固定候选提交和已发布版本。如原作者仍承担审核职责且本人提交，系统在分党委通过时记录本人提交，继续进入终审。其他提交需要原作者审核。审批人通过自己的 Gitea 会话读取候选，验收环境需要为分配的账号配置最小仓库读取权限。撤回或驳回后重新提交，从分团委开始，旧轮次保留。

终审通过后进入「待系统发布」，该服务当前仍缺可信发布控制器。现有 C08 的真实证据只覆盖固定候选的 staging 环境。验收模式保持待审仓库私有、已发布仓库版本原状；待发状态和最终验收由已授权的生产发布适配器接续。启用验收模式时，旧单级写入口关闭，旧待审记录继续可查并提示重提。这个模式暂限隔离环境，候选长期保留、按阶段发放底层读取权限，以及发布后 Gitea 各入口的全路径验证仍待完成。 [C08 契约](../../docs/contracts/c08-gate-v1.md)

`GET .../submission-preview` 返回 `commit_sha` 和 `base_sha`。二次发布预览及提交携带私有候选仓库的 `source_owner`、`source_name`，提交随后携带预览的 `expected_commit_sha`、`expected_base_sha`。每轮详情返回 `phase` 和上一轮 ID。`GET /requests/{id}/candidate` 提供基于固定提交的目录、文本或差异；撤回通过 `POST /requests/{id}/withdraw` 携带当前 `version`。原作者登记使用 `/repositories/{owner}/{name}/author` 和 `/author/confirm`。阶段不匹配返回 403，版本或仓库变化返回 409。验收模式中的申请和审批从浏览器工作台操作。

### 2026-12-04 隔离验收

使用 Gitea 28.3.0、独立 PostgreSQL 和本地 HTTPS。公开仓库请求私有 Fork 后，Gitea 返回的 Fork 仍为公开。独立私有候选库保留 Git 提交，未授权账号读取仓库元数据、分支和 ZIP 均返回 404。用真实 Gitea HTTP 权限与 PostgreSQL 运行审核端到端，连续两次 `init-db` 成功，待审文件和逐行差异可读取，四个环节完成后普通读者仍看到已发布的 V1。审核服务使用测试注入的身份与临时账户凭据，OAuth 浏览器回调、终审公开及生产部署待验收。

## 能力与边界

- 身份复用平台 Gitea OAuth（C03 认证挂载），每个请求都用**当前登录人自己的令牌**调用 Gitea，没有特权机器人账号。
- 审核员 = Gitea 站点管理员（`is_admin`）；审核人不能审核自己的申请。
- 提交申请要求对仓库有推送权限，且仓库当前为私有；审核通过后由服务把可见性改为公开。
- 记录写入 `integration` 数据库的 `review` schema。申请与结论写入 `review_publish_requests`，时间线写入
  `review_publish_events`。每次新申请固定默认分支提交，写入 `review_publish_snapshots`。AI 设置和任务分别写入
  `review_static_settings` 与 `review_static_jobs`。
- 不读取或改写 Gitea 自有表；仓库可见性通过 Gitea API（`luojia_gitea.Client.set_repository_private`）完成。

## 自动静态审查

站点管理员可在「发布审核」配置并启用站点专用模型。支持 OpenAI Chat Completions、OpenAI Responses、
Anthropic Messages 和 Gemini GenerateContent 协议，也支持使用这些协议的兼容 API。服务按固定公网 HTTPS 地址调用，
加密保存密钥，页面只能查看配置状态。更换服务地址时须填写新密钥；停用或更换地址、模型后，按旧授权
排队的任务停止外发。

申请人可在提交发布申请时授权静态审查。授权绑定页面显示的默认分支提交 SHA、API 地址与模型。
申请与审查任务在同一数据库事务登记，后台计时器自动处理。站点管理员在待审核列表点「查看审查」
可查看源提交、批次进度、覆盖范围和建议。只有审核员能查看建议，失效的任务可由审核员重试一次。
提交更新后，旧报告仍可查看，但会标明已过期。管理员需要驳回旧申请，由作者基于新提交重新申请。

服务先用当前申请人的仓库授权预检固定提交，读取支持的 UTF-8 源码、代码配置及相关文档。
二进制文件、生成产物、第三方依赖及常见秘密路径会被排除。命中疑似秘密、读取失败或预检超限时，
该任务不发送源码。预检上限为 128 个文件、64 个目录、单文件 128 KiB、总计 192 KiB 或 180 秒。
模型按批收到带行号的内容和局部文件别名。仓库名、原文件路径、提交者、申请说明和 OAuth 凭据留在站内。
数据库保存结构化的建议与覆盖情况。部分批次失败时，报告保留已经完成的建议和对应批次计数。
拒绝授权、模型未配置、部分完成和失败各有状态，申请仍由审核员决定通过或驳回。

## 路由

| 路径 | 说明 |
| --- | --- |
| `GET /review/` | 页面（我的发布 / 发布审核 / 审核记录） |
| `GET /review/login`、`/review/oauth/callback`、`/review/logout` | Gitea OAuth 登录、回调、退出 |
| `GET /review/healthz` | 存活检查 |
| `GET /platform/api/v1/review/session` | 当前用户、角色、CSRF 令牌与可用的 AI 授权范围 |
| `GET /platform/api/v1/review/repositories` | 我有权限的仓库 + 最新审核状态 |
| `GET /platform/api/v1/review/repositories/{owner}/{name}/submission-preview` | 核对提交权限、提交 SHA 与 AI 授权范围 |
| `POST /platform/api/v1/review/requests` | 提交申请，可附带 `expected_commit_sha` 和 `ai_review_consent` |
| `GET /platform/api/v1/review/requests` | 我提交过的申请 |
| `GET /platform/api/v1/review/pending` | 待审核列表（仅审核员） |
| `GET /platform/api/v1/review/requests/{id}` | 申请详情与事件时间线（作者或审核员） |
| `POST /platform/api/v1/review/requests/{id}/decision` | 审核（`decision`、`version`、`note`；驳回必须填 `note`） |
| `GET /platform/api/v1/review/repositories/{owner}/{name}/history` | 按仓库查询当前账号可访问的审核记录 |
| `GET /platform/api/v1/review/requests/{id}/ai-review` | 查询当前提交轮次的审查状态与报告（仅审核员） |
| `POST /platform/api/v1/review/requests/{id}/ai-review` | 重试未完成的同一修订（仅审核员，空 JSON 对象） |
| `GET / PUT /platform/api/v1/review/ai-review/settings` | 读取或设置站点模型（仅审核员） |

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
PYTHONPATH=<site>:$PWD/../integration:$PWD/../integration/c03:$PWD/../integration/chat:$PWD \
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

- 进入 `/review/` 时由浏览器自动续接原生 OAuth。开启[站内一方授权](../../infra/platform/gitea-first-party-oauth/README.md)后，符合条件的账号首次也可直接进入。页面显示当前站点账号，从仓库发起申请时会回到原仓库。
- 页面被恢复、窗口重新获得焦点或用户提交表单时，会再次核对原生站点账号。发现账号改变时暂停操作并进行一次新的登录交接。换账号可通过主站账户设置与退出入口完成。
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
