# T-B08 接收保护评审与受限结项

2026-11-16，原 [PR #28](https://github.com/herspacefly/LuoJiaKaiYuan/pull/28) 经代码/调用链审阅、真实绕过复现、修复及重新演练后，按[负责人专项授权](user-authorization.md)接受为 **本轮固定无害单服务器演示 Done**。当次修复源码 `2cda69817766854bab9f104ab03b074feaebe8ce`；六个运行文件摘要绑定当次版本。2026-11-18 PR #37 的 R2 后续修复修改了同步器，新增结果见 [R2 证据](pr37-r2/README.md)，不沿用旧摘要作为当前验证。现役平台仍为维护状态。

| 材料 | 当次结果 |
| --- | --- |
| [review.md](review.md) | 原 PR 的功能发现、修复与评审边界；本会话补丁自检，不冒签另一位人类/领域审批 |
| [review-bypass-before.json](review-bypass-before.json) | 普通 writer 自动初始化新库和创建标签均 201；首写时没有 B08 hook；真实失败现场，清理无残留 |
| [review-local-tests.txt](review-local-tests.txt) | 135 项平台 + 33 项扫描控制器 + 42 项扫描服务，共 210 项；其中 21 项 B08 回归 |
| [review-real-results.json](review-real-results.json) | 80 项判定 PASS、4 条 OBSERVATION_ONLY，cleanup PASS；不能把 84 条记录说成 84 项通过 |
| [verification.json](verification.json) | 源码、策略/fixture/结果摘要、检查与未验范围 |
| [pr37-r2/README.md](pr37-r2/README.md) | 正式 B08 CLI 跨 UID 同步修复、root/普通用户新测与独立 AI 技术审查；不改历史报告 |
| [server-closeout.json](server-closeout.json) | 本次服务器目录/传输包已精确清理，B08 临时容器与执行池零运行残留；原三平台容器 ID 保持且健康 |
| [cleanup.json](cleanup.json) | 合并后的分支与本地临时资源清单/收尾状态 |

真实演练验证干净 HTTP/SSH 首写、跨提交/重命名/tag/跨 ref 密钥、仓库 ignore 不降级、整批拒绝（含未使用 client atomic 的多 ref）、100 MiB 大小关、规则/工具/对象预算故障、实际 BusyBox 子进程超时、REST/Web 明确拒绝、管理员与普通用户 38 次未覆盖入口关闭、hook 漏装、重同步/重启与仓库文件冷恢复。恢复阶段同时关闭 HTTP/SSH，核验/重装后才重开，并复测密钥拒绝和 SSH 正控。

本次临时 HTTP 是 loopback，未运行 HTTPS/TLS。不同版本升级保持 `NOT_RUN_KEEP_WRITES_CLOSED`；仓库文件恢复不是 B06 数据库/ACL/PR/RPO/RTO 整平台恢复；完整 AC-PUSH、任意不可信上传与生产没有通过声明。未开展 C08。

历史作者的 `real-results.json`、`unit-tests.txt`、各次失败摘要仍保留；本次 [拒绝码诊断失败](review-rejection-diagnostic.json) 和 [中间通过报告](review-intermediate-results.json) 同样保留，不冒充最终字节证据。安装、复跑、管理面/演示入口与后续对接见 [操作说明](../../../../infra/platform/receive-protection.md) 和 [三份交接](../../../planning/ai-handoffs/T-B08/handoff.json)。
