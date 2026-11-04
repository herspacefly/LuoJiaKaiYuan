# A：负责人：范围、评审与验收 AI 任务提示词

先读[使用说明](README.md)和[三类前置矩阵](../task-execution.md)。每个代码块是一条完整任务消息，不要把全文件发给 AI。先看该阶段的前置与交接资料，再复制一个代码块到仓库 AI 会话。提示词编制于 2026-11-01，当前状态始终以[任务清单](../backlog.md)和真实证据为准。

## 阶段导航

- [T-A01 基础目录和入口](#t-a01)
- [T-A02 官方矩阵](#t-a02)
- [T-A04 模板和远程准备](#t-a04)
- [T-A10 安全规则与举报流程（P0）](#t-a10)
- [T-A03 范围与架构确认](#t-a03)
- [T-A05 文档验收与排期](#t-a05)
- [T-A06 M2 核心演示（P0）](#t-a06)
- [T-A07 M3 退出评审（P0）](#t-a07)
- [T-A08 发布和交接包（P0）](#t-a08)
- [T-A09 最终阻断项收敛（P0）](#t-a09)

## T-A01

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

**任务：** 文档验收与排期。

**可先开发：** 无（先做文档复核）。

**真实联调前置：** T-A01、T-A02、T-A03、T-A04、T-B01、T-C01、T-D01、T-A10。

**最终验收前置：** T-A01、T-A02、T-A03、T-A04、T-B01、T-C01、T-D01、T-A10。

**等待期间先交付：** 先跑静态检查与容量差距分析；人工演练、账号认领和候选确认缺失时只挡最终签署。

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
- [docs/acceptance/foundation-report.md](../../acceptance/foundation-report.md)
- [docs/governance/member-onboarding-guide.md](../../governance/member-onboarding-guide.md)
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** A01/A02/A03/A04/B01/C01/D01/A10 的产物，以及成员真实认领、可投入时间和评审。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A10/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 A 角色 AI 工程师，协助张宇翔（GitHub：herspacefly），只执行 T-A05。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让团队真实理解范围并形成可执行排期，避免只有 AI 文档通过、成员尚未认领。 本任务是 W1 文档/设计，只完成草稿、Schema/示例和静态检查；不安装运行依赖、不启服务或调用模型。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/foundation-report.md；docs/governance/member-onboarding-guide.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/planning/milestones.md、docs/planning/backlog.md、docs/governance/team.md 的真实确认字段；本任务文档验收记录。 以及 docs/planning/ai-handoffs/T-A05/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A05/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无（先做文档复核）。
联调前置：T-A01、T-A02、T-A03、T-A04、T-B01、T-C01、T-D01、T-A10。
验收前置：T-A01、T-A02、T-A03、T-A04、T-B01、T-C01、T-D01、T-A10；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A10/handoff.json（或已核实旧交接记录）。前序应提供：A01/A02/A03/A04/B01/C01/D01/A10 的产物，以及成员真实认领、可投入时间和评审。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先跑静态检查与容量差距分析；人工演练、账号认领和候选确认缺失时只挡最终签署。
审计 AC-DOC、前置交付和版本候选；按成员已提供的可投入人日排依赖与交叉评审。历史报告保留快照，新结果放本次证据。缺姓名/容量就列具体缺项，不能编造确认。
检查链接、矩阵、任务无环、人日、模板和安全映射；分别记录自动静态检查、成员演练、负责人确认。未拿到人工结果时保持未通过，不自动解锁 B02。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-A06

**任务：** M2 核心演示（P0）。

**可先开发：** 无（先写演示与证据计划）。

**真实联调前置：** T-B03、T-B04、T-C02、T-C03、T-D02、T-C07。

**最终验收前置：** T-B03、T-B04、T-C02、T-C03、T-D02、T-C07。

**等待期间先交付：** 先完成受控演示脚本/检查清单；真实步骤等目标实例和临时账号到位后运行。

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

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/architecture/system.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/acceptance/evidence/T-A06/、docs/planning/backlog.md 的本任务记录、milestones 中真实阶段结论。 以及 docs/planning/ai-handoffs/T-A06/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A06/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无（先写演示与证据计划）。
联调前置：T-B03、T-B04、T-C02、T-C03、T-D02、T-C07。
验收前置：T-B03、T-B04、T-C02、T-C03、T-D02、T-C07；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）。前序应提供：B03/B04/C02/C03/D02/C07 的真实环境说明、最小权限凭据获取方式和证据。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先完成受控演示脚本/检查清单；真实步骤等目标实例和临时账号到位后运行。
自动准备并执行临时仓库/角色演示的可运行检查：登录、HTTPS/SSH、PR/Issue/组织、API 与撤权；复核 C07 能力结论。故障定位到 B/C/D 的具体交接，不替他们宣称完成。
AC-CORE/AUTH 分项与 AC-API 有版本/SHA/身份/命令证据；最终合并门禁未完成记 NOT_RUN/BLOCKED；不开放用户写入，不把页面截图当整体通过。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-A07

**任务：** M3 退出评审（P0）。

**可先开发：** 无（先准备证据审计）。

**真实联调前置：** T-B05、T-D04、T-B08、T-C08。

**最终验收前置：** T-B05、T-D04、T-B08、T-C08。

**等待期间先交付：** 先建立 P0 对照和审计步骤，持续接收分项证据；最终阶段通过不能提前签。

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

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/decisions/0002-code-security-baseline.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/acceptance/evidence/T-A07/、docs/planning/milestones.md、backlog 本任务和明确选择的 P1 记录。 以及 docs/planning/ai-handoffs/T-A07/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A07/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无（先准备证据审计）。
联调前置：T-B05、T-D04、T-B08、T-C08。
验收前置：T-B05、T-D04、T-B08、T-C08；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C08/handoff.json（或已核实旧交接记录）。前序应提供：真实控制器/扫描器/CI/隔离配置、版本摘要和 B05/D04/B08/C08 证据。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先建立 P0 对照和审计步骤，持续接收分项证据；最终阶段通过不能提前签。
对 B05/D04/B08/C08 及传递依赖的报告做证据审计和受控复跑；核对接收、扫描、供应链、可信合并、任务、CI、隔离及 AC-CORE 合并复验。给出可审阅阶段结论。
核对假状态、旧 SHA、过期情报、越权、隔离和并发反例确实拒绝；P0 未通过不能开启 P1。P1 选择与最终签署由负责人确认，AI 不假造批准。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-A08

**任务：** 发布和交接包（P0）。

**可先开发：** 无（先整理已交付资料）。

**真实联调前置：** T-B07、T-D07。

**最终验收前置：** T-B07、T-D07。

**等待期间先交付：** 先整理版本/操作手册/已知限制；最终交接与独立复现等前置真实通过。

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

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/onboarding/development.md；docs/research/github-feature-matrix.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：README.md、docs/ 中发布/维护/限制的实质交接说明、docs/acceptance/evidence/T-A08/。 以及 docs/planning/ai-handoffs/T-A08/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A08/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无（先整理已交付资料）。
联调前置：T-B07、T-D07。
验收前置：T-B07、T-D07；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-B07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D07/handoff.json（或已核实旧交接记录）。前序应提供：B07 可复现部署手册、D07 证据审计、全部 P0 结果及独立成员演练记录。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先整理版本/操作手册/已知限制；最终交接与独立复现等前置真实通过。
生成完整交接包：已验版本/配置、启动停止、备份恢复、升级回退、密钥轮换、故障与举报手册、支持范围和未完成项。核对 B07/D07；准备另一成员实际演练步骤。
按 AC-RELEASE 核验所有 P0 与升级/恢复策略复验；另一成员未实跑则标未运行，不能冒签。可推任务分支和本任务 PR，版本标签/正式发布/生产仍需独立授权。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-A09

**任务：** 最终阻断项收敛（P0）。

**可先开发：** 无（先维护真实缺陷清单）。

**真实联调前置：** T-A08。

**最终验收前置：** T-A08。

**等待期间先交付：** 已发现问题可先收敛和准备修复任务，最终收尾结论等 A08 及相关回归。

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

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/research/github-feature-matrix.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：本任务缺陷/证据记录、docs/planning/backlog.md、docs/planning/milestones.md 和发布限制。 以及 docs/planning/ai-handoffs/T-A09/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-A09/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无（先维护真实缺陷清单）。
联调前置：T-A08。
验收前置：T-A08；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A08/handoff.json（或已核实旧交接记录）。前序应提供：A08 交接结果、最新缺陷、全部 P0 实测和资源约束。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
已发现问题可先收敛和准备修复任务，最终收尾结论等 A08 及相关回归。
汇总 A08 后剩余问题，按影响与依赖排序；主动完成 A 职责内的文档和交接修正，为 B/C/D 生成精确缺陷任务。未经目录授权不代改他人实现；不新增大功能。
复核失败修复的真实回归，给出可交付范围、未完成 P0、负责人和待确认下一日期；不降门禁、不删除测试，负责人未签署不写发布成功。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```
