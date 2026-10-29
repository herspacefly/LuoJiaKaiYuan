# 部署与执行基础设施边界（B）

当前无 Compose、运行配置、数据卷或已部署服务。目录按 [系统架构](../docs/architecture/system.md) 在后续任务中扩展：

| 未来目录 | 负责内容 | 交付条件 |
| --- | --- | --- |
| `platform/` | Gitea、PostgreSQL、代理、接收策略/合并限制及必要扩展 | 锁定摘要、独立凭据/卷、完整性/ref/100 MiB/密钥/强制检查；验证新库首写、全写入口、最终 ref 和升级/恢复后策略 |
| `runner/` | 独立 VM/节点与 Runner 配置 | W2 起准备，每 job 一次性执行；明确网络/资源/凭据边界，job 无管理/跨库/可信 status 写能力并动态验收 |
| `scanner/` | 扫描执行沙箱配置 | 与 D 共同维护，只读输入、受限出口、清理和报告通道 |

立即开始 `T-B01`：选版本候选、资源预算、代理方案、端口和恢复设计，更新 ADR 与开发指南。W2 的 `T-B02` 创建真实部署配置；后续 `T-B08` 联合 `T-C07`/`T-C08` 验证正式扩展点和接收/合并控制。本周不启动应用。具体要求见 [安全方案](../docs/security/code-security-plan.md)。

所有 `.env.example` 使用占位值，真实配置放忽略目录。平台和不可信执行区不得通过共享 Docker socket、数据库凭据或宿主挂载耦合。不要复制官方示例后直接把 socket 暴露给用户 job。不开放普通用户 custom hooks 或覆盖 Gitea 自身 hook；未验证写入口关闭，不能靠 post-receive/webhook 冒充正式引用发布前拦截。
