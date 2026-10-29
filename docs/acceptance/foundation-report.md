# 基础文档初始化报告

日期：2026-10-29（Asia/Shanghai）。任务：本地目录、文档、开发规范、任务规划与验收设计。操作者：Codex；人工评审：未运行。

记录范围：下文记录首次基础初始化的检查与 Git 状态。随后负责人授权以后自动提交本地：已将该约定写入 AGENTS、CONTRIBUTING 和 workflow，并将原有 AGENTS 与这批文档一起纳入本地提交；远程操作仍未执行。下文“未提交”“AGENTS 未编辑”及其哈希均指首次初始化检查时点，不代表后续提交后的状态。

## 当前结论

已建立 **36 个本地文件**，包括 16 类/106 项功能矩阵、56 个官方来源条目、29 项任务和四组双平台模板。文档静态检查通过；成员人工评审和业务运行验收未运行。没有新增业务代码、运行配置、实际工作流或运行服务；没有创建远程资源、推送、提交、重命名分支。已有未跟踪 `AGENTS.md` 保留，旧项目未读取或修改。

## 实际调查命令

在本项目目录运行：

```powershell
Get-Location
rg --files -g AGENTS.md -g '!node_modules' -g '!vendor'
Get-Content AGENTS.md
Get-ChildItem -Force
Get-ChildItem docs -Recurse -Force
git status --short --branch
git log -5 --oneline
git ls-files
git remote
git diff --stat
git --version
$PSVersionTable.PSVersion.ToString()
Get-Command docker,python,node,code -ErrorAction SilentlyContinue
docker --version
docker compose version
python --version
node --version
```

调查结果：初始 docs 为空，HEAD `5a20cfb`，分支 `ZhiXieYunShu(Zhang)`，远程名称 `origin`；初始未跟踪文件只有 `AGENTS.md`。工具版本见开发指南。CLI 显示版本仅证明工具可调用，不证明 Engine 或服务可运行。

## 本次检查结果

| 检查 | 类型 | 结果 |
| --- | --- | --- |
| 本地文件链接、矩阵字段/来源/ID、类别覆盖 | 文档静态检查 | PASS：62 个相对文件链接；106 条九字段记录，唯一 ID，来源存在；16 类齐全 |
| 任务依赖、任务引用、角色、交付和验收字段 | 文档静态检查 | PASS：29 项任务，依赖存在且无环，全文任务引用存在，六字段非空 |
| GitHub/Gitea 模板一致、front matter | 文档静态检查 | PASS：三类 Issue 和一份 PR，共四组内容一致；Issue 元数据符合约定 |
| 文本格式、Git 差异、敏感配置忽略 | 文档/Git 检查 | PASS：36 文件 UTF-8/LF/结尾换行，无行尾空白；临时索引 diff 检查退出 0；五类敏感路径被忽略，示例和证据路径不被忽略 |
| 架构图文字和六组件/隔离边界 | 作者文档审阅 | PASS：包含 Gitea、数据库、AI、扫描、Runner、反向代理，写明隔离/权限/故障；独立人工评审未运行 |
| Mermaid 在目标平台实际渲染 | 人工 UI | 未运行；保留源码和同等文字说明 |
| 成员上手演练、ADR 确认、账号映射 | 人工评审 | 未运行 |
| Issue/PR 模板在远程默认分支生效 | 真实平台 UI | 未运行；未推送 |
| 应用构建/单元/真实集成/部署/恢复 | 业务验收 | 未运行；本周范围外 |
| 真实 AI/扫描/Runner | 外部服务/执行验收 | 未运行；本周范围外 |

检查方式：PowerShell here-string 经 `python -` 运行一次性标准库检查，退出 0；核验链接、文本、矩阵、来源、任务依赖图、模板和忽略规则。随后以 Python `tempfile` 生成临时 `GIT_INDEX_FILE`，在独立进程环境中运行 `git read-tree HEAD`、`git add -- <本次36文件>`、`git diff --cached --check` 和 `git diff --cached --stat`，退出 0；临时索引及锁文件已清理，真实暂存区仍为空。没有运行项目外部安装脚本或业务测试。

收尾实际命令还包括 `git diff --check`、`git status --short --branch`、`git ls-files --stage` 和 `rg --files -g '!AGENTS.md'`。注意普通 diff 不含未跟踪文件，所以使用上述临时索引额外覆盖本次新增文件。矩阵优先级统计：P0 28、P1 40、P2 26、P3 12；全部产品功能状态仍为未部署/未开发/暂缓。

检查时已有 `AGENTS.md` SHA-256：`d852fb082b1e7cc120954726ecd99c1b36b9dde6946915cd1fc23ae9156b1f62`。本次没有编辑该文件；此哈希用于后续核对，不代表初始 Git 跟踪状态改变。

## 交付与后续人工操作

- 文件入口：[README](../../README.md)、[文档导航](../README.md)。功能矩阵、架构、职责、里程碑、任务和验收分别有单独页面。
- 项目负责人：审阅矩阵 P0 和 ADR；在 `T-A03` 汇总 B/C/D 的 W1 设计后确认选型和限额，在 team 填姓名/账号。预期结果：后续任务有明确基线和所有者。
- B/C/D：分别认领 `T-B01`/`T-C01`/`T-D01`，本周仅文档；按指南完成一次上手说明。预期结果：每人可说明自己的输入、输出、依赖和验收。
- 远程操作：需要负责人另外明确目标平台/仓库和创建/推送/配置的动作范围；当前不执行。本仓库已有 origin，不需要擅自再建仓库。
- 未来实施：按 W2–W4 任务补实际部署、契约、测试和证据；未实测前不更新矩阵为“已验收”。
