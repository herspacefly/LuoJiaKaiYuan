# T-C08 当前证据

**当前本轮已结项**：组合源码 `3e7de510d84d1b8cbb03be3653045ad9293b05d8`，305 项真实 staging、93 项 OAuth/启动/迁移、136 项串行 C09 和本地回归通过。正式 B08 同步器直接参与复验，不再使用替换函数。AI 技术审查完成，详见[结项说明](final/review.md)、[当前摘要](final/closeout.json)；现役生产仍未部署。下文是各轮历史输入与结果，不是当前阻塞清单。

C08 已在服务器隔离 staging Gitea、PostgreSQL 和 mTLS 环境完成四类真实报告、平台写入口控制及异常恢复验证。305 项检查通过，当前 `platform_atomic_control_verified=true`，范围为 `fixed-candidate-staging-only`。SAST/SCA 仍为 `pass`。长期生产平台未修改，独立验收仍 pending；下文保留各轮历史结果。当前工作为 [PR #35](https://github.com/herspacefly/LuoJiaKaiYuan/pull/35)，分支 `codex/T-C08-guarded-dispatch`。早期 [PR #33](https://github.com/herspacefly/LuoJiaKaiYuan/pull/33)，分支 `codex/T-C08-PYbCu-trusted-merge`，基线 `ab653cb1619571dc6cfa1deea31dedcda10e838a`；首轮服务/采集源码 `2b5dbcee147fab555cceb27b0b432f6396154232`，D05 采集源码 `8bc80d7e98ab60e78dd5710cf164a155a9aad189`。报告的 SHA/逐文件摘要绑定各次实际执行版本，后续证据文档提交不替换被测 SHA。

| 层次 | 实际结果 | 证据 |
| --- | --- | --- |
| 实现 | 可信台账、候选代次、角色/实时撤权、事项/有限例外、一次性授权与界面已实现；生产 merge 保持关闭 | 服务 README、契约、71 项 [C08 测试](platform-control-c08.txt) |
| 身份/台账组合 | 75 项 C04 组合、44 项 C03 回归 PASS；合成身份/输入 | [C04](c04-composition.txt)、[C03](c03-regression.txt) |
| 本地原子组件 | 10 项实际 Git ref 事务/SSH 签名 PASS，服务报告/身份为合成 | [JSON](git-component.json)、[原输出](git-component.txt) |
| 历史真实上游 D05 | 临时 Gitea/PostgreSQL/OAuth/TLS/mTLS + 实际固定 D03 扫描 PASS；情报输入明确 synthetic，coverage partial | [原报告](d05-native.json)；1 份可信观测，不可放行 |
| 历史真实上游 B05/D08 | Gitea 原生 Webhook 自动投递 PASS；CI succeeded/failed/timed_out/cancelled/cleanup-failed；D08 clean/positive；7 份可信观测 | [原报告](b05-d08-native.json)；清理失败 REJECTED，其余 STORED_NOT_ELIGIBLE，许可 0 |
| 作者自查 | 原提交的实现、证据与权限自查 | [自查](author-review.md) |
| 本轮技术审查 | AI agent 已完成；不要求人工审查 | [审查与复验](final/review.md) |
| 完整候选及平台最终合并 | staging 四类报告、全入口控制、许可与恢复验证 PASS；生产部署 **NOT_RUN** | [当前摘要](platform-control-index.json) · [跨模块方案](../../../contracts/c08-platform-integration-plan.md) |

## 2026-11-18 staging 平台写入控制验证

本轮先对照 C08 接续方案、B08 接收保护及锁定上游路由，建立 [W01–W12、F01–F10 清单](platform-control-plan.md)，再直接在项目服务器创建隔离 staging。受测源码 `84738d1c02060b25f1e88a784da6fb2e15964bf8`；Gitea 实际版本 28.3.0，镜像内容 ID `sha256:d60f400a84b1b4d8483d494f4e77d17aba9765ef072e3ccfe42399a53e0ffb76`；Caddy 2.11.9 的锁定内容 ID `sha256:5813f7eb9b94fac4970f9f576695fe1ed1d53d41586fd3eaa350caf7c4627d9c`；Docker 29.9.3，Python 3.12.16。普通入口使用 loopback HTTP，C04 worker 使用实际 mTLS。本轮未声称生产 HTTPS 或跨版本升级通过。

| 组别 | 候选 head / signed candidate | 实测结果 | 原件 |
| --- | --- | --- | --- |
| 正向许可与精确回读 | `4e902832e43c23ee5e0672f2d0b7f0acc9866236` | 152 项 PASS，request=merged，许可 consumed；目标与 Gitea merge_commit_sha 精确一致，重放拒绝 | [正向组](platform-control-confirmed.json) |
| 标记撤权与结果未知 | `6f1e552c63625bd49b902b1dc7636c903df6f012` | 153 项 PASS，实际撤销标记账号仓库权限后，Git 已写但请求保持 unknown、许可 burned；轮换凭据后只作外部精确对账，旧许可不复活 | [异常组](platform-control-unknown.json) |
| 清理与平台保留 | 两组各有独立 Gitea/Caddy/PostgreSQL/客户端网络与四个作业容器 | 全部本次容器、网络及临时库已清理；B04 无运行作业，原三个长期平台容器保持 healthy | [独立后查](platform-control-postflight.json) |
| 本地回归与材料 | C08 71、C04 75、B08 21 项 | PASS；缺单个操作、错误候选、清理 unknown 或缺异常组均拒绝产生 true | [C08](platform-control-c08.txt) · [C04](platform-control-c04.txt) · [B08](platform-control-b08.txt) |

每组先重新执行四类真实 CI/扫描任务，以 PostgreSQL/mTLS 存储同一候选的完整 pass 证据。随后密封该仓库：Gitea 仓库只读挂载，后端没有任何宿主机发布端口；普通写协作者、站点管理员和持标记凭据者经相同 Caddy 入口均不能写 Git、Contents/API、分支/tag、PR merge/手工标记、Web、仓库创建/转移/导入/镜像、管理面及其它未审入口。SSH Git 明确关闭，未将“关闭”称为扫描成功。独立客户端网络实际验证只能读网关，无法连接私有后端。C08 标记只经受信控制面的 stdin 到容器 loopback，不向普通入口增加凭据白名单。

实测包括许可缺失/过期、worker 撤权、报告缺失、策略漂移、实时评审 ACL 撤销、维护状态、网关策略摘要变化、错误 tree/父关系/签名策略、unsigned commit、head/base 漂移和 Git 持锁并发写入。许可失效后恢复原条件也不能重放；签名写入前同时锁住 head 和 target。冷恢复真实复制已停止的 staging Gitea 数据库及仓库，故意遗漏策略 hook，确认核验失败且入口保持关闭，再执行 `admin regenerate hooks`、B08 双 hook 重同步/核验、重新只读挂载和网络验证。独立 C08 PostgreSQL 许可库没有回滚，已 burned 的记录保持原状；不支持恢复活动 C08 数据库的路径继续关闭。

首次运行因 root 的 Git config 原子替换改变了 0600 配置文件的所有者，导致 Gitea 返回空 PR。记录了 [失败原件](platform-control-initial-failure.json)、[原输出](platform-control-initial-failure.txt)、[独立传输检查](platform-control-transport-repro.txt) 和 [所有权最小复现](platform-control-ownership-repro.txt)。staging 的真实 Git 配置适配层现保留原 uid/gid/mode，修复后两组完整复跑均通过，未放宽 Gitea/报告/入口校验。

[汇总与逐文件摘要](platform-control-index.json) 的 `platform_atomic_control_verified` 仅在 22 个必需族及每个操作/身份、候选绑定、四份报告、正向回读、异常处理和全部清理均通过后计算为 `true`。原始每项都记录 UTC 时间、环境、Gitea 版本/镜像、候选、refs/PR 快照和清理；写入与故障用例同时保留操作前的引用记录。历史组件报告中的 false 保留原义。此结果验证固定候选的 staging 配置；未开启生产适配器，临时账号审批仍是功能测试，不能代替非作者人工验收。

完整命令及退出码在汇总的 `test_commands` / `local_test_commands` / `exit_codes`。本地 C08/C04 回归已使用 Python 3.12.3 及精确依赖锁复测，服务器实际流水线使用 Python 3.12.16。入口为 `verify_platform_control.py --allow-disposable-write --case confirmed|unknown --official <快照目录> --official-pins <预登记摘要> --report <新文件>`，使用 Workbench、干净的 `/tmp/luojia-c08-native-*` 副本及已按哈希锁安装的 Python 环境。交付检查继续使用 `python services/integration/c08/check_delivery.py`。

## 2026-11-18 获准 profile 的重扫与 C04/C08 联调

负责人在当前 Codex 会话明确批准 PR #35 的七条原创规则及对应 profile 用于 C08 的 SAST/SCA 门禁。批准原文、日期和范围已写入 [profile 锁](../../../../services/scanner/luojia_scanner/supply/profiles/profile.lock.json)。规则内容保持原样，SHA-256 为 `a3f9f477a0bae61ac8d59fbdc97a963fa4abb0551a526b2deb432edb77380709`；包含批准记录的 profile 摘要为 `97c3dcf5c2d0b1c8a959e5d265148f7aa919f366494d611d4abe9dcba9d2062d`。实际扫描与联调源码为 `4697f952d221eadcd1d8e69b162cf107a43abfe8`。

| 本次验证 | 实测结论 | 证据 |
| --- | --- | --- |
| 原候选精确重扫 | SAST、SCA、恶意包均 `pass`、覆盖 `complete`；两次隔离作业成功且清理确认 | [原报告](profile-approved-exact-rescan.json) |
| C04/C08 同一真实临时 PR | CI、D08、SAST、SCA 四份独立任务与容器报告均 `pass` 并进入 C08 门禁账本 | [完整报告](native-approved-profile.json) · [C04 摘要](../T-C04/c08-approved-profile.json) |
| 数据库与 worker | 独立低权限 PostgreSQL 角色，迁移重复执行通过；真实 mTLS；无证书、未登记证书及四份旧 fence 均被拒绝 | 同上完整报告 |
| 最终引用与 PR 回读 | 目标只读挂载、普通写入拒绝；许可消费后准确回读 `closed/merged` 与目标提交，重放拒绝；容器和网络清理确认 | 同上完整报告 |
| 本地回归 | C08 67 项、C04 75 项、scanner 124 项通过 | [C08](profile-approved-c08.txt) · [C04](profile-approved-c04.txt) · [scanner](profile-approved-scanner.txt) |

原候选 head 为 `c8e712098c6bf311257917cf561bb35844ade440`，base 为 `e51e03d385dd2bbf469485a1ab1e6d9c07543da2`。重扫逐一核对上一轮保留包的 instance/repo/PR/head/base/tree、输入摘要 `28f54a729d10e12ce42d8ea5b88817632b832a3f856d806709679160aa4c0c05` 和两份官方情报摘要，未生成替代候选或刷新时间戳。[批准前原件](native-before-profile-approval.json) 保留当时的 `unknown`。原临时 Gitea 已销毁，因此没有复用其旧 C04 任务、审批或许可。

随后另建一次性 Gitea PR #1，四类实际作业共同绑定新候选 `c43b58e5bbeb50de621d6e41741d509d2eb9f8b1`，在同一 PostgreSQL 账本完成报告与许可流程。C04 的 SAST/SCA 报告和 C08 接纳结果均已更新为 `pass`。该临时账号审批属于功能测试；OAuth 登录、独立人工验收和现役 B08 全写入口验证仍为 `NOT_RUN`/pending，PR #35 保持 Draft。

D05 原始报告的总 `verdict` 继续包含独立 D08 secret 检查的缺口，因此为 `unknown`；其 `d05_verdict` 及三项自身检查已为 `pass`。首次新增汇总脚本误将该总字段当作 D05 判定而退出 1，[失败原件](profile-approved-first-rescan-failure.json) 已保留。修复脚本按 D05 自身结论验证，新增回归同时确认它不能替代 D08；重新运行全部两次扫描通过。

完整执行命令、退出码、源码逐文件摘要、新旧原件 SHA-256 见[校验摘要](profile-approved-index.json)。服务器使用 Workbench、新建 `/tmp/luojia-c08-native-*` 源码副本和临时 Python 3.12 环境，按 `requirements-real.lock` 安装校验过的依赖。实际入口为 `verify_profile_rescan.py --assignment ... --previous-report ... --official-pins ... --report ...` 和 `verify_native_candidate.py --allow-disposable-write --official ... --official-pins ... --report ...`。未修改长期部署。

## 2026-11-18 PR #33 静态审查

审查起点为 `646469cb2c6c1cca878f30efaa6d72384a2ceedd`，修改后的源码为 `36461ae3f641c207f4083cc986d43243b42c5735`。沿 API、浏览器表单、证据入库、误报例外和本地 Git 引用事务核对了实际调用路径。

| 问题 | 修改 |
| --- | --- |
| 只比较候选内版本号，旧页面上的审批和其他动作可能落到新候选 | 所有写请求携带 GET 返回的候选编号，锁定后核对 |
| 误报例外在报告更换后继续生效，可能覆盖已确认的真实密钥和恶意包 | 绑定获批报告的摘要，评估时单独阻断不可豁免风险 |
| 证据入口接受自填的来源标签，评估时未校验记录属于当前检查种类 | 只让合成组件结果进入测试门禁，真实原生观测保持独立存储，并检查报告归属 |
| 本地组件将源分支的文件直接作为合并结果，可能丢失目标分支独有的改动 | 要求源分支包含目标提交，在事务准备后核对两条直接引用，拒绝间接引用 |

本轮执行 `git diff --check`、`git diff --cached --check`、Python AST 与 Jinja 模板解析，以及 Markdown 链接、交接 Schema 和历史证据摘要核对。新增回归用例已入库。该轮只做静态检查，后续复测见下一节。上表的历史运行结果仍绑定原被测提交。

## 接续实现与复测

实际被测源码为 `d05e333982b0e9263b4ba97f9ee73ab16c5dc8d5`。C08 从 C04 对账四类检查与同一候选，报告过期、换任务、worker 撤权和 PR 状态变化均阻断。GitHub Codex 提出的旧候选审批及不可豁免风险两项均有回归验证。

| 验证范围 | 结果 |
| --- | --- |
| C08 单元与组合 | 57 项 PASS。新增组合覆盖真实 C04 服务账本和本地签名 Git，Gitea 与 daemon 输入在这组测试使用固定替身。[日志](c08-followup.txt) |
| C04/C03 回归 | 75 项 C04 组合及 44 项 C03 PASS。[C04 日志](c04-followup.txt) · [C03 日志](c03-followup.txt) |
| Git 引用组件 | 12 项实际本地 Git/SSH 签名 PASS。[源码绑定结果](git-component-followup.json) |
| Gitea 原生记录 | 使用仓库锁定的 28.3.0 镜像启动临时容器。实际写入固定签名提交、调用官方 `manually-merged` 并以只读令牌读回精确合并提交和目标分支。临时容器已删除。[原结果](gitea-metadata.json) |
| PostgreSQL | 同一候选四类报告组合在锁定 PostgreSQL 容器通过。用无提升权限的独立 integration 角色重复执行两次 `init-c08-db`。临时容器已删除。[日志](postgres-followup.txt) |
| 完整平台合并 | 同一候选的真实 CI、扫描及独占写者联调 `NOT_RUN`。正式独立验收评审 pending。[B、C、D 接续说明](../../../contracts/c08-platform-integration-plan.md) |

本轮使用 Python 3.12、依赖锁文件和临时环境。命令沿用下节，将 `PYTHONPATH` 的项目路径保留，另执行 `verify_gitea_metadata.py --allow-disposable-write --report <新路径>`。PostgreSQL 复验将 `AssignedEvidenceTests.test_four_assigned_checks_cover_one_candidate_without_enabling_platform_merge` 的测试应用数据库切换到一次性 PostgreSQL 实例，并调用迁移命令。首次 Gitea 夹具在仓库元数据准备完成前请求建 PR，返回 404，等待就绪后复跑通过。首次 PostgreSQL 夹具角色命名未满足 C03 约定，经正常配置独立角色后通过。

## 私有派发与执行状态复验

变更见 [Draft PR #35](https://github.com/herspacefly/LuoJiaKaiYuan/pull/35)。被测源码 `6f004c613efeb4d9a95114a9f444ff3e0c55d773`。C08 通过私有派发入口将任务及绑定一起提交。普通 C04 分支任务沿用原行为。C08 任务只有固定 worker 可以领取，领取及后续租约操作回读当前 Gitea PR。若最终校验通过后写入结果无法确认，本地执行状态记录为 `unknown`，已烧毁的许可不可重用。

- 62 项 C08 测试，包含私有派发、绑定 worker、写入结果待对账与本地 Git 事务，通过。[日志](dispatch-c08.txt)
- 75 项 C04 组合回归，通过。[日志](dispatch-c04.txt)
- 锁定 PostgreSQL 镜像下，独立服务角色的四类报告组合通过，数据库容器已清除。[日志](dispatch-postgres.txt)
- 锁定镜像的临时 Gitea 实例中，C04 实际派发、领取和登记了同一个真实 PR 的四类固定测试报告。Git 提交及官方合并记录写入、回读通过，临时实例已删除。daemon 与扫描/CI 报告仍使用固定替身，受保护分支受控唯一写入及真实四类报告联调均为 `NOT_RUN`。[记录](dispatch-gitea.json)

复跑沿用下节的 C08、C04 测试命令，以及 `verify_gitea_metadata.py --allow-disposable-write --report <新文件>`。后续 A07 退出评审、D09 专项回归和 D10 依赖更新仍按各自任务卡推进。C08 的同候选真实扫描/CI、最终写入及验收仍属于 C08 本轮。

## Gitea 只读仓库与 C08 写入验证

被测源码 `50e429b6c25ecb973a03f55daca7954e712b8036`。固定仓库和 PR 创建后，以同一仓库目录只读挂载重建临时 Gitea。检查实际容器的挂载状态，由 C08 消费一次性许可并对 Gitea 正在读取的同一 Git 仓库执行引用事务。签名提交写入、Gitea 官方合并记录、准确的目标提交回读、许可再次使用拒绝和容器删除均通过。审批及 C04 报告在此组使用固定输入。现役 B08 实例的写者控制和同一候选的实际 CI/扫描保持 `NOT_RUN`。[原始记录](writer-gitea.json)

C08 派发的 B05 报告须匹配签名候选提交、固定工作流、作业和已清理容器。D08 须覆盖源提交、目标提交和签名候选的全部可达历史。普通 C04 任务继续保留原有证据等级。测试使用受控的原生报告形状，实际 B05/D08 同一候选运行未做。D05 现有运行器固定使用合成情报，配置状态为 `FIXED_DEMO_NO_GATE_PERMIT`，当前 D05 结果继续拒绝正式放行。

本轮 64 项 C08 和 75 项 C04 回归均通过。[C08 日志](writer-c08.txt) · [C04 日志](writer-c04.txt)

## 指定候选的 D05 实际官方情报作业

源码 `9269b831f8f223fa6f01fa916c8798c0682bb117`，真实报告生成于 `2026-11-18T04:16:49.430697+00:00`。使用 Workbench 在独立源码导出下执行 `demo/prepare.py --assignment`、`demo/run.py prepare` 与 `demo/controller.py run --case c08-assigned`。项目服务器专用 B04 运行时使用锁定工具和规则运行 Semgrep 及依赖扫描，候选文件来自本地真实 Git 树。官方 OSV/OpenSSF 的四项预审公开坐标刷新和精确匹配通过，作业输入摘要与两份快照摘要和原报告一致。扫描、清理、SAST/SCA/恶意包覆盖均通过。该次运行时规则锁未经门禁批准，历史结论为 `unknown`。本例使用本地 Git 候选和夹具 PR 编号，真实 Gitea PR 绑定及全链路合并均为 `NOT_RUN`。[原报告](d05-official-runtime.json) · [校验摘要](d05-official-runtime-index.json)

## 同一真实 Gitea PR 的 CI、D08 与 D05 扫描

源码 `c015e05ab36f60f93378bb4ed7cabf259b4fb18d`。使用 Workbench 在项目服务器的独立临时源码副本运行 `verify_native_candidate.py`。Gitea 实际创建 PR #1，原生 Actions 事件启动官方 Runner，执行的提交与 D08 和 D05 读取的签名候选相同。CI 判定 `pass`。D08 使用锁定的 Gitleaks 8.30.1 扫描源端和目标端的完整可达历史，判定 `pass`。D05 使用实际 OSV/OpenSSF 快照，SAST、漏洞和恶意包扫描覆盖均为 `complete`。该次规则锁尚未获准用于门禁，历史 D05 授权结论为 `unknown`。三项作业的隔离环境及临时 Gitea 容器和网络均已清理。本次最终合并为 `NOT_RUN`。[带原报告摘要的记录](native-same-pr-ci-scanners.json)

## 受保护目标与审批接口联调

源码 `63f4f244ce29c35009483907c39ffefe1e35055e`。原生 Gitea 回读确认 `main` 已启用保护和签名要求，禁止直接推送。同一个 PR 的签名候选通过 CI 和 D08，D05 完成全量扫描并保留门禁结论 `unknown`。独立于作者的临时账号通过 C08 审批接口登记并回读批准。该接口实际查验 Gitea 账号和仓库读取权限。联调脚本以临时只读凭据建立测试会话，人工评审与 OAuth 登录未执行。请求签发许可返回 `GATE_CLOSED`，许可数为零。分支更新及合并记录回读仍待同一候选验证。[带原报告摘要的记录](native-protected-pr.json)

## 同候选的四类 C04 任务与 C08 入账

源码 `a967d547c93ff839c5f47a30e11c16cd275e4cc5`。真实 Gitea PR 的 CI、密钥扫描、SAST 和 SCA 各自使用一份 C04 任务和一个独立容器。C04 在容器启动及销毁时核验真实作业身份，记录执行及清理证明。CI 和 D08 作为门禁证据入账。D05 两份官方情报扫描完成后进入同一候选的观测账本，演示规则仍得到 `unknown`，两份报告的门禁接纳均返回 `CHECK_INCOMPLETE`。C08 实际回查临时评审账号的仓库权限，并拒绝许可请求。合并与独立人工评审均为 `NOT_RUN`。本次 C04 台账使用 SQLite 和进程内 worker 调用，未测试 PostgreSQL、mTLS 通道或 OAuth 登录。[证据摘要](native-assigned-reports.json)

## 一次性许可与 Gitea 回读

源码 `3579bc88847231d77d0bb3c3c12d3ac7d317d3d8`。本地锁定镜像运行两组临时 Gitea。两组都验证了目标分支受保护、Gitea 仓库存储只读，以及 C08 使用一次性许可写入签名提交。正常组通过专用凭据写合并记录，回读确认 PR 已关闭且目标与合并提交一致，许可状态为 `consumed`。另一组在 Git 写入后保留开放的 PR，C08 把请求记为 `unknown`，许可保持 `burned`。两组均拒绝重复使用许可并清理容器。本组使用固定测试报告与审批。[原始记录](permit-gitea-readback.json)

源码 `5d6e538b60e6ea4cac4bad88bb42eda1efbe860e`。项目服务器上同候选的四类实际作业结束后，脚本移除可写的 Gitea 容器，按只读方式重新挂载原仓库，回读确认同一 PR 仍开放且源与目标提交未变。重新核对正式登记的 D05 情报摘要，临时评审账号继续拥有读取权限。门禁拒绝签发许可，仓库未发生合并，临时容器和网络均已清理。复跑 `verify_native_candidate.py` 时，通过 `--official` 提供快照目录，并用 `--official-pins` 提供预先登记的 `snapshot_pins`。[同候选实测摘要](native-sealed-repository.json)

源码 `3c5ff12ae4aa30bea09b6dd338e2ac4c9f6b586a`。同一候选的四份真实作业入账后，在只读仓库接通最终写入适配器。控制器重新验证候选的签名、父提交和树。签发仍返回 `GATE_CLOSED`，原因只有 D05 的两项报告缺少合格门禁结论。实际撤销临时评审账号的 Gitea 仓库权限后，旧会话读取候选返回 404，C08 将原批准判为无效，独立的报告读取凭据仍可用。没有签发许可或更新分支。本次审批仍是临时账号的功能测试。[同候选实测摘要](native-writer-and-review-revocation.json)

源码 `0ac332d66db298f66b5d383cb869a6b5d2ced6d1`。项目服务器上完成真实四类报告后，临时 Gitea 的管理员和非管理员写协作者都无法通过 Contents API 修改只读仓库。源和目标 SHA 保持一致，许可仍被拒绝。另在固定报告的临时仓库里，非管理员写协作者凭据完成合并记录登记，C08 回读准确的提交。独立远端验收仍待完成。[权限与回读记录](native-marker-isolation.json)

## 运行命令

本地用已锁定 C03/C04 环境 `services/integration/.local/c03-venv/bin/python`；以下 Python 命令统一设置：

```bash
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=services/integration/c08/tests:services/integration/c08:services/integration/c04:services/integration/c03:services/integration
python -m unittest discover -s services/integration/c08/tests -v
python services/integration/c08/tests/run_c04_composition.py
python -m unittest discover -s services/integration/c03/tests -v
python services/integration/c08/verify_component.py --report /tmp/c08-component-2b5dbce.json
python -m pip install --require-hashes -r services/integration/c08/requirements-check.lock
python services/integration/c08/check_delivery.py
```

真实调用使用 Workbench、服务器本次独立 root 导出 `/tmp/luojia-c04-workers-c08-9a48a7f` 和独立 `.venv`，执行前逐次从本地 bundle fast-forward 到被测 SHA；不是在长期平台运行上传代码。固定样例和控制器均来自已入库受审 B05/D04/D05/D08；只创建一次性测试库、账号、OAuth 凭据、作业和状态。用项目 Python 3.12 创建环境，`pip install --require-hashes -r services/integration/c08/requirements-real.lock` 成功；没有安装宿主 Semgrep 或开放任意 workflow。

```bash
.venv/bin/python services/integration/c08/verify_upstream.py --mode d05 --allow-disposable-write --report /tmp/luojia-c08-d05-r1.json
.venv/bin/python services/integration/c08/verify_upstream.py --mode b05-d08 --owned-b05-export --allow-disposable-write --report /tmp/luojia-c08-b05-d08-r2.json
```

B05 第二次调用的 Workbench 流退出 5（connection closed）；服务端固定任务实际完成。随后只读核对无执行进程、成功日志、源树无差异与完整 PASS 报告后导出，没有把传输失败改记为远端调用退出 0。

## 失败、适配与清理

初次 B05/D08 在执行前来源校验失败，实际作业数 0，保留[失败原件](b05-old-deployment-failure.json)与[旧部署摘要](b05-old-source-parity.json)。D04 最新受审导出四个 B05 文件匹配当前源码，但 lifecycle 仍为 B06 合入前版本，见[只读核对](d04-source-parity.json)。本次采用**本任务的当前干净导出**执行所有 B05 代码，固定 Runner 6.0.0 二进制校验 `62ecab223535968ba3fa46cf32f8f50279f0664ba14c6d3848c2f02210f9828e`，工具/源文件/镜像锁照常核验。未替换 `/opt/luojia` 下长期部署文件，也未绕过来源检查。

初次外层采集又遇 Git 路径转义导致 FileNotFoundError，未生成外层汇总；内层失败原件有效。后改用 NUL 文件清单并逐份 checkpoint，后续真实报告保留完整源摘要。D05 使用既有 `/opt/luojia/d05-f4ea092`，D08 使用既有 `/opt/luojia/d08-18051ca`，专用 B04 daemon 只由原控制器对本次作业管理；未恢复/清理外来作业。

原报告确认临时栈/数据库/容器/网络/配置清理与原容器保留；[独立后查](postflight.json)记录本次测试无作业残留和现役平台健康。[清理回执](cleanup.json)确认临时导出/依赖/传输文件已在证据核验与推送后移除，清理前报告字节摘要与入库原件一致；未动长期测试部署和其它成员分支。

## SC-18–27 本轮覆盖

SC-18/19/20 的失败/缺失状态、普通同名状态、旧绑定、伪来源；SC-21 竞态/重放；SC-22 作者/别名自批、关键双角色与陈旧/撤权审批；SC-23 未解决事项继承和角色拒绝；SC-26 覆盖/情报/清理与高危阻断；SC-27 精确有限例外：均有服务内反例，属于合成测试层。SC-21/25 的 ref 锁、old ref/tree/parent/签名另有真实本地 Git 分项。

真实上游验证的是来源/报告/容器/执行/清理以及 C08 不误放行。**SC-18–27 的完整原生最终合并场景均未据此放行**；SC-24 全写者/管理员旁路、SC-25 原生 PR 合并/删除保护等仍 NOT_RUN。不存在通过 UI 置灰、假报告或 permit 白名单完成验收。非作者需要审查具体方案及本任务 SHA，不需重新补交已经存在的 B/D 交接。
