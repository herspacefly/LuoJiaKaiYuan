# T-B07 可复现部署与维护证据

本轮源码 `6e4399b2b74183b316da6a9b9c9d9b0c4129904d`，在指定服务器完成单服务器固定无害样例的复现、维护、隔离升级及回退。结论为 `PASS_RESTRICTED_SINGLE_SERVER`；按负责人本次授权采用 AI 技术审核及合并，不冒签人类验收。

## 当前结果

| 项目 | 实际结果与证据 |
| --- | --- |
| 源码优先审查 | [问题、修复和历史一致性](review.md)；先读代码定位问题，之后回归验证 |
| B07 检查 | [24 项通过](review/server-b07-tests.txt)，包括部分停机、部分启动、清理失败、报告路径、daemon 定位及升级边界 |
| B08 配置所有权 | [服务器 root 35 项通过，无跳过](review/server-b08-root-tests.txt)；包含真实 Git CLI、跨 UID/GID 和失败/超时回归 |
| 首次部署和维护 | [服务器报告](review/server-rehearsal.json)：健康/TLS、启停、日志秘密值检查、真实 DB 行与卷文件经 down/up 保持、五卷清理 |
| 跨版本与回退 | [19 组检查](review/server-upgrade.json)：28.3.0 备份 → 新副本 28.4.0 → 同一个旧 checkpoint 的另一新副本 28.3.0；每侧实际版本、数据/ACL/登录、旧 Token/Cookie 失效、真实 D08 密钥拒绝、漏装 hook 拒绝、干净提交、重生/重启后门禁均通过 |
| 原平台保持 | [采集回执](review/server-run.json)：原三个容器 ID、配置/挂载摘要和健康状态前后一致；升级不操作现役数据库或镜像锁 |
| 源码对应 | [9 个操作/测试/策略文件摘要](review/source-files.json)与本地和 source_commit 字节一致；[验收汇总](acceptance.json) |
| 镜像来源 | [官方 manifest](review/upgrade-manifest.json)、[传输及导入校验](review/image-transfer.json)；只允许本次受审 rootless 候选，不使用其他镜像站 |

操作真源是 [维护手册](../../../../infra/operations.md)及固定脚本。原生 Actions 绿勾不等于可信合并状态；升级副本的 Actions、完整 C08 及任意上传代码不在本轮升级结论内。回退报告中的 RPO/RTO 只是一次固定数据手动演练，不能当作自动备份 SLA。

合并提交为 `0ff045f7f7659676ea8879b91521a02da43e918e`；两条 B07 远端分支、无用源码副本、传输文件和候选镜像已精确清理，见 [清理与独立复核回执](review/cleanup.json)。清理原始回执下载失败且被过早删除，现回执明确保留此来源限制，并逐项重新核验全部目标不存在、原平台指纹和 HTTPS 健康一致。

## 证据边界

本次 reviewer 与原 B07 实现会话不同，并实际按指南复现；reviewer 同时完成修复，未另找第二个 agent 或人类复审。负责人明确授权本轮 AI 自主审核、合并和精确清理。人类独立演练/签名为 `NOT_RUN`，不伪造为已执行；生产采用、完整发布者签名及全平台验收同样未运行。

原 #34 作者在根目录提交的 [本地检查](local-checks.json)、[盘点](server-inspect.json)、[日志](server-logs.json)、[维护](server-rehearsal.json)、[B05](server-actions.json)、[B06](server-recovery-clean.json)保留原源码、时间和结果。本次没有重跑 B05 六场景，不把原报告称作当前新测；B05 代码未修改。原作者报告不能替代本次源码对应和升级回退证据。

当前索引只指向最终正向流程。首次 registry 访问和首次源码所有权拒绝保留在 [history](review/history/initial-registry-failure.json)及[所有权拒绝报告](review/history/initial-source-owner-refusal.json)，均为 FAIL，清理通过；通过修复导入方式和核验原始摘要解决，没有降低 trusted-file 或失败关闭要求。
