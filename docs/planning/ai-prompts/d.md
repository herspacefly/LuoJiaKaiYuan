# D：安全扫描、质量与商业模型 AI 任务提示词

先读[使用说明](README.md)和[三类前置矩阵](../task-execution.md)。每个代码块是一条完整任务消息，不要把全文件发给 AI。先看该阶段的前置与交接资料，再复制一个代码块到仓库 AI 会话。原提示词编制于 2026-11-01；2026-11-12 按负责人最新指令收敛为单服务器演示版本。先看[当前共同目标](README.md#本轮共同目标单服务器演示版本)，已完成卡只作复核；任务技术依赖保留，按本轮范围验收，不以范围外部署为前置。

**本轮职责与接续：** D01/D02/D03/D04/D05/D08 已完成各自明示范围；先读对应交接，核对 D09/D07 的真实前置后接续回归审计。D06/D10 仍按 P1 条件选择，不能把模型建议当安全门禁。

## 阶段导航

- [T-D01 AI/扫描与质量设计](#t-d01)
- [T-D03 安全样例和测试环境（P0）](#t-d03)
- [T-D02 权限回归（P0）](#t-d02)
- [T-D08 推送密钥/历史扫描适配（P0）](#t-d08)
- [T-D04 CI 权限/销毁回归（P0）](#t-d04)
- [T-D05 SAST/SCA/依赖审查（P0）](#t-d05)
- [T-D09 安全绕过专项回归（P0）](#t-d09)
- [T-D07 验收与证据审计（P0）](#t-d07)
- [T-D06 AI 评审最小适配（P1）](#t-d06)
- [T-D10 自动依赖更新 PR（P1）](#t-d10)

## T-D01

**当前状态：** 2026-11-07 用户确认本任务 W1 评审通过，标为 Done；PR #7 已合入。先读[交接](../ai-handoffs/T-D01/handoff.json)及[确认](../../acceptance/evidence/T-D01/user-confirmation.md)，以下消息保留作任务定义/复核入口，不重新实施已完成设计；运行验收另按后续任务。 2026-11-12 负责人再次确认本任务已完成，适用范围不扩大。

**任务：** AI/扫描与质量设计。

**可先开发：** 无。

**真实联调前置：** 无。

**最终验收前置：** 无。

**等待期间先交付：** 先核对工具、语言/生态、规则情报和无害样例设计；把待 B 资源验证的预算列为假设。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [services/scanner/README.md](../../../services/scanner/README.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [services/ai/README.md](../../../services/ai/README.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序索引（未来约定路径）：** `无前序运行附件`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D01。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
把高安全要求落成工具、支持范围、规则情报和正负样例设计。 本任务是 W1 文档/设计，只完成草稿、Schema/示例和静态检查；不安装运行依赖、不启服务或调用模型。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/decisions/0001-platform-baseline.md；docs/contracts/integration-boundaries.md；services/ai/README.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：D 的扫描/AI 服务说明与安全验收草案；docs/security/、contracts、ADR 的共同章节先交 B/C/A 评审稿。 以及 docs/planning/ai-handoffs/T-D01/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D01/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
任务状态：2026-11-12 负责人已确认 T-D01 完成，仅限原 W1 文档、Schema/示例与静态检查范围。本卡保留历史定义，默认只核对已有交接并交接下一任务；没有新的复核/修复指令时不重复实施，也不补造旧审批或解锁后续验收。
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无。
联调前置：无。
验收前置：无；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：无前序运行附件。前序应提供：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先核对工具、语言/生态、规则情报和无害样例设计；把待 B 资源验证的预算列为假设。
核验 Gitleaks/Semgrep CE/OSV 类工具及恶意包情报的版本/许可/规则/生态/新鲜度与限额，设计固定 SHA 无害正负样例、缺覆盖/故障/绕过。另给商业模型 API 供应商、外发范围、成本/提示注入策略；P0 优先。
每种能力有证据来源、明确边界和真实后续验收方法；三类检查不互相冒充。W1 只设计，不安装运行扫描器、不调用模型、不编造实验结果。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D03

**当前状态：** 2026-11-09 本任务输入准备与本地验证已完成，审查P2已修复；用户专项授权结项，PR #13已合入（fe9aba6）并完成D03分支清理。版本 `d03-fixtures-v1.1`，89样例，31项本地回归；先读[交接](../ai-handoffs/T-D03/handoff.json)和[授权范围](../../acceptance/evidence/T-D03/user-confirmation.md)。以下保留任务定义/复核入口，不重复实施；真实扫描/平台/CI/动态探针仍NOT_RUN，按后续任务及B04门禁执行。 2026-11-12 负责人再次确认本任务已完成，适用范围不扩大。

**任务：** 安全样例和测试环境（P0）。

**可先开发：** T-A05、T-D01。

**真实联调前置：** T-D01。

**最终验收前置：** T-D01；仅项目自建无害样例。

**等待期间先交付：** 先生成项目自建无害 fixtures、固定 SHA/摘要和预期清单；不需等待完整平台，不执行样例仓库代码或真实扫描。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [services/scanner/README.md](../../../services/scanner/README.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** D01 已评审工具/支持/规则和无害样例设计；真正执行扫描另需 B04 通过。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D03。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
给接收、扫描和可信合并实验准备安全可重现的输入，避免临时找恶意仓库。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：tests/fixtures/ 或同类自建无害样例目录、样例生成/说明与清单。 以及 docs/planning/ai-handoffs/T-D03/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D03/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
任务状态：2026-11-12 负责人已确认 T-D03 完成，仅限自建安全样例输入准备与本地验证范围。本卡保留历史定义，默认只核对已有交接并交接下一任务；没有新的复核/修复指令时不重复实施，也不补造旧审批或解锁后续验收。
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-D01。
联调前置：T-D01。
验收前置：T-D01；仅项目自建无害样例；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）。前序应提供：D01 已评审工具/支持/规则和无害样例设计；真正执行扫描另需 B04 通过。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先生成项目自建无害 fixtures、固定 SHA/摘要和预期清单；不需等待完整平台，不执行样例仓库代码或真实扫描。
实现人造密钥、中间提交后删除、跨 ref/tag、多 ref、大小边界、SAST 修复对、固定依赖/情报替身、伪报告和安全路径探针样例，记录生成方式、固定 SHA/摘要与逐例预期。不下载真实恶意包。
生成器在临时仓库可重复、预期可核对且不包含真实凭据；不执行样例安装/构建钩子；含执行性探针只在隔离区运行。替身情报明确标注，供 C07/B08/D08/D05 复用。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D02

**任务：** 权限回归（P0）。

**可先开发：** T-A05、T-C01。

**真实联调前置：** T-B03、T-C02。

**最终验收前置：** T-B03、T-C02。结论限于本轮单服务器受限演示。

**等待期间先交付：** 复用已完成 B03/C02 的实例和角色流程，先完成五角色回归与无害临时数据；账号和接口可用后真实执行。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [services/scanner/README.md](../../../services/scanner/README.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** B03 核心平台、C02 API 探针与账号注入方法、实际 URL/版本/角色权限。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D02。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
用独立角色回归验证平台权限，防止只测管理员正常流程。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：tests/integration/ 的权限回归、tests/fixtures/、本任务证据；发现平台/服务 bug 先给 B/C 精确复现与可应用补丁。 以及 docs/planning/ai-handoffs/T-D02/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D02/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-C01。
联调前置：T-B03、T-C02。
验收前置：T-B03、T-C02；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）。前序应提供：B03 核心平台、C02 API 探针与账号注入方法、实际 URL/版本/角色权限。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
复用已完成 B03/C02 的实例和角色流程，先完成五角色回归与无害临时数据；账号和接口可用后真实执行。
覆盖匿名/非成员/只读/写/管理五类 Web/Git HTTP/SSH/API 的公开/私有仓库、撤权、Token 撤销与上游不可达，记录正反请求和数据归属。
核心 ACL 按本轮真实实例给分项结论，不把其成功当作 CI 执行隔离；将 C03/C06/D09 的扩展会话和报告权限交接为相应技术依赖，不重建 B/C 平台。
发现问题给具体角色/请求/返回与文件线索，按目录授权由 B/C AI 修复并回归；不泄漏越权内容或用户私库存在性。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D08

**任务：** 推送密钥/历史扫描适配（P0）。

**可先开发：** T-A05、T-D01、T-C01。

**真实联调前置：** T-D03、T-B04、T-C07。

**最终验收前置：** T-D03、T-B04、T-C07。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先完成固定 secret profile、历史范围/对象协议/脱敏与合成输入测试；本轮受审样例的真实扫描等 D03/B04/C07。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [services/scanner/README.md](../../../services/scanner/README.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [docs/research/github-feature-matrix.md](../../research/github-feature-matrix.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** D03 fixture/预期，B04 受限只读执行环境，C07 接收对象/故障协议，固定规则与历史扫描范围。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D08。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
把推送与历史密钥检查做成受控适配，避免中间提交或仓库 ignore 绕过。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/research/github-feature-matrix.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/scanner/、服务内测试、D 的 tests/ 相关扫描回归；infra/scanner/ 与 B 联动先交配置方案。 以及 docs/planning/ai-handoffs/T-D08/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D08/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-D01、T-C01。
联调前置：T-D03、T-B04、T-C07。
验收前置：T-D03、T-B04、T-C07；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）。前序应提供：D03 fixture/预期，B04 受限只读执行环境，C07 接收对象/故障协议，固定规则与历史扫描范围。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先完成固定 secret profile、历史范围/对象协议/脱敏与合成输入测试；本轮受审样例的真实扫描等 D03/B04/C07。
实现固定 Gitleaks profile、规则摘要和只读对象/快照协议，覆盖中间提交、新 ref/tag、跨 ref 新历史、首扫/增量/规则重扫，仓库 ignore/baseline 不得降低平台策略。
仅在 B04 验证的专用受限扫描容器处理 D03 自建无害固定 fixture；解析历史不安装依赖、不执行 hook/仓库测试，未知上传内容不进入共机执行区。与 B/C 对齐最小输入、资源预算、错误/超时/覆盖和脱敏报告。
正负样例、缺规则、故障/超时/超限、多提交/多 ref 与规则更新可执行回归，记录 AC-PUSH/SCAN/ISO 的本轮分项；secret/SAST/SCA/恶意包与 AI 各自独立，最终工作树零发现不等于全历史清洁。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D04

**任务：** CI 权限/销毁回归（P0）。

**当前状态：** 2026-11-16已按[负责人专项委托](../../acceptance/evidence/T-D04/user-authorization.md)完成本轮固定无害单机范围；[真实结果与修复](../../acceptance/evidence/T-D04/README.md)、[交接](../ai-handoffs/T-D04/handoff.json)。下方保留原任务卡供复核，不重新开工；独立人类签署未取得，不冒称完整CI/隔离或生产通过。

**可先开发：** T-A05、T-D01。

**真实联调前置：** T-B05；完整作业回归等 B05，B04 基础复核可先行，不形成循环等待。

**最终验收前置：** T-B05。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先复核 B04 共机固定基础探针并准备容器 CI 权限/销毁回归；基础复核可先于 B05，完整作业回归仍等 B05。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [services/scanner/README.md](../../../services/scanner/README.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** B04 共机基础探针/网络/限额/准入与待复核记录，B05 实际 Runner/受审固定 workflow、身份/生命周期接口和配置摘要。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D04。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
证明单机演示 CI 的身份、容器边界、限额和销毁按受限范围真实生效。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/architecture/system.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：tests/integration/ 的隔离/CI 回归、受审探针及脱敏证据；Runner 配置修复向 B 交接可应用补丁。 以及 docs/planning/ai-handoffs/T-D04/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D04/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-D01。
联调前置：T-B05；完整作业回归按此条件，B04 固定基础探针复核先行。
验收前置：T-B05；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）。前序应提供：B04 共机基础探针/网络/限额/准入与待复核记录，B05 实际 Runner/受审固定 workflow、身份/生命周期接口和配置摘要。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先复核 B04 共机固定基础探针并准备容器 CI 权限/销毁回归；基础复核可先于 B05，完整作业回归仍等 B05。
记录 B04 固定基础探针、策略/源码/配置摘要的技术复核与真实独立决定；作者不能自批，未得人的意见保持 pending，不以完整 D04 尚未开始为由阻塞基础复核。
对 B05 已审无害样例验证仓库/精确 SHA/工作流准入、未知与 fork 拒绝、job Token 的跨库/status/refs/设置权限、注册凭据不可读、DB/管理网/元数据/非必要网络/宿主 socket 和平台卷拒绝。
验证每作业新容器/工作区、CPU/内存/PID/磁盘/时长/并发、取消/超时子进程、Runner/控制器重启和启动失败后的回收；清理失败暂停新作业，第二容器看不到前次标记，缓存工件不跨身份泄漏。
用配置与动态输出印证 SC-28–33、AC-ISO/ACT-02 本轮分项，不只看 YAML permissions 或进程退出。故障注入只针对受控执行组件，有界资源探针保护平台余量；宿主故障用替身，不执行恶意 payload、逃逸或整机破坏测试，这些不属于当前待办。
测试代码、真实作业正反例和独立复核齐备即可按本轮范围结项，给 B/C/A 清理和身份问题的准确回归证据，不要求额外执行节点。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D05

**当前状态：** 2026-11-17按[本轮专项授权与源码审查](../../acceptance/evidence/T-D05/review.md)完成固定受审无害单服务器范围，原PR #30；[交接](../ai-handoffs/T-D05/handoff.json)及[真实证据](../../acceptance/evidence/T-D05/README.md)。下方保留原任务卡供复核，不重新开工；C08正式合并门禁仍另验。

**任务：** SAST/SCA/依赖审查（P0）。

**可先开发：** T-A05、T-D01、T-C01。

**真实联调前置：** T-D03、T-B04、T-C04。

**最终验收前置：** T-D03、T-B04、T-C04。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先实现支持锁文件/依赖解析、归一化、情报时效和合成输入测试；真实受审样例扫描等 D03/B04/C04。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [services/scanner/README.md](../../../services/scanner/README.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** D03 固定无害样例，B04 受限扫描容器/出口/限额/清理接口，C04 任务和报告契约，工具/规则/漏洞/恶意包情报快照。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D05。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
分别交付可追溯的 SAST、SCA 与依赖审查，让严重风险真实阻断。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/decisions/0001-platform-baseline.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/scanner/、服务内/共享 tests/ 扫描回归、覆盖/情报说明；infra/scanner/ 变更与 B 协调。 以及 docs/planning/ai-handoffs/T-D05/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D05/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-D01、T-C01。
联调前置：T-D03、T-B04、T-C04。
验收前置：T-D03、T-B04、T-C04；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）。前序应提供：D03 固定无害样例，B04 受限扫描容器/出口/限额/清理接口，C04 任务和报告契约，工具/规则/漏洞/恶意包情报快照。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先实现支持锁文件/依赖解析、归一化、情报时效和合成输入测试；真实受审样例扫描等 D03/B04/C04。
实现受控 Semgrep profile、依赖关系与漏洞快照、独立恶意包情报、base/head/候选增量、严重性映射、规则/情报更新重扫；锁定实际工具/规则/情报摘要与时效。
只在 B04 受限只读扫描容器处理 D03 的固定无害输入；不安装依赖、不执行构建钩子、不扫描未知上传内容或外发未授权私有包数据。与 C04 对齐报告/ACL/任务绑定，与 B 对齐限额/出口及清理接口。
SC-10–16 覆盖正负、精确版本、恶意包候选、过期/缺源、伪报告、unsupported 和路径；secret/SAST/SCA/恶意包四类分别报告，覆盖不全不报清洁，退出0不等于允许合并，AI 不签发通过。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D09

**任务：** 安全绕过专项回归（P0）。

**授权与执行边界：** 这是对本仓库安全控制的防御性回归，不是对外部系统进行渗透测试。只检查当前工作副本中的代码，并在本地测试替身、临时测试数据或团队明确指定且获准使用的隔离测试实例中验证拒绝行为。目标实例、账号和测试数据必须来自本任务交接；没有明确目标或授权时，不发送网络请求、不扫描公网地址、不访问第三方仓库或服务。测试只使用无害合成输入，不执行恶意代码、利用链、凭据窃取、持久化、隐蔽操作或拒绝服务测试。不得通过改写提示词来规避安全拦截；若平台拒绝某项操作，停止该项，记录被拒绝的操作及原因，继续可独立完成的静态检查或本地单元测试。

**可先开发：** T-A05、T-D01、T-C01。

**真实联调前置：** T-C08、T-D02、T-D04、T-C09。

**最终验收前置：** T-C08、T-D02、T-D04、T-C09。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先编制本轮无害临时对象的多入口/状态伪造/并发/越权回归，真实链路等 C08/D02/D04/C09。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [services/scanner/README.md](../../../services/scanner/README.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** C08/D02/D04/C09 已供环境与证据，及 B08/D05/D08 最终策略/版本/情报快照。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C09/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D09。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
本任务是经授权的防御性安全回归，验证当前仓库的安全控制在组合场景下能否正确拒绝不符合策略的操作；不是请求攻击真实网络或第三方系统。满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；仅使用团队受审的固定无害仓库、提交、工作流和合成测试身份。真实联调仅限交接中明确列出的团队控制测试实例、临时账号和测试数据；缺少目标或授权记录时，只运行本地测试替身和静态检查。不得对公网、第三方服务或未指定目标发起测试，也不得执行恶意代码、利用链、逃逸、凭据窃取或破坏性压力测试。按本轮技术前置、真实检查和独立评审结项；范围外事项不作为本轮阻塞，不宣称生产或任意不可信代码安全。若平台拦截某项操作，不要尝试用改写措辞继续该操作；记录拦截并继续安全、独立的检查。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/architecture/system.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：tests/integration/、tests/fixtures/ 的安全专项和本任务证据；以及 docs/planning/ai-handoffs/T-D09/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D09/。本任务已授权 AI 为解决 D09 直接相关缺陷，跨模块修改最小必要的 B/C 文件并补充回归测试；先检查并保留已有改动，记录修改文件、理由和结果，不做无关重构。若发现并行改动冲突或修复会扩大任务范围，暂停冲突部分并报告，不覆盖他人工作。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-D01、T-C01。
联调前置：T-C08、T-D02、T-D04、T-C09。
验收前置：T-C08、T-D02、T-D04、T-C09；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C09/handoff.json（或已核实旧交接记录）。前序应提供：C08/D02/D04/C09 已供环境与证据，及 B08/D05/D08 最终策略/版本/情报快照。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先编制本轮临时测试数据的多入口、状态校验、并发一致性和访问控制回归；真实链路等 C08/D02/D04/C09。模拟不符合策略的状态、配置变化和并发请求，仅用于本地测试替身或交接中明确授权的隔离测试实例，验证系统是否拒绝，不尝试绕过真实系统的访问控制。
覆盖本轮启用入口对检查状态、工作流/规则变化、旧 SHA/base/配置、并发重放、权限差异、缓存工件、跨库报告/举报和限制恢复的处理；增加旧执行身份复用、清理失败及未受审输入准入的拒绝验证。测试用例应断言安全控制拒绝不合规输入，不实际删除他人工作流或规则、不重放真实授权、不使用真实管理员权限、不访问其他库或用户数据。
所有测试使用明确的临时角色/测试库及受审无害输入；涉及网络行为时仅在获准的隔离测试环境中使用无数据 canary，并确认不会联系公网或第三方。资源测试有界；不在共机平台执行恶意代码、逃逸或破坏性压力，范围外实验不占用本轮阻塞项。
逐项记录 ref/合并/ACL 的实际拒绝，缺本轮接口条件才记 NOT_RUN/BLOCKED。缺陷给可应用补丁和复现，由对应目录 AI 按授权修复再回归，不删测试或改通过判据。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D07

**任务：** 验收与证据审计（P0）。

**可先开发：** 无（先准备审计映射）。

**真实联调前置：** T-A07、T-B06、T-C06、T-D09。

**最终验收前置：** T-A07、T-B06、T-C06、T-D09。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先维护单机演示任务/功能/用例映射与实际缺口，最终结论等 A07/B06/C06/D09，不增加范围外部署待办。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [services/scanner/README.md](../../../services/scanner/README.md)
- [docs/research/github-feature-matrix.md](../../research/github-feature-matrix.md)
- [docs/planning/milestones.md](../milestones.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** A07/B06/C06/D09 本轮演示实测、源码与配置/规则/情报摘要、角色权限和独立评审，未运行及范围外说明。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D09/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D07。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
给负责人一份可信的交付证据结论，分清真实通过与未验证。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/research/github-feature-matrix.md；docs/planning/milestones.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/acceptance/ 当前任务证据/索引与缺陷清单、D 的必要测试修正；不得降低 criteria/security-cases 的已确认判据。 以及 docs/planning/ai-handoffs/T-D07/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D07/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：无（先准备审计映射）。
联调前置：T-A07、T-B06、T-C06、T-D09。
验收前置：T-A07、T-B06、T-C06、T-D09；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D09/handoff.json（或已核实旧交接记录）。前序应提供：A07/B06/C06/D09 本轮演示实测、源码与配置/规则/情报摘要、角色权限和独立评审，未运行及范围外说明。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先维护单机演示任务/功能/用例映射与实际缺口，最终结论等 A07/B06/C06/D09，不增加范围外部署待办。
审计本轮代码/配置/镜像/规则/情报摘要、输入 SHA、真实/替身检查、角色权限、接收/可信合并、CI 执行/清理与备份恢复，抽样复跑而非转述自评。
确认 B/C/D 的同一演示版本接口和产物一致，报告不含假扫描/AI 调用，关键检查不过期，缺失/失败/覆盖不足不能给通过建议；AI 不替代确定性检查或人的决定。
本轮全部发布必需 P0 实测及独立复核齐备后，给“单服务器受限演示范围”通过建议；交 A 实际支持范围和复现步骤，未运行逐项写明，不扩大到任意用户代码或生产安全。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D06

**任务：** AI 评审最小适配（P1）。

**可先开发：** T-A07、T-C04、T-D01（还需 A 选择 P1）。

**真实联调前置：** T-A07、T-C04、T-D01（另需供应商/费用/发送范围）。

**最终验收前置：** T-A07、T-C04、T-D01；商业模型 API 配置和发送范围确认。结论限于本轮单服务器受限演示。

**等待期间先交付：** A07 演示 P0 通过且负责人选择本 P1 后，先写商业 API 适配、授权数据选择、费用/错误控制和替身测试，真实调用需明确外发条件。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [services/scanner/README.md](../../../services/scanner/README.md)
- [services/ai/README.md](../../../services/ai/README.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** A07 P0 通过且 A 选择 P1、C04/D01 交付，供应商/费用/发送范围已明确；API key 只安全注入。P1 还必须核对 P0 阶段评审与负责人明确选择，不能因日期到达自动开始。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D06。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
用商业模型 API 交付真实 PR 辅助评审，兼顾授权、预算和提示注入防护。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；services/ai/README.md；docs/contracts/integration-boundaries.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/ai/、服务内测试/锁文件/运行与配置模板、D 负责的模型回归；integration/apps 联动先交 C。 以及 docs/planning/ai-handoffs/T-D06/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D06/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A07、T-C04、T-D01（还需 A 选择 P1）。
联调前置：T-A07、T-C04、T-D01（另需供应商/费用/发送范围）。
验收前置：T-A07、T-C04、T-D01；商业模型 API 配置和发送范围确认；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）。前序应提供：A07 P0 通过且 A 选择 P1、C04/D01 交付，供应商/费用/发送范围已明确；API key 只安全注入。P1 还必须核对 P0 阶段评审与负责人明确选择，不能因日期到达自动开始。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
A07 演示 P0 通过且负责人选择本 P1 后，先写商业 API 适配、授权数据选择、费用/错误控制和替身测试，真实调用需明确外发条件。
实现可替换商业 API 适配器，仅发送有权访问的受审 diff/路径，限制大小/Token/费用/超时重试，记录模型/输入 SHA/来源与脱敏安全输出；只读、无命令工具、不签发安全通过。
无供应商配置、超时、配额或授权缺失真实失败，页面显示未接入/失败，不影响 P0 通过判定也不伪造 AI 报告。真实调用必须满足供应商、预算、数据范围和凭据注入授权，服务器共机不扩大数据发送权限。
验证 AC-AI/SC-38–39 的提示注入、跨库、路径排除、撤权与失败，分别记录协议替身和真实调用用量；不实现 IDE 补全或 Agent 执行，模型无发现不放行未知代码。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D10

**任务：** 自动依赖更新 PR（P1）。

**可先开发：** T-A07、T-D05、T-C08（还需 A 选择 P1）。

**真实联调前置：** T-A07、T-D05、T-C08。

**最终验收前置：** T-A07、T-D05、T-C08；A 选择且有剩余工时。结论限于本轮单服务器受限演示。

**等待期间先交付：** A07 演示 P0 通过且负责人选择本 P1 后，先写独立机器人配置、允许仓库和撤权测试，只对授权临时目标开更新 PR。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [services/scanner/README.md](../../../services/scanner/README.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** D05 支持生态/漏洞结果、C08 真实合并门禁；A 选择 P1、剩余工时与限定实例机器人操作授权。P1 还必须核对 P0 阶段评审与负责人明确选择，不能因日期到达自动开始。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C08/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D10。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让依赖更新自动形成可审阅 PR，仍受全部安全门禁约束。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/decisions/0001-platform-baseline.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：D 负责的依赖更新适配/说明与 tests/；平台机器人/定时运维配置交 B，接口权限交 C。 以及 docs/planning/ai-handoffs/T-D10/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D10/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A07、T-D05、T-C08（还需 A 选择 P1）。
联调前置：T-A07、T-D05、T-C08。
验收前置：T-A07、T-D05、T-C08；A 选择且有剩余工时；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C08/handoff.json（或已核实旧交接记录）。前序应提供：D05 支持生态/漏洞结果、C08 真实合并门禁；A 选择 P1、剩余工时与限定实例机器人操作授权。P1 还必须核对 P0 阶段评审与负责人明确选择，不能因日期到达自动开始。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
A07 演示 P0 通过且负责人选择本 P1 后，先写独立机器人配置、允许仓库和撤权测试，只对授权临时目标开更新 PR。
核验 Renovate Gitea 适配并锁定版本/摘要，使用最小权限独立机器人为受审临时演示库创建依赖更新 PR，记录范围、错误、限额和撤销。
更新 PR 仍需精确候选、确定性扫描、审批与最终 ref 门禁，不自动批准/合并，不持平台管理权限；作业准入仍要求受审仓库/提交/工作流，不能因机器人作者放宽。
SC-17 验证依赖差异/源版本、跨库拒绝及撤权失败；未真实创建不得声称已完成，不能把本轮提示词 PR 的维护授权扩展成机器人对真实库的写权限。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```
