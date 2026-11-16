# T-D04 CI 身份与销毁回归证据

当前后续源码为 `fc6ac8028e6a8f4eb7b638d325b597742505a450`。287 项 Runner、115 项 D04 本地可信检查、当前源码完整真实复验和材料审计均 PASS。`technical_ready=true`，`acceptance_ready=false`；独立最终评审尚未取得。最终独立决定 **pending**，作者不自批、不自合。当前授权和历史授权的区别见[授权记录](user-authorization.md)。

原 PR [#26](https://github.com/herspacefly/LuoJiaKaiYuan/pull/26) 和 [#27](https://github.com/herspacefly/LuoJiaKaiYuan/pull/27) 已合并，不能继续修改已关闭 PR 的交付范围。沿用 `codex/T-D04-JJLR7-ci-isolation`，merge 同步默认基线 `e2c6638`，提交两处新发现的必要清理缺陷及其验证。后续修复已推送并建立 [Draft PR #29](https://github.com/herspacefly/LuoJiaKaiYuan/pull/29)。旧合并不代表当前修改已获评审。

## 本次修复及运行时方案

- Runner 的 controller、BridgeServer、RpcProxy、线程与工作目录初始化纳入同一清理作用域。未启动的 HTTPServer 仅关闭 socket；每项清理独立尝试，保留原异常、执行结果与容器清理结果。
- D04 同步调用前持有旧回执 FD，调用结束必须读取本次原子替换的私有 `session-cleanup.json`。要求版本、PASS/空错误、文件身份、摘要及任务报告一致；缺失、旧 PASS、写入失败和原生 Runner 的预期异常不能掩盖收尾失败。[真实合成复现](session-followup/receipt-gap-reproduction.json)显示旧消费者错误 PASS，新消费者拒绝。
- 当前 Runner 已没有手动取消信号。仅原生取消用例只允许真实 `NativeCancellation._refresh` 代码对象、正确实例与对应 event 发出信号，分别记录原生取消、状态查询失败和被阻止的其他信号。函数同名不能冒充原生适配器；查询失败必须终止作业并拒绝。[上轮审计 FAIL](history/local-b7d93cb/static-report.json)保留，不能把 `synthetic_cancel_suppressed=false` 改成 true。

运行时维持已实际修复的 Engine 29.9.3/70efc0e 共机方案：专用 daemon 使用预建独占桥 `lj-b04-ci`、`198.18.255.253/30` 与显式空地址池；防火墙管理/转发/masquerade 关闭，所有 job 仍 `network=none`。不同 data-root/containerd namespace 不能隔离宿主网络副作用，旧 `bridge=none` 会删除全局 docker0。原因见[R04](runtime-network-finding.md)，配置/安装/归属/回滚见[运行时维护](../../../../infra/runner/runtime-network.md)。

本次复验不再次创建或恢复平台网络。首次安装、内核忽略 alias-on-create 的 FAIL、精确归属救援、成功安装和原平台桥恢复的原始脱敏记录均在 [runtime-operations](history/runtime-operations/runtime-fix-20261116-attempt2/install-result.json)，有变更前后快照、目标、命令与回滚；未把失败改成成功。最终是否保持默认 bridge、完整路由/规则及平台容器状态，以当前重启和完整作业报告为准。

## 当前验证与来源

| 检查 | 命令/入口 | 当前结果 |
| --- | --- | --- |
| Runner 单元/协议替身 | `PYTHONPATH=tests/integration/ci_isolation/.local/controller python3 -m unittest discover -s infra/runner/tests -p 'test_*.py' -v` | [287 PASS](runner-tests.txt) |
| D04 单元/协议替身 | 相同 PYTHONPATH，`python3 -m unittest discover -s tests/integration/ci_isolation -p 'test_*.py' -v` | [115 PASS](local-tests.txt) |
| 精确部署 | Workbench，空闲/控制器锁、逐文件摘要、备份、网络与并行目录前后比较 | [四文件精确更新 PASS](deployment.json)，网络差异 0、并行目录未改动 |
| B04 固定基础及专用组件重启 | 当前 B04 `demo.py suite` / `restart_probe.py` | [五场景 PASS](b04-suite.json)；[专用组件重启 PASS](b04-restart.json)，自动回收 1 个孤儿，默认桥前后 TCP 正控及完整网络比较通过 |
| 完整固定 D04 | 当前私有导出 `real_suite.py --runtime-evidence … --report …` | [PASS](real-results.json)：7 主场景、4 准入反例、3 生命周期故障与 Runner 中断/新身份恢复；[退出 0](real-exit.json) |
| 配置与健康后检 | 当前安装单元/配置/进程/归属检查、TLS CA 验证及零残留 | [配置 PASS](runtime-configuration.json)：5 个安装/已加载单元与实际进程；[健康 PASS](postflight.json)：HTTPS 200、3 平台容器 healthy、零残留/无暂停 |
| 材料完整性 | `python3 tests/integration/ci_isolation/check_delivery.py --report docs/acceptance/evidence/T-D04/static-report.json` | [PASS](static-report.json)，技术就绪 true，验收就绪 false，errors=[] |
| 独立最终决定 | 当前源 SHA、实际材料、非作者决定 | PENDING |

固定输入为 B05 受审 Python 样例和固定 bridge workflow；精确仓库/head/event/workflow/payload/image/run/task/environment 由控制面绑定。没有执行任意上传代码。实际覆盖成功/故意失败/超时/取消/仅原生取消/清理失败暂停拒新恢复/PR成功；未知 SHA、篡改 workflow、未知库、fork 在独立 fixture 账号 review 和原生 Actions 批准后仍拒绝；真实 create/start 故障与 controller/Runner 中断均回收，下一次使用新身份/环境。每次调用的新 session 回执均 PASS 且空错误；预期 Refused 原样保留。

执行目录为 `/opt/luojia/d04-review-20261116-final`，B05 为其中 `b05` 私有导出，B04 为 `/opt/luojia/b04-demo`。旧 `/opt/luojia/b05-demo`、`d04-review-20261115`、`d04-review-20261116` 中并行产物未覆盖。[68 文件源码清单](source-manifest.json)、[逐条执行命令与退出码](execution.json)、[原始字节导出索引](collection.json)和[传输校验](session-followup/transfer.json)均绑定当前 SHA；下载后逐文件重算一致。[本次精确更新命令](session-followup/commands/deploy-refresh.py)、[源码与本地检查](session-followup/source-and-checks.json)、[可执行回滚方案](session-followup/commands/rollback-source.py)齐备。回滚的两项只读 plan 实际 PASS，`--apply` 为 [NOT_RUN](source-rollback-plan.json)，无理由不回退正常配置。只在已核实空闲、精确摘要/备份/控制器锁前置下使用；回滚后原证据失效，必须重新验证。

## 通过范围及未通过项

SC-28/29 与 AC-ISO/ACT-02 只对固定无害演示的动态网络拒绝、容器/工作区、UID/GID、资源、取消/超时/额外进程和销毁作分项判断。SC-31/32/33 只验证受审准入拒绝 fork、高权触发器、cache/artifact 和浮动/未批准依赖，不声明开放任意 action 或工件服务。宿主故障只用替身。

原生 task Token 的真实控制面结果保持跨库 404、settings 403、status 201、refs 201。`native_token_least_privilege=false`：status/refs 写权限未通过最小权限要求，不能称完整 SC-30 通过。job 不接收该 Token；四份 sleep 作业的独立动态观察实际验证无 Token、注册凭据、socket 或平台卷、四类 TCP 拒绝、实际 cgroup、全局并发锁、子进程 PID+启动时刻销毁及前次标记不可见。实际 job 限额为 CPU 0.25、内存/交换共 64MiB、16 PID、/job 与 /tmp 各 4MiB、时长 5 秒；资源越限由 B04 有界探针验证，专用池另限 1GiB/0.75CPU/256PID/2GiB 磁盘，前后余量在环境快照。API 正控、服务端撤销和 job 边界独立记录。

`trusted_luojia_ci=NOT_ISSUED`。本任务不签发可信合并许可。secret/SAST/SCA、AI、任意代码、恶意/逃逸/整机破坏实验、额外节点及生产认证均不作为本轮待办或通过项。

技术工作由当前 AI 完成，不需 B/C 补代码或新的服务器权限。新增消费者/取消来源及最终实际材料仍缺非作者决定；委派代理报告额度耗尽，不能用作者自检或历史专项委托代签。独立人类 B/D 意见也保持 pending，见[评审记录](session-followup/review.md)和[三份交接](../../../planning/ai-handoffs/T-D04/handoff.json)。

## 历史结果

[a5235e0 封存材料](history/merged-a5235e0/handoff-handoff.json)仅对应 #26；[PR #27 的本地后续检查](cleanup-followup/README.md)当时未部署。另一次本地分支 [95b36ad 完整真实结果](history/local-95b36ad/real-results.json)只对应其字节。b7d93cb 的真实作业通过但材料审计失败，保存在 [local-b7d93cb](history/local-b7d93cb/static-report.json)。这些结果不能代填当前源码。

更早的 [real-first FAIL](real-first.json)、历史取消/排队/网络失败、[本轮本地路径校验 FAIL](session-followup/local-initial-path-failure.json)、[部署解释器前置 FAIL](session-followup/history-python-preflight.json)全部保留。原始私有日志、SQLite 和凭据未导出；仅固定白名单文件入库，逐项记录原始 SHA256。
