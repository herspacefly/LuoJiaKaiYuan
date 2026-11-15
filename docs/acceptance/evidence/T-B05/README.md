# T-B05 原生 Actions 受限演示证据

源码提交 `78068bc6e74f6305e04330055302fc5534b83478`；公共基线 `9e0d0819e98bf2b8bce151d2a332c1178ab8870e`。只覆盖同服务器、固定受审无害仓库/提交/工作流。实现和真实检查已交付，[PR #22](https://github.com/herspacefly/LuoJiaKaiYuan/pull/22) 已按[专项授权](user-authorization.md)合并并完成本轮受限范围接收；完整产品/生产/可信门禁未由此通过。

- [真实原始结果](real-results.json)：Gitea 28.3.0、官方 Runner 6.0.0，6个独立容器环境、2项真实领取后/执行前拒绝，原生日志与精确 SHA 绑定。
- [现场事后核对](server-after.json)与[源码/平台身份比较](provenance.json)：13个运行文件摘要匹配源码提交，专用容器/卷和临时 Gitea 容器均零，专用单元 active，原平台三个容器 ID 与 B04 原记录一致且 healthy。
- [204 项本地单元/协议替身输出](unit-tests.txt)、[验证汇总](verification.json)、[非作者技术复核](review.md)、[失败与修复](incident.md)。历史 JSON 在 history/，第07轮 PASS 因源码早于最终故障收尾修复，只作对照。
- [最终工作区快照](workspace-final.json)记录本任务清理后默认分支与远端状态；并行C03随后由其会话自行清理，本任务未删除其工作区。
- 2026-11-15已完成[Git清理](cleanup-git.json)、[本地清理](cleanup-local.json)及[服务器清理/事后健康](cleanup-server.json)；现役控制器依赖保留，测试私有工作区已移除。本地测试venv可按手册重新创建。
- [结项与清理凭证](closeout.json)、[精确清理计划](cleanup-plan.json)与[任务历史归档](task-history.bundle)保留集成/可恢复性证据；归档可用 `git bundle verify` 核对。
- 操作、安装锁和接口见 [B05 手册](../../../../infra/runner/actions.md)；[三份交接](../../../planning/ai-handoffs/T-B05/handoff.json)给出依赖、就绪层级及后续对接。

## 真实状态链路

| 样例 | 精确 head SHA | 执行 | 清理 | 原生 Actions 结论 | 演示 profile |
| --- | --- | --- | --- | --- | --- |
| success | 471370883bca7b2d03e4025473396692b90bf30a | succeeded | clean | success | pass |
| failure | 7b7eb73fd505a4f106f2d96179e0afe4ec3cd907 | failed | clean | failure | deny |
| timeout | 19803fa6a905feda33d7c2fb0adb2ab87717bf1b | timed_out | clean | failure | deny |
| cancel | 4b279b16e41fd460432423f98711d68a9fd9d0b1 | cancelled | clean | cancelled | deny |
| cleanup-failure | e4678a1e053b93582b4692a5dbf8dbabff3e2acd | succeeded | failed | failure | deny |
| pull-request-success | 4e4b62bce6fb3bc86fa4b148093b0036153984e5 | succeeded | clean | success | pass |

超时由 B04 五秒执行预算强制终止，原生 Actions 显示 failure，控制报告单独保留 timed_out；没有冒称原生 UI 提供同名细分状态。取消发生在固定样例已输出就绪材料之后；原生状态 cancelled，控制器继续完成日志/销毁并持久化报告。清理故障为可信控制器拒绝第一次精确容器删除，实际保留容器并暂停；未恢复前新作业确实被拒绝，随后精确恢复。原生 failure，没有成功掩盖清理失败。

两项真实准入反例分别是未知 SHA 和篡改 workflow。任务已由 Gitea 生成，但原始 FetchTask 回复未交给 Runner，未创建执行容器；服务端取消并撤销该 ephemeral Runner。fork、高权触发器、来源漂移、重放与协议畸形另有本地合成反例，未冒称这些是外部 fork 的现场动态验收。

两个原生 job 在 Runner daemon 启动前同时 queued；每个 repo-scoped Runner 注册后实测 status=offline/busy=false，对应 run 继续 queued。上线后 capacity=1、B04 全局锁控制执行，新的容器和 tmpfs 不继承旧标记。6项执行及2项准入反例均核对旧 UUID/Token 被服务端拒绝，不能靠进程退出或删本地注册文件证明撤销。

## 结果消费与边界

`real-results.json` 含源/配置/工具/工作流/镜像摘要、原生 run/job/log 摘要、执行/清理状态和身份撤销。C04/C08/D04 应从可信控制面取得这些材料，独立验证来源、候选与策略；不信任用户上传的同形 JSON。临时 Actions 实例只在演练期间存在，结束已销毁；HTML URL 是该轮历史对象，不是当前可访问服务。

每个 job 的敏感环境变量和禁止路径检查实际通过，容器无注册/管理/任务 Token、平台卷和宿主 socket。原生 Runner 的固定 host step 只调用受审桥接器，测试代码在 B04 容器内执行；没有允许仓库任意 host 命令。全库/生产/任意上传代码安全不属于本结论。

secret/SAST/SCA/恶意包及模型均为 NOT_RUN；`trusted_luojia_ci=NOT_ISSUED`。本次未实现 C08 合并控制，不开放原平台 Actions/写入口；完整 AC-CI 及 D04/C08 后续复验尚未执行。本任务已依据真实非作者AI技术复核及负责人专项授权自行合并，人类D领域签署与GitHub Approve仍未执行，不补造批准。

## 本次实际命令

```bash
infra/runner/.local/venv/bin/python -m unittest discover -s infra/runner/tests -p 'test_*.py' -v
infra/runner/.local/venv/bin/python -m py_compile infra/runner/actions*.py docs/acceptance/evidence/T-B05/collect_server.py
/opt/luojia/b05-demo/.local/venv/bin/python /opt/luojia/b05-demo/infra/runner/actions_suite.py --report /opt/luojia/b05-demo/real-results.json
/opt/luojia/b05-demo/.local/venv/bin/python /opt/luojia/b05-demo/docs/acceptance/evidence/T-B05/collect_server.py --suite-report /opt/luojia/b05-demo/real-results.json --output /opt/luojia/b05-demo/server-after.json
```

前两条本机执行，后两条通过明确 Workbench session 顺序在演示服务器执行，最终退出码均0；测试使用本机 Python3.11.15，真实控制面 Python3.12.16。无数据库迁移、模型外发或生产配置变更。
