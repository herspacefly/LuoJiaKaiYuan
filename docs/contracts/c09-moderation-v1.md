# C09 举报与人工处置接口 v1

范围、安装和真实验证命令见 [运行说明](../../services/integration/c09/README.md)。组合在 C03/C04 服务中，公共前缀 `/platform/api/v1`。每次身份来自原生 Gitea OAuth 会话；所有 POST 使用准确 Origin、Cookie 和 `X-CSRF-Token`，不接受伪身份头、管理令牌或客户端角色断言。响应 `Cache-Control: no-store`，错误只含安全 code/request_id。

| 方法/路径（相对公共前缀） | 输入/授权 | 输出 |
| --- | --- | --- |
| POST `/abuse/reports` | 可访问的登记 repo；`Idempotency-Key` 16–128 字符；JSON 严格包含 repository_id、category、description、evidence_digest | 202，本人 id/status/created_at/duplicate |
| GET `/abuse/reports/{id}` | 该举报的原举报者，仍须有效身份 | 最小受理状态；他人/不存在统一 404 |
| GET `/moderation/cases` | 本案 A/D，按私有策略限制 repo 范围 | 最多20项最小案件索引，访问审计 |
| GET `/moderation/cases/{id}` | 私有策略指派本案 A/D | 状态/版本/报告脱敏说明/证据摘要/决定；不返回举报者身份或管理凭据；访问入审计 |
| POST `/moderation/cases/{id}/triage` | 本案 A/D；version、classification | 200，新状态/版本；分类不执行处置 |
| POST `/moderation/cases/{id}/decisions` | A propose / D approve，涉事回避；version、phase、action、reason、evidence_digest、expires | 202，授权状态/版本；有效期最多 24h；不直接执行 |
| GET `/abuse/appeals` | 原所有者有效会话 | 本人案件 id/state/version/reason/review_due_at；仅脱敏限制理由与复核时点，不含举报全文；不要求重新取得已经撤销的仓库读取权 |
| POST `/moderation/cases/{id}/appeals` | 快照原所有者；version、reason；当前 restricted | 202，appeal_review，清除旧决定 |

category 为 `research / vulnerability / suspected_abuse`；description 1–1000 字符；evidence_digest 为 64 位小写 SHA-256。只接摘要，不抓取 URL。classification 另允许人工 `confirmed_abuse`。action 为 `restrict / restore / close`；reason 1–500 字符；expires 为 Unix 秒。跨库、普通用户读案、未登记对象均 404；CSRF/涉事或角色冲突 403；版本/过期/策略变化/快照变化 409；预算 429；平台、数据库或控制面故障拒绝并返回 503。

状态：submitted → triaged → restriction_authorized → restricting → restricted → appeal_review → restore_authorized → restoring → restored；无需限制可由 A/D 决定 closed_no_action。未完成所有入口验证时只停在工作状态，不能伪造成功。过期决定不执行，也不自动恢复仍受限的库。

执行期间举报/快照/决定/申诉写操作返回 `409 CONTROLLER_BUSY`，稍后用相同请求键重试。平常新举报使尚未执行的批准失效并要求重新复核；语义去重仅限同一活动案件，结案后新键可重新立案。复核及执行重新校验原所有者、可写协作者、举报者、托管账号及已登记同人别名的回避；失败限制的批准人也不得再作申诉独立复核者。C04 浏览器/后台复用构造时注入的同一处置账本；已登记目标未迁移不能放行。现有接口调用方式兼容，申诉查询仅增加上述两个最小字段。

网关必须同时拦截原生转移重定向和 `.git` 别名并移除 Location；只靠 Gitea ACL 会泄漏新位置。配置模板在服务目录，严格关闭规则先于目标代理。

B 的执行边界：控制面使用固定实例、精确 repo ID/owner/name、独立专用托管账号与受信入口清单；账号/Token/SSH/管理 URL 仅在私有运行目录，浏览器不持有平台管理或模型密钥。不直接写 Gitea 表，不提供宿主 socket/特权给应用或探针。只有一次性平台编排在已有受信主机控制面调用 Docker。

已启用入口清单须绑定快照和原始配置摘要。演示覆盖 Web、raw、archive、REST API、Git HTTP、SSH、C03 access、C04 report read；额外 fork/wiki/release/package 等入口在专用测试网关拒绝。现役 B08 配置的未测路径不可沿用演示通过。CI 任务状态读取不信任上传的 job/container/cleanup；running 作业必须先经原 C04 受信清理完成，C09 否则不执行。C09 `ModeratedLedger` 对 enqueue/claim/result 的原 C04 resolve 增加同一目标行锁与工作状态检查，其他库仍走原有边界。

D 的正反例：有效读者提交；未授权私库及他人工单 404；重复/刷请求；XSS 文本仅显示为文本；错 Origin/CSRF/身份头；A/D/自然人/涉事/旧决定拒绝；研究分类不限制；逐项正基线→限制拒绝→恢复交集。原写者可降为 read、原读者被撤销后不得恢复，未涉事私库持续可访问。C04 合成报告仅验证其真实 ACL 路由，不冒充真实扫描。没有独立记录就不得填写 approved。

兼容性：新增 `c09_*` 表、路由和 C04 组合装饰器；不改 C01/C03/C04 公共协议、扫描报告格式或平台表。未来支持组织/公有库必须另评审入口和 ACL 模型；未支持对象当前拒绝，不推断为全平台通过。
