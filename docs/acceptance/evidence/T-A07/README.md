# T-A07：M3 单服务器受限演示退出评审

2026-11-19（Asia/Shanghai），A 角色 AI 协助张宇翔。本轮只判断单服务器、固定受审无害仓库/提交/工作流的安全闭环。**结论：单服务器受限演示阶段通过，T-A07 Done，阻塞无。** 本轮必需技术实测及[非作者最终审查](final-review.md)已实际满足；P1 不启动。

## 源码、前置与权限

开工基线 `feaad04bc9fd19b14686b9600a55e15b31041886`；唯一任务分支 `codex/T-A07-herspacefly-m3-exit`。工作区原本干净，原 T-A08 分支保留。origin 双向目标、远端默认分支及无既有 T-A07 PR 已现场核实。[原 PR #40](https://github.com/herspacefly/LuoJiaKaiYuan/pull/40)已于2026-11-20核实合并至默认分支（merge `9d7af1b`）；[发布回读记录](publication.json)与限定技术验收分开。[23 项直接/传递交接](dependencies.json)逐项保留声明、SHA、评审及未运行计数；[8 个关键前序 PR](prerequisite-prs.json)现场确认为已合并且 merge SHA 均在本基线中。squash 后原作者 SHA 不必是祖先，不能用这一点抹掉原始字节证据。

前序 Done 仅用于其各自受限范围。本轮另外核对实际源码：原 C08 final 的 99 项广义引用中，正式接收验证器和它的测试随后补了启动预检；它们不在 C08 staging/native 的实际导入链。其余门禁、生产者及写控制代码字节未变，305 项原件保留其实际 SHA。D04、B08 的后续回归/验证器修改已按当前源另验。[源码等价说明](source-equivalence.json)与服务器导出 [source-manifest](baseline/source-manifest.json)分开记录提交和字节，不把历史 PASS 冒充本次执行。

负责人对跨模块必要修复及独立 AI 审查的当前授权见 [authorization.md](authorization.md)。没有冒签人类、没有对现役平台开放写入口或生产合并适配器。

受审代码及实际运行提交另存于 [Git bundle](task-source.bundle)，[恢复说明与摘要](task-source.json)登记必需公共基线和三个实际源码提交；已执行 `git bundle verify`，不依赖后续任务分支是否保留。收尾按[精确清理计划](cleanup-plan.json)删除本任务 15 项服务器临时副本/传输文件，先比对 23 份已导出报告摘要；[实际回执](cleanup-server.json)确认原平台健康、HTTPS 200、执行池为空。随后[核对并删除三个清理器临时文件](cleanup-executor.json)。共享运行时、镜像缓存、原平台及正式回滚字节均保留。

## 本轮命令与实际结果

依赖使用 CPython 3.12，现有 `requirements-real.lock` / `requirements-check.lock` 按哈希安装；系统没有 ensurepip/pip，使用已有 uv 创建被忽略的本地检查环境。没有新增运行时依赖或数据库迁移。

| 检查层次 | 命令/对象 | 实际材料和限制 |
| --- | --- | --- |
| 可信本地检查 | `python -m unittest discover`，Runner、D04、C08、C04、scanner、B08 | [命令与退出码](local-checks.json)；Runner 288、C08 71、C04 75、scanner 124；B08 35 项中 12 个 root 条件用例跳过，不能称 35 项全部执行 |
| 缺陷复现与修复 | D04 原 115 项/14 errors，最小补丁在隔离副本 115 PASS；应用必要配套后 119 PASS | [原失败](isolation.txt)、[补丁原件](d04-fixture-compatibility.patch)、[隔离补丁验证](d04-proposed-patch-check.txt)、[当前 119 项复验](isolation-fixed.txt)；具体根因与授权见[发现](findings.md) |
| 审计器检查 | `python -m unittest discover -s docs/acceptance/evidence/T-A07 -p 'test_*.py' -v` | [初轮 11 项](audit-tests.txt)、[最终 14 项及六类坏报告反例 PASS](audit-tests-final.txt)；只检查材料完整性，始终 `stage_decision=NOT_EVALUATED`，不自动签验收或平台许可 |
| 官方情报 | 固定 OSV / OpenSSF HTTPS，四个既定公开坐标 | [新鲜检查](intelligence.json)、[原始来源和许可](intelligence-provenance.json)、[预登记摘要](baseline/snapshot-pins.json)；只取 JSON，不下载包、不外发私有包名/代码；48h 边界拒绝 |
| B04 基础实测 | 专用 daemon 固定五场景 suite | [本轮原始结果](baseline/b04.json)、[执行命令/退出码](baseline/execution.json)；平台保持、一次性执行/清理分开，不替代 D04 完整矩阵 |
| C08 真实同候选链路 | `verify_platform_control.py --case confirmed` 与 `--case unknown`，每组独立创建真实 Gitea PR、四类容器报告、PG/mTLS 与最终引用回读 | [正向 152 项](baseline/confirmed.json)、[未知 153 项](baseline/unknown.json)、[正式语义汇总 305 PASS](baseline/semantic-validation.json)；两组 fixture/staging 清理确认，签名候选与 PR/target SHA 精确一致；unknown 销毁许可且拒绝重放 |
| 当前 D04 全矩阵 | 干净 `/tmp/luojia-d04-*` 副本、当前解释器、专用运行时受控重启后完整 suite | [首轮 FAIL 原件](history/d04-r1/d04.json)、[首轮执行](history/d04-r1/followup.json)保留；最终 [当前源七主场景/四准入反例/三生命周期故障及 Runner 恢复](final/d04.json)、[正式 D04 材料技术核验 PASS](final/d04-semantic-validation.json)、[当前配置/身份](final/environment-after.json)；A07 适配不继承 D04 的验收授权 |
| 当前 D08/B08/D05 | 固定密钥历史、接收正反例、SAST/SCA/恶意包及路径样例 | [D08 74 次](final/d08.json)、[B08 80 PASS 与 4 条观测](final/b08.json)、[服务器 root 37 项无跳过](final/b08-root-unit.txt)、[D05 28 个实际 Semgrep/依赖正反例](final/d05.json)均符合预期（11 block / 17 unknown，均不作为合并通过）；D05 样例情报为明确替身，原生 clean 门禁另用官方精确投影 |

所有服务内测试使用可信合成输入或明确替身，不能当真实 Gitea/扫描器/CI 通过。[第一轮执行器](run_remote.py)、[后续执行器](run_followup.py)、[路径修复后执行器](run_followup_r2.py)保留确切对象、锁、预算和命令；私有原始日志/临时凭据不入库。原 unittest 失败日志的三个行尾空格仅在可读视图裁去，字节原件保存在 [gzip](history/isolation-original.txt.gz)，转换和原摘要见[记录](history/isolation-original.json)。

## P0 对照与判定

本轮必须核对接收、secret、SAST、SCA、独立恶意包、可信合并、持久任务、CI、隔离与 AC-CORE 合并/状态门禁。C08 的假状态、缺失/过期/未知结果、旧 SHA/策略、撤权、并发/重放与写入口均按正式检查器对原报告复核；本地事项/例外为协议层，原生非 clean 报告继续拒绝。源码/摘要/命令退出 0 本身不构成阶段通过。

本轮 [领域原始报告语义核验](semantic-validation.json)已通过，执行源 `114b728276245b4cba467312970f8493636a44df`；随后只修正离线材料检查器的跨任务授权范围。新的 [B04 五场景](final/b04.json)、[受控重启](final/restart.json)、[全局锁内单文件源码同步](final/runtime-sync.json)、[HTTPS/网络/源码/零残留后查](final/postflight.json)均有实际记录。后查确认现役文件 root 拥有且非组/全局可写，不泛称所有旧权限位都原样保留。[本任务非作者最终审查](final-review.md)已实际批准候选0434896及随后仅纠正描述的改动；不沿用前序授权代签。完整 M4 的 C06/D09/D07/发布和生产、任意未知代码、跨版本路线、恶意逃逸实验均不在本任务结论中；没有把这些范围外事项加成本轮阻塞。

本轮 P1 选择：暂不启动 `T-C05`、`T-D06`、`T-D10`。A07 完成也不自动选择增强；后续负责人按实际 P0 收敛与工时另选，模型外发仍需明确供应商/预算/发送范围。

[P0/SC 对照](p0-matrix.md)保留原信号；[最终执行命令及退出码](final/execution.json)、[可复跑语义检查器](verify_results.py)和[显式 P0 材料映射](audit.json)分层供证，均不签发平台许可。

三份交接见 [PROGRESS](../../../planning/ai-handoffs/T-A07/PROGRESS.md)、[BLOCKED](../../../planning/ai-handoffs/T-A07/BLOCKED.md)、[handoff.json](../../../planning/ai-handoffs/T-A07/handoff.json)。
