# T-C08 阻塞

- develop：本轮已补通私有派发、固定 worker 领取及租约重查、写入结果未知状态。
- integrate：同一真实 Gitea PR 的四类 C04 任务均取得实际执行及容器清理证明。C08 接纳 CI、D08 两份门禁证据，记录 D05 的 SAST/SCA 观测。D05 按 `FIXED_DEMO_NO_GATE_PERMIT` 给出 `unknown`，正式规则批准和可用于签发许可的报告仍待验证。该轮账本使用隔离 SQLite 和进程内 worker 调用。[同候选实测](../../../acceptance/evidence/T-C08/native-assigned-reports.json)
- integrate：临时 Gitea 的同候选脚本已装配密封仓库、签名验证、一次性许可、引用事务与 Gitea 回读。固定报告通过了正向事务和回读验证。真实报告的同候选联调仍由 D05 门禁状态阻断，现役 B08 所有写入和合并入口仍待验证。[许可与回读记录](../../../acceptance/evidence/T-C08/permit-gitea-readback.json)
- accept：同候选正向许可、引用更新、Gitea 合并回读和完整 SC-18–27 仍待验收，独立验收评审 pending。A07、D09、D10 的后续任务按任务卡安排。

D05 规则确认的审查对象是 `sast-v1.json` SHA-256 `a3f9f477a0bae61ac8d59fbdc97a963fa4abb0551a526b2deb432edb77380709`，以及绑定该摘要的 `profile.lock.json`。本轮已有七条规则的受限真实执行和 MIT 授权记录。将规则作为 C08 强制门禁输入的批准，仍须有可核验的授权来源及准确的批准范围。[规则锁](../../../../services/scanner/luojia_scanner/supply/profiles/profile.lock.json) · [D05 原有审批范围](../../../acceptance/evidence/T-D05/owner-scope-decision.md)
