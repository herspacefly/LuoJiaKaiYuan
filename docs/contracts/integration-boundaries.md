# 集成边界草案 v0.1

状态：**仅供 W1 接口设计和并行准备，未冻结、未实现**。C 主责，B 审查 Gitea/网络，D 审查任务及执行边界，A 审查范围。成员可按本草案写接口评审和测试用例；实施前通过 `T-C01` 冻结 v1，届时提交真实 OpenAPI/Schema。以下 `/platform/api/v1` 路径是项目自有接口提议，不是 Gitea API。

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
| 扫描输入 | `kind=secret/sast/sca`、允许的 `tool_profile`；禁止用户指定任意 shell、镜像或宿主路径 |
| 异步任务 | `id`、`kind`、repo/SHA、`status`、提交者、创建/开始/结束 UTC 时间、工具/模型版本、脱敏 `error`、`result_ref` |
| 扫描发现 | tool/version、rule_id、severity、path、line、commit_sha、message、脱敏 fingerprint；原始报告类型/版本单独记录 |
| AI 结果 | repo/SHA、来源文件或 diff 范围、模型配置标识、生成时间、内容和 AI 标记；不得伪装成人工评审 |

## 拟定接口

| 方法/路径 | 请求要点 | 成功响应 | 鉴权与错误 |
| --- | --- | --- | --- |
| `GET /platform/api/v1/health` | 无 | `200` 最小存活信息 | 不泄漏配置或凭据 |
| `GET /platform/api/v1/readiness` | 无 | 依赖就绪 `200`，核心依赖不可用 `503` | 公开仅概况，细节限运维 |
| `POST /platform/api/v1/ai/tasks` | 仓库/SHA、kind、paths/PR、provider_profile；`Idempotency-Key` | `202` task id、status、查询路径 | 用户授权；未配置 `503`、越权 `404`、限额 `429` |
| `POST /platform/api/v1/scan/tasks` | 仓库/SHA、kind、tool_profile；幂等键 | `202` task id、status、查询路径 | 用户授权；输入过大 `413`、非法配置 `422` |
| `GET /platform/api/v1/tasks/{id}` | 任务 ID | `200` 状态、SHA、可用结果引用或失败信息 | 每次重验仓库 ACL；不存在/无权统一 `404` |
| `POST /platform/api/v1/webhooks/gitea` | Gitea 原始 payload、签名和 delivery ID | 验签且持久化后 `202`；重复返回原处理关联 | 服务事件身份；伪签名 `401`，格式错误 `400`，存储失败 `503` |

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
- commit status 回写使用固定命名空间和正确 SHA；外部报告只附链接和摘要。AI 结果不作为必需安全检查；扫描通过也不等于运行测试通过。

## 兼容与冻结清单

v1 冻结前必须确认：认证流程、权限矩阵、事件名/签名、字段类型及限制、状态机、错误码、幂等/重试、超时/取消、模型发送范围、报告保留/清理、结果 ACL、部署 URL 和依赖版本。破坏变更升主版本并更新调用方/测试，新增可选字段需有默认行为。

待确认具体默认值：单请求输入上限、任务并发/队列上限、超时时间、模型预算、报告保留天数。W1 由 C/D 基于 B 资源表填入，不用空白配置直接进入生产。
