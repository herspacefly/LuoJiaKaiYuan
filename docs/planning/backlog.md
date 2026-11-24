# 可认领任务与里程碑清单

角色、姓名和 GitHub 账号已按 [team](../governance/team.md) 确认，GitHub 权限 API 也已核对。Gitea 账号、实例权限和 CODEOWNERS 生效仍待验证。**以下是本地任务编号，不是远程 Issue。** 每个条目复制到任务模板时保留本地 ID、依赖和验收；任务分支推送和本任务 PR 已授权，其他远程管理动作不自动扩大。

完整产品目标为全面复刻 GitHub 功能；以下任务仅覆盖首个 30 天阶段，后续能力持续拆分进入任务池。身份与授权任务面向 Gitea 内置账号、仓库 ACL 和扩展服务授权。Copilot 对应能力采用商业大模型 API 分阶段实现，安全基线优先。

2026-10-29 安全修订：按 [24 项安全方案](../security/code-security-plan.md) 和 [ADR-0002](../decisions/0002-code-security-baseline.md)，接收前保护、基础 secret/SAST/SCA、可信门禁和最小处置升级为 P0；AI 使用商业大模型 API 作为 P1 建议。该段为初始安全修订背景；当前各项实现与实测以任务行和真实交接为准。

## 用法

- W1 仅文档，B01/C01/D01 已完成本轮设计交付并合入；T-A03 已获负责人明确接受 W1 结项并授权合并；A05 已完成文档复核；用户取消其排期与额外确认要求，PR #11 已合入。普通实现按[开发/联调/验收矩阵](task-execution.md)推进，日期和前序文档 Done 不自动解锁。每行末有完整 AI 提示词及交接清单。
- 认领时在本页状态后填姓名和分支，最多一个主要 In progress。标 Blocked 必须写依赖和可继续的独立事项。
- 表内耗时为人日估计，含评审和相称验证；联调共同投入不要重复当作完全独立产能。P0 优先；P1 由 A 在核心通过后明确选择。
- `待评审` 只说明本地文档已写；没有外部批准或实际验收。其他任务初态为 Ready（准备）或 Planned（依赖满足后才进入 Ready）。

## W1：只做文档（M1）

| ID / 复选 | 角色/估计 | 验收前置 | 文件/交付物 | 完成与验收条件 | 当前状态 |
| --- | --- | --- | --- | --- | --- |
| [x] T-A01 基础目录和入口 | A / 0.5 | 无 | 根规范、目录说明、docs 索引 | AC-DOC：入口可导航，用户已有 AGENTS 保留，业务源码未新增 | Done：2026-11-01 负责人确认文档通过 · [交接](ai-handoffs/T-A01/handoff.json) · [AI 提示词](ai-prompts/a.md#t-a01) |
| [x] T-A02 官方矩阵 | A / 1.5 | 无 | research 矩阵/来源 | 所有目标类别有条目，逐行九字段及来源、无伪完成状态 | Done：静态检查通过，负责人已确认文档完成；运行验收另记 · [AI 提示词](ai-prompts/a.md#t-a02) |
| [x] T-A03 范围与架构确认 | A / 0.5 | T-B01、T-C01、T-D01 | ADR-0001、P0/工时核对、候选 Schema/示例与静态证据；team 已核实无需新增 | 负责人明确接受W1候选/文档及检查并豁免本任务独立评审完成条件；正式接口/部署冻结及领域决定另验 | Done：2026-11-08 用户要求结束A03并授权自批自合；仅W1文档，真实运行NOT_RUN · [确认](../acceptance/evidence/T-A03/user-confirmation.md) · [交接](ai-handoffs/T-A03/handoff.json) · [AI 提示词](ai-prompts/a.md#t-a03) |
| [x] T-A04 模板和远程准备 | A / 0.5 | 无；2026-11-01 负责人确认按 W1 文档/静态交付结项，远程生效另验 | 两平台模板、账号映射、标签/里程碑映射计划 | 本地模板检查与配置草案交付；UI/保护/真实 Gitea 身份在后续平台任务验证 | Done：2026-11-01 负责人明确确认 W1 文档完成；远程验证未运行 · [确认记录](../acceptance/evidence/T-A04/user-confirmation.md) · [交接](ai-handoffs/T-A04/handoff.json) · [AI 提示词](ai-prompts/a.md#t-a04) |
| [x] T-B01 平台可行性设计 | B / 1.5 | 无；负责人接受 W1 文档交付并豁免本任务独立评审完成条件 | system、onboarding、Schema/示例与静态证据；ADR/安全配置交协调稿 | 精确版本、安全公告、资源/端口/备份成本；接收 hook 与各写入口、合并 allowlist、签名及升级实验设计 | Done：2026-11-06 文档复核通过，PR #5 已按负责人授权合并（d9539f7）；真实平台/安全实验仍 NOT_RUN · [确认记录](../acceptance/evidence/T-B01/user-confirmation.md) · [交接](ai-handoffs/T-B01/handoff.json) · [AI 提示词](ai-prompts/b.md#t-b01) |
| [x] T-C01 契约 v1 评审 | C / 1.5 | 无；负责人确认本轮 W1 文档交付完成 | contracts 的 OpenAPI/Schema/请求响应示例、静态检查与交接 | 身份/事件/任务基础契约草稿及静态证据已交付；基础冻结另记录 B/D 领域结论，接收/候选/最终 ref 协议待 T-C07 | Done：2026-11-07 用户转述评审无问题并确认结项；PR #6 已合并（d0c167f），真实集成 NOT_RUN · [确认记录](../acceptance/evidence/T-C01/user-confirmation.md) · [交接](ai-handoffs/T-C01/handoff.json) · [AI 提示词](ai-prompts/c.md#t-c01) |
| [x] T-D01 AI/扫描与质量设计 | D / 1.5 | 无 | 更新 ADR、criteria、contracts、安全用例 | 固定 secret/SAST/SCA 工具、语言/生态/规则、情报新鲜度/限额；商业大模型 API 数据策略；正负/攻击反例设计 | Done：2026-11-07 用户确认 W1 评审通过；PR #7 已合入，扫描/模型/平台仍 NOT_RUN · [确认](../acceptance/evidence/T-D01/user-confirmation.md) · [交接](ai-handoffs/T-D01/handoff.json) · [AI 提示词](ai-prompts/d.md#t-d01) |
| [x] T-A10 安全规则与举报流程（P0） | A / 1 | 无 | security、governance、处置流程和验收 | 24 项覆盖、强制/提示策略、有限例外、举报/申诉/限制/恢复、角色工时及发布条件明确；不承诺完整恶意检测 | Done：负责人明确接受 W1 文档设计交付并豁免本任务独立评审完成条件；真实安全验收仍 NOT_RUN · [确认记录](../acceptance/evidence/T-A10/user-confirmation.md) · [交接](ai-handoffs/T-A10/handoff.json) · [AI 提示词](ai-prompts/a.md#t-a10) |
| [x] T-A05 文档复核 | A / 0.5 | T-A01、T-A02、T-A03、T-A04、T-B01、T-C01、T-D01、T-A10 | 文档验证脚本、结果及前置交付记录 | 文档链接、矩阵、任务依赖、模板与安全映射静态复核通过；2026-11-08用户取消排期/容量/复述/额外签署要求 | Done（文档范围）：检查已复跑；PR #11已合入；真实运行另验 · [证据](../acceptance/evidence/T-A05/2026-11-08-audit.md) · [交接](ai-handoffs/T-A05/handoff.json) · [AI 提示词](ai-prompts/a.md#t-a05) |

## W2：核心协作、基础隔离与能力实验（M2，未来）

| ID / 复选 | 角色/估计 | 验收前置 | 文件/交付物 | 完成与验收条件 | 当前状态 |
| --- | --- | --- | --- | --- | --- |
| [x] T-B02 核心开发部署（P0） | B / 2 | T-A05 | infra/platform、onboarding、版本表 | Gitea/PG/代理可启动停止；独立凭据/卷，TLS/SSH/URL 正确；OPS-02、USR-01 | Done（受控本机）：真实启停/TLS/SSH鉴权/账号会话/持久化与非作者AI技术复核通过；用户授权合并，后续生产/写入口另验 · [交接](ai-handoffs/T-B02/handoff.json) · [AI 提示词](ai-prompts/b.md#t-b02) |
| [x] T-B04 执行区资源与隔离方案（P0） | B / 1 | T-A05、T-B02 | infra/runner、infra/scanner 配置与网络/销毁说明 | 单服务器固定无害探针；专用Docker/containerd、外置准入、网络/限额/销毁/自动回收实测和非作者技术复核齐备；不等于完整AC-ISO或B05通过 | Done：本轮受限演示 · [交接](ai-handoffs/T-B04/handoff.json) · [证据](../acceptance/evidence/T-B04/shared-demo/README.md) · [AI 提示词](ai-prompts/b.md#t-b04) |
| [x] T-B03 核心协作和权限演示（P0） | B / 1.5 | T-B02 | 平台设置说明、验收证据 | REP-01/02/03/05/06/07/16、ORG-01/02、PR-01/02/03/04/06、ISS-01/02/03；AC-CORE/AUTH 核心分项，最终合并安全待 C08 复验 | Done（本机）：四项审查修复，114项本地测试与真实核心分项通过；PR #17已按2026-11-10负责人专项授权合入，D人工评审未执行 · [证据](../acceptance/evidence/T-B03/README.md) · [授权](../acceptance/evidence/T-B03/user-authorization.md) · [AI 提示词](ai-prompts/b.md#t-b03) |
| [x] T-C02 REST/Token 真实探针（P0） | C / 1 | T-B02、T-C01 | integration 客户端/真实复跑工具与服务内测试 | USR-03、API-01/07；分页、scope、撤销、越权、上游不可用；AC-API | Done（本机；44项本地及真实API通过；专项自行合并授权）· [证据](../acceptance/evidence/T-C02/README.md) · [AI 提示词](ai-prompts/c.md#t-c02) |
| [x] T-C03 安全集成最小服务与会话（P0） | C / 2 | T-C02、T-C01、T-C07 | services/integration、契约/部署说明 | API-03：OAuth2 授权码与会话/ACL/CSRF/退出、跨库隔离；不另建密码库；AC-AUTH/PLATFORM | Done（2026-11-15，仅受限会话/ACL演示）：44项本地、44项C02回归、53项真实检查；评审修复及负责人专项授权结项，长期部署/完整安全另验 · [证据](../acceptance/evidence/T-C03/README.md) · [交接](ai-handoffs/T-C03/handoff.json) · [AI 提示词](ai-prompts/c.md#t-c03) |
| [x] T-D02 权限回归（P0） | D / 1.5 | T-B03、T-C02 | tests/integration、角色表与证据 | SEC-01；AC-AUTH，匿名/非成员/只读/写/管理五类核心反例通过 | Done：174项真实检查、33项本地检查；PR #20已合并，专项授权见T-D02证据 · [AI 提示词](ai-prompts/d.md#t-d02) |
| [x] T-D03 安全样例和测试环境（P0） | D / 1 | T-D01；仅项目自建无害样例 | tests/fixtures/luojia_safe、固定清单、来源及验证证据 | v1.1：89样例/91refs/250对象，近似负例/原生ignore补齐；31项本地回归及静态检查 | Done：2026-11-09按用户专项授权完成输入准备与本地验证；PR #13已合入（fe9aba6），真实扫描/平台/CI仍NOT_RUN · [确认](../acceptance/evidence/T-D03/user-confirmation.md) · [交接](ai-handoffs/T-D03/handoff.json) · [AI 提示词](ai-prompts/d.md#t-d03) |
| [x] T-C07 接收与策略适配能力实验（P0） | C / 1.5 | T-B02、T-B04、T-C01、T-D03 | services/integration、contracts、实验记录 | 先用受审最小探针验证首写/全入口、状态伪造/管理员旁路、最终 ref 原子控制及重同步；固定输入/故障/预算协议；不依赖完整 C03；不可靠则 BLOCKED，不进入完整集成实现 | Done（2026-11-13，仅固定输入能力实验）：68 项本地检查与真实接收/状态/竞态/故障及非作者复核；完整可信门禁 NO_GO，未测项保留 · [证据](../acceptance/evidence/T-C07/shared-demo/README.md) · [交接](ai-handoffs/T-C07/handoff.json) · [AI 提示词](ai-prompts/c.md#t-c07) |
| [x] T-A06 M2 核心演示（P0） | A / 0.5 | T-B03、T-B04、T-C02、T-C03、T-D02、T-C07 | 证据索引/缺陷清单 | AC-CORE/AUTH/API 分项真实结果；核心演示不记整体安全通过；C07 接收/可信合并能力结论明确；待 C08/AC-GATE 复验，未过强制接收保护不开放用户写入 | Done（2026-11-15，仅本轮固定无害单服务器演示）：核心B03/C02/C03/D02分项及CI六场景+两准入反例实测通过；86/224/45项本地检查与独立技术复核，最终以验收索引和独审记录为准；扫描/AI NOT_RUN、可信合并NO_GO/NOT_ISSUED · [PR #24](https://github.com/herspacefly/LuoJiaKaiYuan/pull/24) · [证据](../acceptance/evidence/T-A06/README.md) · [交接](ai-handoffs/T-A06/handoff.json) · [AI 提示词](ai-prompts/a.md#t-a06) |

## W3：强制接收、扫描、可信合并与隔离 CI（M3，未来）

| ID / 复选 | 角色/估计 | 验收前置 | 文件/交付物 | 完成与验收条件 | 当前状态 |
| --- | --- | --- | --- | --- | --- |
| [x] T-B05 Runner 与可信示例工作流（P0） | B / 1.5 | T-B04、T-B03 | infra/runner、平台对应 workflow | ACT-01/02/04/07/09，基础隔离通过后仅运行固定 SHA 受审样例；状态对应、限额/敏感配置隔离；完整 AC-CI 依赖 D04/C08 | Done：2026-11-15，PR #22专项授权合并；仅固定受审无害单机演示，204项本地、6项真实执行与2项真实拒绝，完整AC-CI另验 · [证据](../acceptance/evidence/T-B05/README.md) · [交接](ai-handoffs/T-B05/handoff.json) · [AI 提示词](ai-prompts/b.md#t-b05) |
| [x] T-D04 CI 权限/销毁回归（P0） | D / 1.5 | T-B05 | tests/integration、隔离证据 | SEC-12、ACT-02；AC-ISO，越界/超时/残留/外网限制验证 | Done：2026-11-16 负责人专项委托受限结项；当前源码380项本地检查和完整真实回归PASS；[证据](../acceptance/evidence/T-D04/README.md) · [交接](ai-handoffs/T-D04/handoff.json) · [AI 提示词](ai-prompts/d.md#t-d04) |
| [x] T-C04 持久任务与安全事件（P0） | C / 2 | T-C03、T-C01 | integration 队列/验签/结果查询、tests/contract | API-02/06，AC-JOB/PLATFORM：幂等、重启、refs 对账、规则重扫、可信 worker/报告 ACL | Done（固定受审演示；PR #25复核修复，按负责人授权结项；[证据](../acceptance/evidence/T-C04/review.md)） · [AI 提示词](ai-prompts/c.md#t-c04) |
| [x] T-D08 推送密钥/历史扫描适配（P0） | D / 2 | T-D03、T-B04、T-C07 | scanner 受控 Gitleaks profile、测试/证据 | SEC-04/05，固定规则不信仓库 ignore；中间提交/跨 ref/全历史及超时失败；AC-PUSH/SCAN/ISO | Done：2026-11-14，仅固定无害单服务器演示；PR #21已合并，196项本地复验与74条真实执行符合预期，正式接收/合并门禁另验 · [证据](../acceptance/evidence/T-D08/README.md) · [交接](ai-handoffs/T-D08/handoff.json) · [AI 提示词](ai-prompts/d.md#t-d08) |
| [x] T-B08 全局接收与引用保护（P0） | B / 2 | T-C07、T-D08、T-B03 | infra/platform、scripts 可信薄适配、入口清单 | SEC-13/14/15：100 MiB、对象/ref、密钥、资源拒收及新库/多入口/升级覆盖；无可靠扩展点则不开放 | Done：2026-11-16，PR #28；本轮固定无害演示，210项本地、80项真实判定及4条观测，绕过入口默认关闭；按[专项授权/评审](../acceptance/evidence/T-B08/review.md)结项，不代表生产/完整AC-PUSH · [AI 提示词](ai-prompts/b.md#t-b08) |
| [x] T-D05 SAST/SCA/依赖审查（P0） | D / 3 | T-D03、T-B04、T-C04 | scanner、infra/scanner、tests、覆盖/情报表 | SEC-03/06/08/09，固定 Semgrep/OSV 等 profile，恶意包情报独立、增量依赖、未覆盖/过期不报清洁；AC-SCAN/SUPPLY/ISO | Done：2026-11-17，仅本轮固定无害单机；121项服务内、28个真实容器样例、72项C04通路、四公开坐标官方情报供证；[审查/授权](../acceptance/evidence/T-D05/review.md) · [交接](ai-handoffs/T-D05/handoff.json)，C08门禁另验 · [AI 提示词](ai-prompts/d.md#t-d05) |
| [x] T-C08 可信结果与合并控制（P0） | C / 3 | T-C04、T-B08、T-D05、T-D08、T-B05、T-D04 | integration、contracts、tests；必要时最小受控评审界面 | SEC-16、PR-11：来源/候选/head/base/策略绑定，抗同名状态伪造，审批失效/未解决事项/有限例外/竞态；AC-GATE | Done：2026-11-18，AI 技术审查及组合源码回归完成；固定候选单服务器演示，305项 staging、93项 OAuth/启动、136项 C09；现役生产未部署 · [证据](../acceptance/evidence/T-C08/final/review.md) · [AI 提示词](ai-prompts/c.md#t-c08) |
| [ ] T-D06 AI 评审最小适配（P1） | D / 1.5 | T-A07、T-C04、T-D01；商业模型 API 配置和发送范围确认 | services/ai、调用和错误说明 | AI-01/02/06，AC-AI；只读 diff 审逻辑/安全/性能，提示注入/无配置/失败真实处理，不签发安全通过 | Planned，T-A07本轮未选择，不启动 · [AI 提示词](ai-prompts/d.md#t-d06) |
| [ ] T-C05 增强查询与最小入口（P1） | C / 1 | T-A07、T-C04、T-D05 或 T-D06 | integration；必要时 apps/portal | 用户可提交/查状态/查报告；撤权后不可查；无需实现全站 UI | Planned，T-A07本轮未选择，不启动 · [AI 提示词](ai-prompts/c.md#t-c05) |
| [x] T-A07 M3 退出评审（P0） | A / 0.5 | T-B05、T-D04、T-B08、T-C08 | 里程碑证据和增强选择记录 | 接收/扫描/可信合并/CI/隔离有真实证据，复验 AC-CORE 的合并/状态门禁；AI 等 P1 在此后再选 | Done：2026-11-19，单服务器固定受审无害M3阶段；305项原生、完整D04、D08 74次、B08 80项+4观测、D05 28样例及最终后查、独立AI审查齐备；P1未选 · [PR #40](https://github.com/herspacefly/LuoJiaKaiYuan/pull/40) · [证据](../acceptance/evidence/T-A07/README.md) · [交接](ai-handoffs/T-A07/handoff.json) · [AI 提示词](ai-prompts/a.md#t-a07) |

## W4 与缓冲：恢复、回归和交付（M4/M5，未来）

| ID / 复选 | 角色/估计 | 验收前置 | 文件/交付物 | 完成与验收条件 | 当前状态 |
| --- | --- | --- | --- | --- | --- |
| [x] T-B06 一致备份与空白恢复（P0） | B / 2 | T-A06、T-B08 | scripts、infra、恢复手册与证据 | OPS-01，AC-RECOVERY；新隔离目标恢复、SHA/ACL/PR 核对，接收/门禁策略复验；记录 RPO/RTO | Done（单机固定样例；[恢复证据](../acceptance/evidence/T-B06/README.md)；AI 评审/负责人授权合并） · [AI 提示词](ai-prompts/b.md#t-b06) |
| [x] T-B07 可复现部署与维护（P0） | B / 1 | T-B05、T-B06、T-B08 | onboarding、版本/升级/回退/密钥说明 | 新成员可复现部署；升级/恢复后接收/门禁策略必须复验，无策略时不可写 | Done（单服务器固定样例，AI 技术审核）· [证据](../acceptance/evidence/T-B07/README.md) · [AI 提示词](ai-prompts/b.md#t-b07) |
| [x] T-C09 举报与受控处置（P0） | C / 1.5 | T-A10、T-C03、T-C04 | integration；最小报告/举报入口、处置手册、tests | SEC-17，受限工单、人工决定、限制全部分发入口、申诉/恢复/审计；AC-ABUSE/PLATFORM | Done：2026-11-17 本轮固定无害私有个人库演示；源码审查修复、49/44/75/75 项回归和 136 项真实检查通过；按用户明确授权 review/合并结项，独立人类领域签字未取得 · [评审](../acceptance/evidence/T-C09/review.md) · [AI 提示词](ai-prompts/c.md#t-c09) |
| [x] T-C06 API/故障回归（P0） | C / 1 | T-C02、T-C08、T-C09 | tests、契约与证据 | 核心/扩展 API 错误、撤销、CSRF/SSRF/注入/报告渲染、事件验签、故障拒绝；AC-PLATFORM | Done：2026-11-20，原PR #38源码审查与修复；334项本地、API/撤销/6类故障、OAuth93、举报160项真实通过；按负责人授权AI技术审查结项 · [证据](../acceptance/evidence/T-C06/README.md) · [AI 提示词](ai-prompts/c.md#t-c06) |
| [x] T-D09 安全绕过专项回归（P0） | D / 2 | T-C08、T-D02、T-D04、T-C09 | tests、安全用例实际证据 | AC-PUSH/GATE/SUPPLY/PLATFORM/ABUSE：多入口/伪状态/竞态/改规则/工件缓存/举报权限，所有 P0 反例通过 | Done：2026-11-24，32例组合回归239项本地PASS与真实门禁/举报原件齐备，[PR #41](https://github.com/herspacefly/LuoJiaKaiYuan/pull/41) 非作者独立评审通过并合并（7433960）；按用户明确授权AI评审/合并结项，独立人类领域签字未取得 · [当前证据](../acceptance/evidence/T-D09/README.md) · [交接](ai-handoffs/T-D09/handoff.json) · [AI 提示词](ai-prompts/d.md#t-d09) |
| [ ] T-D07 验收与证据审计（P0） | D / 1.5 | T-A07、T-B06、T-C06、T-D09 | acceptance 证据索引、缺陷清单 | 原 P0 与安全专项逐项实测；真实/替身/未覆盖区分，不以文档代运行；保存支持/情报版本 | 已取消（负责人指示；未运行，非 Done，不再阻塞 T-A08） · [原 AI 提示词](ai-prompts/d.md#t-d07) |
| [ ] T-D10 自动依赖更新 PR（P1） | D / 1 | T-A07、T-D05、T-C08；A 选择且有剩余工时 | scanner/运维配置、Renovate 文档及测试 | SEC-07，最小权限开 PR、不自批/合并，撤权生效；AC-SUPPLY 的 P1 场景 | Planned，T-A07本轮未选择，不启动 · [AI 提示词](ai-prompts/d.md#t-d10) |
| [ ] T-A08 发布和交接包（P0） | A / 1 | T-B07 | 发布说明、版本清单、演示/维护/限制 | AC-RELEASE；给另一成员执行验证；发布操作按当前专项授权及实际验收条件处理 | In progress（A 张宇翔 / codex/T-A08-herspacefly-release-handoff）· [Draft PR #39](https://github.com/herspacefly/LuoJiaKaiYuan/pull/39)：准备包与静态核验已交；D07 经用户决定跳过；服务器只读核查通过；真实复现及独立评审未齐 · [交接包](../releases/single-server-demo/README.md) · [交接](ai-handoffs/T-A08/handoff.json) · [AI 提示词](ai-prompts/a.md#t-a08) |
| [ ] T-A09 最终阻断项收敛（P0） | A 协调全员 / 预留 2 天 | T-A08 | M5 最终结论 | P0 失败不得宣称完成；明确未实现项、责任人、下一日期 | Planned · [AI 提示词](ai-prompts/a.md#t-a09) |

## 长期任务池

所有矩阵 P2/P3 条目均属于全面复刻目标的后续阶段需求，尚未认领和定期。每次只选择一个有用户价值的最小切片，先写范围/依赖/验收/成本，再进入 Issue。不要把矩阵中的每个差距同时分配给四个人。

## 当前阻塞登记

环境现状与恢复步骤见 [开发指南](../onboarding/development.md)；版本能力及资源核验见 [ADR-0001](../decisions/0001-platform-baseline.md)。

| 条件 | 影响 | 可继续工作 | 解除条件/负责人 |
| --- | --- | --- | --- |
| 2026-11-06 用户启动 Docker 后，CLI 29.9.2 / Compose v5.6.1 / Engine 29.9.2 Client/Server 只读复查通过；容器/卷/网络尚未验证 | 后续候选版本与平台部署仍需验证，不阻塞 B01 W1 文档结项 | 已完成版本/资源/恢复设计与静态检查 | B 在 A03/A05 后按 B02/B04 提供真实配置、候选版本与容器/卷/网络/独立执行区证据 |
| GitHub 姓名、账号和权限 API 已核对；成员独立副本协作演练、Gitea 身份及 CODEOWNERS 生效仍待验证。 | Gitea CODEOWNERS 与真实协作演练；GitHub 自动评审还需核对套餐 | 各角色 W1 文档任务 | B 提供实例；各成员核验身份/协作演练；A 按真实结果维护映射 |
| A03 W1已由负责人接受结项；C/D的时限/报告/情报字段尚未正式收敛，安装锁及领域采用决定未冻结 | 后续接口冻结、真实联调和部署，不阻A03/A05文档Done | 使用ADR的DEC/GAP作为后续输入，模型未配置仅影响P1 | C维护唯一新draft，B/D在明确SHA评审；不再收集A05容量/排期 |
| 执行区/域名/服务器未知 | 真实隔离 CI/目标部署 | 本地设计和受控核心验证准备 | B 明确资源；缺资源如实延期 |
| 接收/最终 ref/可信合并扩展点未实测 | 推送保护与安全合并是否可交付 | W1 设计、用例、版本核验 | B08/C07/C08 验证；不支持则关对应入口/阻止发布，不能改成异步提示冒充 |
| 模型配置/发送范围未确认 | 真实 AI | 契约、样例和替身测试设计 | A/D 确认供应商/预算/范围并注入配置 |
| 协作库远端保护未显示启用，规则集受套餐限制；GitHub 姓名、账号和权限 API 已核对；成员独立副本协作演练、Gitea 身份及 CODEOWNERS 生效仍待验证。 | 硬门禁与成员账号实际 push/PR | AI 可按既定授权正常推自己的任务分支及本任务 PR；纯文档检查后自动提交并正常推默认分支，其他改动走 PR | A/B 核对套餐与保护方案；付费/改可见性/权限另行确认，不自动变更 |
