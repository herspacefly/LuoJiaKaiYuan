# D08 B/C 配置方案与实施对照

2026-11-14，原配置提案已按当前用户授权实施并完成本轮真实检查。用户允许D08直接完成配套、无需B/C另行实施或批准，并明确接受作者技术自查；[授权](configuration-authorization.md)没有冒充独立签署。实际源码 `18051ca5d9d92ff7c1575f6db294951c025167d7`，[结果](README.md)和[运行回执](runtime-preparation.json)为当前事实。

| 文件/接口 | 已实现行为 |
| --- | --- |
| `infra/scanner/Dockerfile.secret` | 复用B04固定基础内容ID，在专用daemon离线构建；工具/源码/固定packet封入镜像，无依赖安装或镜像volume |
| `infra/scanner/isolation-profile.json` | 独立D08固定profile，任意上传关闭；只读/网络/权限/预算与激活绑定明示 |
| `infra/scanner/prepare.py` / `worker.py` | 从已提交源码与D03固定清单封存72case；输入root:0444，job不修改；实际扫描独立OID文本文件，无仓库路径落盘、脚本/hook执行或依赖安装 |
| `infra/scanner/controller.py` | 复用B04原有运行时身份、共享锁/state/暂停/精确回收；额外scan-task=T-D08标签识别能力；原B04配置/探针API不修改，旧恢复服务可回收D08孤儿 |
| `infra/scanner/demo.py`、测试与README | 准备/运行/故障注入/恢复/清理与可复现说明；本地31项控制面测试及本轮真实证据已交 |

原提案两项技术细节已修正：root:0400不可被UID65532读取，且停止后tmpfs不能copy-out。因此固定输入封入不可变镜像为root:0444，实际报告走有界脱敏stdout；未增加宿主挂载、socket、网络回传或平台凭据。

资源为0.5CPU/256MiB/64PIDs/nofile256，/job8MiB与/tmp16MiB tmpfs，network none、只读root、非特权、cap-drop ALL/NNP/默认seccomp，并发1共享B04锁。异步墙钟120秒、push/incremental10秒，scanner内部110/8秒更严；固定生命周期超时仪表2秒。首轮逐对象启动超时已修复为单次dir，不放宽限额/覆盖。

C输入仍为 `d08-objects-v1` 的 `version/instance_id/repository_id/refs/objects`，整组更新 `{ref,old_oid,new_oid}`；由可信控制面提供权威refs/完整对象，先核对身份/ACL/原生Git完整性。只支持branch/tag及SHA-1，0OID删除/新建分别处理。初扫/rules/reconcile扫描全指定refs，push/incremental扫描更新refs的完整祖先，不信任用户清洁缓存或忽略配置。

扫描报告 `d08-secret-report-v1` 绑定输入/更新/mode/profile、根与全部covered对象、UTC生成/24h到期；外层 `d08-worker-envelope-v1` 绑定固定case与packet摘要及作业只读/身份/网络观测。发现仅含rule/行/对象OID/路径定位SHA256/fingerprint，不带Secret/Match/Line/File/作者或原始工具日志。路径定位摘要 `SHA256(tree_oid + NUL + entry_name)` 可由C授权视图映射；不直接显示可能含秘密的文件名。

报告不是许可。job没有平台写身份，`cleanup=NOT_VERIFIED_BY_ADAPTER`由作业外控制器另证清理，C后续必须校验生产者/分配/nonce、当前输入/候选/策略/profile、时效/覆盖与可信清理记录；缺失、失败、过期、错绑定、来源不可信均拒绝。正式Gitea接收hook/refs原子拒绝及最终合并由B08/C08另行接线，本任务不安装或开放入口。

本轮72case/74条执行均符合预期：七规则50正负、ignore、历史/新ref/tag/多ref/增量/rules/reconcile、故障/超时/超限、报告负例、取消和清理/孤儿恢复。原生七规则之外的D03测试marker仅在独立demo规则更新配置出现。CPU/内存破坏性压力、逃逸、任意不可信输入、生产与完整安全基线均不在本轮声明。
