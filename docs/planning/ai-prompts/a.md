# A：负责人：范围、评审与验收 AI 任务提示词

先读[使用说明](README.md)和[三类前置矩阵](../task-execution.md)。每个代码块是一条完整任务消息，不要把全文件发给 AI。先看该阶段的前置与交接资料，再复制一个代码块到仓库 AI 会话。原提示词编制于 2026-11-01；2026-11-12 按负责人最新指令收敛为单服务器演示版本。先看[当前共同目标](README.md#本轮共同目标单服务器演示版本)，已完成卡只作复核；任务技术依赖保留，按本轮范围验收，不以范围外部署为前置。

**本轮职责与接续：** A01/A02/A03/A04/A05/A10 已完成；本轮负责 A06/A07 的演示证据与退出评审、A08/A09 的交接收敛，不代做 B/C/D 的实现。

## 阶段导航

- [T-A01 基础目录和入口](#t-a01)
- [T-A02 官方矩阵](#t-a02)
- [T-A04 模板和远程准备](#t-a04)
- [T-A10 安全规则与举报流程（P0）](#t-a10)
- [T-A03 范围与架构确认](#t-a03)
- [T-A05 文档复核](#t-a05)
- [T-A06 M2 核心演示（P0）](#t-a06)
- [T-A07 M3 退出评审（P0）](#t-a07)
- [T-A08 发布和交接包（P0）](#t-a08)
- [T-A09 最终阻断项收敛（P0）](#t-a09)

## T-A01

**当前状态：** 2026-11-12 负责人确认 T-A01 已完成（原 W1 文档、Schema/示例与静态检查范围）；先读[交接](../ai-handoffs/T-A01/handoff.json)，以下保留任务定义/复核，不重复实施，不扩展为后续运行或生产验收。

**任务：** 基础目录和入口。

**可先开发：** 无。

**真实联调前置：** 无。

**最终验收前置：** 无。

**等待期间先交付：** 直接复核并修正入口、目录和相对链接，不重建已有基础包。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/planning/milestones.md](../milestones.md)
- [docs/README.md](../../README.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [README.md](../../../README.md)
- [docs/architecture/repository-layout.md](../../architecture/repository-layout.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序索引（未来约定路径）：** `无前序运行附件`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 A 角色 AI 工程师，协助张宇翔（GitHub：herspacefly），只执行 T-A01。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让新成员能从入口找到规则、任务、责任和验收，避免把文档目录当成可运行应用。 本任务是 W1 文档/设计，只完成草稿、Schema/示例和静态检查；不安装运行依赖、不启服务或调用模型。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；README.md；docs/architecture/repository-layout.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：README.md、docs/README.md、docs/architecture/repository-layout.md、根文本规则；AGENTS.md 仅修正已获授权的事实，不能削弱规范。 以及 docs/planning/ai-handoffs/T-A01/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A01/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
任务状态：2026-11-12 负责人已确认 T-A01 完成，仅限原 W1 文档、Schema/示例与静态检查范围。本卡保留历史定义，默认只核对已有交接并交接下一任务；没有新的复核/修复指令时不重复实施，也不补造旧审批或解锁后续验收。
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无。
联调前置：无。
验收前置：无；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：无前序运行附件。前序应提供：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
直接复核并修正入口、目录和相对链接，不重建已有基础包。
已有基础包直接审计修复，不重建已有文件。消除失效入口、重复和过时路径；保留本地改动；服务目录仅按职责说明，不能新增假应用或空测试。
执行实际相对链接/目录检查与 git diff --check；导航、编码、忽略规则符合 AC-DOC，未运行服务明确标注。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-A02

**当前状态：** 2026-11-12 负责人确认 T-A02 已完成（原 W1 文档、Schema/示例与静态检查范围）；先读[交接](../ai-handoffs/T-A02/handoff.json)，以下保留任务定义/复核，不重复实施，不扩展为后续运行或生产验收。

**任务：** 官方矩阵。

**可先开发：** 无。

**真实联调前置：** 无。

**最终验收前置：** 无。

**等待期间先交付：** 独立核对功能/版本官方资料、补差距和未来验收，不需运行平台。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/planning/milestones.md](../milestones.md)
- [docs/README.md](../../README.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/research/github-feature-matrix.md](../../research/github-feature-matrix.md)
- [docs/research/sources.md](../../research/sources.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序索引（未来约定路径）：** `无前序运行附件`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 A 角色 AI 工程师，协助张宇翔（GitHub：herspacefly），只执行 T-A02。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
给全面复刻目标建立可追溯的功能差距，避免把官方支持当作项目已经交付。 本任务是 W1 文档/设计，只完成草稿、Schema/示例和静态检查；不安装运行依赖、不启服务或调用模型。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/research/github-feature-matrix.md；docs/research/sources.md；docs/research/security-sources.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/research/github-feature-matrix.md、docs/research/sources.md、docs/research/security-sources.md。 以及 docs/planning/ai-handoffs/T-A02/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A02/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
任务状态：2026-11-12 负责人已确认 T-A02 完成，仅限原 W1 文档、Schema/示例与静态检查范围。本卡保留历史定义，默认只核对已有交接并交接下一任务；没有新的复核/修复指令时不重复实施，也不补造旧审批或解锁后续验收。
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无。
联调前置：无。
验收前置：无；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：无前序运行附件。前序应提供：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
独立核对功能/版本官方资料、补差距和未来验收，不需运行平台。
逐项核对当前 115 条初版矩阵；需要时补漏项并保留原 ID。查询目标版本的官方资料，写原生/扩展/未知、阶段、成本与验收；Copilot 对应能力走商业模型 API，不承诺 30 天全部实现。
机器检查九字段、唯一 ID、来源编号与链接；核对已查资料日期/版本。没有证据的能力标待验证，不凑条数、不伪造部署状态。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-A04

**当前状态：** 2026-11-12 负责人确认 T-A04 已完成（原 W1 文档、Schema/示例与静态检查范围）；先读[交接](../ai-handoffs/T-A04/handoff.json)，以下保留任务定义/复核，不重复实施，不扩展为后续运行或生产验收。

**任务：** 模板和远程准备。

**可先开发：** 无。

**真实联调前置：** 无。

**最终验收前置：** 无；模板生效需 PR 合入默认分支。

**等待期间先交付：** 完成两平台模板与协作资料；正常推任务分支/本任务 PR；保护/套餐配置先给事实与方案，不擅改远端。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/planning/milestones.md](../milestones.md)
- [docs/README.md](../../README.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [.github/PULL_REQUEST_TEMPLATE.md](../../../.github/PULL_REQUEST_TEMPLATE.md)
- [.gitea/PULL_REQUEST_TEMPLATE.md](../../../.gitea/PULL_REQUEST_TEMPLATE.md)
- [.github/ISSUE_TEMPLATE/task.md](../../../.github/ISSUE_TEMPLATE/task.md)
- [.gitea/ISSUE_TEMPLATE/task.md](../../../.gitea/ISSUE_TEMPLATE/task.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序索引（未来约定路径）：** `无前序运行附件`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 A 角色 AI 工程师，协助张宇翔（GitHub：herspacefly），只执行 T-A04。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让两平台任务与 PR 模板本地可用，并准备真实远程配置所需信息。 本任务是 W1 文档/设计，只完成草稿、Schema/示例和静态检查；不安装运行依赖、不启服务或调用模型。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；.github/PULL_REQUEST_TEMPLATE.md；.gitea/PULL_REQUEST_TEMPLATE.md；.github/ISSUE_TEMPLATE/task.md；.gitea/ISSUE_TEMPLATE/task.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：.github/ISSUE_TEMPLATE/、.gitea/ISSUE_TEMPLATE/、两套 PULL_REQUEST_TEMPLATE.md、docs/governance/workflow.md 与 team 的已确认账号字段。 以及 docs/planning/ai-handoffs/T-A04/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A04/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
任务状态：2026-11-12 负责人已确认 T-A04 完成，仅限原 W1 文档、Schema/示例与静态检查范围。本卡保留历史定义，默认只核对已有交接并交接下一任务；没有新的复核/修复指令时不重复实施，也不补造旧审批或解锁后续验收。
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无。
联调前置：无。
验收前置：无；模板生效需 PR 合入默认分支；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：无前序运行附件。前序应提供：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
完成两平台模板与协作资料；正常推任务分支/本任务 PR；保护/套餐配置先给事实与方案，不擅改远端。
检查三类 Issue 和 PR 模板，成对修复；准备标签/里程碑/账号映射与保护配置草案。有真实账号再生成分别适用的 CODEOWNERS；不填假账号，不擅改远端。
对比四组模板内容和元数据，验证默认分支生效条件；本地静态与远程 UI 分开。任务分支 push/PR 已授权；模板 UI 需合入默认分支后实测，保护/权限/可见性/套餐等远程管理动作另行明确，不谎报已启用。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-A10

**当前状态：** 2026-11-12 负责人确认 T-A10 已完成（原 W1 文档、Schema/示例与静态检查范围）；先读[交接](../ai-handoffs/T-A10/handoff.json)，以下保留任务定义/复核，不重复实施，不扩展为后续运行或生产验收。

**任务：** 安全规则与举报流程（P0）。

**可先开发：** 无。

**真实联调前置：** 无。

**最终验收前置：** 无。

**等待期间先交付：** 独立完成安全阈值、有限例外与处置流程草稿，再与 B/C/D 交叉评审。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/planning/milestones.md](../milestones.md)
- [docs/README.md](../../README.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/decisions/0002-code-security-baseline.md](../../decisions/0002-code-security-baseline.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序索引（未来约定路径）：** `无前序运行附件`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 A 角色 AI 工程师，协助张宇翔（GitHub：herspacefly），只执行 T-A10。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让高安全要求变成可执行规则和人工处置职责，避免全靠扫描器或模型拍板。 本任务是 W1 文档/设计，只完成草稿、Schema/示例和静态检查；不安装运行依赖、不启服务或调用模型。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/decisions/0002-code-security-baseline.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/security/code-security-plan.md、docs/governance/ 中本任务实质处置说明、docs/decisions/0002-code-security-baseline.md。 以及 docs/planning/ai-handoffs/T-A10/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A10/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
任务状态：2026-11-12 负责人已确认 T-A10 完成，仅限原 W1 文档、Schema/示例与静态检查范围。本卡保留历史定义，默认只核对已有交接并交接下一任务；没有新的复核/修复指令时不重复实施，也不补造旧审批或解锁后续验收。
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无。
联调前置：无。
验收前置：无；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：无前序运行附件。前序应提供：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
独立完成安全阈值、有限例外与处置流程草稿，再与 B/C/D 交叉评审。
逐条核对 24 项：接收、扫描、可信合并、隔离、举报。明确阻断阈值、有限误报例外、处置授权、申诉恢复、审计与数据保留；修订相应章节，不重复追加补丁。
静态校验 01–24 到任务和验收的映射；准备场景证明失败/过期/未知不放行、真实密钥/恶意包不被通用例外放过。文档检查不写成真实处置测试通过。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-A03

**当前状态：** 2026-11-12 负责人确认 T-A03 已完成（原 W1 文档、Schema/示例与静态检查范围）；先读[交接](../ai-handoffs/T-A03/handoff.json)，以下保留任务定义/复核，不重复实施，不扩展为后续运行或生产验收。

**任务：** 范围与架构确认。

**可先开发：** 无（先准备决策稿）。

**真实联调前置：** T-B01、T-C01、T-D01。

**最终验收前置：** T-B01、T-C01、T-D01。

**等待期间先交付：** 先列候选/理由/待决项；拿到草稿即可交叉评审，不要求三人先互相等最终定稿。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/planning/milestones.md](../milestones.md)
- [docs/README.md](../../README.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/decisions/0002-code-security-baseline.md](../../decisions/0002-code-security-baseline.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** B01 的版本/资源表、C01 基础契约、D01 扫描/规则/模型策略及评审记录。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-B01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 A 角色 AI 工程师，协助张宇翔（GitHub：herspacefly），只执行 T-A03。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
把 B/C/D 方案收敛成能进入受控实验的候选基线，避免边开发边猜核心选型。 本任务是 W1 文档/设计，只完成草稿、Schema/示例和静态检查；不安装运行依赖、不启服务或调用模型。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/decisions/0001-platform-baseline.md；docs/decisions/0002-code-security-baseline.md；docs/contracts/integration-boundaries.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/decisions/0001-platform-baseline.md、docs/planning/milestones.md、docs/planning/backlog.md；team 只填成员明确提供的信息。 以及 docs/planning/ai-handoffs/T-A03/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A03/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
任务状态：2026-11-12 负责人已确认 T-A03 完成，仅限原 W1 文档、Schema/示例与静态检查范围。本卡保留历史定义，默认只核对已有交接并交接下一任务；没有新的复核/修复指令时不重复实施，也不补造旧审批或解锁后续验收。
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无（先准备决策稿）。
联调前置：T-B01、T-C01、T-D01。
验收前置：T-B01、T-C01、T-D01；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-B01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）。前序应提供：B01 的版本/资源表、C01 基础契约、D01 扫描/规则/模型策略及评审记录。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先列候选/理由/待决项；拿到草稿即可交叉评审，不要求三人先互相等最终定稿。
比较成熟组件、版本、运行时、成本、安全公告和约束，整理推荐、备选及关键能力实验。把负责人需确认的结论集中成可直接审阅的决策稿；P1 模型凭据未知不阻塞 P0。
核对 B01/C01/D01 的真实交付与评审，检查 P0/任务/工时一致性。负责人未确认时仅记提议，不能由 AI 自签已确认；前置缺失仍完成差距和决策草案。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-A05

**当前状态：** 2026-11-12 负责人确认 T-A05 已完成（文档内容复核与前置静态验证范围）；先读[交接](../ai-handoffs/T-A05/handoff.json)，以下保留任务定义/复核，不重复实施，不扩展为后续运行或生产验收。

**任务：** 文档复核。已完成的检查和前置记录见 [本次证据](../../acceptance/evidence/T-A05/2026-11-08-audit.md)。

2026-11-08 用户取消本任务的强制排期、人日容量收集、成员复述及额外签署表单；这些不是未完成项。成员分工沿用 team，不重新认领。不再实现或维护排期门禁检查器。

需要复跑时：

```text
任务状态：2026-11-12 负责人已确认 T-A05 完成，仅限文档内容复核与前置静态验证。本卡仅在明确要求复跑或修复文档时使用，不恢复已取消的排期/容量/复述/额外签署要求。
只复核 T-A05 的文档内容：读取 AGENTS.md、team、backlog、task-execution、criteria、安全方案及八项 W1 前置交接。保留合法扩充的矩阵和已有任务 ID。
运行 python3 docs/acceptance/evidence/T-A05/check.py；核对前置产物与 handoff Schema；检查 Git 差异。修复本任务相关的文档错误，更新本次结果及交接。
不要求成员填工时、逐日排期、复述或额外签署。文档验证只证明所列静态内容，不能冒充真实平台、扫描、CI、隔离、恢复或模型验收；各实施任务仍按实际技术条件推进。
代码/检查脚本或验收范围变化走任务分支与 PR；一般遵守项目评审规则。本次A05结项已获用户2026-11-08自审自批授权，实际记录见本次证据；不将其扩大到后续任务，不启动后续服务或作业。
```

## T-A06

**任务：** M2 核心演示（P0）。

**可先开发：** 无（先写演示与证据计划）。

**真实联调前置：** T-B03、T-B04、T-C02、T-C03、T-D02、T-C07。

**最终验收前置：** T-B03、T-B04、T-C02、T-C03、T-D02、T-C07。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先完成单服务器核心/CI 演示脚本和证据清单，复用已完成 B03/C02；未就绪的真实接口只列具体接入项，不重建平台。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/planning/milestones.md](../milestones.md)
- [docs/README.md](../../README.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** B03/B04/C02/C03/D02/C07 的真实环境说明、最小权限凭据获取方式和证据。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 A 角色 AI 工程师，协助张宇翔（GitHub：herspacefly），只执行 T-A06。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
用真实受控核心演示发现问题，明确阶段成果与完整安全验收的区别。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/architecture/system.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/acceptance/evidence/T-A06/、docs/planning/backlog.md 的本任务记录、milestones 中真实阶段结论。 以及 docs/planning/ai-handoffs/T-A06/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A06/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：无（先写演示与证据计划）。
联调前置：T-B03、T-B04、T-C02、T-C03、T-D02、T-C07。
验收前置：T-B03、T-B04、T-C02、T-C03、T-D02、T-C07；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）。前序应提供：B03/B04/C02/C03/D02/C07 的真实环境说明、最小权限凭据获取方式和证据。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先完成单服务器核心/CI 演示脚本和证据清单，复用已完成 B03/C02；未就绪的真实接口只列具体接入项，不重建平台。
自动准备临时仓库/角色的可运行检查：登录、HTTPS/SSH、PR/Issue/组织、API 与撤权，复核 C07；按已有技术前置执行核心演示。CI 展示等 B04 固定基础探针与 D 复核、B05 工作流到位，先写步骤不假装已演示，也不将 B05 新增为 M2 原正式前置。
用同一组受审无害样例演示提交触发、排队、日志、成功/故意失败、取消/超时和销毁；记录 Gitea 页面对应精确 SHA、执行与清理结果。安全扫描/AI 已接入才展示真实输出，未接入显示 NOT_RUN。
只对本轮 AC-CORE/AUTH/API/CI 实际覆盖分项给结论，未完成 C08 不宣传可信合并已通过；故障定位到 B/C/D 的具体文件和交接，不能替他们宣称完成。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-A07

**任务：** M3 退出评审（P0）。

**可先开发：** 无（先准备证据审计）。

**真实联调前置：** T-B05、T-D04、T-B08、T-C08。

**最终验收前置：** T-B05、T-D04、T-B08、T-C08。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先建立单机演示 P0 与证据对照，持续接收 B/C/D 真实分项结果；最终退出结论等原技术前置，不等待范围外部署。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/planning/milestones.md](../milestones.md)
- [docs/README.md](../../README.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/decisions/0002-code-security-baseline.md](../../decisions/0002-code-security-baseline.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** 真实控制器/扫描器/CI/隔离配置、版本摘要和 B05/D04/B08/C08 证据。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C08/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 A 角色 AI 工程师，协助张宇翔（GitHub：herspacefly），只执行 T-A07。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
确认 M3 的安全闭环实际成立，再决定是否投入增强功能。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/decisions/0002-code-security-baseline.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/acceptance/evidence/T-A07/、docs/planning/milestones.md、backlog 本任务和明确选择的 P1 记录。 以及 docs/planning/ai-handoffs/T-A07/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A07/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：无（先准备证据审计）。
联调前置：T-B05、T-D04、T-B08、T-C08。
验收前置：T-B05、T-D04、T-B08、T-C08；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C08/handoff.json（或已核实旧交接记录）。前序应提供：真实控制器/扫描器/CI/隔离配置、版本摘要和 B05/D04/B08/C08 证据。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先建立单机演示 P0 与证据对照，持续接收 B/C/D 真实分项结果；最终退出结论等原技术前置，不等待范围外部署。
审计 B05/D04/B08/C08 及传递依赖，复跑本轮受审样例的接收、扫描、供应链、可信合并、任务、CI、容器边界与核心合并检查；保留原 P0 安全信号，不能仅凭 CI 绿勾通过。
检查假状态、旧 SHA/配置、过期情报、越权、并发和清理失败均按策略拒绝，报告来源、仓库/候选、执行和清理证据可追溯。未执行的本轮必需项仍 NOT_RUN/BLOCKED。
全部本轮必需 P0 实测与独立评审满足后，可给“单服务器受限演示阶段通过”结论；负责人再决定 P1，不新增另一部署版本为前置，不扩大为生产或任意用户代码安全验收。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-A08

**任务：** 发布和交接包（P0）。

**可先开发：** 无（先整理已交付资料）。

**真实联调前置：** T-B07、T-D07。

**最终验收前置：** T-B07、T-D07。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先整理单机演示交接包、版本/配置、允许样例和维护步骤；真实独立复现仍等 B07/D07，不另写部署路线。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/planning/milestones.md](../milestones.md)
- [docs/README.md](../../README.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/onboarding/development.md](../../onboarding/development.md)
- [docs/research/github-feature-matrix.md](../../research/github-feature-matrix.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** B07 可复现部署手册、D07 证据审计、全部 P0 结果及独立成员演练记录。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-B07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D07/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 A 角色 AI 工程师，协助张宇翔（GitHub：herspacefly），只执行 T-A08。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让另一位成员能接手运行和维护已交付范围，而非只会看演示。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/onboarding/development.md；docs/research/github-feature-matrix.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：README.md、docs/ 中发布/维护/限制的实质交接说明、docs/acceptance/evidence/T-A08/。 以及 docs/planning/ai-handoffs/T-A08/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A08/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：无（先整理已交付资料）。
联调前置：T-B07、T-D07。
验收前置：T-B07、T-D07；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-B07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D07/handoff.json（或已核实旧交接记录）。前序应提供：B07 可复现部署手册、D07 证据审计、全部 P0 结果及独立成员演练记录。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先整理单机演示交接包、版本/配置、允许样例和维护步骤；真实独立复现仍等 B07/D07，不另写部署路线。
交付同一套单机演示代码的精确提交、启动停止/健康检查、凭据安全注入、受审样例准入、日志/报告位置、备份恢复、升级回退与举报操作说明；成员只需资源和真实评审，不补代码。
核对 B07/D07，提供另一成员可执行的空白演示环境复现与样例成功/故意失败/销毁步骤。未实际演练明确 NOT_RUN，不冒签；临时工作区/凭据不作为交付附件。
AC-RELEASE 仅就本轮受限演示范围核验，保留真实未完成项；打标签、公开发布、生产操作仍需相应授权，不因交接完成自动执行。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-A09

**任务：** 最终阻断项收敛（P0）。

**可先开发：** 无（先维护真实缺陷清单）。

**真实联调前置：** T-A08。

**最终验收前置：** T-A08。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先维护单机演示缺陷和阻塞清单，按 B/C/D 模块定位；已移出范围的部署工作不写成当前待办。

**已有必读文件（仓库 AI 自行读取）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/planning/milestones.md](../milestones.md)
- [docs/README.md](../../README.md)
- [docs/acceptance/evidence-template.md](../../acceptance/evidence-template.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/research/github-feature-matrix.md](../../research/github-feature-matrix.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** A08 交接结果、最新缺陷、全部 P0 实测和资源约束。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A08/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 A 角色 AI 工程师，协助张宇翔（GitHub：herspacefly），只执行 T-A09。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
在缓冲阶段把阻断项逐个落到实际状态和下一步，而非为了截止日涂绿。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/research/github-feature-matrix.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：本任务缺陷/证据记录、docs/planning/backlog.md、docs/planning/milestones.md 和发布限制。 以及 docs/planning/ai-handoffs/T-A09/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A09/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：无（先维护真实缺陷清单）。
联调前置：T-A08。
验收前置：T-A08；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A08/handoff.json（或已核实旧交接记录）。前序应提供：A08 交接结果、最新缺陷、全部 P0 实测和资源约束。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先维护单机演示缺陷和阻塞清单，按 B/C/D 模块定位；已移出范围的部署工作不写成当前待办。
汇总 A08 后的本轮问题，按对核心协作、CI、扫描、身份、可信合并和恢复演示的影响排序；A 范围内主动修正文档和交接，为 B/C/D 提供具体复现、文件、预期与回归命令。
只按本轮声明范围收敛任务，必需项失败/缺覆盖不能降门禁；范围外实验不伪装成已通过，也不占据当前 blockers。修复经真实回归后更新可交付范围、未完成 P0、负责人和下一操作。
不新增大型功能，不代改未授权目录，不删除测试或冒签最终发布结论。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```
