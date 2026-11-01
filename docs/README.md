# 文档索引

阅读顺序：[项目入口](../README.md) → [项目规则](../AGENTS.md) → [开发指南](onboarding/development.md) → [分工](governance/team.md) → [任务](planning/backlog.md) → [验收](acceptance/criteria.md)。当前为 W1 文档/设计，没有可启动应用；所有状态以当次实测和证据为准。

负责人带读与任务布置：[2026-11-01 三位成员逐段讲稿](governance/2026-11-01-member-briefing.md)（含行号、照读话术、每周任务和复述问题）。 成员执行入口：[37 项 AI 提示词与附件](planning/ai-prompts/README.md)（按 A/B/C/D 和阶段组织），开工按[开发/联调/验收矩阵](planning/task-execution.md)，交接按[固定模板](planning/ai-prompts/handoff-template.md)。

| 文档 | 内容 | 维护角色 |
| --- | --- | --- |
| [功能矩阵](research/github-feature-matrix.md) | 长期 GitHub 对标、差距、优先级、逐项验收 | A，B/C/D 核对各自领域 |
| [官方来源](research/sources.md) | 调研日期、版本、资料链接与证据限制 | A |
| [代码安全方案](security/code-security-plan.md) | 24 项逐项覆盖、推送/合并强度、攻击绕过与处置边界 | A/D，B/C 协同 |
| [安全专项来源](research/security-sources.md) | Git/Gitea/GitHub/工具依据及清单修正，S01–S20 | A/D |
| [系统架构](architecture/system.md) | 组件、数据流、网络、隔离及故障行为 | B，C/D 协同 |
| [目录设计](architecture/repository-layout.md) | 当前文件与未来扩展边界 | A |
| [选型建议 ADR-0001](decisions/0001-platform-baseline.md) | 推荐方案、备选、成本、待验证条件 | A/B |
| [安全基线 ADR-0002](decisions/0002-code-security-baseline.md) | 安全升 P0、版本能力实验和排期取舍 | A/B/C/D |
| [集成边界](contracts/integration-boundaries.md) | 身份、事件、异步任务、错误和兼容草案 | C，D 协同 |
| [团队分工](governance/team.md) | 四人职责、目录所有权与交接 | A |
| [协作流程](governance/workflow.md) | 分支、PR、评审、模板、远程操作 | A |
| [里程碑](planning/milestones.md) | W1–W4 和交付缓冲；每周退出条件 | A |
| [任务清单](planning/backlog.md) | 可认领任务、依赖、交付物、验收、状态 | 各任务所有者 |
| [执行矩阵](planning/task-execution.md) | 逐任务开发、真实联调、最终验收条件 | A 协调，各角色核对 |
| [AI 开工入口](planning/ai-prompts/README.md) | 按角色选择一个阶段的完整消息 | A |
| [交接模板](planning/ai-prompts/handoff-template.md)、[JSON Schema](planning/ai-prompts/handoff.schema.json) | PROGRESS/BLOCKED/handoff.json 字段和状态约束 | A 协调，各任务 AI 填写 |
| [T-A01 进度](planning/ai-handoffs/T-A01/PROGRESS.md)、[阻塞](planning/ai-handoffs/T-A01/BLOCKED.md)、[交接](planning/ai-handoffs/T-A01/handoff.json) | 本次入口复核产物，已由负责人确认 Done（非 B/C/D 独立评审） | A；B/C/D 参与评审 |
| [T-A01 静态检查](acceptance/evidence/T-A01/2026-11-01-static-checks.md) | 可复跑命令、实际结果和未运行项 | A 供证，非作者复核 |
| [本地初始化计划](plans/2026-10-29-foundation.md) | 本次范围、只读调查、文件清单、检查计划 | A |
| [新成员指南](onboarding/development.md) | 本周文档环境和后续开发准备 | B |
| [验收标准](acceptance/criteria.md) | 文档门禁、后续真实集成/隔离/恢复验收 | A/D |
| [安全专项验收](acceptance/security-cases.md) | 43 个接收/门禁/隔离/供应链/平台/处置场景，当前未运行 | D，B/C 执行各自领域 |
| [证据模板](acceptance/evidence-template.md) | 记录命令、版本、身份、结果和限制 | D |
| [环境与文档复核](acceptance/environment-review-2026-10-31.md) | 2026-10-31 工具排查的历史快照 | A/B，D 核验证据 |
| [协作复核记录](acceptance/collaboration-review-2026-11-01.md) | 提示词/前置/交接的历史检查及 PR 快照 | A |
| [首次初始化报告](acceptance/foundation-report.md) | 首次检查的历史快照，保留当时统计和未运行项，不作为当前状态 | A |

## 文档与事实的规则

- `research/` 是上游能力调查；`decisions/` 是选型状态；`planning/` 是计划；`acceptance/` 是实测证据。不要将这四类状态互相替代。
- 修改功能条目保留稳定 ID，新增条目另编号；拆分时注明前身。任务完成关联矩阵 ID 和验收证据。
- 架构决策用 `0002-<topic>.md` 等递增 ADR 记录；写明提议/已确认/废弃、日期、负责人和替代关系。
- 当前协作仓库是 `herspacefly/LuoJiaKaiYuan`；旧 Windows 工作副本不属于本次操作对象，未从其历史实现恢复业务源码。
