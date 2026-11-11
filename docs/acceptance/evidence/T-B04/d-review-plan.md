# T-B04 提交 D 的独立复核方案

状态：**PENDING**。这是待评审方案，不是 D 的批准或验收结论。

## 固定输入

D 应以本任务 PR 的明确 source commit 为输入，复算 `isolation-policy.json`、`probe.py`、`manage.py`、原始动态报告和 `runtime-revalidation.json` 摘要；镜像必须同时记录官方 `linux/amd64` 平台摘要和节点构建后的本地 image ID。复验证据应显示 Docker 29.9.3、正式八文件本地/ECS 哈希一致和事后预检 10/10 通过。任何源文件、策略或镜像变化都使旧结论失效。

## 复核步骤

1. 确认执行节点与 Gitea/PostgreSQL/管理服务分离，节点没有平台凭据、已有容器或非 SSH 平台监听。
2. 审查控制器生成的 Docker 参数，确认无特权、host network/PID/IPC、宿主挂载、socket、root 用户或浮动镜像。
3. 核对四个拒绝目标均为受控目标；数据库/管理网使用节点控制面的短生命周期无数据 canary 时，确认仅绑定 ECS 私网地址、从控制面先可达、suite 结束后监听关闭，且不把 canary 描述成真实 B02 服务。`--network=none` 探针内四类目标必须全部拒绝。
4. 核对探针实际 UID/GID、无非回环路由、禁用路径、凭据环境键，以及 cgroup CPU/内存/PID 和 `/job` tmpfs 配置。另核对动态消耗反例：CPU 被节流、内存子进程超额被拒、tmpfs 超额返回 `ENOSPC/EDQUOT`、PID 超额返回 `EAGAIN/ENOMEM`、墙钟超时后容器被强制销毁。
5. 核对两次独立容器的第二次运行看不到第一次标记；资源反例留下的子进程和文件已清理；超时/失败路径执行精确容器清理；最终任务标签容器数量和临时 canary 监听均为零。
6. 运行本地 36 项测试中的安全策略变异反例；不得删除失败测试、放宽期望或把合成输入描述为动态验收。
7. 对照 `runtime-revalidation.json` 核对宿主工具与用户级 Python 未进入 job 挂载或环境，系统 Python 未被替换；确认 Docker 更新后的两轮拒绝、资源反例、墙钟超时和零残留均重新执行，而不是沿用旧版本结果。

## 判定

上述任一项缺失、`FAIL`、`BLOCKED`、`NOT_RUN`、摘要不一致或证据过期，结论均不能是 approved。通过只解锁 B04 的 AC-ISO 基础分项；D04 的作业身份、fork、跨作业故障恢复以及 D05/D08 扫描器专项隔离仍需后续真实验收。
