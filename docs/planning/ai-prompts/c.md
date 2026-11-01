# C：业务集成 AI 任务提示词

先读[使用说明](README.md)。每个代码块是一条完整任务消息，不要把全文件发给 AI。先看该阶段的前置与交接资料，再复制一个代码块到仓库 AI 会话。提示词编制于 2026-11-01，当前状态始终以[任务清单](../backlog.md)和真实证据为准。

## 阶段导航

- [T-C01 契约 v1 评审](#t-c01)
- [T-C02 REST/Token 真实探针（P0）](#t-c02)
- [T-C07 接收与策略适配能力实验（P0）](#t-c07)
- [T-C03 安全集成最小服务与会话（P0）](#t-c03)
- [T-C04 持久任务与安全事件（P0）](#t-c04)
- [T-C08 可信结果与合并控制（P0）](#t-c08)
- [T-C09 举报与受控处置（P0）](#t-c09)
- [T-C06 API/故障回归（P0）](#t-c06)
- [T-C05 增强查询与最小入口（P1）](#t-c05)


## T-C01

**阶段 / 任务：** W1：只做文档（M1） · 契约 v1 评审。**类型：** 接口设计。

**前置：** 无。可立即开始本任务的设计或已有文档复核；认领与评审仍需真实记录。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [services/integration/README.md](../../../services/integration/README.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序交接索引（未来约定路径，不是已存在附件）：** 无。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的C角色 AI 工程师，当前只执行 T-C01（接口设计）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
冻结能并行实现的基础接口，先把身份、事件和任务约定说清。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/architecture/system.md；docs/acceptance/security-cases.md。
只修改：docs/contracts/；ADR/安全规则变更交协调评审，不改 B/D 目录。 以及 docs/planning/ai-handoffs/T-C01/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-C01/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：无。
前序交接：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：无。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
补真实 OpenAPI/JSON Schema 草案和请求响应例子：用户/事件/worker 身份、ACL/撤权、事件验签、幂等冲突、租约重试、执行/覆盖/策略状态、错误、输入限额与报告保留。接收/最终 ref 授权待 C07 后冻结。
执行 Schema/示例一致性检查和静态文档检查；正例/越权/伪造/重复/故障预期齐全。C 提案经过 B/D 评审再记冻结，不能伪造签字；W1 不部署。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-C02

**阶段 / 任务：** W2：核心协作、基础隔离与能力实验（M2，未来） · REST/Token 真实探针（P0）。**类型：** 实施。

**前置：** T-B02、T-C01。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [services/integration/README.md](../../../services/integration/README.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** B02 URL/API/版本与测试账号安全配置方式，C01 基础契约及评审状态。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-B02/PROGRESS.md`、`docs/planning/ai-handoffs/T-C01/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的C角色 AI 工程师，当前只执行 T-C02（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
用目标实例证明 API 访问和最小权限语义，不靠猜接口。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md。
只修改：services/integration/ 中受审真实探针及服务内测试、本任务证据；共享 tests/integration/ 内容先与 D 协调。 以及 docs/planning/ai-handoffs/T-C02/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-C02/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-B02、T-C01。
前序交接：B02 URL/API/版本与测试账号安全配置方式，C01 基础契约及评审状态。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-B02/PROGRESS.md；docs/planning/ai-handoffs/T-C01/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
实现可复用 API 客户端/探针：分页无遗漏重复、只读写入拒绝、撤销、无权库与上游故障、限流可重试。令牌从安全配置/请求头注入，不硬编码、打印或写 URL。
AC-API 在真实 B02 实例逐项执行；协议替身另标，不能代替真实。记录实际响应语义，GitHub 路由不能冒充 Gitea API。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-C07

**阶段 / 任务：** W2：核心协作、基础隔离与能力实验（M2，未来） · 接收与策略适配能力实验（P0）。**类型：** 能力实验。

**前置：** T-B02、T-B04、T-C01、T-D03。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [services/integration/README.md](../../../services/integration/README.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/research/security-sources.md](../../research/security-sources.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [docs/architecture/system.md](../../architecture/system.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** B02 真实平台、B04 基础隔离通过、C01 设计、D03 固定 SHA 无害样例及版本信息。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-B02/PROGRESS.md`、`docs/planning/ai-handoffs/T-B04/PROGRESS.md`、`docs/planning/ai-handoffs/T-C01/PROGRESS.md`、`docs/planning/ai-handoffs/T-D03/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的C角色 AI 工程师，当前只执行 T-C07（能力实验）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
尽早验证底座能否守住接收与最终合并边界，避免完整开发后才发现不可行。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/research/security-sources.md；docs/acceptance/security-cases.md；docs/architecture/system.md。
只修改：services/integration/ 中最小受审探针、docs/contracts/ 实验协议与本任务记录；B 平台 hook/配置只交联动方案。 以及 docs/planning/ai-handoffs/T-C07/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-C07/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-B02、T-B04、T-C01、T-D03。
前序交接：B02 真实平台、B04 基础隔离通过、C01 设计、D03 固定 SHA 无害样例及版本信息。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-B02/PROGRESS.md；docs/planning/ai-handoffs/T-B04/PROGRESS.md；docs/planning/ai-handoffs/T-C01/PROGRESS.md；docs/planning/ai-handoffs/T-D03/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
在真实目标版本验证首写、HTTP/SSH/Web/API/merge/导入、hook 重同步/升级、普通写入者同名状态伪造、管理员旁路、候选绑定和最终 ref 原子校验；固定对象输入、预算与故障协议。不等待完整 C03。
提供精确复现、实际 ref/响应/身份；能可靠控制与不能控制的入口逐一结论。协议替身不能证明 Gitea 扩展点；失败则关闭未覆盖路径并给带证据的方案比较，不暗改核心或降低安全要求。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-C03

**阶段 / 任务：** W2：核心协作、基础隔离与能力实验（M2，未来） · 安全集成最小服务与会话（P0）。**类型：** 实施。

**前置：** T-C02、T-C01、T-C07。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [services/integration/README.md](../../../services/integration/README.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/architecture/system.md](../../architecture/system.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** C02 API 实测、C01 已评审基础契约、C07 可行性结论及 B 的网络/凭据配置。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-C02/PROGRESS.md`、`docs/planning/ai-handoffs/T-C01/PROGRESS.md`、`docs/planning/ai-handoffs/T-C07/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的C角色 AI 工程师，当前只执行 T-C03（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
让扩展服务复用 Gitea 身份并正确控制访问，成员无需自己补登录安全代码。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/architecture/system.md；docs/acceptance/security-cases.md。
只修改：services/integration/ 全部本任务代码/服务内测试/锁文件/迁移/运行说明；docs/contracts/。 以及 docs/planning/ai-handoffs/T-C03/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-C03/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-C02、T-C01、T-C07。
前序交接：C02 API 实测、C01 已评审基础契约、C07 可行性结论及 B 的网络/凭据配置。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-C02/PROGRESS.md；docs/planning/ai-handoffs/T-C01/PROGRESS.md；docs/planning/ai-handoffs/T-C07/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
按已评审运行时实现 OAuth2 授权码、成熟会话库、回调/state/必要 PKCE、Cookie/CSRF/退出、实时仓库 ACL/撤权和跨库隔离。独立集成数据库账号，不保存第二套密码，不直接写 Gitea 表；配置模板与迁移/恢复成套。
AC-AUTH/PLATFORM 会话分项可执行测试和真实集成；伪身份头、错回调/state、CSRF、撤权与 Gitea 不可达拒绝。修复到相关检查通过，不以登录页面存在交差。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-C04

**阶段 / 任务：** W3：强制接收、扫描、可信合并与隔离 CI（M3，未来） · 持久任务与安全事件（P0）。**类型：** 实施。

**前置：** T-C03、T-C01。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [services/integration/README.md](../../../services/integration/README.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** C03 可运行服务、C01 契约、B 的测试平台和 D 的 worker 输入/输出评审。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-C03/PROGRESS.md`、`docs/planning/ai-handoffs/T-C01/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的C角色 AI 工程师，当前只执行 T-C04（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
使事件与任务在重启、重复投递和规则变化后仍可靠且结果可信。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md。
只修改：services/integration/ 的队列/任务/事件/结果与服务内测试/迁移、docs/contracts/。 以及 docs/planning/ai-handoffs/T-C04/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-C04/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-C03、T-C01。
前序交接：C03 可运行服务、C01 契约、B 的测试平台和 D 的 worker 输入/输出评审。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-C03/PROGRESS.md；docs/planning/ai-handoffs/T-C01/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
实现原子持久接收、原始 body 验签、delivery 幂等、持久任务/租约/有界重试/终态、refs 对账、规则情报重扫、worker 任务绑定与报告 ACL。执行状态、覆盖、情报和策略判定分开。
AC-JOB/PLATFORM 测重启/重复/同键异体/伪签名/漏事件/过期租约/跨库/撤权；真实 webhook 与替身各记录。HTTP 200 或退出0不自动表示安全通过。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-C08

**阶段 / 任务：** W3：强制接收、扫描、可信合并与隔离 CI（M3，未来） · 可信结果与合并控制（P0）。**类型：** 实施。

**前置：** T-C04、T-B08、T-D05、T-D08、T-B05、T-D04。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [services/integration/README.md](../../../services/integration/README.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)
- [apps/README.md](../../../apps/README.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** C04/B08/D05/D08/B05/D04 已实现并供真实证据；最终 ref 和状态来源协议由 C07 验证。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-C04/PROGRESS.md`、`docs/planning/ai-handoffs/T-B08/PROGRESS.md`、`docs/planning/ai-handoffs/T-D05/PROGRESS.md`、`docs/planning/ai-handoffs/T-D08/PROGRESS.md`、`docs/planning/ai-handoffs/T-B05/PROGRESS.md`、`docs/planning/ai-handoffs/T-D04/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的C角色 AI 工程师，当前只执行 T-C08（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
只有可信的精确候选、有效人工评审与必需检查满足时才允许最终合并。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md；apps/README.md。
只修改：services/integration/、docs/contracts/、必要的 apps/ 最小评审界面和服务内测试；B 接收配置/D 测试联动先交文件方案。 以及 docs/planning/ai-handoffs/T-C08/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-C08/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-C04、T-B08、T-D05、T-D08、T-B05、T-D04。
前序交接：C04/B08/D05/D08/B05/D04 已实现并供真实证据；最终 ref 和状态来源协议由 C07 验证。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-C04/PROGRESS.md；docs/planning/ai-handoffs/T-B08/PROGRESS.md；docs/planning/ai-handoffs/T-D05/PROGRESS.md；docs/planning/ai-handoffs/T-D08/PROGRESS.md；docs/planning/ai-handoffs/T-B05/PROGRESS.md；docs/planning/ai-handoffs/T-D04/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
实现平台证据台账、repo/head/base/candidate/policy/tool/rule/intelligence 绑定、结果时效、审批/未解决事项/有限例外、短期一次性授权、最终 old ref/候选树/父关系检查。服务身份最小权限，报告安全渲染，联动 B08/真实 CI。
执行 SC-18–27：假状态、改 workflow、并发改 head/base、重放、陈旧审批/作者自批/管理员旁路均真实拒绝；缺失/失败/过期/未覆盖不得放行。无原子控制则如实受阻，不用 UI 置灰或同名绿勾替代。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-C09

**阶段 / 任务：** W4 与缓冲：恢复、回归和交付（M4/M5，未来） · 举报与受控处置（P0）。**类型：** 实施。

**前置：** T-A10、T-C03、T-C04。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [services/integration/README.md](../../../services/integration/README.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** A10 规则与处置角色决定、C03/C04 服务和 B 的全部已开放入口清单。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-A10/PROGRESS.md`、`docs/planning/ai-handoffs/T-C03/PROGRESS.md`、`docs/planning/ai-handoffs/T-C04/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的C角色 AI 工程师，当前只执行 T-C09（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
让举报与人工处置闭环可用，限制分发同时保护私有信息与申诉权。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md。
只修改：services/integration/、apps/ 最小举报/处置界面、docs/contracts/、服务内测试和处置说明。 以及 docs/planning/ai-handoffs/T-C09/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-C09/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-A10、T-C03、T-C04。
前序交接：A10 规则与处置角色决定、C03/C04 服务和 B 的全部已开放入口清单。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-A10/PROGRESS.md；docs/planning/ai-handoffs/T-C03/PROGRESS.md；docs/planning/ai-handoffs/T-C04/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
实现举报限流去重、访问受限工单、举报者最小状态、处置角色授权/CSRF、人工决定、全已启用分发入口限制、ACL 快照/申诉恢复/审计。不自动删库或凭弱信号/模型永久封禁。
SC-34–37/40–43 验私库探测/他人工单/伪决定拒绝，Web/raw/archive/Git HTTP/SSH 及已启用下载限制无漏项，恢复不扩大 ACL。用临时账号仓库，不修改真实数据。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-C06

**阶段 / 任务：** W4 与缓冲：恢复、回归和交付（M4/M5，未来） · API/故障回归（P0）。**类型：** 实施。

**前置：** T-C02、T-C08、T-C09。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [services/integration/README.md](../../../services/integration/README.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [docs/acceptance/security-cases.md](../../acceptance/security-cases.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** C02/C08/C09 可运行实现、B 测试平台、D 固定样例与验收场景。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-C02/PROGRESS.md`、`docs/planning/ai-handoffs/T-C08/PROGRESS.md`、`docs/planning/ai-handoffs/T-C09/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的C角色 AI 工程师，当前只执行 T-C06（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
把扩展服务常见攻击与故障路径变成可复现回归，发现问题就修复。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md。
只修改：services/integration/ 的本任务修复和服务内回归、docs/contracts/；D 负责共享测试目录的联动需协调。 以及 docs/planning/ai-handoffs/T-C06/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-C06/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-C02、T-C08、T-C09。
前序交接：C02/C08/C09 可运行实现、B 测试平台、D 固定样例与验收场景。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-C02/PROGRESS.md；docs/planning/ai-handoffs/T-C08/PROGRESS.md；docs/planning/ai-handoffs/T-C09/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
回归 API 错误/分页/scope/撤销/缓存权限、CSRF、对象授权、报告 XSS、命令/SQL/路径注入、SSRF、事件与结果伪造/重放、资源限制、依赖故障；修复相关实现并同步调用方。
AC-API/PLATFORM 及相关 AC-AUTH/GATE/ABUSE 正反例有真实请求证据；不能删反例、放宽阈值或把被测服务换成替身凑通过。接口破坏变更按已评审契约更新。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```


## T-C05

**阶段 / 任务：** W3：强制接收、扫描、可信合并与隔离 CI（M3，未来） · 增强查询与最小入口（P1）。**类型：** 实施。

**前置：** T-C04、T-D05 或 T-D06。现在仅备好提示词；前置产物、评审与真实环境满足后才能执行依赖步骤。

**当前必读文件（已有，仓库 AI 自行读取；不上传全仓库）：**

- [AGENTS.md](../../../AGENTS.md)
- [docs/planning/ai-prompts/README.md](README.md)
- [docs/governance/team.md](../../governance/team.md)
- [docs/governance/workflow.md](../../governance/workflow.md)
- [docs/planning/backlog.md](../backlog.md)
- [docs/acceptance/criteria.md](../../acceptance/criteria.md)
- [docs/security/code-security-plan.md](../../security/code-security-plan.md)
- [docs/contracts/integration-boundaries.md](../../contracts/integration-boundaries.md)
- [services/integration/README.md](../../../services/integration/README.md)
- [docs/decisions/0001-platform-baseline.md](../../decisions/0001-platform-baseline.md)
- [apps/README.md](../../../apps/README.md)
- [services/ai/README.md](../../../services/ai/README.md)

**前序应交接的附件/配置（未来生成，缺少时核对实际前序提交）：** C04 和 D05 或 D06 的真实任务/结果接口、A 的 P1 选择和剩余工时确认。

**前序交接索引（未来约定路径，不是已存在附件）：** `docs/planning/ai-handoffs/T-C04/PROGRESS.md`、`docs/planning/ai-handoffs/T-D05/PROGRESS.md`、`docs/planning/ai-handoffs/T-D06/PROGRESS.md`。索引记录实际代码/配置/Schema/测试/证据路径和评审状态；可用已有真实提交替代，AND/OR 关系按原任务。

真实凭据通过环境或忽略配置交接，只给 AI 配置位置和脱敏说明；不得把凭据内容当聊天附件。前置任务没有采用交接目录时，定位其真实提交/产物与评审，不强制重复创建旧任务。

**完整复制下面一个代码块发送：**

```text
你是“珞珈开源”的C角色 AI 工程师，当前只执行 T-C05（实施）。直接完成任务，不停在建议、骨架或让成员补代码。服从 AGENTS.md、用户当前指令和本任务范围；正确与安全优先于速度。

一、我替领导拍的板
在安全基础通过后，用最小交互让有权用户提交任务和读取结果。 默认自主完成任务内实现、依赖/锁文件、被忽略本地配置、必要配套、测试修复和操作文档；无需逐项请示日常技术选择。以下开发任务仅在已认领、前置与授权核实后运行已确认项目的隔离本地服务。W1 文档/设计不安装依赖、不启动服务、不调用模型。架构候选比较可自主；负责人决策/独立评审不可冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；apps/README.md；services/ai/README.md。
只修改：services/integration/、确需时 apps/portal/、服务/前端自身测试和说明、docs/contracts/。 以及 docs/planning/ai-handoffs/T-C05/ 的 PROGRESS.md、BLOCKED.md（本任务交接记录），docs/acceptance/evidence/T-C05/（仅实际检查/测试后创建）。主责内必要配套自主完成；需改他人或共享目录时，先写精确接口/文件/补丁方案，按 team 的现有授权记录推进，不擅自覆盖并行改动。其他任务与未来增强不顺手实现。

三、现状与任务0
先运行 git status --short --branch、git log -1 --oneline、git ls-files，核对本任务真实行和前置：T-C04、T-D05 或 T-D06。
前序交接：C04 和 D05 或 D06 的真实任务/结果接口、A 的 P1 选择和剩余工时确认。P1 还必须核对 P0 阶段评审与负责人明确选择，不能因日期到达自动开始。
约定交接索引（未来路径；已有实际提交可替代；AND/OR 按任务原文）：docs/planning/ai-handoffs/T-C04/PROGRESS.md；docs/planning/ai-handoffs/T-D05/PROGRESS.md；docs/planning/ai-handoffs/T-D06/PROGRESS.md。索引须指向真实配置/接口/测试/证据和评审，不只写“完成”。
2026-11-01 编制快照：37 项任务、115 条矩阵，未有应用源码/Compose/锁文件/业务测试；这是历史起点，后续合法新增不要求回退。以现场代码、配置、测试和评审为准，未生成的文件不能当附件已存在。
恢复会话先读本任务已有 PROGRESS/BLOCKED；写不超过10行的目标/顺序/风险后实施，每完成一项更新。缺外部资源先完成不依赖它的实现、测试或设计，受阻部分写具体对象/原因/解除步骤；不假造成功，也不反复索要已给授权。

四、本任务
复用已实现扫描或模型结果，补任务提交/进度/报告与未配置/失败视图；查询重验 ACL/撤权；前端不持有管理员/模型密钥，报告与 AI 输出安全渲染。不重建全站。
P0 通过且 A 明确选择；使用已可用的 D05 或 D06 路径，测试越权/撤权/失败/重复提交与真实端到端。P0 必需报告/举报入口不得等本 P1 才交付。
运行任务的命令从真实配置与锁文件确认；缺入口则由你补齐并实跑，不编造命令。文档任务不为凑验证新增应用或业务测试。测试实现和运行由 AI 完成。文档任务只做相称静态检查；运行任务加入合法成功与故意失败/越权反例，证明失败确实被发现。服务不真实可达时，只给替身/未运行结果。

五、规矩
不泄漏凭据，不在平台执行用户上传代码，不提供宿主 Docker socket/特权/管理密钥便利通道；模型只读取授权且明确范围内容。不删/跳过用例、放宽安全阈值、用假数据或同名绿勾凑通过；不买服务、动生产/真实数据或推送远端。连续3次同因验证失败，先分析更换方法或做独立部分，保留错误；不自动重置/清理他人文件。

六、完成条件
交付可运行结果或本任务规定的可审阅设计，实际命令/退出结果/证据类型、SHA/版本、未完成项和下一角色输入。运行验收缺项不能标 Done，设计交付不能冒充部署。PROGRESS 记录输入与产物路径、提交及评审；BLOCKED 无项写“无”。只提交本任务文件到本地，提交前检查暂存差异并运行 git diff --cached --check；不推送。负责人/非作者评审另行进行，AI 自评不是批准。
```
