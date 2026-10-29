# 集成服务边界（C）

当前无服务代码。此服务用于连接成熟平台能力，不能替代 Gitea 的 Git/账号/权限系统。

- 主责：会话与用户授权、Gitea REST 适配、Webhook 验签/幂等、持久任务协调、结果查询和 SHA 绑定。
- 数据：独立 integration 数据库角色；通过正式 API 访问 Gitea，不写 Gitea 数据表。
- 输入：用户显式请求或已授权仓库的签名事件；输出：任务状态、脱敏结果、commit status。
- 依赖：B 提供 URL/网络/配置，D 提供 worker 结果协议；依赖不可用时返回真实失败。
- 框架：FastAPI 候选，尚未冻结。落地后提交锁文件、运行配置、迁移/恢复说明和服务内测试。

立即开始 `T-C01`：[集成边界草案](../../docs/contracts/integration-boundaries.md)。未来实现 C03/C04，验收 AC-AUTH/API/JOB。
