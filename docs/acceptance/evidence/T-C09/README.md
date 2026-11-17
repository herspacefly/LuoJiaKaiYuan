# T-C09 实测与交付证据

受测源码：`85d1ddd44170c37b1efa6b292e8b3927adc8a8d5`，公共基线 `43888881b1428ec114acfd30f5dc956298236fd9`。后续提交仅更新本任务证据/交接，不把推送等同于验收。

| 项目 | 实际状态 | 证据 |
| --- | --- | --- |
| 实现 | PASS，37 项服务内测试 | [unit.txt](unit.txt) |
| C03 回归 | PASS，44 项 | [c03-regression.txt](c03-regression.txt) |
| C04 原版/经 C09 组合回归 | 各 PASS 75 项；组合覆盖原版 TLS/身份/任务/协议反例 | [原版](c04-regression.txt)、[组合](c04-composition-regression.txt) |
| 真实集成 | PASS，130 项检查、240 条入口观察 | [real-integration.json](real-integration.json) |
| 作者自查 | PASS，修复 301 位置泄漏、Git 别名规则、并发审计及未清理作业边界 | [author-self-check.json](author-self-check.json) |
| 独立评审 | NOT_RUN / pending，不能 Done | [independent-review.json](independent-review.json) |

清理核对见 [cleanup.json](cleanup.json)。A05/C03 旧交接引用的分支 SHA 已不在当前历史，依赖使用实际已集成提交并核对祖先关系，映射见 [dependencies-proof.json](dependencies-proof.json)，不声称已核验不存在的对象。

命令和退出码逐项见 [checks-manifest.json](checks-manifest.json) 与 [handoff.json](../../../planning/ai-handoffs/T-C09/handoff.json)。真实环境使用项目 B02 固定 Gitea 28.3.0/PostgreSQL/Caddy 镜像、自有临时项目/网络/卷/数据库/账号、验证 CA 的 HTTPS、原生 OAuth 及嵌入式 SSH；没有使用现役服务或真实用户数据。实际运行路径是同一提交的 Git bundle 临时克隆，不用开发树或模拟回执冒充。

真实报告的 `source_sha256` 绑定 C09、复用 C03/C04/C02 及 B02 源码；`profile_sha256/gitea_config_sha256`、入口 inventory 的配置摘要和实例摘要绑定环境。镜像 digest、独立 integration 数据库权限和禁止连接 Gitea 数据库、资源边界、完整清理与原有服务保留均在报告中。临时资源已销毁；复验会创建全新对象，IDs/提交哈希可变化。

三个阶段逐项测 Web、raw、archive、REST 元数据/原文/归档/contents、Git HTTP、SSH、C03 access、C04 report read。原所有者/读者/写者/外部账号在旧/新名称下都验证；受限时全部普通账号拒绝；恢复时原写者降为 read、原读者仍拒绝，未涉事控制库可用。恢复后的原生 SSH 别名对合法账号解析同一固定 HEAD，不赋予额外权限；HTTP 301 和 Location 不作为拒绝通过。并发举报/工作人员读取使用真实 PostgreSQL，之后校验审计链。

C04 的报告行是**明确合成的无执行 ACL 测试数据**，只验证原 C04 路由的真实 Gitea ACL，不能当作扫描/CI 运行结果。A/D/D2 是一次性合成角色账号，不能当作真实人员作出的独立评审。真实 CI/扫描、长期部署、组织/公有库和任意上传代码执行均不属于本次通过结论，不列为本轮阻塞。

[development-failures.json](development-failures.json) 保留八轮开发检查的真实失败与清理状态，临时开发 checkout 的 SHA 不冒充公开提交；[pre-final-b6dcf05.json](pre-final-b6dcf05.json) 保留公开提交 `b6dcf05` 的失败全报告：当时测试错误地要求恢复后合法 SSH 用户也不能使用转移别名。后续改为核对同一固定 HEAD 与原 ACL 交集，撤权者/外部账号的拒绝要求保持；最终另对最新源码完整重跑。开发过程也发现并修复了真实 301/Git 别名隐私问题，未把失败删去或改成 PASS。

最终状态：实现/真实集成/作者自查通过，非作者独立评审待取得；不宣称生产或全平台验收通过。
