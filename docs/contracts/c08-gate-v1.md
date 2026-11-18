# C08 可信证据与评审接口 v1

状态：本轮固定受审候选、单服务器 staging 的候选、评审、受信 C04 报告、许可消费、签名引用写入及 Gitea 回读已按 AI 技术审查结项，实际范围见[结项记录](../acceptance/evidence/T-C08/final/review.md)。**现役生产平台最终合并仍关闭，未部署生产适配器**。staging 的验证不外推生产或任意输入；C07 历史 NO_GO 也不能仅靠普通 Git 正控、B08 接收许可、同名 status 或 C04 partial 报告解除。实施和迁移见 [服务说明](../../services/integration/c08/README.md)。

公共前缀 `/platform/api/v1`，以下 PR 路径相对 `/repositories/{repo}/pulls/{number}`。每次读写先用 C03 有效会话重验 Gitea ACL；写入同时验证 Origin/CSRF。评审者还须符合私有角色策略，仓库 admin 不自动授权；客户端不能提交角色或可信报告。每个 POST 和浏览器表单均需携带评审时取得的 `expected_candidate`（GET 响应中的 `candidate`）。服务在锁定当前候选后检查编号，候选已变更时返回 `STALE_CANDIDATE`（409），客户端需重新读取候选并确认操作。

| 方法/路径 | 严格 JSON / 条件 | 结果 |
| --- | --- | --- |
| GET `/gate` | 当前 repo pull ACL | 候选/代次/版本、证据概况、事项、原因；worker/管理密钥不输出 |
| POST `/gate/approvals` | version、reason、expires；非作者 code/security | 202，本人评审；关键候选要求不同自然人的双领域 |
| POST `/gate/approvals/revoke` | version；当前本人授权 | 204，旧许可失效 |
| POST `/gate/items` | version、text；当前 repo write ACL | 202，不可通过删评论消失的事项 |
| POST `/gate/items/{id}/resolve` | version、reason；非作者授权评审者 | 200，跨候选 404，作者自解 403 |
| POST `/gate/exceptions` | version、finding(kind/rule_id/fingerprint)、reason、expires、proof_digest；governance | 202，requested；禁止 wildcard/真实密钥或恶意包通用豁免 |
| POST `/gate/exceptions/{id}/approve` | version；不同自然人的 security | 202，绑定候选、规则、指纹、报告摘要及期限 |
| POST `/gate/exceptions/{id}/revoke` | version、reason；governance/security | 200，追踪撤销并使旧许可失效 |
| POST `/merge-requests` | expected_head、expected_base；Idempotency-Key 16–128字符；repo write ACL | 202 仅受理 id/state/merged=false，不返回 nonce、不更新 Gitea ref |

另有 `GET /merge-requests/{id}`（仍验当前 repo ACL）与最小界面 `/gate/ui/{repo}/{number}`。所有描述/报告文本安全转义；缺登录 401，伪身份头 400，CSRF/角色拒绝 403，未知/跨库对象 404，旧候选/版本/SHA/策略/有效期 409，限额 429，依赖故障 503。请求字段额外/重复/非法均拒绝。

控制接口不注册为 HTTP：`Service.register` 仅受信控制器登记；服务自行增加 generation，变更后回到旧 SHA 不复活审批。`observe` 只在 `TESTING` 应用接受完整绑定的合成对象。私有 `native.dispatch` 与 `native.collect_assigned` 对接受信 C04 派发与报告，使用时重新核对原报告、任务、当前 Gitea PR 和 worker 权限。两套入口都不向浏览器或 worker 注册。`issue/execute` 仅控制器调用，许可最多60s，执行前烧掉，prepared ref 锁内重验，失败或未知均消耗许可。最终检查通过后若无法确认 Git 写入结果，记录 `unknown`，便于后续对账。

候选绑定 instance/repo/PR、作者/自然人、head/base/ref、candidate_oid/tree/parents、policy/artifact、critical/generation。证据绑定完整候选摘要、kind、producer、task、job/container、配置/tool/rules/workflow、原始结果摘要、执行/清理/覆盖、created/expires，以及当前双情报摘要/时效。四类必需结果分别校验；所有 source/profile/head/base/候选/情报变化使旧结果失效。缺项、失败、过期、partial 和 unknown 都不能通过人工例外放行。误报例外仅适用于获批报告中的指定发现，换报告后需重新审批。评估当前报告时发现已确认的真实密钥或恶意包立即阻断。缺少报告摘要的旧例外需重新申请。

C04 的旧固定报告仍由 `c04_observer.collect` 或 `collect_unassigned` 保存为原样观测。带完整 assignment 的合格报告由新的私有接口处理。当前 C04 报告的发现字段没有可信类别与确认状态，因此仅完整且无发现的真实通过报告可以进入此路径。需要人工判断的结果保持阻断，带发现的真实映射由 D/C 衔接版本化字段后接入。接口及固定样例见[接续说明](c08-platform-integration-plan.md)。

本地 `GitComponentAdapter` 用于在固定 bare Git 中检查 head/base 原子 verify/update 与签名。组件要求源分支包含目标版本，且两个分支引用均直接指向提交。尚无覆盖 Gitea 全写者的生产适配器，普通应用始终返回 ATOMIC_PLATFORM_CONTROL_UNAVAILABLE。进一步对接以[具体文件方案](c08-platform-integration-plan.md)为准，不靠布尔标记解锁。
