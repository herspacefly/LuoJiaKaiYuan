# C：业务集成 AI 任务提示词

先读[使用说明](README.md)和[三类前置矩阵](../task-execution.md)。每个代码块是一条完整任务消息，不要把全文件发给 AI。先看该阶段的前置与交接资料，再复制一个代码块到仓库 AI 会话。原提示词编制于 2026-11-01；2026-11-12 按负责人最新指令收敛为单服务器演示版本。先看[当前共同目标](README.md#本轮共同目标单服务器演示版本)，已完成卡只作复核；任务技术依赖保留，按本轮范围验收，不以范围外部署为前置。

**本轮职责与接续：** C01/C02 已完成；本轮落实 C07 能力探针、C03/C04 会话/任务与报告、C08 可信合并和 C09/C06 处置回归。与 B/D 对齐具体 job/身份/执行/清理/扫描协议，前端只展示真实结果。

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

**当前状态：** 2026-11-13 本轮固定无害能力实验 Done：68 项本地检查与真实接收/状态/竞态/固定故障、入口关闭证据和非作者技术复核已交。完整可信门禁仍 NO_GO，B08/C08 须按[能力边界](../../contracts/c07-experiment/capability-decision.md)接续；不重复开工，不将结项扩大为安全基线/生产通过。见[交接](../ai-handoffs/T-C07/handoff.json)。

**任务：** 接收与策略适配能力实验（P0）。

**可先开发：** T-A05、T-C01。

**真实联调前置：** T-B02、T-B04、T-C01、T-D03。

**最终验收前置：** T-B02、T-B04、T-C01、T-D03。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先完成受审最小接收/状态伪造/引用核验探针与本地测试，复用 B02/C01/D03，真实调用需 B04 演示基础复核。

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

**未来交接资料：** B02 目标版本/接口、B04 受限容器基础复核、C01 协议及 D03 固定样例，临时仓库/身份和 ref 查询入口。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D03/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C07。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
尽早验证底座能否守住接收与最终合并边界，避免完整开发后才发现不可行。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/research/security-sources.md；docs/acceptance/security-cases.md；docs/architecture/system.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/ 中最小受审探针、docs/contracts/ 实验协议与本任务记录；B 平台 hook/配置只交联动方案。 以及 docs/planning/ai-handoffs/T-C07/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C07/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-C01。
联调前置：T-B02、T-B04、T-C01、T-D03。
验收前置：T-B02、T-B04、T-C01、T-D03；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D03/handoff.json（或已核实旧交接记录）。前序应提供：B02 目标版本/接口、B04 受限容器基础复核、C01 协议及 D03 固定样例，临时仓库/身份和 ref 查询入口。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先完成受审最小接收/状态伪造/引用核验探针与本地测试，复用 B02/C01/D03，真实调用需 B04 演示基础复核。
在目标 Gitea 版本对临时样例库验证首写、本轮 HTTP/SSH/Web/API/merge/导入入口、hook 重同步、同名状态伪造、管理员旁路、候选绑定和最终 ref 原子检查；固定对象输入、预算和故障协议，不等待完整 C03。
仅使用受审无害输入，执行步骤经 B04 专用容器准入；查接口和解析对象不执行仓库脚本。未启用或不能可靠控制的入口关闭，给实际 ref/响应/身份与版本证据；接口替身只证明本地逻辑。
向 B08/C08 交可用扩展点、输入/错误/超时协议和准确能力边界，向 D 交复跑命令；失败有证据与替代方案，不暗改上游核心或降低本轮必需门禁。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C03

**任务：** 安全集成最小服务与会话（P0）。

**可先开发：** T-A05、T-C01。

**真实联调前置：** T-C02、T-C07。

**最终验收前置：** T-C02、T-C01、T-C07。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先实现本轮演示会话/ACL/CSRF/回调/撤权与迁移测试，复用已完成 C01/C02；真实授权与最终验收按 C07 能力结论推进。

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

**未来交接资料：** C01/C02 真实客户端和会话边界，C07 能力结论，B 的同机 URL/TLS/回调与最小身份安全注入配置。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C03。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
让扩展服务复用 Gitea 身份并正确控制访问，成员无需自己补登录安全代码。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/architecture/system.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/ 全部本任务代码/服务内测试/锁文件/迁移/运行说明；docs/contracts/。 以及 docs/planning/ai-handoffs/T-C03/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C03/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-C01。
联调前置：T-C02、T-C07。
验收前置：T-C02、T-C01、T-C07；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）。前序应提供：C01/C02 真实客户端和会话边界，C07 能力结论，B 的同机 URL/TLS/回调与最小身份安全注入配置。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先实现本轮演示会话/ACL/CSRF/回调/撤权与迁移测试，复用已完成 C01/C02；真实授权与最终验收按 C07 能力结论推进。
复用 Gitea 账号和成熟会话组件，完成 OAuth2 授权码、state/必要 PKCE、Cookie/CSRF/退出、仓库 ACL/撤权与跨库隔离；独立集成库账号，不建第二套密码库，不直接写 Gitea 表。
对接 B 的同机演示 URL/TLS/回调/最小身份与网络配置，交安全注入模板和迁移/恢复步骤；演示账号/固定样例许可不等于其他用户授权，前端不持有平台管理或模型密钥。
AC-AUTH/PLATFORM 会话分项测试错回调/state、伪身份头、CSRF、撤权、跨库及 Gitea 不可达的拒绝；接口替身与真实临时账号请求分别记录，不能以登录页面存在交差。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C04

**任务：** 持久任务与安全事件（P0）。

**可先开发：** T-A05、T-C01。

**真实联调前置：** T-C03、T-C01。

**最终验收前置：** T-C03、T-C01。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先实现持久任务/租约/幂等/绑定与合成输入测试，并与 B/D 对齐演示任务及报告接口；真实事件/worker 联调等 C03/C01。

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

**未来交接资料：** C03/C01 会话/事件/任务契约，B04/B05 job/环境/执行及清理状态，D 的报告/覆盖/错误协议与最小 worker 身份。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C03/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C04。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
使事件与任务在重启、重复投递和规则变化后仍可靠且结果可信。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/ 的队列/任务/事件/结果与服务内测试/迁移、docs/contracts/。 以及 docs/planning/ai-handoffs/T-C04/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C04/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-C01。
联调前置：T-C03、T-C01。
验收前置：T-C03、T-C01；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C03/handoff.json（或已核实旧交接记录）。前序应提供：C03/C01 会话/事件/任务契约，B04/B05 job/环境/执行及清理状态，D 的报告/覆盖/错误协议与最小 worker 身份。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先实现持久任务/租约/幂等/绑定与合成输入测试，并与 B/D 对齐演示任务及报告接口；真实事件/worker 联调等 C03/C01。
完成原始 body 验签、持久接收与 delivery 幂等、任务/租约/fence、有界重试/终态、refs 对账、规则情报重扫、worker 绑定和报告 ACL；执行、覆盖、情报与策略判定分开。
与 B04/B05/D05/D08 对齐 job/容器 ID、仓库/输入 SHA/候选、配置/工具/工作流摘要、执行及清理状态；这些由受信控制面绑定，拒绝客户端伪造、跨库复用和旧租约回写。清理未确认或失败不表示环境可复用，重启后对账并恢复/终止任务。
演示同机部署不共享平台管理凭据；提供 API/错误/鉴权/大小和迁移兼容说明及可复跑协议测试。AC-JOB/PLATFORM 覆盖重启、重复、同键异体、伪签名、漏事件、过期租约、跨库/撤权与状态查询；HTTP 200/退出0不自动等于安全通过。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C08

**任务：** 可信结果与合并控制（P0）。

**可先开发：** T-A05、T-C01、T-C07。

**真实联调前置：** T-C04、T-B08、T-D05、T-D08、T-B05、T-D04。

**最终验收前置：** T-C04、T-B08、T-D05、T-D08、T-B05、T-D04。结论限于本轮单服务器受限演示。

**等待期间先交付：** C07 可行性成立后，先实现证据绑定、授权时效、审批事项状态机和本地反例；真实报告与原子控制等原技术前置，不等待额外部署。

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

**未来交接资料：** C04 台账/身份协议、B08 引用适配、D05/D08 扫描、B05 真实 CI 和 D04 清理/身份回归的源码 SHA 与证据。

**前序索引（未来约定路径）：** `docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D04/handoff.json（或已核实旧交接记录）`。已有真实提交和旧交接可替代；不得把凭据作为附件。

**完整复制一个代码块发送：**

```text
你是“珞珈开源”的 C 角色 AI 工程师，协助林钰桐（GitHub：PYbCu），只执行 T-C08。由你持续实现、测试、修复和交付，不把补代码交回成员；安全与正确优先于速度。服从 AGENTS.md 和用户当前指令。

一、我替领导拍的板
只有可信的精确候选、有效人工评审与必需检查满足时才允许最终合并。 满足开发条件后自主实现、安装任务依赖、补锁文件/忽略配置、测试修复与说明；真实联调按单独前置，不能整项等待。 完整目标仍是全面复刻 GitHub，商业模型 API 分阶段承接 Copilot；本任务不顺手增加后续功能。技术候选可自主评估，核心选型确认与独立评审不冒签。

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md；apps/README.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/、docs/contracts/、必要的 apps/ 最小评审界面和服务内测试；B 接收配置/D 测试联动先交文件方案。 以及 docs/planning/ai-handoffs/T-C08/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C08/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-C01、T-C07。
联调前置：T-C04、T-B08、T-D05、T-D08、T-B05、T-D04。
验收前置：T-C04、T-B08、T-D05、T-D08、T-B05、T-D04；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-B05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D04/handoff.json（或已核实旧交接记录）。前序应提供：C04 台账/身份协议、B08 引用适配、D05/D08 扫描、B05 真实 CI 和 D04 清理/身份回归的源码 SHA 与证据。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
C07 可行性成立后，先实现证据绑定、授权时效、审批事项状态机和本地反例；真实报告与原子控制等原技术前置，不等待额外部署。
实现可信证据台账，绑定 repo/head/base/candidate/policy/tool/rule/intelligence、时效、审批/未解决事项/有限例外、短期一次性授权、最终 old ref/候选树/父关系；最小服务身份，报告安全渲染。
对接 B05 的真实作业、D04 销毁与 D05/D08 扫描报告，核验受信来源、job/容器 ID、执行和清理状态；仓库作者不能凭同名 Actions 状态、改 workflow、模型建议或自己填写成功报告通过。
执行 SC-18–27 的本轮无害临时候选：旧 SHA/配置、并发 head/base、重放、陈旧审批/作者自批/管理员旁路、清理失败和报告来源错误均拒绝；缺失/失败/过期/未覆盖不放行。无可靠原子控制保持对应入口关闭，不能用 UI 置灰或演示许可清单替代。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C09

**任务：** 举报与受控处置（P0）。

**可先开发：** T-A05、T-A10、T-C01。

**真实联调前置：** T-A10、T-C03、T-C04。

**最终验收前置：** T-A10、T-C03、T-C04。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先完成演示举报/人工处置/ACL 快照与恢复的服务内实现和测试；真实入口限制等 A10/C03/C04，不访问真实用户数据。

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

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/、apps/ 最小举报/处置界面、docs/contracts/、服务内测试和处置说明。 以及 docs/planning/ai-handoffs/T-C09/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C09/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-A10、T-C01。
联调前置：T-A10、T-C03、T-C04。
验收前置：T-A10、T-C03、T-C04；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-A10/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C03/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）。前序应提供：A10 规则与处置角色决定、C03/C04 服务和 B 的全部已开放入口清单。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先完成演示举报/人工处置/ACL 快照与恢复的服务内实现和测试；真实入口限制等 A10/C03/C04，不访问真实用户数据。
完成举报限流去重、受限工单、举报者最小状态、处置角色授权/CSRF、人工决定、全已启用分发入口限制、ACL 快照/申诉恢复与审计；AI 只辅助，不自动删库或永久封禁。
只操作本轮临时样例库和账号，验证 SC-34–37/40–43 的私库探测、他人工单、伪决定拒绝及 Web/raw/archive/Git HTTP/SSH 等启用入口无漏项，恢复不扩大 ACL。
交 A 演示处置步骤、给 B 入口/配置清单、给 D 准确请求和拒绝预期；配置未启用或路径未验证如实列出，不以单个页面禁止代替全部分发限制。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C06

**当前状态：** 2026-11-20，本轮单服务器固定受审演示已完成，先读[交接](../ai-handoffs/T-C06/handoff.json)及[源码评审与证据](../../acceptance/evidence/T-C06/README.md)；以下保留任务定义供复核，不重新开工。

**任务：** API/故障回归（P0）。

**可先开发：** T-A05、T-C01。

**真实联调前置：** T-C02、T-C08、T-C09。

**最终验收前置：** T-C02、T-C08、T-C09。结论限于本轮单服务器受限演示。

**等待期间先交付：** 先编制单机演示 API/故障/安全反例与合成输入，真实回归等 C02/C08/C09，对应接口到位就修复并运行。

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

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；docs/acceptance/security-cases.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/ 的本任务修复和服务内回归、docs/contracts/；D 负责共享测试目录的联动需协调。 以及 docs/planning/ai-handoffs/T-C06/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C06/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A05、T-C01。
联调前置：T-C02、T-C08、T-C09。
验收前置：T-C02、T-C08、T-C09；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C01/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C02/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C08/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C09/handoff.json（或已核实旧交接记录）。前序应提供：C02/C08/C09 可运行实现、B 测试平台、D 固定样例与验收场景。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
先编制单机演示 API/故障/安全反例与合成输入，真实回归等 C02/C08/C09，对应接口到位就修复并运行。
回归 API 错误/分页/scope/撤销/缓存权限、CSRF、对象授权、报告 XSS、命令/SQL/路径注入、SSRF、事件/结果伪造重放、资源上限和依赖故障，覆盖本轮 AC-API/PLATFORM/AUTH/GATE/ABUSE。
与 B/D 对齐报告环境/配置/候选摘要，补旧身份/旧环境重放、销毁失败冒充成功、错误报告来源及越权查询反例；样例无害且使用临时对象，资源故障有界，不在平台执行恶意程序或攻击外网。
相关实现由目录所有者 AI 按已授权范围修复，接口破坏变更同步调用方/契约/迁移；真实请求、协议替身和未运行覆盖分开，不替换被测服务凑绿勾。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```

## T-C05

**任务：** 增强查询与最小入口（P1）。

**可先开发：** T-A07、T-C04（还需 A 选择 P1）。

**真实联调前置：** T-A07、T-C04、T-D05 或 T-D06。

**最终验收前置：** T-A07、T-C04、T-D05 或 T-D06。结论限于本轮单服务器受限演示。

**等待期间先交付：** 负责人在 A07 演示 P0 通过后选择本 P1，再做任务查询/进度/报告入口；D05 或 D06 只选已可用路径，不扩大为全站开发。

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

本轮范围：只完成单服务器受限演示版本，核心平台与专用 CI 容器共机，每作业新容器/工作区并销毁；只执行团队受审的固定无害仓库/提交/工作流。按本轮技术前置、真实检查和独立评审结项，范围外部署与危险实验不列为当前阻塞；不宣称生产或任意不可信代码安全。

二、界限
先读：AGENTS.md；docs/planning/ai-prompts/README.md；docs/governance/team.md；docs/governance/workflow.md；docs/planning/backlog.md；docs/acceptance/criteria.md；docs/security/code-security-plan.md；docs/contracts/integration-boundaries.md；services/integration/README.md；docs/decisions/0001-platform-baseline.md；apps/README.md；services/ai/README.md；docs/planning/task-execution.md；docs/planning/ai-prompts/handoff-template.md。
写入：services/integration/、确需时 apps/portal/、服务/前端自身测试和说明、docs/contracts/。 以及 docs/planning/ai-handoffs/T-C05/ 的 PROGRESS.md、BLOCKED.md、handoff.json；实际证据放 docs/acceptance/evidence/T-C05/。按 team 核对职责与预授权协作文件：授权范围内主动修复配套，不逐文件重复问；无授权的跨模块缺陷先交复现/可应用补丁和待确认文件清单，不覆盖他人改动。

三、现状与任务0
运行 git status --short --branch、git log -1 --oneline、git ls-files 与 git worktree list --porcelain，先核对已有改动、origin 的 fetch/push、分支归属与真实产物。公共基线 ZhiXieYunShu(Zhang)，已完成 13 项见 README；不重做已交模块、不覆盖他人改动，已有本任务 PR 就继续原分支。
开发条件：T-A07、T-C04（还需 A 选择 P1）。
联调前置：T-A07、T-C04、T-D05 或 T-D06。
验收前置：T-A07、T-C04、T-D05 或 T-D06；还需本任务实际检查和独立评审。
交接索引（未来文件，不假定已存在）：docs/planning/ai-handoffs/T-A07/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-C04/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D05/handoff.json（或已核实旧交接记录）；docs/planning/ai-handoffs/T-D06/handoff.json（或已核实旧交接记录）。前序应提供：C04 和 D05 或 D06 的真实任务/结果接口、A 的 P1 选择和剩余工时确认。P1 还必须核对 P0 阶段评审与负责人明确选择，不能因日期到达自动开始。
按模板核对阶段/实际提交/接口版本/检查证据/评审及阻塞范围；未合并依赖可用于约定 SHA 的开发，不当验收完成。恢复先读本任务交接，≤10行记目标/顺序/风险，再实施；每项更新记录。

四、本任务
负责人在 A07 演示 P0 通过后选择本 P1，再做任务查询/进度/报告入口；D05 或 D06 只选已可用路径，不扩大为全站开发。
复用既有任务和扫描或 AI 报告，提供提交/查询/进度、未配置/失败状态及安全渲染；查询重验 ACL/撤权，前端不持有管理员/模型密钥。
页面关联实际输入 SHA、报告来源、覆盖和执行/清理状态，不能把未运行渲染成通过；无 AI 不造报告，P0 必需报告/举报入口不得等本 P1 才交付。
按原 P1 前置与真实服务验证越权、撤权、失败、重复提交和端到端，不因“演示”跳过 A07 与负责人选择。
从真实代码/配置核对命令并运行本任务检查；服务内测试使用可信合成输入和明确替身，真实平台/扫描/CI 按本轮准入与技术前置，包含受审无害正反例。未运行记 NOT_RUN，必需结果缺失、失败、过期、覆盖不足或来源不可信不放行；范围外事项不冒充已测，也不列入本轮待办。连续3次同因失败，分析换方法并推进独立部分，不无限重试或静默停止。

五、规矩
不泄漏凭据、不在平台执行上传代码、不提供宿主 socket/特权/管理钥匙便利通道；模型外发要有明确范围和预算。不删/跳过测试、放宽阈值或用假绿勾凑通过；不买服务、改生产/真实数据或远程权限/保护/可见性/默认分支。
已有本任务分支/PR 时继续在原处提交和更新，不另开重复 PR；按 workflow 进行其他未来任务的正常协作。AI 已获授权正常推自己的任务分支及维护本任务 PR。检查待推全部提交和范围，先 fetch 核对远端；纯文档按 workflow.md 分类与同步要求检查后自动提交并正常推默认分支，代码/配置/重要改动及混合改动走任务分支与 PR；不得夹带任务分支未合并实现，不向 `MVP` 提交当前开发、不强推（含 force-with-lease）、删远程分支、mirror/all/tags 推送或自批自合。不匹配 origin/认证失败就保留本地并写受阻，不重写远端或重复索要已有授权。已公开的本人任务分支以 merge 同步基线并复验，不重写公开历史。

六、完成条件
只提交本任务与明确依赖，先检查暂存差异/敏感信息并运行 git diff --cached --check；纯文档按 workflow.md 自动提交并正常推默认分支；其余可独立部分通过后正常推任务分支，联调未齐或已知失败用 Draft；套餐明确不支持时用标题带 [WIP]、说明禁止合并的普通 PR，记录真实模式，不标 Done。已有本任务 PR 原处更新，不改变其目标来混入他人工作；公共集成目标 herspacefly/LuoJiaKaiYuan / ZhiXieYunShu(Zhang)，记录依赖 PR/SHA、分层就绪状态和实际证据。交付本轮演示的源码/配置摘要、分支/已有 PR、命令/结果、原三份交接、真实未完成项和下一角色接口/操作；依赖、实测及独立评审齐备后可在本轮受限范围 Done，不扩大为生产通过；BLOCKED 无项写“无”。推送/合并不等于验收，最终评审不可由作者 AI 冒签。
```
