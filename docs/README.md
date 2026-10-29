# 文档索引

阅读顺序：项目入口 → 开发指南 → 分工 → 任务 → 验收。所有状态以当次实测和证据为准。

| 文档 | 内容 | 维护角色 |
| --- | --- | --- |
| [功能矩阵](research/github-feature-matrix.md) | 长期 GitHub 对标、差距、优先级、逐项验收 | A，B/C/D 核对各自领域 |
| [官方来源](research/sources.md) | 调研日期、版本、资料链接与证据限制 | A |
| [系统架构](architecture/system.md) | 组件、数据流、网络、隔离及故障行为 | B，C/D 协同 |
| [目录设计](architecture/repository-layout.md) | 当前文件与未来扩展边界 | A |
| [选型建议 ADR-0001](decisions/0001-platform-baseline.md) | 推荐方案、备选、成本、待验证条件 | A/B |
| [集成边界](contracts/integration-boundaries.md) | 身份、事件、异步任务、错误和兼容草案 | C，D 协同 |
| [团队分工](governance/team.md) | 四人职责、目录所有权与交接 | A |
| [协作流程](governance/workflow.md) | 分支、PR、评审、模板、远程操作 | A |
| [里程碑](planning/milestones.md) | W1–W4 和交付缓冲；每周退出条件 | A |
| [任务清单](planning/backlog.md) | 可认领任务、依赖、交付物、验收、状态 | 各任务所有者 |
| [本地初始化计划](plans/2026-10-29-foundation.md) | 本次范围、只读调查、文件清单、检查计划 | A |
| [新成员指南](onboarding/development.md) | 本周文档环境和后续开发准备 | B |
| [验收标准](acceptance/criteria.md) | 文档门禁、后续真实集成/隔离/恢复验收 | A/D |
| [证据模板](acceptance/evidence-template.md) | 记录命令、版本、身份、结果和限制 | D |
| [本次报告](acceptance/foundation-report.md) | 本次实际检查，明确未运行的业务检查 | A |

## 文档与事实的规则

- `research/` 是上游能力调查；`decisions/` 是选型状态；`planning/` 是计划；`acceptance/` 是实测证据。不要将这四类状态互相替代。
- 修改功能条目保留稳定 ID，新增条目另编号；拆分时注明前身。任务完成关联矩阵 ID 和验收证据。
- 架构决策用 `0002-<topic>.md` 等递增 ADR 记录；写明提议/已确认/废弃、日期、负责人和替代关系。
- 本次没有借用或修改 `LuoJiaKaiYuan` 仓库文件，也未从旧提交恢复业务源码。
