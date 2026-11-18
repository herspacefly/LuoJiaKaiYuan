# T-B07 阻塞

## 验收

- 不同版本升级未运行：当前只有一组已审镜像摘要，B08 手册明确禁止用同版本重启冒充升级。解除方式：由平台/安全维护者另行评审新镜像锁、迁移与回退计划，再在 B06 空白恢复克隆上演练；此前所有相关写入口保持关闭。
- 最终独立演练与非作者评审未运行：当前实现、服务器技术演练和证据均由本任务 AI 完成。解除方式：A/D 指定的非作者成员在固定 source SHA 上按 `infra/operations.md` 执行或复核，记录 approved 或 changes_requested。

本地实现、依赖联调和当前镜像锁下的服务器受限演练无其他阻塞；`implementation_ready=true`、`integration_ready=true`、`acceptance_ready=false`。BLOCKED 范围不扩大为生产或任意不可信代码支持。
