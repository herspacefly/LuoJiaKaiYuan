# D：安全扫描、质量与商业模型 AI 任务提示词

先读[使用说明](README.md)。每个代码块是一条完整任务消息，不要把全文件发给 AI。先看该阶段的前置与交接资料，再复制一个代码块到仓库 AI 会话。提示词编制于 2026-11-01，当前状态始终以[任务清单](../backlog.md)和真实证据为准。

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

**阶段 / 任务：** W1：只做文档（M1） · AI/扫描与质量设计。**类型：** 调研。

**前置：** 无。可立即开始本任务的设计或已有文档复核；认领与评审仍需真实记录。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序交接索引（未来约定路径，不是已存在附件）：** 无。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的D角色 AI 工程师，当前只执行 T-D01（调研）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
把高安全要求落成工具、支持范围、规则情报和正负样例设计。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/decisions/0001-platform-baseline.md；docs/contracts/integration-boundaries.md；services/ai/README.md。
只修改：D 的扫描/AI 服务说明与安全验收草案；docs/security/、contracts、ADR 的共同章节先交 B/C/A 评审稿。 以及 docs/planning/ai-handoffs/T-D01/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-D01/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：无。
前序交接：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：无。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
核验 Gitleaks/Semgrep CE/OSV 类工具及恶意包情报的版本/许可/规则/生态/新鲜度与限额，设计固定 SHA 无害正负样例、缺覆盖/故障/绕过。另给商业模型 API 供应商、外发范围、成本/提示注入策略；P0 优先。
每种能力有证据来源、明确边界和真实后续验收方法；三类检查不互相冒充。W1 只设计，不安装运行扫描器、不调用模型、不编造实验结果。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-D03

**阶段 / 任务：** W2：核心协作、基础隔离与能力实验（M2，未来） · 安全样例和测试环境（P0）。**类型：** 实施。

**前置：** T-D01；仅项目自建无害样例。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** D01 已评审工具/支持/规则和无害样例设计；真正执行扫描另需 B04 通过。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-D01/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的D角色 AI 工程师，当前只执行 T-D03（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
给接收、扫描和可信合并实验准备安全可重现的输入，避免临时找恶意仓库。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md。
只修改：tests/fixtures/ 或同类自建无害样例目录、样例生成/说明与清单。 以及 docs/planning/ai-handoffs/T-D03/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-D03/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-D01；仅项目自建无害样例。
前序交接：D01 已评审工具/支持/规则和无害样例设计；真正执行扫描另需 B04 通过。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-D01/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
实现人造密钥、中间提交后删除、跨 ref/tag、多 ref、大小边界、SAST 修复对、固定依赖/情报替身、伪报告和安全路径探针样例，记录生成方式、固定 SHA/摘要与逐例预期。不下载真实恶意包。
生成器在临时仓库可重复、预期可核对且不包含真实凭据；不执行样例安装/构建钩子；含执行性探针只在隔离区运行。替身情报明确标注，供 C07/B08/D08/D05 复用。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-D02

**阶段 / 任务：** W2：核心协作、基础隔离与能力实验（M2，未来） · 权限回归（P0）。**类型：** 实施。

**前置：** T-B03、T-C02。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** B03 核心平台、C02 API 探针与账号注入方法、实际 URL/版本/角色权限。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-B03/PROGRESS.md`、`docs/planning/ai-handoffs/T-C02/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的D角色 AI 工程师，当前只执行 T-D02（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
用独立角色回归验证平台权限，防止只测管理员正常流程。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md。
只修改：tests/integration/ 的权限回归、tests/fixtures/、本任务证据；发现平台/服务 bug 先给 B/C 精确复现与可应用补丁。 以及 docs/planning/ai-handoffs/T-D02/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-D02/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-B03、T-C02。
前序交接：B03 核心平台、C02 API 探针与账号注入方法、实际 URL/版本/角色权限。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-B03/PROGRESS.md；docs/planning/ai-handoffs/T-C02/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
实现匿名/非成员/只读/写/管理五类 Web/Git HTTP/SSH/API 矩阵，覆盖公开/私有、撤权、Token 撤销与上游不可达；记录正例及反例，不擅改 B/C 实现。
AC-AUTH 核心分项真实执行；越权内容和存在性不泄漏；扩展会话/历史报告后续待 C03/C06/D09 补全，不能提前给整体通过。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-D08

**阶段 / 任务：** W3：强制接收、扫描、可信合并与隔离 CI（M3，未来） · 推送密钥/历史扫描适配（P0）。**类型：** 实施。

**前置：** T-D03、T-B04、T-C07。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** D03 固定样例、B04 基础隔离通过、C07 接收/输入/失败协议，及已冻结工具规则。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-D03/PROGRESS.md`、`docs/planning/ai-handoffs/T-B04/PROGRESS.md`、`docs/planning/ai-handoffs/T-C07/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的D角色 AI 工程师，当前只执行 T-D08（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
把推送与历史密钥检查做成受控适配，避免中间提交或仓库 ignore 绕过。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/research/github-feature-matrix.md。
只修改：services/scanner/、服务内测试、D 的 tests/ 相关扫描回归；infra/scanner/ 与 B 联动先交配置方案。 以及 docs/planning/ai-handoffs/T-D08/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-D08/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-D03、T-B04、T-C07。
前序交接：D03 固定样例、B04 基础隔离通过、C07 接收/输入/失败协议，及已冻结工具规则。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-D03/PROGRESS.md；docs/planning/ai-handoffs/T-B04/PROGRESS.md；docs/planning/ai-handoffs/T-C07/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
实现固定 Gitleaks profile、规则摘要和对象/快照协议；检查中间提交、新 ref/标签、跨 ref 新引入历史、全历史首扫/增量/规则重扫。隔离执行、最小输入与结果脱敏，仓库 ignore/baseline 不降低策略。
正负样例、规则丢失/故障/超时/资源超限、跨提交/多 ref 和规则更新可执行回归；相关 AC-PUSH/SCAN/ISO 真实证据。不能把最终工作树零发现当历史清洁。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-D04

**阶段 / 任务：** W3：强制接收、扫描、可信合并与隔离 CI（M3，未来） · CI 权限/销毁回归（P0）。**类型：** 实施。

**前置：** T-B05。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** B05 实际 Runner 与受审固定 workflow、B04 隔离边界/网络/销毁方案和版本。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-B05/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的D角色 AI 工程师，当前只执行 T-D04（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
证明真实 job 不会越权、泄密或留下给下一作业的残留。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/architecture/system.md。
只修改：tests/integration/ 的隔离/CI 回归、受审探针及脱敏证据；Runner 配置修复向 B 交接可应用补丁。 以及 docs/planning/ai-handoffs/T-D04/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-D04/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-B05。
前序交接：B05 实际 Runner 与受审固定 workflow、B04 隔离边界/网络/销毁方案和版本。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-B05/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
在项目独立执行区测 job Token 跨库/status/refs/设置权限、平台 DB/管理网/宿主 socket、元数据/外网限制；测超时子进程/资源/磁盘/销毁、Runner 重启、fork secrets/缓存工件/高权触发器。
SC-28–33 与 AC-ISO/ACT-02 用配置和动态证据相互印证，第二作业读不到前次标记；超权限配置不得运行用户 workflow，不把 YAML permissions 当权限已生效。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-D05

**阶段 / 任务：** W3：强制接收、扫描、可信合并与隔离 CI（M3，未来） · SAST/SCA/依赖审查（P0）。**类型：** 实施。

**前置：** T-D03、T-B04、T-C04。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** D03 样例、B04 隔离通过、C04 任务/worker/结果协议；D01 冻结的工具规则/情报支持范围。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-D03/PROGRESS.md`、`docs/planning/ai-handoffs/T-B04/PROGRESS.md`、`docs/planning/ai-handoffs/T-C04/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的D角色 AI 工程师，当前只执行 T-D05（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
分别交付可追溯的 SAST、SCA 与依赖审查，让严重风险真实阻断。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/decisions/0001-platform-baseline.md。
只修改：services/scanner/、服务内/共享 tests/ 扫描回归、覆盖/情报说明；infra/scanner/ 变更与 B 协调。 以及 docs/planning/ai-handoffs/T-D05/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-D05/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-D03、T-B04、T-C04。
前序交接：D03 样例、B04 隔离通过、C04 任务/worker/结果协议；D01 冻结的工具规则/情报支持范围。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-D03/PROGRESS.md；docs/planning/ai-handoffs/T-B04/PROGRESS.md；docs/planning/ai-handoffs/T-C04/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
实现受控 Semgrep profile、支持锁文件解析/依赖关系、漏洞与独立恶意包情报快照、base/head/候选增量、严重性映射、规则/情报更新重扫和结果归一化。解析依赖不安装钩子、不外发未获准私有包数据。
执行 SC-10–16：正负/版本精确/候选恶意包/过期缺源/伪报告/unsupported/路径样例；覆盖不全不报清洁，退出0不等于允许合并；固定版本快照可复跑。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-D09

**阶段 / 任务：** W4 与缓冲：恢复、回归和交付（M4/M5，未来） · 安全绕过专项回归（P0）。**类型：** 实施。

**前置：** T-C08、T-D02、T-D04、T-C09。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** C08/D02/D04/C09 已供环境与证据，及 B08/D05/D08 最终策略/版本/情报快照。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-C08/PROGRESS.md`、`docs/planning/ai-handoffs/T-D02/PROGRESS.md`、`docs/planning/ai-handoffs/T-D04/PROGRESS.md`、`docs/planning/ai-handoffs/T-C09/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的D角色 AI 工程师，当前只执行 T-D09（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
用绕过反例验证整条安全链，避免每个组件单测通过但组合仍可绕。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/architecture/system.md。
只修改：tests/integration/、tests/fixtures/ 的安全专项和本任务证据；B/C 实现缺陷交精确复现，不擅改他们目录。 以及 docs/planning/ai-handoffs/T-D09/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-D09/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-C08、T-D02、T-D04、T-C09。
前序交接：C08/D02/D04/C09 已供环境与证据，及 B08/D05/D08 最终策略/版本/情报快照。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-C08/PROGRESS.md；docs/planning/ai-handoffs/T-D02/PROGRESS.md；docs/planning/ai-handoffs/T-D04/PROGRESS.md；docs/planning/ai-handoffs/T-C09/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
针对真实平台实施多入口、同名状态、删 workflow、改规则、旧 SHA/base、并发重放、管理员旁路、缓存工件、跨库报告/举报和限制恢复反例。受审无害输入，仅隔离临时对象，不攻击外网。
按关联 P0 用例逐项记录实际拒收/ref/合并/ACL；缺环境保留 NOT_RUN/BLOCKED。发现缺陷形成回归和可应用补丁，按目录授权由对应角色 AI 修复后重跑，不能靠删用例或改判据通过。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-D07

**阶段 / 任务：** W4 与缓冲：恢复、回归和交付（M4/M5，未来） · 验收与证据审计（P0）。**类型：** 证据审计。

**前置：** T-A07、T-B06、T-C06、T-D09。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** A07/B06/C06/D09 结果、版本/规则/情报清单、所有 P0 实际记录与已知缺陷。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-A07/PROGRESS.md`、`docs/planning/ai-handoffs/T-B06/PROGRESS.md`、`docs/planning/ai-handoffs/T-C06/PROGRESS.md`、`docs/planning/ai-handoffs/T-D09/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的D角色 AI 工程师，当前只执行 T-D07（证据审计）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
给负责人一份可信的交付证据结论，分清真实通过与未验证。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/research/github-feature-matrix.md；docs/planning/milestones.md。
只修改：docs/acceptance/ 当前任务证据/索引与缺陷清单、D 的必要测试修正；不得降低 criteria/security-cases 的已确认判据。 以及 docs/planning/ai-handoffs/T-D07/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-D07/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-A07、T-B06、T-C06、T-D09。
前序交接：A07/B06/C06/D09 结果、版本/规则/情报清单、所有 P0 实际记录与已知缺陷。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-A07/PROGRESS.md；docs/planning/ai-handoffs/T-B06/PROGRESS.md；docs/planning/ai-handoffs/T-C06/PROGRESS.md；docs/planning/ai-handoffs/T-D09/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
审计全部 P0 与安全专项任务/功能/用例映射、版本摘要、真实/替身、权限反例和支持范围；核对恢复、维护、攻击回归与情报新鲜度。抽样实际复跑，不只转述作者自评。
A07/B06/C06/D09 证据齐且所有发布必需 P0 实测通过才给基线通过建议；未完成、未覆盖、未配置逐项保留。独立成员与负责人最终结论不能由 AI 冒签。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-D06

**阶段 / 任务：** W3：强制接收、扫描、可信合并与隔离 CI（M3，未来） · AI 评审最小适配（P1）。**类型：** 实施。

**前置：** T-A07、T-C04、T-D01；商业模型 API 配置和发送范围确认。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** A07 P0 通过且 A 选择 P1、C04/D01 交付，供应商/费用/发送范围已明确；API key 只安全注入。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-A07/PROGRESS.md`、`docs/planning/ai-handoffs/T-C04/PROGRESS.md`、`docs/planning/ai-handoffs/T-D01/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的D角色 AI 工程师，当前只执行 T-D06（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
用商业模型 API 交付真实 PR 辅助评审，兼顾授权、预算和提示注入防护。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；services/ai/README.md；docs/contracts/integration-boundaries.md。
只修改：services/ai/、服务内测试/锁文件/运行与配置模板、D 负责的模型回归；integration/apps 联动先交 C。 以及 docs/planning/ai-handoffs/T-D06/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-D06/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-A07、T-C04、T-D01；商业模型 API 配置和发送范围确认。
前序交接：A07 P0 通过且 A 选择 P1、C04/D01 交付，供应商/费用/发送范围已明确；API key 只安全注入。P1 还必须核对 P0 阶段评审与负责人明确选择，不能因日期到达自动开始。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-A07/PROGRESS.md；docs/planning/ai-handoffs/T-C04/PROGRESS.md；docs/planning/ai-handoffs/T-D01/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
实现可替换商业 API 适配器、授权 diff/路径选择、大小/Token/费用上限/超时重试、模型/SHA/来源标记、脱敏与安全输出。无配置/超时/限额真实失败；只读、无命令工具，不代签安全通过。
AC-AI/SC-38–39 测提示注入/跨库/路径排除/撤权/失败；在已批准供应商/预算/发送范围内真实调用并记录用量，不能用替身冒充。首阶段不实现 IDE 补全或 Agent 执行。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-D10

**阶段 / 任务：** W4 与缓冲：恢复、回归和交付（M4/M5，未来） · 自动依赖更新 PR（P1）。**类型：** 实施。

**前置：** T-D05、T-C08；A 选择且有剩余工时。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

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

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** D05 支持生态/漏洞结果、C08 真实合并门禁；A 选择 P1、剩余工时与限定实例机器人操作授权。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-D05/PROGRESS.md`、`docs/planning/ai-handoffs/T-C08/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的D角色 AI 工程师，当前只执行 T-D10（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
让依赖更新自动形成可审阅 PR，仍受全部安全门禁约束。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/acceptance/security-cases.md；docs/acceptance/evidence-template.md；docs/research/security-sources.md；services/scanner/README.md；docs/contracts/integration-boundaries.md；docs/decisions/0001-platform-baseline.md。
只修改：D 负责的依赖更新适配/说明与 tests/；平台机器人/定时运维配置交 B，接口权限交 C。 以及 docs/planning/ai-handoffs/T-D10/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-D10/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-D05、T-C08；A 选择且有剩余工时。
前序交接：D05 支持生态/漏洞结果、C08 真实合并门禁；A 选择 P1、剩余工时与限定实例机器人操作授权。P1 还必须核对 P0 阶段评审与负责人明确选择，不能因日期到达自动开始。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-D05/PROGRESS.md；docs/planning/ai-handoffs/T-C08/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
核验 Renovate Gitea 适配，锁版本/摘要与允许仓库，用独立最小权限机器人开依赖更新 PR；记录限额/错误/撤销。不开自动批准、自动合并或持有平台管理权限。
SC-17 用隔离临时库验证正确 PR/依赖差异/源版本与跨库拒绝、撤权后失败；更新 PR 仍走扫描/候选/审批/最终 ref 门禁。真实运行未发生不报告已开 PR。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```
