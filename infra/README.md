# 部署与执行基础设施边界（B）

T-B02 的 [Gitea/PG/Caddy 受控平台](platform/README.md)已在本机 Engine 29.9.2 / Compose 5.6.1 部署，HTTPS、业务库隔离和重建持久化已验证；本机账号/最小 Token、原生登录退出和独立临时实例 SSH 鉴权也已通过。正式实例 SSH/仓库写入口、跨机联调及完整验收仍未完成，见[本机完成清单](../docs/acceptance/evidence/T-B02/local-completion.md)。目录按 [系统架构](../docs/architecture/system.md) 分工：

| 未来目录 | 负责内容 | 交付条件 |
| --- | --- | --- |
| `platform/` | Gitea、PostgreSQL、代理、接收策略/合并限制及必要扩展 | 锁定摘要、独立凭据/卷、完整性/ref/100 MiB/密钥/强制检查；验证新库首写、全写入口、最终 ref 和升级/恢复后策略 |
| `runner/` | 独立 VM/节点与 Runner 配置 | T-B04 已提供专用 ECS 节点策略、摘要锁定受审探针、资源/网络/凭据失败关闭和销毁控制器；动态探针与 D 复核未完成前不得启动作业 |
| `scanner/` | 扫描执行沙箱配置 | T-B04 仅提供不可执行的隔离契约；D 后续补只读输入、工具摘要、受限出口、报告通道与专项验收 |

`T-B01` 已于 2026-11-06 完成 W1 文档交付，见[交接](../docs/planning/ai-handoffs/T-B01/handoff.json)与[设计证据](../docs/acceptance/evidence/T-B01/README.md)。版本候选、资源预算、代理/端口和恢复设计已给出，ADR/安全配置仅交协调稿，核心采用尚未冻结。W2 的 `T-B02` 已在 A03/A05 前置满足后交付真实配置；`T-B08` 联合 `T-C07`/`T-C08` 验证正式扩展点和接收/合并控制。平台已运行，不启动 Runner/扫描或上传代码，具体安全要求见 [安全方案](../docs/security/code-security-plan.md)。

所有 `.env.example` 使用占位值，真实配置放忽略目录。平台和不可信执行区不得通过共享 Docker socket、数据库凭据或宿主挂载耦合。不要复制官方示例后直接把 socket 暴露给用户 job。不开放普通用户 custom hooks 或覆盖 Gitea 自身 hook；未验证写入口关闭，不能靠 post-receive/webhook 冒充正式引用发布前拦截。T-B04 的专用节点与容器销毁单元边界、运行方法和未完成门禁见 [runner 说明](runner/README.md)。
