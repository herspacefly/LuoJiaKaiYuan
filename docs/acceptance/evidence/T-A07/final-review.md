# T-A07 最终非作者 AI 审查

评审者：`/root/a07_final_review`，为负责人明确要求的独立 AI 评审代理。与实现作者 `/root`、前一分项评审 `/root/a07_review` 分别记录；没有冒签人类意见或 GitHub APPROVE。日期：2026-11-19（Asia/Shanghai）。

**整体决定：APPROVED，仅限“单服务器受限演示阶段通过”。** 本评审者已实际核对候选 `043489678fcf9b05146f86a06324f5120829a3f5` 的源码、原始报告、来源对应、P0 对照及三份候选交接，并检查随后三个仅纠正描述的改动和原 lifecycle 字节备份。本轮必需真实正反例及独立审查条件满足，未发现剩余本任务阻断。作者可据本决定将 T-A07 明示范围结项；不扩大为生产、任意未知代码执行、完整 AC 条目或整个产品验收。

## 新增源码与边界审查

实际运行源码为 `114b728276245b4cba467312970f8493636a44df`，后续针对本次发现的离线材料检查器修复提交为 `c150fc71f0089a40aa92a22b210aba1b7f7e961b`，最终证据候选为 `043489678fcf9b05146f86a06324f5120829a3f5`。离线修复没有改变真实作业或正式接收/门禁执行组件。

- B08 的 `validate_d08_root` 在启动 fixture 前核对仓库根下的受控 controller、activation 和 manifest 原始字节与固定 pins。错误扫描子目录、旧 source/activation、错误 manifest 均拒绝。原 admission 服务和扫描器仍在使用时重验来源与绑定；没有放松大小、对象、时限、规则或 job 权限。CLI 说明明确要求仓库根，修复的是 A07 封装器多拼 `infra/scanner` 的参数错误，不借此修改正式 hook。
- D04 的显式 `runner_root` 只为材料比较指定已实际采集的当前私有导出；旧默认 root 保留，源摘要、时效、矩阵、网络、清理与权限断言仍在。任务字段仅接受 `T-D04` 或 `T-A07`，不能把别的任务材料当作本任务。
- 对 `complete_replay.py` 的同步及调用链进行了只读审查。新执行使用干净、root 私有的当前 Git 副本；D08 缓存仅在全部 manifest 源文件与当前字节相同后复用，并分别记录扫描器原执行 SHA 和当前验证器 SHA。B08 正确传递仓库根。专用 B04 仅在全局 controller lock 内、执行池为空、目标普通文件与精确旧摘要相符时，原子同步已合入的 lifecycle 文件；旧字节备份保留，没有修改 daemon/网络配置或开放平台写入。最终需以实际 uid/gid/mode、摘要、原平台健康及新 B04/D04 报告确认结果，不能仅凭脚本意图声称成功。

## 本次实际发现及修复复核

**已修复：D04 历史授权可被新的 A07 材料适配误用。** 评审者用现有合成样例，将 handoff 改为 `T-A07`，传入 `task_id='T-A07'`，仍给旧 D04 的 `owner_delegated` 范围和授权路径。原实现实际返回 `result=PASS`、`technical_ready=true`、`acceptance_ready=true` 和 `owner_delegated_scoped_closeout`，没有错误。这是可信本地拒绝样例，不是实际人类批准或平台报告。

作者修复后，human/delegated 验收逻辑明确只属于 `T-D04`；A07 适配只输出技术材料比较，本工具不给 A07 签验收。评审者独立重放相同数据并令 A07 handoff 自身 `acceptance_ready=true`：技术材料 PASS，工具 `acceptance_ready=false`、`acceptance_basis=PENDING`，不再要求伪造 D04 批准，也不继承旧授权。新增反例通过，D04 原默认批准正例保留。T-A07 最终决定仍须由本任务的实际非作者审查形成。

## 独立实际验证

| 命令/对象 | 结果 | 原始日志 |
| --- | --- | --- |
| `.local/T-A07/py312/bin/python -m unittest discover -s infra/platform -p test_b08_receive.py -v` | 37 项总计，25 执行通过、12 个 root 条件跳过 | 本次本机 `/tmp/a07-final-review-b08-unit.txt` |
| 同一检查环境的 `test_evidence.py`（修复前） | 24 项通过，但新增跨任务合成复现能错误取得 A07 验收 | `/tmp/a07-final-review-evidence-unit.txt`、`/tmp/a07-final-review-cross-task.json` |
| `test_evidence.py`（修复后）及相同跨任务重放 | 25 项通过；A07 工具验收 false、默认 D04 行为保留 | `/tmp/a07-final-review-evidence-fixed.txt`、`/tmp/a07-final-review-cross-task-fixed.json` |

这些是可信文件/协议替身检查，没有连接或操作服务器，没有把它们当作真实 CI/扫描/接收通过。

## Baseline 与官方元数据的本轮独立重核

本评审者实际读取 [baseline 原始两组报告](baseline/confirmed.json)和 [unknown](baseline/unknown.json)，使用正式 `verify_platform_control.summarize` 在本地重新计算：与 [已存汇总](baseline/semantic-validation.json) 完全一致，共 305 项，范围 `fixed-candidate-staging-only`，实际执行源码为 `feaad04bc9fd19b14686b9600a55e15b31041886`。每组四种原生报告有四个独立容器，候选/repo/PR/head/base/tree 绑定、完整覆盖和清理均通过。confirmed 的 PR/target/候选 SHA 精确一致；unknown 的许可 burned 且拒绝重放，没有冒称已确认 merged；fixture、gateway、client network 和独立数据库清理均为成功。

本评审者还将 [官方 provenance](intelligence-provenance.json) 中的两份快照写入本机临时目录，独立重放 `verify_intelligence.verify`：PASS，四个公开坐标，48h 边界拒绝，两份 pin 与已登记值相同。该操作没有联网查询或下载/执行包。原始重算结果在本机 `/tmp/a07-final-review-native-summary.json`、`/tmp/a07-final-review-official.json`。

源码边界另行核对：C08 staging/native 链路实际导入 `b08_hooks`，没有导入新增预检的 `verify_b08_receive`。当前 `infra/` / `services/` 相对执行基线仅有 B08 验证器及其单元测试变化，门禁服务/worker/正式 hook/profile 没有改变。99 项旧清单中的 B08 验证器文件已经变化，最终来源说明必须明确这一区别；不能继续把整个 99 项清单称为与当前字节完全相同。新验证器实际正反例仍需本轮完整 B08 原件证明。

## 最终原始证据与独立核验

评审者没有连接服务器或代跑动态场景，而是逐原件核对正文、SHA、候选/任务与清理，并使用当前正式领域校验器在本机完整临时副本重算。结果与 [semantic-validation.json](semantic-validation.json) 完全一致；没有让该工具自行产生任务验收或平台许可。该汇总的独立原件为本机 `/tmp/a07-final-review-full-semantic.json`。

| 分项 | 实际核对及结论 |
| --- | --- |
| 当前源码与 B04 | [全局锁内同步](final/runtime-sync.json)只更新精确旧摘要对应的 lifecycle 文件；[新五场景](final/b04.json)、[新重启和孤儿回收](final/restart.json)、[前](final/environment-before.json)/[后](final/environment-after.json)源码和两套 daemon/containerd 身份满足正式 D04 校验。原字节 [gzip 备份](final/lifecycle-before.py.gz)解压 SHA-256 为 `1d8276c07b29ab93bf99b769a564678aeb743d9569d33d1abc00a9989268fc42`，仍可恢复。 |
| 完整 D04 | [原始七主场景](final/d04.json)具有七个不同环境：成功、故意失败、超时、两种取消、清理失败和 PR 成功按预期分别 pass/deny；四项准入反例、三种生命周期故障及 Runner 退出/新身份恢复覆盖完整。清理失败场景保留 failed/deny，暂停并恢复，不将其伪造成 clean；最终 fixture 无残留、执行池空、平台保持健康。报告绑定精确新重启证明与四类实际 TCP 拒绝，原生 Token 写 status/refs 的限制保留为 false，job 无该 Token。 |
| D08 | [74 次执行](final/d08.json)使用 74 个不同环境；72 个真实工具/故障报告、一次真实超时和一次取消，全部容器清理成功。干净、命中、规则更新、历史/tag/跨 ref、工具/覆盖故障分别 pass/block/unknown/deny，不能全部称策略 pass。旧/错绑定/不可信/过期报告拒绝标明是实际报告副本的消费者反例；额外真实清理失败暂停、拒绝新作业及孤儿回收原件存在。实际执行 SHA 为 `984350b65f8ad968462025eb996284e2ca93b434`。 |
| B08 | [本轮当前验证器真实结果](final/b08.json)为 80 项 PASS 判定、4 条独立观测，cleanup PASS。HTTP/SSH 固定干净正例、历史密钥/ignore/跨 ref/多 ref 整批拒绝、100 MiB 大小关、对象/ref、REST/Web 及普通/管理员未覆盖入口关闭、hook 漏装/重同步/维护/仓库冷恢复均有实际返回和 refs 证据。=100 MiB 只证明大小关通过，后续固定样例绑定仍拒绝，不冒称整次接收通过。六个实际运行文件摘要与当前字节一致；[root 37 项检查](final/b08-root-unit.txt)没有跳过。 |
| 扫描来源与策略 | [D08 复用绑定](final/scanner-binding.json)的 39 项源码、D05 manifest 的 45 项源码及 318 项当前导出绑定，均与本次工作区逐字节相符。B08 的 [本次策略](final/b08-policy.json)与提交策略仅 d08 pins 不同，大小/对象/时间阈值、允许案例、规则 profile、入口列表和报告要求没有放宽；实际扫描器 SHA/manifest/image 如实独立记录。 |
| D05 与供应链 | [28 个真实容器样例](final/d05.json)具有 28 个独立环境，全部执行 succeeded/cleanup clean；逐报告调用正式 `validate_native` 与 [固定 manifest](final/d05-manifest.json)的预期比较通过，SAST 为实际 Semgrep，SCA 和恶意包信号分列。28 个 fixture 的 profile_approved=false、情报为明确替身，11 block/17 unknown 均不作为合并通过；不支持语言、清单/来源缺口、范围版本/路径等保持覆盖缺口。真正 approved clean 门禁的官方精确投影与四原生报告另在 baseline 两组验证，未混用。 |
| 最终后查 | [postflight](final/postflight.json)为 Workbench 实际只读结果：HTTPS CA 验证 200、原三平台容器 ID/健康保持、宿主网络差异 0、执行池与 B08 fixture 无残留、未暂停。现役 lifecycle 是 root:root、0644，非组/全局可写，摘要 `d2301c5d41c517856e601c972e6ac3bcbaf3a002b8457b9d3c17d8d80c70f8e5`；没有以意图代替实际权限检查。 |

评审者还独立执行：`PYTHONDONTWRITEBYTECODE=1 .local/T-A07/py312/bin/python -m unittest discover -s tests/integration/ci_isolation -v`，119 项 PASS；同一解释器执行 `-m unittest discover -s docs/acceptance/evidence/T-A07 -p 'test_*.py' -v`，14 项 PASS，含六类原始域报告损坏拒绝；`scripts/check_handoffs.py --self-test`，29 份交接、11 个拒绝样例通过。原始本机日志为 `/tmp/a07-final-review-119.txt`、`/tmp/a07-final-review-final-unit.txt`、`/tmp/a07-final-review-handoffs.txt`。这些仍是本地检查，不冒充另一次服务器执行。

最终 [README](README.md)、[P0/SC 对照](p0-matrix.md)、[显式材料映射](audit.json)、[候选交接](../../../planning/ai-handoffs/T-A07/handoff.json)和里程碑中的技术结果与范围一致。发现的“99 项当前完全相同”旧描述及 D04 117 项旧计数已在本轮纠正；没有删改原失败、将 4 条观测算作额外通过、把 D05 unknown 转成 pass 或继承旧任务授权。

**本任务剩余阻断：无。** P1 `T-C05/T-D06/T-D10` 仍未选择；完整 M4/发布、生产、任意输入、跨版本路线及原生 Token 权限开放均不由本决定解锁或代签。单服务器固定无害演示通过不证明未知代码没有恶意；现役平台仍保持受控维护边界。
