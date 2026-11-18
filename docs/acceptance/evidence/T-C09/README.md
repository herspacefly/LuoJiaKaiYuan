# T-C09 实测与交付证据

当前组合回归见 [C08/PR37 结项](../T-C08/final/review.md)与[新鲜 C09 原报告](../T-C08/final/c09.json)，源码 `3e7de510d84d1b8cbb03be3653045ad9293b05d8` 的 136 项、清理与原容器保留通过。旧报告未覆盖的 R2 版本已通过本轮串行实测补齐，交接指向当前报告。

原结项修复源码：`d128e70d48e31f7ffa0a7b9c6e255f97e841c147`。本次按用户要求先读代码审查、修复，再执行回归和一次性真实验证；审查发现与结论见 [review.md](review.md)。本会话用户已明确授权自行合并和本任务精确清理；不冒签独立人类领域评审，也不扩展成生产验收。

## 当前终态与 Workbench 说明

PR #31 已合并，合并提交 `ee16177e03337136c7cadd30e21cd69ee2697992`；原任务分支和本次审查工作树已清理。修复完成，没有因 Workbench 故障遗留的代码或本轮验证工作。故障是客户端输出收集卡住及一次 OSS 下载超时；随后通过新的 Workbench 交互会话核实程序已退出、成功输出、报告与零残留，并按 SHA256 核验取回的清理回执，详见 [故障记录](review-validation-notes.json)和[清理回执](review-cleanup.json)。包装进程中止码 130 保留，不改写为验证命令退出 0。

2026-11-17 知识收尾状态：代码与69个文件摘要 `verified-current`；历史受限真实验证已完成、现役 C09 部署 `out-of-scope`；文档和交接 `changed-and-verified`；AGENTS.md 规则 `verified-current`，无须改动；生成记忆只读、未授权写入；C09 分支/工作树清理 `verified-current`。独立人类领域签署仍 `NOT_RUN`，按用户专项授权完成本轮 review/合并，不冒签。当前 Docker、Workbench 可用，原平台三服务健康；其他任务的临时服务不纳入 C09 清理。

本次仅核对文档、证据摘要、合并及运行环境，不重跑历史243项本地和136项真实验证，不将旧报告描述为今天重新执行。没有新的 C09 删除候选；正式报告、源码归档及 B06 工作树保留。

| 项目 | 本次结果 | 证据 |
| --- | --- | --- |
| C09 服务内 | PASS，49 项 | [review-unit.txt](review-unit.txt) |
| C03 回归 | PASS，44 项 | [review-c03.txt](review-c03.txt) |
| C04 原版/组合回归 | 各 PASS，75 项 | [原版](review-c04.txt)、[组合](review-c04-composition.txt) |
| 一次性真实平台 | PASS，136 项、240 条入口观察；69 个文件摘要匹配 | [review-real-integration.json](review-real-integration.json) |
| 当前源码 review | 已完成，按用户明确授权结项/合并；独立人类评审 NOT_RUN | [评审](review.md)、[评审边界](independent-review.json) |

当前命令与证据摘要见 [checks-manifest.json](checks-manifest.json)。精确审查提交保存于 [源码归档](source-history.json) 和 base64 bundle，Squash/清理后交付检查会在临时 bare 仓库还原，仅作摘要核验，不运行归档代码。原作者受测源码 `85d1ddd44170c37b1efa6b292e8b3927adc8a8d5` 的 37/44/75/75 项日志、[130 项旧真实报告](real-integration.json)、[作者自查](author-self-check.json) 和 [旧清单](history/author-checks-manifest.json) 保留为历史证据，不归于当前源码。原 [delivery-check.txt](delivery-check.txt) 也是旧版结果，当前检查另存 review-delivery-check.txt。

作者历史清理核对见 [cleanup.json](cleanup.json)，本次清理与运行依赖版本见 [review-cleanup.json](review-cleanup.json)。A05/C03 旧交接引用的分支 SHA 已不在当前历史，依赖使用实际已集成提交并核对祖先关系，映射见 [dependencies-proof.json](dependencies-proof.json)，不声称已核验不存在的对象。

当前命令和退出状态逐项见 [checks-manifest.json](checks-manifest.json) 与 [handoff.json](../../../planning/ai-handoffs/T-C09/handoff.json)。真实环境使用项目 B02 固定 Gitea 28.3.0/PostgreSQL/Caddy 镜像、自有临时项目/网络/卷/数据库/账号、验证 CA 的 HTTPS、原生 OAuth 及嵌入式 SSH；没有使用现役服务或真实用户数据。实际运行路径是同一提交的 Git bundle 临时克隆，不用开发树或模拟回执冒充。

真实报告的 `source_sha256` 绑定 C09、复用 C03/C04/C02 及 B02 源码；`profile_sha256/gitea_config_sha256`、入口 inventory 的配置摘要和实例摘要绑定环境。镜像 digest、独立 integration 数据库权限和禁止连接 Gitea 数据库、资源边界、完整清理与原有服务保留均在报告中。临时资源已销毁；复验会创建全新对象，IDs/提交哈希可变化。

三个阶段逐项测 Web、raw、archive、REST 元数据/原文/归档/contents、Git HTTP、SSH、C03 access、C04 report read。原所有者/读者/写者/外部账号在旧/新名称下都验证；受限时全部普通账号拒绝；恢复时原写者降为 read、原读者仍拒绝，未涉事控制库可用。恢复后的原生 SSH 别名对合法账号解析同一固定 HEAD，不赋予额外权限；HTTP 301 和 Location 不作为拒绝通过。并发举报/工作人员读取使用真实 PostgreSQL，之后校验审计链。

C04 的报告行是**明确合成的无执行 ACL 测试数据**，只验证原 C04 路由的真实 Gitea ACL，不能当作扫描/CI 运行结果。A/D/D2 是一次性合成角色账号，不能当作真实人员作出的独立评审。真实 CI/扫描、长期部署、组织/公有库和任意上传代码执行均不属于本次通过结论，不列为本轮阻塞。

[development-failures.json](development-failures.json) 保留八轮开发检查的真实失败与清理状态，临时开发 checkout 的 SHA 不冒充公开提交；[pre-final-b6dcf05.json](pre-final-b6dcf05.json) 保留公开提交 `b6dcf05` 的失败全报告：当时测试错误地要求恢复后合法 SSH 用户也不能使用转移别名。后续改为核对同一固定 HEAD 与原 ACL 交集，撤权者/外部账号的拒绝要求保持；最终另对最新源码完整重跑。开发过程也发现并修复了真实 301/Git 别名隐私问题，未把失败删去或改成 PASS。

最终状态：本次源码审查、修复和新真实验证通过，按用户明确授权完成受限范围结项；独立人类领域签字未取得，不宣称生产或全平台验收通过。
