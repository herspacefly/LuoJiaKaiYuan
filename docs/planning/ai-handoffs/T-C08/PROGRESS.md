# T-C08 进度

1. 首轮组件交付已合入 [PR #33](https://github.com/herspacefly/LuoJiaKaiYuan/pull/33)，基线 `ab653cb`。
2. 候选代次、审批、未解决事项、限时例外、撤权、审计和本地一次性许可已实现。GitHub Codex 两项意见已修订，复测由 `c08-followup.txt` 记录。
3. 被测源码 `d05e333982b0e9263b4ba97f9ee73ab16c5dc8d5` 提供 C04 私有 assignment、报告采集和重新验证、Gitea PR 回读。旧固定 CI 和扫描报告保持原样观测。
4. 57 项 C08、75 项 C04 组合、44 项 C03、12 项实际本地 Git 组件测试通过。锁定版本 Gitea 记录回读与 PostgreSQL 独立数据库分项通过。
5. 实际 CI/扫描流水线与 Gitea 全写入路径联调保持 `NOT_RUN`，独立验收评审 pending。生产合并保持关闭。证据见[检查记录](../../../acceptance/evidence/T-C08/README.md)，责任与接口见[接续说明](../../../contracts/c08-platform-integration-plan.md)。
6. 后续源码 `6f004c613efeb4d9a95114a9f444ff3e0c55d773` 接通私有派发和 C04 领取，补齐写入结果未知状态。62 项 C08、75 项 C04 和临时 Gitea 组合通过，完整端到端仍未运行。
7. 源码 `50e429b6c25ecb973a03f55daca7954e712b8036` 完成临时 Gitea 只读仓库的 C08 许可写入实测和 B05/D08 精确候选适配。64 项 C08、75 项 C04 回归通过。实际四类报告和现役平台全路径仍未验收。
