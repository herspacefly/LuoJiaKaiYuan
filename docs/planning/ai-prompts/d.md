# D：安全扫描、质量与商业模型 AI 任务提示词

先读[使用说明](README.md)和[三类前置矩阵](../task-execution.md)。每个代码块是一条完整任务消息，不要把全文件发给 AI。先看该阶段的前置与交接资料，再复制一个代码块到仓库 AI 会话。提示词编制于 2026-11-01，当前状态始终以[任务清单](../backlog.md)和真实证据为准。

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

**当前状态：** 2026-11-07 用户确认本任务 W1 评审通过，标为 Done；PR #7 已合入。先读[交接](../ai-handoffs/T-D01/handoff.json)及[确认](../../acceptance/evidence/T-D01/user-confirmation.md)，以下消息保留作任务定义/复核入口，不重新实施已完成设计；运行验收另按后续任务。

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

**当前状态：** 2026-11-09 本任务输入准备与本地验证已完成，审查P2已修复；用户专项授权结项，PR #13已合入（fe9aba6）并完成D03分支清理。版本 `d03-fixtures-v1.1`，89样例，31项本地回归；先读[交接](../ai-handoffs/T-D03/handoff.json)和[授权范围](../../acceptance/evidence/T-D03/user-confirmation.md)。以下保留任务定义/复核入口，不重复实施；真实扫描/平台/CI/动态探针仍NOT_RUN，按后续任务及B04门禁执行。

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

**最终验收前置：** T-B03、T-C02。

**等待期间先交付：** 先实现五角色回归结构和无害测试数据准备；不把替身响应当真实 ACL，目标实例/接口到位再执行。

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

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：tests/integration/ 的权限回归、tests/fixtures/、本任务证据；发现平台/服务 bug 先给 B/C 精确复现与可应用补丁。 以及 docs/planning/ai-handoffs/T-D02/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D02/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-C01。
联调前置：T-B03、T-C02。
验收前置：T-B03、T-C02；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）。前序应提供：B03 核心平台、C02 API 探针与账号注入方法、实际 URL/版本/角色权限。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先实现五角色回归结构和无害测试数据准备；不把替身响应当真实 ACL，目标实例/接口到位再执行。
实现匿名/非成员/只读/写/管理五类 Web/Git HTTP/SSH/API 矩阵，覆盖公开/私有、撤权、Token 撤销与上游不可达；记录正例及反例，不擅改 B/C 实现。
AC-AUTH 核心分项真实执行；越权内容和存在性不泄漏；扩展会话/历史报告后续待 C03/C06/D09 补全，不能提前给整体通过。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D08

**任务：** 推送密钥/历史扫描适配（P0）。

**可先开发：** T-A05、T-D01、T-C01。

**真实联调前置：** T-D03、T-B04、T-C07。

**最终验收前置：** T-D03、T-B04、T-C07。

**等待期间先交付：** 先实现平台 profile/对象协议/脱敏与历史范围计算的本地逻辑测试；扫描进程和推送接收真实实验等 D03/B04/C07。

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

**未来交接资料：** D03 固定样例、B04 基础隔离通过、C07 接收/输入/失败协议，及已冻结工具规则。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D08。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
把推送与历史密钥检查做成受控适配，避免中间提交或仓库 ignore 绕过。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/research/github-feature-matrix.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/scanner/、服务内测试、D 的 tests/ 相关扫描回归；infra/scanner/ 与 B 联动先交配置方案。 以及 docs/planning/ai-handoffs/T-D08/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D08/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-D01、T-C01。
联调前置：T-D03、T-B04、T-C07。
验收前置：T-D03、T-B04、T-C07；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）。前序应提供：D03 固定样例、B04 基础隔离通过、C07 接收/输入/失败协议，及已冻结工具规则。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先实现平台 profile/对象协议/脱敏与历史范围计算的本地逻辑测试；扫描进程和推送接收真实实验等 D03/B04/C07。
实现固定 Gitleaks profile、规则摘要和对象/快照协议；检查中间提交、新 ref/标签、跨 ref 新引入历史、全历史首扫/增量/规则重扫。隔离执行、最小输入与结果脱敏，仓库 ignore/baseline 不降低策略。
正负样例、规则丢失/故障/超时/资源超限、跨提交/多 ref 和规则更新可执行回归；相关 AC-PUSH/SCAN/ISO 真实证据。不能把最终工作树零发现当历史清洁。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D04

**任务：** CI 权限/销毁回归（P0）。

**可先开发：** T-A05、T-D01。

**真实联调前置：** T-B05。

**最终验收前置：** T-B05。

**等待期间先交付：** 先写受审网络/身份/残留/超时回归与预期；只对自己合成数据做本地逻辑测试，动态探针等 B05 与独立执行区。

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

**未来交接资料：** B05 实际 Runner 与受审固定 workflow、B04 隔离边界/网络/销毁方案和版本。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D04。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
证明真实 job 不会越权、泄密或留下给下一作业的残留。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/architecture/system.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：tests/integration/ 的隔离/CI 回归、受审探针及脱敏证据；Runner 配置修复向 B 交接可应用补丁。 以及 docs/planning/ai-handoffs/T-D04/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D04/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-D01。
联调前置：T-B05。
验收前置：T-B05；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）。前序应提供：B05 实际 Runner 与受审固定 workflow、B04 隔离边界/网络/销毁方案和版本。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先写受审网络/身份/残留/超时回归与预期；只对自己合成数据做本地逻辑测试，动态探针等 B05 与独立执行区。
在项目独立执行区测 job Token 跨库/status/refs/设置权限、平台 DB/管理网/宿主 socket、元数据/外网限制；测超时子进程/资源/磁盘/销毁、Runner 重启、fork secrets/缓存工件/高权触发器。
SC-28–33 与 AC-ISO/ACT-02 用配置和动态证据相互印证，第二作业读不到前次标记；超权限配置不得运行用户 workflow，不把 YAML permissions 当权限已生效。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D05

**任务：** SAST/SCA/依赖审查（P0）。

**可先开发：** T-A05、T-D01、T-C01。

**真实联调前置：** T-D03、T-B04、T-C04。

**最终验收前置：** T-D03、T-B04、T-C04。

**等待期间先交付：** 先写依赖清单解析、结果归一化、快照时效/增量判定和合成数据测试；不得在平台调用扫描解析器或执行仓库脚本，真实扫描/worker 联调等隔离与任务服务。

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

**未来交接资料：** D03 样例、B04 隔离通过、C04 任务/worker/结果协议；D01 冻结的工具规则/情报支持范围。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D05。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
分别交付可追溯的 SAST、SCA 与依赖审查，让严重风险真实阻断。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/decisions/0001-platform-baseline.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/scanner/、服务内/共享 tests/ 扫描回归、覆盖/情报说明；infra/scanner/ 变更与 B 协调。 以及 docs/planning/ai-handoffs/T-D05/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D05/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-D01、T-C01。
联调前置：T-D03、T-B04、T-C04。
验收前置：T-D03、T-B04、T-C04；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）。前序应提供：D03 样例、B04 隔离通过、C04 任务/worker/结果协议；D01 冻结的工具规则/情报支持范围。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先写依赖清单解析、结果归一化、快照时效/增量判定和合成数据测试；不得在平台调用扫描解析器或执行仓库脚本，真实扫描/worker 联调等隔离与任务服务。
实现受控 Semgrep profile、支持锁文件解析/依赖关系、漏洞与独立恶意包情报快照、base/head/候选增量、严重性映射、规则/情报更新重扫和结果归一化。解析依赖不安装钩子、不外发未获准私有包数据。
执行 SC-10–16：正负/版本精确/候选恶意包/过期缺源/伪报告/unsupported/路径样例；覆盖不全不报清洁，退出0不等于允许合并；固定版本快照可复跑。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D09

**任务：** 安全绕过专项回归（P0）。

**可先开发：** T-A05、T-D01、T-C01。

**真实联调前置：** T-C08、T-D02、T-D04、T-C09。

**最终验收前置：** T-C08、T-D02、T-D04、T-C09。

**等待期间先交付：** 先实现多入口/伪状态/竞态/权限的无害回归工具与预期；真实绕过测试等安全链与隔离目标齐备。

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
用绕过反例验证整条安全链，避免每个组件单测通过但组合仍可绕。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/architecture/system.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：tests/integration/、tests/fixtures/ 的安全专项和本任务证据；B/C 实现缺陷交精确复现，不擅改他们目录。 以及 docs/planning/ai-handoffs/T-D09/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D09/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-D01、T-C01。
联调前置：T-C08、T-D02、T-D04、T-C09。
验收前置：T-C08、T-D02、T-D04、T-C09；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C09/handoff.json（或已核实旧交接记录）。前序应提供：C08/D02/D04/C09 已供环境与证据，及 B08/D05/D08 最终策略/版本/情报快照。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先实现多入口/伪状态/竞态/权限的无害回归工具与预期；真实绕过测试等安全链与隔离目标齐备。
针对真实平台实施多入口、同名状态、删 workflow、改规则、旧 SHA/base、并发重放、管理员旁路、缓存工件、跨库报告/举报和限制恢复反例。受审无害输入，仅隔离临时对象，不攻击外网。
按关联 P0 用例逐项记录实际拒收/ref/合并/ACL；缺环境保留 NOT_RUN/BLOCKED。发现缺陷形成回归和可应用补丁，按目录授权由对应角色 AI 修复后重跑，不能靠删用例或改判据通过。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D07

**任务：** 验收与证据审计（P0）。

**可先开发：** 无（先准备审计映射）。

**真实联调前置：** T-A07、T-B06、T-C06、T-D09。

**最终验收前置：** T-A07、T-B06、T-C06、T-D09。

**等待期间先交付：** 先维护 P0/用例/证据映射和缺口清单；未生成的结果不代填，最终结论等真实证据齐备。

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

**未来交接资料：** A07/B06/C06/D09 结果、版本/规则/情报清单、所有 P0 实际记录与已知缺陷。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D09/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 D 角色 AI 工程师，协助汪梦琪（GitHub：JJLR7），只执行 T-D07。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
给负责人一份可信的交付证据结论，分清真实通过与未验证。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/research/github-feature-matrix.md；docs/planning/milestones.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/acceptance/ 当前任务证据/索引与缺陷清单、D 的必要测试修正；不得降低 criteria/security-cases 的已确认判据。 以及 docs/planning/ai-handoffs/T-D07/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D07/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无（先准备审计映射）。
联调前置：T-A07、T-B06、T-C06、T-D09。
验收前置：T-A07、T-B06、T-C06、T-D09；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D09/handoff.json（或已核实旧交接记录）。前序应提供：A07/B06/C06/D09 结果、版本/规则/情报清单、所有 P0 实际记录与已知缺陷。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先维护 P0/用例/证据映射和缺口清单；未生成的结果不代填，最终结论等真实证据齐备。
审计全部 P0 与安全专项任务/功能/用例映射、版本摘要、真实/替身、权限反例和支持范围；核对恢复、维护、攻击回归与情报新鲜度。抽样实际复跑，不只转述作者自评。
A07/B06/C06/D09 证据齐且所有发布必需 P0 实测通过才给基线通过建议；未完成、未覆盖、未配置逐项保留。独立成员与负责人最终结论不能由 AI 冒签。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D06

**任务：** AI 评审最小适配（P1）。

**可先开发：** T-A07、T-C04、T-D01（还需 A 选择 P1）。

**真实联调前置：** T-A07、T-C04、T-D01（另需供应商/费用/发送范围）。

**最终验收前置：** T-A07、T-C04、T-D01；商业模型 API 配置和发送范围确认。

**等待期间先交付：** P1 已选后先完成适配、用量/错误/授权控制与替身协议测试；商业 API 真实调用等范围/预算/安全注入配置，不能用替身冒充。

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

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；services/ai/README.md；docs/contracts/integration-boundaries.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/ai/、服务内测试/锁文件/运行与配置模板、D 负责的模型回归；integration/apps 联动先交 C。 以及 docs/planning/ai-handoffs/T-D06/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D06/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A07、T-C04、T-D01（还需 A 选择 P1）。
联调前置：T-A07、T-C04、T-D01（另需供应商/费用/发送范围）。
验收前置：T-A07、T-C04、T-D01；商业模型 API 配置和发送范围确认；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）。前序应提供：A07 P0 通过且 A 选择 P1、C04/D01 交付，供应商/费用/发送范围已明确；API key 只安全注入。P1 还必须核对 P0 阶段评审与负责人明确选择，不能因日期到达自动开始。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
P1 已选后先完成适配、用量/错误/授权控制与替身协议测试；商业 API 真实调用等范围/预算/安全注入配置，不能用替身冒充。
实现可替换商业 API 适配器、授权 diff/路径选择、大小/Token/费用上限/超时重试、模型/SHA/来源标记、脱敏与安全输出。无配置/超时/限额真实失败；只读、无命令工具，不代签安全通过。
AC-AI/SC-38–39 测提示注入/跨库/路径排除/撤权/失败；在已批准供应商/预算/发送范围内真实调用并记录用量，不能用替身冒充。首阶段不实现 IDE 补全或 Agent 执行。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-D10

**任务：** 自动依赖更新 PR（P1）。

**可先开发：** T-A07、T-D05、T-C08（还需 A 选择 P1）。

**真实联调前置：** T-A07、T-D05、T-C08。

**最终验收前置：** T-A07、T-D05、T-C08；A 选择且有剩余工时。

**等待期间先交付：** P1 已选后先实现独立机器人配置和操作/撤权测试方案；只对授权临时目标开更新 PR，不把协作库任务 PR 权限当平台机器人授权。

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

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/decisions/0001-platform-baseline.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：D 负责的依赖更新适配/说明与 tests/；平台机器人/定时运维配置交 B，接口权限交 C。 以及 docs/planning/ai-handoffs/T-D10/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-D10/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A07、T-D05、T-C08（还需 A 选择 P1）。
联调前置：T-A07、T-D05、T-C08。
验收前置：T-A07、T-D05、T-C08；A 选择且有剩余工时；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C08/handoff.json（或已核实旧交接记录）。前序应提供：D05 支持生态/漏洞结果、C08 真实合并门禁；A 选择 P1、剩余工时与限定实例机器人操作授权。P1 还必须核对 P0 阶段评审与负责人明确选择，不能因日期到达自动开始。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
P1 已选后先实现独立机器人配置和操作/撤权测试方案；只对授权临时目标开更新 PR，不把协作库任务 PR 权限当平台机器人授权。
核验 Renovate Gitea 适配，锁版本/摘要与允许仓库，用独立最小权限机器人开依赖更新 PR；记录限额/错误/撤销。不开自动批准、自动合并或持有平台管理权限。
SC-17 用隔离临时库验证正确 PR/依赖差异/源版本与跨库拒绝、撤权后失败；更新 PR 仍走扫描/候选/审批/最终 ref 门禁。真实运行未发生不报告已开 PR。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```
