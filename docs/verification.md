# MVP 验收记录

日期：2026-10-12。环境：当前 Windows、原生 Gitea 28.1.0、SQLite，本机地址 `127.0.0.1`。

## 已完成验证

| 验证 | 结果与实际覆盖 |
| --- | --- |
| pytest，开启真实 Git 集成 | **45 passed**。其中 43 项隔离业务／协议检查、2 项真实 Gitea 集成。 |
| Playwright | **4 passed**。学生工作台与代码历史、教师满分复核与查重片段、手机端作品只读、规范助手预览后保存真实版本。 |
| TypeScript 与生产构建 | `npm run typecheck`、`npm run build` 通过；完整 `scripts/setup.ps1` 重跑通过。 |
| 锁文件与依赖 | uv 与 npm 锁文件安装成功；`npm audit` 返回 0 vulnerabilities。 |
| 数据库迁移 | 全新 SQLite 运行 `alembic upgrade head` 成功，`alembic check` 无模型差异。首版迁移保存固定结构快照。 |
| 服务重启 | 停止后端启动器、实际 Python 子进程及 Gitea；重启后账号、课程、项目、固定提交 SHA 和成绩保留。人为模拟 running 任务中断后恢复为 completed。 |
| Git 服务故障 | 实际停止 Gitea，后端健康状态返回 Git 不可用，文件 API 返回 503 和真实连接错误；恢复启动后正常连接。 |
| Git 操作人 | 原生 Git 向临时验证分支 push，经 Gitea 签名 Webhook 保存平台操作记录，确认实际认证用户；随后删除验证分支，main 未改动。 |

真实 Git 测试包括两位临时用户分别 clone、push、建立分支、发起及合并请求；另一项测试使用隔离的平台数据库和真实 Gitea，验证创建师生账号、发布作业、固定版本提交、后续改动不影响旧版本、静态建议不扣分、人工确认得配置满分 120、小组成员写入、网页分支／差异／合并请求／任务分配和贡献。临时 Gitea 仓库和账号在测试后清理。

业务与协议测试覆盖：其他学生和跨课程教师的权限限制、角色不能由课程成员关系越权提升、CSRF、CSV 部分失败、密码重置注销会话、复核历史、作业契约冻结、小组提交率、对话隐私与完整历史、任务重启恢复和所有者重试、多语言语法位置、C++ `.h` 兼容、变量重命名／注释修改／局部复制／模板排除／短代码／生成文件、固定版本和未保存编辑的实际 diff 草稿、AI 超时、结构及源位置校验、SSE 异常和校内模型主机限制。

## AI 验证边界

当前 `.env` 未配置模型地址和名称，界面真实显示不可用。后端 AI 协议使用测试 transport；第四项浏览器验收使用仅存在于测试中的 AI 响应，最终文件保存使用真实 Gitea。生产代码没有模拟 AI 或 Git 回退。

**没有完成真实外部模型质量验收**。配置模型后，需要补做陪读流式对话、批改三类参考结论、README 草稿、编辑差异提交说明及教师人工复核的全流程检查。首版没有沙箱执行学生代码，测试通过不代表学生作业被运行验证。

Linux 手动运行说明已提供，当前机器未验证 Linux 部署。学校 SSO、正式校内网络部署和生产备份恢复演练按开发计划保留为后续功能。

## 非阻断诊断

pytest 有一条 Starlette TestClient 使用 httpx 的弃用提示。生产构建有 Monaco 大 chunk 提示；编辑器按项目页面加载，资源由本地提供。两者不影响当前验收通过，后续依赖升级与加载性能优化应继续关注。

普通中间报告和独立迁移验证数据库已清理。自动审批拦截了只读 Git 对象的强制清理，工具仅返回 `blocked by policy`；`.data/pytest` 与 `.data/native-event-check` 仍含少量只读测试残留。它们被 Git 忽略，不是运行中的平台仓库。实际课程仓库位于 `.data/gitea/repositories`。

## 实际界面

以下为当前运行版本的 Playwright 截图，使用独立初始化的演示数据。

![学生工作台](screenshots/student-dashboard.png)

![教师作业复核与查重](screenshots/teacher-assignment.png)

![手机端作品阅读](screenshots/mobile-project.png)
