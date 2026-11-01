# B：平台与部署 AI 任务提示词

先读[使用说明](README.md)。每个代码块是一条完整任务消息，不要把全文件发给 AI。先看该阶段的前置与交接资料，再复制一个代码块到仓库 AI 会话。提示词编制于 2026-11-01，当前状态始终以[任务清单](../backlog.md)和真实证据为准。

## 阶段导航

- [T-B01 平台可行性设计](#t-b01)
- [T-B02 核心开发部署（P0）](#t-b02)
- [T-B04 执行区资源与隔离方案（P0）](#t-b04)
- [T-B03 核心协作和权限演示（P0）](#t-b03)
- [T-B05 Runner 与可信示例工作流（P0）](#t-b05)
- [T-B08 全局接收与引用保护（P0）](#t-b08)
- [T-B06 一致备份与空白恢复（P0）](#t-b06)
- [T-B07 可复现部署与维护（P0）](#t-b07)


## T-B01

**阶段 / 任务：** W1：只做文档（M1） · 平台可行性设计。**类型：** 调研。

**前置：** 无。可立即开始本任务的设计或已有文档复核；认领与评审仍需真实记录。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/onboarding/development.md](../../onboarding/development.md)
- [infra/README.md](../../../infra/README.md)
- [docs/research/sources.md](../../research/sources.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [docs/decisions/0002-code-security-baseline.md](../../decisions/0002-code-security-baseline.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序交接索引（未来约定路径，不是已存在附件）：** 无。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的B角色 AI 工程师，当前只执行 T-B01（调研）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
给核心部署和接收安全选择能验证、能维护的组件组合。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/research/sources.md；docs/research/security-sources.md；docs/decisions/0002-code-security-baseline.md。
只修改：docs/architecture/system.md、docs/onboarding/development.md；ADR/安全策略变更先交协调评审稿。 以及 docs/planning/ai-handoffs/T-B01/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-B01/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：无。
前序交接：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：无。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
现场只读查 WSL/工具/资源；查官方版本兼容、安全公告、许可和镜像方案，选代理候选。设计存储/端口/凭据/一致备份，以及首写、全入口、签名、最终 ref、重同步/升级实验；平台与独立执行区分别估算。
交精确候选与证据日期、资源预算和实验判据；命令版本不当作 Engine/应用通过。W1 不安装依赖、不启动服务，不把 Gitea 1.25 调研线当部署版本。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-B02

**阶段 / 任务：** W2：核心协作、基础隔离与能力实验（M2，未来） · 核心开发部署（P0）。**类型：** 实施。

**前置：** T-A05。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/onboarding/development.md](../../onboarding/development.md)
- [infra/README.md](../../../infra/README.md)
- [docs/research/sources.md](../../research/sources.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** A05 已通过的文档验收、A03 已确认候选版本与 B01 资源/端口设计；本机工具需重新检查。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-A05/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的B角色 AI 工程师，当前只执行 T-B02（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
让受控核心平台能够真实启动、停止、持久化，并让 C/D 有明确的接入方式。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/research/sources.md。
只修改：infra/platform/、docs/onboarding/development.md、B 负责的必要脚本与配置模板。 以及 docs/planning/ai-handoffs/T-B02/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-B02/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-A05。
前序交接：A05 已通过的文档验收、A03 已确认候选版本与 B01 资源/端口设计；本机工具需重新检查。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-A05/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
依据已确认候选基线实现 Gitea/PG/代理配置，锁定版本摘要，独立数据库账号和卷，随机凭据放忽略配置，提供 TLS/SSH/URL/健康检查与完整启动停止命令。自主安装任务依赖并修复兼容问题。
验证配置、服务就绪、HTTPS/SSH、URL、数据库不可公开访问和重启后临时数据保留；命令不存在则先实现并实跑。未覆盖写入口关闭，仅受控测试，不挂宿主 socket。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-B04

**阶段 / 任务：** W2：核心协作、基础隔离与能力实验（M2，未来） · 执行区资源与隔离方案（P0）。**类型：** 实施。

**前置：** T-A05、T-B02。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/onboarding/development.md](../../onboarding/development.md)
- [infra/README.md](../../../infra/README.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** A05、B02 证据；明确归属项目的独立执行节点、网络与凭据获取方式。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-A05/PROGRESS.md`、`docs/planning/ai-handoffs/T-B02/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的B角色 AI 工程师，当前只执行 T-B04（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
在 CI 与扫描执行前给出真实隔离执行资源和动态拒绝证据。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md。
只修改：infra/runner/、infra/scanner/、B 的隔离资源/网络/销毁说明；相关 D 测试先交评审方案。 以及 docs/planning/ai-handoffs/T-B04/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-B04/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-A05、T-B02。
前序交接：A05、B02 证据；明确归属项目的独立执行节点、网络与凭据获取方式。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-A05/PROGRESS.md；docs/planning/ai-handoffs/T-B02/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
实现已确认独立 VM/节点上的一次性执行环境，限制网络、凭据、挂载、CPU/内存/磁盘/时长与清理。先跑不含仓库代码的受审探针，验证数据库/管理网/宿主 socket 不可达，再交 D 复核。
AC-ISO 基础检查有配置与实际拒绝输出，销毁和下一作业无残留可证明；普通 Compose 分网不当足够隔离。缺真实执行资源先交可部署配置与探针，动态部分记受阻，不在平台补跑。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-B03

**阶段 / 任务：** W2：核心协作、基础隔离与能力实验（M2，未来） · 核心协作和权限演示（P0）。**类型：** 实施。

**前置：** T-B02。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/onboarding/development.md](../../onboarding/development.md)
- [infra/README.md](../../../infra/README.md)
- [docs/research/github-feature-matrix.md](../../research/github-feature-matrix.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** B02 的实际 URL、SSH 入口、版本、启动说明、临时账号创建与凭据注入方式。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-B02/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的B角色 AI 工程师，当前只执行 T-B03（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
让核心仓库协作和权限真正可用，同时保留尚未完成安全门禁的边界。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/research/github-feature-matrix.md；docs/acceptance/security-cases.md。
只修改：B 的平台设置/操作说明与 infra/platform/ 配置、本任务独立证据；修复只限 B 范围。 以及 docs/planning/ai-handoffs/T-B03/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-B03/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-B02。
前序交接：B02 的实际 URL、SSH 入口、版本、启动说明、临时账号创建与凭据注入方式。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-B02/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
用临时公私库和五类角色验证 clone/push、分支/tag、PR/Issue/组织。设置保护分支、可信签名与 Squash；检查模板真实生效。故障自主修复本任务配置并回归。
记录 AC-CORE/AUTH 核心分项；验证直推/强推/越权拒绝及 Squash 签名/内容。可信来源/最终 ref 待 C08 复验，不能把原生绿勾当完整安全通过。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-B05

**阶段 / 任务：** W3：强制接收、扫描、可信合并与隔离 CI（M3，未来） · Runner 与可信示例工作流（P0）。**类型：** 实施。

**前置：** T-B04、T-B03。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/onboarding/development.md](../../onboarding/development.md)
- [infra/README.md](../../../infra/README.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** B04 基础隔离通过及 D 复核、B03 核心权限、已固定无害样例；令牌只安全注入。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-B04/PROGRESS.md`、`docs/planning/ai-handoffs/T-B03/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的B角色 AI 工程师，当前只执行 T-B05（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
在已证明的基础隔离上运行真实 CI，并正确关联作业状态与提交。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md。
只修改：infra/runner/、平台所用 .gitea/workflows/ 或 .github/workflows/、受审固定样例和 B 操作说明。 以及 docs/planning/ai-handoffs/T-B05/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-B05/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-B04、T-B03。
前序交接：B04 基础隔离通过及 D 复核、B03 核心权限、已固定无害样例；令牌只安全注入。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-B04/PROGRESS.md；docs/planning/ai-handoffs/T-B03/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
接入目标 Gitea/runner，锁定 action/image 摘要；push/PR 触发固定 SHA 样例，成功/故意失败/离线/超时都真实呈现。分离 Runner 和 job 身份，fork 不获得密钥或可信 status 写权限。
验证 ACT-01/02/04/07/09；必需任务不能由 PR 改成空成功。基础隔离先过再跑，完整身份/销毁 D04 和最终合并 C08 尚未完成时如实标分项。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-B08

**阶段 / 任务：** W3：强制接收、扫描、可信合并与隔离 CI（M3，未来） · 全局接收与引用保护（P0）。**类型：** 实施。

**前置：** T-C07、T-D08、T-B03。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/onboarding/development.md](../../onboarding/development.md)
- [infra/README.md](../../../infra/README.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/research/security-sources.md](../../research/security-sources.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** C07 最终 ref/入口能力结论、D08 密钥扫描协议/结果、B03 设置，及 B04 隔离资源。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-C07/PROGRESS.md`、`docs/planning/ai-handoffs/T-D08/PROGRESS.md`、`docs/planning/ai-handoffs/T-B03/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的B角色 AI 工程师，当前只执行 T-B08（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
让正式引用发布前的全局策略在新库、全入口和维护后都实际生效。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md；docs/research/security-sources.md。
只修改：infra/platform/、B 的受审薄适配 scripts/ 和入口/升级/恢复说明；integration/scanner 的协议变更交 C/D。 以及 docs/planning/ai-handoffs/T-B08/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-B08/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-C07、T-D08、T-B03。
前序交接：C07 最终 ref/入口能力结论、D08 密钥扫描协议/结果、B03 设置，及 B04 隔离资源。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-C07/PROGRESS.md；docs/planning/ai-handoffs/T-D08/PROGRESS.md；docs/planning/ai-handoffs/T-B03/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
落实对象/ref 完整性、普通 blob >100 MiB、密钥与资源限制、整组 ref 拒收；保护新库首写、HTTP/SSH/Web/API/merge 等入口，保留 Gitea 必要 hook，不开放普通用户脚本。接入 D08/C07 已验证协议。
执行 SC-01–09；中间提交、tag、多 ref、规则缺失/超时/漏装、重同步/升级后正式 refs 不变或按合法输入更新。无可靠最终扩展点不开放，不用 webhook 事后撤回冒充拒收。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-B06

**阶段 / 任务：** W4 与缓冲：恢复、回归和交付（M4/M5，未来） · 一致备份与空白恢复（P0）。**类型：** 实施。

**前置：** T-A06、T-B08。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/onboarding/development.md](../../onboarding/development.md)
- [infra/README.md](../../../infra/README.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** A06、B08 真实配置/数据范围/策略与临时测试数据；空白恢复目标与确认的 RPO/RTO。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-A06/PROGRESS.md`、`docs/planning/ai-handoffs/T-B08/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的B角色 AI 工程师，当前只执行 T-B06（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
在空白隔离目标恢复完整平台与安全策略，证明备份确实可用。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md。
只修改：B 的 scripts/ 备份恢复工具、infra/ 配套、维护说明及本任务证据。 以及 docs/planning/ai-handoffs/T-B06/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-B06/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-A06、T-B08。
前序交接：A06、B08 真实配置/数据范围/策略与临时测试数据；空白恢复目标与确认的 RPO/RTO。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-A06/PROGRESS.md；docs/planning/ai-handoffs/T-B08/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
实现一致性备份 Git/数据库/附件/配置/必要密钥与已启用存储，安全保管备份。在全新目标恢复，核对 SHA/tag/ACL/PR/Issue/附件并重启检查；测量 RPO/RTO、恢复失败与回退。
AC-RECOVERY 和 SC-09 有真实恢复与越权证据；仅压缩包存在不算通过。不覆盖已有平台/真实数据，备份或日志不得含可传播凭据。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-B07

**阶段 / 任务：** W4 与缓冲：恢复、回归和交付（M4/M5，未来） · 可复现部署与维护（P0）。**类型：** 实施。

**前置：** T-B05、T-B06、T-B08。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/onboarding/development.md](../../onboarding/development.md)
- [infra/README.md](../../../infra/README.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** B05/B06/B08 交付、最终镜像摘要、恢复证据和新隔离目标；独立成员实际反馈。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-B05/PROGRESS.md`、`docs/planning/ai-handoffs/T-B06/PROGRESS.md`、`docs/planning/ai-handoffs/T-B08/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的B角色 AI 工程师，当前只执行 T-B07（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
让未参与部署的人按指南复现，并能够安全升级和回退。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md。
只修改：docs/onboarding/development.md、B 的部署/维护说明及必要 scripts/、infra/ 修正。 以及 docs/planning/ai-handoffs/T-B07/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-B07/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-B05、T-B06、T-B08。
前序交接：B05/B06/B08 交付、最终镜像摘要、恢复证据和新隔离目标；独立成员实际反馈。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-B05/PROGRESS.md；docs/planning/ai-handoffs/T-B06/PROGRESS.md；docs/planning/ai-handoffs/T-B08/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
用 B05/B06/B08 最终配置整理精确启动停止、健康检查、凭据创建、持久化、备份恢复、升级回退、故障定位。自行在干净隔离目标演练并修复，再提供另一成员独立操作清单。
复跑部署/恢复与升级后接收门禁；未完成另一成员演练不声称独立验收通过。遗留限制和支持范围写清，不能把无策略的恢复实例开放写入。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```
