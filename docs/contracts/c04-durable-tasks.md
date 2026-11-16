# C04 持久任务协议 v1（固定演示集成）

C01为未冻结的W1提案；本实现使用版本c04-ledger-v1，时间采用服务端Unix秒以避免客户端延长租约。仅固定已审push ref/commit/profile；PR候选计算留给C08，不接受未证明的最终ref授权。复用C03用户及仓库ACL和C02有界TLS客户端。

| 通道/接口 | 身份/输入 | 返回/失败 |
| --- | --- | --- |
| 用户 POST /platform/api/v1/scan/tasks | C03 Cookie+Origin+CSRF、当前仓库push写权限、Idempotency-Key16–128；repository_id/commit_sha/kind/tool_profile四字段 | 202 task；同键同体原task，同键异体409；无权404，未审输入409，配置缺失503 |
| 用户 GET /platform/api/v1/tasks/{id} | 当前C03身份，使用DB记录repo重新授权 | 200持久状态；无权/不存在404，不返回私有grant/token |
| 用户 POST /platform/api/v1/tasks/{id}/cancel | 当前仓库push写权限、提交者、CSRF | 取消与结果CAS只有一个成功；已终态409、非提交者403 |
| 用户 GET /platform/api/v1/security/reports/{id} | 按报告DB绑定repo逐次授权 | 执行/清理/覆盖/情报/策略分开；内容过保留期410；无权404 |
| 独立事件 POST /platform/api/v1/webhooks/gitea | TLS、原始body HMAC-SHA256，X-Gitea-Signature64位hex；push与UUID delivery，禁止压缩/重复JSON键 | 先验签后去重、固定hook-repo/ref绑定；事务成功202、签名401、同delivery异body409、存储503 |
| 独立mTLS POST /internal/v1/commands 与 /commands/{id}/ack | 已验证worker证书 | 持久取消/恢复通知；ack仅确认收到，不解除清理暂停 |
| 独立mTLS POST /internal/v1/tasks/claim | TLS socket的已验证DER指纹，不能用HTTP头/Cookie声明身份；空JSON | 200分配/204空队列；身份撤销401，清理未证503 |
| 独立mTLS POST /internal/v1/tasks/{id}/inputs | 当前完整lease、即时ACL/ref | 最大2MiB精确注册input文件；错摘要409、无配置503、无权404 |
| 独立mTLS POST /internal/v1/tasks/{id}/renew | 当前完整lease | 有界续租；旧attempt/fence/worker/到期409 |
| 独立mTLS POST /internal/v1/tasks/{id}/results | lease、report；不能提交/替换runtime登记 | 同租约同摘要幂等；绑定错/旧租约409；过覆盖/来源要求422/503 |

用户任务在领取、续租、输入读取与结果回写时重新核对提交者的当前push写权限；降为只读立即拒绝继续执行/回写。事件任务只使用专用只读服务身份查询已审固定输入，不要求该服务身份具有push权限。

lease包含task_id/attempt/fence/lease_id/worker_id/expires_at六字段，等于服务端台账才有效。report仅接受binding/runtime/execution/cleanup/coverage/intelligence/verdict/input_digest/findings九字段，大小128KiB；不存原日志/秘密/源码片段，findings仅规则ID、路径摘要、fingerprint与severity。安全时间由服务端记录，情报不得来自未来。用户/内部/事件错误只给常量code，不回显上游原文或凭据。

binding采用C01固定instance/repository/head/base/tree/policy形状，只有服务端Gitea返回的稳定repo/commit tree进入台账。plan的config/tool/rules/workflow/input摘要来自私有操作者配置。`attach_runtime`与`confirm_cleanup`只供受信控制器Python调用，不存在公开HTTP对应接口。新增`c04_control_completions`为受信控制面封存当前lease与精确report摘要；worker自报执行/清理不能替代它，缺证明503、异体409。迁移使用init-c04-db的增表bootstrap，不改Gitea表，既有队列保留。B05通过独立from_b05适配，其tb05-actions-report-v1的绑定、执行和清理分别匹配；D08通过from_d08使用自己的RuntimeProof，旧组合入口已拒绝服务；D08 d08-secret-report-v1必须核对其原生规范JSON result_digest、固定binding/profile/snapshot摘要和时效，secret-only不能补造SAST/SCA/恶意包通过。

所有对外结果gate_eligible=false。固定CI/扫描真实联调范围见T-C04证据；D05完整情报及C08最终策略/引用提交不能由本服务HTTP成功推导。事件before/after仅提示；当前ref不同记stale，删除ref不扫描全零OID；定时reconcile按权威当前refs与profiles补漏/重扫。
