# 部署与执行基础设施边界（B）

T-B02 的 [Gitea/PG/Caddy 受控平台](platform/README.md)已在本机 Engine 29.9.2 / Compose 5.6.1 部署，HTTPS、业务库隔离和重建持久化已验证；本机账号/最小 Token、原生登录退出和独立临时实例 SSH 鉴权也已通过。正式实例 SSH/仓库写入口、跨机联调及完整验收仍未完成，见[本机完成清单](../docs/acceptance/evidence/T-B02/local-completion.md)。目录按 [系统架构](../docs/architecture/system.md) 分工：

| 目录 | 负责内容 | 交付条件 |
| --- | --- | --- |
| `platform/` | Gitea、PostgreSQL、代理、接收策略/合并限制及必要扩展 | 锁定摘要、独立凭据/卷、完整性/ref/100 MiB/密钥/强制检查；验证新库首写、全写入口、最终 ref 和升级/恢复后策略 |
| `runner/` | B04共机执行基础与B05固定样例Actions | 独立daemon、外置准入、限额/销毁/回收；[B05操作手册](runner/actions.md)与[真实证据](../docs/acceptance/evidence/T-B05/README.md)给出原生状态/日志与精确提交绑定；不执行任意上传代码，不签发可信luojia/ci |
| `scanner/` | D08固定样例密钥扫描容器与生命周期 | 已包含真实Gitleaks、只读输入、脱敏报告、限额/断网/销毁与恢复；[运行手册](scanner/README.md)、[实测证据](../docs/acceptance/evidence/T-D08/README.md)。仅固定无害演示，正式接收/合并门禁由B08/C08另验 |

T-B07 统一复现和维护入口见[单服务器操作手册](operations.md)与[机器可读操作清单](platform/b07-operations.json)。它只编排上述现有部署，不新增 Compose 或执行后端；本地预检不会启动服务。集成预检核对 A05/B02/B05/B06/B08 交接以及 B06 验收源码摘要；服务器演练器只操作精确现役平台和新生成的临时项目，原平台必须在 `finally` 中恢复。

`T-B01` 已于 2026-11-06 完成 W1 文档交付，见[交接](../docs/planning/ai-handoffs/T-B01/handoff.json)与[设计证据](../docs/acceptance/evidence/T-B01/README.md)。版本候选、资源预算、代理/端口和恢复设计已给出，ADR/安全配置仅交协调稿，核心采用尚未冻结。W2 的 `T-B02` 已在 A03/A05 前置满足后交付真实配置；`T-B08` 联合 `T-C07`/`T-C08` 验证正式扩展点和接收/合并控制。平台与B04/B05/D08受限执行已有实测；未验证的用户上传与写入口继续关闭，具体安全要求见 [安全方案](../docs/security/code-security-plan.md)。

所有 `.env.example` 使用占位值，真实配置放忽略目录。平台和不可信执行区不得通过共享 Docker socket、数据库凭据或宿主挂载耦合。不要复制官方示例后直接把 socket 暴露给用户 job。不开放普通用户 custom hooks 或覆盖 Gitea 自身 hook；未验证写入口关闭，不能靠 post-receive/webhook 冒充正式引用发布前拦截。T-B04 的共机演示边界、运行方法与真实检查结果见 [runner 说明](runner/README.md)。
