# 集成服务边界（C）

当前无服务代码。此服务用于连接成熟平台能力，不能替代 Gitea 的 Git/账号/权限系统。

- 主责：会话/授权、Gitea REST、事件验签/幂等/对账、可信结果台账、候选/策略绑定与合并控制、审查事项和最小举报处置。
- 数据：独立 integration 数据库角色；通过正式 API 访问 Gitea，不写 Gitea 数据表。
- 输入：用户显式请求或已授权仓库的签名事件；输出：任务状态、脱敏结果、commit status。
- 依赖：B 提供 URL/网络/配置，D 提供 worker 结果协议；依赖不可用时返回真实失败。
- 安全边界：普通同名 status 不是可信证据；合并身份与用户/worker 分离，最终 ref 不可控时保持受阻。按 [安全方案](../../docs/security/code-security-plan.md) 验证 AC-AUTH/API/JOB/GATE/PLATFORM/ABUSE。
- 框架：FastAPI 候选，尚未冻结。落地后提交锁文件、运行配置、迁移/恢复说明和服务内测试。

`T-C01` W1 文档交付已完成并合入 PR #6；接续读取 [基础契约与机器格式](../../docs/contracts/v1-draft/README.md)及[交接](../../docs/planning/ai-handoffs/T-C01/handoff.json)，不把文档 Done 当作接口已实现或冻结。后续 P0 实现任务为 `T-C03`/`T-C04` 和 `T-C07`/`T-C08`/`T-C09`。
