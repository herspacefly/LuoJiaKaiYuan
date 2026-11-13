# T-B04 共机固定无害演示证据

本轮 **PASS，限定范围 Done**。受验运行源码 `05d7d015f3307299c56012d62d7e90a59d069310`；镜像 `sha256:6886aa3c811561fd0825d40aa21139daf91cf4c28178206da7ffdf6150eb06a4`。三层 readiness 仅指本轮固定无害探针，不代表完整 AC-ISO、B05 工作流或扫描/生产通过。

| 记录 | 实际结果 |
| --- | --- |
| [local-checks.json](local-checks.json)、[unit-tests.txt](unit-tests.txt) | 118 项服务内单元/可信替身 PASS；编译与策略静态检查 PASS |
| [platform-receipt.json](platform-receipt.json) | 同机复用锁定 B02 平台，三个服务 healthy，健康/版本 200，未开放写入口 403 |
| [runtime-receipt.json](runtime-receipt.json)、[image-receipt.json](image-receipt.json) | 私有 Docker/containerd 生效值及锁定基础/最终镜像内容 ID |
| [cohost-suite.json](cohost-suite.json) | 5 个独立环境：两轮隔离、资源拒绝、超时、取消均达预期且全部 clean；平台健康 |
| [restart.json](restart.json) | 杀控制器留下 1 个环境，重启专用 Docker 后自动单元成功、精确回收，剩余 0 |
| [after.json](after.json) | 28 个部署文件摘要/权限匹配；四单元 enabled、2 GiB backing、资源池；专用容器/卷 0、无 pause，平台原 ID 健康 |
| [failure-closed.json](failure-closed.json) | 六类准入反例在创建前拒绝，每类 Docker 调用 0；不是 job 内网络拒绝证据 |
| [review.md](review.md) | 真实非作者代码与原始材料独立复核 APPROVED；不冒签 D 人类 |
| [incident.md](incident.md)、`history/` | 初次 suite、自动回收等待失败、containerd 兼容纠错与原平台控制接口恢复如实保留 |
| [user-authorization.md](user-authorization.md) | 本轮范围、自主合并及精确清理授权来源 |
| `task-history.bundle` | PR16 旧源码和 PR18 到受验代码的可恢复历史；`git bundle verify` 已通过 |

作业始终无网络、宿主挂载/socket 和平台凭据；必要 Gitea 健康路径在作业外核验。源码/配置变化须重新审查准入，未知提交、fork 或缺证据拒绝。执行、清理和策略状态分开，清理失败不放行。

复跑入口见 [runner 手册](../../../../../infra/runner/README.md)。`collect_final.py` 为本次实际事后采集与准入拒绝检查脚本；`migrate-containerd.py` 是已执行的一次性兼容迁移审计记录，受旧单位摘要保护，不是重复运行入口。最终合并和清理结果见 [closeout.json](closeout.json) 及 [服务器清理收据](server-cleanup.json)；保留正式证据、历史恢复归档和运行数据。
