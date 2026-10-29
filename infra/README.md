# 部署与执行基础设施边界（B）

当前无 Compose、运行配置、数据卷或已部署服务。目录按 [系统架构](../docs/architecture/system.md) 在后续任务中扩展：

| 未来目录 | 负责内容 | 交付条件 |
| --- | --- | --- |
| `platform/` | Gitea、PostgreSQL、代理、接收策略/合并限制及必要扩展 | 锁定摘要、独立凭据/卷、完整性/ref/100 MiB/密钥/强制检查，启停/恢复后策略复验 |
| `runner/` | 独立 VM/节点与 Runner 配置 | 明确网络/资源/凭据边界、一次性作业、动态隔离验证 |
| `scanner/` | 扫描执行沙箱配置 | 与 D 共同维护，只读输入、受限出口、清理和报告通道 |

立即开始 `T-B01`：选版本候选、资源预算、代理方案、端口和恢复设计，更新 ADR 与开发指南。W2 B02 才创建真实部署配置。本周不启动应用。

所有 `.env.example` 使用占位值，真实配置放忽略目录。平台和不可信执行区不得通过共享 Docker socket、数据库凭据或宿主挂载耦合。不要复制官方示例后直接把 socket 暴露给用户 job。

新增 `T-B08` 与 C07/C08 在正式扩展点验证接收/最终 ref/全写入口/升级重同步，不开放普通用户 custom hooks 或覆盖 Gitea 自身 hook。未验证入口关闭，不能靠 post-receive/webhook 冒充落正式引用前拦截。Runner 提前到 W2 准备、每 job 一次性执行，job Token 无管理/跨库/可信 status 写能力。见 [安全方案](../docs/security/code-security-plan.md)。
