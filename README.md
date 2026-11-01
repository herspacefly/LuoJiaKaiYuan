# 珞珈开源

面向武汉大学师生的自托管代码协作平台。完整产品目标是全面复刻 GitHub 的功能，优先复用成熟组件，按可部署、可验证、可维护的阶段逐步交付。GitHub Copilot 对应能力由商业大模型 API 分阶段承接；安全防护贯穿全部阶段。

**当前阶段：项目基础文档已在本地建立，尚无应用源码、运行服务或业务验收结果。** 本周只做目录、调研、规范、任务和验收设计。后续实施以任务认领和架构决策为入口。

## 新成员从这里开始

1. 阅读 [项目规则](AGENTS.md) 和 [开发环境指南](docs/onboarding/development.md)，完成本周的文档工作环境。
2. 在 [四人分工](docs/governance/team.md) 中认领 B/C/D 角色并填写姓名、平台账号；A 为项目负责人。
3. 从 [任务清单](docs/planning/backlog.md) 选择本角色第一个无阻塞任务。W1 全部为文档任务，W2 起的开发任务是后续计划。
4. 按 [协作规范](CONTRIBUTING.md) 建分支，用 Issue/PR 模板提交可审查结果。
5. 按 [验收标准](docs/acceptance/criteria.md) 记录证据；“有官方功能”不等于“本项目已运行通过”。

负责人开会可直接使用[成员带读讲稿](docs/governance/2026-11-01-member-briefing.md)。 成员实际开工先看[AI 任务入口](docs/planning/ai-prompts/README.md)，再从任务行末复制本阶段提示词。

## 文档入口

| 需要了解 | 入口 |
| --- | --- |
| 完整文档导航 | [文档索引](docs/README.md) |
| GitHub 功能及 Gitea 差距 | [功能矩阵](docs/research/github-feature-matrix.md)、[官方来源](docs/research/sources.md) |
| 24 项代码检查与防攻击 | [安全方案](docs/security/code-security-plan.md)、[43 个专项验收场景](docs/acceptance/security-cases.md)、[安全资料](docs/research/security-sources.md) |
| 系统关系、信任边界 | [系统架构图](docs/architecture/system.md)、[选型建议](docs/decisions/0001-platform-baseline.md) |
| 文件放哪里、谁负责 | [目录设计](docs/architecture/repository-layout.md)、[目录所有权](docs/governance/team.md) |
| 先做什么、何时交付 | [里程碑](docs/planning/milestones.md)、[任务清单](docs/planning/backlog.md) |
| 服务如何对接 | [集成边界草案](docs/contracts/integration-boundaries.md) |
| 首次初始化的检查记录 | [基础初始化报告（历史快照）](docs/acceptance/foundation-report.md) |

## 范围与当前事实

- 当前工作副本：`/home/zhang/hermes-workspace/Luojia_open_source`（WSL）；原 Windows 路径仅作历史记录，不自动同步。项目名称为“珞珈开源”。
- 团队协作仓库为 [herspacefly/LuoJiaKaiYuan](https://github.com/herspacefly/LuoJiaKaiYuan)，与当前 `origin` 一致；当前默认/集成分支为 `ZhiXieYunShu(Zhang)`。成员与 AI 可正常推送自己的任务分支并提交 PR，经评审后合入；纯文档检查后自动提交并正常推默认分支，其他改动走 PR；禁止强推或自动合并。当前远端分支未显示保护、规则集受套餐限制，不能将流程约定当作硬门禁，详见[协作流程](docs/governance/workflow.md)。
- 建议基线为 Gitea + PostgreSQL + 独立集成/AI/扫描服务 + 隔离 Runner + 反向代理；**属于建议架构，未部署、未冻结版本**。
- 本轮没有 `compose.yaml`、应用安装入口或业务测试命令。不要把未来目录说明当作可启动应用。
- 2026-10-31 环境复核：WSL2/Go/Node/Git 命令可调用；Docker 初查报 I/O 错误且后端停止，同轮复查 CLI/Compose/Engine 已可达（非本次启动），容器运行仍未验证。排查与复查步骤见[开发指南](docs/onboarding/development.md)，本次未启动服务。
- 30 天优先交付核心协作与 P0 安全基线：接收前保护、基础 secret/SAST/SCA、可信合并、隔离和举报处置；AI（商业大模型 API）和自动更新 PR 为后置增强。版本能力或工时受阻则如实延期，不降低门禁；全面复刻 GitHub 是完整产品目标，不以本阶段基线替代全部目标。
- 许可协议尚待负责人选择；本次不擅自添加开源许可证或继承历史实现的许可结论。
