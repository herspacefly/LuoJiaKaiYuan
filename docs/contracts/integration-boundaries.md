# 集成边界草案 v0.3（含代码安全）

状态：**整体集成设计草案；C03 会话/ACL、C04 持久任务和 C09 举报处置已在各自受限演示范围实现验证；其他拟定接口不因此实现或冻结**。C 主责，B 审查 Gitea/网络，D 审查任务及执行边界，A 审查范围。成员可按本草案写接口评审和测试用例；`T-C01` 已起草 [c01-contract-v1-draft.1 的 OpenAPI/Schema/示例](v1-draft/README.md)，基础契约仍待 B/D 评审后冻结；接收/最终 ref/候选授权协议须在 `T-C07` 最小实验后冻结，再用于 `T-C03`/`T-C08` 正式实现，不能把待实验字段当稳定接口。以下 `/platform/api/v1` 为项目自有路径，不是Gitea API；已实现路径分别以 [C03 会话契约](c03-session.md)、[C04 任务契约](c04-durable-tasks.md)和 [C09 处置契约](c09-moderation-v1.md)为准；三者已在各自受限演示范围验证，不能沿用下表草案推断响应字段或授权。

安全控制以 [24 项方案](../security/code-security-plan.md) 为准。此版本增加受控接收、可信结果、候选合并与举报处置；C03/C04/C09 的当前实现与状态以各自契约和交接为准；其余拟定路径仍是设计，不表示 Gitea 原生提供或当前可调用。

C08 已合入的组件契约见[组件入口](../../services/integration/c08/README.md)，正式平台写入仍关闭；后续[Draft PR #35](https://github.com/herspacefly/LuoJiaKaiYuan/pull/35)已包含固定 staging 原子写控制和获准 profile 的候选扫描证据，尚未合入或部署，不将其字段或状态回填为默认分支的验收结论。

## 身份与授权

- 账号和仓库权限以 Gitea 为权威源；集成服务通过 OAuth2 授权码流程使用成熟库。浏览器建议只保存 HttpOnly/Secure/SameSite 会话 cookie，令牌在服务端保护，不放 URL 或日志。
- OAuth 回调采用确切允许列表、state、防重放及所选库支持的 PKCE；具体 scope、会话失效与 CSRF 防护在 C01 固化和测试。
- 每次提交任务和读取结果都检查当前用户对仓库的权限，拒绝失效/撤权账号；Gitea 不可达时不降级放行。
- API 区分用户身份、事件投递身份和 worker 身份；worker 凭据不能调用账号管理或跨库读取。Gitea Token scope 并不自动等于细粒度仓库授权，服务还须做对象检查。
- 不读取 Gitea 内部数据库表来判断业务权限，也不自己保存一套密码体系。

## 数据对象

| 对象 | 建议字段/规则 |
| --- | --- |
| 仓库引用 | `repository_id`（Gitea 稳定 ID）、`commit_sha`（完整提交标识）、显示用 owner/name；服务校验 SHA 确属授权仓库 |
| AI 输入 | `kind=explain/pr_summary`、显式 `paths` 或 `pr_number`、`provider_profile`；服务解析 base/head SHA，限制路径/字节/Token |
| 扫描输入 | `kind=secret/sast/sca`、平台允许的 `tool_profile`；绑定 head/base/候选树，禁止用户指定任意 shell、镜像、规则覆盖或宿主路径 |
| 异步任务 | `id`、`kind`、repo/SHA、`status`、提交者、创建/开始/结束 UTC 时间、工具/模型版本、脱敏 `error`、`result_ref` |
| 扫描发现 | tool/version、rule_id、severity、path、line、commit_sha、message、脱敏 fingerprint；原始报告类型/版本单独记录 |
| AI 结果 | repo/SHA、来源文件或 diff 范围、模型配置标识、生成时间、内容和 AI 标记；不得伪装成人工评审 |
| 可信安全结果 | instance/repo/PR、head_sha、base_sha、candidate_tree_oid、policy_digest、worker 身份、工具/规则摘要、情报快照/更新时间、覆盖范围、发现及结果摘要 |
| 执行与策略状态 | `status` 表示任务执行；`coverage=complete/partial/unsupported`；`verdict=pass/block/review/unknown`；情报 `fresh/stale/unavailable` 分开，不以退出 0/HTTP 200 推导允许合并 |
| 接收/合并授权 | 固定目标 ref、expected_old_oid、目标树/父关系、head/base、策略、过期时间、一次性 nonce、可信签发身份；精确协议由 C07/C08 版本实验冻结 |
| 审查事项/例外 | repo/PR/head/base、rule/advisory/fingerprint、open/resolved、授权评审者、理由/期限；作者不能自行关闭阻断项，禁止通用永久 ignore |
| 举报/处置 | reporter、获准引用的对象、原因/脱敏附件、状态/决定、处置者、权限快照/恢复记录；私库存在性/工单内容不对无权者公开 |

## 拟定接口

下表保留整体设计，不是当前实现清单。C09 举报详情只供原举报者查看最小状态，工作人员使用独立案件接口；决定响应是案件 id/state/version，完整字段与错误以 [C09 契约](c09-moderation-v1.md)为准。

| 方法/路径 | 请求要点 | 成功响应 | 鉴权与错误 |
| --- | --- | --- | --- |
| `GET /platform/api/v1/health` | 无 | `200` 最小存活信息 | 不泄漏配置或凭据 |
| `GET /platform/api/v1/readiness` | 无 | 依赖就绪 `200`，核心依赖不可用 `503` | 公开仅概况，细节限运维 |
| `POST /platform/api/v1/ai/tasks` | 仓库/SHA、kind、paths/PR、provider_profile；`Idempotency-Key` | `202` task id、status、查询路径 | 用户授权；未配置 `503`、越权 `404`、限额 `429` |
| `POST /platform/api/v1/scan/tasks` | 仓库/SHA、kind、tool_profile；幂等键 | `202` task id、status、查询路径 | 用户授权；输入过大 `413`、非法配置 `422` |
| `GET /platform/api/v1/tasks/{id}` | 任务 ID | `200` 状态、SHA、可用结果引用或失败信息 | 每次重验仓库 ACL；不存在/无权统一 `404` |
| `POST /platform/api/v1/webhooks/gitea` | Gitea 原始 payload、签名和 delivery ID | 验签且持久化后 `202`；重复返回原处理关联 | 服务事件身份；伪签名 `401`，格式错误 `400`，存储失败 `503` |
| `GET /platform/api/v1/security/reports/{id}` | 报告 ID | `200` 脱敏结果、覆盖/规则/情报/候选/策略 | 用户仓库 ACL；不存在/无权统一 `404` |
| `POST /platform/api/v1/repositories/{id}/pulls/{number}/merge-requests` | expected head/base、幂等键 | 仅 `202` 排队请求，不表示已合并 | 用户可请求但控制器最终验真；策略拒绝 `403`，过期/竞态 `409`，依赖故障 `503` |
| `POST /platform/api/v1/abuse/reports` | 可引用对象、原因、受限附件、幂等键 | `202` 本人工单 ID/最小状态 | 对象访问检查与限流；不提供私有对象探测，已存在工单不泄漏 |
| `GET /platform/api/v1/abuse/reports/{id}` | 工单 ID | `200` 本人最小状态；处置员有受审查细节 | 本人/处置角色；他人工单 `404` |
| `POST /platform/api/v1/moderation/cases/{id}/decisions` | 限制/恢复决定、理由、期望版本 | `202` 操作 ID，执行完成另查证据 | 仅处置角色、强身份与 CSRF；普通成员 `403`，旧版本 `409`，不含自动删库 |

内部控制接口单独网络/身份：`/internal/admission/evaluate` 接收固定 repo/ref/object manifest 和受限对象流，返回绑定输入摘要/策略的短期决定；`/internal/security/results` 只接受分配给该 worker 的任务结果，校验身份、任务 nonce、输入/输出摘要及版本。它们不接受浏览器用户 Token，不允许任意仓库 URL/回调地址/命令。接收故障必须拒收；明确的扫描违规不可由重试变成通过。

提交任务示意（非可运行调用）：

```json
{
  "repository_id": 123,
  "commit_sha": "<full-commit-sha>",
  "kind": "explain",
  "paths": ["src/example.py"],
  "provider_profile": "approved-default"
}
```

建议响应：`{"id":"<task-id>","status":"queued","commit_sha":"<full-commit-sha>"}`。占位值不代表真实仓库、模型或任务。

## 状态与错误语义

状态机：`queued -> running -> succeeded | failed | cancelled`；排队超时记 `failed` 和明确 code。对外部依赖故障做有界退避，达到次数/时限后失败；重试创建可追踪的 attempt，不把失败终态悄悄改为成功。成功必须有结果、版本和 SHA。供应商未配置时不接受任务并返回 `503 NOT_CONFIGURED`。

错误体建议 `{"error":{"code":"NOT_CONFIGURED","message":"AI provider is not configured","request_id":"<id>"}}`。`401` 未登录，`403` 已登录但禁止该类操作，`404` 对象不存在/无权，`409` 同幂等键不同请求体或状态冲突，`413` 输入过大，`422` 字段无效，`429` 限额，`502` 上游失败，`503` 依赖/配置不可用，`504` 同步依赖超时。异步已受理任务的失败通过查询中的 error 呈现，不能把任务查询 HTTP `200` 当作任务成功。

## Webhook 和 worker 交接

- 验签使用目标 Gitea 版本的原始 body/HMAC 协议，常量时间比较；请求大小和事件白名单由 C/B 冻结。不得将不同平台签名头混用。
- 幂等键建议 `(instance_id, delivery_id)`，事件持久化后再确认接收；相同事件重投不会生成重复扫描或 AI 账单。
- 收到事件只触发已授权配置的仓库/功能；**普通 push 不自动授予向商业模型外发代码的权限**。
- C 提供任务协议与原子领取/租约、D 提供 worker 结果约定、B 提供受限网络和凭据注入。worker 重启/租约过期的策略由 `T-C04`/`T-D05` 联合验证。
- 扫描输入输出走限定任务通道；不允许外部用户用报告字段指定回写地址或执行命令。
- commit status 使用精确 `luojia/security`、`luojia/ci`；它们只作显示，不能凭名称证明来源。控制器验证自己的可信报告/作业台账，普通写入者同名成功不能产生合并授权。
- 最终合并须核对 repo/head/base/候选树/策略和授权有效期，目标 ref 竞态重查；原生合并限制及全局接收适配不能可靠实现时记 BLOCKED，不用异步监测冒充强制阻断。
- 缺失/失败/跳过/部分覆盖/情报过期均不能通过必需门禁；判定不适用也须可信策略给理由。AI 结果不作为必需安全检查，工具扫描通过不等于业务测试通过。
- 异步默认 secret/SAST/SCA 由平台配置和 refs 对账驱动，不要求用户 workflow；规则/情报更新触发重扫。依赖解析默认不执行安装/构建/远程 include，联网查询范围单独控制。

## 兼容与冻结清单

v1 冻结前必须确认：认证流程、权限矩阵、事件名/签名、字段类型及限制、状态机、错误码、幂等/重试、超时/取消、模型发送范围、报告保留/清理、结果 ACL、部署 URL 和依赖版本。破坏变更升主版本并更新调用方/测试，新增可选字段需有默认行为。

可评审候选数值、B01 对齐与 D01 输入见 [基础契约容量表](v1-draft/README.md#容量与-bd-评审输入)。新提案只对基础扫描、push 事件和 worker 通道给出机器契约；C09 举报/处置已交付单机受限演示，以其专门契约为准；合并与接收的正式授权路径仍须各任务单独核实，不能把本表的全量拟定接口当作都已冻结。
