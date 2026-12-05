# 参与开发

先读 [AGENTS.md](AGENTS.md)、[分工](docs/governance/team.md) 和 [分支与 PR 流程](docs/governance/workflow.md)。本地工具和验证入口见[开发环境指南](docs/onboarding/development.md)。

## 一次任务的最短路径

1. 选择 [backlog](docs/planning/backlog.md) 的任务 ID，核对前置条件，填写负责人、范围、预期交付与验收方法。远程 Issue 尚未创建时，在本地清单记录认领即可。
2. 检查 `git status --short --branch`，保护其他人的已有改动。核对远端是 herspacefly/LuoJiaKaiYuan；当前集成基线为 `main`，不自行改名或转到 `MVP`。
3. 从团队确认的集成基线建短分支：`<type>/<task-id>-<topic>`；Codex 创建的分支使用 `codex/<task-id>-<topic>`。
4. 仅改任务范围和本人负责目录。跨目录修改先列出文件、接口影响及原因，由对应所有者同意；无账号映射时负责人协调。
5. 运行与变更相称的检查，记录命令、环境、结果和未运行项。纯文档检查链接、字段和 Git 差异即可。
6. 使用 PR 模板，关联任务 ID、功能 ID（如 `REP-01`）、验收 ID（如 `AC-CORE`），提供结果和必要证据。至少一位非作者评审。
7. 合并后更新任务、矩阵状态和证据索引；缺少实测证据时不能标记“已验收”。

## 内容约定

- 用户说明用简体中文，代码/路径/命令/API 标识用英文。Markdown UTF-8、LF、结尾换行。
- 修改说明文档直接更新对应章节、段落、表格或步骤，合并重复内容、清理失效表述；仅在逻辑上适合收尾、附录或历史记录时追加到末尾。此约定不限制代码文件的编辑方式。
- 标题说明实际变化；提交信息使用 `docs:`、`feat:`、`fix:`、`test:`、`chore:`、`refactor:` 等类型。
- 负责人已授权：任务内实现、检查、Conventional Commits 提交和正常推送自己的任务分支、创建/更新本任务 PR 可自主完成。只纳入本任务和明确依赖，纯文档检查后自动提交并正常推默认分支，其他改动走 PR；历史分支 `MVP` 用作参考。推送、合并和分支清理按[协作流程](docs/governance/workflow.md)及负责人授权执行。待联调的实现可推 Draft 并标记尚未运行的检查。
- 不提交真实密码、Token、私有仓库内容或含凭据的截图；本地配置放被忽略的 `.local/` 或 `.env`。
- 功能、接口、配置变化同步文档。新增依赖写用途、锁定版本、许可和维护代价；服务落地时提交锁文件，不用浮动 `latest`。
- 不在平台主机执行上传的仓库脚本。CI/扫描执行环境见 [架构](docs/architecture/system.md)。
- 安全改动遵循 [代码安全方案](docs/security/code-security-plan.md)：平台强制规则不受仓库 ignore/workflow 削弱，可信结果绑定候选和策略，必需扫描故障不得放行；AI 评审仅作建议。安全规则/权限/工作流改动需领域与安全评审。
- GitHub/Gitea 模板成对维护；见 [模板生效条件](docs/governance/workflow.md)。

任务分支 push/本任务 PR 已授权；修改远程设置/权限/可见性、批量创建远程任务、付费与生产操作需单独明确。分层开工条件见[执行矩阵](docs/planning/task-execution.md)，交接使用[统一模板](docs/planning/ai-prompts/handoff-template.md)。
