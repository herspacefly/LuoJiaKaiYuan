# T-B01 W1 设计与证据

设计版本 `b01-design-v0.1`，日期 **2026-11-06 / Asia/Shanghai**。范围仅草稿、Schema/示例和静态检查；未安装运行依赖、启动服务、运行容器或调用模型。作者为 B 角色 AI，当前 Git/连接账号 herspacefly，并非 qwqwq397 本人协作演练。负责人接受本轮文档交付，明确无需独立 review，并授权复核后合并 PR #5，见[确认记录](user-confirmation.md)；本任务仅在 W1 文档范围记 Done。核心采用决定与 C/D 后续领域意见仍 pending，真实平台/安全实验保持 NOT_RUN。

## 产物与证据层级

| 文件 | 用途 / 证据边界 |
| --- | --- |
| [system](../../../architecture/system.md)、[development](../../../onboarding/development.md) | 版本/资源/端口/卷/凭据、隔离和一致备份/恢复设计；无部署配置 |
| [review-draft.md](review-draft.md) | A03 协调 ADR/安全配置的设计输入，未改写共享 ADR 或安全策略 |
| [deployment-plan.schema.json](deployment-plan.schema.json)、[deployment-plan.example.json](deployment-plan.example.json) | W1 设计数据与无害示例，非 Compose/部署锁；digest 全为 null |
| [experiments.json](experiments.json) | E01–E15 真实正负/越权实验设计，21 条写入口，全部 NOT_RUN |
| [collect_environment.py](collect_environment.py)、[environment.json](environment.json) | Docker CLI 29.9.2 / Compose v5.6.1 / Engine 29.9.2 只读查询通过；previous_snapshots 保留初查失败，容器/独立执行区未运行 |
| [sources.json](sources.json)、[collect_sources.py](collect_sources.py)、[source-checks.json](source-checks.json) | 29 项官方资料评估、HTTP/响应hash与失败历史；可取不等于兼容/部署通过 |
| [check_static.py](check_static.py)、[static-report.json](static-report.json) | Schema/覆盖/链接/交接/合成反例检查，不是真实接收/扫描/CI 门禁 |
| [user-confirmation.md](user-confirmation.md) | 用户接受 W1 文档完成、豁免本任务独立 review 并授权合并 PR #5；未伪造领域批准 |
| [PROGRESS](../../../planning/ai-handoffs/T-B01/PROGRESS.md)、[BLOCKED](../../../planning/ai-handoffs/T-B01/BLOCKED.md)、[handoff.json](../../../planning/ai-handoffs/T-B01/handoff.json) | 实际提交/检查/分层状态/用户确认和后续任务输入 |

## 实际命令与复跑

使用已有 Python 3.12.3 / jsonschema 4.10.3，不安装依赖。从仓库根目录执行：

```bash
# 不带参数只采集命令/资源，用户已启动 Docker 后可加 --engine：
python3 docs/acceptance/evidence/T-B01/collect_environment.py --engine
# 本轮修正两个来源并保留其他快照和失败历史：
python3 docs/acceptance/evidence/T-B01/collect_sources.py --ids B01-S09 B01-S23
python3 docs/acceptance/evidence/T-B01/check_static.py --self-test
git diff --check
# 明确暂存本任务文件并审阅后：
git diff --cached --check
```

初查 Docker CLI/Compose 退出1、Engine未查；用户启动后本轮 `--engine` 退出0，Client/Server均可达，原快照在previous_snapshots。当前 Engine 29.9.2 / Compose v5.6.1 与设计候选29.9.3 / 5.7.0分别记录，不自动升级，也不以连接成功证明应用可用。`--engine` 查询失败或缺少Client/Server时返回非零；没有该参数不接触daemon。

首次来源抓取27/29，Moby许可改用官方默认分支后28/29；本轮跟随官方 Runner 发布链接查明实际tag是 **v5.0.0**，原地址漏写 `v` 导致404。修正B01-S23后取得精确源码tag的MIT LICENSE；`--ids B01-S09 B01-S23` 退出0，可取得 **29/29**，旧失败保留在previous_attempts。镜像内依赖许可/SBOM/manifest digest/版本配对仍由部署前验证，HTTP 200不替代安全验收。

静态检查验证6组件/21入口/15实验、三分区预算、Schema/日历/来源引用、相对链接和交接。W1 Done必须有本任务明确用户确认、匹配source_commit及文档就绪状态；缺确认、错SHA、伪领域批准、伪运行成功仍拒绝。真实结果与输入hash见static-report.json；检查器不运行其他任务脚本、扫描器或仓库代码。原有37任务/123矩阵不回退、不重排。

## 本任务记录同步

用户要求更新记录并将B01文档标Done，本轮同步 [backlog](../../../planning/backlog.md) 的本任务状态/当前Docker观察和 [task-execution](../../../planning/task-execution.md) 的单任务完成条件。初查用coordination.patch会把当前状态改回旧失败，已失效并移除；原内容保留在历史提交。

本次记录同步和合并授权见user-confirmation.md，仅限T-B01，不改变其他任务规则。共享ADR/安全策略/契约/研究矩阵仍由维护者按协调稿推进，未把候选提议写成核心已确认。没有实际Compose/应用配置，compose config、健康/持久化/恢复及E01–E15均NOT_RUN。

## 官方来源与本轮结论

均在2026-11-06复核。滚动文档只代表记录时间的观察，部署日重新核对精确版本、配置和安全公告。1.25仍是原矩阵调研线，未被当作部署版本。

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
| B01-S09 | [官方来源](https://github.com/docker/compose/releases/tag/v5.7.0) | Compose 5.7.0 精确工具候选；本机已可调用的是 v5.6.1，不能据此证明候选版本已验证。 |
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
| B01-S23 | [官方来源](https://gitea.com/gitea/runner/raw/tag/v5.0.0/LICENSE) | Runner v5.0.0 官方源码 LICENSE 为 MIT；原地址遗漏 tag 前缀 v 导致404，已从官方发布链接核对并修正。镜像内依赖许可另核。 |
| B01-S24 | [官方来源](https://raw.githubusercontent.com/docker/compose/v5.7.0/LICENSE) | Compose Apache-2.0。 |
| B01-S25 | [官方来源](https://raw.githubusercontent.com/moby/moby/master/LICENSE) | Moby 默认分支顶层 Apache-2.0；29.9.3 精确 tag LICENSE 返回404，发行包许可仍待 B02 锁定时复核。 |
| B01-S26 | [官方来源](https://docs.docker.com/subscription-billing/desktop-license/) | Desktop 有独立订阅条款，教育用途有免费条款，不等于全校任何用途均获授权。 |
| B01-S27 | [官方来源](https://docs.gitea.com/administration/reverse-proxies/) | 代理 URL/headers 基础；不假定内置限流可满足平台预算。 |
| B01-S28 | [官方来源](https://caddyserver.com/docs/caddyfile/directives/request_body) | 代理 body 限额正式指令；细分账号限流另交 C 协议实现。 |
| B01-S29 | [官方来源](https://docs.gitea.com/installation/upgrade-from-gitea/) | 升级前备份及 hook/迁移核对，不能用旧镜像直接降级新数据库。 |

## 下一角色输入

A03/A05协调核心候选、资源/RPO/RTO和排期；C01确认身份/URL/全写入口/最终ref/停写与恢复契约；D01确认工具/规则/生态/情报/峰值预算。B02以真实配置部署、B04先验证独立执行区，再按实验清单完成真实正反例。缺正式最终ref能力则对应入口继续关闭并提ADR。模型为后置P1，无本任务外发或运行证据。
