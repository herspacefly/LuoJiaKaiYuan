# T-A07 最终非作者 AI 审查

评审者：`/root/a07_final_review`，为负责人明确要求的独立 AI 评审代理。与实现作者 `/root`、前一分项评审 `/root/a07_review` 分别记录；没有冒签人类意见或 GitHub APPROVE。日期：2026-11-19（Asia/Shanghai）。

**整体决定：pending。** 当前完成源码审查和下列可信本地验证，仍等待本轮最终原始真实报告、完整来源绑定、清理后查及最终三份交接。分项通过不能代替 M3 退出结论。

## 新增源码与边界审查

受审提交为 `114b728276245b4cba467312970f8493636a44df`，以及后续针对本次发现的 `check_delivery.py` / `test_evidence.py` 工作区修复。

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

## 待接收的最终原件

实际逐报告复核将覆盖：B04 字节/配置/重启、完整 D04 故障/身份/清理矩阵、D08 74 次执行及来源、B08 正反例与入口关闭、D05 正反例与独立供应链信号、既有 C08 同候选四报告及 305 项拒绝/回读证据、官方情报来源/新鲜度、精确提交/候选绑定、最终平台健康与零残留。所有失败原件、未覆盖和范围边界须保留。最终证据和文档齐备后，再由本评审者记录限定于单服务器固定受审无害演示的实际决定。
