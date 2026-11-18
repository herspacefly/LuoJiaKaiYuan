# T-C08 进度
1. 目标：精确候选/可信报告/有效人工评审与必需检查齐全才授权；只做本轮固定受限演示。
2. 分支 codex/T-C08-PYbCu-trusted-merge；基线 ab653cb；已正常推送并创建唯一 Draft PR #33。
3. 历史运行证据所用的服务/原生适配源码 2b5dbcee147fab555cceb27b0b432f6396154232；D05 实测 8bc80d7；完整摘要在本任务 evidence。
4. 已实现候选代次、审批、事项、精确例外、撤权、短期一次性许可、审计和界面。2026-11-18 静态审查修订 `36461ae3f641c207f4083cc986d43243b42c5735` 收紧候选编号、误报例外、证据隔离和本地 Git 事务校验，见[证据](../../../acceptance/evidence/T-C08/README.md#2026-11-18-pr-33-静态审查)。
5. 原提交本地 44 项 C08 + 75 项 C04 组合 + 44 项 C03 回归 PASS；10 项真实本地 Git/SSH 签名组件 PASS，身份/报告为合成。
6. 真实 D05 1 份、B05/D08 7 份报告采集 PASS；原生 Webhook 自动投递 PASS、清理失败拒绝，原样 partial/unknown 未升级、许可 0。
7. A05/C01/C07/C04/B08/D05/D08/B05/D04 均已交付；无缺新交接阻塞，实际缺完整候选 assignment 与 Gitea 全写者原子路径。
8. 本轮只做静态审查与检查。新增回归用例未运行，真实完整候选和最终合并保持 NOT_RUN，独立验收评审 pending，PR 保持草稿。
9. 具体 B/D 配套文件方案已交 docs/contracts/c08-platform-integration-plan.md；核心选择/跨模块部署先评审，不改长期服务。
