# B：平台与部署 AI 任务提示词

先读[使用说明](README.md)和[三类前置矩阵](../task-execution.md)。每个代码块是一条完整任务消息，不要把全文件发给 AI。先看该阶段的前置与交接资料，再复制一个代码块到仓库 AI 会话。原提示词编制于 2026-11-01；2026-11-12 按负责人确认的完成清单与双分支 CI 方案修订。先看[当前起点与模式边界](README.md)，已完成卡只作复核；正式前置仍按[任务清单](../backlog.md)与真实证据，demo 分项不得替代正式验收。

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

**当前状态：** 2026-11-12 负责人确认 T-B01 已完成（原 W1 文档、Schema/示例与静态检查范围）；先读[交接](../ai-handoffs/T-B01/handoff.json)，以下保留任务定义/复核，不重复实施，不扩展为后续运行或生产验收。

**任务：** 平台可行性设计。

**可先开发：** 无。

**真实联调前置：** 无。

**最终验收前置：** 无。

**等待期间先交付：** 独立完成版本/资源/存储/隔离/恢复草稿；C/D 输入未定时注明假设，不停在等待。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** 无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。

**前序索引（未来约定路径）：** `无前序运行附件`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 B 角色 AI 工程师，协助周子哲（GitHub：qwqwq397），只执行 T-B01。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
给核心部署和接收安全选择能验证、能维护的组件组合。 本任务是 W1 文档/设计，只完成草稿、Schema/示例和静态检查；不安装运行依赖、不启服务或调用模型。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/research/sources.md；docs/research/security-sources.md；docs/decisions/0002-code-security-baseline.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/architecture/system.md、docs/onboarding/development.md；ADR/安全策略变更先交协调评审稿。 以及 docs/planning/ai-handoffs/T-B01/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B01/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
任务状态：2026-11-12 负责人已确认 T-B01 完成，仅限原 W1 文档、Schema/示例与静态检查范围。本卡保留历史定义，默认只核对已有交接并交接下一任务；没有新的复核/修复指令时不重复实施，也不补造旧审批或解锁后续验收。
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：无。
联调前置：无。
验收前置：无；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：无前序运行附件。前序应提供：无前序运行附件；使用当前设计文件即可。未决版本、资源或人工评审要如实登记。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
独立完成版本/资源/存储/隔离/恢复草稿；C/D 输入未定时注明假设，不停在等待。
现场只读查 WSL/工具/资源；查官方版本兼容、安全公告、许可和镜像方案，选代理候选。设计存储/端口/凭据/一致备份，以及首写、全入口、签名、最终 ref、重同步/升级实验；平台与独立执行区分别估算。
交精确候选与证据日期、资源预算和实验判据；命令版本不当作 Engine/应用通过。W1 不安装依赖、不启动服务，不把 Gitea 1.25 调研线当部署版本。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-B02

**当前状态：** 2026-11-12 负责人确认 T-B02 已完成（受控本机核心部署范围）；先读[交接](../ai-handoffs/T-B02/handoff.json)，以下保留任务定义/复核，不重复实施，不扩展为后续运行或生产验收。

**任务：** 核心开发部署（P0）。

**可先开发：** T-A05。

**真实联调前置：** T-A05。

**最终验收前置：** T-A05。

**等待期间先交付：** 完成实际 Compose/配置、独立凭据注入和启动维护说明；本机 Engine 不可用仍交完整配置与静态检查，不能报已部署。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** A05 已通过的文档验收、A03 已确认候选版本与 B01 资源/端口设计；本机工具需重新检查。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 B 角色 AI 工程师，协助周子哲（GitHub：qwqwq397），只执行 T-B02。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让受控核心平台能够真实启动、停止、持久化，并让 C/D 有明确的接入方式。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/research/sources.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：infra/platform/、docs/onboarding/development.md、B 负责的必要脚本与配置模板。 以及 docs/planning/ai-handoffs/T-B02/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B02/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
任务状态：2026-11-12 负责人已确认 T-B02 完成，仅限受控本机核心部署范围。本卡保留历史定义，默认只核对已有交接并交接下一任务；没有新的复核/修复指令时不重复实施，也不补造旧审批或解锁后续验收。
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05。
联调前置：T-A05。
验收前置：T-A05；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）。前序应提供：A05 已通过的文档验收、A03 已确认候选版本与 B01 资源/端口设计；本机工具需重新检查。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
完成实际 Compose/配置、独立凭据注入和启动维护说明；本机 Engine 不可用仍交完整配置与静态检查，不能报已部署。
依据已确认候选基线实现 Gitea/PG/代理配置，锁定版本摘要，独立数据库账号和卷，随机凭据放忽略配置，提供 TLS/SSH/URL/健康检查与完整启动停止命令。自主安装任务依赖并修复兼容问题。
验证配置、服务就绪、HTTPS/SSH、URL、数据库不可公开访问和重启后临时数据保留；命令不存在则先实现并实跑。未覆盖写入口关闭，仅受控测试，不挂宿主 socket。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-B04

**任务：** 执行区资源与隔离方案（P0）。

**可先开发：** T-A05。

**真实联调前置：** T-B02；demo 需明确共机测试对象与受审基础探针，kvm 需独立且实际可用的 KVM 执行节点。

**最终验收前置：** T-A05、T-B02；正式范围另需 KVM 基础隔离实测与 D 复核，demo 分项单独记录。

**等待期间先交付：** 先核对 PR #16/#18 与已完成 A05/B02，完成容器演示和 KVM 两后端的生命周期、门禁、固定探针与本地故障测试；demo 基础复核及学校 KVM 动态验收分别推进，不整项等资源。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** A05/B02 证据，PR #16/#18 的精确 SHA 与差异，demo 共机测试对象和 D 基础复核；学校独立 KVM 节点/网络与安全配置待提供，不阻塞本地实现。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 B 角色 AI 工程师，协助周子哲（GitHub：qwqwq397），只执行 T-B04。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
在 CI 与扫描执行前给出真实隔离执行资源和动态拒绝证据。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

模式约定：本任务涉及 CI/扫描时按 README 的 demo/kvm 分项执行；demo 只运行受审固定无害样例，正式独立 KVM 的缺失实测保持 NOT_RUN，原正式验收前置不因演示通过而满足。共享实现与模式配置分离，不把本任务扩大为全部 CI/AI 开发。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：infra/runner/、infra/scanner/、B 的隔离资源/网络/销毁说明；相关 D 测试先交评审方案。 以及 docs/planning/ai-handoffs/T-B04/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B04/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05。
联调前置：T-B02；demo 需明确共机测试对象/固定探针，kvm 需独立可用 KVM 节点；两模式分别复核。
验收前置：T-A05、T-B02；正式范围需 KVM 实测与 D 复核，demo 分项单列，不互相替代。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）。前序应提供：A05/B02 证据，PR #16/#18 的精确 SHA 与差异，demo 共机测试对象和 D 基础复核；学校独立 KVM 节点/网络与安全配置待提供，不阻塞本地实现。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先核对 PR #16 的 KVM/QEMU 草案和 PR #18 的独立 ECS 容器探针，记录精确 SHA、代码/配置差异、可复用内容和未完成项；不覆盖原证据、不直接把两份同名控制器拼接为已验收实现。A05/B02 已完成，B04 不在已完成清单。
核对 origin、最新公共基线和归属后，建立或续用 demo/single-server、feat/kvm-ci 两个交付分支并记录共同起始 SHA；已有他人同名分支不覆盖。公共实现先走默认分支 PR，再经正常同步进入两分支；模式专用改动使用各自任务分支和目标 PR，按 README 交接，不整支混合两模式配置。
在 infra/runner/ 实现共用的创建、执行、取消、超时、销毁、残留核验和启动时回收接口，分别提供 demo 容器与 kvm VM 后端、显式模式配置、预检、镜像/工具锁和维护命令；保持平台和业务逻辑共用。每次环境使用唯一 ID 和独立临时存储，清理按精确归属处理，不能广泛删除其他容器/VM/磁盘。正常结束、启动失败、取消、超时、日志失败、进程崩溃和控制器重启均有回收路径；清理失败保留审计、暂停节点新作业，不报告环境可复用。
demo 对应 demo/single-server：平台和专用执行容器共机，仅配置受审固定仓库/精确提交/工作流的许可清单，不接任意用户/外部 fork 作业。先运行不含仓库代码的受审固定探针，验证平台卷、DB/管理接口、元数据、宿主 socket、非必要网络和凭据不可访问，落实 CPU/内存/PID/磁盘/时长/并发限额与下一环境无标记。执行运行时与平台 Docker daemon 分离，job 无宿主 socket、特权或平台挂载；必要 Gitea 取任务/回传仅经最小受限路径。D 复核该模式基础探针后才能交 B05 演示；不能以 PR #18 的独立节点证据替代当前共机复验，也不做平台上攻击/逃逸试验。
kvm 对应 feat/kvm-ci：平台节点和执行节点分离，每作业新建独立 KVM VM、临时磁盘及单作业身份，无宿主共享目录/管理 socket/平台秘密。先完整实现与测试镜像校验、启动/就绪/执行/终止、超时强杀进程树、临时盘回收、重启后孤儿回收、磁盘/资源硬上限及节点暂停；禁止缺 KVM 时静默退回容器或 TCG。固定基础探针通过和 D 复核后再运行 B05 作业。
本地运行单元/故障替身测试，覆盖双模式配置混用、KVM 缺失、镜像漂移、启动中断、重复销毁、超时/取消、清理失败、重启回收和残留；替身不得标为 VM 验证。无学校资源时仍完成可运行代码/配置/测试、部署与验收命令；真实 VM 启动、网络/资源和销毁逐项 NOT_RUN。分别交 demo/kvm 记录，正式 AC-ISO 基础结论保持待实测/复核，不以 demo 成功标 B04 整体 Done。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan；公共改动基线 ZhiXieYunShu(Zhang)，模式专用改动按 README 核对已存在的 demo/single-server 或 feat/kvm-ci 目标及完整差异，记录依赖 PR/SHA、分层就绪状态和实际证据。交付各适用模式的 SHA、分支/PR、配置摘要、命令/结果、同格式交接和未完成项；根 handoff 按正式范围汇总，demo 通过不自动标 Done；按模板写下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-B03

**当前状态：** 2026-11-12 负责人确认 T-B03 已完成（受控本机核心协作与权限分项）；先读[交接](../ai-handoffs/T-B03/handoff.json)，以下保留任务定义/复核，不重复实施，不扩展为后续运行或生产验收。

**任务：** 核心协作和权限演示（P0）。

**可先开发：** T-A05。

**真实联调前置：** T-B02。

**最终验收前置：** T-B02。

**等待期间先交付：** 先写核心权限/协作检查与平台设置方案；临时账号与实例就绪后实际执行，未配门禁只记核心分项。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** B02 的实际 URL、SSH 入口、版本、启动说明、临时账号创建与凭据注入方式。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 B 角色 AI 工程师，协助周子哲（GitHub：qwqwq397），只执行 T-B03。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让核心仓库协作和权限真正可用，同时保留尚未完成安全门禁的边界。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/research/github-feature-matrix.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：B 的平台设置/操作说明与 infra/platform/ 配置、本任务独立证据；修复只限 B 范围。 以及 docs/planning/ai-handoffs/T-B03/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B03/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
任务状态：2026-11-12 负责人已确认 T-B03 完成，仅限受控本机核心协作与权限分项。本卡保留历史定义，默认只核对已有交接并交接下一任务；没有新的复核/修复指令时不重复实施，也不补造旧审批或解锁后续验收。
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05。
联调前置：T-B02。
验收前置：T-B02；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）。前序应提供：B02 的实际 URL、SSH 入口、版本、启动说明、临时账号创建与凭据注入方式。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先写核心权限/协作检查与平台设置方案；临时账号与实例就绪后实际执行，未配门禁只记核心分项。
用临时公私库和五类角色验证 clone/push、分支/tag、PR/Issue/组织。设置保护分支、可信签名与 Squash；检查模板真实生效。故障自主修复本任务配置并回归。
记录 AC-CORE/AUTH 核心分项；验证直推/强推/越权拒绝及 Squash 签名/内容。可信来源/最终 ref 待 C08 复验，不能把原生绿勾当完整安全通过。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan、基线 ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付 SHA、分支/PR、命令/结果、handoff.json、未完成项和下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-B05

**任务：** Runner 与可信示例工作流（P0）。

**可先开发：** T-A05。

**真实联调前置：** T-B04、T-B03；demo 使用经 D 复核的 B04 demo 基础探针，kvm 使用经复核的独立 KVM 隔离结果。

**最终验收前置：** T-B04、T-B03；正式范围不接受 demo 分项代替 KVM 实测，完整 AC-CI 另按原判据。

**等待期间先交付：** 先实现共用的 Gitea Actions/Runner/工作流与状态链路；demo 待 B04 对应模式基础探针和 D 复核，kvm 代码与替身测试先完成，真实 VM 作业待其隔离通过。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** B04 对应 demo/kvm 模式的基础探针与 D 复核、生命周期接口/源码 SHA/配置摘要，B03 核心权限、固定无害样例；令牌只安全注入。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 B 角色 AI 工程师，协助周子哲（GitHub：qwqwq397），只执行 T-B05。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
在已证明的基础隔离上运行真实 CI，并正确关联作业状态与提交。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

模式约定：本任务涉及 CI/扫描时按 README 的 demo/kvm 分项执行；demo 只运行受审固定无害样例，正式独立 KVM 的缺失实测保持 NOT_RUN，原正式验收前置不因演示通过而满足。共享实现与模式配置分离，不把本任务扩大为全部 CI/AI 开发。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：infra/runner/、平台所用 .gitea/workflows/ 或 .github/workflows/、受审固定样例和 B 操作说明。 以及 docs/planning/ai-handoffs/T-B05/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B05/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05。
联调前置：T-B04、T-B03；demo/kvm 分别核对 B04 对应模式基础探针和 D 复核，不要求 demo 等学校实机，也不借 demo 解锁 KVM 作业。
验收前置：T-B04、T-B03；正式范围需对应 KVM 实测和独立评审，demo 单列，完整 AC-CI 按原判据。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）。前序应提供：B04 对应 demo/kvm 模式的基础探针与 D 复核、生命周期接口/源码 SHA/配置摘要，B03 核心权限、固定无害样例；令牌只安全注入。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先完成 Gitea 原生 Actions 与锁定版本官方 Runner 的共用触发、排队、日志、取消/超时和结果链路；实际复核单作业 ephemeral 能力和身份撤销语义，不把 daemon --once 退出当作凭据撤销。环境生命周期复用 B04 接口，不另写两套 CI 业务逻辑或重复实现 B04。
demo/single-server 仅在 B04 demo 基础探针与 D 复核、B03 平台权限到位后运行团队审过的固定无害仓库/提交/工作流；准入在执行前检查精确对象，拒绝未知 SHA、改 workflow、fork 和高权触发器。每 job 新容器与工作区，固定 action/image 摘要，不给 job 宿主 Docker socket、平台目录/管理钥匙；不复用平台 Docker daemon 为执行后端。扫描是否已运行、覆盖与 AI 建议分别真实显示，必需检查缺失拒绝；没有模型时不伪造 AI 评审，也不因 AI 无发现放行未审代码。
feat/kvm-ci 为每个作业调用 B04 创建新 VM，仅领取一个 job，运行后销毁 VM、临时磁盘和身份材料。长效注册/管理/可信 status 写凭据留在可信控制面，job 不可读取；Runner 自身的单作业身份与执行容器分离，VM 内所需运行时管理能力不暴露给 job。源码获取、必要依赖/缓存与日志回传采用受限通道，具体协议与 B/C/D 对齐，禁止任意外网、宿主共享路径或跨作业可写缓存。
验证 ACT-01/02/04/07/09：push/PR 触发匹配精确提交，成功、故意失败、排队、离线、取消、超时和清理失败都真实呈现；结果包含输入/工作流/配置摘要与模式，执行成功不掩盖清理失败。Actions 绿勾不等于 C08 可信 luojia/ci；必需任务不能由仓库 PR 改成空成功。平台不提供可靠准入/权限控制时拒绝该触发路径并记录受阻，不为页面效果放宽。
kvm 的配置/服务内测试可先完成；真实 VM 作业待 B04 对应隔离和 D 复核。demo 与 kvm 使用同一组无害正反样例及一致结果语义，另记真实集成与替身；完整身份/销毁由 D04、可信合并由 C08 复验，不以演示成功将正式 AC-CI 或 B05 整体标 Done。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan；公共改动基线 ZhiXieYunShu(Zhang)，模式专用改动按 README 核对已存在的 demo/single-server 或 feat/kvm-ci 目标及完整差异，记录依赖 PR/SHA、分层就绪状态和实际证据。交付各适用模式的 SHA、分支/PR、配置摘要、命令/结果、同格式交接和未完成项；根 handoff 按正式范围汇总，demo 通过不自动标 Done；按模板写下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-B08

**任务：** 全局接收与引用保护（P0）。

**可先开发：** T-A05、T-C07。

**真实联调前置：** T-C07、T-D08、T-B03、T-B04。

**最终验收前置：** T-C07、T-D08、T-B03。

**等待期间先交付：** C07 证明正式扩展点后先实现薄适配和策略配置/逻辑测试；真实接收需要 D08/B03/B04 到位，未覆盖入口继续关闭。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** C07 最终 ref/入口能力结论、D08 密钥扫描协议/结果、B03 设置，及 B04 隔离资源。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 B 角色 AI 工程师，协助周子哲（GitHub：qwqwq397），只执行 T-B08。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让正式引用发布前的全局策略在新库、全入口和维护后都实际生效。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

模式约定：本任务涉及 CI/扫描时按 README 的 demo/kvm 分项执行；demo 只运行受审固定无害样例，正式独立 KVM 的缺失实测保持 NOT_RUN，原正式验收前置不因演示通过而满足。共享实现与模式配置分离，不把本任务扩大为全部 CI/AI 开发。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md；docs/research/security-sources.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：infra/platform/、B 的受审薄适配 scripts/ 和入口/升级/恢复说明；integration/scanner 的协议变更交 C/D。 以及 docs/planning/ai-handoffs/T-B08/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B08/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-C07。
联调前置：T-C07、T-D08、T-B03、T-B04。
验收前置：T-C07、T-D08、T-B03；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）。前序应提供：C07 最终 ref/入口能力结论、D08 密钥扫描协议/结果、B03 设置，及 B04 隔离资源。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
C07 证明正式扩展点后先实现薄适配和策略配置/逻辑测试；真实接收需要 D08/B03/B04 到位，未覆盖入口继续关闭。
落实对象/ref 完整性、普通 blob >100 MiB、密钥与资源限制、整组 ref 拒收；保护新库首写、HTTP/SSH/Web/API/merge 等入口，保留 Gitea 必要 hook，不开放普通用户脚本。接入 D08/C07 已验证协议。
执行 SC-01–09；中间提交、tag、多 ref、规则缺失/超时/漏装、重同步/升级后正式 refs 不变或按合法输入更新。无可靠最终扩展点不开放，不用 webhook 事后撤回冒充拒收。
区分 demo 的固定样例入口与正式用户写入口：演示许可清单不是全局接收安全策略，不能通过切分支或模式绕过同一候选的必需检查。生产接收/扫描仍使用经复核的独立执行区；同机容器演示不使本任务的正式隔离前置满足。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan；公共改动基线 ZhiXieYunShu(Zhang)，模式专用改动按 README 核对已存在的 demo/single-server 或 feat/kvm-ci 目标及完整差异，记录依赖 PR/SHA、分层就绪状态和实际证据。交付各适用模式的 SHA、分支/PR、配置摘要、命令/结果、同格式交接和未完成项；根 handoff 按正式范围汇总，demo 通过不自动标 Done；按模板写下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-B06

**任务：** 一致备份与空白恢复（P0）。

**可先开发：** T-A05、T-B02。

**真实联调前置：** T-A06、T-B08。

**最终验收前置：** T-A06、T-B08。

**等待期间先交付：** 先完成按模式区分的平台备份/恢复和队列暂停脚本；保留配置与清理台账，不备份临时作业盘、工作区或一次性身份，真实恢复仍等原前置。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** A06、B08 真实配置/数据范围/策略与临时测试数据；空白恢复目标与确认的 RPO/RTO。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 B 角色 AI 工程师，协助周子哲（GitHub：qwqwq397），只执行 T-B06。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
在空白隔离目标恢复完整平台与安全策略，证明备份确实可用。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

模式约定：本任务涉及 CI/扫描时按 README 的 demo/kvm 分项执行；demo 只运行受审固定无害样例，正式独立 KVM 的缺失实测保持 NOT_RUN，原正式验收前置不因演示通过而满足。共享实现与模式配置分离，不把本任务扩大为全部 CI/AI 开发。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：B 的 scripts/ 备份恢复工具、infra/ 配套、维护说明及本任务证据。 以及 docs/planning/ai-handoffs/T-B06/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B06/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-B02。
联调前置：T-A06、T-B08。
验收前置：T-A06、T-B08；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）。前序应提供：A06、B08 真实配置/数据范围/策略与临时测试数据；空白恢复目标与确认的 RPO/RTO。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先完成按模式区分的平台备份/恢复和队列暂停脚本；保留配置与清理台账，不备份临时作业盘、工作区或一次性身份，真实恢复仍等原前置。
实现一致性备份 Git/数据库/附件/配置/必要密钥与已启用存储，安全保管备份。在全新目标恢复，核对 SHA/tag/ACL/PR/Issue/附件并重启检查；测量 RPO/RTO、恢复失败与回退。
AC-RECOVERY 和 SC-09 有真实恢复与越权证据；仅压缩包存在不算通过。不覆盖已有平台/真实数据，备份或日志不得含可传播凭据。
按 demo/kvm 分别记录停队列、等待作业结束或销毁、核对无残留、备份平台持久数据及恢复后重新准入的顺序。作业工作区、临时盘、一次性 Runner 身份不作为平台持久化备份；恢复不能复活已撤销作业身份或自动启动遗留作业。保留必要审计台账，秘密独立保管；模式不同的恢复结果不得互相代填。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan；公共改动基线 ZhiXieYunShu(Zhang)，模式专用改动按 README 核对已存在的 demo/single-server 或 feat/kvm-ci 目标及完整差异，记录依赖 PR/SHA、分层就绪状态和实际证据。交付各适用模式的 SHA、分支/PR、配置摘要、命令/结果、同格式交接和未完成项；根 handoff 按正式范围汇总，demo 通过不自动标 Done；按模板写下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-B07

**任务：** 可复现部署与维护（P0）。

**可先开发：** T-A05、T-B02。

**真实联调前置：** T-B05、T-B06、T-B08。

**最终验收前置：** T-B05、T-B06、T-B08。

**等待期间先交付：** 先交单机演示与学校 KVM 两份可执行部署步骤、预检/锁定/故障回收工具和迁移说明；无学校资源时完整交付代码及验收命令，实机与独立演练留 NOT_RUN。

**已有必读文件（仓库 AI 自行读取）：**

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
- [docs/planning/task-execution.md](../task-execution.md)
- [docs/planning/ai-prompts/handoff-template.md](handoff-template.md)

**未来交接资料：** B05/B06/B08 的分模式交付、分支/镜像/配置摘要、恢复证据及独立操作反馈；学校 KVM 节点的 OS/架构/权限/资源/网络清单，无目标时单列待提供。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 B 角色 AI 工程师，协助周子哲（GitHub：qwqwq397），只执行 T-B07。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让未参与部署的人按指南复现，并能够安全升级和回退。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

模式约定：本任务涉及 CI/扫描时按 README 的 demo/kvm 分项执行；demo 只运行受审固定无害样例，正式独立 KVM 的缺失实测保持 NOT_RUN，原正式验收前置不因演示通过而满足。共享实现与模式配置分离，不把本任务扩大为全部 CI/AI 开发。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/onboarding/development.md、B 的部署/维护说明及必要 scripts/、infra/ 修正。 以及 docs/planning/ai-handoffs/T-B07/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B07/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files，核对真实实现/规则与本任务所在阶段；2026-11-01 原起点是37任务/115矩阵、无应用/Compose/锁文件，后续合法新增不回退。核对 origin 的 fetch/push 都是 herspacefly/LuoJiaKaiYuan，当前基线 ZhiXieYunShu(Zhang)，每人独立副本与唯一任务分支。
开发条件：T-A05、T-B02。
联调前置：T-B05、T-B06、T-B08。
验收前置：T-B05、T-B06、T-B08；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）。前序应提供：B05/B06/B08 的分模式交付、分支/镜像/配置摘要、恢复证据及独立操作反馈；学校 KVM 节点的 OS/架构/权限/资源/网络清单，无目标时单列待提供。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先交单机演示与学校 KVM 两份可执行部署步骤、预检/锁定/故障回收工具和迁移说明；无学校资源时完整交付代码及验收命令，实机与独立演练留 NOT_RUN。
用 B05/B06/B08 最终配置整理精确启动停止、健康检查、凭据创建、持久化、备份恢复、升级回退、故障定位。自行在干净隔离目标演练并修复，再提供另一成员独立操作清单。
复跑部署/恢复与升级后接收门禁；未完成另一成员演练不声称独立验收通过。遗留限制和支持范围写清，不能把无策略的恢复实例开放写入。
分别交付 demo/single-server 共机演示与 feat/kvm-ci 学校正式部署手册及检查入口，列实际分支/源码 SHA、OS/架构、精确工具/镜像锁、端口、资源预算、凭据位置与准入范围。学校步骤覆盖实际 KVM 暴露和权限/cgroup/容量预检、独立执行节点安装、基础镜像校验、每作业新 VM/单作业 Runner、受限出口和日志回传、销毁/重启回收及 D04 正反例；KVM 不可用拒绝启动，禁止自动回退。迁移时先排空演示队列、撤销旧身份，再建立新节点身份；不迁移 job 工作区、缓存或临时磁盘，不将演示配置直接作为正式配置。无学校资源仍完成全部任务内脚本、配置和替身测试，明确需现场执行的命令、预期证据与解除项，不要求成员补代码。
从真实配置核对检查命令，缺实现入口就补齐并运行。文档做相称静态检查；本地逻辑用可信合成输入和明确替身测试，真实平台/扫描/CI 按联调门禁，含成功及故意失败/越权反例。未运行记 NOT_RUN，失败、过期、缺覆盖不放行。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
AI 已获授权正常推自己的任务分支及创建/更新本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。PR 显式目标 herspacefly/LuoJiaKaiYuan；公共改动基线 ZhiXieYunShu(Zhang)，模式专用改动按 README 核对已存在的 demo/single-server 或 feat/kvm-ci 目标及完整差异，记录依赖 PR/SHA、分层就绪状态和实际证据。交付各适用模式的 SHA、分支/PR、配置摘要、命令/结果、同格式交接和未完成项；根 handoff 按正式范围汇总，demo 通过不自动标 Done；按模板写下一角色输入；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```
