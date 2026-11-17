# B：平台与部署 AI 任务提示词

先读[使用说明](README.md)和[三类前置矩阵](../task-execution.md)。每个代码块是一条完整任务消息，不要把全文件发给 AI。先看该阶段的前置与交接资料，再复制一个代码块到仓库 AI 会话。原提示词编制于 2026-11-01；2026-11-12 按负责人最新指令收敛为单服务器演示版本。先看[当前共同目标](README.md#本轮共同目标单服务器演示版本)，已完成卡只作复核；任务技术依赖保留，按本轮范围验收，不以范围外部署为前置。

**本轮职责与接续：** B01/B02/B03 已完成；本轮先完成 B04 单机容器基础配置/探针，交 D 复核后接 B05 Actions，再完善 B06/B07 演示维护。给 C/D 交真实接口和配置摘要，不只改演示文档。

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

**真实联调前置：** T-B02；明确本项目同机演示实例、专用执行运行时与资源/网络范围，先做固定基础探针再交 D 复核。

**最终验收前置：** T-A05、T-B02；本轮共机基础探针、限额/清理实测和 D 独立复核通过。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先核对 PR #18 的控制器/探针与已完成 A05/B02，交付共机专用容器运行时、准入、网络/限额、销毁和重启回收代码及测试。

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

**未来交接资料：** A05/B02 的真实交接，PR #18 控制器/探针/证据的精确 SHA 与差异，同机平台/网络/资源清单及 D 基础复核；凭据仅给注入位置。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 B 角色 AI 工程师，协助周子哲（GitHub：qwqwq397），只执行 T-B04。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
在共享服务器上完成受限容器执行环境和基础拒绝证据，给 CI/扫描提供可复验前置。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：infra/runner/、infra/scanner/、B 的隔离资源/网络/销毁说明；相关 D 测试先交评审方案。 以及 docs/planning/ai-handoffs/T-B04/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B04/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05。
联调前置：T-B02；明确本项目共机实例、专用执行运行时和资源/网络范围，先做固定基础探针。
验收前置：T-A05、T-B02；需本轮共机基础探针、限额/清理实测和 D 独立复核。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）。前序应提供：A05/B02 的真实交接，PR #18 控制器/探针/证据的精确 SHA 与差异，同机平台/网络/资源清单及 D 基础复核；凭据仅给注入位置。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先核对 PR #18 的控制器/探针与已完成 A05/B02，交付共机专用容器运行时、准入、网络/限额、销毁和重启回收代码及测试。
在 infra/runner/ 完成创建、就绪、取消、超时、销毁、残留核验与控制器启动回收，使用唯一 job/环境 ID、每作业新容器和临时存储；不要求第二后端或额外执行节点。清理只针对带精确归属的本任务资源，禁止广泛 prune；正常/失败/中断/重启均有幂等回收路径，失败保留审计并暂停新作业。
核心平台与 CI 共机但使用专用执行运行时，不复用平台 Docker daemon；job 无宿主 socket、特权、平台卷、管理/数据库凭据，控制器运行时权限不暴露给 job。网络只允许必要的 Gitea 取任务/源码与回传路径，拒绝 DB/管理接口、元数据及非必要出口，限制 CPU/内存/PID/磁盘/时长/并发并预留平台资源。
准入在作业外校验团队受审的固定无害仓库、精确提交与工作流摘要，未知提交、外部 fork、配置漂移或缺必需材料拒绝；不以扫描/AI 无发现替代许可清单。先运行不含仓库代码的固定基础探针，使用无数据 canary 与有界操作验证网络/挂载/身份/限额和第二环境无标记，再交 D 独立复核后供 B05 使用。
核对 PR #18 的实际 SHA 和差异，保留旧证据；独立测试节点上的历史结果不能充当当前共机结果。测试覆盖镜像/配置漂移、启动失败、重复销毁、超时/取消、日志失败、控制器重启与清理失败阻断；宿主崩溃使用替身或受控执行组件验证，不能中断整个平台。
源码/配置/镜像锁、服务内测试、共机基础动态证据及 D 复核齐备后，按本轮范围完成 B04；本轮不包含恶意代码/逃逸实验，不把这些记作待部署阻塞。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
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

**当前状态：** 2026-11-15已按本任务专项授权完成并合入PR #22；仅固定受审无害单机Actions演示。先读[交接](../ai-handoffs/T-B05/handoff.json)，以下保留任务定义供复核，不重复实施，不扩展为完整AC-CI或生产验收。

**任务：** Runner 与可信示例工作流（P0）。

**可先开发：** T-A05。

**真实联调前置：** T-B04、T-B03；B04 共机固定基础探针与 D 复核通过，B03 实例/权限可用。

**最终验收前置：** T-B04、T-B03。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先实现单机 Gitea Actions/Runner、受审工作流与状态链路；环境创建/销毁复用 B04，真实样例等 B04 基础探针和 D 复核、B03 权限就绪。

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

**未来交接资料：** B04 共机容器基础探针与 D 复核、生命周期接口/配置摘要，B03 核心权限，受审固定仓库/提交/工作流和最小身份注入方式。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 B 角色 AI 工程师，协助周子哲（GitHub：qwqwq397），只执行 T-B05。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让单服务器上的 Gitea Actions 真正执行受审样例，并把日志、状态和销毁结果关联到精确提交。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：infra/runner/、平台所用 .gitea/workflows/ 或 .github/workflows/、受审固定样例和 B 操作说明。 以及 docs/planning/ai-handoffs/T-B05/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B05/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05。
联调前置：T-B04、T-B03；核对本轮共机基础探针和 D 复核、真实平台权限。
验收前置：T-B04、T-B03；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）。前序应提供：B04 共机容器基础探针与 D 复核、生命周期接口/配置摘要，B03 核心权限，受审固定仓库/提交/工作流和最小身份注入方式。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先实现单机 Gitea Actions/Runner、受审工作流与状态链路；环境创建/销毁复用 B04，真实样例等 B04 基础探针和 D 复核、B03 权限就绪。
复用官方 Runner 和原生 Actions 页面，锁定实际兼容版本、action/image 摘要，完成提交触发、准入、排队、执行、日志、取消/超时、离线、结果和清理链路；每 job 新容器/工作区，不复制一套生命周期实现。
与 B04 对齐固定仓库/精确提交/工作流准入，执行前在作业外拒绝未知 SHA、篡改 workflow、外部 fork 和高权触发器；B03 核心权限已完成，按真实交接接入。平台若不支持可靠准入，先关闭该入口并给具体故障，不为界面效果放宽。
长效 Runner 注册/管理和可信 status 写凭据留在可信控制面；执行容器不可见注册身份、宿主 socket、平台卷或管理密钥。核对锁定 Runner 的单作业与撤销语义，不能把进程退出当作凭据已撤销；必要源码/日志通信受限，缓存/工件不跨身份或候选污染。
用固定无害正反样例验证 ACT-01/02/04/07/09：匹配 SHA 的成功、故意失败、排队、离线、取消/超时和清理失败真实呈现。执行成功不掩盖清理失败；报告包含仓库/候选、工具/配置/工作流摘要、执行与清理状态，提供给 C04/C08 和 D04。
首次演示可先跑人工审过的固定样例，扫描/AI 未接入真实显示未运行；不声称确定性安全门禁完成。完整 AC-CI 按本轮受限范围由 D04/C08 复验后结论，Actions 绿勾不能直接充当可信 luojia/ci。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-B08

**当前状态：** 2026-11-16 本轮固定无害接收演示 Done；原 PR #28 已完成代码审阅、绕过修复、210项本地与80项真实判定，4条观测单列。未覆盖入口默认关闭，现役平台仍维护；见[交接](../ai-handoffs/T-B08/handoff.json)和[专项授权/评审](../../acceptance/evidence/T-B08/review.md)。以下任务卡保留供复核，不重复开工、不外推生产/完整 AC-PUSH。

**任务：** 全局接收与引用保护（P0）。

**可先开发：** T-A05、T-C07。

**真实联调前置：** T-C07、T-D08、T-B03、T-B04。

**最终验收前置：** T-C07、T-D08、T-B03。结论限于本轮单服务器受限演示。

**等待期间先交付：** C07 证明可用扩展点后，先实现本轮受审样例的接收薄适配、策略和逻辑测试；真实扫描与入口实验等 D08/B03/B04。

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

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md；docs/research/security-sources.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：infra/platform/、B 的受审薄适配 scripts/ 和入口/升级/恢复说明；integration/scanner 的协议变更交 C/D。 以及 docs/planning/ai-handoffs/T-B08/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B08/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-C07。
联调前置：T-C07、T-D08、T-B03、T-B04。
验收前置：T-C07、T-D08、T-B03；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）。前序应提供：C07 最终 ref/入口能力结论、D08 密钥扫描协议/结果、B03 设置，及 B04 隔离资源。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
C07 证明可用扩展点后，先实现本轮受审样例的接收薄适配、策略和逻辑测试；真实扫描与入口实验等 D08/B03/B04。
落实对象/ref 完整性、普通 blob >100 MiB、密钥与资源限制、整组 ref 拒收；验证临时样例库首写、HTTP/SSH/Web/API/merge 等本轮启用入口，保留 Gitea 必要 hook，不开放普通用户脚本。
对接 C07 能力协议、D08 固定 profile 和 B04 共机受限扫描容器，不能因演示仓库在许可清单就跳过必需结果。未知仓库和上传内容不进入执行容器；解析/扫描不运行仓库安装或构建脚本。
SC-01–09 使用自建无害对象和临时 refs，验证多提交/tag/多 ref、规则缺失/超时/漏装和重同步/恢复后拒绝；未覆盖写入口保持关闭，不用 webhook 事后撤回代替拒收。结论限于本轮实际启用入口。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-B06

**当前状态：** 2026-11-17 已完成本轮三服务、固定无害样例的单服务器备份与空白恢复演练；见[交接](../ai-handoffs/T-B06/handoff.json)和[真实证据](../../acceptance/evidence/T-B06/README.md)。本次为 AI 代码审查/负责人授权自审合并，不冒签独立人类批准。以下保留任务定义，默认复核交接，不重复实施或扩大到生产/C04 恢复。

**任务：** 一致备份与空白恢复（P0）。

**可先开发：** T-A05、T-B02。

**真实联调前置：** T-A06、T-B08。

**最终验收前置：** T-A06、T-B08。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先实现单机平台一致备份、队列暂停和恢复工具；备份演示持久数据与配置，不备份临时作业环境，真实恢复仍等 A06/B08。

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

**未来交接资料：** A06/B08 演示结果、实际存储/接收策略、可重置的空白临时恢复目标与 RPO/RTO，队列暂停和残留检查入口。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 B 角色 AI 工程师，协助周子哲（GitHub：qwqwq397），只执行 T-B06。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
在空白隔离目标恢复完整平台与安全策略，证明备份确实可用。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：B 的 scripts/ 备份恢复工具、infra/ 配套、维护说明及本任务证据。 以及 docs/planning/ai-handoffs/T-B06/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B06/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-B02。
联调前置：T-A06、T-B08。
验收前置：T-A06、T-B08；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）。前序应提供：A06/B08 演示结果、实际存储/接收策略、可重置的空白临时恢复目标与 RPO/RTO，队列暂停和残留检查入口。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先实现单机平台一致备份、队列暂停和恢复工具；备份演示持久数据与配置，不备份临时作业环境，真实恢复仍等 A06/B08。
按真实布局覆盖 Git/数据库/附件/配置/必要密钥及本轮启用存储，提供对象清单、校验、失败恢复与回退；秘密独立安全保管，不作为可传播附件。
维护前暂停队列，等待作业终止或销毁并确认无残留，再取一致备份；恢复演示数据时不复活一次性身份或自动启动旧作业，临时工作区/缓存/容器不进入平台数据备份，保留必要审计台账。
在获准的空白隔离临时目标恢复，核对 SHA/tag/ACL/PR/Issue/附件和接收策略，测量 RPO/RTO；目标可为同机独立临时实例，先核对资源/端口/数据归属，不覆盖当前平台。仅压缩包存在不算 AC-RECOVERY/SC-09 通过。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-B07

**任务：** 可复现部署与维护（P0）。

**可先开发：** T-A05、T-B02。

**真实联调前置：** T-B05、T-B06、T-B08。

**最终验收前置：** T-B05、T-B06、T-B08。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先完成单服务器演示的预检、部署/维护命令和故障说明，复用现有平台与 B04/B05 配置，不编写另一部署版本。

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

**未来交接资料：** B05/B06/B08 单机演示代码/镜像/配置摘要、恢复/清理证据、资源/网络清单和独立演练反馈。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 B 角色 AI 工程师，协助周子哲（GitHub：qwqwq397），只执行 T-B07。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让未参与部署的人按指南复现，并能够安全升级和回退。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/architecture/system.md；docs/decisions/0001-platform-baseline.md；docs/onboarding/development.md；infra/README.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：docs/onboarding/development.md、B 的部署/维护说明及必要 scripts/、infra/ 修正。 以及 docs/planning/ai-handoffs/T-B07/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-B07/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-B02。
联调前置：T-B05、T-B06、T-B08。
验收前置：T-B05、T-B06、T-B08；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B06/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）。前序应提供：B05/B06/B08 单机演示代码/镜像/配置摘要、恢复/清理证据、资源/网络清单和独立演练反馈。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先完成单服务器演示的预检、部署/维护命令和故障说明，复用现有平台与 B04/B05 配置，不编写另一部署版本。
锁定同一套 Gitea/PG/代理和专用 CI 容器环境，列源码/工具/镜像摘要、资源预算、端口、健康检查、凭据位置、启动停止、队列暂停及受审仓库/提交准入操作。
提供可执行预检、首次安装、Runner 身份配置/撤销、样例成功/失败/取消/超时、日志查询、残留回收、备份恢复、升级回退与清理命令；只清理本项目精确归属对象，不停止未知进程或暴露平台 socket。
用 B05/B06/B08 实际交付在干净临时演示环境复现，验证恢复/升级后准入及确定性门禁仍生效，再交另一成员独立演练；实测环境与命令写清，未执行不填 PASS。支持范围限于单服务器受审样例演示。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```
