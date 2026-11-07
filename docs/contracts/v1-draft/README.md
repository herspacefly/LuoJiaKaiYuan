# T-C01 基础契约提案

版本 `c01-contract-v1-draft.1`，2026-11-07（Asia/Shanghai）。**W1 草稿，未实现、未冻结**。负责人已转述本轮评审无问题并确认 W1 文档 Done，PR #6 已合并；具名 B/D 接口冻结结论仍需单独记录。正式冻结需要 B 核对平台/身份/网络、D 核对 worker/报告，再由 A 协调记录。当前 B01 设计已到位，D01 设计也已合入 PR #7，可用于对齐；接收、合并许可和最终 ref 原子授权留给 T-C07，不在本版定义可调用接口。

机器入口：[OpenAPI 3.1 JSON](openapi.json)、[JSON Schema 2020-12](protocol.schema.json)、[示例索引](examples/index.json)。Schema 是本提案字段形状的唯一来源；本页补充 Schema 无法表达的身份、时间、事务与对象关系约束。示例均为可信合成数据，摘要/版本并非真实扫描证据。`platform-default` / `approved-default` 是待注册 profile 名，运行前必须映射到受审工具/配置摘要，缺映射返回 NOT_CONFIGURED；不能据示例启动任务。

## 身份与 ACL

| 身份 | 可信来源 | 允许范围 | 明确拒绝 |
| --- | --- | --- | --- |
| user | Gitea OAuth 授权码换取的服务端会话 | 当前可读仓库可请求扫描/读取脱敏报告；取消仅任务提交者或经授权运维；AI 另需明确外发同意 | 客户端 user_id/代理头、跨库查询、账号管理/合并提权 |
| event | 固定接收通道映射 instance/hook/key + HMAC | 仅该 hook 获准 repo 的 push 事件，触发平台已启用扫描 | 使用 payload sender 充当用户、借事件授予模型外发、任意 repo/URL |
| worker | 独立内网监听的 mTLS 证书，映射 WorkerIdentity | 领取允许 profile；仅当前分配租约的快照、续租与结果回传 | 浏览器会话、普通 job Token、跨库下载、任意 status/管理操作 |

Identity 对象由服务端生成，**不作为客户端自报身份的鉴权依据**。instance_id 使用受控注册表，repo_id 使用 Gitea 稳定数值 ID；owner/name 仅显示，重命名不改变授权对象。worker 控制身份与执行 job 身份分离：证书留在隔离控制代理，job 只有任务限定通道，不获得证书私钥、平台管理身份、模型密钥或宿主 socket。

OAuth 提案：只用授权码 + PKCE S256；精确 redirect URI 允许列表，state 随机、会话绑定、一次性且 5min 失效。授权码、Token、verifier 不记录日志。服务端 cookie `__Host-luojia_session` 设置 Secure/HttpOnly/SameSite=Lax、Path=/、无 Domain；服务端保存令牌，登录后旋转 session ID，退出销毁会话/撤销可撤销令牌。会话候选空闲 30min、绝对 8h；所有写接口检查 Origin 允许列表及绑定会话的 X-CSRF-Token，SameSite 不能替代 CSRF。OAuth scope 候选仅 `read:user`、`read:repository`，实施时按目标 API 核对，不支持的 scope 拒绝配置，不能自动回退 full access；C02 验证撤销和 scope。无需另建账号密码库。

用户任务提交、领取前调度资格、结果读取/下载与取消均重新通过正式 API 检查账号状态、repo ACL 和 commit 归属；不使用正向缓存权限绕过撤权。提交和入队前再次核对 auth_epoch；ACL 无法可靠核对时返回 503。撤权后停止新下载、取消未执行任务、拒绝后续结果发布；已下载数据不能远程收回，任务结束销毁临时副本。响应 `Cache-Control: no-store`，无长期报告公开 URL；内部快照通道每次检查租约/撤销，不能签一个长期链接后不再鉴权。ACL 并发撤销仍须 C03/C04 真实测试，不宣称上游和集成库之间已有原子事务。

匿名 401；存在但禁止该类动作 403；对象不存在、跨库、无读权统一 404，同形错误与近似处理路径防探测。先鉴权再查幂等记录/报告过期，避免旧任务 ID 泄漏。Gitea 不可达、会话撤销未知、时钟未知一律不可放行。只信任 B 配置的代理网段，外部身份头先剥离，不能从客户端 X-Forwarded-For 获取可信限额主体。

## 用户请求、响应与错误

[OpenAPI](openapi.json) 定义 9 条路径、9 个操作的提案（以机器检查为准）：扫描/AI 提交、任务查询/取消、报告查询、事件入口与内部领取/续租/结果。AI 仅为后续 P1 预留：默认禁用返回 503 NOT_CONFIGURED；consent_id 必须在服务端绑定 user/repo/SHA/paths/provider/排除规则/预算，不接受请求中自报同意，push 事件不触发 AI。模型外发前再次检查范围和 ACL；本轮无模型调用。

扫描提交示例见 [scan-request](examples/scan-request.json)，受理响应见 [accepted](examples/accepted.json)。请求只允许 profile 名，不接受命令、镜像、shell、规则覆盖、宿主路径、仓库 URL 或回调 URL。服务端解析固定提交/PR 的 head/base/候选树；请求 commit 与当前 PR head 不同返回 409 STATE_CONFLICT。SHA-1 的完整 40 位小写 OID 为本提案候选，提交/树不得是全零；仅原生 push 的 before/after 可全零表示创建/删除。SHA-256 仓库需另行版本协商，不截断 OID。

任务查询 HTTP 200 表示查询成功，status 才表示执行状态；report.execution / coverage / verdict / intelligence 分开。成功执行可以发现风险并给 verdict=block。任务 `succeeded` 必须有可定位结果；failed/cancelled 必须有脱敏错误，终态不重新打开。已过保留期的任务元数据如已删除返回 404。报告过期后授权用户可取得历史报告用于治理，但不能用于门禁；内容删除后、元数据仍在则 410 REPORT_EXPIRED，无权仍为 404。

错误统一 [Error Schema](protocol.schema.json) 的 error={code,message,request_id,retryable}；request_id 服务端生成，message 不回显源码、Token、签名或对象存在性。候选 HTTP 映射：

| HTTP | code（按条件选择） | 重试语义 |
| --- | --- | --- |
| 400 | BAD_REQUEST | JSON/重复键/头格式错误，修正请求 |
| 401 | UNAUTHENTICATED / INVALID_SIGNATURE | 重新认证或修复事件密钥；不回显验签信息 |
| 403 / 404 | FORBIDDEN / NOT_FOUND | 非暂态；对象无权不因重试放行 |
| 409 | IDEMPOTENCY_CONFLICT / LEASE_CONFLICT / STATE_CONFLICT | 不盲目重试；读取当前状态，用新合法上下文 |
| 410 | REPORT_EXPIRED | 内容已清理，按当前权限重新申请任务 |
| 413 / 422 | INPUT_TOO_LARGE / INVALID_INPUT | 缩小或修正；不得静默截断输入 |
| 429 | RATE_LIMITED | Retry-After 秒数，有界退避 |
| 502 / 503 / 504 | UPSTREAM_FAILURE / DEPENDENCY_UNAVAILABLE、NOT_CONFIGURED / DEPENDENCY_TIMEOUT | 配置缺失不可自动重试；暂态遵守截止时间，503 可附 Retry-After |

异步错误另外包含 DEADLINE_EXCEEDED、RETRY_EXHAUSTED、CANCELLED，不靠把失败任务查询改 HTTP 500 隐藏状态。具体 code 与 HTTP、retryable 组合由服务检查，字段校验本身不能证明组合正确。

## Webhook：验签、重放与持久化

本提案只接收 `Content-Type: application/json`、无压缩的 Gitea `push`，其他事件 422，错误媒体类型/压缩 400。B 按受控入口配置一对一实例/hook 密钥，**不从未验签 payload 选择任意密钥或 URL**。多实例须有隔离路由或监听配置，不能共用一个凭 payload 选钥的入口。只接受 X-Gitea-Signature 的 64 位小写十六进制，不接受 sha256= 前缀/兼容别名/空值；X-Gitea-Delivery 为 UUID，X-Gitea-Event 为 push。

顺序：先限制字节/速率 → 对原始 bytes 计算 HMAC-SHA256、常量时间比较 → 严格 JSON 解析（拒重复键）→ Schema/事件/仓库与 hook 绑定 → 核对当前实例 refs/已授权功能 → 将事件、去重记录和 outbox 在同事务持久化 → 返回 202。存储失败 503 不确认；重复合法请求返回原 event_id，duplicate=true，不能先去重再验签。

原生签名只覆盖 body，不覆盖 delivery/event 头，且没有可依赖的已签发送时间；不得声称“校验客户端时间窗”即可防重放。主键 `(instance_id, hook_id, delivery_id)` 同键同原始 body digest 返回原关联，同键异 body 409。另以 `(instance, repo, ref, before, after, kind, profile, policy_digest)` 做任务语义去重；同一 body 改 delivery ID 不重复执行。JSON 空白变化不改变语义键；内部 refs/规则对账事件有独立来源和审计。旧 before/after 与权威当前 refs 不符只持久记录过时/对账原因，不把旧 payload 当当前授权，不重复外发或产生门禁成功。

收到事件不等于可读取任意 SHA：再次核对 repo/对象可达性；删除 ref 的 after=零不得创建“扫描零提交”，保留删除与对账记录。扫描历史和规则更新范围由 D profile 决定，不能只看事件的 commits 列表。轮换时 current/previous 两个固定 key ID 可短暂并存（候选 5min），已撤销 key 立即拒绝，未知状态不接受；真实轮换/重投语义待 C02/C04 在 B 目标版本核验。

## 幂等、租约和重试

用户写请求带 16–128 字符 Idempotency-Key；作用域 `(instance,user_id,HTTP method,route,repo,key)`。认证、ACL 与输入校验通过后，用严格解析 JSON 的键排序紧凑序列化 UTF-8 摘要（不做 Unicode 归一化，拒重复键/非有限数字）比较。相同语义请求返回原任务和当前状态，不再排队/计费；同键不同 body 409。事务原子创建幂等记录/任务/outbox，唯一约束处理并发；DB 事务失败返回 503，不产生半份成功。幂等窗口候选 7 天，过期 key 不提供无限去重保证；不能据此保证外部模型 exactly-once，供应商不支持去重且发送后响应未知时进入人工核对，不自动重复计费。

| 状态/动作 | 必须原子核对 | 后续 |
| --- | --- | --- |
| queued → running | 当前可调度、ACL/profile/隔离就绪、未过 deadline | 分配 attempt、递增 fence 与随机 lease_id，绑定 worker；领取无任务 204 |
| running → running（续租） | worker + task + attempt + fence + lease_id 全匹配，now < expires_at 且未撤销/取消 | CAS 更新服务端过期时刻，不接受客户端延长值 |
| running → queued（暂态失败/租约过期） | 关闭旧 attempt/fence，次数/总 deadline 未耗尽 | 新 attempt 才可领取；旧身份立即无效，保留 attempt 审计 |
| running → succeeded/failed | 有效当前租约，输入/结果摘要及 Binding 一致 | 持久结果/终态原子发布；过期、撤销、错库/旧 fence 拒绝 |
| queued/running → cancelled | 提交者或获权运维，当前 ACL/CSRF，CAS 状态 | 撤销租约/下载，通知执行代理销毁；取消与结果提交竞争只允许一个胜者 |

租约 60s、心跳 20s、最多 3 次 attempt、退避 5/15s（可加不超过 20% jitter）、扫描单 attempt 300s、排队 300s、任务总 600s 均为候选。续租不能突破 attempt 和总 deadline；`now >= expires_at` 已过期。达到 attempt 上限或总 deadline 终结 failed，错误分别 RETRY_EXHAUSTED / DEADLINE_EXCEEDED。策略 block 是执行成功但发现风险，不作为暂态重试。新扫描/策略/输入是新任务，旧失败终态保持历史事实。

结果重复回传：同一当前有效 lease 与完全相同摘要，在已成功提交的幂等记录窗口内返回原结果；已提交结果的重试仍检查 worker 认证/撤销与任务绑定。取消/过期且尚未成功提交的回传 409 LEASE_CONFLICT，旧 worker 不覆盖新 attempt。worker 自报的时间、repo、verdict、digest 都只是待验证数据，服务端按分配台账与实际报告 bytes 计算/核对；报告时间使用受信控制代理/服务端记录，不能靠客户端造未来时间延长有效性。

## 报告、策略与保留

[Report](examples/report.json) 绑定 instance/repo/PR/head/base/candidate_tree/policy、任务与 worker 台账；同时记录工具/规则/输入/报告摘要、漏洞和恶意包两类情报、覆盖及时间。intelligence 必须恰好各一种，不能用两个漏洞快照替代恶意包。无适用生态也要可信 profile 提供完整枚举和明确理由；本版无随意 skipped 通过机制，D01 未提供冻结 profile 前不签发 pass。

门禁评估顺序：验证来源/任务/摘要/绑定 → 执行成功 → 支持范围完整 → 两种情报新鲜且时间可信 → 规则判定 → 当前审批/事项/最终 ref。未覆盖、unknown、过期、故障、撤销、配置缺失均不放行。Schema 只能拒绝部分形状矛盾，不能证明真实结果可信或发现零项即安全；任意同名 luojia/security、luojia/ci 绿色状态不能签许可。模型意见不进入确定性 pass。例外继续受 A10 精确绑定规则约束，不能豁免身份/租约/覆盖等前提。

沿用安全方案候选：报告有效 24h、情报年龄最多 48h（到点失效），任何绑定/版本变化立即失效；保留期限与有效期分开。脱敏报告候选保留 30d，任务/幂等/事件摘要 7d，租约回传去重记录至少覆盖任务与事件窗口。默认不存原始源码、模型完整提示或未脱敏报告；必要原始分析数据只在隔离临时区，任务终结销毁。脱敏报告只含计数/摘要的本版不定义可安全执行的 HTML；后续发现详情需结构化纯文本、转义和受限链接，禁止可信域渲染原始 HTML/脚本。

到期逻辑查询立即不可用（历史脱敏报告仅在 retain_until 前可读），后台候选每小时删除；备份残留最多 30d，恢复后重做过期清理/ACL/撤销核对，不复活旧授权。安全审计/举报处置资料沿用 [A10 规则](../../governance/security-response.md)，本任务不修改其留存政策。

## 容量与 B/D 评审输入

数值是设计 profile 的候选限制，不是 OpenAPI 已部署限制或 Gitea 原生配置名。执行时取代理、服务、profile 中最严格值；超量整体拒绝/明确 coverage gap，不裁剪后称完整。

| 项 | 候选值 | 依据与待办 |
| --- | --- | --- |
| 用户 JSON / webhook / worker 回传 | 64 KiB / 1 MiB / 5 MiB，按原始 bytes | B 的 Git pack 128 MiB 是其他路由，不能共用其上限；代理先拦截，服务双检，未知长度流也计数 |
| AI 路径/读取内容 | ≤20 路径，每条 ≤256 字符，总 256 KiB；单任务输入 8192、输出 2048 Token | D01 模型/tokenizer/预算未选，默认功能关闭；禁止 NUL、绝对路径、..、反斜杠、符号链接越界 |
| 扫描快照 / 对象 | 解压 512 MiB / 50,000 对象 | 对齐安全方案与 B01；快照构建、解包也限资源，不执行仓库钩子/过滤器/submodule |
| 并发/队列 | 全局异步扫描 1、每用户 running 1，队列全局 100/单 repo 10 | 对齐 B01 单个异步扫描槽；耗尽 429，B/D 压测后调，不抢同步接收槽 |
| 请求速率 | 用户读 60/min、写 10/min；hook 60/min/hook，worker 120/min/identity | 受控身份 token bucket，匿名另限；队列和磁盘预算独立 |
| 报告总存储 | 报告候选 5 GiB，80% 停新重任务并告警 | B01 报告/审计共 10 GiB，另留审计空间；按实测报告体积修订，不能靠 30d 自动承诺容纳 |
| 超时 | 同步上游 5s；其余见租约表 | 有界退避不延长总截止时间；故障保持真实失败 |

B 提供：目标版本导出的 OAuth/API/事件样本、受限 URL/路由/可信代理、实例/hook 注册、分离网络/mTLS 和密钥轮换注入、可用磁盘/扫描槽。配置入口由后续 B02/C03 实现，本轮不创建虚构 .env/Compose。
D 提供：profile 版本、支持语言/生态、规则/工具和两种情报摘要、报告详情格式与严重性映射、单 attempt 预算验证、隔离销毁证据。C 负责把反馈修改为新 draft 并重跑检查；B/D 真实评审记录（人、SHA、意见链接）齐备前保持 proposed。A03 决定核心采用；C07 证明接收/最终 ref 后另行冻结相关协议。

## 验证范围与来源

本次可复跑 [静态检查说明](../../acceptance/evidence/T-C01/README.md)：Schema 自校验、示例/反例、OpenAPI 本地引用/请求响应一致性、严格 UTC、关联字段、文档链接、检查器故障注入与合成 HMAC。无服务/DB/队列/模型；场景目录中的越权/重放/故障 HTTP 预期只是设计，真实 AC-AUTH/JOB/PLATFORM/GATE 全部 NOT_RUN。

官方核对日期 2026-11-07：[Gitea Webhook](https://docs.gitea.com/usage/repository/webhooks/) 支持原始 body HMAC 和投递头；[OAuth Provider](https://docs.gitea.com/development/oauth2-provider/) 描述 PKCE 与 scope。滚动文档不证明 B01 候选目标版已兼容，C02/C04 需冻结实例版本实测。本项目选择更窄的签名头、事件集与权限规则。

文件格式依据 [OpenAPI 3.1.0](https://spec.openapis.org/oas/v3.1.0.html) 与 [JSON Schema 2020-12 validation](https://json-schema.org/draft/2020-12/json-schema-validation)。本轮仅用已安装 jsonschema 与标准库，不安装 OAS 验证器；检查是项目限定静态检查，不宣称通过完整第三方 OAS 合规认证。严格拒绝未知请求字段；破坏性字段/语义变化升级草稿版本并通知 B/D，正式 v1 冻结后破坏变更走新主版本，不能静默修改调用方。
