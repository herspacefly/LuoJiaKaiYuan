# T-D04：B05 取消、排队、PR 准备与部分创建清理缺陷交接

2026-11-15（Asia/Shanghai），非作者 AI `b05_audit` 先只读复核 B05，再按 D04 主代理授权准备修复。修复前公共基线为 `ef56f016d5b703853f68bc083c337d14c36f767b`，13个运行文件摘要匹配 B05 原被测源码 `78068bc6e74f6305e04330055302fc5534b83478`。用户随后已明确授权修复两个 B 文件；主代理应用取消/排队/部分创建清理补丁，本子任务继续实施同范围 PR 准备竞态修复。未操作服务器、平台网络或运行时，未冒签人类批准。

**状态：用户授权的 B 两文件修复已在当前工作区实施，本版38项本地合成/回环检查通过；本版真实 CLI/联调由主任务继续，不能以本地通过代替 T-D04 验收。**

## 发现与可复现范围

| 编号 | 基线行为与影响 | 本次实际复现 | 修复方向 |
| --- | --- | --- | --- |
| D04-R01 | `actions_suite.py` 原生取消 API 后主动 `gate.cancel_events[task_id].set()`；`BridgeServer` 没有原生取消状态来源。已有 cancelled 证明双通道受控取消，不能证明只通过原生 UI/API 取消会停止容器。 | 回环 HTTP bridge + 合成控制器；原生状态替身已经取消但没有手动设置控制事件时，`native_cancelled=true`、`controller_cancel_event=false`，合成结果为 `timed_out`。这不是一次真实 Gitea/容器取消实验。 | 可信控制面查询绑定的精确 run；校验 ID/SHA/event，观察原生 cancelled 后向生命周期传取消信号。未知、缺失、不一致或上游失败停止且拒绝。 |
| D04-R02 | `run_candidate` 只读取一次 runs 立即断言 queued。原生任务异步生成时，精确 run 稍后出现也会误报失败。 | 从基线 AST 提取原第322–324行的三个可信语句，在首读空、次读精确 queued 的 API 替身上执行；实际 `Refused: native job not queued before runner start`，API 只读1次。 | 使用既有60秒等待预算，仅等精确 head+event；多匹配、运行中、终态立即拒绝，不重选其他 run。 |

D04-R03：真实主任务复现 `docker run -d` 因 bridge 设备缺失退出125，但已留下 created 容器；`Fixture.start()` 未取得返回ID，`Fixture.close()` 因 `container_id=None` 不查现场而漏清理。主任务已按精确ID、状态、双标签与D04目录挂载救援删除两个，现场证据见 `fixture-start-rescue.json`（主任务现场生成，待归档；本子任务未读取该文件）。本补丁增加8项合成清理回归：未记录ID时仅按精确生成名称查找，验证完整ID、精确名称、双标签、两个任务bind源/目标及created且非running状态后删除；正常已记录ID清理同样验证身份和挂载。任何身份/挂载漂移、歧义、未知ID、未记录running/exited、删除失败或事后残留均拒绝，不清理他人容器。

D04-R05：主任务在真实准备 PR 样例时保存了相同精确 SHA/event 下两个 queued run。已有重复候选拒绝保持，不能删除其中一个或任选一个继续。受控准备的 head push 事件尚未处理完便创建 PR，可能在 PR 已存在后再次触发同一候选；这条竞态机制由准备顺序和现场材料支持，完整原因仍以主任务的原始事件证据为准。本版在 head 内容提交完成、PR 尚未创建时，调用 `fixture.cli(['manager','flush-queues','--timeout','30s'])`；未传 `--non-blocking`，失败立即拒绝且不 POST PR。成功返回候选的 `preparation` 回执，含精确 `head_sha`、`stage=head_push_queues_flushed_before_pr_creation`、`timeout=30s`、`blocking=true`、`result=COMPLETED`。不复制现役未提交脚本或其测试结论，仅用正式 CLI 接口。[Gitea 28.3.0 正式参数及调用](https://github.com/go-gitea/gitea/blob/v28.3.0/cmd/manager.go#L66-L85)确认 timeout 默认60秒、异步需显式选项；[runFlushQueues](https://github.com/go-gitea/gitea/blob/v28.3.0/cmd/manager.go#L136-L139)把这两个参数交给运行进程。此处改为正30秒阻塞等待，不扩大作业五秒执行预算。

新增三项合成回归验证：head 最后一次内容提交 → 阻塞 flush 完成 → PR POST 的严格顺序和精确准备回执；flush 失败不创建 PR；head 内容提交失败时既不 flush 也不创建 PR。原23项及所有重复/未知/终态/跨身份拒绝检查均保留。

D04-R06：主任务真实 SIGKILL 固定样例的可信 Runner 后，容器 `timed_out/clean/deny`、旧身份撤销和新 Runner 新身份执行均通过，但旧原生 Gitea run 留在 `in_progress`。容器销毁不等于服务端作业终态已回收。本版在可信 `finally` 排空桥接生命周期后，仅异常 Runner 退出、精确准入 binding 与可信 bridge 报告一致、清理 `clean/residue=false` 且最终策略 `deny` 时回收该原生 run。先 GET 校验精确仓库/run ID/head/event；已完成 run 不写入。尚活跃时普通 POST cancel，最多确认2秒；仍是同一精确活跃 run 才 POST force-cancel，再最多确认2秒，每次 HTTP timeout=0.5秒。任一未知/漂移/上游失败均不继续升级或放行，不能挑选其他 run，也不改变执行/清理记录。[Gitea 28.3.0 正式取消接口](https://github.com/go-gitea/gitea/blob/v28.3.0/routers/api/v1/repo/actions_run.go#L53-L149)说明强制取消只用于普通取消不响应，且后续 Runner 回报会被丢弃。

回执写入可信报告的 `runner_native_recovery`，版本 `tb05-interrupted-native-recovery-v1`，包括 `run_id/head_sha/event/runner_exit_code`、精确 `before/after` 原生 ID/SHA/event/status/conclusion、`method=already_completed|cancel|force-cancel`、两阶段等待预算及 API timeout。只有终态 `completed` 且 `conclusion=cancelled|failure` 为 `result=PASS`；其他已完成结论保留事实并记 `NOT_MODIFIED_COMPLETED`，不修改成功结果。失败记 `FAIL/error_class`，不输出异常原文；另记 `original_error_class`。原异常仍向调用方抛出，回收失败但原本没有异常时在证据持久化和身份撤销之后拒绝。新增12项本地检查覆盖上述分支、禁止跨库/未知 binding/未证明清理、失败不升级、原异常不被覆盖及执行/清理证据不被重写。

R02 与 A06 已报告的队列时序问题相符，但本次没有把 A06 现场具体原因当作已经证明。R01 的无联动来自实际控制面源码，受控复现只证明接口缺口；单独原生取消后的真实容器行为仍需应用修复后验证。

## 可应用补丁与接口

[runner-fixes.patch](runner-fixes.patch) 仅包含：

- `infra/runner/actions_demo.py`：新增 `NativeCancellation`，`BridgeServer(..., cancellation_source=...)` 注入可信回调；回调只接收已经准入的 binding，不接收 job 提交的 URL/命令。运行时每0.2秒最多查询一次，初始失败不创建样例，运行中失败设置取消事件，结束再查一次。报告新增 `native_cancellation={source,result}`，失败或取消时 `policy_status=deny`，保留执行和清理各自的事实。回调异常只记录固定结果，不输出异常或凭据。库级可选参数保留旧纯协议测试兼容；真正 B05 `run_candidate` 必须注入来源，未注入不得声称原生取消覆盖。
- `infra/runner/actions_suite.py`：`read_native_run` 只用已有可信 API，校验实例/仓库，再 GET 固定仓库下的精确 run ID，HTTP timeout=0.5秒；`API.call` 接受短超时参数。`run_candidate` 注入来源并移除原生取消后的手动事件设置。`Fixture.close()` 增加上述精确归属的partial-create回收；不会按前缀或广泛prune删除。`new_pr_candidate` 在创建 PR 前阻塞 flush head 事件，并返回上述准备回执。`recover_interrupted_native_run` 及可信 `finally` 增加上述狭窄的原生状态回收，不改变样例执行或清理结论。`wait_queued_run` 在既有60秒预算内等待精确候选，HTTP单次超时不超过剩余预算或15秒；缺失重等，重复/非queued/终态/畸形/上游错误拒绝。

`NativeCancellation` 只接受 `queued/waiting/in_progress` 的无结论状态；`completed/cancelled` 为取消，其余提前终态、不一致或未知均拒绝。原生 run 查询响应必须有精确 `id/head_sha/event/status/conclusion`。这需要锁定 Gitea 28.3.0 的真实响应复验，不能靠替身推定兼容。

维护者 B，修复实施者 D 角色 AI，B/D 评审。用户已明确授权两个 B 文件修复；只处理这些复现缺陷，不修改运行时、平台网络或其他成员目录。补丁相对完整固定基线 `ef56f016d5b703853f68bc083c337d14c36f767b` 重新生成；当前工作区已实施，**不要在当前 B 文件上再次直接 apply**。测试先在隔离临时副本用 `git show` 恢复两个基线原文件，再验证补丁适用性并应用，不修改真实工作区。补丁改变工具锁中两个运行文件的摘要，旧 B05 实测不能冒充新字节已测。

## 本次实际检查

| 检查类型 | 命令/操作 | 本次结果 |
| --- | --- | --- |
| 补丁适用性 | 固定基线临时副本 `git apply --check runner-fixes.patch` 再 apply | PASS；由新回归 setup 实际执行 |
| 合成/回环回归 | `python3 -m unittest discover -s tests/integration/ci_isolation -p test_runner_fixes.py -v` | 38项 PASS，1.681秒；测试在隔离临时副本自动应用补丁 |
| 本版工作区已有 B05 回归 | `python3 -m unittest discover -s infra/runner/tests -p 'test_actions*.py' -v` | 86项 PASS，16.182秒；直接检查当前已授权实施的源码 |
| 修复前基线已有 B05 回归（历史对照） | 原始基线同命令 | 86项 PASS，16.276秒；不是本版检查，不能替代新增缺口回归 |
| 真实 Gitea/Runner/容器取消和排队 | 未执行 | NOT_RUN（本版）；本地已授权实施，主任务继续真实环境复验 |

本机这些测试使用系统 Python3/PyYAML6.0.1；部署锁 PyYAML6.0.3，未冒称已复验部署锁。新增测试覆盖partial-create成功/拒绝/失败回收，以及延迟出现、其他候选/事件排除、缺失超时、重复/终态拒绝；精确原生取消、缺失/未知/跨run/SHA/event/上游失败不放行；最终状态失败仍拒绝；回环真实HTTP bridge 将原生取消观察交给合成控制器，且无需测试手动 set 事件。

本子任务的本地测试不连接真实 API、不执行仓库样例、不运行 Docker；真实 CLI flush 和更新源码的联调未由这些替身检查证明。无数据库迁移、生产变更、模型外发或远端权限变更。子进程/重启/资源/工件/跨库 job Token 权限等 D04 项目由主任务另列实际证据，本文件不扩大覆盖。
