# T-D04：Runner 缺陷与现役修复

原始发现发生于2026-11-15，基线 `ef56f016d5b703853f68bc083c337d14c36f767b`；2026-11-16在原PR #26合并A06基线后继续修复。现役源码、真实报告和结论统一见 [README](README.md)及[本轮 review](review-closeout.md)。历史非作者AI审查见 [technical-review.md](technical-review.md)，不是本轮后续自检或人类批准。

| 编号 | 原行为及影响 | 现役处理 |
| --- | --- | --- |
| R01 原生取消缺联动 | suite在取消API后手动set事件，掩盖只通过原生取消不能及时停容器 | `NativeCancellation`仅观察绑定的可信run ID/SHA/event；初始未知不创建，运行中未知/故障停止并拒绝，结束再查。移除原生取消后的测试辅助手动信号 |
| R02 异步排队 | 只读一次runs，候选稍后出现会失败 | 单一严格有界等待，HTTP超时受剩余预算约束；精确head+event，重复/已运行/终态/畸形仍拒绝。兼容接口返回同一实现及脱敏`queue_observation` |
| R03 部分创建残留 | Docker创建后网络启动失败，调用方未保存ID而漏清理 | create/start拆分并先保存ID；未知返回时仅按新鲜精确名称发现完整ID，核对名称、双标签、任务挂载和created非running状态；任何漂移/歧义/残留均失败 |
| R05 PR准备竞态 | push异步事件在PR创建后才处理，形成重复候选 | head提交后、PR创建前，用正式CLI正30秒阻塞flush；失败不创建PR。`preparation`和A06的`pre_pr_queue_flush`均绑定同一真实屏障 |
| R06 Runner异常退出 | 容器已timed_out/clean/deny，但Gitea原生run仍in_progress | 仅异常Runner、精确binding和可信clean/deny回执匹配时回收同一run：普通cancel先等待2秒，仍活跃再force-cancel等待2秒，单请求0.5秒；已完成run不写，执行/清理事实不改 |

R04为共机Docker默认桥故障，独立记录于[运行时分析](runtime-network-finding.md)。job仍无Token、断网、无宿主挂载/socket；原生task Token实测status/refs可写，不能写成最小权限通过。

## 回归与历史材料

当前 `test_runner_fixes.py` 在临时目录直接加载最终源码，测试原生取消、队列与脱敏回执、PR屏障、异常状态恢复、清理归属和异常保留。Runner完整回归另外检查A06专用fixture网络、固定构建权限和既有生命周期。数量和实际输出见[当前D04本地测试](local-tests.txt)、[当前Runner测试](runner-tests.txt)。这些仍是单元/协议替身，真实Gitea/Runner证据另见README。

[runner-fixes.patch](runner-fixes.patch)是针对原基线的历史两文件补丁。旧[patch-tests.txt](patch-tests.txt)、[patched-runner-tests.txt](patched-runner-tests.txt)和[baseline-runner-tests.txt](baseline-runner-tests.txt)保留当时结果，**不要在当前源码上再次apply，也不要用它们代替最终源码测试**。

真实执行失败记录保留在`history/`，不改成成功；当前原生取消、重启恢复、清理和准入结论由本轮真实报告决定。scope、源码/策略/镜像/输入摘要与执行/清理分别绑定，原生绿勾不签发`luojia/ci`。
