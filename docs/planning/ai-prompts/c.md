# C：业务集成 AI 任务提示词

先读[使用说明](README.md)和[三类前置矩阵](../task-execution.md)。每个代码块是一条完整任务消息，不要把全文件发给 AI。先看该阶段的前置与交接资料，再复制一个代码块到仓库 AI 会话。原提示词编制于 2026-11-01；2026-11-12 按负责人确认的完成清单与双分支 CI 方案修订。先看[当前起点与模式边界](README.md)，已完成卡只作复核；正式前置仍按[任务清单](../backlog.md)与真实证据，demo 分项不得替代正式验收。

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

**当前状态：** 2026-11-12 负责人确认 T-C01 已完成（原 W1 文档、Schema/示例与静态检查范围）；先读[交接](../ai-handoffs/T-C01/handoff.json)，以下保留任务定义/复核，不重复实施，不扩展为后续运行或生产验收。

**任务：** 契约 v1 评审。

**可先开发：** 无。

**真实联调前置：** 无。

**最终验收前置：** 无。

**等待期间先交付：** 先写基础 Schema、示例与错误协议；资源上限先给可评审候选，B/D 草稿到位后对齐，不假签冻结。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序索引（未来约定路径）：** `无前序运行附件`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C01。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
冻结能并行实现的基础接口，先把身份、事件和任务约定说清。 本任务是 W1 文档/设计，只完成草稿、Schema/示例和静态检查；不安装运行依赖、不启服务或调用模型。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/architecture/system.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/contracts/；ADR/安全规则变更交协调评审，不改 B/D 目录。 以及 docs/planning/ai-handoffs/T-C01/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C01/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
任务状态：2026-11-12 负责人已确认 T-C01 完成，仅限原 W1 文档、Schema/示例与静态检查范围。本卡保留历史定义，默认只核对已有交接并交接下一任务；没有新的复核/修复指令时不重复实施，也不补造旧审批或解锁后续验收。
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无。
联调前置：无。
验收前置：无；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：无前序运行附件。前序应提供：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先写基础 Schema、示例与错误协议；资源上限先给可评审候选，B/D 草稿到位后对齐，不假签冻结。
补真实 OpenAPI/JSON Schema 草案和请求响应例子：用户/事件/worker 身份、ACL/撤权、事件验签、幂等冲突、租约重试、执行/覆盖/策略状态、错误、输入限额与报告保留。接收/最终 ref 授权待 C07 后冻结。
执行 Schema/示例一致性检查和静态文档检查；正例/越权/伪造/重复/故障预期齐全。C 提案经过 B/D 评审再记冻结，不能伪造签字；W1 不部署。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C02

**任务：** REST/Token 真实探针（P0）。

**当前状态：** 2026-11-12 负责人确认本任务已完成；已有交付： 2026-11-09 本机范围 Done：44项单元/协议测试及独立临时 Gitea28.3.0 的分页、scope、原Token撤销、私库和受控故障/限流均通过。原 PR #12 按用户专项授权由执行AI自检并合并；具体合并/清理状态见[证据](../../acceptance/evidence/T-C02/README.md)和[交接](../ai-handoffs/T-C02/handoff.json)。不冒签B/D人类审批，不开放B02主实例仓库写入；跨机、生产及C03/C07等仍按各自前置执行。

**可先开发：** T-A05、T-C01。

**真实联调前置：** T-B02、T-C01。

**最终验收前置：** T-B02、T-C01。

**等待期间先交付：** 先实现 API 客户端、分页/错误/撤销处理和协议替身测试；真实 Gitea 响应与越权验证等 B02。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** B02 URL/API/版本与测试账号安全配置方式，C01 基础契约及评审状态。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C02。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
用目标实例证明 API 访问和最小权限语义，不靠猜接口。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/ 中受审真实探针及服务内测试、本任务证据；共享 tests/integration/ 内容先与 D 协调。 以及 docs/planning/ai-handoffs/T-C02/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C02/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
任务状态：2026-11-12 负责人已确认 T-C02 完成，仅限受控本机 AC-API 范围。本卡保留历史定义，默认只核对已有交接并交接下一任务；没有新的复核/修复指令时不重复实施，也不补造旧审批或解锁后续验收。
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-C01。
联调前置：T-B02、T-C01。
验收前置：T-B02、T-C01；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）。前序应提供：B02 URL/API/版本与测试账号安全配置方式，C01 基础契约及评审状态。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先实现 API 客户端、分页/错误/撤销处理和协议替身测试；真实 Gitea 响应与越权验证等 B02。
实现可复用 API 客户端/探针：分页无遗漏重复、只读写入拒绝、撤销、无权库与上游故障、限流可重试。令牌从安全配置/请求头注入，不硬编码、打印或写 URL。
AC-API 在真实 B02 实例逐项执行；协议替身另标，不能代替真实。记录实际响应语义，GitHub 路由不能冒充 Gitea API。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C07

**任务：** 接收与策略适配能力实验（P0）。

**可先开发：** T-A05、T-C01。

**真实联调前置：** T-B02、T-B04、T-C01、T-D03。

**最终验收前置：** T-B02、T-B04、T-C01、T-D03。

**等待期间先交付：** 先实现最小接收/状态伪造/引用核验探针与案例；无真实版本/隔离输入时不宣称扩展点可用，不写生产控制器。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** B02 真实平台、B04 基础隔离通过、C01 设计、D03 固定 SHA 无害样例及版本信息。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D03/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C07。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
尽早验证底座能否守住接收与最终合并边界，避免完整开发后才发现不可行。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

模式约定：本任务涉及 CI/扫描时按 README 的 demo/kvm 分项执行；demo 只运行受审固定无害样例，正式独立 KVM 的缺失实测保持 NOT_RUN，原正式验收前置不因演示通过而满足。共享实现与模式配置分离，不把本任务扩大为全部 CI/AI 开发。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/research/security-sources.md；docs/acceptance/security-cases.md；docs/architecture/system.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/ 中最小受审探针、docs/contracts/ 实验协议与本任务记录；B 平台 hook/配置只交联动方案。 以及 docs/planning/ai-handoffs/T-C07/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C07/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-C01。
联调前置：T-B02、T-B04、T-C01、T-D03。
验收前置：T-B02、T-B04、T-C01、T-D03；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D03/handoff.json（或已核实旧交接记录）。前序应提供：B02 真实平台、B04 基础隔离通过、C01 设计、D03 固定 SHA 无害样例及版本信息。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先实现最小接收/状态伪造/引用核验探针与案例；无真实版本/隔离输入时不宣称扩展点可用，不写生产控制器。
在真实目标版本验证首写、HTTP/SSH/Web/API/merge/导入、hook 重同步/升级、普通写入者同名状态伪造、管理员旁路、候选绑定和最终 ref 原子校验；固定对象输入、预算与故障协议。不等待完整 C03。
提供精确复现、实际 ref/响应/身份；能可靠控制与不能控制的入口逐一结论。协议替身不能证明 Gitea 扩展点；失败则关闭未覆盖路径并给带证据的方案比较，不暗改核心或降低安全要求。
按实际模式记录探针配置与输入 SHA；demo 上的受审固定样例/替身可以验证接口逻辑，不能证明独立 KVM、任意用户代码隔离或学校环境可用。涉及执行仓库脚本、恶意内容或越界压力的动态步骤留到独立执行区，缺环境保留 NOT_RUN；不因 B04 demo 分项通过将正式前置标已满足。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan；公共改动基线 ZhiXieYunShu(Zhang)，模式专用改动按 README 核对已存在的 demo/single-server 或 feat/kvm-ci 目标及完整差异，记录依赖 PR/SHA、分层就绪状态和实际证据。交付各适用模式的 SHA、分支/PR、配置摘要、命令/结果、同格式交接和未完成项；根 handoff 按正式范围汇总，demo 通过不自动标 Done；按模板写下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C03

**任务：** 安全集成最小服务与会话（P0）。

**可先开发：** T-A05、T-C01。

**真实联调前置：** T-C02、T-C07。

**最终验收前置：** T-C02、T-C01、T-C07。

**等待期间先交付：** 先实现授权会话基础、ACL/CSRF/回调/撤权逻辑、迁移与本地测试；不得提前实现未证明的最终 ref 控制。真实授权联调/最终验收等 C02/C07。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** C02 API 实测、C01 已评审基础契约、C07 可行性结论及 B 的网络/凭据配置。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C03。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让扩展服务复用 Gitea 身份并正确控制访问，成员无需自己补登录安全代码。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

模式约定：本任务涉及 CI/扫描时按 README 的 demo/kvm 分项执行；demo 只运行受审固定无害样例，正式独立 KVM 的缺失实测保持 NOT_RUN，原正式验收前置不因演示通过而满足。共享实现与模式配置分离，不把本任务扩大为全部 CI/AI 开发。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/architecture/system.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/ 全部本任务代码/服务内测试/锁文件/迁移/运行说明；docs/contracts/。 以及 docs/planning/ai-handoffs/T-C03/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C03/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-C01。
联调前置：T-C02、T-C07。
验收前置：T-C02、T-C01、T-C07；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）。前序应提供：C02 API 实测、C01 已评审基础契约、C07 可行性结论及 B 的网络/凭据配置。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先实现授权会话基础、ACL/CSRF/回调/撤权逻辑、迁移与本地测试；不得提前实现未证明的最终 ref 控制。真实授权联调/最终验收等 C02/C07。
按已评审运行时实现 OAuth2 授权码、成熟会话库、回调/state/必要 PKCE、Cookie/CSRF/退出、实时仓库 ACL/撤权和跨库隔离。独立集成数据库账号，不保存第二套密码，不直接写 Gitea 表；配置模板与迁移/恢复成套。
AC-AUTH/PLATFORM 会话分项可执行测试和真实集成；伪身份头、错回调/state、CSRF、撤权与 Gitea 不可达拒绝。修复到相关检查通过，不以登录页面存在交差。
目标地址、身份与配置按 demo/kvm 分离，服务逻辑保持共用；共机演示不扩大 OAuth scope、报告 ACL 或数据库权限，不把演示账号/固定样例许可当普通用户授权。读取前序时核对模式记录，demo 结果不能代填正式隔离或安全前置。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan；公共改动基线 ZhiXieYunShu(Zhang)，模式专用改动按 README 核对已存在的 demo/single-server 或 feat/kvm-ci 目标及完整差异，记录依赖 PR/SHA、分层就绪状态和实际证据。交付各适用模式的 SHA、分支/PR、配置摘要、命令/结果、同格式交接和未完成项；根 handoff 按正式范围汇总，demo 通过不自动标 Done；按模板写下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C04

**任务：** 持久任务与安全事件（P0）。

**可先开发：** T-A05、T-C01。

**真实联调前置：** T-C03、T-C01。

**最终验收前置：** T-C03、T-C01。

**等待期间先交付：** 先实现任务表/租约/幂等/结果绑定、迁移和可信合成输入单元测试；真实 webhook/会话/worker 联调等 C03 和相应协议到位。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** C03 可运行服务、C01 契约、B 的测试平台和 D 的 worker 输入/输出评审。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C03/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C04。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
使事件与任务在重启、重复投递和规则变化后仍可靠且结果可信。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

模式约定：本任务涉及 CI/扫描时按 README 的 demo/kvm 分项执行；demo 只运行受审固定无害样例，正式独立 KVM 的缺失实测保持 NOT_RUN，原正式验收前置不因演示通过而满足。共享实现与模式配置分离，不把本任务扩大为全部 CI/AI 开发。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/ 的队列/任务/事件/结果与服务内测试/迁移、docs/contracts/。 以及 docs/planning/ai-handoffs/T-C04/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C04/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-C01。
联调前置：T-C03、T-C01。
验收前置：T-C03、T-C01；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C03/handoff.json（或已核实旧交接记录）。前序应提供：C03 可运行服务、C01 契约、B 的测试平台和 D 的 worker 输入/输出评审。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先实现任务表/租约/幂等/结果绑定、迁移和可信合成输入单元测试；真实 webhook/会话/worker 联调等 C03 和相应协议到位。
实现原子持久接收、原始 body 验签、delivery 幂等、持久任务/租约/有界重试/终态、refs 对账、规则情报重扫、worker 任务绑定与报告 ACL。执行状态、覆盖、情报和策略判定分开。
AC-JOB/PLATFORM 测重启/重复/同键异体/伪签名/漏事件/过期租约/跨库/撤权；真实 webhook 与替身各记录。HTTP 200 或退出0不自动表示安全通过。
按与 B/D 评审的契约把执行模式、环境/配置摘要与任务、租约、输入 SHA 和报告来源绑定，拒绝结果跨模式复用或旧租约回写；迁移按现有存量记录制定兼容策略，不擅改已冻结接口。demo 容器与 kvm VM 共用任务状态语义，执行成功、清理失败和最终策略判定分别记录；回收未确认前不当作可安全复用环境。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan；公共改动基线 ZhiXieYunShu(Zhang)，模式专用改动按 README 核对已存在的 demo/single-server 或 feat/kvm-ci 目标及完整差异，记录依赖 PR/SHA、分层就绪状态和实际证据。交付各适用模式的 SHA、分支/PR、配置摘要、命令/结果、同格式交接和未完成项；根 handoff 按正式范围汇总，demo 通过不自动标 Done；按模板写下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C08

**任务：** 可信结果与合并控制（P0）。

**可先开发：** T-A05、T-C01、T-C07。

**真实联调前置：** T-C04、T-B08、T-D05、T-D08、T-B05、T-D04。

**最终验收前置：** T-C04、T-B08、T-D05、T-D08、T-B05、T-D04。

**等待期间先交付：** C07 可行性成立后先实现证据绑定/授权时效/审批事项状态机及合成输入测试；真实可信报告、最终 ref、并发与绕过联调等各前置完成。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** C04/B08/D05/D08/B05/D04 已实现并供真实证据；最终 ref 和状态来源协议由 C07 验证。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D04/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C08。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
只有可信的精确候选、有效人工评审与必需检查满足时才允许最终合并。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

模式约定：本任务涉及 CI/扫描时按 README 的 demo/kvm 分项执行；demo 只运行受审固定无害样例，正式独立 KVM 的缺失实测保持 NOT_RUN，原正式验收前置不因演示通过而满足。共享实现与模式配置分离，不把本任务扩大为全部 CI/AI 开发。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md；apps/README.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/、docs/contracts/、必要的 apps/ 最小评审界面和服务内测试；B 接收配置/D 测试联动先交文件方案。 以及 docs/planning/ai-handoffs/T-C08/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C08/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-C01、T-C07。
联调前置：T-C04、T-B08、T-D05、T-D08、T-B05、T-D04。
验收前置：T-C04、T-B08、T-D05、T-D08、T-B05、T-D04；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D04/handoff.json（或已核实旧交接记录）。前序应提供：C04/B08/D05/D08/B05/D04 已实现并供真实证据；最终 ref 和状态来源协议由 C07 验证。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
C07 可行性成立后先实现证据绑定/授权时效/审批事项状态机及合成输入测试；真实可信报告、最终 ref、并发与绕过联调等各前置完成。
实现平台证据台账、repo/head/base/candidate/policy/tool/rule/intelligence 绑定、结果时效、审批/未解决事项/有限例外、短期一次性授权、最终 old ref/候选树/父关系检查。服务身份最小权限，报告安全渲染，联动 B08/真实 CI。
执行 SC-18–27：假状态、改 workflow、并发改 head/base、重放、陈旧审批/作者自批/管理员旁路均真实拒绝；缺失/失败/过期/未覆盖不得放行。无原子控制则如实受阻，不用 UI 置灰或同名绿勾替代。
将 demo/kvm、执行节点、运行时/配置摘要和清理状态纳入受信来源校验，接口调整先与 B/D 对齐；同名 Actions 状态或 demo PASS 不能满足正式 luojia/ci 证据。正式候选不得靠演示分支、修改模式字段、AI 建议或缺失 KVM 实测绕过门禁；跨模式伪报告、清理失败和旧环境证据必须有拒绝回归。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan；公共改动基线 ZhiXieYunShu(Zhang)，模式专用改动按 README 核对已存在的 demo/single-server 或 feat/kvm-ci 目标及完整差异，记录依赖 PR/SHA、分层就绪状态和实际证据。交付各适用模式的 SHA、分支/PR、配置摘要、命令/结果、同格式交接和未完成项；根 handoff 按正式范围汇总，demo 通过不自动标 Done；按模板写下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C09

**任务：** 举报与受控处置（P0）。

**可先开发：** T-A05、T-A10、T-C01。

**真实联调前置：** T-A10、T-C03、T-C04。

**最终验收前置：** T-A10、T-C03、T-C04。

**等待期间先交付：** 先写举报/工单/人工决定/ACL 快照与恢复状态机和服务内测试；真实分发限制等 C03/C04 与 B 入口清单，不操作真实仓库。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** A10 规则与处置角色决定、C03/C04 服务和 B 的全部已开放入口清单。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A10/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C09。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让举报与人工处置闭环可用，限制分发同时保护私有信息与申诉权。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

模式约定：本任务涉及 CI/扫描时按 README 的 demo/kvm 分项执行；demo 只运行受审固定无害样例，正式独立 KVM 的缺失实测保持 NOT_RUN，原正式验收前置不因演示通过而满足。共享实现与模式配置分离，不把本任务扩大为全部 CI/AI 开发。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/、apps/ 最小举报/处置界面、docs/contracts/、服务内测试和处置说明。 以及 docs/planning/ai-handoffs/T-C09/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C09/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-A10、T-C01。
联调前置：T-A10、T-C03、T-C04。
验收前置：T-A10、T-C03、T-C04；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A10/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）。前序应提供：A10 规则与处置角色决定、C03/C04 服务和 B 的全部已开放入口清单。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先写举报/工单/人工决定/ACL 快照与恢复状态机和服务内测试；真实分发限制等 C03/C04 与 B 入口清单，不操作真实仓库。
实现举报限流去重、访问受限工单、举报者最小状态、处置角色授权/CSRF、人工决定、全已启用分发入口限制、ACL 快照/申诉恢复/审计。不自动删库或凭弱信号/模型永久封禁。
SC-34–37/40–43 验私库探测/他人工单/伪决定拒绝，Web/raw/archive/Git HTTP/SSH 及已启用下载限制无漏项，恢复不扩大 ACL。用临时账号仓库，不修改真实数据。
举报/处置逻辑保持共用，demo/kvm 分别绑定实际实例、仓库和角色；演示限制不替代正式分发入口控制，AI 仅辅助建议。不得借演示测试访问真实用户私库、触发正式删除或修改生产权限。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan；公共改动基线 ZhiXieYunShu(Zhang)，模式专用改动按 README 核对已存在的 demo/single-server 或 feat/kvm-ci 目标及完整差异，记录依赖 PR/SHA、分层就绪状态和实际证据。交付各适用模式的 SHA、分支/PR、配置摘要、命令/结果、同格式交接和未完成项；根 handoff 按正式范围汇总，demo 通过不自动标 Done；按模板写下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C06

**任务：** API/故障回归（P0）。

**可先开发：** T-A05、T-C01。

**真实联调前置：** T-C02、T-C08、T-C09。

**最终验收前置：** T-C02、T-C08、T-C09。

**等待期间先交付：** 先把接口/故障/攻击反例做成可运行测试与合成数据；目标服务未实现的真实路径保持 NOT_RUN，服务到位后由 AI 修复回归。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** C02/C08/C09 可运行实现、B 测试平台、D 固定样例与验收场景。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C09/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C06。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
把扩展服务常见攻击与故障路径变成可复现回归，发现问题就修复。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

模式约定：本任务涉及 CI/扫描时按 README 的 demo/kvm 分项执行；demo 只运行受审固定无害样例，正式独立 KVM 的缺失实测保持 NOT_RUN，原正式验收前置不因演示通过而满足。共享实现与模式配置分离，不把本任务扩大为全部 CI/AI 开发。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/ 的本任务修复和服务内回归、docs/contracts/；D 负责共享测试目录的联动需协调。 以及 docs/planning/ai-handoffs/T-C06/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C06/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-C01。
联调前置：T-C02、T-C08、T-C09。
验收前置：T-C02、T-C08、T-C09；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C09/handoff.json（或已核实旧交接记录）。前序应提供：C02/C08/C09 可运行实现、B 测试平台、D 固定样例与验收场景。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先把接口/故障/攻击反例做成可运行测试与合成数据；目标服务未实现的真实路径保持 NOT_RUN，服务到位后由 AI 修复回归。
回归 API 错误/分页/scope/撤销/缓存权限、CSRF、对象授权、报告 XSS、命令/SQL/路径注入、SSRF、事件与结果伪造/重放、资源限制、依赖故障；修复相关实现并同步调用方。
AC-API/PLATFORM 及相关 AC-AUTH/GATE/ABUSE 正反例有真实请求证据；不能删反例、放宽阈值或把被测服务换成替身凑通过。接口破坏变更按已评审契约更新。
补充模式/环境/策略摘要不匹配、demo 报告冒充正式、销毁失败仍回写成功及旧身份重放的反例；与 B/D 的实际契约一致。安全攻击/逃逸和任意仓库执行不在共机演示节点补跑，缺学校 KVM 的覆盖明确列 NOT_RUN，不把接口替身当实机通过。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan；公共改动基线 ZhiXieYunShu(Zhang)，模式专用改动按 README 核对已存在的 demo/single-server 或 feat/kvm-ci 目标及完整差异，记录依赖 PR/SHA、分层就绪状态和实际证据。交付各适用模式的 SHA、分支/PR、配置摘要、命令/结果、同格式交接和未完成项；根 handoff 按正式范围汇总，demo 通过不自动标 Done；按模板写下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C05

**任务：** 增强查询与最小入口（P1）。

**可先开发：** T-A07、T-C04（还需 A 选择 P1）。

**真实联调前置：** T-A07、T-C04、T-D05 或 T-D06。

**最终验收前置：** T-A07、T-C04、T-D05 或 T-D06。

**等待期间先交付：** P1 已选后先实现必要任务视图、查询与安全渲染；未选不抢 P0，真实可用结果路径按 D05 或 D06 选一个联调。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** C04 和 D05 或 D06 的真实任务/结果接口、A 的 P1 选择和剩余工时确认。P1 还必须核对 P0 阶段评审与负责人明确选择，不能因日期到达自动开始。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D06/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C05。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
在安全基础通过后，用最小交互让有权用户提交任务和读取结果。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

模式约定：本任务涉及 CI/扫描时按 README 的 demo/kvm 分项执行；demo 只运行受审固定无害样例，正式独立 KVM 的缺失实测保持 NOT_RUN，原正式验收前置不因演示通过而满足。共享实现与模式配置分离，不把本任务扩大为全部 CI/AI 开发。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；apps/README.md；services/ai/README.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/、确需时 apps/portal/、服务/前端自身测试和说明、docs/contracts/。 以及 docs/planning/ai-handoffs/T-C05/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C05/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A07、T-C04（还需 A 选择 P1）。
联调前置：T-A07、T-C04、T-D05 或 T-D06。
验收前置：T-A07、T-C04、T-D05 或 T-D06；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D06/handoff.json（或已核实旧交接记录）。前序应提供：C04 和 D05 或 D06 的真实任务/结果接口、A 的 P1 选择和剩余工时确认。P1 还必须核对 P0 阶段评审与负责人明确选择，不能因日期到达自动开始。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
P1 已选后先实现必要任务视图、查询与安全渲染；未选不抢 P0，真实可用结果路径按 D05 或 D06 选一个联调。
复用已实现扫描或模型结果，补任务提交/进度/报告与未配置/失败视图；查询重验 ACL/撤权；前端不持有管理员/模型密钥，报告与 AI 输出安全渲染。不重建全站。
P0 通过且 A 明确选择；使用已可用的 D05 或 D06 路径，测试越权/撤权/失败/重复提交与真实端到端。P0 必需报告/举报入口不得等本 P1 才交付。
查询与页面明确区分受限演示结果、正式验证结果和未运行项；来源模式由可信服务确定，不相信前端传入的 demo/kvm 标记。演示成功不解锁本任务 P1，不生成假的 AI/扫描报告。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan；公共改动基线 ZhiXieYunShu(Zhang)，模式专用改动按 README 核对已存在的 demo/single-server 或 feat/kvm-ci 目标及完整差异，记录依赖 PR/SHA、分层就绪状态和实际证据。交付各适用模式的 SHA、分支/PR、配置摘要、命令/结果、同格式交接和未完成项；根 handoff 按正式范围汇总，demo 通过不自动标 Done；按模板写下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```
