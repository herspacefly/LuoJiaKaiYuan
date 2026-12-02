# 文档索引

PR35/PR37 合入后的历史清理记录见[最终清理记录](governance/audits/2026-11-18-final-cleanup.md)。

阅读顺序：[项目入口](../README.md) → [项目规则](../AGENTS.md) → [开发指南](onboarding/development.md) → [分工](governance/team.md) → [任务](planning/backlog.md) → [验收](acceptance/criteria.md)。当前完成范围、任务数量和运行入口统一见[项目当前事实](../README.md#范围与当前事实)及各任务交接，避免在索引复制易过期的统计。

2026-11-18 的远端 PR/分支、现役服务器、已结项任务遗留问题和清理清单及执行回执见[仓库审计](governance/audits/2026-11-18-repository-cleanup.md)。

负责人带读与任务布置：[成员带读与任务布置指南](governance/member-onboarding-guide.md)。 成员执行入口：[37 项 AI 提示词与附件](planning/ai-prompts/README.md)（按 A/B/C/D 和阶段组织），开工按[开发/联调/验收矩阵](planning/task-execution.md)，交接按[固定模板](planning/ai-prompts/handoff-template.md)。

| 文档 | 内容 | 维护角色 |
| --- | --- | --- |
| [T-A08 单服务器演示交接包](releases/single-server-demo/README.md) | 精确源码/配置、受审样例、复现及维护；D07 已取消；核心实例启动、重启及 HTTPS 健康曾实测；完整复现及独立评审未运行，AC-RELEASE 未通过 · [三份交接](planning/ai-handoffs/T-A08/handoff.json) | A |
| [功能矩阵](research/github-feature-matrix.md) | 长期 GitHub 对标、差距、优先级、逐项验收 | A，B/C/D 核对各自领域 |
| [官方来源](research/sources.md) | 调研日期、版本、资料链接与证据限制 | A |
| [代码安全方案](security/code-security-plan.md) | 24 项逐项覆盖、推送/合并强度、攻击绕过与处置边界 | A/D，B/C 协同 |
| [安全专项来源](research/security-sources.md) | Git/Gitea/GitHub/工具依据及清单修正，S01–S20 | A/D |
| [系统架构](architecture/system.md) | 组件、数据流、网络、隔离及故障行为 | B，C/D 协同 |
| [目录设计](architecture/repository-layout.md) | 当前文件与未来扩展边界 | A |
| [选型建议 ADR-0001](decisions/0001-platform-baseline.md) | 推荐方案、备选、成本、待验证条件 | A/B |
| [安全基线 ADR-0002](decisions/0002-code-security-baseline.md) | 安全升 P0、版本能力实验和排期取舍 | A/B/C/D |
| [集成边界](contracts/integration-boundaries.md) | 身份、事件、异步任务、错误和兼容草案；C01 W1 文档 Done，OpenAPI/Schema 仍待正式冻结 | C，D 协同 |
| [团队分工](governance/team.md) | 四人职责、目录所有权与交接 | A |
| [协作流程](governance/workflow.md) | 分支、PR、评审、模板、远程操作 | A |
| [服务器访问约定](governance/server-access.md) | 已购 ECS 的 Workbench 优先入口、CLI 用法与 SSH 备用方式；连通性另验 | A 记录用户约定 |
| [里程碑](planning/milestones.md) | W1–W4 和交付缓冲；每周退出条件 | A |
| [LFS 大文件实施方法与进展表](planning/lfs-implementation-plan.md) | 原生 LFS、网页 Office 上传、预览/编辑薄服务、测试部署与人工验收入口；测试环境已联调，最终结论见进展表 | A 协调，B/C/D 对接 |
| [新用户视觉引导与帮助文档开发计划](planning/new-user-onboarding-plan.md) | 首次登录熟悉程度选择、分步高亮、帮助入口、零基础文档、测试与人工验收流程；当前仅完成计划 | 待认领，界面与文档协同 |
| [零基础用户入门](guides/beginner-guide.md) | 不要求 Git 或命令行基础，讲解注册、建库、上传、预览/编辑、版本历史和求助方式 | 界面与文档协同 |
| [任务清单](planning/backlog.md) | 可认领任务、依赖、交付物、验收、状态 | 各任务所有者 |
| [C06 当前回归与评审](acceptance/evidence/T-C06/README.md) | 原 PR #38 源码修复、334项本地及原生 API/OAuth/举报回归、版本接续与交接 | C；后续回归参考 |
| [D09 当前结果与范围](acceptance/evidence/T-D09/README.md)、[接续入口](acceptance/evidence/T-D09/CONTINUE.md) | PR #41 已通过非作者独立评审并合并；实际结果与历史失败分别保留 | D；A核对验收 |
| [执行矩阵](planning/task-execution.md) | 逐任务开发、真实联调、最终验收条件 | A 协调，各角色核对 |
| [AI 开工入口](planning/ai-prompts/README.md) | 按角色选择一个阶段的完整消息 | A |
| [交接模板](planning/ai-prompts/handoff-template.md)、[JSON Schema](planning/ai-prompts/handoff.schema.json) | PROGRESS/BLOCKED/handoff.json 字段和状态约束 | A 协调，各任务 AI 填写 |
| [W1 已完成交接](planning/ai-handoffs/) | T-A01 直推默认分支；T-A02、T-A04、T-A10 的 PR #2–#4 已于 2026-11-01 合入；T-B01 的 PR #5 已于 2026-11-06 合入；T-C01 的 PR #6 已于 2026-11-07 合入，W1 文档交付经用户确认 Done；T-D01 的 PR #7 已于 2026-11-07 合入，用户确认 W1 Done（见其确认记录）。T-A03 W1候选文档已于2026-11-08获负责人接受并合入PR #9（318c3cc），见[A03结项与整理](acceptance/evidence/T-A03/closeout.md)。完成范围及后续未运行项以各交接和负责人确认记录为准，合并不等于平台、UI 或安全验收。 | 各任务所有者 |
| [T-A06 核心与 CI 受限演示](acceptance/evidence/T-A06/README.md) | 六项正式前置、核心/权限/API真实分项、固定CI六场景及两准入反例；最终结论以验收索引与独立复核为准；扫描/AI未接演示链路、完整可信合并未通过 · [交接](planning/ai-handoffs/T-A06/handoff.json) | A供证与汇总，非作者独立技术复核 |
| [T-A07 M3 退出评审](acceptance/evidence/T-A07/README.md) | 单服务器固定受审无害演示阶段通过；当前源完整实测、原生305项、历史失败和独立AI审查，P1未选 · [交接](planning/ai-handoffs/T-A07/handoff.json) | A供证与结论，非作者独立AI技术审查 |
| [T-C04 持久任务与安全事件](https://github.com/herspacefly/LuoJiaKaiYuan/blob/57dc102a2841fb3c7848dfb32bbefab601cca1f3/docs/acceptance/evidence/T-C04/README.md) | PR #25已合并，固定受审单机范围的原生事件、持久化/ACL和真实worker结果；不签发合并许可 · [已合并交接](https://github.com/herspacefly/LuoJiaKaiYuan/blob/57dc102a2841fb3c7848dfb32bbefab601cca1f3/docs/planning/ai-handoffs/T-C04/handoff.json) | C既有交付；A仅同步入口，不代验 |
| [T-C09 举报与受控处置](acceptance/evidence/T-C09/README.md) | PR #31 已合并；源码审查修复、243 项本地检查、136 项一次性真实检查；Workbench 输出故障已核实未影响验证完成，现役未启用 · [交接](planning/ai-handoffs/T-C09/handoff.json) | C供证，按用户专项授权结项；独立人类签署未取得 |
| [T-B05 Actions 与受审工作流](acceptance/evidence/T-B05/README.md) | 官方Runner、固定提交准入、原生日志/状态与每作业销毁；[操作手册](../infra/runner/actions.md)，完整AC-CI另验 | B供证，D/C接续 |
| [T-A01 静态检查](acceptance/evidence/T-A01/2026-11-01-static-checks.md) | 可复跑命令、实际结果和未运行项 | A 供证，非作者复核 |
| [T-B01 设计与静态证据](acceptance/evidence/T-B01/README.md) | 精确候选、平台/执行区预算、存储/隔离/恢复、Schema/示例、全入口实验设计及 Docker 只读复查 | B 供证，后续核心决策/真实实验另验 |
| [T-D01 设计与静态证据](acceptance/evidence/T-D01/README.md) | 工具/规则/生态/情报、商业API数据范围、Schema/无害样例设计；[W1 评审确认](acceptance/evidence/T-D01/user-confirmation.md)，后续运行另验 | D供证，A/B/C收敛后续领域决定 |
| [T-D04 CI 身份与销毁](acceptance/evidence/T-D04/README.md) | 279项Runner/101项D04本地检查、完整固定作业/身份/网络/限额/恢复及清理；[当前交接](planning/ai-handoffs/T-D04/handoff.json)，负责人专项委托受限结项，独立人类签署未取得 | D供证，B/C/A按真实边界接续 |
| [T-D08 密钥历史扫描](acceptance/evidence/T-D08/README.md) | PR #21已合并；固定D03样例、受限容器内真实Gitleaks、脱敏报告与生命周期；[服务接口](../services/scanner/README.md)、[运行手册](../infra/scanner/README.md)、[知识收尾](acceptance/evidence/T-D08/closeout.md)；未接B08/C08正式门禁 | D供证，A协调后续接续 |
| [初始化计划（历史）](history/2026-10-29-foundation.md) | 已被后续事实替代的首次范围、调查与检查计划 | A |
| [新成员指南](onboarding/development.md) | 本周文档环境和后续开发准备 | B |
| [验收标准](acceptance/criteria.md) | 文档门禁、后续真实集成/隔离/恢复验收 | A/D |
| [安全专项验收](acceptance/security-cases.md) | 43 个接收/门禁/隔离/供应链/平台/处置场景，具体运行范围以各任务证据为准 | D，B/C 执行各自领域 |
| [证据模板](acceptance/evidence-template.md) | 记录命令、版本、身份、结果和限制 | D |
| [环境与文档复核](acceptance/environment-review-2026-10-31.md) | 2026-10-31 工具排查的历史快照 | A/B，D 核验证据 |
| [协作复核记录](acceptance/collaboration-review-2026-11-01.md) | 提示词/前置/交接的历史检查及 PR 快照 | A |
| [首次初始化报告](acceptance/foundation-report.md) | 首次检查的历史快照，保留当时统计和未运行项，不作为当前状态 | A |

## 文档与事实的规则

- `research/` 是上游能力调查；`decisions/` 是选型状态；`planning/` 是计划；`acceptance/` 是实测证据。不要将这四类状态互相替代。
- 修改功能条目保留稳定 ID，新增条目另编号；拆分时注明前身。任务完成关联矩阵 ID 和验收证据。
- 架构决策用 `0002-<topic>.md` 等递增 ADR 记录；写明提议/已确认/废弃、日期、负责人和替代关系。
- 当前协作仓库是 `herspacefly/LuoJiaKaiYuan`；每位成员使用独立工作副本；操作前核对 origin 的 fetch/push 指向该仓库。
