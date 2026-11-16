# T-D04 CI 身份与销毁回归证据

2026-11-16功能代码复查另发现退出清理异常链及进程退出竞态，后续修复与实际验证见[cleanup-followup](cleanup-followup/README.md)。下文真实PASS和原交接仅绑定原封存源码，不代表后续修复已部署或已完成新版真实复验。

2026-11-16（Asia/Shanghai），**本轮单服务器固定受审无害演示已完成**。原 PR [#26](https://github.com/herspacefly/LuoJiaKaiYuan/pull/26)中继续 review、修复和验证；负责人[明确授权自主结项/合并/清理](user-authorization.md)。[材料审计](static-report.json)的技术就绪与受限结项均通过。独立人类B/D领域签署未取得，当前Codex承担后续修改和自检，不冒称最终独立复核。

被测源码 `a5235e09373e5df42b305f805f1271154e671ee3`，已合并开发基线 `8a1ac65a09ea0e7ad66e0d411c2f0f91ad7a39cd`。修复与审查见 [review-closeout.md](review-closeout.md)，三层状态及下游操作见 [handoff.json](../../../planning/ai-handoffs/T-D04/handoff.json)。本轮不代表完整 AC-ISO/AC-CI、C08可信合并、任意代码执行或生产安全通过。

## 实际执行结果

| 层级 | 本次命令/操作 | 结果与原始材料 |
| --- | --- | --- |
| 当前D04单元/协议替身 | `PYTHONPATH=tests/integration/ci_isolation/.local/controller python3 -m unittest discover -s tests/integration/ci_isolation -p 'test_*.py' -v` | [101项PASS](local-tests.txt)，直接加载当前最终源码，不以旧补丁替代 |
| 当前Runner单元/协议替身 | 相同PYTHONPATH，`python3 -m unittest discover -s infra/runner/tests -p 'test_*.py' -v` | [279项PASS](runner-tests.txt)，使用锁定PyYAML6.0.3 |
| B04固定基础探针 | 服务器Python3.12，`demo.py suite --report <私有目录>/b04-suite.json` | [5场景PASS](b04-suite.json)：四类网络拒绝及正控、标记、CPU/内存/PID/tmpfs、超时/取消、clean/0残留 |
| B04受控组件重启 | `restart_probe.py --report <私有目录>/b04-restart.json` | [PASS](b04-restart.json)：只中断控制器子进程并重启专用daemon，自动回收1个孤儿，默认桥前后TCP正控通过，完整宿主网络差异0 |
| D04完整真实作业 | `real_suite.py --report <私有目录>/real-results-final.json --runtime-evidence <私有目录>/b04-restart.json` | [7主场景、4准入反例、3生命周期故障及Runner中断恢复PASS](real-results.json)，[退出码0](real-exit.json) |
| 部署与前后来源 | Workbench精确旧摘要/归属检查后备份并原子替换，不覆盖共享B05副本 | [23文件安装](deployment.json)、[队列修复更新](deployment-update.json)、[最终执行前](environment-before.json)/[执行后](environment-after.json)；最终源码与运行时身份保持 |
| 事后健康 | TLS CA校验的HTTPS健康接口、平台容器身份、私有桥/空池/无暂停检查 | [PASS](postflight.json)，原平台三容器healthy、DB/cache pass，零作业残留 |
| 来源、覆盖与结项依据 | `python3 tests/integration/ci_isolation/check_delivery.py --report docs/acceptance/evidence/T-D04/static-report.json` | [PASS](static-report.json)，`technical_ready=true`、`acceptance_ready=true`；`acceptance_basis=owner_delegated_scoped_closeout`，`human_review=PENDING` |

完整真实报告覆盖成功、故意失败、超时、取消、仅原生API取消、清理失败/暂停拒新/恢复、PR成功。未知SHA、篡改workflow、未知仓库以及真实fork在非作者fixture账号review和原生Actions批准后，仍在执行前拒绝。创建/启动故障、控制器中断和原生Runner中断均保存真实回收证据；新Runner身份和环境与旧作业不同。

4份sleep-job观察覆盖四类TCP拒绝、UID/GID65532、实际cgroup、无Token/注册材料/socket/平台卷、全局并发拒绝及额外sleep进程销毁。取消可能先结束原生日志客户端，原始`contains_environment_id=false`不改写；只有绑定同一run/job/head/environment/镜像及独立容器观察、取消和clean回执时接受替代关联。缓存/工件/高权触发器未开放，验证的是准入拒绝，不伪造下载或解包测试。

## 现役来源与网络修复

[源码清单](source-manifest.json)记录受审导出文件摘要；[collection.json](collection.json)记录19份JSON的逐文件摘要和服务器来源路径。最终传输归档SHA256为 `f7e4b5f763460f2c21b4a5f26d293fd1be1883f001470cd757ee6e19f8373a21`，下载后逐项重算一致。执行节点实际文件与报告中的工具锁、观察器、harness和B04运行时摘要均被审计，不靠提交标题推定已部署。

B04固定探针内容未变，准入的原探针source SHA保留为`05d7d015f3307299c56012d62d7e90a59d069310`；本轮运行时及D04修复另外绑定上述当前源码和实物摘要。B04现役目录为`/opt/luojia/b04-demo`，D04私有B05导出为`/opt/luojia/d04-review-20261115/b05`；后者是复验依赖，不能当临时目录整树删除。

专用daemon使用独占预建桥`lj-b04-ci`及空地址池，job仍`network=none`。已恢复平台`docker0`，未重启平台或修改数据库；本轮完整默认桥fixture、组件重启及真实作业前后网络比较均通过。机制见 [R04分析](runtime-network-finding.md)，操作见 [运行时维护](../../../../infra/runner/runtime-network.md)。未来升级或重配后必须复验，禁止以旧`bridge=none`覆盖当前配置后重启。

## 必须保留的边界

原生task Token实测跨库404、settings403，但本仓库status201/refs201，且对应API正控可用。`native_token_least_privilege=false`保持真实；Token仅在可信控制面，job无Token、断网，不能把本轮结果用于未来Token注入。每次Runner身份均有服务端明确撤销响应；普通HTTP500不算成功。

`trusted_luojia_ci=NOT_ISSUED`。secret/SAST/SCA/恶意包/AI本任务均NOT_RUN；D08历史扫描不代填本轮。原平台Actions与用户写入口继续关闭。整机重启、恶意/逃逸实验、额外节点及生产不属于本轮通过范围，也不作为D04当前阻塞；C08及其其他前置仍独立验收。

## 失败与历史

[首次真实失败](real-first.json)、[原始环境](history/environment-before-original.json)、[原基础探针](history/b04-suite-original.json)、[原本地测试](history/local-tests-original.txt)及[历史技术复核](technical-review.md)保留原结果。旧补丁及旧Runner测试只用于历史定位，现役说明见 [Runner发现](runner-findings.md)。

本轮review的[首轮报告失败](history/attempt1-real-results.json)及[字段诊断](history/attempt2-real-exit.json)保留。队列修复后的第一轮suite已PASS，但执行前快照采集早于最终修复，[材料审计如实FAIL](history/audit-before-final-environment.json)；随后重新采集最终源码的执行前快照并完整复跑，才产生上表最终PASS。先前通过报告与快照保留为`history/first-*`，没有修改旧时间或摘要。

[历史维护收据摘要](runtime-repair-history.json)保留原安装/缺桥恢复PASS，以及TCP子项PASS但外层路由校验FAIL；它不是本轮再次安装的声明。原始私有日志、SQLite、凭据和必要归属回执留在root私有服务器目录，不入库；只导出经白名单校验的脱敏JSON。
