# T-D04：B05 取消、排队与部分创建清理缺陷交接

2026-11-15（Asia/Shanghai），非作者 AI `b05_audit` 只读复核 B05 后，按 D04 主代理授权准备两文件补丁和合成回归。当前 B 源码来自公共基线 `ef56f016d5b703853f68bc083c337d14c36f767b`，与 B05 真实材料的 13 个运行文件摘要一致；B05 被测源码为 `78068bc6e74f6305e04330055302fc5534b83478`。未编辑 `infra/`、未连接服务器、未伪造人类批准。

**状态：修改提案可应用，本地检查通过；B 尚未应用、真实联调未运行，不作为 T-D04 验收通过。**

## 发现与可复现范围

| 编号 | 基线行为与影响 | 本次实际复现 | 修复方向 |
| --- | --- | --- | --- |
| D04-R01 | `actions_suite.py` 原生取消 API 后主动 `gate.cancel_events[task_id].set()`；`BridgeServer` 没有原生取消状态来源。已有 cancelled 证明双通道受控取消，不能证明只通过原生 UI/API 取消会停止容器。 | 回环 HTTP bridge + 合成控制器；原生状态替身已经取消但没有手动设置控制事件时，`native_cancelled=true`、`controller_cancel_event=false`，合成结果为 `timed_out`。这不是一次真实 Gitea/容器取消实验。 | 可信控制面查询绑定的精确 run；校验 ID/SHA/event，观察原生 cancelled 后向生命周期传取消信号。未知、缺失、不一致或上游失败停止且拒绝。 |
| D04-R02 | `run_candidate` 只读取一次 runs 立即断言 queued。原生任务异步生成时，精确 run 稍后出现也会误报失败。 | 从基线 AST 提取原第322–324行的三个可信语句，在首读空、次读精确 queued 的 API 替身上执行；实际 `Refused: native job not queued before runner start`，API 只读1次。 | 使用既有60秒等待预算，仅等精确 head+event；多匹配、运行中、终态立即拒绝，不重选其他 run。 |

D04-R03：真实主任务复现 `docker run -d` 因 bridge 设备缺失退出125，但已留下 created 容器；`Fixture.start()` 未取得返回ID，`Fixture.close()` 因 `container_id=None` 不查现场而漏清理。主任务已按精确ID、状态、双标签与D04目录挂载救援删除两个，现场证据见 `fixture-start-rescue.json`（主任务现场生成，待归档；本子任务未读取该文件）。本补丁增加8项合成清理回归：未记录ID时仅按精确生成名称查找，验证完整ID、精确名称、双标签、两个任务bind源/目标及created且非running状态后删除；正常已记录ID清理同样验证身份和挂载。任何身份/挂载漂移、歧义、未知ID、未记录running/exited、删除失败或事后残留均拒绝，不清理他人容器。

R02 与 A06 已报告的队列时序问题相符，但本次没有把 A06 现场具体原因当作已经证明。R01 的无联动来自实际控制面源码，受控复现只证明接口缺口；单独原生取消后的真实容器行为仍需应用修复后验证。

## 可应用补丁与接口

[runner-fixes.patch](runner-fixes.patch) 仅包含：

- `infra/runner/actions_demo.py`：新增 `NativeCancellation`，`BridgeServer(..., cancellation_source=...)` 注入可信回调；回调只接收已经准入的 binding，不接收 job 提交的 URL/命令。运行时每0.2秒最多查询一次，初始失败不创建样例，运行中失败设置取消事件，结束再查一次。报告新增 `native_cancellation={source,result}`，失败或取消时 `policy_status=deny`，保留执行和清理各自的事实。回调异常只记录固定结果，不输出异常或凭据。库级可选参数保留旧纯协议测试兼容；真正 B05 `run_candidate` 必须注入来源，未注入不得声称原生取消覆盖。
- `infra/runner/actions_suite.py`：`read_native_run` 只用已有可信 API，校验实例/仓库，再 GET 固定仓库下的精确 run ID，HTTP timeout=0.5秒；`API.call` 接受短超时参数。`run_candidate` 注入来源并移除原生取消后的手动事件设置。`Fixture.close()` 增加上述精确归属的partial-create回收；不会按前缀或广泛prune删除。`wait_queued_run` 在既有60秒预算内等待精确候选，HTTP单次超时不超过剩余预算或15秒；缺失重等，重复/非queued/终态/畸形/上游错误拒绝。

`NativeCancellation` 只接受 `queued/waiting/in_progress` 的无结论状态；`completed/cancelled` 为取消，其余提前终态、不一致或未知均拒绝。原生 run 查询响应必须有精确 `id/head_sha/event/status/conclusion`。这需要锁定 Gitea 28.3.0 的真实响应复验，不能靠替身推定兼容。

维护者 B，补丁实施者 D 角色 AI，B/D 评审。当前授权仅允许交可应用补丁，没有授权直接改 B 目录；不要求成员手写修复。B 同意后由任务 AI 应用、重新锁定被测摘要并完成六场景、原生单通道取消、partial-create失败清理及准入反例联调。补丁改变工具锁中的 `actions_demo.py/actions_suite.py` 摘要，旧 B05 实测不能冒充新字节已测。

```bash
git apply --check docs/acceptance/evidence/T-D04/runner-fixes.patch
# B 授权应用后，由相应任务 AI 执行：
git apply docs/acceptance/evidence/T-D04/runner-fixes.patch
```

## 本次实际检查

| 检查类型 | 命令/操作 | 本次结果 |
| --- | --- | --- |
| 补丁适用性 | `git apply --check docs/acceptance/evidence/T-D04/runner-fixes.patch` | PASS；工作区 B 源码未修改 |
| 合成/回环回归 | `python3 -m unittest discover -s tests/integration/ci_isolation -p test_runner_fixes.py -v` | 23项 PASS，1.675秒；测试在隔离临时副本自动应用补丁 |
| 补丁后的已有 B05 回归 | 临时副本复制 `infra/runner` → `git apply runner-fixes.patch` → `python3 -m unittest discover -s <副本>/infra/runner/tests -p 'test_actions*.py' -v` | 86项 PASS，16.090秒；包含新增partial-create补丁；临时副本已销毁 |
| 基线已有 B05 回归 | `python3 -m unittest discover -s infra/runner/tests -p 'test_actions*.py' -v` | 86项 PASS，16.276秒；不能替代新增缺口检查 |
| 真实 Gitea/Runner/容器取消和排队 | 未执行 | NOT_RUN；需 B 授权应用及本轮真实环境复验 |

本机这些测试使用系统 Python3/PyYAML6.0.1；部署锁 PyYAML6.0.3，未冒称已复验部署锁。新增测试覆盖partial-create成功/拒绝/失败回收，以及延迟出现、其他候选/事件排除、缺失超时、重复/终态拒绝；精确原生取消、缺失/未知/跨run/SHA/event/上游失败不放行；最终状态失败仍拒绝；回环真实HTTP bridge 将原生取消观察交给合成控制器，且无需测试手动 set 事件。

测试和补丁不连接真实 API、不执行仓库样例、不运行 Docker；无数据库迁移、生产变更、模型外发或远端权限变更。子进程/重启/资源/工件/跨库 job Token 权限等 D04 项目由主任务另列实际证据，本文件不扩大覆盖。
