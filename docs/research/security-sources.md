# 代码安全专项官方资料

复核日期：2026-11-01（Asia/Shanghai，T-A02）；初版 2026-10-29。本文补充 [总来源表](sources.md)。`S01`–`S20` 保留原安全方案编号，`S21` 补登记已有 Renovate 引用，供功能矩阵与 [24 项方案](../security/code-security-plan.md) 引用。GitHub 为滚动资料，Gitea 仍以社区版 1.25 文档线调查（查阅时页面标示 1.25.5，非部署版本确认）；部署前锁定实际版本并实测，不能混用其他版本结论。

| ID | 官方资料 | 用途和边界 |
| --- | --- | --- |
| S01 | [Git receive-pack](https://git-scm.com/docs/git-receive-pack) | quarantine、ref 更新及接收失败；对象在接受前可能已写入临时隔离目录 |
| S02 | [Git hooks](https://git-scm.com/docs/githooks) | pre-receive 非零可拒整组 ref；post-receive 不能撤销已接收 push |
| S03 | [Git configuration](https://git-scm.com/docs/git-config) | receive.fsckObjects、denyNonFastForwards 等需配置和实测，不把所有完整性策略说成默认开启 |
| S04 | [GitHub 大文件限制](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github) | 普通 Git blob 大于 100 MiB 被拒；Web 上传和 LFS 的限制不同 |
| S05 | [GitHub 命令行 Push Protection](https://docs.github.com/en/code-security/how-tos/secure-your-secrets/work-with-leak-prevention/push-protection-on-the-command-line) | 用户级与仓库级保护、支持格式和绕过流程；不是任意密钥都必然识别 |
| S06 | [GHES pre-receive](https://docs.github.com/en/enterprise-server@3.19/admin/enforcing-policies/enforcing-policy-with-pre-receive-hooks/about-pre-receive-hooks) | 此版本共享 5 秒 hook 预算；不能套成 Gitea 固定时限 |
| S07 | [Gitea 配置](https://docs.gitea.com/1.25/administration/config-cheat-sheet/) | custom hooks 默认禁用；开放有宿主执行权限风险，禁止授予普通仓库用户 |
| S08 | [Gitea 分支保护](https://docs.gitea.com/1.25/usage/access-control/protected-branches/) | 审批失效、合并白名单、管理员遵守、状态名称匹配；不据此推断可信来源绑定 |
| S09 | [Gitea 安装与 hook 重同步](https://docs.gitea.com/1.25/installation/install-from-binary/) | 升级/重同步可能覆盖 hook，必须验证恢复与策略存在性 |
| S10 | [依赖图识别范围](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependency-graph-data) | 依赖 manifest/lockfile 的生态支持，必要时需提交或解析依赖数据 |
| S11 | [Dependabot malware alerts](https://docs.github.com/en/code-security/concepts/supply-chain-security/malware-alerts) | 已启用 alerts、已知恶意包情报及版本匹配；不等于所有投毒都可发现 |
| S12 | [GitHub secret scanning](https://docs.github.com/en/code-security/concepts/secret-security/secret-scanning) | 历史分支扫描、后续重扫、凭据轮换；本项目不继承服务商撤销通道 |
| S13 | [GitHub active malware/exploits 政策](https://docs.github.com/en/site-policy/acceptable-use-policies/github-active-malware-or-exploits) | 研究用途与主动滥用的区别，以及临时限制/申诉；未公开承诺具体检测算法 |
| S14 | [Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use) | pull_request_target/workflow_run、高权限与不可信 checkout、第三方 action 和缓存风险 |
| S15 | [Actions 仓库设置](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-github-actions-settings-for-a-repository) | 默认 Token 权限受仓库/组织设置影响，必须实际验证 |
| S16 | [Code scanning default setup](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/configure-code-scanning/configure-code-scanning) | 可由默认配置生成扫描，不必总是手写 workflow；仍受产品和语言支持限制 |
| S17 | [Gitleaks](https://github.com/gitleaks/gitleaks) | 规则、Git/目录扫描、忽略与 allowlist；平台强制扫描不信任仓库自己的忽略配置 |
| S18 | [Semgrep 本地规则](https://docs.semgrep.dev/running-rules) | 受控 SAST 规则；不把 CE 当商业 Supply Chain 或通用恶意软件识别器 |
| S19 | [OSV-Scanner 支持范围](https://google.github.io/osv-scanner/supported-languages-and-lockfiles/) | 解析 lockfile、manifest 的局限；不解析到版本不能算清洁；外部查询可能外发包名/版本 |
| S20 | [OpenSSF malicious-packages](https://github.com/ossf/malicious-packages) | OSV 格式的已知恶意包情报，需区分生态/包/版本；不是完备零日检测库 |
| S21 | [Renovate 的 Gitea 适配](https://docs.renovatebot.com/modules/platform/gitea/) | 机器人所需 Token/权限与平台配置；精确 Renovate 版本由 D01 确认 |

自动更新参考 S21，但自动更新 PR 仍为 P1，不能自动获得合并权限。Gitea Actions 的权限兼容差异继续按总表 `GT08` 核验。

## 本轮证据与版本限制

[source-checks.json](../acceptance/evidence/T-A02/source-checks.json) 记录本次每个链接的日期、HTTP 结果、最终 URL、页面标题/摘要及文档版本；[row-review.json](../acceptance/evidence/T-A02/row-review.json) 记录逐条能力判断。Git/Gitleaks/Semgrep/OSV/OpenSSF/Renovate 为滚动文档或默认分支，工具二进制、规则与情报快照均未锁定，HTTP 200 不证明部署或扫描通过。S06 仅适用 GHES 3.19。

本轮重新核对 quarantine/pre-receive、100 MiB 边界、custom hooks 默认与重同步风险、状态按 context 匹配、扫描支持范围及恶意包情报边界；维持原安全策略，不将其升级成实现结论。扫描、接收、CI、越权、竞态及实际隔离均 NOT_RUN；相关正反例仍由 AC-PUSH/GATE/SUPPLY/ISO/PLATFORM/ABUSE 和 SC 用例验收。官方文档没有证明 Gitea 可满足项目全局最终 ref 与可信来源要求，C07/B08 实验仍不可跳过。

## 对用户清单的核验结论

- 推送身份验证确认的是操作者，不能证明 commit 的 author/committer 字段真实；签名及信任策略另外验收（S03、总表 GT22）。
- 对象正确性、fast-forward 和分支规则是不同检查；SSH/HTTP 认证不应笼统写成“全部在 pre-receive”。客户端 `--force` 不等于获得服务端授权。
- “落库前”在本方案中精确定义为：不更新正式 refs、不成为可见仓库内容。Git 接收的 quarantine 临时落盘不等于零字节入盘（S01）。
- Push Protection 的默认开关和绕过能力要分用户/仓库配置；GH001/GH006/GH013 是 GitHub 诊断，不能当 Gitea API 或本项目错误码（S04、S05）。
- 第 8–11 项不能整体称为“无需任何配置”：解析范围、情报、开关与平台治理不同。没有官方依据确认 GitHub 内部一定使用 YARA+熵+账号网络这一固定算法；本项目不会照此宣称实现（S10–S13）。
- Code scanning 不总要手写 YAML；GitHub Token 默认值也不总相同。Gitea 的差异必须单独核验（S15、S16、GT08）。
- 研究 PoC 通常需要结合用途和滥用证据判断；既不能见漏洞代码就封禁，也不能仅靠“研究用途”标签豁免实际攻击基础设施（S13）。
