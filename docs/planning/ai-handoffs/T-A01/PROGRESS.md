# T-A01 进度

## 开工理解（2026-11-01，Asia/Shanghai）

1. 目标：复核既有入口、目录职责和相对链接，只执行 T-A01。
2. 顺序：读规则/现场 → 修入口 → 静态检查 → 交接 → 按纯文档流程提交推送。
3. 边界：W1，不安装运行依赖、不启服务、不调用模型，不新增业务代码或空测试。
4. 风险：姓名/账号旧描述误导新成员；历史工具结果和目录说明可能被误当部署结果。
5. 验收：本任务静态检查和独立评审分开，作者 AI 不签最终结论。

## 输入与执行

- 初始 HEAD/基线：`63ea2c66621cae0f131e14a1b09225a162797bb7`；工作区干净，无前序交接。14 项必读文件已读，无更深层 AGENTS.md。
- `git status --short --branch`、`git log -1 --oneline`、`git ls-files`、`git remote -v`、`git branch -vv` 核对完成；origin fetch/push 均为授权仓库。`git fetch origin` 成功，`git ls-remote --symref origin HEAD` 确认默认分支为 `ZhiXieYunShu(Zhang)` 且与初始 HEAD 一致，无待夹带提交。
- `ssh -o BatchMode=yes -o ConnectTimeout=10 -T git@github.com` 返回认证身份 `herspacefly`。退出 1 是 GitHub 不提供 shell 的响应，不是 fetch 失败。
- 并发隔离：开工后另一个会话将原目录切到 `codex/T-A02-herspacefly-feature-audit` 并创建 T-A02 交接；HEAD 仍为初始基线。未在其分支提交。将本任务 8 个文件按 SHA-256 核对转入本副本 `.local/worktrees/T-A01-herspacefly`，检出原默认分支；仅撤回原目录中完全匹配的本任务改动，保留 T-A02 文件及分支。
- 修正 README 的过时认领步骤；补齐执行矩阵、证据/交接导航；目录设计明确当前职责说明与未来实现位置。根编码/忽略规则和 AGENTS.md 无需修改。
- 范围外发现：backlog 中两处姓名/账号未确认表述与 team 冲突；仅提供[可应用补丁](../../../acceptance/evidence/T-A01/backlog-member-facts.patch)，未修改任务表。无核心选型或接口版本变化；沿用当前基线设计和 handoff Schema。
- 暂存首检发现补丁三行空白上下文的行尾空格（退出 2）；根因定位后只规范化补丁空白行，标准 `git apply --check` 仍可应用；保留失败及复验说明。
- [静态检查与复跑命令](../../../acceptance/evidence/T-A01/2026-11-01-static-checks.md)及[机器交接](handoff.json)随实际结果更新；完整 AC-DOC、人工上手和独立评审不由此次静态检查替代。

## 交付与下一步

- 当前纯文档路径，PR 模式为 none；提交、推送结果在实际执行后补记。未合并的 `codex/T-A04-parallel-prompts` 分支不作为本任务输入。
- B/C/D 按 team 职责独立复核入口/目录与证据，在明确 SHA 上留评审记录；A05 再汇总完整 AC-DOC 和人工演练。独立评审前保持 In review，不标 Done。
