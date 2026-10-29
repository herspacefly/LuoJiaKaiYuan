# 项目基础初始化计划

日期：2026-10-29（Asia/Shanghai）。范围：本地目录、功能调研、协作规范、任务规划与验收文档。授权：用户要求初始化；随后明确授权由本次制定四人分工。

## 只读调查结果

- 根目录只有 `.git/`、空 `docs/` 和未跟踪的 `AGENTS.md`；`git ls-files` 没有应用文件。
- 当前分支 `ZhiXieYunShu(Zhang)`，跟踪同名远程分支；已有远程名 `origin`。HEAD 短哈希 `5a20cfb`，历史存在旧代码提交，本次不恢复或继承其验收结果。
- 初始 `git status --short --branch` 仅显示 `?? AGENTS.md`，属于用户已有文件。
- 本机 Git 为 `2.53.0.windows.1`，PowerShell 为 `7.6.5`；发现 Docker/Python/Node/VS Code 命令路径，未验证服务启动或业务依赖。
- 查阅 GitHub 官方文档；Gitea 使用 1.25 文档快照比较，并在来源表注明版本局限。未访问旧项目文件。

## 实施顺序和交付清单

1. 建入口和文本规则：根目录 `README.md`、`CONTRIBUTING.md`、`.gitignore`、`.gitattributes`、`.editorconfig`。
2. 建知识与设计：`docs/README.md`、`research/{sources,github-feature-matrix}.md`、`architecture/{system,repository-layout}.md`、`decisions/0001-platform-baseline.md`、`contracts/integration-boundaries.md`。
3. 建协作与可认领任务：`governance/{team,workflow}.md`、`planning/{milestones,backlog}.md`、本计划、`onboarding/development.md`。
4. 建验收包：`acceptance/{criteria,evidence-template,foundation-report}.md`。
5. 建职责目录说明：`apps/README.md`、`services/{integration,ai,scanner}/README.md`、`infra/README.md`、`tests/README.md`、`scripts/README.md`。
6. 建两平台模板：`.github/ISSUE_TEMPLATE/{task,bug_report,feature_request}.md` 与 `.github/PULL_REQUEST_TEMPLATE.md`；`.gitea/` 下相同四文件。

## 完成标准

- 所有目标类别都有具体功能条目；每条包括原生支持、扩展、难度、优先级、验收方法、项目状态及官方来源。
- 架构图解释平台、数据库、AI、扫描、Runner、代理关系及执行隔离；方案标“提议”。
- 四角色有目录边界、独立第一步、交付物、依赖和评审规则；本周只含文档交付。
- 计划有退出条件、证据要求和明确延期策略；不承诺完整复制 GitHub。
- 指南让成员完成当前文档工作；未来命令明确以未来文件存在为前提。
- 本地链接、矩阵字段/ID、任务依赖、成对模板、文本格式与 Git 差异检查通过。业务测试、部署、模型和 Runner 验收均标“未运行”。

## 风险和边界

上游版本变化可能导致矩阵失效，部署前需复核；人员姓名尚未绑定；服务器资源未知。这些影响后续落地，不阻止本次文档交付。学校 SSO 已由负责人明确排除，不列作待办或资源阻塞。模板需进入远程默认分支才生效。本计划记录首次初始化范围：当时不创建远程、不推送、不改分支、不提交、不启动服务；后续本地提交按负责人授权和现行协作规则执行。
