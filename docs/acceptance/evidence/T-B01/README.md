# T-B01 W1 设计与证据

设计版本 `b01-design-v0.1`，日期 **2026-11-06 / Asia/Shanghai**。范围仅草稿、Schema/示例和静态检查；不安装运行依赖、不启动服务、不调用模型。作者为 B 角色 AI，当前 Git/连接账号 herspacefly，并非 qwqwq397 本人认证或协作演练。核心选型、独立评审 pending；不将 PR/静态检查冒充平台可行性或 Done。

## 产物与证据层级

| 文件 | 用途 / 证据边界 |
| --- | --- |
| [system](../../../architecture/system.md)、[development](../../../onboarding/development.md) | 精确候选、平台/执行/备份预算、端口/卷/凭据、一致备份和升级恢复设计；无部署配置 |
| [review-draft.md](review-draft.md) | 提交 A 协调 ADR/安全配置的可审稿；未修改共享 ADR/安全策略 |
| [deployment-plan.schema.json](deployment-plan.schema.json)、[deployment-plan.example.json](deployment-plan.example.json) | W1 设计数据结构和无害示例；不是 Compose、运行策略或镜像锁，digest 全为 null |
| [experiments.json](experiments.json) | E01–E15 真实平台正例/故意失败/越权反例、前置、观测和判据；全部 NOT_RUN |
| [collect_environment.py](collect_environment.py)、[environment.json](environment.json) | 本轮只读工具/资源/端口快照；Docker CLI/Compose 原退出码 1，Engine/容器/独立节点 NOT_RUN |
| [sources.json](sources.json)、[collect_sources.py](collect_sources.py)、[source-checks.json](source-checks.json) | 官方资料元数据和本次评估；HTTP 可取与手动事实核对/版本兼容/镜像存在分开，不运行下载内容 |
| [check_static.py](check_static.py)、[static-report.json](static-report.json) | 本任务链接、Schema、覆盖、交接与可信合成拒绝反例；没有接收/签名/扫描/CI 生产实现，也没有协议替身通过 |
| [coordination.patch](coordination.patch) | 未应用的共享文档状态修正；仅 A 的 backlog 现场状态行，不含后续实现 |
| [PROGRESS](../../../planning/ai-handoffs/T-B01/PROGRESS.md)、[BLOCKED](../../../planning/ai-handoffs/T-B01/BLOCKED.md)、[handoff.json](../../../planning/ai-handoffs/T-B01/handoff.json) | 固定基线/来源 SHA、分层就绪、实际检查、评审、未决输入与远端结果 |

本任务检查使用已有 Python 3.12.3 + jsonschema 4.10.3；未安装依赖。检查器验证设计字段并拒绝文档里的不实通过、漏入口、放宽阈值等变异，**不能证明未来运行门禁拒绝真实攻击**。每项真实实验需要 B02/B04 等对应前置和独立评审，尚未提供任何此类 PASS。

## 实际命令与复跑

从仓库根目录执行：

```bash
python3 docs/acceptance/evidence/T-B01/collect_environment.py
python3 docs/acceptance/evidence/T-B01/collect_sources.py
# 只刷新指定来源，保留其他快照及失败历史：
python3 docs/acceptance/evidence/T-B01/collect_sources.py --ids B01-S25
python3 docs/acceptance/evidence/T-B01/check_static.py --self-test
git apply --check --unidiff-zero docs/acceptance/evidence/T-B01/coordination.patch
git diff --check
# 显式暂存本任务文件并审阅后：
git diff --cached --check
```

环境采集退出 0 仅表示记录成功，内部工具失败保留在 JSON。首次官方抓取 **27/29**，退出 1：Runner tag 许可与 Moby tag 许可返回 404；后者改用官方默认分支 LICENSE 核顶层许可，再执行 `--ids B01-S25` 后 **28/29**，仍退出 1，Runner 精确 tag 许可仍未取得。失败记录在 previous_attempts 与 B01-S23 中；不能用 HTTP 200 或默认分支许可证补成精确发行物已验证。静态检查输出和输入摘要以 static-report.json 为准，最终命令退出码另在 PROGRESS/handoff 关联；来源不可取不会被静态检查器改写为“全部来源成功”。

静态检查器只验证本任务文档链接及 21 条入口/15 项实验/6 个组件齐全、三分区预算一致、Schema/日历/来源引用、交接真实阶段和合成反例拒绝。它不运行既有其他任务的脚本、不执行仓库内容；原有 37 任务/123 矩阵不回退、不重排。没有真实配置文件可据以运行 compose config、服务健康或恢复命令，均 NOT_RUN；后续 B02 必须从实际配置补齐入口。

## 跨目录问题复现与待确认文件

`docs/planning/backlog.md` 的“当前阻塞登记”仍写 Docker CLI/Compose/Engine 复查通过；本次 environment.json 的两个版本命令退出 1，Engine 未查询。历史成功本身有效，但不能当当前状态。本任务仅修正 B 拥有的 development 中现状与历史边界；共享 backlog 只提供 coordination.patch。

- 待确认文件：`docs/planning/backlog.md`，维护者 A；理由为现场状态更新，无接口改变。
- 应用检查：上方 `git apply --check --unidiff-zero ...`；该补丁未获 A 单独同意前不应用，预期只替换一行。
- ADR-0001/0002、安全策略、研究矩阵/来源表和任务状态汇总均由对应维护者按 review-draft.md 决定同步，B 未覆盖；不将候选提议写成核心已确认。

## 官方来源与本轮结论

以下均在 2026-11-06 复核。Gitea 文档为滚动页面，记录 response hash/时间只保留该次观测，不假定永远属于同一版本；B02 需再核对精确发布源码/配置/兼容。1.25 仍为原矩阵研究线，未被本任务回写为部署版本。

| ID | 官方页面 | 用途/限制 |
| --- | --- | --- |
| B01-S01 | [官方来源](https://blog.gitea.com/release-of-28.3.0/) | 2026-11-01 发布 28.3.0；修复账号关联、scope、review-trigger、工件等问题；不代表无剩余漏洞。 |
| B01-S02 | [官方来源](https://blog.gitea.com/release-of-28.0.0/) | 28 系列编号和迁移变化；出口 strict 策略需显式设置，不能沿用 1.25 配置语义。 |
| B01-S03 | [官方来源](https://docs.gitea.com/installation/install-with-docker-rootless/) | 滚动文档当前示例为 28.3.0-rootless；数据/config 分卷、SSH 内置 2222；不能直接切换 rootful 布局。 |
| B01-S04 | [官方来源](https://docs.gitea.com/installation/database-prep/) | 滚动文档声明 PostgreSQL >=12；不是该组合的实测证明。 |
| B01-S05 | [官方来源](https://www.postgresql.org/support/versioning/) | 17.11 仍支持至 2029-11-08；14 即将 EOL，不选。 |
| B01-S06 | [官方来源](https://www.postgresql.org/support/security/) | 17.11 是本轮公告对照候选；部署日重新核对漏洞及修复版本。 |
| B01-S07 | [官方来源](https://github.com/caddyserver/caddy/releases/tag/v2.11.9) | 2026-11-05 补丁版修复回归和安全问题，作为代理候选。 |
| B01-S08 | [官方来源](https://docs.docker.com/engine/release-notes/29/) | 29.9.3 于 2026-11-03 发布并含安全修复；不以历史 29.9.2 当已就绪。 |
| B01-S09 | [官方来源](https://github.com/docker/compose/releases/tag/v5.7.0) | Compose 5.7.0 精确工具候选；本机尚不可调用。 |
| B01-S10 | [官方来源](https://blog.gitea.com/release-of-runner-5.0.0/) | Runner 5.0.0 需 Git >=2.34.1；配置变量展开和 runs-on 行为有变化。 |
| B01-S11 | [官方来源](https://docs.gitea.com/runner/jobs/) | job 默认可能访问 Docker daemon；候选禁用 job socket 路径且逐项测拒绝。 |
| B01-S12 | [官方来源](https://docs.gitea.com/usage/actions/token-permissions/) | 当前 token 权限文档与 1.25 调研线不同，需按目标版重新实测，不能只相信 YAML。 |
| B01-S13 | [官方来源](https://docs.gitea.com/administration/config-cheat-sheet/) | 核对 hooks、接收设置与配置键；存在配置键不证明覆盖所有写路径。 |
| B01-S14 | [官方来源](https://docs.gitea.com/administration/backup-and-restore/) | 应用/数据库一致性备份及恢复指导；本轮设计停写窗口。 |
| B01-S15 | [官方来源](https://docs.gitea.com/administration/signing/) | 提交签名配置指导；信任、撤销、最终候选语义待实验。 |
| B01-S16 | [官方来源](https://docs.gitea.com/usage/access-control/protected-branches/) | 原生规则为候选基础，仍需全局策略及可信最终 ref 实验。 |
| B01-S17 | [官方来源](https://git-scm.com/docs/git-receive-pack) | 接收 quarantine 和 refs；不把临时落盘当正式发布。 |
| B01-S18 | [官方来源](https://git-scm.com/docs/githooks) | pre-receive 可拒绝接收；post-receive 已太晚，最终竞态需额外验证。 |
| B01-S19 | [官方来源](https://git-scm.com/docs/git-config) | receive.maxInputSize 和 fsck 的目标版行为仍需实测，HTTP 限额不覆盖 SSH。 |
| B01-S20 | [官方来源](https://raw.githubusercontent.com/go-gitea/gitea/v28.3.0/LICENSE) | Gitea 顶层 MIT 许可；镜像内依赖需 B02 单独保存 SBOM/声明。 |
| B01-S21 | [官方来源](https://www.postgresql.org/about/licence/) | PostgreSQL License。 |
| B01-S22 | [官方来源](https://raw.githubusercontent.com/caddyserver/caddy/v2.11.9/LICENSE) | Caddy Apache-2.0；不额外引入插件。 |
| B01-S23 | [官方来源](https://gitea.com/gitea/runner/raw/tag/5.0.0/LICENSE) | Runner 精确 tag 许可待读取，失败时不据旧 act_runner 推断。 |
| B01-S24 | [官方来源](https://raw.githubusercontent.com/docker/compose/v5.7.0/LICENSE) | Compose Apache-2.0。 |
| B01-S25 | [官方来源](https://raw.githubusercontent.com/moby/moby/master/LICENSE) | Moby 默认分支顶层 Apache-2.0；29.9.3 精确 tag LICENSE 返回404，发行包许可仍待 B02 锁定时复核。 |
| B01-S26 | [官方来源](https://docs.docker.com/subscription-billing/desktop-license/) | Desktop 有独立订阅条款，教育用途有免费条款，不等于全校任何用途均获授权。 |
| B01-S27 | [官方来源](https://docs.gitea.com/administration/reverse-proxies/) | 代理 URL/headers 基础；不假定内置限流可满足平台预算。 |
| B01-S28 | [官方来源](https://caddyserver.com/docs/caddyfile/directives/request_body) | 代理 body 限额正式指令；细分账号限流另交 C 协议实现。 |
| B01-S29 | [官方来源](https://docs.gitea.com/installation/upgrade-from-gitea/) | 升级前备份及 hook/迁移核对，不能用旧镜像直接降级新数据库。 |

## 下一角色输入

A：评审候选、资源/RPO/RTO和维护人日，协调 ADR，不把作者自述当批准。C：确认稳定身份、URL/错误映射、全写入口、候选/许可/原子 ref、停写生产者及恢复幂等契约。D：确认工具/规则/许可、secret 同步峰值和异步扫描预算、正负样例与情报新鲜度，并独立审执行隔离。B02/B04/B06：按实际配置实现和验证，不凭这份草稿开始部署；缺正式最终 ref 扩展则对应入口继续关闭并提 ADR。

无服务器/域名/凭据不阻塞本轮设计；真实联调需要明确实例/版本/网络/账号和已通过的独立执行区。模型为后置 P1，本任务无外发授权或模型运行证据。
