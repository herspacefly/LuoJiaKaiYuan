# 珞珈开源

面向武汉大学师生的自托管代码协作平台。完整产品目标是全面复刻 GitHub 的功能，优先复用成熟组件，按可部署、可验证、可维护的阶段逐步交付。GitHub Copilot 对应能力由商业大模型 API 分阶段承接；安全防护贯穿全部阶段。

**阶段快照：截至 2026-11-20，已有 30 项任务在各自明示范围内完成，T-A06 已交付单服务器固定无害核心与 CI 受限演示，T-D04 已完成固定 CI 身份、隔离与销毁回归。** 逐项验收索引、真实报告和独立复核见 [T-A06 证据入口](docs/acceptance/evidence/T-A06/README.md)。T-B02 受控本机核心平台、T-B04 固定执行基础、T-B05 固定样例 Actions 及 T-D08 密钥历史扫描的既有完成范围分别保留。 [平台手册](infra/platform/README.md)提供真实 Compose、固定镜像、启停和接入说明；HTTPS、数据库隔离、账号会话、SSH独立实例与持久化均有实测。[B02 基线决定](docs/decisions/0003-b02-controlled-baseline.md)限定本机维护范围，未开放用户仓库写入；本次A06受限演示也不代表完整产品、生产或整套安全验收。 C07 已完成[固定输入能力实验](docs/acceptance/evidence/T-C07/shared-demo/README.md)，该次实验的完整可信合并结论为 NO_GO，后续 C08 的受限 staging 验收见下文，B08 已完成[固定无害接收演示及绕过修复](docs/acceptance/evidence/T-B08/README.md)，生产与完整可信合并仍未通过。

T-D05已完成本轮受限SAST/依赖审查及独立双情报通路，见[源码审查与实际证据](docs/acceptance/evidence/T-D05/review.md)：121项服务内、28个真实容器样例、72项C04通路及四公开坐标官方情报。报告仍不签发合并许可；C08正式门禁单独验收。

T-C09 已完成本轮固定无害私有个人库的举报、双人处置、逐入口限制与申诉恢复，见[源码审查、修复与当前证据](docs/acceptance/evidence/T-C09/review.md)。按负责人本次明确授权 review/合并结项；不表示现役启用或生产通过。

T-B06 已完成核心平台固定样例的一致备份与空白恢复，见[恢复审查与证据](docs/acceptance/evidence/T-B06/review.md)；包含 C04 持久状态的恢复仍拒绝。T-C08 已完成本轮单服务器固定候选门禁，PR #35/#37 组合源码的 305 项 staging、93 项 OAuth/启动与迁移、136 项 C09 兼容检查通过，见[当前结项证据](docs/acceptance/evidence/T-C08/final/review.md)；现役生产合并仍关闭。B07 已通过 PR #36 重新集成，并完成新建、升级与回退演练，见[B07 当前证据](docs/acceptance/evidence/T-B07/README.md)；原分支历史异常在[审计记录](docs/governance/audits/2026-11-18-repository-cleanup.md)中保留为历史。

T-A07 已完成本轮 M3 退出评审：[单服务器受限演示阶段通过](docs/acceptance/evidence/T-A07/README.md)，[非作者独立 AI 最终批准](docs/acceptance/evidence/T-A07/final-review.md)、原始正反例及清理后查齐备，阻塞无。当时 P1 三项仍未选择；该结论不扩大为生产、任意未知代码或完整产品安全验收。

T-C06 已完成 API/故障回归及源码修复：特殊 JSON/网页输入安全拒绝、334项本地与原生 API/OAuth/举报回归通过，见[当前证据与评审](docs/acceptance/evidence/T-C06/README.md)。旧 C08/C09 字节绑定由明确的新证据接续，历史报告不改写。

仓库后续已增加 [AI 聊天工作台](services/integration/chat/README.md)、[发布审核](services/review/README.md)及仓库导入等功能；各自实现和部署记录见对应文档。上述任务统计是历史快照，并非当前功能清单。本次未核验服务器现状或商业模型调用。

## 新成员从这里开始

本轮发布准备入口为 [T-A08 单服务器演示交接包](docs/releases/single-server-demo/README.md)，含精确源码/配置清单、允许样例及维护复现步骤。D07 已按负责人决定取消；T-A08 核心实例启动、重启和 HTTPS 健康曾实测通过；完整复现和独立评审未运行，AC-RELEASE 未通过；交接资料可先审阅，不作为发布或验收通过。

1. 阅读 [项目规则](AGENTS.md) 和 [开发环境指南](docs/onboarding/development.md)，按当前任务准备文档或受控开发环境；指南里的历史工具结果不能代替本机检查。
2. 核对 [四人分工与目录所有权](docs/governance/team.md)：A 张宇翔（`herspacefly`）、B 周子哲（`qwqwq397`）、C 林钰桐（`PYbCu`）、D 汪梦琪（`JJLR7`）。姓名与账号已确认，仓库邀请及各账号权限仍需实测。
3. 从 [任务清单](docs/planning/backlog.md) 找到本角色任务，按 [执行矩阵](docs/planning/task-execution.md) 区分开发、联调、最终验收条件；一次只执行一个主要任务。B01 已完成 W1 文档交付，B 先读其[交接](docs/planning/ai-handoffs/T-B01/handoff.json)；C01 已完成 W1 文档交付并合入 PR #6，C 先读其[交接](docs/planning/ai-handoffs/T-C01/handoff.json)；D01 已获用户确认 W1 Done，先读其[交接](docs/planning/ai-handoffs/T-D01/handoff.json)；A03 的W1候选文档已获负责人接受结项，A05已完成文档复核；后续按实际技术依赖推进。
4. 按 [协作规范](CONTRIBUTING.md) 和 [分支与 PR 流程](docs/governance/workflow.md) 在个人独立副本工作：纯文档检查后提交并正常推默认分支，其他改动走唯一任务分支及 PR。
5. 按 [验收标准](docs/acceptance/criteria.md)、[证据模板](docs/acceptance/evidence-template.md) 保存实际检查，用 [交接模板与 Schema](docs/planning/ai-prompts/handoff-template.md) 记录三层状态。未运行写 NOT_RUN；完成条件及负责人已明确接受的 W1 文档结项，以任务行和确认记录为准，不将文档 Done 当作运行验收通过。

负责人可使用[成员带读与任务布置指南](docs/governance/member-onboarding-guide.md)。 成员实际开工先看[AI 任务入口](docs/planning/ai-prompts/README.md)，再从任务行末复制本阶段提示词。

## 文档入口

| 需要了解 | 入口 |
| --- | --- |
| 完整文档导航 | [文档索引](docs/README.md) |
| GitHub 功能及 Gitea 差距 | [功能矩阵](docs/research/github-feature-matrix.md)、[官方来源](docs/research/sources.md) |
| 24 项代码检查与防攻击 | [安全方案](docs/security/code-security-plan.md)、[43 个专项验收场景](docs/acceptance/security-cases.md)、[安全资料](docs/research/security-sources.md) |
| 系统关系、信任边界 | [系统架构图](docs/architecture/system.md)、[选型建议](docs/decisions/0001-platform-baseline.md) |
| 文件放哪里、谁负责 | [目录设计](docs/architecture/repository-layout.md)、[目录所有权](docs/governance/team.md) |
| 先做什么、何时交付 | [里程碑](docs/planning/milestones.md)、[任务清单](docs/planning/backlog.md) |
| AI 怎样开工、怎样交接 | [角色提示词](docs/planning/ai-prompts/README.md)、[执行矩阵](docs/planning/task-execution.md)、[交接模板](docs/planning/ai-prompts/handoff-template.md) |
| 本次入口复核与静态检查命令 | [T-A01 证据及复跑步骤](docs/acceptance/evidence/T-A01/2026-11-01-static-checks.md)、[进度](docs/planning/ai-handoffs/T-A01/PROGRESS.md)、[机器可读交接](docs/planning/ai-handoffs/T-A01/handoff.json) |
| A03 已完成的候选基线 | [结项与整理记录](docs/acceptance/evidence/T-A03/closeout.md)、[交接](docs/planning/ai-handoffs/T-A03/handoff.json)；PR #9 已合入，A05 文档复核见[本次证据](docs/acceptance/evidence/T-A05/2026-11-08-audit.md) |
| B01 已完成的部署与接收安全设计 | [证据及复跑入口](docs/acceptance/evidence/T-B01/README.md)、[交接](docs/planning/ai-handoffs/T-B01/handoff.json)；PR #5 已合并，真实部署与安全实验仍 NOT_RUN |
| D01 已完成的扫描/AI 设计 | [设计与静态证据](docs/acceptance/evidence/T-D01/README.md)、[W1 评审确认](docs/acceptance/evidence/T-D01/user-confirmation.md)；PR #7已合入；D01当时真实扫描/模型未运行，当前密钥扫描实测见D08，模型仍按后续任务验收 |
| A06 核心与 CI 受限演示 | [演示、验收索引及独立复核](docs/acceptance/evidence/T-A06/README.md)、[三份交接入口](docs/planning/ai-handoffs/T-A06/handoff.json)；核心 B03 15 项、C02 14 项主检查及 6 项明确代理故障、C03 53 项、D02 174 项，CI 六场景与两准入反例有真实证据；完整可信合并仍 NO_GO |
| B05 已完成的固定样例 Actions | [操作与报告接口](infra/runner/actions.md)、[真实证据与结项](docs/acceptance/evidence/T-B05/README.md)；单机临时实例固定无害演示，可信 `luojia/ci` 和完整 AC-CI 由 D04/C08 后续复验 |
| D04 已完成的 CI 隔离回归 | [真实结果、修复与受限结项](docs/acceptance/evidence/T-D04/README.md)、[交接](docs/planning/ai-handoffs/T-D04/handoff.json)；专用运行时网络、原生取消/重启回收及零残留，原生 Token 权限限制如实保留 |
| D09 安全组合回归（已合并） | [当前结果与范围](docs/acceptance/evidence/T-D09/README.md)、[接续入口](docs/acceptance/evidence/T-D09/CONTINUE.md)；PR #41 已通过非作者独立评审并合并，按用户授权AI技术评审结项，不代表现役生产启用 |
| B08 固定无害接收保护 | [入口、hook 与扫描操作](infra/platform/receive-protection.md)、[真实复验与评审](docs/acceptance/evidence/T-B08/README.md)；210项本地、80项真实判定通过，4条观测单列；未覆盖写入口关闭，现役平台保持维护状态 |
| D08 已完成的密钥历史扫描 | [服务接口](services/scanner/README.md)、[容器与工具打包](infra/scanner/README.md)、[实测与交接](docs/acceptance/evidence/T-D08/README.md)；仅固定无害单服务器演示，B08/C08正式接收与合并门禁另验 |
| C04 持久任务与安全事件 | [已合并交接](https://github.com/herspacefly/LuoJiaKaiYuan/blob/57dc102a2841fb3c7848dfb32bbefab601cca1f3/docs/planning/ai-handoffs/T-C04/handoff.json)、[证据与复核](https://github.com/herspacefly/LuoJiaKaiYuan/blob/57dc102a2841fb3c7848dfb32bbefab601cca1f3/docs/acceptance/evidence/T-C04/README.md)；PR #25 已按其受限范围结项，包含原生事件与固定 worker 演练；结果仍 `gate_eligible=false`，本次仅同步其记录，不代称新的验收 |
| C03 会话与权限 | [部署/迁移与接口](services/integration/c03/README.md)、[证据与评审](docs/acceptance/evidence/T-C03/README.md)；44项本地、44项客户端回归与53项真实检查通过，仅受限演示，未长期部署 |
| 服务如何对接 | [集成边界草案](docs/contracts/integration-boundaries.md) |
| 首次初始化的检查记录 | [基础初始化报告（历史快照）](docs/acceptance/foundation-report.md) |

## 范围与当前事实

- 工作目录为当前仓库根目录（`<repository-root>`）；每位成员使用独立工作副本，操作前核对 `origin` 的 fetch/push 均指向指定协作仓库。项目名称为“珞珈开源”。
- 团队协作仓库为 [herspacefly/LuoJiaKaiYuan](https://github.com/herspacefly/LuoJiaKaiYuan)，与当前 `origin` 一致；当前默认/集成分支为 `ZhiXieYunShu(Zhang)`；`MVP` 保存历史 MVP 实现，不是默认分支且不接收当前开发提交。成员与 AI 可正常推送自己的任务分支并提交 PR，经评审后合入；纯文档检查后自动提交并正常推默认分支，其他改动走 PR；常规流程及各任务专项授权分别见协作流程、[B05授权](docs/acceptance/evidence/T-B05/user-authorization.md)和[A06授权](docs/acceptance/evidence/T-A06/user-authorization.md)。2026-11-01远端记录未显示保护、规则集受套餐限制，不能将流程约定当作硬门禁，详见[协作流程](docs/governance/workflow.md)。
- Gitea/PostgreSQL/Caddy 已按 B02 固定摘要完成受控本机验证；B04 又完成共机专用 Docker/containerd、固定准入、网络/资源/销毁及自动回收实测与独立技术复核，见 [B04 交接](docs/planning/ai-handoffs/T-B04/handoff.json)。B04仅覆盖受审固定无害探针；D08已完成[固定样例密钥历史扫描](docs/acceptance/evidence/T-D08/README.md)，B05已完成[固定受审样例 Actions](docs/acceptance/evidence/T-B05/README.md)，包含提交/日志/执行与清理绑定；其他扫描能力、模型和完整产品分别验收。
- T-A06 复用六项正式前置完成受限演示，并在 PR #24 修复本轮发现的测试准备、临时资源清理和可复现构建问题。当前 Actions 运行字节与工具锁以 [A06 受审清单](docs/acceptance/evidence/T-A06/approved-fixtures.json)、验收索引及独立复核为准；B05 历史报告保留，不把旧报告当作当前字节的实测。B05 只是 CI 展示条件，不新增为 M2 正式前置。
- 已有 `infra/platform/compose.yaml` 与维护/验收入口，按平台手册使用；A06 当时正式用户仓库、任意 CI、扫描和模型入口未开放；后续功能及当前状态应查各自文档与现场验证；B05/A06 的真实 Actions 使用同机临时测试实例，原平台 Actions 未常驻开放。A06 当时的 CI 演示链中 secret/SAST/SCA/恶意包/AI 均为 `NOT_RUN`（历史范围；D05 后续扫描及 PR #35 的候选门禁证据分别查看对应报告），`trusted_luojia_ci=NOT_ISSUED`；本次完成不代表生产、任意不可信代码安全或完整 AC-CORE/AUTH/CI/GATE 通过。
- 2026-10-31 的工具检查仅为[环境历史记录](docs/acceptance/environment-review-2026-10-31.md)；2026-11-06 B01 已完成文档设计并合入默认分支，最新工具观察与候选版本区别见[开发指南](docs/onboarding/development.md)。Docker 查询通过只证明工具连接；平台本机证据见 B02；D08密钥扫描已有受限容器实测，B05固定样例CI已有独立实测，D05 后续扫描、完整AC-CI、模型和 B06 的恢复范围以对应任务证据为准，不沿用旧快照作为已运行结果。
- 30 天优先交付核心协作与 P0 安全基线：接收前保护、基础 secret/SAST/SCA、可信合并、隔离和举报处置；AI（商业大模型 API）和自动更新 PR 为后置增强。版本能力或工时受阻则如实延期，不降低门禁；全面复刻 GitHub 是完整产品目标，不以本阶段基线替代全部目标。
- 许可协议尚待负责人选择；本次不擅自添加开源许可证或继承历史实现的许可结论。
