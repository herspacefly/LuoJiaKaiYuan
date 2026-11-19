# T-A07 已核实问题与接续

## F01：当前组合源码的 D04 测试夹具不兼容（已修复）

基线 `feaad04bc9fd19b14686b9600a55e15b31041886`。`actions_suite.Fixture` 在 C08 提交 `5d6e538` 新增 `repository_read_only`，生产构造函数已经初始化为 false；D04 的 `FixtureCleanupTests.setUp` 使用 `object.__new__` 绕开构造，却没有设置该字段。`checked_container` 读取它时抛出 AttributeError，原有清理拒绝断言尚未执行即出错。

- 真实复现：[isolation.txt](isolation.txt)，115 项/14 errors；属于测试夹具缺陷，没有证据表明正常生产构造函数缺字段。
- 最小修复：[可应用补丁](d04-fixture-compatibility.patch)，只补测试对象状态，保留全部权限/归属/残留断言，不给运行代码增加宽松默认值。
- 独立临时 Git 导出应用该补丁后，原 115 项全部通过：[补丁验证](d04-proposed-patch-check.txt)。该输出只说明提议补丁有效，不改变原工作区检查的 FAIL。
- 负责人随后明确授权自主解决所有 A07 必需阻塞，见 [授权来源](authorization.md)。补丁及源码绑定配套已提交，当前 119 项通过；D04 原检查 FAIL 和隔离提议补丁记录均原样保留。
- 复现命令：`PYTHONDONTWRITEBYTECODE=1 .local/T-A07/py312/bin/python -m unittest discover -s tests/integration/ci_isolation -v`。依赖使用 C08 的既有 real/check 哈希锁。

## F02：D04 交接与原始记录状态不一致（证据问题）

D04 的 `handoff.json` 宣称 done/acceptance_ready=true，checks 中仍含当前部署、完整真实 suite、运行配置与后查等多项 NOT_RUN；README 和原始 JSON 则记为 PASS。原始记录及 PR29 最终审查可以证明其限定历史范围已经接收，但不能自动将未改的交接字段解释为本轮新测。

A07 不改 D04 交接，不改写历史 PASS/NOT_RUN。按实际 SHA、原始摘要和当前复跑分别登记。D04 `source-manifest.json` 的 68 项中，当前有 README、actions_suite.py、lifecycle.py、test_lifecycle.py 四项改变；C08 final 的 99 项运行输入则与当前基线完全一致。两组事实不能混称“所有当前 D04 字节已实测”。

## F03：D04 真实入口绑定旧导出（已修复并重新实测）

`tests/integration/ci_isolation/real_suite.py` 固定加载 `/opt/luojia/d04-review-20261116-final/b05`，而非调用脚本所在的当前 Git 导出。直接运行它会执行历史 B05/Runner 字节。A07 已按授权改为从同份干净、root 0700 的 `/tmp/luojia-d04-*` Git 导出加载实际 Runner，检查脏树、路径和导入一致性；桥接使用当前已锁定解释器。collector 提供显式 `--runner-root`，区分临时源码和现役 B04 字节。当前完整矩阵已从新提交复跑通过，最终严格源码与部署对应另补新证据；本轮 C08 原生四作业/合并复跑单列，不能替代全矩阵。

首轮真实复验暴露探针仍只认 `/opt/luojia/`：可信控制器传入 `/tmp` 的精确 Runner 文件位置后，探针按原策略拒绝。现只增加固定私有导出、10hex 作业目录、8hex Runner 文件名的匹配，不允许通用 `/tmp` 路径，仍只 open/close 不读凭据。输入正反例已独立审查，完整第二轮已通过，最终严格部署版本又补一次完整复验。首轮 [FAIL 与全清理](history/d04-r1/d04.json)保留；原生 Token status/refs 写权限历史观察保留，job 不注入 Token 的有效边界不可放宽。

## F04：材料检查器曾可给原始 FAIL 生成阶段 PASS（已修复）

非作者 `a07_review` 实际复现：原始正文 FAIL、外层自报 PASS 并同步摘要，旧检查器会给阶段 PASS。已移除自动阶段通过与 acceptance_ready，工具始终 `stage_decision=NOT_EVALUATED`，仅核验引用、完整性和评审材料。新增回归证明正文 FAIL 不会通过工具产生验收决定；最终依据逐报告语义核对及实际独立评审，不靠 JSON 自述。

## F05：B08 封装器把扫描目录当仓库根（已修正并实测通过）

A07 两个原封装器将 `--d08-root` 传为 `TREE/infra/scanner`，服务端还会追加 `infra/scanner`，导致首个无害正例拒绝。仅重绑新扫描器 pins 未消除该错误；独立评审从真实调用链定位参数，单正例诊断实际返回 `ADMISSION_TRUSTED_FILE_MISSING`，refs 保持空，完整清理成功。最终封装改传 `TREE`，新增启动前 root/controller/activation/manifest 精确预检和两项正反例，不修改正式 hook、不放松门禁。B08本机37项（12个root条件跳过）通过，最终服务器80项判定和4条观测符合预期、cleanup PASS。

## F06：现役 B04 辅助源码尚未同步 B06 维护函数（已精确同步）

严格 D04 材料检查拒绝旧现役 `lifecycle.py` 的摘要。旧 `1d8276c…` 与当前 `d2301c5…` 只差已合入 B06 的维护暂停和 CLI 处理，原作业/网络/清理路径未改变；不能因此忽略漂移。独立评审核对后，在池空且持全局 controller.lock 时备份并原子同步这一个文件，没有改 daemon、网络或平台配置。新的 B04 五场景、受控重启、D04 全矩阵已重新采集通过，最终后查另核实际 uid/gid/mode 和源码摘要。

## F07：D04 旧授权不能签署 A07（已修复）

最终评审者实际复现：材料检查器显式 `task_id=T-A07` 时仍可能把旧 D04 owner_delegated 记录当作验收批准。现只有 T-D04 默认模式可消费其原授权；A07 适配仅给 technical_ready，本工具 acceptance_ready 始终为 false。新反例同时检查 A07 已完成交接不会被要求另造 D04 批准，原 D04 正例仍保留；25 项材料检查及新增A07授权反例通过。A07 最终结论继续由实际非作者独立审查给出。

## 独立评审

本任务作者自审、前序 AI 评审和 GitHub 已合并均不是 T-A07 非作者审查。最终证据与结论准备后，由实际非作者记录身份、受审 SHA、范围与决定。本轮不冒签，不自批自合。
