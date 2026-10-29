# 官方功能调研来源

调研日期：**2026-10-29，Asia/Shanghai**。仅以官方文档作为功能事实来源；以下链接本次已打开或检索核对。功能矩阵每行引用来源编号，编号在本页唯一。部署前由 B 复核目标版本，不能把此快照当成实时兼容承诺。

安全专项补充：[security-sources](security-sources.md) 登记 `S01`–`S20` 的 Git/Gitea/GitHub/扫描工具官方资料，以及对 24 项清单中默认开关、接收阶段、大小单位和恶意仓库算法断言的核验。功能矩阵中的 `S` 编号引用该页。

## 研究方法与限制

1. 按 GitHub 官方文档分类拆成可验收的能力；矩阵覆盖产品主要类别，不声称穷尽每个设置、套餐或 API 端点。
2. GitHub 文档是滚动内容，部分能力受套餐、仓库可见性、地区或预览状态限制；本次不复制计费额度，也不把付费能力当作免费自托管能力。
3. Gitea 对比统一参考 **社区版 1.25 文档线**，这是研究基线，不是已选择的部署版本或最新版。滚动文档已有不同 Actions 行为；不得混用滚动文档和版本化结论。
4. Gitea 官方 comparison 自身提示可能过时；有专页时优先专页。出现冲突或未找到等价专页时标“待验证”，交给 `T-B01`/`T-B02` 做版本锁定和实验。
5. “无等价原生能力”表示本次资料未提供 GitHub 产品级等价实现；这是范围判断，不是对未来 Gitea 版本永久不支持的断言。替代方案是本项目设计建议，未安装或实测。
6. 当前项目未部署，故全部产品功能都未通过项目验收。模板和文档的本地检查另见初始化报告。

## GitHub 文档

| ID | 官方链接 | 用途 |
| --- | --- | --- |
| GH00 | [GitHub Docs](https://docs.github.com/en) | 全部产品分类、覆盖范围 |
| GH01 | [Repositories](https://docs.github.com/en/repositories) | 仓库、文件、历史、LFS、所有者入口 |
| GH02 | [Account and profile](https://docs.github.com/en/account-and-profile) | 账号和个人资料 |
| GH03 | [Organizations and teams](https://docs.github.com/en/organizations) | 组织、团队和访问管理 |
| GH04 | [Pull requests](https://docs.github.com/en/pull-requests) | 提交、评审、分支和合并 |
| GH05 | [Issues](https://docs.github.com/en/issues) | 任务、标签、里程碑入口 |
| GH06 | [About Projects](https://docs.github.com/en/issues/planning-and-tracking-with-projects/learning-about-projects/about-projects) | 表格、看板、路线图、字段 |
| GH07 | [Actions](https://docs.github.com/en/actions) | 工作流与 Runner |
| GH08 | [Packages](https://docs.github.com/en/packages) | 包发布、消费及权限 |
| GH09 | [Pages](https://docs.github.com/en/pages) | 静态站点、域名、构建 |
| GH10 | [Creating gists](https://docs.github.com/en/get-started/writing-on-github/editing-and-sharing-content-with-gists/creating-gists) | 公开/secret 片段与可见性 |
| GH11 | [Discussions](https://docs.github.com/en/discussions) | 社区讨论和问答 |
| GH12 | [Codespaces](https://docs.github.com/en/codespaces) | 专用云开发环境 |
| GH13 | [Copilot](https://docs.github.com/en/copilot) | AI 产品入口 |
| GH14 | [Choosing the right AI tool](https://docs.github.com/en/copilot/concepts/agent-capabilities/choosing-and-delegating-agent-work/ai-tools) | 补全、对话、Agent 等能力 |
| GH15 | [GitHub security features](https://docs.github.com/en/code-security/getting-started/github-security-features) | 依赖、代码和凭据保护 |
| GH16 | [Secret scanning](https://docs.github.com/en/code-security/concepts/secret-security/secret-scanning) | 凭据扫描范围 |
| GH17 | [REST API](https://docs.github.com/en/rest) | API 与自动化 |
| GH18 | [GraphQL API](https://docs.github.com/en/graphql) | 类型查询 API |
| GH19 | [Webhooks](https://docs.github.com/en/webhooks) | 事件通知与投递 |
| GH20 | [Authentication](https://docs.github.com/en/authentication) | SSH、Token 和账号保护 |
| GH21 | [GitHub Apps](https://docs.github.com/en/apps) | 安装型应用与 OAuth 集成 |
| GH22 | [Notifications](https://docs.github.com/en/subscriptions-and-notifications) | 订阅和通知 |
| GH23 | [Search](https://docs.github.com/en/search-github) | 仓库、用户、代码和工作项检索 |
| GH24 | [Adding sub-issues](https://docs.github.com/en/issues/tracking-your-work-with-issues/using-issues/adding-sub-issues) | 父子 Issue |
| GH25 | [Configuring issue templates](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/configuring-issue-templates-for-your-repository) | 模板路径、生效条件 |
| GH26 | [Creating a PR template](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/creating-a-pull-request-template-for-your-repository) | PR 模板 |
| GH27 | [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) | 分支保护及套餐限制 |
| GH28 | [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) | GitHub CODEOWNERS 与审批 |
| GH29 | [Copilot code review](https://docs.github.com/en/copilot/concepts/agent-capabilities/agent-powered-workflows-and-operations/code-review) | AI 评审 |

## Gitea 文档（1.25）

| ID | 官方链接 | 用途 |
| --- | --- | --- |
| GT00 | [What is Gitea?](https://docs.gitea.com/1.25/) | 社区版功能、管理与运行边界 |
| GT01 | [Comparison](https://docs.gitea.com/1.25/installation/comparison/) | 对标初筛；比较表可能过时 |
| GT02 | [Permissions](https://docs.gitea.com/1.25/usage/access-control/permissions/) | 组织团队、仓库单元权限 |
| GT03 | [Protected branches](https://docs.gitea.com/1.25/usage/access-control/protected-branches/) | 推送、审批、状态门禁 |
| GT04 | [Pull Request](https://docs.gitea.com/1.25/usage/issues-prs/pull-request/) | PR 工作流 |
| GT05 | [Issue and PR Templates](https://docs.gitea.com/1.25/usage/issues-prs/issue-pull-request-templates/) | `.gitea`/`.github` 模板路径与语法 |
| GT06 | [Code Owners](https://docs.gitea.com/1.25/usage/repository/code-owners/) | Go 正则规则；不同于 GitHub glob |
| GT07 | [Actions overview](https://docs.gitea.com/1.25/usage/actions/overview/) | Actions 概览 |
| GT08 | [Compared to GitHub Actions](https://docs.gitea.com/1.25/usage/actions/comparison/) | 1.25 兼容缺口，尤其权限、并发、environment |
| GT09 | [Act Runner](https://docs.gitea.com/1.25/usage/actions/act-runner/) | Runner 部署和 socket 暴露说明 |
| GT10 | [Packages overview](https://docs.gitea.com/1.25/usage/packages/overview/) | 包类型及 owner 级权限 |
| GT11 | [API usage](https://docs.gitea.com/1.25/development/api-usage/) | API 鉴权、Token scope 和分页 |
| GT12 | [OAuth2 provider](https://docs.gitea.com/1.25/development/oauth2-provider/) | 授权码及应用身份集成 |
| GT13 | [Webhooks](https://docs.gitea.com/1.25/usage/repository/webhooks/) | 事件、签名和投递 |
| GT14 | [Authentication](https://docs.gitea.com/1.25/administration/authentication/) | 外部认证和 LDAP 等 |
| GT15 | [MFA](https://docs.gitea.com/1.25/usage/user-setting/multi-factor-authentication/) | 多因素认证 |
| GT16 | [Repository indexer](https://docs.gitea.com/1.25/administration/repo-indexer/) | 代码索引配置和资源代价 |
| GT17 | [Backup and restore](https://docs.gitea.com/1.25/administration/backup-and-restore/) | 备份恢复及一致性 |
| GT18 | [Reverse proxies](https://docs.gitea.com/1.25/administration/reverse-proxies/) | 代理头、URL 和转发 |
| GT19 | [Docker rootless](https://docs.gitea.com/1.25/installation/install-with-docker-rootless/) | 非特权镜像及持久化 |
| GT20 | [Template repositories](https://docs.gitea.com/1.25/usage/repository/template-repositories/) | 模板仓库 |
| GT21 | [Mirror repositories](https://docs.gitea.com/1.25/usage/repository/repo-mirror/) | 镜像同步 |
| GT22 | [Commit signatures](https://docs.gitea.com/1.25/administration/signing/) | 签名及验证 |
| GT23 | [Git LFS setup](https://docs.gitea.com/1.25/administration/git-lfs-setup/) | 大文件存储 |
| GT24 | [Migration](https://docs.gitea.com/1.25/usage/repository/migration/) | 导入来源与迁移范围 |
| GT25 | [Labels](https://docs.gitea.com/1.25/usage/issues-prs/labels/) | 标签管理 |

## 兼容性核验与范围说明

- Actions：1.25 文档列出的忽略字段不能用来充当权限或超时防线；未来选定版本后重新核对文档和 Runner 实际行为。
- PR merge queue：比较表有支持标记，但未证明与 GitHub 队列语义一致；本次标“待验证”，不纳入 30 天目标。
- 原生看板能满足简单跟踪，不足以证明支持 GitHub Projects 的全部字段、自动化和路线图。
- 不将 GitHub security features 套餐、Copilot 订阅或 GitHub Apps 协议移植能力写成 Gitea 原生能力。
- 外部认证资料仅用于 GitHub/Gitea 能力对标。负责人已明确当前不做学校 SSO，不安排协议、客户端注册或属性映射调查，也不把学校身份资源列为依赖或阻塞项。
