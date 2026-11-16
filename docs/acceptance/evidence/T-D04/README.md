# T-D04：PR29 当前评审入口

[PR #29](https://github.com/herspacefly/LuoJiaKaiYuan/pull/29)在已合并的 #26/#27 上补齐初始化失败清理及最终回执消费。实际被测源码为 `fc6ac8028e6a8f4eb7b638d325b597742505a450`；本次精简只调整证据和文档，Runner 源码、测试及部署版本均未改变，没有重新执行服务器作业。

`implementation_ready=true`、`integration_ready=true`、`acceptance_ready=true`。非作者最终源码/材料评审已通过，按负责人本轮专项委托结项；独立人类B/D意见未取得，不冒签。

## 先审这些代码

1. [actions_suite.py](../../../../infra/runner/actions_suite.py)：把 controller、bridge、proxy、线程和工作目录初始化纳入清理作用域；未启动的 HTTPServer 只关闭 socket。保留 PR27 的逐项独立清理、原异常、排空前不恢复和失败拒绝策略。
2. [session_receipt.py](../../../../tests/integration/ci_isolation/session_receipt.py)及 [real_suite.py](../../../../tests/integration/ci_isolation/real_suite.py)：调用前持有旧回执 FD，调用结束要求本次原子替换的私有文件、正确版本、PASS/空错误与任务摘要一致。预期 Runner 异常不能掩盖缺失、旧 PASS 或收尾写入失败。[合成复现](session-followup/receipt-gap-reproduction.json)记录旧消费者错误 PASS、新消费者正确拒绝。
3. [取消来源回归](../../../../tests/integration/ci_isolation/test_cancel_guard.py)及[材料检查](../../../../tests/integration/ci_isolation/check_delivery.py)：只允许真实原生适配器的对应 event 发出信号，区分取消与状态查询失败。真实输出保留 `synthetic_cancel_suppressed=false`，另记录 1 次原生取消、0 次查询失败、1 次其他信号被阻止。

PR29 没有重新实现默认分支已有的 docker0 修复。专用 daemon 仍使用归属可核对的 `lj-b04-ci` 和空地址池；job 继续 `network=none`、无 Token/socket/平台卷。[运行时维护](../../../../infra/runner/runtime-network.md)保持现役入口。

## 当前验证

| 检查 | 结果和原始材料 |
| --- | --- |
| 本地可信检查 | [287 项 Runner](runner-tests.txt)、[115 项 D04](local-tests.txt) PASS；单元/协议替身，不冒称真实服务验收 |
| B04 固定基础与受控重启 | [五场景 PASS](b04-suite.json)；[专用组件重启 PASS](b04-restart.json)，自动回收 1 个孤儿，默认 docker0 前后 TCP 正控和完整宿主网络比较通过 |
| 当前完整真实 D04 | [7 主场景、4 准入反例、3 生命周期故障及 Runner 中断/新身份恢复 PASS](real-results.json)，[退出 0](real-exit.json)；新 session 回执均 PASS、空错误，预期 Refused 保留 |
| 部署、配置与最终健康 | [精确更新](deployment.json)、[5 个安装/已加载单元与实际进程核对](runtime-configuration.json)、[TLS CA 验证健康 200](postflight.json) PASS；网络差异 0、平台容器 healthy、作业残留 0 |
| 当前材料与文档 | [材料审计](static-report.json)、[文档检查](document-check.json) PASS；技术就绪 true，受限验收就绪 true |
| 回滚 | [方案](session-followup/commands/rollback-source.py)及[两项只读 plan PASS](source-rollback-plan.json)保留；`--apply=NOT_RUN`，未回退正常配置 |

[源码清单](source-manifest.json)绑定 68 个实际输入文件；[执行记录](execution.json)保存服务器逐条命令、预算和退出码。本地命令见[源码与检查](session-followup/source-and-checks.json)，其余现役命令在 `session-followup/commands/`。部署路径为 `/opt/luojia/d04-review-20261116-final`，其中 B05 为私有导出；共享并行目录未覆盖，平台服务未重启。

[collection.json](collection.json)是本次精简后的**派生索引**：`records` 只列当前源码证据，`historical_records` 单列必要历史原件；每条仍按原始字节校验。`source_export` 指向原始导出提交和摘要。[原传输凭证](session-followup/transfer.json)记录当时 54 个归档成员，不表示当前树仍有 54 个文件，也不是新的传输或实测。

## 验收边界与下一步

SC-28/29、AC-ISO/ACT-02 仅对固定受审无害单服务器样例作分项判断：精确仓库/head/workflow/run/task/environment、四类动态 TCP 拒绝、独立工作区、实际资源限制、取消/超时、额外进程销毁及恢复均有配置和动态材料。fork、高权触发器、cache/artifact 和浮动依赖验证的是准入拒绝；不声明开放任意 action 或工件服务。

原生 task Token 实测跨库 404、settings 403、status/refs 201，`native_token_least_privilege=false`，不能称完整 SC-30 最小权限通过。job 不接收该 Token；无注册材料/socket/平台卷、断网、并发锁及前次标记不可见由独立容器观察印证。`trusted_luojia_ci=NOT_ISSUED`，不把原生绿勾作为可信合并许可。

[非作者最终评审](session-followup/review.md)已完成，D04本轮无剩余阻塞；B/C/A按交接消费当前证据，不需要补代码或新增服务器权限。完整 AC-CI/AC-ISO、扫描/AI、任意代码和生产安全均不在本次通过范围。三份交接见 [handoff.json](../../../planning/ai-handoffs/T-D04/handoff.json)。

## 必要历史原件

[历史故障与维护索引](history/README.md)保留缺镜像锁 FAIL、旧取消判据审计 FAIL，以及运行时归属/救援/回滚链；它们不作为当前 PASS 输入。#26/#27 已入库材料通过[固定默认基线](https://github.com/herspacefly/LuoJiaKaiYuan/tree/e2c6638b1c18000eab5a8b88f92f55b82ee438c3/docs/acceptance/evidence/T-D04)追溯，不再复制。
