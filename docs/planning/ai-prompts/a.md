# A：负责人：范围、评审与验收 AI 任务提示词

先读[使用说明](README.md)。每个代码块是一条完整任务消息，不要把全文件发给 AI。先看该阶段的前置与交接资料，再复制一个代码块到仓库 AI 会话。提示词编制于 2026-11-01，当前状态始终以[任务清单](../backlog.md)和真实证据为准。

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

**阶段 / 任务：** W1：只做文档（M1） · 基础目录和入口。**类型：** 文档。

**前置：** 无。可立即开始本任务的设计或已有文档复核；认领与评审仍需真实记录。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序交接索引（未来约定路径，不是已存在附件）：** 无。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的A角色 AI 工程师，当前只执行 T-A01（文档）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
让新成员能从入口找到规则、任务、责任和验收，避免把文档目录当成可运行应用。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；README.md；docs/architecture/repository-layout.md。
只修改：README.md、docs/README.md、docs/architecture/repository-layout.md、根文本规则；AGENTS.md 仅修正已获授权的事实，不能削弱规范。 以及 docs/planning/ai-handoffs/T-A01/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-A01/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：无。
前序交接：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：无。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
已有基础包直接审计修复，不重建已有文件。消除失效入口、重复和过时路径；保留本地改动；服务目录仅按职责说明，不能新增假应用或空测试。
执行实际相对链接/目录检查与 git diff --check；导航、编码、忽略规则符合 AC-DOC，未运行服务明确标注。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-A02

**阶段 / 任务：** W1：只做文档（M1） · 官方矩阵。**类型：** 调研。

**前置：** 无。可立即开始本任务的设计或已有文档复核；认领与评审仍需真实记录。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序交接索引（未来约定路径，不是已存在附件）：** 无。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的A角色 AI 工程师，当前只执行 T-A02（调研）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
给全面复刻目标建立可追溯的功能差距，避免把官方支持当作项目已经交付。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/research/github-feature-matrix.md；docs/research/sources.md；docs/research/security-sources.md。
只修改：docs/research/github-feature-matrix.md、docs/research/sources.md、docs/research/security-sources.md。 以及 docs/planning/ai-handoffs/T-A02/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-A02/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：无。
前序交接：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：无。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
逐项核对当前 115 条初版矩阵；需要时补漏项并保留原 ID。查询目标版本的官方资料，写原生/扩展/未知、阶段、成本与验收；Copilot 对应能力走商业模型 API，不承诺 30 天全部实现。
机器检查九字段、唯一 ID、来源编号与链接；核对已查资料日期/版本。没有证据的能力标待验证，不凑条数、不伪造部署状态。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-A04

**阶段 / 任务：** W1：只做文档（M1） · 模板和远程准备。**类型：** 文档。

**前置：** 无；生效另需远程授权。可立即开始本任务的设计或已有文档复核；认领与评审仍需真实记录。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序交接索引（未来约定路径，不是已存在附件）：** 无。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的A角色 AI 工程师，当前只执行 T-A04（文档）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
让两平台任务与 PR 模板本地可用，并准备真实远程配置所需信息。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；.github/PULL_REQUEST_TEMPLATE.md；.gitea/PULL_REQUEST_TEMPLATE.md；.github/ISSUE_TEMPLATE/task.md；.gitea/ISSUE_TEMPLATE/task.md。
只修改：.github/ISSUE_TEMPLATE/、.gitea/ISSUE_TEMPLATE/、两套 PULL_REQUEST_TEMPLATE.md、docs/governance/workflow.md 与 team 的已确认账号字段。 以及 docs/planning/ai-handoffs/T-A04/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-A04/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：无；生效另需远程授权。
前序交接：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：无。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
检查三类 Issue 和 PR 模板，成对修复；准备标签/里程碑/账号映射与保护配置草案。有真实账号再生成分别适用的 CODEOWNERS；不填假账号，不擅改远端。
对比四组模板内容和元数据，验证默认分支生效条件；本地静态与远程 UI 分开。未获远程授权就交付可审查配置，不创建 Issue/PR 或推送。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-A10

**阶段 / 任务：** W1：只做文档（M1） · 安全规则与举报流程（P0）。**类型：** 文档。

**前置：** 无。可立即开始本任务的设计或已有文档复核；认领与评审仍需真实记录。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序交接索引（未来约定路径，不是已存在附件）：** 无。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的A角色 AI 工程师，当前只执行 T-A10（文档）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
让高安全要求变成可执行规则和人工处置职责，避免全靠扫描器或模型拍板。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/decisions/0002-code-security-baseline.md。
只修改：docs/security/code-security-plan.md、docs/governance/ 中本任务实质处置说明、docs/decisions/0002-code-security-baseline.md。 以及 docs/planning/ai-handoffs/T-A10/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-A10/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：无。
前序交接：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：无。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
逐条核对 24 项：接收、扫描、可信合并、隔离、举报。明确阻断阈值、有限误报例外、处置授权、申诉恢复、审计与数据保留；修订相应章节，不重复追加补丁。
静态校验 01–24 到任务和验收的映射；准备场景证明失败/过期/未知不放行、真实密钥/恶意包不被通用例外放过。文档检查不写成真实处置测试通过。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-A03

**阶段 / 任务：** W1：只做文档（M1） · 范围与架构确认。**类型：** 决策准备。

**前置：** T-B01、T-C01、T-D01。前置未齐只能先做差距与评审准备，不得擅自冻结、签署或解锁后续任务。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** B01 的版本/资源表、C01 基础契约、D01 扫描/规则/模型策略及评审记录。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-B01/PROGRESS.md`、`docs/planning/ai-handoffs/T-C01/PROGRESS.md`、`docs/planning/ai-handoffs/T-D01/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的A角色 AI 工程师，当前只执行 T-A03（决策准备）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
把 B/C/D 方案收敛成能进入受控实验的候选基线，避免边开发边猜核心选型。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/decisions/0001-platform-baseline.md；docs/decisions/0002-code-security-baseline.md；docs/contracts/integration-boundaries.md。
只修改：docs/decisions/0001-platform-baseline.md、docs/planning/milestones.md、docs/planning/backlog.md；team 只填成员明确提供的信息。 以及 docs/planning/ai-handoffs/T-A03/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-A03/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-B01、T-C01、T-D01。
前序交接：B01 的版本/资源表、C01 基础契约、D01 扫描/规则/模型策略及评审记录。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-B01/PROGRESS.md；docs/planning/ai-handoffs/T-C01/PROGRESS.md；docs/planning/ai-handoffs/T-D01/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
比较成熟组件、版本、运行时、成本、安全公告和约束，整理推荐、备选及关键能力实验。把负责人需确认的结论集中成可直接审阅的决策稿；P1 模型凭据未知不阻塞 P0。
核对 B01/C01/D01 的真实交付与评审，检查 P0/任务/工时一致性。负责人未确认时仅记提议，不能由 AI 自签已确认；前置缺失仍完成差距和决策草案。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-A05

**阶段 / 任务：** W1：只做文档（M1） · 文档验收与排期。**类型：** 文档验收。

**前置：** T-A01、T-A02、T-A03、T-A04、T-B01、T-C01、T-D01、T-A10。前置未齐只能先做差距与评审准备，不得擅自冻结、签署或解锁后续任务。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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
- [docs/governance/2026-11-01-member-briefing.md](../../governance/2026-11-01-member-briefing.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** A01/A02/A03/A04/B01/C01/D01/A10 的产物，以及成员真实认领、可投入时间和评审。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-A01/PROGRESS.md`、`docs/planning/ai-handoffs/T-A02/PROGRESS.md`、`docs/planning/ai-handoffs/T-A03/PROGRESS.md`、`docs/planning/ai-handoffs/T-A04/PROGRESS.md`、`docs/planning/ai-handoffs/T-B01/PROGRESS.md`、`docs/planning/ai-handoffs/T-C01/PROGRESS.md`、`docs/planning/ai-handoffs/T-D01/PROGRESS.md`、`docs/planning/ai-handoffs/T-A10/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的A角色 AI 工程师，当前只执行 T-A05（文档验收）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
让团队真实理解范围并形成可执行排期，避免只有 AI 文档通过、成员尚未认领。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/foundation-report.md；docs/governance/2026-11-01-member-briefing.md。
只修改：docs/planning/milestones.md、docs/planning/backlog.md、docs/governance/team.md 的真实确认字段；本任务文档验收记录。 以及 docs/planning/ai-handoffs/T-A05/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-A05/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-A01、T-A02、T-A03、T-A04、T-B01、T-C01、T-D01、T-A10。
前序交接：A01/A02/A03/A04/B01/C01/D01/A10 的产物，以及成员真实认领、可投入时间和评审。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-A01/PROGRESS.md；docs/planning/ai-handoffs/T-A02/PROGRESS.md；docs/planning/ai-handoffs/T-A03/PROGRESS.md；docs/planning/ai-handoffs/T-A04/PROGRESS.md；docs/planning/ai-handoffs/T-B01/PROGRESS.md；docs/planning/ai-handoffs/T-C01/PROGRESS.md；docs/planning/ai-handoffs/T-D01/PROGRESS.md；docs/planning/ai-handoffs/T-A10/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
审计 AC-DOC、前置交付和版本候选；按成员已提供的可投入人日排依赖与交叉评审。历史报告保留快照，新结果放本次证据。缺姓名/容量就列具体缺项，不能编造确认。
检查链接、矩阵、任务无环、人日、模板和安全映射；分别记录自动静态检查、成员演练、负责人确认。未拿到人工结果时保持未通过，不自动解锁 B02。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-A06

**阶段 / 任务：** W2：核心协作、基础隔离与能力实验（M2，未来） · M2 核心演示（P0）。**类型：** 阶段验收。

**前置：** T-B03、T-B04、T-C02、T-C03、T-D02、T-C07。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** B03/B04/C02/C03/D02/C07 的真实环境说明、最小权限凭据获取方式和证据。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-B03/PROGRESS.md`、`docs/planning/ai-handoffs/T-B04/PROGRESS.md`、`docs/planning/ai-handoffs/T-C02/PROGRESS.md`、`docs/planning/ai-handoffs/T-C03/PROGRESS.md`、`docs/planning/ai-handoffs/T-D02/PROGRESS.md`、`docs/planning/ai-handoffs/T-C07/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的A角色 AI 工程师，当前只执行 T-A06（阶段验收）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
用真实受控核心演示发现问题，明确阶段成果与完整安全验收的区别。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/architecture/system.md。
只修改：docs/acceptance/evidence/T-A06/、docs/planning/backlog.md 的本任务记录、milestones 中真实阶段结论。 以及 docs/planning/ai-handoffs/T-A06/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-A06/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-B03、T-B04、T-C02、T-C03、T-D02、T-C07。
前序交接：B03/B04/C02/C03/D02/C07 的真实环境说明、最小权限凭据获取方式和证据。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-B03/PROGRESS.md；docs/planning/ai-handoffs/T-B04/PROGRESS.md；docs/planning/ai-handoffs/T-C02/PROGRESS.md；docs/planning/ai-handoffs/T-C03/PROGRESS.md；docs/planning/ai-handoffs/T-D02/PROGRESS.md；docs/planning/ai-handoffs/T-C07/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
自动准备并执行临时仓库/角色演示的可运行检查：登录、HTTPS/SSH、PR/Issue/组织、API 与撤权；复核 C07 能力结论。故障定位到 B/C/D 的具体交接，不替他们宣称完成。
AC-CORE/AUTH 分项与 AC-API 有版本/SHA/身份/命令证据；最终合并门禁未完成记 NOT_RUN/BLOCKED；不开放用户写入，不把页面截图当整体通过。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-A07

**阶段 / 任务：** W3：强制接收、扫描、可信合并与隔离 CI（M3，未来） · M3 退出评审（P0）。**类型：** 阶段验收。

**前置：** T-B05、T-D04、T-B08、T-C08。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** 真实控制器/扫描器/CI/隔离配置、版本摘要和 B05/D04/B08/C08 证据。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-B05/PROGRESS.md`、`docs/planning/ai-handoffs/T-D04/PROGRESS.md`、`docs/planning/ai-handoffs/T-B08/PROGRESS.md`、`docs/planning/ai-handoffs/T-C08/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的A角色 AI 工程师，当前只执行 T-A07（阶段验收）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
确认 M3 的安全闭环实际成立，再决定是否投入增强功能。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/decisions/0002-code-security-baseline.md。
只修改：docs/acceptance/evidence/T-A07/、docs/planning/milestones.md、backlog 本任务和明确选择的 P1 记录。 以及 docs/planning/ai-handoffs/T-A07/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-A07/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-B05、T-D04、T-B08、T-C08。
前序交接：真实控制器/扫描器/CI/隔离配置、版本摘要和 B05/D04/B08/C08 证据。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-B05/PROGRESS.md；docs/planning/ai-handoffs/T-D04/PROGRESS.md；docs/planning/ai-handoffs/T-B08/PROGRESS.md；docs/planning/ai-handoffs/T-C08/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
对 B05/D04/B08/C08 及传递依赖的报告做证据审计和受控复跑；核对接收、扫描、供应链、可信合并、任务、CI、隔离及 AC-CORE 合并复验。给出可审阅阶段结论。
核对假状态、旧 SHA、过期情报、越权、隔离和并发反例确实拒绝；P0 未通过不能开启 P1。P1 选择与最终签署由负责人确认，AI 不假造批准。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-A08

**阶段 / 任务：** W4 与缓冲：恢复、回归和交付（M4/M5，未来） · 发布和交接包（P0）。**类型：** 交付准备。

**前置：** T-B07、T-D07。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** B07 可复现部署手册、D07 证据审计、全部 P0 结果及独立成员演练记录。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-B07/PROGRESS.md`、`docs/planning/ai-handoffs/T-D07/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的A角色 AI 工程师，当前只执行 T-A08（交付准备）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
让另一位成员能接手运行和维护已交付范围，而非只会看演示。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/onboarding/development.md；docs/research/github-feature-matrix.md。
只修改：README.md、docs/ 中发布/维护/限制的实质交接说明、docs/acceptance/evidence/T-A08/。 以及 docs/planning/ai-handoffs/T-A08/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-A08/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-B07、T-D07。
前序交接：B07 可复现部署手册、D07 证据审计、全部 P0 结果及独立成员演练记录。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-B07/PROGRESS.md；docs/planning/ai-handoffs/T-D07/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
生成完整交接包：已验版本/配置、启动停止、备份恢复、升级回退、密钥轮换、故障与举报手册、支持范围和未完成项。核对 B07/D07；准备另一成员实际演练步骤。
按 AC-RELEASE 核验所有 P0 与升级/恢复策略复验；另一成员未实跑则标未运行，不能冒签。只准备本地发布包，不自动 tag、推送、发布或改生产。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-A09

**阶段 / 任务：** W4 与缓冲：恢复、回归和交付（M4/M5，未来） · 最终阻断项收敛（P0）。**类型：** 收尾。

**前置：** T-A08。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** A08 交接结果、最新缺陷、全部 P0 实测和资源约束。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-A08/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的A角色 AI 工程师，当前只执行 T-A09（收尾）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
在缓冲阶段把阻断项逐个落到实际状态和下一步，而非为了截止日涂绿。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/planning/milestones.md；docs/README.md；docs/acceptance/evidence-template.md；docs/acceptance/security-cases.md；docs/research/github-feature-matrix.md。
只修改：本任务缺陷/证据记录、docs/planning/backlog.md、docs/planning/milestones.md 和发布限制。 以及 docs/planning/ai-handoffs/T-A09/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-A09/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-A08。
前序交接：A08 交接结果、最新缺陷、全部 P0 实测和资源约束。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-A08/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
汇总 A08 后剩余问题，按影响与依赖排序；主动完成 A 职责内的文档和交接修正，为 B/C/D 生成精确缺陷任务。未经目录授权不代改他人实现；不新增大功能。
复核失败修复的真实回归，给出可交付范围、未完成 P0、负责人和待确认下一日期；不降门禁、不删除测试，负责人未签署不写发布成功。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```
