# 2026-11-18 仓库状态、知识同步与清理结果

后续更新：B07 已经 PR #36 在默认分支重新集成，详见[B07 当前交付](../../acceptance/evidence/T-B07/README.md)。下述分支历史异常与待集成描述属于初次盘点，不再作为当前待办。

本次核对唯一协作仓库 `herspacefly/LuoJiaKaiYuan`、本地工作副本与项目服务器。审计基线为默认分支 `ZhiXieYunShu(Zhang)` 的 `948d37cec498f4ddfd19359830cc2bf1b4e1843a`。文档同步另包含两份交接与公共 Schema 的兼容修复，因此整体走独立任务分支与 PR，不直推默认分支；不改变安全策略、验收标准或任务批准。

初次盘点时共有 37 项任务、27 份交接，26 项 Done，C08 blocked；该状态已由后续复验更新。当前 C08 已完成本轮结项，PR35/PR37 的正式 B08、93 项 OAuth、305 项 staging 与 136 项串行 C09 通过，详见[当前结项](../../acceptance/evidence/T-C08/final/review.md)。盘点时 GitHub 36 个 PR 中，32 个 merged、2 个 closed 未合并（#10、#16）、2 个仍为 open Draft（#35、#36）；该快照不包含承载本次修改的新 PR。关闭、合并、部署与最终验收分别核对，不能相互替代。

| 事实面 | 本次状态与处理 |
| --- | --- |
| 代码 | 已枚举基线的 1190 个跟踪文件、235 个 Markdown；重点查阅 B07 部署/证据、B08 同步、B06 恢复、C08 与 D04 的实现及证据边界。没有重新审计所有已合并代码，也没有重新运行历史集成测试 |
| 运行态 | Workbench 只读核对：Engine 29.9.3、Compose 5.7.0、Gitea 28.3.0；三个核心容器 healthy；开发 CA 校验的 HTTPS 健康请求 pass；专用 B04 daemon 无容器。没有部署或清理服务器 |
| 文档 | 更新任务数量、C08/B07 当前交付状态、D05 扫描与 B06 恢复事实；区分 WSL 历史环境、服务器现状及各次演练。保留带源码绑定的历史证据原文 |
| 规则 | 检查根 AGENTS.md、工作流与忽略规则；本仓库无更深层 AGENTS.md。规则不变；工作流只修正过时事实，并将 2026-11-01 GitHub 保护能力标成历史记录。本次没有重新验证当前保护配置或成员权限 |
| 记忆 | generated-read-only；用于定位既有恢复、接收与清理边界，本次未写记忆 |
| 工作区 | 保留主工作区原有两处暂存修改、C08 活跃工作树、恢复包和运行配置；初次盘点时未执行删除，确认后已完成下文 29 项精确清理；未执行 prune、reset、强推或合并 |

完整 PR、refs、任务与运行态快照见[机器可读盘点](2026-11-18-repository-snapshot.json)，精确删除候选见[清理预览](2026-11-18-cleanup-preview.json)。

## 已结项或已关闭 PR 中仍需处理的问题

负责人在本报告后的当前会话明确确认：项目由 AI agent 完成技术审查，不要求人工技术评审。仅缺人工评审、人工签名或另一成员手工演练，不再列为问题或结项阻塞；历史 NOT_RUN 保留为历史事实，不补造批准。技术实现、实际测试及证据完整性仍须由 agent 核实。B07 的历史/交付异常仍保留；跨版本升级未测属于技术覆盖边界，不能由审查方式替代。

| 优先级 / 对象 | 核实的不足及影响 | 当前处理与后续 |
| --- | --- | --- |
| 高：B07 / PR #34 | GitHub 记录合并提交 `846e730ce30e4515c89b8f76a3d803cb7f8d46ad`，但它不在当前默认分支历史中；32 个 merged PR 中仅 #34 存在此现象。B07 部署脚本、操作清单和交接不在当前默认树。不能把“PR merged”当作当前已交付 | 任务行及入口明确异常，保留 B07 与 revert 分支。需要核对远端历史变更的原因，再决定重新集成还是保留撤回；本次不猜测操作者，也不移动 refs |
| 高：B08 / PR #28（R2，本次已修复） | 审计时[同步器](../../../infra/platform/b08_hooks.py)的 `_git_config` 没有跨 UID 的 Git 信任处理，也没有恢复配置文件所有者。C08 后续 staging 的实际复现表明：root 同步把 UID1000、0600 的 `config` 变为 root、0600，Gitea PR 回读从对象变成 null，恢复所有者后回读正常。这是 root 控制面复用同步器的兼容性问题；不是已经证明现役平台可绕过 | [复现原件（PR #35 精确提交）](https://github.com/herspacefly/LuoJiaKaiYuan/blob/e4664d86fd28ec3db36d4c4c4941684f5627d564/docs/acceptance/evidence/T-C08/platform-control-ownership-repro.txt)仍保留。PR #35 的 `StagingFixture.hook_inventory` 当时仅为 staging 加了精确仓库 safe.directory 与 uid/gid/mode 保持。2026-11-18 在本 PR 修复正式 B08 CLI：命令级精确仓库信任、配置类型拒绝、成功/失败/超时后恢复 uid/gid/mode，恢复失败拒绝。root 35 项无跳过回归及独立 AI 技术审查通过，见[R2 新证据](../../acceptance/evidence/T-B08/pr37-r2/README.md)；未操作服务器或重跑 Gitea PR API，原始复现及固定演示结项范围保留 |
| 中：B06 / PR #32 | [恢复实现](../../../scripts/tb06_platform_restore.py)发现 `c04_%` 表便拒绝继续，可信租约/会话失效适配器尚未接入。因此不能恢复已经启用 C04 的整套集成状态 | 属于明确保留的功能缺口，拒绝行为正确。已修正入口中“空白恢复全部尚未开展”的旧说法，保留[受限结项](../../acceptance/evidence/T-B06/review.md)。需要另做集成状态恢复适配；单次 RPO 7.437s / RTO 129.805s 不是生产 SLA |
| 中：D04 / PR #26、#27、#29 | [真实证据](../../acceptance/evidence/T-D04/README.md)仍有 `native_token_least_privilege=false`：原生 task Token 的 status/refs 写操作返回 201。job 不取得该 Token，受限固定作业隔离已经验证，但不能据此宣称原生 Token 最小权限或任意作业安全通过 | 保留既有受限结项和 `trusted_luojia_ci=NOT_ISSUED`。若要开放原生 Actions 或任意代码，仍需针对该路径解决权限边界并验收；本次没有改权限 |
| 已处理：C08 / PR #33、#35 | 初次盘点时仅组件已合入，OAuth/受限验收尚未闭环 | 后续组合源码完成 305 项正式 B08 staging、93 项真实 OAuth 和 136 项 C09，AI 技术审查已完成，任务在固定单服务器演示范围 Done；[当前证据](../../acceptance/evidence/T-C08/final/review.md)。生产仍未部署 |
| 中：C04 / PR #25、C09 / PR #31 的交接 | 本次完整 Schema 检查在 27 份中发现这两份不合格：未定义字段、C04 reviews 缺必要字段、C09 pr_mode 使用未定义枚举。A05 既有检查只验证 A05 交接，未检出该问题。C09 的实际消费者又依赖尚未定义于 Schema 的 integration_evidence；不能简单删除该字段 | 本次归一化两份交接并为现有字段补充严格相对路径定义，保留 `additionalProperties=false`。原件、所有被归档元数据及首次失败结果分别见[归档](2026-11-18-handoff-before-normalization.json)和[首次检查](2026-11-18-validation-initial.json)。source/status/readiness、测试结果和未知退出码保持原值；只映射已有批准，不增加批准 |
| 低：#36 与历史交接元数据 | #36 是 open Draft，正文仍为空模板。其 head `db3acf2cd91ad6b0b9af8171966a96e8ae907970` 的父提交是 #34 的 merge commit，但最终文件树与本次审计基线完全一致，当前无内容差异。A04/A10 等历史交接中的 `pr_mode=draft` 则记录提交时模式，并非实时 PR 状态 | #36 不自动合并、关闭或删分支；由相关任务明确撤回原因和当前处理意图。历史交接保持源码绑定；当前 PR 状态统一见本次快照 |

上表把真实缺口与“仅交付受限范围”分开。没有因为 W1 文档未部署、固定无害演练未覆盖生产或负责人曾明确接受的范围有限，就撤销原任务 Done。新增发现也没有通过本次文档修改伪装成已修复。

## 已同步的现役说明

- [项目入口](../../../README.md)和[文档索引](../../README.md)：26 项 Done，加入 B06、C08 Draft 和 B07 异常指针；限定 A06 当时的扫描 NOT_RUN。
- [系统架构](../../architecture/system.md)、[目录设计](../../architecture/repository-layout.md)及[集成边界](../../contracts/integration-boundaries.md)：补充后续受限扫描、集成与恢复成果，明确组件、staging 和现役平台的区别。
- [开发指南](../../onboarding/development.md)、[里程碑](../../planning/milestones.md)、[任务清单](../../planning/backlog.md)及[协作流程](../workflow.md)：修正旧环境、后续任务及“无真实生产者”的泛化表述。原计划日期、历史证据和原有验收要求保留。
- [交接 Schema](../../planning/ai-prompts/handoff.schema.json)、[填写说明](../../planning/ai-prompts/handoff-template.md)、[C04 交接](../../planning/ai-handoffs/T-C04/handoff.json)与[C09 交接](../../planning/ai-handoffs/T-C09/handoff.json)：对齐既有字段和真实消费者。没有修改业务实现、报告原件、任务来源 SHA 或批准范围。
- [全量交接检查](../../../scripts/check_handoffs.py)：遍历所有 handoff，并可执行 11 个字段/路径拒绝样例；不依赖 A05 历史检查只校验单份交接的行为。

## 精确清理清单与执行结果

初次盘点的删除候选共 29 个路径，当时占用 78,548,992 bytes（约 74.9 MiB）：16 个忽略的 Python 缓存目录、2 个旧评审虚拟环境、11 份与 PR #35 正式证据逐字节相同的本地临时副本。清单记录完整绝对路径、大小、内容清单摘要；证据副本另附 SHA-256 与保留的正式文件路径。失败历史只在已经有正式原件且字节完全相同时才列入副本清理。

两份旧环境为 `/tmp/luojia-c08-review-env` 和 `/tmp/luojia-c08-review-test-env`。保留最新验证环境与 D05 环境、所有尚未证明为重复件的原始日志/归档/传输目录。未发现可以安全列入本轮删除的跟踪源码或正式证据。

| 对象 | 本轮决定与理由 |
| --- | --- |
| 远端 `MVP`、默认分支 | 保留：历史产品实现、当前集成基线 |
| 远端 B07、C08、revert-34 三个任务分支 | 保留：B07 当前未集成且有历史异常；C08 #35 与 revert #36 仍开放。无远端分支删除候选 |
| 本地主工作区 | 保留：`apps/README.md`、`services/integration/README.md` 的两处暂存修改属于既有现场，本次未纳入提交 |
| `/tmp/luojia-c08-dispatch-948d37c` | 保留：活跃 #35 的唯一注册任务工作树，HEAD `e4664d86fd28ec3db36d4c4c4941684f5627d564` |
| `/tmp/luojia-neat-20261118-audit` 与本次审计分支 | 保留至报告复核与确认清场完成，不在预览阶段删除自身现场 |
| 根 `.local/b02-recovery-20261109` | 保留：含恢复 bundle、补丁、未跟踪文件归档及旧运行配置，未证明可完全重建，不按缓存删除 |
| `infra/platform/.local`、A06 `.local`、integration `.local` | 保留：运行配置/凭据、演练缓存或尚未确定用途；不读取或发布秘密值，不以 ignored 推定无用 |
| 服务器目录、卷、服务和镜像 | out-of-scope：本次仅只读盘点，不列入删除 |

**用户看完报告后于 2026-11-18 明确回复“请清理”；已逐项核对并删除全部 29 个候选，没有摘要变化对象。** [清理回执](2026-11-18-cleanup-receipt.json)记录实际删除路径及保留项检查。原有暂存补丁、活跃工作树、恢复包和运行配置均保留，远端分支未删除。 确认范围以[逐路径清单](2026-11-18-cleanup-preview.json)为准；执行前须重新核对对象及摘要，发生变化的对象保留并说明。没有使用 `git clean`、远端 prune 或批量按“已合并”删除。

## 本次验证与局限

初次治理核对的执行记录及结果见[文档验证结果](2026-11-18-validation.json)，其中 C09 检查 PASS 只适用于 R2 修改之前的文件版本，不能沿用于最新候选。该阶段运行文档检查、27 份交接 Schema 验证、11 个拒绝样例、C09 交付材料检查、链接检查、Git 差异和远端 refs 核对；没有重跑 scanner、CI、恢复或写控制集成测试。原报告中的测试数量是对应版本的历史证据，不是本次新测结果。

首次 Schema 失败与[C04 历史检查拒绝的后续记录](2026-11-18-validation-followup.json)均保留。C04 `check_delivery.py` 要求报告年龄小于 24 小时，2026-11-15 的历史报告在本次运行时以退出码 1、`stale evidence` 拒绝；这是预期的过期拒绝，不是新的集成通过。

附加[历史摘要比较](2026-11-18-validation.json)还确认：两个报告的 101 条源码绑定中，13 条已随先前的 D04/C09/B06 等合并发生变化（12 个不同文件），这 13 条是初次治理核对时相对于审计基线的历史漂移，不是 R2 修复后的最新统计。它们不能作为当前候选的完整集成通过；本次只验证基线文件和 handoff 来源、检查结果/命令未被本次整理改变。没有更新旧摘要、系统时间、报告日期或新鲜度要求，也没有补发集成通过。[初版比较失败](2026-11-18-validation-historical-drift.json)按原退出码保留。

R2 后新增的 C09 绑定漂移为 `infra/platform/b08_hooks.py`、`infra/platform/receive-protection.md`、`infra/platform/test_b08_receive.py`：三者在基线 `948d37c` 均匹配 C09 历史报告，最新候选均不匹配。正式 `services/integration/c09/check_delivery.py` 在恢复历史对象后仍以退出码 1、`AssertionError: infra/platform/b08_hooks.py` 拒绝当前源码；这次真实拒绝及完整摘要比较保存在[PR 收尾验证](2026-11-18-pr37-closeout.json)。这是历史报告不能覆盖新文件的证据边界，不是新 C09 集成通过，也未证明业务回归；C09 的历史受限 Done、旧报告、旧摘要和严格检查器均保持。完整评审发现的 P2 表述问题及 P3 清理阶段措辞已据此修正，收尾范围与独立复核见[收尾记录](2026-11-18-pr37-closeout.md)。

服务器检查有三次错误路径探测：一次写错 B04 socket、两次写错 CA 路径；均在快照保留失败状态，最后按仓库配置使用正确路径通过。首次 curl 与版本查询组合时 shell 返回 0，curl 本身仍失败，未将组合退出码记作健康通过。

本次未验证公网域名 TLS、当前 GitHub 分支保护/成员权限、生产写控制、整个集成库恢复和跨版本升级。剩余待办是本报告列明的任务缺口及远端历史核对；本次没有增设新签署或审批条件。

## 给修复 agent 的任务入口

“PR #37 的问题”指本报告列出的项目遗留问题，不仅指 PR #37 自身的代码评审意见。先读取 PR 最新描述、本报告、相关源码与证据，复核当前状态后再修复；已由 #37 修复的 C04/C09 交接格式不重复处理。若只缺人工审查，不作为阻塞；使用其他 AI agent 的实际技术审查记录，不伪造人的批准。

多人各用自己的 agent 时，每人只领取一个明确编号：R1=B07/#34/#36 历史与交付一致性；R2=B08 跨 UID 同步；R3=B06 含 C04 状态恢复；R4=D04 原生 Token 权限边界；R5=C08/#35 当前候选门禁的集成与结项核对。R1 包含 #36 的处理意图核对；不得因无差异就擅自删除或合并。不同 agent 不要同时修改同一 PR 分支；各自使用任务分支和 PR，实际运行相关检查并记录源码 SHA、环境与证据。保留有效的关闭策略；不通过删除检查、修改历史报告或直接改通过标志来完成任务。生产改动、删除和合并遵循当前授权，AI 审查方式不自动扩大操作授权。
