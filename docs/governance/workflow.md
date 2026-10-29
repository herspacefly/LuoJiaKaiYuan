# 分支、PR 与任务工作流

## 当前 Git 状态和目标约定

只读调查时分支为 `ZhiXieYunShu(Zhang)`，已配置 `origin`；本次不重命名、不推送、不创建远程资源。建议之后以 `main` 为唯一集成分支，短分支通过 PR 合入，不另建长期 `develop`。A 在远程授权和现有分支用途确认后实施，现阶段命令中的 `<approved-base>` 指团队确认的现有基线。

| 分支/标签 | 用途 | 规则 |
| --- | --- | --- |
| `<approved-base>`；未来建议 `main` | 可验证的集成基线 | 禁止直接写/强推；PR、评审及适用检查通过 |
| `docs/T-A01-foundation` 等 | 人工开发/文档任务 | `<type>/<task-id>-<topic>`，单任务短分支 |
| `codex/T-A01-foundation` 等 | Codex 创建的任务分支 | 使用 `codex/` 前缀，其他评审要求相同 |
| `release/v0.1.0` | 仅在发布稳定化确有需要时创建 | 不预建；修复回到集成分支 |
| `v0.1.0` | 验收通过的版本标签 | 绑定明确 SHA 和证据；本次没有标签 |

本地常用步骤（示意，不替代实际基线确认）：

```powershell
git status --short --branch
git switch -c docs/T-A01-foundation <approved-base>
# 完成当前任务并检查
git diff --check
git diff --stat
```

`<approved-base>` 是待替换参数；不要原样执行。创建分支前先判断工作区改动归属。提交只选择本任务文件，不用 `git add .` 混入他人改动。远程 push 未获授权时停止于本地可审查结果。

## 默认本地提交约定

负责人于 2026-10-29 授权：每次任务修改及必要检查完成后，直接撰写提交信息并提交本地仓库，无需再次询问是否提交；由负责人执行 `git push`。当前已有跟踪分支的任务保持其分支和上游设置，除非任务确需新分支或负责人另有要求。

- 使用 Conventional Commits 风格：`<type>(<scope>): <简洁结果>`，scope 可省略；类型采用 `docs`、`feat`、`fix`、`test`、`chore`、`refactor` 等。
- 标题概括实际完成的结果；复杂改动的正文说明原因、主要变化、验证和必要限制。不写未运行的测试通过，也不把计划写成已实现。
- 提交前检查工作区和暂存差异，仅暂存本任务文件，运行适用检查及 `git diff --cached --check`；保护用户和其他成员的已有改动。
- 本地提交不代表 PR 已评审或业务已验收，不跳过本文件的后续 PR 门禁。不自动推送、发布或修改远程配置。
- 完成后报告提交短哈希、提交标题、实际检查结果和仍保留的无关工作区改动（如有）。没有可提交改动时不创建空提交。

## Issue 与任务

- 每个任务必须有本地 ID、角色、路径、依赖、交付物、验收、范围外事项。当前本地任务见 [backlog](../planning/backlog.md)。
- 模板选择：`task.md` 用于工程任务，`bug_report.md` 用于缺陷，`feature_request.md` 用于新增需求。用户功能引用矩阵 ID，纯文档任务可填“不适用”。
- 建议标签：`type:docs/feature/bug/chore`、`priority:P0/P1/P2/P3`、`area:platform/integration/ai/scanner/quality`、`status:blocked`。远程未建立这些标签，模板不引用不存在的标签。
- 本地任务 ID 不能冒充远程 Issue 编号。远程创建后补 URL 和实际编号，PR 用 `Closes #<实际编号>`；只写 `T-B02` 不会自动关闭 Issue。

## PR 准入与合并

1. 一 PR 解决一个可说明的结果，标题如 `docs: 建立项目基础与验收规则`；大变更按契约、实现、验证拆分，不能拆到不可用。
2. 描述给出问题与结果、路径/接口影响、任务/功能 ID、测试命令和证据、未运行项、配置/迁移/回退步骤。不粘贴密钥或整段私有源码。
3. 至少一位非作者批准，目录所有者同意，讨论解决；权限/隔离等关键改动按分工增加评审。默认 Squash merge，合并信息保留任务 ID。
4. 每次更新 head SHA，重新运行受影响检查；原 SHA 的通过不得为新提交放行。
5. 纯文档改动验证链接/字段/差异；业务新增需可执行测试；静态扫描、协议替身、真实集成分别标注。
6. 合并后只删除已确认无用的任务分支，更新任务和证据；不得清理他人的未合并工作。

代码安全采用 [24 项方案](../security/code-security-plan.md)：必需扫描和 CI 由平台维护，PR 自改 workflow 的绿色结果不能代替；安全规则/权限/工作流修改有领域与安全评审，未解决事项由授权评审者关闭。AI API 意见为软建议，不自动批准、合并或封禁。

## 远程保护配置（未来操作清单）

平台和默认分支确认且负责人授权后，B 配置：禁止直接 push/force push/删除保护分支、至少一名非作者审批与陈旧审批失效、未解决事项门禁、可信签名/默认 Squash、管理员遵守规则。精确必需 context 为 `luojia/security`、`luojia/ci`，先有真实生产者再设必需；文档变更也须有可信策略判定适用性，不能用虚拟成功凑检查。

context 名不证明来源。C/B 必须实测普通写入 Token 伪造同名成功和规则旁路；无原生来源绑定时，用可信证据台账、受控合并白名单及最终 ref 授权共同阻断。若目标版本正式扩展点不能可靠控制，则不开放对应合并/写入口。缺失、超时、取消、跳过、覆盖缺口和情报过期不能放行，详见 AC-GATE。

当前没有远程保护规则实测，GitHub 套餐也可能限制私有库保护能力；Gitea 的规则以目标版本为准。[官方分支保护依据](../research/sources.md) 中 GH27/GT03 提供配置语义。GitHub 的规则不会自动同步到自托管 Gitea。

## 模板维护及生效

- GitHub 使用 `.github/ISSUE_TEMPLATE/*.md` 和 `.github/PULL_REQUEST_TEMPLATE.md`。
- Gitea 使用 `.gitea/ISSUE_TEMPLATE/*.md` 和 `.gitea/PULL_REQUEST_TEMPLATE.md`。两套本次内容一致，用可兼容的 Markdown/front matter，不依赖平台独有表单字段。
- 修改模板时成对修改，检查内容一致；不依赖目录回退优先级自动同步。
- 按 [GH25/GH26/GT05 官方文档](../research/sources.md)，模板需进入目标平台仓库的默认分支才会在新建页面生效。当前仅建立本地文件，未验证远程 UI。
- `T-A04` 在授权后检查三类 Issue 和 PR 自动填充、标签及实际账号；本次不创建 Issue、PR 或里程碑。
